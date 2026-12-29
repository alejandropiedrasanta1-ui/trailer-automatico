"""automaticas.py - (7-dic) Plantillas que el programa ARMA SOLO, sin video de referencia que calcar.

La persona (7-dic): «crea una plantilla 4 horizontal de 3 min: aceptas tomas verticales, dron y fotos para armarlo; y
crea 3 plantillas en vertical que digan AUTOMATICO 1, AUTOMATICO 2, AUTOMATICO 3 con su música, y las tomas: solo acepta
tomas en verticales y las tomas con dron solamente». Eligió: las tres verticales de 1 min, con «las canciones de las
plantillas verticales que tengo por defecto»; la PLANTILLA 4 con las fotos solo en la intro.

Cada una es una carpeta como las de plantilla_ref (DATOS/plantillas_ref/<nombre>/info.json + musica.m4a + portada.jpg),
así salen solas en la página Vertical (AUTOMATICO 1-3, en Boda y en XV) o en Tráilers > «Tus plantillas de tráiler»
(PLANTILLA 4) y las arma armar_ref.armar como cualquier plantilla. Lo que las hace distintas (info):
  automatico: True     -> plantilla_ref no la relee (no hay referencia) y armar_ref no calca ni copia movimientos.
  solo: "vertical" -> armar_ref.elegir_tomas usa SOLO los videos verticales (como toda plantilla vertical desde el
                      7-dic, armar_ref.solo_vertical: ni horizontales, ni dron, ni fotos; antes "vertical_dron").
  ritmo: {golpes, compases, subida} de su canción -> armar_ref.elegir_tomas, con menos tomas buenas que cortes,
                      alarga los planos (replanear) en vez de seguir la misma toma en varios cortes.
  planos[k]["foto_intro"] -> en ese hueco va una foto del evento (la intro de fotos de la PLANTILLA 4).
Los cortes van al golpe de SU canción (musica_ia: golpes y compases; tras la subida, más rápidos) y la historia sale
en el orden del día (maquillaje > ceremonia > fiesta), como reparte elegir_tomas. Se hacen una vez y se rehacen si
cambia AUTO_V o la canción de la que salen.

    python PROGRAMA/armado/automaticas.py        # las prepara (o dice que ya están) y lista sus cortes
"""
import json
import os
import shutil
import subprocess
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

AUTO_V = 7                       # al subirlo se rehacen todas (3: cortes en golpes fuertes, ritmo guardado, sin dron;
#                                  4: cortes por frases de 4 compases y canciones con golpes que se oyen;
#                                  5: cada AUTOMATICO con SU canción fija y lo que ella dure;
#                                  6: medios compases medidos = el compás es el doble: Boda 14 corta por frases;
#                                  7: el largo de los planos sigue la fuerza de cada frase, mejora 2033 —con la misma
#                                     canción solo se rehacen los cortes con su ritmo guardado: _solo_cortes—)
AUTO_V_RITMO = 5                 # desde esta versión el info.json guarda el ritmo entero (golpes, compases, acentos)
FPS = 30.0
VERTICALES = ("AUTOMATICO 1", "AUTOMATICO 2", "AUTOMATICO 3")
# (VISTO al probar) «PLANTILLA 4» a secas es un nombre viejo de fábrica (plantilla_ref.FABRICA_VIEJA: hoy BODA 4) y
# lista() la escondía: como la «TRAILER PLANTILLA 2» de Tráilers
HORIZONTAL = "TRAILER PLANTILLA 4"
# (8-dic, la persona: «crea en automático la plantilla 5, que va a durar lo que dure la canción; la canción, la de
# Horizontal 2; arma la historia en horizontal, puedes meter fotos, videos verticales y horizontales; crea la intro con
# las fotos y ya no repitas fotos después de la intro; siempre al ritmo de la música») otra horizontal automática: la
# canción de la «TRAILER PLANTILLA 2» («Horizontal 2» en la ventana, «denis y iris») tal como suena en ella y del largo
# de esa canción (2:55), con la intro de 8 fotos de la PLANTILLA 4 y ninguna foto después
HORIZONTAL_5 = "TRAILER PLANTILLA 5"
HORIZONTALES = (HORIZONTAL, HORIZONTAL_5)
# (23-dic, mejora 2779; la persona: «la plantilla horizontal 2 tiene problemas: mete 2 canciones y no debe, solo 1; déjalo
# hasta que termine esa canción y ahí finalizas». La 2364 le pegaba a los 106 s la canción de fiesta del programa) estas
# suenan con UNA canción, la suya, de principio a fin: el video acaba donde ella acaba
UNA_CANCION_H = (HORIZONTAL_5,)
MUSICA_FIJA_H = {HORIZONTAL_5: "TRAILER PLANTILLA 2"}
DUR_MIN_H, DUR_MAX_H = 60.0, 300.0
DUR_VERTICAL = 60.0              # (la persona: «las 3 de 1 min»)
DUR_HORIZONTAL = 180.0           # (la persona: «horizontal de 3 min»)
FUNDIDO_S = 2.0                  # la canción se apaga al final
# planos (s) como el de 1 min y el de 3 min del programa (build_trailers.VERSIONES): antes y después de la subida
CORTE_VERTICAL = ((1.6, 3.0), (0.9, 1.9))
CORTE_HORIZONTAL = ((3.0, 5.2), (2.2, 4.0))
APERTURA_S = (2.0, 3.6)          # el primer plano (el título) un poco más largo
FINAL_S = (3.0, 5.0)             # el último, de la fiesta, se funde a negro
INTRO_FOTOS = 8                  # (CLAUDE.md, efectos: «8 fotos en la intro y ninguna más»)
INTRO_FOTO_GOLPES = 2            # cada foto de la intro dura 2 golpes de la canción
MIN_PLANO_S = 0.45
MITAD_COMPAS = 0.12              # el golpe del medio del compás: a esta parte del compás de su medio, como mucho
ALARGAR_PASO = 0.08              # replanear: cada vuelta, los rangos de corte crecen esto (8 %)
MIN_PLANOS = {True: 12, False: 30}   # replanear nunca deja menos planos (vertical 1 min: 5 s cada uno; 3 min: 6 s)
# (8-dic, la persona: «en automático 1 usa la canción de BODA 14 y adaptas las tomas a la música, automático 2 a la
# música de BODA 1 y automático 3 a BODA 4; te adaptas a los tiempos de la música si dura 30 o 40 o 1 minuto») cada
# vertical con SU canción: la de esa plantilla (de fábrica o de la persona), tal como suena en ella, y la automática dura
# lo que dure la canción (nunca alargada ni cortada a 1 min; tope DUR_MAX_V). Sin esa plantilla, lo de antes (elegir sola)
MUSICA_FIJA = {"AUTOMATICO 1": "BODA 14", "AUTOMATICO 2": "BODA 1", "AUTOMATICO 3": "BODA 4"}
DUR_MIN_V, DUR_MAX_V = 12.0, 90.0
TODAS = VERTICALES + HORIZONTALES
# (8-dic, la persona: «quiero una plantilla 6 para armar un video de 15 minutos, solo que la música no sé, arma algo
# bonito; y luego la plantilla 7 de videos de 30 minutos; estos videos largos llevan voz original de las tomas
# importantes») las LARGAS no son plantillas de huecos al golpe (unos votos o un discurso se cortarían): cada una ES el
# video largo del programa (build_trailers «15min» / «30min»: momentos en vivo completos con su voz, piano y después la
# mezcla de fiesta), con su tarjeta en Tráilers › 15-30 min. info «motor» = la versión que arma (motor._armar_todo)
LARGAS = {"TRAILER PLANTILLA 6": "15min", "TRAILER PLANTILLA 7": "30min"}
LARGA_S = {"15min": 900.0, "30min": 1800.0}
# (15-dic, la persona: «un video espectacular, bien editado, con audio, su música y efectos»; mejora 2001) la PELÍCULA:
# Horizontal 5 (TRAILER PLANTILLA 8), el video largo que dura lo que dé el material (10-20 min, build_trailers
# «pelicula»), con su tarjeta en Tráilers › 15-30 min. Sin la mejora 2001 no existe (limpiar_copias quita su tarjeta)
PELICULA_H = "TRAILER PLANTILLA 8"
# (27-dic, la persona: «Elimina la plantilla de 45 y la de 20») ya no se ofrecen ni se arman, aunque estuvieran marcadas (limpiar_copias quita su tarjeta).
# Su código sigue: para traerlas de vuelta, RETIRADAS = ()
RETIRADAS = ("TRAILER PLANTILLA 8", "TRAILER PLANTILLA 10")
try:
    import mejoras as _mejoras_p
    _CON_PELICULA = _mejoras_p.activa(2001)
except Exception:
    _CON_PELICULA = True


_mejora = rutas.mejora


if _CON_PELICULA and PELICULA_H not in RETIRADAS:
    LARGAS[PELICULA_H] = "pelicula"
    LARGA_S["pelicula"] = 1200.0
# (21-dic, mejora 2390; la persona: «crea una plantilla horizontal 6 de 45 minutos») Horizontal 6 (TRAILER PLANTILLA
# 10): el video largo del programa en 45 min (build_trailers «45min»), con su tarjeta en Tráilers › 15-30 min
LARGA_45_H = "TRAILER PLANTILLA 10"
if _mejora(2390) and LARGA_45_H not in RETIRADAS:
    LARGAS[LARGA_45_H] = "45min"
    LARGA_S["45min"] = 2700.0
GRANDE_H = {PELICULA_H: "10-20 MIN"}     # lo que dice en grande su portada (la película dura lo que dé el material)
LARGA_V = 1                      # al subirlo se rehace su info.json
# (8-dic noche, la persona: «elimina la 1, la 2 y la 3 de horizontal y renombra las plantillas según el orden») las
# horizontales que quedan, en su orden: la ventana, los avisos y el archivo del video las llaman Horizontal 1, 2, 3 y 4
# (sus carpetas siguen siendo TRAILER PLANTILLA 4-7: una «HORIZONTAL 3» de la persona ya existe y nunca se pisa)
# (18-dic, la persona: «te faltó la plantilla 0, la de 1 minuto, la que tenía la intro, la musiquita y luego la música
# de fiesta al final… vuélvela a poner en la página de horizontal») el video de 1 MIN del programa (build_trailers «1min»:
# intro de fotos, su canción y la de fiesta al final; con él sale su VERTICAL 9:16 con la misma música) como una tarjeta
# más de los TRÁILERS: «Horizontal 0» (TRAILER PLANTILLA 9). Se arma como las largas: pide esa versión al motor
# (motor.plantillas_de_motor), no huecos de armar_ref. Se escondió el 8-dic al dejar solo las automáticas en horizontal
CORTA_H = "TRAILER PLANTILLA 9"
MOTOR_H = {CORTA_H: "1min"}
LARGA_S["1min"] = 60.0
DEL_PROGRAMA = dict(MOTOR_H, **LARGAS)          # todas las que piden un video del programa
ORDEN_H = (CORTA_H,) + HORIZONTALES + tuple(LARGAS)


# (8-dic noche, la persona: «Horizontal 1, poner una etiqueta que diga PARA XV AÑOS; Horizontal 2, PARA BODAS») solo
# lo dice (en la portada y en su texto): las dos se arman en cualquier evento si están marcadas
ETIQUETA_H = {HORIZONTAL: "Para XV años", HORIZONTAL_5: "Para bodas", CORTA_H: "Intro, fotos y fiesta"}
if PELICULA_H in LARGAS:
    ETIQUETA_H[PELICULA_H] = "Película"


def etiqueta(nombre):
    """«Para XV años» / «Para bodas» de una horizontal automática ('' si no lleva)."""
    return ETIQUETA_H.get(str(nombre or "").strip().upper(), "")


def una_cancion(nombre):
    """(mejora 2779) ¿Esa plantilla suena con una sola canción de principio a fin (sin la de fiesta al final)?"""
    return str(nombre or "").strip().upper() in UNA_CANCION_H and _mejora(2779)


def solo_h():
    """¿En horizontal solo salen las automáticas? (plantilla_ref.SOLO_AUTOMATICAS_H)"""
    try:
        import plantilla_ref
        return bool(getattr(plantilla_ref, "SOLO_AUTOMATICAS_H", False))
    except Exception:
        return False


def titulo(nombre):
    """Cómo se llama una plantilla en la ventana: «Horizontal 0» (la de 1 min, TRAILER PLANTILLA 9), «Horizontal 1»
    (TRAILER PLANTILLA 4) … «Horizontal 4» (la 7)."""
    n = str(nombre or "").strip()
    if n.upper() in ORDEN_H and solo_h():
        return "Horizontal %d" % ORDEN_H.index(n.upper())
    return n.title()


def min_planos(vertical, dur):
    """Lo menos que deja replanear: MIN_PLANOS en 1 min (3 min), a escala con lo que dure (una de 25 s: 6)."""
    base = DUR_VERTICAL if vertical else DUR_HORIZONTAL
    return max(5, int(round(MIN_PLANOS[bool(vertical)] * min(1.0, float(dur or base) / base))))


def _log_nada(*_a, **_k):
    pass


def carpeta(nombre):
    import plantilla_ref
    return os.path.join(plantilla_ref.carpeta(), nombre)


# --------------------------------------------------------------------------------------------- de dónde sale la música
def _bases_verticales():
    """Las plantillas VERTICALES de fábrica (las que trae el programa), de la más larga a la más corta y con canciones
    distintas (la misma música dos veces se nota)."""
    import plantilla_ref
    vistas, out = set(), []
    fab = [p for p in plantilla_ref.lista(todas=True) if p.get("fabrica") and p.get("vertical", True)
           and not p.get("seccion") and not p.get("automatico")
           and os.path.isfile(os.path.join(p.get("carpeta") or "", "musica.m4a"))]
    for p in sorted(fab, key=lambda p: -float(p.get("dur") or 0)):
        huella = p.get("musica_hasta_de") or os.path.getsize(os.path.join(p["carpeta"], "musica.m4a"))
        if huella in vistas:
            continue
        vistas.add(huella)
        out.append(p)
    return out


def _cancion_de_plantilla(p, log=_log_nada):
    """(ruta, hasta dónde suena) de la canción de una plantilla de fábrica: la completa que dejó la persona si la hay;
    si no, su musica.m4a."""
    import plantilla_ref
    musica = os.path.join(p["carpeta"], "musica.m4a")
    try:
        c = plantilla_ref.cancion_completa(p, None)
        if c and os.path.basename(c) != plantilla_ref.ALARGADA and os.path.isfile(c):
            return c, None
    except Exception:
        pass
    hasta = None
    try:
        hasta = plantilla_ref.musica_hasta(p, None)
    except Exception:
        pass
    return musica, (float(hasta) if hasta else float(p.get("dur") or 0) or None)


def _cristiana():
    """(mejora 2393) ¿«Música cristiana» encendida? Entonces ninguna automática lleva la canción de una plantilla."""
    try:
        import musica_propia
        return bool(musica_propia.cristiana())
    except Exception:
        return False


class _sin_cristiana_h(object):
    """(21-dic, mejora 2502; la persona: «música cristiana en todas las plantillas horizontales manteniendo el armado,
    solo se reemplaza la música») Las horizontales automáticas se preparan SIEMPRE con su canción de siempre (mismos
    cortes, misma base_de: encender o apagar la opción no las rehace); con «Música cristiana» la música se cambia al
    armar (musica_cristiana.hacer, en armar_ref). Mientras dura, musica_propia.cristiana() dice que no."""
    def __enter__(self):
        self.antes = os.environ.get("TRAILER_MUSICA_CRISTIANA")
        if _mejora(2502):
            os.environ["TRAILER_MUSICA_CRISTIANA"] = "0"
        return self

    def __exit__(self, *_a):
        if self.antes is None:
            os.environ.pop("TRAILER_MUSICA_CRISTIANA", None)
        else:
            os.environ["TRAILER_MUSICA_CRISTIANA"] = self.antes
        return False


def _cancion_horizontal(tipo_evento, log=_log_nada, saltar=0):
    """(ruta, None) de una canción del programa para la PLANTILLA 4 (3 min): la del estilo del tipo de evento que mejor
    llena 3 minutos (épica o romántica; si ninguna llega, la más larga, que se alarga con ella misma)."""
    import musica_propia
    q = musica_propia.POR_TIPO.get(str(tipo_evento or "xv").lower(), "EMOTIVO")
    estilo = musica_propia.estilo_elegido(tipo_evento) or next((n for n in musica_propia.estilos() if q in n.upper()), "")
    cand = []
    for p in (musica_propia.pistas(estilo) if estilo else []):
        if p["quitada"] or p["papel"] not in ("epica", "romantica", "fiesta"):
            continue
        try:
            m = musica_propia.medidas(p["ruta"])
        except Exception:
            m = None
        largo = float(m[1] - m[0]) if m else 0.0
        cand.append(((p["papel"] == "epica", largo >= DUR_HORIZONTAL, largo), p["ruta"]))
    if not cand:
        return None, None
    cand.sort(key=lambda c: c[0], reverse=True)
    return cand[min(int(saltar or 0), len(cand) - 1)][1], None     # (mejora 2393) saltar=1: otra, para la Horizontal 2


# (18-dic, la persona: «la plantilla horizontal 1 es la misma música para todo y eso está re mal… ya que es en la noche
# debería haber otra música de fiesta… pon una música que ya tenga la librería al final de fiesta») la Horizontal 1 suena
# con SU épica y, en una frontera de compás hacia el final, cruza (CRUCE_FIESTA_S) a la canción de FIESTA del mismo
# estilo (la «CORTA», con su propio final) hasta el final. info «fiesta_desde» = el segundo del cambio: el armado
# (armar_ref) pone la fiesta desde ahí si el evento tiene tomas de fiesta. Con la mejora 2364 apagada, una sola canción
CRUCE_FIESTA_S = 1.5
FIESTA_PARTE = (0.25, 0.4)       # la fiesta, entre esta parte del video (de 3 min: 45-72 s)
FIESTA_H_V = 2                   # al subirlo se rehace la mezcla (2: los cortes de cada parte con SU ritmo)


def _fiesta_horizontal(tipo_evento):
    """La canción de FIESTA del estilo del evento para el final de la Horizontal 1 (la «CORTA» primero), o None."""
    import musica_propia
    q = musica_propia.POR_TIPO.get(str(tipo_evento or "xv").lower(), "EMOTIVO")
    estilo = musica_propia.estilo_elegido(tipo_evento) or next((n for n in musica_propia.estilos() if q in n.upper()), "")
    cand = [p["ruta"] for p in (musica_propia.pistas(estilo) if estilo else [])
            if not p["quitada"] and p["papel"] == "fiesta" and os.path.isfile(p["ruta"])]
    if not cand:
        return None
    return sorted(cand, key=lambda r: ("CORTA" not in os.path.basename(r).upper(), -_durar(r)))[0]


def _mezcla_con_fiesta(epica, fiesta, dur, carpeta_p, log=_log_nada, nombre=HORIZONTAL):
    """(ruta del WAV, segundo del cambio) de la épica con la fiesta al final, o (None, None). Se rehace solo si cambia
    alguna de las dos canciones (o FIESTA_H_V)."""
    largo_e, largo_f = _durar(epica), _durar(fiesta)
    if largo_e <= 0 or largo_f <= 10:
        return None, None
    parte = min(max(largo_f - 0.5, dur * FIESTA_PARTE[0]), dur * FIESTA_PARTE[1])
    objetivo = dur - parte
    compases = []
    try:
        import musica_ia
        compases = list((musica_ia.analizar(epica, 0.0, None) or {}).get("compases") or [])
    except Exception:
        compases = []
    en_rango = [c for c in compases if dur * (1 - FIESTA_PARTE[1]) <= c <= dur * (1 - FIESTA_PARTE[0]) and c < largo_e - 2]
    cambio = min(en_rango, key=lambda c: abs(c - objetivo)) if en_rango else min(objetivo, largo_e - 2.0)
    firma = "%s|%d|%s|%d|%.2f|%d|%d" % (os.path.basename(epica), os.path.getsize(epica), os.path.basename(fiesta),
                                         os.path.getsize(fiesta), cambio, int(dur), FIESTA_H_V)
    # (18-dic, MEDIDO: la fiesta entraba 5 dB por debajo de la canción de la Horizontal 2, y la mezcla del armado nivela
    # el clip entero) la fiesta, a la altura de los 30 s de la canción de antes del cambio (energía media)
    ganancia = 0.0
    try:
        import numpy as np

        def rms(ruta, ini, largo):
            x = np.frombuffer(subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, ini), "-t", "%.3f" % largo, "-i", ruta, "-ac", "1",
                 "-ar", "8000", "-f", "f32le", "-"], capture_output=True, timeout=120,
                creationflags=rutas.SIN_VENTANA).stdout, np.float32)
            return 20 * np.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-9) if len(x) else None
        a_db, b_db = rms(epica, cambio - 30.0, 30.0), rms(fiesta, 0.0, min(30.0, largo_f))
        if a_db is not None and b_db is not None:
            ganancia = max(-8.0, min(8.0, a_db - b_db))
    except Exception:
        ganancia = 0.0
    firma += "|%.1f" % ganancia
    import hashlib
    # el nombre lleva la firma: otra canción de fiesta con el mismo largo da otro archivo y la plantilla se rehace
    wav = os.path.join(carpeta_p, "mezcla_%s.wav" % hashlib.sha1(firma.encode("utf-8")).hexdigest()[:10])
    if os.path.isfile(wav):
        return wav, round(cambio, 3)
    os.makedirs(carpeta_p, exist_ok=True)
    for viejo in os.listdir(carpeta_p):          # las mezclas de antes (hechas por el programa en su carpeta _mezcla)
        if viejo.startswith("mezcla_") and viejo.endswith((".wav", ".tmp.wav")):
            try:
                os.remove(os.path.join(carpeta_p, viejo))
            except OSError:
                pass
    d = CRUCE_FIESTA_S
    resto = dur - cambio + 2.0                   # (un poco de más: _hacer_musica corta a dur con su fundido)
    tmp = wav + ".tmp.wav"
    filtro = ("[0:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo[a];"
              "[1:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo,volume=%.2fdB,"
              "alimiter=limit=0.95,apad=whole_dur=%.3f[b];"
              "[a][b]acrossfade=d=%.3f:c1=tri:c2=tri[o]") % (cambio + d, resto, ganancia, resto, d)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", epica, "-i", fiesta, "-filter_complex", filtro, "-map", "[o]",
                        "-c:a", "pcm_s16le", tmp], capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
    if r.returncode != 0 or not os.path.isfile(tmp):
        log("Aviso: no se pudo mezclar la épica con la fiesta (%s)." % (r.stderr or b"")[-160:].decode("utf-8", "replace"))
        return None, None
    rutas.reemplazar(tmp, wav)
    log("  «%s»: «%s» hasta el %.1f s y luego «%s» (fiesta) hasta el final." % (
        nombre, os.path.splitext(os.path.basename(epica))[0], cambio, os.path.splitext(os.path.basename(fiesta))[0]))
    return wav, round(cambio, 3)


def _partes_mezcla(epica, fiesta, cambio, dur):
    """Las dos partes de la mezcla: la épica desde su principio hasta el cambio, y la fiesta desde su principio."""
    return [{"desde": 0.0, "hasta": float(cambio), "ruta": epica, "en": 0.0},
            {"desde": float(cambio), "hasta": float(dur), "ruta": fiesta, "en": 0.0}]


def _poner_fiesta_desde(nombre, cambio):
    """Anota info «fiesta_desde» (y en la que espera a DaVinci, si la hay)."""
    for rel in ("info.json", INFO_NUEVA):
        ruta = os.path.join(carpeta(nombre), rel)
        try:
            with open(ruta, encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            continue
        if cambio is None:
            if info.pop("fiesta_desde", None) is None:
                continue
        elif info.get("fiesta_desde") == cambio and any(abs(float(q.get("ini") or 0) - cambio) < 0.05
                                                         for q in info.get("planos") or []):
            continue
        else:
            info["fiesta_desde"] = cambio
            # la imagen cambia con la música: el plano que cruza el cambio se parte ahí (los dos de al menos 1 s); si
            # el cambio cae a menos de 1 s de un corte, ese corte se corre al cambio
            pl = info.get("planos") or []
            for k, q in enumerate(pl):
                a0, b0 = float(q.get("ini") or 0.0), float(q.get("fin") or 0.0)
                if not (a0 < cambio < b0):
                    continue
                if cambio - a0 >= 1.0 and b0 - cambio >= 1.0:
                    q2 = dict(q, ini=round(cambio, 3), dur=round(b0 - cambio, 3), entra="corte")
                    q.update(fin=round(cambio, 3), dur=round(cambio - a0, 3))
                    pl.insert(k + 1, q2)
                elif cambio - a0 < 1.0 and k > 0:
                    pl[k - 1].update(fin=round(cambio, 3), dur=round(cambio - float(pl[k - 1]["ini"]), 3))
                    q.update(ini=round(cambio, 3), dur=round(b0 - cambio, 3))
                elif k + 1 < len(pl):
                    q.update(fin=round(cambio, 3), dur=round(cambio - a0, 3))
                    pl[k + 1].update(ini=round(cambio, 3), dur=round(float(pl[k + 1]["fin"]) - cambio, 3))
                break
        tmp = ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        os.replace(tmp, ruta)


# (8-dic, la persona: «mejora la música para que no sea tan repetitiva»; VISTO: AUTOMATICO 3 con la canción de BODA 13
# —30 s— pegada dos veces y AUTOMATICO 2 con la de BODA 6 —53 s— alargada consigo misma; eligió «canción completa») la
# canción de una plantilla vertical solo vale si llena el minuto ella sola; si no, una canción completa del programa del
# estilo del evento (romántica, épica y fiesta alternadas), distinta en cada AUTOMATICO, que nunca se repite
CANCION_MIN_V = DUR_VERTICAL + 0.5
PAPELES_1MIN = ("romantica", "epica", "fiesta")


def _canciones_programa(tipo_evento):
    """[ruta] las canciones del programa del estilo del evento que llenan 1 min sin repetirse: romántica, épica y fiesta
    alternadas, de cada papel primero la más cercana al minuto (la que menos se corta)."""
    import musica_propia
    q = musica_propia.POR_TIPO.get(str(tipo_evento or "xv").lower(), "EMOTIVO")
    estilo = musica_propia.estilo_elegido(tipo_evento) or next((n for n in musica_propia.estilos() if q in n.upper()), "")
    por_papel = {}
    for p in (musica_propia.pistas(estilo) if estilo else []):
        if p["quitada"] or p["papel"] not in PAPELES_1MIN:
            continue
        try:
            m = musica_propia.medidas(p["ruta"])
        except Exception:
            m = None
        largo = float(m[1] - m[0]) if m else _durar(p["ruta"])
        if largo >= CANCION_MIN_V:
            por_papel.setdefault(p["papel"], []).append((largo, p["ruta"]))
    listas = [sorted(por_papel.get(pp, [])) for pp in PAPELES_1MIN]
    out = []
    while any(listas):
        for lista in listas:
            if lista:
                out.append(lista.pop(0)[1])
    return out


def _durar(ruta):
    return rutas.duracion(ruta)


def _hacer_musica(origen, hasta, dur, salida, log=_log_nada, alargar=True):
    """musica.m4a de «dur» segundos (y FUNDIDO_S de fundido al final) desde «origen»; si la canción no llega, se alarga
    con ella misma (alargar_cancion, como las plantillas con la música cortada). True si quedó."""
    largo = hasta or _durar(origen)
    fuente = origen
    tmp_l = salida + ".alargada.wav"
    if alargar and largo and largo < dur + 0.5:   # (8-dic) la canción fija dura lo que dura: no se alarga
        import alargar_cancion
        if alargar_cancion.alargar(origen, largo, dur + 1.0, tmp_l, log):
            fuente = tmp_l
        else:
            log("Aviso: la canción «%s» dura %.0f s y no se pudo alargar a %.0f s." % (os.path.basename(origen), largo,
                                                                                      dur))
            return False
    tmp = salida + ".tmp.m4a"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", fuente, "-t", "%.3f" % dur, "-vn", "-af",
                        "afade=t=out:st=%.3f:d=%.3f" % (dur - FUNDIDO_S, FUNDIDO_S), "-c:a", "aac", "-b:a", "256k",
                        tmp], capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
    try:
        os.remove(tmp_l)
    except OSError:
        pass
    if r.returncode != 0 or not os.path.isfile(tmp):
        log("Aviso: no se pudo hacer la música (%s)." % (r.stderr or b"")[-200:].decode("utf-8", "replace"))
        return False
    rutas.reemplazar(tmp, salida)
    return True


# --------------------------------------------------------------------------------------------- los cortes al golpe
# (8-dic, la persona: «pule los cortes con el ritmo de la música»; MEDIDO en la boda del 27-dic con librosa sobre los
# videos hechos: con la AUTO_V 3 todos los planos de un tramo duraban lo mismo —2,4 s antes de la subida y 1,2 s
# después, compás y medio compás a 100 bpm: una metralleta pareja— y al replanear unos cortes caían en el compás y
# otros en su mitad sin seguir la frase; AUTOMATICO 1 —BODA 14, piano sin batería— cortaba en golpes que casi no se
# oyen: fuerza 2 contra 8-12 de las otras) los cortes van por FRASES de 4 compases: siempre un corte al empezar cada
# frase y en la subida, cada plano dura compases enteros (1, 2, 3 o 4; la frase repartida con variedad: 2+1+1,
# 1+1+2, 4…, nunca la misma forma dos frases seguidas) y, después de la subida, algún doble corte de medio compás
# sobre un golpe que se oye. Para las automáticas, solo canciones con golpes que se oyen (PULSO_MIN).
FRASE_COMPASES = 4               # una frase musical: 4 compases (siempre hay corte al empezar cada una)
COMPAS_DOBLE = 0.25              # con esta parte de pasos del doble de la mediana, el compás es el doble (medios compases medidos)
COMPAS_FIABLE = 0.7              # los compases medidos valen si al menos 70 % dura lo mismo (±15 %)
PULSO_MIN = 4.0                  # fuerza media de los golpes (flujo del espectro sobre la mediana de la canción): batería 8-12, piano suave 2
MEDIO_ACENTO = 0.8               # el medio compás de un doble corte: un golpe al menos así de fuerte (x la mediana de los golpes)
RITMO_EXP = 0.8                  # (mejora 2033) el largo buscado de la frase × fuerza^-esto (suave: más largo; fuerte: más corto)
RITMO_LARGO = (0.65, 1.35)      # ... entre estos veces lo de siempre
RITMO_DOBLE_MIN = 1.0            # el doble corte de medio compás, solo en una frase al menos así de fuerte
RITMO_TOPE_S = 6.8               # lo suave alarga los planos hasta esto como mucho (armar_ref.LARGO_MAX_S, 7 s, los parte
#                                  en ida y vuelta: MEDIDO, lo suave acababa con MÁS cortes que lo fuerte)
# (mejora 2035, la persona, 16-dic: «sí, hasta ~10 s en lo suave», solo en las frases más suaves) una frase con esta
# fuerza o menos (sobre la media geométrica de las frases) alarga sus planos hasta RITMO_TOPE_SUAVE_S
RITMO_SUAVE_F = 0.8
RITMO_TOPE_SUAVE_S = 9.6


def acentos(ruta, golpes):
    """[fuerza] de cada golpe de la canción: cuánto sube el sonido justo ahí (flujo espectral del mel de musica_ia,
    sobre la mediana de la canción). Un golpe de batería da 8-12; un piano suave, ~2."""
    import numpy as np
    import musica_ia
    y = musica_ia._audio(ruta)
    if len(y) < musica_ia.SR:
        return []
    esp = musica_ia.espectro(y)
    flujo = np.r_[0.0, np.maximum(0.0, np.diff(esp, axis=0)).sum(axis=1)]
    med = float(np.median(flujo)) or 1e-6
    out = []
    for t in golpes or []:
        i = int(round(float(t) * musica_ia.FPS))
        tramo_ = flujo[max(0, i - 2):i + 3]
        out.append(round(float(tramo_.max()) / med, 2) if len(tramo_) else 0.0)
    return out


def pulso(acentos_):
    """Qué tanto se oyen los golpes de una canción (la fuerza media de sus golpes); 0 sin medir."""
    a = [float(x) for x in acentos_ or []]
    return round(sum(a) / len(a), 2) if a else 0.0


def _compases_limpios(compases):
    """Los compases medidos, sin los dobles (uno a menos de 0,6 compás del anterior), o [] si no son parejos."""
    cs = sorted(float(c) for c in compases or [])
    if len(cs) < 2 * FRASE_COMPASES:
        return []
    d = sorted(b - a for a, b in zip(cs, cs[1:]))
    m = d[len(d) // 2]
    if m < 0.3:
        return []
    # (8-dic, VISTO en Boda 14, la canción de AUTOMATICO 1: el medidor alterna compases enteros (1,88 s) y medios
    # (0,94), con más medios que enteros: la mediana era el MEDIO compás, nada se quitaba por «doble» y la canción
    # quedaba «sin compases fiables» —cortes golpe a golpe, sin frases—; todos caen en la misma rejilla y donde el
    # medidor cambia de enteros a medios (37,56 · 52,58) empieza justo una frase de 4 compases contada desde el primero)
    # si casi todos los pasos son de un largo o de su doble, el compás es el DOBLE
    dobles = [x for x in d if abs(x - 2 * m) <= 0.15 * 2 * m]
    simples = [x for x in d if abs(x - m) <= 0.15 * m]
    if len(dobles) >= max(3, COMPAS_DOBLE * len(d)) and len(dobles) + len(simples) >= 0.9 * len(d):
        m = dobles[len(dobles) // 2]
    out = [cs[0]]
    for c in cs[1:]:
        if c - out[-1] >= 0.6 * m:
            out.append(c)
    d = [b - a for a, b in zip(out, out[1:])]
    if sum(1 for x in d if abs(x - m) <= 0.15 * m) < COMPAS_FIABLE * len(d):
        return []
    return out


_FORMAS = {}


def _formas(n, con_medio):
    """Las formas de repartir n compases en planos: listas de 1, 2, 3, 4 (compases) y «h» (un compás en dos cortes
    de medio compás, solo si con_medio). Más de una frase (pocas tomas): solo planos de 2, 4 u 8 compases."""
    clave = (n, bool(con_medio))
    if clave in _FORMAS:
        return _FORMAS[clave]
    partes = (1, 2, 3, 4) + (("h",) if con_medio else ())
    if n > FRASE_COMPASES:
        partes = (2, 4, 8)
    out = []

    def rec(resto, pref):
        if resto == 0:
            out.append(tuple(pref))
            return
        for p in partes:
            v = 1 if p == "h" else p
            if v <= resto:
                rec(resto - v, pref + [p])
    rec(n, [])
    if n > FRASE_COMPASES:                         # dos frases: o un plano entero o un corte donde empieza la segunda
        out = [f for f in out if len(f) == 1 or FRASE_COMPASES in
               [sum(1 if x == "h" else x for x in f[:j + 1]) for j in range(len(f))]]
    if not out:
        out.append((n,))
    _FORMAS[clave] = out
    return out


def _planos_por_frase(golpes, cs, subida, dur, corte, intro_fotos, rng, acento):
    """planos_al_golpe con compases fiables (cs): por frases de FRASE_COMPASES compases. None si no se puede."""
    m = sorted(b - a for a, b in zip(cs, cs[1:]))[(len(cs) - 1) // 2]
    fuertes = golpes_fuertes(golpes, cs)
    med_acento = sorted(acento(g) for g in golpes)[len(golpes) // 2] if golpes else 1.0
    ancla = 0
    if subida:
        k = min(range(len(cs)), key=lambda i: abs(cs[i] - subida))
        if abs(cs[k] - subida) <= 0.35 * m:
            ancla = k
    fin_final = dur - FINAL_S[0]
    out = []

    def poner(a, b, **extra):
        out.append(dict({"ini": round(a, 3), "fin": round(b, 3), "dur": round(b - a, 3),
                         "entra": "inicio" if not out else "corte"}, **extra))

    medios = {}

    def medio_de(k):
        """El golpe fuerte del medio del compás k (que se oiga), o None."""
        if k not in medios:
            medios[k] = _medio(k)
        return medios[k]

    def _medio(k):
        if k + 1 >= len(cs):
            return None
        c = (cs[k] + cs[k + 1]) / 2.0
        g = min(fuertes, key=lambda x: abs(x - c)) if fuertes else None
        if g is None or abs(g - c) > MITAD_COMPAS * (cs[k + 1] - cs[k]) or acento(g) < MEDIO_ACENTO * med_acento:
            return None
        return g

    def es_frase(i):
        return (i - ancla) % FRASE_COMPASES == 0

    # (mejora 2033, la persona: «mejora las tomas al ritmo de la música»; MEDIDO en Horizontal 1 y 2: el largo de los
    # planos no seguía la fuerza de la canción —Spearman -0,07 y 0,01: solo cambiaba antes y después de la subida—) la
    # fuerza de cada frase: la media de los acentos de sus golpes sobre la de la canción (1 = como toda la canción)
    import math as _m
    al_ritmo = _mejora(2033) and bool(golpes)
    muy_suave = _mejora(2035)

    def _bruta(a, b):
        xs = [acento(g) for g in golpes if cs[a] - 0.05 <= g < cs[b] - 0.05]
        return sum(xs) / len(xs) if xs and sum(xs) > 0 else None
    # sobre la media GEOMÉTRICA de las frases: los largos suben y bajan sin alargar el video (MEDIDO: sobre la media de
    # los golpes, Horizontal 1 y 2 salían 10-15 % más largos de plano y con 6-10 planos menos)
    _fs = [_bruta(i, min(len(cs) - 1, i + FRASE_COMPASES)) for i in range(len(cs) - 1) if es_frase(i)] if al_ritmo else []
    _fs = [x for x in _fs if x]
    ref_f = _m.exp(sum(_m.log(x) for x in _fs) / len(_fs)) if _fs else 0.0
    al_ritmo = al_ritmo and ref_f > 0

    def fuerza_frase(a, b):
        x = _bruta(a, b)
        return x / ref_f if x and ref_f > 0 else 1.0

    def sin_frase_entre(a, i):
        """True si entre a y el compás i no empieza ninguna frase (el plano a-cs[i] no se come un corte de frase)."""
        return not any(es_frase(j) for j in range(len(cs)) if a + 0.05 < cs[j] < cs[i] - 0.05)

    t = 0.0
    if intro_fotos:                               # la intro de fotos: al golpe, como antes, y luego al próximo compás
        k = next((i for i, c in enumerate(cs) if APERTURA_S[0] <= c <= APERTURA_S[1] + m), None)
        if k is None:
            return None
        poner(0.0, cs[k], foto_intro=True)
        t = cs[k]
        for _n in range(max(0, intro_fotos - 1)):
            sig = [g for g in golpes if g > t + MIN_PLANO_S]
            if len(sig) < INTRO_FOTO_GOLPES or sig[INTRO_FOTO_GOLPES - 1] > fin_final:
                break
            poner(t, sig[INTRO_FOTO_GOLPES - 1], foto_intro=True)
            t = sig[INTRO_FOTO_GOLPES - 1]
        k = next((i for i, c in enumerate(cs) if c > t + 0.05), None)
        if k is None or cs[k] > fin_final:
            return None
        if cs[k] - t < MIN_PLANO_S:               # falta muy poco para el compás: la última foto llega hasta él
            out[-1]["fin"] = round(cs[k], 3)
            out[-1]["dur"] = round(cs[k] - out[-1]["ini"], 3)
        else:
            poner(t, cs[k])
        t = cs[k]
    else:
        # (8-dic, PROBADO con canciones inventadas) el plano del título: hasta un compás de APERTURA_S sin comerse
        # el corte de una frase que empiece después de su mínimo; mejor si él mismo cierra en un inicio de frase
        cand = [i for i, c in enumerate(cs) if APERTURA_S[0] <= c <= APERTURA_S[1] + m and c <= fin_final
                and sin_frase_entre(APERTURA_S[0] - 0.25, i) and not (subida and c > subida + 0.2)]
        if not cand:
            cand = [i for i, c in enumerate(cs) if MIN_PLANO_S <= c <= APERTURA_S[1] + m and c <= fin_final
                    and sin_frase_entre(0.0, i)]
        if not cand:
            return None
        en_frase = [i for i in cand if es_frase(i)]
        k = en_frase[0] if en_frase else rng.choice(cand)
        poner(0.0, cs[k])
        t = cs[k]
    import math
    anterior = None
    while k < len(cs) - 1 and cs[k] < fin_final:
        sig_frase = next((i for i in range(k + 1, len(cs)) if es_frase(i)), len(cs) - 1)
        n = sig_frase - k
        lo, hi = corte[1] if (subida and cs[k] >= subida - 0.2) else corte[0]
        objetivo = (lo + hi) / 2.0
        # (8-dic, PROBADO: a 178 bpm salían 43 planos de una frase cada uno) lo buscado varía un poco en cada frase
        objetivo_f = objetivo * math.exp(rng.uniform(-0.35, 0.35))
        fuerza_f = fuerza_frase(k, sig_frase) if al_ritmo else 1.0
        if al_ritmo:                              # (mejora 2033) la frase suave, planos largos; la fuerte, cortos
            mult = min(RITMO_LARGO[1], max(RITMO_LARGO[0], fuerza_f ** -RITMO_EXP))
            tope_f = RITMO_TOPE_SUAVE_S if (fuerza_f <= RITMO_SUAVE_F and muy_suave) else RITMO_TOPE_S
            objetivo_f = objetivo_f * mult if mult <= 1.0 else min(objetivo_f * mult, max(objetivo_f, tope_f))
        # pocas tomas (replanear con rangos largos): dos frases en un plano, sin pasar por encima de la subida
        if (objetivo >= 1.6 * FRASE_COMPASES * m and es_frase(k)
                and not (k < ancla < sig_frase + FRASE_COMPASES)):
            sig_frase = min(len(cs) - 1, sig_frase + FRASE_COMPASES)
            n = sig_frase - k
        # el doble corte de medio compás: después de la subida, o si el compás es mucho más largo que lo buscado
        # (canción lenta: PROBADO, a 80 bpm todos los planos salían de un compás)
        despues = (bool(subida) and cs[k] >= subida - 0.2) or m > 1.2 * objetivo
        if al_ritmo and fuerza_f < RITMO_DOBLE_MIN:    # (mejora 2033) el doble corte, solo donde la canción pega
            despues = False
        mejor = None
        for forma in _formas(n, despues) if n <= 2 * FRASE_COMPASES else [(n,)]:
            largos, cortes_, i, valida = [], [], k, True
            for p in forma:
                if p == "h":
                    g = medio_de(i)
                    if g is None:
                        valida = False
                        break
                    cortes_ += [g, cs[i + 1]]
                    i += 1
                else:
                    i += p
                    cortes_.append(cs[i])
            if not valida:
                continue
            a = t
            for b in cortes_:
                largos.append(b - a)
                a = b
            if min(largos) < MIN_PLANO_S:
                continue
            media = sum(largos) / len(largos)
            costo = abs(math.log(media / objetivo_f))
            costo += 0.3 if forma == anterior else 0.0
            costo += 0.12 * sum(1 for p in forma if p == 3)
            costo -= 0.1 if len(set(round(x, 1) for x in largos)) > 1 else 0.0
            costo += rng.uniform(0.0, 0.22)
            if mejor is None or costo < mejor[0]:
                mejor = (costo, forma, cortes_)
        if mejor is None:                         # ninguna forma sirve: la frase entera en un plano
            mejor = (0.0, (n,), [cs[sig_frase]])
        anterior = mejor[1]
        cortes_ = mejor[2]
        for j, b in enumerate(cortes_):
            if b > fin_final + 1e-6 or dur - b < FINAL_S[0]:
                break
            if not any(abs(b - c) < 0.02 for c in cs):      # medio compás: solo si su pareja (el compás) también va
                par = cortes_[j + 1] if j + 1 < len(cortes_) else None
                if par is None or par > fin_final + 1e-6 or dur - par < FINAL_S[0]:
                    break
            poner(t, b)
            t = b
        else:
            k = sig_frase
            continue
        break
    # el último plano (de la fiesta, se funde a negro): ni muy largo ni muy corto, y sin comerse un corte de frase
    if dur - t > FINAL_S[1] * 1.25:
        extra = [i for i, c in enumerate(cs) if t + max(MIN_PLANO_S, m * 0.9) <= c <= dur - FINAL_S[0]
                 and sin_frase_entre(t, i)]
        if extra:
            i = min(extra, key=lambda i: abs((dur - cs[i]) - (FINAL_S[0] + FINAL_S[1]) / 2.0))
            poner(t, cs[i])
            t = cs[i]
    poner(t, dur, final_fiesta=True)
    return out


def planos_al_golpe(golpes, compases, subida, dur, corte, intro_fotos=0, semilla=0, acentos_=None):
    """[{ini, fin, dur, entra, ...}] que llenan «dur» con cortes en golpes de la canción, cada plano en su rango
    (corte = (antes de la subida, después)). intro_fotos: los primeros N huecos (el del título incluido) de
    INTRO_FOTO_GOLPES golpes cada uno, marcados «foto_intro». Con compases fiables, por frases (_planos_por_frase);
    si no, golpe a golpe (mejor un golpe fuerte que se oiga). acentos_: la fuerza de cada golpe (acentos)."""
    import random
    rng = random.Random(semilla)
    import bisect
    pares = sorted((float(g), float(a)) for g, a in zip(golpes or [], acentos_ or []))
    fuerza = [g for g, _a in pares]

    def acento(t):
        if not pares:
            return 1.0
        i = bisect.bisect_left(fuerza, t)
        cerca = [j for j in (i - 1, i) if 0 <= j < len(pares)]
        j = min(cerca, key=lambda j: abs(pares[j][0] - t))
        return pares[j][1] if abs(pares[j][0] - t) <= 0.08 else 0.0

    cs = _compases_limpios([c for c in compases or [] if c < dur - 0.2])
    gs = sorted(g for g in golpes or [] if 0.2 < g < dur - 0.2)
    if cs and gs:
        try:
            r = _planos_por_frase(gs, cs, subida, dur, corte, intro_fotos, rng, acento)
        except Exception:
            r = None
        if r:
            return r
        rng = random.Random(semilla)
    return _planos_golpe_suelto(golpes, compases, subida, dur, corte, intro_fotos, rng, acento if fuerza else None)


def _planos_golpe_suelto(golpes, compases, subida, dur, corte, intro_fotos, rng, acento=None):
    """(AUTO_V 3) Sin compases fiables: cortes en golpes de la canción (mejor en inicio de compás y en un golpe que se
    oiga). (VISTO en la 1.a prueba: con el medio fijo salía un corte por compás, 1,9 s 1,9 s 1,9 s…: monótono) el
    largo buscado de cada plano varía dentro de su rango."""
    golpes = sorted(g for g in golpes or [] if 0.2 < g < dur - 0.2)
    todos = golpes
    fuertes = [g for g in golpes_fuertes(golpes, compases) if 0.2 < g < dur - 0.2]
    compases = set(round(c, 2) for c in compases or [])
    out = []
    if acento is not None and golpes:              # (8-dic) los golpes que casi no se oyen no cortan
        med = sorted(acento(g) for g in golpes)[len(golpes) // 2]
        oidos = [g for g in golpes if acento(g) >= med]
        fuertes = [g for g in fuertes if acento(g) >= 0.8 * med] or fuertes
        golpes = oidos or golpes

    def poner(a, b, **extra):
        out.append(dict({"ini": round(a, 3), "fin": round(b, 3), "dur": round(b - a, 3),
                         "entra": "inicio" if not out else "corte"}, **extra))

    def siguiente(t, lo, hi):
        """El golpe que cierra el plano que empieza en t: dentro de [t+lo, t+hi], mejor un compás, cerca del medio."""
        medio = t + lo + (hi - lo) * rng.uniform(0.15, 0.85)
        # (7-dic, la persona viendo AUTOMATICO 1-3: «no están al ritmo de la música»; MEDIDO: la canción de AUTOMATICO 1
        # da un golpe cada 0,31 s —el pulso a 187—: cualquier corte caía «en golpe», 6,94 / 11,94 / 14,44 a un tercio
        # del compás) primero los golpes FUERTES (inicio y medio de compás); solo si no hay ninguno en el rango, otro
        # (8-dic, probar_automaticas: «2 cortes fuera de golpe» con 02 ROMANTICA B) sin golpe FUERTE ni OÍDO en el rango
        # caía «al medio», fuera de todo golpe: antes, cualquier golpe del rango; luego el más cercano fuera de él
        for grupo in (fuertes, golpes, todos):
            cand = [g for g in grupo if t + lo - 1e-6 <= g <= t + hi + 1e-6]
            if cand:
                # el compás manda si está cerca de lo buscado (no siempre: si no, todos los planos duran un compás)
                return min(cand, key=lambda g: abs(g - medio) - (0.35 if round(g, 2) in compases else 0.0))
        cand = [g for g in todos if g >= t + max(MIN_PLANO_S, lo * 0.8)]
        if cand:
            return min(cand, key=lambda g: abs(g - medio))
        return round(medio * FPS) / FPS        # sin golpes: al medio, en un cuadro justo

    t = 0.0
    fin_final = dur - FINAL_S[0]
    b = siguiente(t, *APERTURA_S)
    if dur - b < FINAL_S[0] / 2.0:
        # (23-dic; COMPROBADO con una mezcla cuya última canción entra a 2 s del final: el último plano salía al revés, de
        # -0,1 a -2,2 s, y con 3,5 s era un parpadeo de 0,17) en una parte tan corta no caben dos planos: uno solo
        poner(t, dur, final_fiesta=True)
        return out
    # (7-dic, la persona viendo la PLANTILLA 4 de la boda del 27-nov: «saltos de tomas del día a la noche, no hay un
    # orden cronológico»: abría una toma del vestido de día, luego las 8 fotos —de noche— y otra vez el día) con intro
    # de fotos, el primer plano ES la primera foto: la intro entera es de fotos y después el día, en orden
    poner(t, b, **({"foto_intro": True} if intro_fotos else {}))
    t = b
    for _k in range(max(0, intro_fotos - 1)):  # la intro de fotos: al golpe, una foto cada INTRO_FOTO_GOLPES golpes
        sig = [g for g in golpes if g > t + MIN_PLANO_S]
        if len(sig) < INTRO_FOTO_GOLPES:
            break
        b = sig[INTRO_FOTO_GOLPES - 1]
        if b > fin_final:
            break
        poner(t, b, foto_intro=True)
        t = b
    while t < fin_final:
        lo, hi = corte[1] if (subida and t >= subida) else corte[0]
        b = siguiente(t, lo, hi)
        if b >= fin_final or dur - b < FINAL_S[0]:
            break
        poner(t, b)
        t = b
    poner(t, dur, final_fiesta=True)           # el último plano llega al final (se funde a negro con la música)
    return out


def golpes_fuertes(golpes, compases):
    """Los golpes donde un corte se SIENTE al ritmo: el inicio de cada compás y el golpe del medio del compás (el que cae
    a MITAD_COMPAS de su medio). Sin compases medidos, todos los golpes."""
    golpes = sorted(golpes or [])
    cs = sorted(compases or [])
    if len(cs) < 2 or not golpes:
        return golpes
    out = set(round(c, 3) for c in cs)
    for a, b in zip(cs, cs[1:]):
        medio = (a + b) / 2.0
        g = min(golpes, key=lambda x: abs(x - medio))
        if a < g < b and abs(g - medio) <= MITAD_COMPAS * (b - a):
            out.add(round(g, 3))
    return sorted(out)


def _planear(r, dur, corte, intro_fotos=0, semilla=0):
    """planos_al_golpe con el ritmo guardado r. (18-dic, mejora 2364; MEDIDO en la Horizontal 1 del XV 13-dic: con la
    épica y la fiesta en una sola canción el análisis no encontraba compases fiables —dos tempos— y cortaba golpe a golpe:
    61 % de los cortes en un golpe, antes 91 %) con r["partes"] (una mezcla), cada parte con el ritmo de SU canción y
    las dos juntas; el final de la primera no se funde (sigue la otra)."""
    partes = r.get("partes")
    if not partes:
        return planos_al_golpe(r["golpes"], r.get("compases"), r.get("subida"), dur, corte, intro_fotos,
                               semilla=semilla, acentos_=r.get("acentos"))
    out = []
    for k, pa in enumerate(partes):
        a, b = float(pa["desde"]), min(float(pa["hasta"]), dur)
        if b - a < 1.0:
            continue
        pl = planos_al_golpe(pa.get("golpes"), pa.get("compases"), pa.get("subida"), b - a, corte,
                             intro_fotos if k == 0 else 0, semilla=semilla + k, acentos_=pa.get("acentos"))
        if k < len(partes) - 1 and pl:
            pl[-1].pop("final_fiesta", None)
        for q in pl:
            q.update(ini=round(float(q["ini"]) + a, 3), fin=round(float(q["fin"]) + a, 3))
            if out:
                q["entra"] = "corte"
        out += pl
    return out


def _ritmo_partes(partes, dur):
    """(mejora 2364) [{desde, hasta, golpes, compases, subida, acentos}] de una mezcla: cada parte medida sobre SU
    canción (ruta, desde dónde suena en ella), en segundos de la parte. [] si no se pudo."""
    out = []
    for pa in partes:
        a, b = float(pa["desde"]), min(float(pa["hasta"]), dur)
        try:
            import musica_ia
            r = musica_ia.analizar(pa["ruta"], float(pa.get("en") or 0.0), b - a) or {}
        except Exception:
            return []
        gs = [float(g) for g in r.get("golpes") or [] if 0 <= float(g) <= b - a]
        if len(gs) < 8:
            return []
        try:
            fuerza = acentos(pa["ruta"], [g + float(pa.get("en") or 0.0) for g in gs])
        except Exception:
            fuerza = []
        out.append({"desde": a, "hasta": b, "golpes": [round(g, 3) for g in gs],
                    "compases": [round(float(c), 3) for c in r.get("compases") or [] if 0 <= float(c) <= b - a],
                    "subida": r.get("subida"), "acentos": fuerza if len(fuerza) == len(gs) else []})
    return out


def ritmo_de_mezcla(mezcla, partes, dur):
    """(22-dic, mejora 2580) El «ritmo» de una mezcla ya hecha de canciones (la música cristiana). partes = [(ruta, segundo
    de la canción en que entra, desde, hasta, velocidad)]. Cada canción pone SUS golpes y compases (los de la canción
    entera, ya guardados: sin volver a pasar la IA) donde suenan; la fuerza de cada golpe y la subida se miden sobre la
    mezcla, que es lo que se oye, en una sola lectura. {golpes, compases, subida, acentos, pulso, partes}, como el que
    guarda _hacer, o None si alguna canción no tiene golpes fiables."""
    import numpy as np
    import musica_ia
    if not partes:
        return None
    y = musica_ia._audio(mezcla)
    if len(y) < 5 * musica_ia.SR:
        return None
    esp = musica_ia.espectro(y)
    flujo = np.r_[0.0, np.maximum(0.0, np.diff(esp, axis=0)).sum(axis=1)]
    med = float(np.median(flujo)) or 1e-6

    def fuerza(t):                                # la misma cuenta que acentos()
        i = int(round(t * musica_ia.FPS))
        xs = flujo[max(0, i - 2):i + 3]
        return round(float(xs.max()) / med, 2) if len(xs) else 0.0
    ps = []
    for ruta, s0, a, b, f in partes:
        a, b, f = float(a), min(float(b), dur), float(f or 1.0)
        r = musica_ia.analizar(ruta, 0.0, None) or {}
        gs, cs = ([round(max(0.0, (float(x) - s0) / f), 3) for x in r.get(k) or [] if s0 - 0.02 <= float(x) < s0 + (b - a) * f]
                  for k in ("golpes", "compases"))
        if len(gs) < 8 and b - a >= 8.0:
            return None
        _p, sub = musica_ia._partes(esp[int(a * musica_ia.FPS):int(b * musica_ia.FPS)], cs, b - a)
        ps.append({"desde": round(a, 3), "hasta": round(b, 3), "golpes": gs, "compases": cs, "subida": sub,
                   "acentos": [fuerza(a + g) for g in gs]})
    golpes, compases = ([round(p["desde"] + x, 3) for p in ps for x in p[k]] for k in ("golpes", "compases"))
    if len(golpes) < 8:
        return None
    ac = [x for p in ps for x in p["acentos"]]
    return {"golpes": golpes, "compases": compases, "subida": musica_ia._partes(esp, compases, dur)[1], "acentos": ac,
            "pulso": pulso(ac), "partes": ps if len(ps) > 1 else None}


def replanear(info, n_tomas):
    """(7-dic, la persona viendo AUTOMATICO 1-3 de la boda del 27-nov: «los cortes son de la misma toma y no están al
    ritmo de la música»; MEDIDO: 31-37 cortes para unas 25 tomas verticales buenas: la misma toma seguía corrida hasta 4
    cortes —el pastel, 6 s—, golpes de la música sin cambio de imagen) Con menos tomas buenas (n_tomas) que planos, los
    rangos de corte se alargan de a ALARGAR_PASO —siempre al golpe fuerte de SU canción, info["ritmo"]— hasta que haya
    como mucho un plano por toma (nunca menos de MIN_PLANOS). Los planos nuevos, o None si ya alcanzan o no hay ritmo."""
    r = info.get("ritmo") or {}
    planos = list(info.get("planos") or [])
    n_fotos = sum(1 for p in planos if p.get("foto_intro"))
    vertical = bool(info.get("vertical", True))
    meta = max(int(n_tomas), min_planos(vertical, info.get("dur")))
    if not r.get("golpes") or len(planos) - n_fotos <= meta:
        return None
    corte = CORTE_VERTICAL if vertical else CORTE_HORIZONTAL
    semilla = sum(ord(ch) for ch in str(info.get("nombre") or ""))
    nuevos = None
    for k in range(1, 60):
        f = 1.0 + ALARGAR_PASO * k
        nuevos = _planear(r, float(info["dur"]), tuple((lo * f, hi * f) for lo, hi in corte), n_fotos, semilla)
        if len(nuevos) - n_fotos <= meta:
            break
    return nuevos


def _ritmo(ruta, dur):
    import musica_ia
    if not musica_ia.disponible():
        return [], [], None
    r = musica_ia.analizar(ruta, 0.0, dur) or {}
    return list(r.get("golpes") or []), list(r.get("compases") or []), r.get("subida")


# --------------------------------------------------------------------------------------------- las carpetas
def _info_base(nombre, vertical, dur, planos, base, musica):
    import plantilla_ref
    ancho, alto = (1080, 1920) if vertical else (1920, 1080)
    return {"nombre": nombre, "automatico": True, "auto_v": AUTO_V, "vertical": vertical,
            "solo": "vertical" if vertical else "", "categoria": "",
            "seccion": "" if vertical else "trailer", "fps": FPS, "dur": float(dur), "ancho": ancho, "alto": alto,
            "planos": planos, "final": 0.0, "franjas": "", "destellos": [], "destellos_color": [], "captions": [],
            "estructura": [], "color_ref": None, "con_audio": False, "origen": "automática (%s)" % (base or "programa"),
            "base": base or "", "base_de": musica, "mov": getattr(plantilla_ref, "MOV_V", 1),
            "musica_hasta": float(dur), "musica_hasta_de": None}


def _al_dia(nombre, base_de):
    try:
        with open(os.path.join(carpeta(nombre), "info.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False
    return (d.get("auto_v") == AUTO_V and d.get("base_de") == base_de
            and os.path.isfile(os.path.join(carpeta(nombre), "musica.m4a")))


PORTADA_V = 4                    # (1.9.96) al subirlo se rehacen solo las portadas (2: el tiempo; 3: la etiqueta)


def _portada(origen, destino, nombre, vertical, log=_log_nada, dur=None):
    """(1.9.96, la persona: las tarjetas de «¿Qué tráiler horizontal sale?» con la MISMA portada) Portada propia: la de
    la plantilla de donde sale la música, oscura y difusa, con «AUTOMÁTICA», el número grande y la duración. Sin Pillow
    o sin portada de origen, fondo liso. True si quedó."""
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
        ancho, alto = (540, 960) if vertical else (960, 540)
        try:
            im = Image.open(origen).convert("RGB")
            r = max(ancho / im.width, alto / im.height)
            im = im.resize((max(ancho, round(im.width * r)), max(alto, round(im.height * r))), Image.LANCZOS)
            x, y = (im.width - ancho) // 2, (im.height - alto) // 2
            im = im.crop((x, y, x + ancho, y + alto)).filter(ImageFilter.GaussianBlur(7))
            im = Image.blend(im, Image.new("RGB", im.size, (8, 10, 14)), 0.62)
        except Exception:
            im = Image.new("RGB", (ancho, alto), (16, 18, 24))
        d = ImageDraw.Draw(im)
        oro, blanco = (227, 194, 122), (244, 246, 247)

        def letra(archivo, tam):
            try:
                return ImageFont.truetype(os.path.join(rutas.FUENTES, archivo), tam)
            except OSError:
                return ImageFont.load_default()
        m = round(min(ancho, alto) * 0.06)
        d.rectangle((m, m, ancho - m - 1, alto - m - 1), outline=oro, width=2)
        numero = nombre.split()[-1] if nombre.split()[-1].isdigit() else ""
        cx, cy = ancho / 2, alto / 2
        f_chica, f_num = letra("Montserrat-SemiBold.ttf", round(alto * (0.034 if vertical else 0.06))), \
            letra("Montserrat-Bold.ttf", round(alto * (0.30 if vertical else 0.31)))
        arriba = "A U T O M Á T I C A"
        if not vertical and nombre.upper() in ORDEN_H and solo_h():     # (8-dic noche) arriba, su nombre: así la
            arriba = " ".join(titulo(nombre).upper())                   # página no lo escribe encima de la portada
        d.text((cx, cy - alto * (0.17 if vertical else 0.30)), arriba, font=f_chica, fill=oro, anchor="mm")
        grande = numero or "A"
        if not vertical:                         # (8-dic noche, la persona: «las portadas de las plantillas
            s = float(dur or DUR_HORIZONTAL)     # horizontales, que sea el tiempo»): lo que dura, en grande
            grande = "%d MIN" % round(s / 60.0) if abs(s - 60.0 * round(s / 60.0)) <= 3.0 \
                else "%d:%02d" % (int(s) // 60, int(s) % 60)
            grande = GRANDE_H.get(nombre.upper(), grande)
        d.text((cx, cy), grande, font=f_num, fill=blanco, anchor="mm")
        abajo = "1 MIN · VERTICAL" if vertical else "%d MIN · HORIZONTAL" % max(1, round(float(dur or DUR_HORIZONTAL) / 60.0))
        if vertical and dur and float(dur) < DUR_VERTICAL - 5:     # (8-dic) la que dura lo que su canción
            abajo = "%d S · VERTICAL" % round(float(dur))
        if not vertical:                         # (8-dic noche) abajo, su nombre en la ventana
            abajo = (etiqueta(nombre) or ("Con voz original" if nombre.upper() in LARGAS else "Horizontal")).upper()
        d.text((cx, cy + alto * (0.17 if vertical else 0.30)), abajo, font=f_chica, fill=blanco, anchor="mm")
        tmp = destino + ".tmp"
        im.save(tmp, "JPEG", quality=88)
        rutas.reemplazar(tmp, destino)
        return True
    except Exception as ex:
        log("Aviso: la portada de «%s» no se pudo hacer (%s)." % (nombre, ex))
        return False


def _portada_al_dia(nombre, vertical, portada, log):
    """Las ya hechas con la portada copiada de otra plantilla: solo la portada nueva (sin rehacer la música)."""
    ruta_i = os.path.join(carpeta(nombre), "info.json")
    try:
        with open(ruta_i, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("portada_v") == PORTADA_V:
            return
        _portada(portada, os.path.join(carpeta(nombre), "portada.jpg"), nombre, vertical, log, d.get("dur"))
        d["portada_v"] = PORTADA_V              # aunque falle (sin Pillow): no se reintenta en cada arranque
        with open(ruta_i + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(ruta_i + ".tmp", ruta_i)
    except (OSError, ValueError):
        pass


FINAL_ECO_S = 3.0                # donde la imagen empieza a irse a negro (armar_ref.FINAL_NEGRO_S)
SIN_ECO = os.path.join("_sin_eco", "musica.m4a")     # (en su subcarpeta, como PENDIENTE: ver ahí por qué)


def _final_al_dia(nombre, log):
    """(23-dic, mejora 2708) El final de su música en un golpe y con su cola de eco (musica_cristiana.cerrar), también en las
    ya hechas: los cortes no cambian (su ritmo se midió antes). La de antes queda al lado (SIN_ECO) y vuelve si se apaga
    la mejora. La canción fija que pidió la persona acaba como ella acaba."""
    c = carpeta(nombre)
    ruta_i, musica, antes = (os.path.join(c, x) for x in ("info.json", "musica.m4a", SIN_ECO))
    try:
        with open(ruta_i, encoding="utf-8") as f:
            d = json.load(f)
        quiere = _mejora(2708) and not d.get("fija")
        if not d.get("automatico") or bool(d.get("eco")) == quiere or d.get("musica_hasta_de") != os.path.getsize(musica):
            return
        if quiere:
            os.makedirs(os.path.dirname(antes), exist_ok=True)
            copia = "%s.%d.tmp" % (antes, os.getpid())
            shutil.copyfile(musica, copia)
            if os.path.getsize(copia) != d["musica_hasta_de"]:      # otra preparación a la vez ya la cambió: la de antes
                os.remove(copia)                                    # (la buena) no se pisa
                return
            os.replace(copia, antes)
            import musica_cristiana
            if not musica_cristiana.cerrar(musica, float(d["dur"]), (d.get("ritmo") or {}).get("golpes"), FINAL_ECO_S, log):
                return
        else:
            os.replace(antes, musica)
        d["eco"], d["musica_hasta_de"] = quiere, os.path.getsize(musica)
        with open(ruta_i + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(ruta_i + ".tmp", ruta_i)
    except (OSError, ValueError, KeyError, TypeError) as ex:
        log("Aviso: el final de la música de «%s» se queda como estaba (%s)." % (nombre, ex))


PULSOS = os.path.join(rutas.ANALISIS, "pulso_canciones.json")
_pulsos_mem = {}


def _pulsos():
    """(8-dic, VISTO en la prueba BODA-19: en CADA armado AUTOMATICO 1 volvía a convertir y medir las mismas 3
    canciones flojas, «casi no marca el ritmo», 3-5 s cada una: lo flojo no se guardaba) lo medido de cada canción
    (base_de|hasta|dur|AUTO_V -> pulso), guardado: la que ya se midió floja no se vuelve a medir."""
    if not _pulsos_mem:
        try:
            with open(PULSOS, encoding="utf-8") as f:
                _pulsos_mem.update(json.load(f) or {})
        except (OSError, ValueError):
            pass
        _pulsos_mem.setdefault("_", 1)
    return _pulsos_mem


def _anotar_pulso(clave, pul):
    _pulsos()[clave] = round(float(pul), 3)
    try:
        os.makedirs(os.path.dirname(PULSOS), exist_ok=True)
        with open(PULSOS + ".tmp", "w", encoding="utf-8") as f:
            json.dump(_pulsos_mem, f, ensure_ascii=False)
        os.replace(PULSOS + ".tmp", PULSOS)
    except OSError:
        pass


def _pulso_guardado(nombre):
    try:
        with open(os.path.join(carpeta(nombre), "info.json"), encoding="utf-8") as f:
            return float((json.load(f).get("ritmo") or {}).get("pulso") or 0.0)
    except (OSError, ValueError, TypeError):
        return 0.0


def _solo_cortes(nombre, base_de, vertical, intro_fotos, log):
    """(16-dic, AUTO_V 7) La misma canción, ya hecha con una versión de antes que guarda su ritmo entero: solo se
    rehacen los cortes (planos_al_golpe con el ritmo guardado), sin volver a convertir ni medir la música. True si
    quedó al día."""
    c = carpeta(nombre)
    try:
        with open(os.path.join(c, "info.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False
    r = d.get("ritmo") or {}
    if (not d.get("automatico") or d.get("base_de") != base_de or int(d.get("auto_v") or 0) < AUTO_V_RITMO
            or not os.path.isfile(os.path.join(c, "musica.m4a")) or not r.get("golpes")
            or len(r.get("acentos") or []) != len(r["golpes"]) or not d.get("dur")):
        return False
    try:
        planos = _planear(r, float(d["dur"]), CORTE_VERTICAL if vertical else CORTE_HORIZONTAL, intro_fotos,
                          semilla=sum(ord(ch) for ch in nombre))
    except Exception as ex:
        log("  «%s»: sin rehacer los cortes (%s): se hace entera." % (nombre, ex))
        return False
    if not planos:
        return False
    d["planos"], d["auto_v"] = planos, AUTO_V
    tmp = os.path.join(c, "info.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(c, "info.json"))
    log("Plantilla automática «%s»: %d planos rehechos al ritmo de su canción (la música no cambia)." % (
        nombre, len(planos)))
    return True


def _hacer(nombre, vertical, dur, origen, hasta, base, portada, log, intro_fotos=0, pulso_min=0.0, fija=False,
           partes=None):
    """"hecha", "ya" (estaba al día), "flojo" (sus golpes casi no se oyen: pulso < pulso_min; nada se guarda) o None
    (su canción no sirve: no se pudo hacer la música)."""
    c = carpeta(nombre)
    base_de = "%s|%s|%d" % (base or "", os.path.basename(origen), os.path.getsize(origen))
    if _al_dia(nombre, base_de):
        if pulso_min and _pulso_guardado(nombre) < pulso_min:
            return "flojo"
        _portada_al_dia(nombre, vertical, portada, log)
        _final_al_dia(nombre, log)
        return "ya"
    if _solo_cortes(nombre, base_de, vertical, intro_fotos, log):
        if pulso_min and _pulso_guardado(nombre) < pulso_min:
            return "flojo"
        _portada_al_dia(nombre, vertical, portada, log)
        _final_al_dia(nombre, log)
        return "hecha"
    try:                                       # una carpeta de la persona con ese nombre NUNCA se pisa
        with open(os.path.join(c, "info.json"), encoding="utf-8") as f:
            if not json.load(f).get("automatico"):
                log("Aviso: ya hay una plantilla «%s» tuya: la automática no se hace." % nombre)
                return "ya"
    except (OSError, ValueError):
        pass
    clave_p = "%s|%s|%s|%s" % (base_de, hasta, dur, AUTO_V)
    if pulso_min:                              # (8-dic) ya medida floja en otro armado: ni se convierte ni se mide
        pg = _pulsos().get(clave_p)
        if pg is not None and pg < pulso_min:
            return "flojo"
    log("Plantilla automática «%s»: %s (%s)…" % (nombre, "música de la plantilla «%s»" % base if base
                                                 else "canción «%s»" % os.path.basename(origen),
                                                 ("vertical %.0f s" % dur if dur < DUR_VERTICAL - 5
                                                  else "vertical 1 min") if vertical
                                                 else "horizontal %d:%02d" % (int(dur) // 60, int(dur) % 60)))
    os.makedirs(c, exist_ok=True)
    musica = os.path.join(c, "musica.m4a")
    # (8-dic) se prueba aparte: una canción que no sirve no pisa la música de la plantilla que ya estaba hecha
    # (21-dic, VISTO probando la página Vertical: dos preparaciones de AUTOMATICO 1 a la vez —la ventana lanzaba otra
    # cada vez que se abría la página— chocaban en «musica_prueba.m4a» con WinError 32 y la plantilla no se hacía con
    # ninguna canción) una prueba POR proceso e hilo: nunca la pisa otra
    import threading
    prueba = os.path.join(c, "musica_prueba_%d_%d.m4a" % (os.getpid(), threading.get_ident() % 100000))
    try:
        if not _hacer_musica(origen, hasta, dur, prueba, log, alargar=not fija):
            return None
        golpes, compases, subida = _ritmo(prueba, dur)
        if len(golpes) < 16:
            log("Aviso: «%s» sin golpes medidos: cortes parejos." % nombre)
        try:
            fuerza = acentos(prueba, golpes) if golpes else []
        except Exception:
            fuerza = []
        pul = pulso(fuerza)
        if fuerza:
            _anotar_pulso(clave_p, pul)
        if pulso_min and fuerza and pul < pulso_min:
            log("  «%s»: la canción «%s» casi no marca el ritmo (golpes %.1f < %.1f): otra." % (
                nombre, base or os.path.basename(origen), pul, pulso_min))
            return "flojo"
        pendiente = False
        try:
            rutas.reemplazar(prueba, musica)
        except PermissionError:
            # (8-dic, VISTO: «Acceso denegado» al rehacer AUTOMATICO 1; Restart Manager: lo tenía abierto DaVinci Resolve)
            # el proyecto del evento anterior sigue abierto en DaVinci con esta música: la nueva queda al lado y se
            # pone cuando el armado cierra ese proyecto para rehacerlo (aplicar_pendientes, desde motor). Desde el
            # 8-dic DaVinci recibe una copia (armar_ref._musica_para_davinci): esto queda para la música de antes
            os.makedirs(os.path.join(c, PENDIENTE), exist_ok=True)
            rutas.reemplazar(prueba, os.path.join(c, MUSICA_NUEVA))
            pendiente = True
    finally:
        try:
            if os.path.isfile(prueba):
                os.remove(prueba)               # la prueba es nuestra (nunca material de la persona)
        except OSError:
            pass
    corte = CORTE_VERTICAL if vertical else CORTE_HORIZONTAL
    ritmo_p = _ritmo_partes(partes, dur) if partes else []      # (mejora 2364) la mezcla: cada parte con su ritmo
    if ritmo_p:
        planos = _planear({"partes": ritmo_p}, dur, corte, intro_fotos, semilla=sum(ord(ch) for ch in nombre))
    else:
        planos = planos_al_golpe(golpes, compases, subida, dur, corte, intro_fotos,
                                 semilla=sum(ord(ch) for ch in nombre), acentos_=fuerza)
    info = _info_base(nombre, vertical, dur, planos, base, base_de)
    info["musica_hasta_de"] = os.path.getsize(os.path.join(c, MUSICA_NUEVA) if pendiente else musica)
    if fija:
        info["fija"] = True                     # (8-dic) la canción que pidió la persona: dura lo que ella dure
    try:                                        # (8-dic) cuánto dura la canción sola (si no llega, se alargó)
        info["cancion_s"] = round(float(hasta or 0) or _durar(origen), 1)
    except Exception:
        pass
    info["ritmo"] = {"golpes": [round(g, 3) for g in golpes], "compases": [round(c, 3) for c in compases],
                     "subida": subida,                  # (7-dic) para replanear con el material de cada evento
                     "acentos": fuerza, "pulso": pul}   # (8-dic) qué tanto se oye cada golpe
    if ritmo_p:
        info["ritmo"]["partes"] = ritmo_p
    try:
        if _portada(portada, os.path.join(c, "portada.jpg"), nombre, vertical, log, dur):
            info["portada_v"] = PORTADA_V
        elif portada and os.path.isfile(portada):
            shutil.copyfile(portada, os.path.join(c, "portada.jpg"))
    except OSError:
        pass
    tmp = os.path.join(c, "info.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    if pendiente:
        os.replace(tmp, os.path.join(c, INFO_NUEVA))
        log("  «%s» lista (%d planos), pero DaVinci tiene abierta su música: se pone al rehacer el proyecto." % (
            nombre, len(planos)))
        return "hecha"
    os.replace(tmp, os.path.join(c, "info.json"))
    _final_al_dia(nombre, log)
    log("  «%s» lista: %d planos al golpe de su canción%s." % (
        nombre, len(planos), " (%d fotos en la intro)" % intro_fotos if intro_fotos else ""))
    return "hecha"


PENDIENTE = "_nueva"              # subcarpeta (un .m4a suelto en la carpeta sería «la canción completa» de la persona)
MUSICA_NUEVA = os.path.join(PENDIENTE, "musica.m4a")
INFO_NUEVA = os.path.join(PENDIENTE, "info.json")


def aplicar_pendientes(log=_log_nada, espera=0.0):
    """(8-dic) Las automáticas que quedaron hechas al lado (MUSICA_NUEVA + INFO_NUEVA) porque DaVinci tenía abierta
    su música: se ponen ahora (la música primero; si sigue abierta, quedan para la próxima). Devuelve cuántas."""
    import time
    n = 0
    for nombre in TODAS:
        c = carpeta(nombre)
        nueva_m, nueva_i = os.path.join(c, MUSICA_NUEVA), os.path.join(c, INFO_NUEVA)
        if not (os.path.isfile(nueva_m) and os.path.isfile(nueva_i)):
            continue
        hasta = time.time() + espera          # (8-dic) recién cerrado el proyecto, DaVinci puede tardar en soltarla
        while True:
            try:
                rutas.reemplazar(nueva_m, os.path.join(c, "musica.m4a"))
                break
            except OSError:
                if time.time() >= hasta:
                    break
                time.sleep(1.0)
        if os.path.isfile(nueva_m):
            continue
        try:
            os.replace(nueva_i, os.path.join(c, "info.json"))
        except OSError:
            continue
        try:
            os.rmdir(os.path.join(c, PENDIENTE))
        except OSError:
            pass
        n += 1
        log("Plantilla automática «%s» puesta al día (su música ya no estaba abierta en DaVinci)." % nombre)
    return n


def _plantilla(nombre):
    """La plantilla (de fábrica o de la persona, nunca una automática) con ese nombre y su musica.m4a, o None."""
    import plantilla_ref
    for p in plantilla_ref.lista(todas=True):
        if (str(p.get("nombre") or "").strip().upper() == nombre.upper() and not p.get("automatico")
                and os.path.isfile(os.path.join(p.get("carpeta") or "", "musica.m4a"))):
            return p
    return None


def _hacer_fija(nombre, log):
    """(8-dic) AUTOMATICO n con la canción de SU plantilla (MUSICA_FIJA), del largo de la canción. "hecha", "ya" o None
    (no está esa plantilla o su música no sirve: se elige sola, como antes)."""
    b = _plantilla(MUSICA_FIJA.get(nombre) or "")
    if not b:
        if MUSICA_FIJA.get(nombre):
            log("Aviso: «%s» sin la plantilla «%s» (su canción): se elige otra." % (nombre, MUSICA_FIJA[nombre]))
        return None
    origen, hasta = _cancion_de_plantilla(b, log)
    if os.path.basename(origen) != "musica.m4a":   # la completa que dejó la persona: lo que suena en la plantilla
        origen, hasta = os.path.join(b["carpeta"], "musica.m4a"), None
    largo = float(hasta or 0) or _durar(origen)
    if largo < DUR_MIN_V:
        log("Aviso: la canción de «%s» dura %.0f s: muy corta para «%s»." % (b["nombre"], largo, nombre))
        return None
    dur = round(min(largo, DUR_MAX_V), 2)
    return _hacer(nombre, True, dur, origen, dur, b["nombre"], os.path.join(b["carpeta"], "portada.jpg"), log,
                  fija=True)


def _hacer_fija_h(nombre, log, tipo_evento=None):
    """(8-dic) Una horizontal automática con la canción de SU plantilla (MUSICA_FIJA_H), tal como suena en ella y del
    largo de esa canción; la intro, de fotos (INTRO_FOTOS) y ninguna foto después. "hecha", "ya" o None."""
    b = _plantilla(MUSICA_FIJA_H.get(nombre) or "")
    if not b:
        log("Aviso: «%s» sin la plantilla «%s» (su canción): no se hace." % (nombre, MUSICA_FIJA_H.get(nombre)))
        return None
    origen = os.path.join(b["carpeta"], "musica.m4a")
    base_n = b["nombre"]
    if _cristiana():                             # (mejora 2393) otra canción del estilo cristiano, no la de la plantilla
        otra, _h = _cancion_horizontal(tipo_evento, log, saltar=1)
        if not otra:
            log("Aviso: «%s» sin canción del estilo cristiano: no se hace." % nombre)
            return None
        origen, base_n = otra, ""
    largo = _durar(origen)
    if largo < DUR_MIN_H:
        log("Aviso: la canción de «%s» dura %.0f s: muy corta para «%s»." % (b["nombre"], largo, nombre))
        return None
    dur = round(min(largo, DUR_MAX_H), 2)
    cambio, hasta, partes = None, dur, None
    if _mejora(2364) and not una_cancion(nombre):    # (18-dic) su canción y, al final, la fiesta (como la Horizontal 1)
        fiesta = _fiesta_horizontal(tipo_evento)
        if fiesta:
            epica = origen
            mezcla, cambio = _mezcla_con_fiesta(origen, fiesta, dur, os.path.join(carpeta(nombre), "_mezcla"), log,
                                                nombre=nombre)
            if mezcla:
                origen, hasta = mezcla, None
                partes = _partes_mezcla(epica, fiesta, cambio, dur)
            else:
                cambio = None
    r = _hacer(nombre, False, dur, origen, hasta, base_n, os.path.join(b["carpeta"], "portada.jpg"), log,
               intro_fotos=INTRO_FOTOS, fija=True, partes=partes)
    _poner_fiesta_desde(nombre, cambio)
    return r


def _base_anterior(nombre):
    """La plantilla de fábrica de la que salió la vez pasada (para no cambiarle la canción si sigue sirviendo)."""
    try:
        with open(os.path.join(carpeta(nombre), "info.json"), encoding="utf-8") as f:
            return json.load(f).get("base") or ""
    except (OSError, ValueError):
        return ""


def preparar(log=print, tipo_evento=None):
    """Hace (o deja como están) AUTOMATICO 1-3 y las PLANTILLAS 4 y 5. Devuelve cuántas hizo. Nunca borra nada."""
    hechas = 0
    try:
        aplicar_pendientes(log)                  # (8-dic) las que quedaron al lado la vez pasada
    except Exception:
        pass
    try:
        bases = _bases_verticales()
    except Exception as ex:
        log("Aviso: plantillas automáticas sin las verticales de fábrica (%s)." % ex)
        bases = []
    # cada AUTOMATICO con la canción de una plantilla distinta; la que no se puede llevar a 1 min (muy corta y con
    # pocos golpes para alargarla: VISTO con BODA 9, 32 s) se salta y va la siguiente
    if tipo_evento is None:
        try:
            import motor
            tipo_evento = motor.leer_estado().get("tipo_evento", "xv")
        except Exception:
            tipo_evento = "xv"
    fijas = {v.upper() for v in MUSICA_FIJA.values()}
    libres = [b for b in bases if b["nombre"].upper() not in fijas]   # la canción de una no va a otra
    programa = None                              # (8-dic) las canciones completas del programa, al pedirlas
    try:
        with _sin_cristiana_h():                  # (mejora 2502) su canción de siempre: el armado no cambia
            origen_h, hasta_h = _cancion_horizontal(tipo_evento, log)
    except Exception:
        origen_h, hasta_h = None, None
    flojas_vistas = set()                        # (8-dic) las ya medidas flojas no se vuelven a medir
    cristiana = _cristiana()                     # (mejora 2393) solo canciones del estilo cristiano
    if cristiana:
        libres = []
        log("Música cristiana: las plantillas automáticas se hacen con las canciones de ese estilo.")
    for k_v, nombre in enumerate(VERTICALES):
        try:                                     # (8-dic) primero la canción que la persona le puso a cada una
            r = None if cristiana else _hacer_fija(nombre, log)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Aviso: «%s» con su canción («%s») no se pudo (%s)." % (nombre, MUSICA_FIJA.get(nombre), ex))
            r = None
        if r:
            hechas += r == "hecha"
            libres = [b for b in libres if b["nombre"].upper() != MUSICA_FIJA[nombre].upper()]
            continue
        antes = _base_anterior(nombre)
        orden = sorted(libres, key=lambda b: b["nombre"] != antes)
        hecha = False
        flojas = []                              # (8-dic) las que casi no marcan el ritmo: solo si no hay otra
        for b in orden:
            try:
                origen, hasta = _cancion_de_plantilla(b, log)
                if (float(hasta or 0) or _durar(origen)) < CANCION_MIN_V:
                    continue                     # (8-dic) no llena el minuto: se alargaría consigo misma
                portada_b = os.path.join(b["carpeta"], "portada.jpg")
                r = "flojo" if origen in flojas_vistas else _hacer(
                    nombre, True, DUR_VERTICAL, origen, hasta, b["nombre"], portada_b, log, pulso_min=PULSO_MIN)
            except rutas.Detenido:
                raise
            except Exception as ex:
                log("Aviso: «%s» con la música de «%s» no se pudo (%s)." % (nombre, b["nombre"], ex))
                r = None
            if r == "flojo":
                flojas_vistas.add(origen)
                flojas.append((b, (origen, hasta, b["nombre"], portada_b)))
                continue
            libres.remove(b)
            if r:
                hechas += r == "hecha"
                hecha = True
                break
        if hecha:
            continue
        if programa is None:
            try:
                programa = _canciones_programa(tipo_evento)
            except Exception as ex:
                log("Aviso: sin canciones del programa para las automáticas (%s)." % ex)
                programa = []
            if origen_h and origen_h in programa:    # (8-dic) la del horizontal, en una vertical solo si no hay otra
                programa.remove(origen_h)
                programa.append(origen_h)
        portada = os.path.join(bases[k_v % len(bases)]["carpeta"], "portada.jpg") if bases else None
        for ruta in list(programa):
            try:
                r = "flojo" if ruta in flojas_vistas else _hacer(
                    nombre, True, DUR_VERTICAL, ruta, None, "", portada, log, pulso_min=PULSO_MIN)
            except rutas.Detenido:
                raise
            except Exception as ex:
                log("Aviso: «%s» con la canción «%s» no se pudo (%s)." % (nombre, os.path.basename(ruta), ex))
                r = None
            if r == "flojo":
                flojas_vistas.add(ruta)
                flojas.append((None, (ruta, None, "", portada)))
                continue
            if not r:                            # (8-dic) falló esta carpeta, no la canción: queda para las otras
                continue
            programa.remove(ruta)
            if r:
                hechas += r == "hecha"
                hecha = True
                break
        for b, (origen, hasta, base_n, portada_b) in flojas:   # ninguna marca el ritmo: la primera que se pueda
            if hecha:
                break
            try:
                r = _hacer(nombre, True, DUR_VERTICAL, origen, hasta, base_n, portada_b, log)
            except rutas.Detenido:
                raise
            except Exception:
                r = None
            if r:
                hechas += r == "hecha"
                hecha = True
                if b is not None and b in libres:
                    libres.remove(b)
                elif b is None and origen in programa:
                    programa.remove(origen)
        if not hecha:
            log("Aviso: no quedan canciones de 1 min para «%s»." % nombre)
    try:
        origen, hasta = origen_h, hasta_h
        if origen:
            import plantilla_ref
            p2 = next((p for p in plantilla_ref.lista(todas=True) if p.get("seccion") == "trailer"
                       and os.path.isfile(os.path.join(p.get("carpeta") or "", "portada.jpg"))), None)
            cambio, partes = None, None
            if _mejora(2364):                    # (18-dic) la épica y, al final, la fiesta
                with _sin_cristiana_h():
                    fiesta = _fiesta_horizontal(tipo_evento)
                if fiesta:
                    epica = origen
                    mezcla, cambio = _mezcla_con_fiesta(origen, fiesta, DUR_HORIZONTAL,
                                                        os.path.join(carpeta(HORIZONTAL), "_mezcla"), log)
                    if mezcla:
                        origen, hasta = mezcla, None
                        partes = _partes_mezcla(epica, fiesta, cambio, DUR_HORIZONTAL)
                    else:
                        cambio = None
            hechas += _hacer(HORIZONTAL, False, DUR_HORIZONTAL, origen, hasta, "",
                             os.path.join(p2["carpeta"], "portada.jpg") if p2 else None, log,
                             intro_fotos=INTRO_FOTOS, partes=partes) == "hecha"
            _poner_fiesta_desde(HORIZONTAL, cambio)
        else:
            log("Aviso: «%s» sin canción del programa para 3 min." % HORIZONTAL)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo preparar «%s» (%s)." % (HORIZONTAL, ex))
    for nombre in MUSICA_FIJA_H:                 # (8-dic) las horizontales con la canción de una plantilla
        try:
            with _sin_cristiana_h():             # (mejora 2502) con su canción: la cristiana va al armar
                hechas += _hacer_fija_h(nombre, log, tipo_evento) == "hecha"
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Aviso: no se pudo preparar «%s» (%s)." % (nombre, ex))
    for nombre, version in DEL_PROGRAMA.items():  # (8-dic) las de 15 y 30 min: el video largo del programa (y la 0)
        try:
            hechas += _hacer_larga(nombre, version, log) == "hecha"
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Aviso: no se pudo preparar «%s» (%s)." % (nombre, ex))
    return hechas


def _larga_al_dia(nombre, version):
    """None = no hay nada; False = es de la persona (nunca se pisa); True = hecha y al día; "vieja" = hay que rehacerla."""
    c = carpeta(nombre)
    try:
        with open(os.path.join(c, "info.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not d.get("automatico"):
        return False
    if d.get("motor") == version and d.get("larga_v") == LARGA_V and d.get("portada_v") == PORTADA_V \
            and os.path.isfile(os.path.join(c, "portada.jpg")):
        return True
    return "vieja"


def _hacer_larga(nombre, version, log=_log_nada):
    """(8-dic) TRAILER PLANTILLA 6 / 7: solo su tarjeta (info.json + portada), sin música propia ni huecos: la arma el
    motor de video largo (motor.plantillas_de_motor). "hecha" o "ya"."""
    estado = _larga_al_dia(nombre, version)
    if estado is False:
        log("Aviso: ya hay una plantilla «%s» tuya: la automática no se hace." % nombre)
        return "ya"
    if estado is True:
        return "ya"
    c = carpeta(nombre)
    dur = LARGA_S[version]
    minutos = int(round(dur / 60.0))
    os.makedirs(c, exist_ok=True)
    info = _info_base(nombre, False, dur, [], "", "larga|%s|%s" % (version, LARGA_V))
    info.update({"seccion": "trailer" if nombre in MOTOR_H else "largo", "motor": version, "larga_v": LARGA_V,
                 "con_audio": True, "origen": "automática (el video de %d min del programa)" % minutos})
    if nombre in MOTOR_H:                        # (18-dic) la 0: el de 1 min, con los tráilers
        info["origen"] = "automática (el video de 1 min del programa: intro de fotos, su canción y la fiesta al final)"
    if version == "pelicula":                    # (mejora 2001) dura lo que dé el material
        info["origen"] = "automática (la película del programa: 10-20 min, lo que dé el material)"
    origen = None
    try:
        import plantilla_ref
        p = next((p for p in plantilla_ref.lista(todas=True)
                  if p.get("seccion") == "trailer" and not p.get("automatico")
                  and os.path.isfile(os.path.join(p.get("carpeta") or "", "portada.jpg"))), None)
        origen = os.path.join(p["carpeta"], "portada.jpg") if p else None
    except Exception:
        pass
    _portada(origen, os.path.join(c, "portada.jpg"), nombre, False, log, dur)
    info["portada_v"] = PORTADA_V                # aunque falle (sin Pillow): no se reintenta en cada arranque
    tmp = os.path.join(c, "info.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(c, "info.json"))
    _VERSION_LARGA.pop(nombre, None)
    log("  «%s» lista: %s del programa%s." % (
        nombre, "la película (10-20 min)" if version == "pelicula" else "el video de %d min" % minutos,
        "" if nombre in MOTOR_H else ", con la voz original de los momentos importantes"))
    return "hecha"


_VERSION_LARGA = {}               # nombre -> (fecha de su info.json, versión): la ventana lo pregunta seguido


def version_larga(nombre):
    """«15min» / «30min» si esa plantilla es una LARGA del programa (info «motor»); '' si no lo es o si la carpeta con
    ese nombre es de la persona."""
    if nombre not in DEL_PROGRAMA:
        return ""
    ruta = os.path.join(carpeta(nombre), "info.json")
    try:
        fecha = os.path.getmtime(ruta)
    except OSError:
        # (18-dic) la tarjeta aún no está hecha (la primera vez la hace preparar, que va DESPUÉS de decidir las versiones
        # al armar): las del programa piden su versión igual; una carpeta de la persona con ese nombre ya existiría
        return DEL_PROGRAMA.get(nombre, "") if not os.path.isdir(carpeta(nombre)) else ""
    tengo = _VERSION_LARGA.get(nombre)
    if tengo and tengo[0] == fecha:
        return tengo[1]
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        v = str(d.get("motor") or "") if d.get("automatico") else ""
    except (OSError, ValueError):
        v = ""
    _VERSION_LARGA[nombre] = (fecha, v)
    return v


_GENERADOS = {"info.json", "musica.m4a", "portada.jpg"}


def limpiar_copias(log=print):
    """(1.9.96, la persona vio «Horizontal 4» y «Horizontal 5» repetidas en «¿Qué tráiler horizontal sale?») Hasta la
    1.9.95, plantilla_ref.renombrar_todas pasaba AUTOMATICO n a «BODA n» / «HORIZONTAL n» en CADA arranque y preparar
    las volvía a hacer: copias sueltas (y ~20 s de ffmpeg al abrir). Se quitan las copias que son SOLO lo que el programa
    generó (info.json automático + musica.m4a + portada.jpg; nada de la persona) y lo marcado vuelve a la original.
    Devuelve {copia: original}."""
    import plantilla_ref
    base = plantilla_ref.carpeta()
    try:
        nombres = os.listdir(base)
    except OSError:
        return {}
    propias = set(TODAS) | set(DEL_PROGRAMA)
    cambios = {}
    for n in sorted(nombres):
        c = os.path.join(base, n)
        if n in propias or not os.path.isdir(c):
            continue
        try:
            with open(os.path.join(c, "info.json"), encoding="utf-8") as f:
                d = json.load(f)
            hay = os.listdir(c)
        except (OSError, ValueError):
            continue
        if not d.get("automatico") or any(os.path.isdir(os.path.join(c, x)) for x in hay) \
                or any(x not in _GENERADOS and not x.endswith(".tmp") for x in hay):
            continue
        if d.get("vertical", True):
            misma = [v for v in VERTICALES if _base_anterior(v) and _base_anterior(v) == d.get("base")]
            original = misma[0] if misma else VERTICALES[0]
        elif n == PELICULA_H or n in RETIRADAS:                    # (mejora 2001 apagada) la tarjeta de la película se quita y desmarca
            original = None
        else:
            original = HORIZONTAL
        try:
            shutil.rmtree(c)
            cambios[n] = original
        except OSError as ex:
            log("Aviso: no se pudo quitar la copia «%s» de una plantilla automática (%s)." % (n, ex))
    if not cambios:
        return cambios
    try:                                       # lo marcado: la original, una vez y en el lugar de la copia
        import motor
        with motor._CANDADO_ESTADO:
            est = motor.leer_estado()
            for k in ("plantillas_ref", "plantillas_trailer", "plantillas_largas"):
                v = est.get(k)
                if not isinstance(v, list):
                    continue
                nv = []
                for x in v:
                    x = cambios.get(x, x)
                    if x in cambios.values() and x in nv:     # dos copias de la misma: la que sigue libre
                        libres = [o for o in (VERTICALES if x in VERTICALES else ()) if o not in nv and o not in v]
                        x = libres[0] if libres else None
                    if x and x not in nv:
                        nv.append(x)
                est[k] = nv
            motor.guardar_estado(est)
    except Exception as ex:
        log("Aviso: lo marcado de las plantillas automáticas no se pudo arreglar (%s)." % ex)
    log("Copias sueltas de las plantillas automáticas quitadas: %s." % ", ".join(
        "%s (= %s)" % (a, b or "quitada") for a, b in cambios.items()))
    return cambios


def faltan():
    """¿Falta alguna por hacer? (rápido: solo mira sus info.json; también si su portada es de antes de PORTADA_V)."""
    for n in TODAS:
        try:
            with open(os.path.join(carpeta(n), "info.json"), encoding="utf-8") as f:
                if json.load(f).get("portada_v") != PORTADA_V:
                    return True
        except (OSError, ValueError):
            return True
    for n, version in DEL_PROGRAMA.items():      # (8-dic) las de 15 y 30 min (una de la persona con ese nombre: nada)
        if _larga_al_dia(n, version) in (None, "vieja"):
            return True
    return False


DEFECTO_V = 1                    # al subirlo se vuelven a marcar (aunque la persona las haya quitado)


def esconder_viejas(est, lista):
    """(26-nov, la persona: «solo mostrar las 7») La PRIMERA vez, las plantillas de fábrica que sobraban y las viejas van a
    «plantillas_ocultas»; no se borra ningún archivo. NUNCA las automáticas ni las que subió la persona: (28-dic, la persona: «veo que
    eliminaste mis plantillas verticales») con los datos nuevos se hacen AUTOMATICO 1-3 y enseguida esto las escondía, así que en toda
    instalación nueva la página Vertical salía vacía. Las que quedaron escondidas así vuelven a verse. True si cambió `est`."""
    if not est.get("plantillas_solo7"):
        siete = {"PLANTILLA %d" % k for k in range(1, 8)} | set(TODAS) | {CORTA_H}
        ocultas = sorted(i["nombre"] for i in lista or [] if i.get("nombre") and not i.get("subida") and i["nombre"].upper() not in siete)
        est.update(plantillas_ocultas=ocultas, plantillas_solo7=True,
                   plantillas_ref=[n for n in est.get("plantillas_ref") or [] if n not in ocultas])
        return True
    ocultas = est.get("plantillas_ocultas") or []
    quedan = [n for n in ocultas if n not in TODAS and n != CORTA_H]       # (nadie las puede esconder a mano: solo fue aquel error)
    est["plantillas_ocultas"] = quedan
    return len(quedan) != len(ocultas)


def marcar_por_defecto(est):
    """(7-dic, la persona, tras ver las vistas previas: «ok, si ya está mejor, déjalos por default siempre») AUTOMATICO
    1-3 en las plantillas verticales y TRAILER PLANTILLA 4 en las de tráiler salen MARCADAS: una vez por DEFECTO_V (en
    estado «automaticas_defecto»), así lo que la persona desmarque después se respeta. Solo las que ya están hechas.
    Cambia `est` y devuelve si cambió algo (quien llama lo guarda)."""
    # (8-dic) y una automática NUEVA (la PLANTILLA 5) sale marcada UNA vez («automaticas_marcadas» = las que ya se
    # marcaron alguna vez): las de antes que la persona quitó no se vuelven a marcar
    ya = int(est.get("automaticas_defecto") or 0) >= DEFECTO_V
    marcadas = set(est.get("automaticas_marcadas") or ((VERTICALES + (HORIZONTAL,)) if ya else ()))
    nuevas = [n for n in TODAS + (CORTA_H,) if n not in marcadas and os.path.isfile(os.path.join(carpeta(n), "info.json"))]
    if not nuevas:
        return False
    ocultas = set(est.get("plantillas_ocultas") or [])
    for clave, nombres in (("plantillas_ref", VERTICALES), ("plantillas_trailer", (CORTA_H,) + HORIZONTALES)):
        lista = list(est.get(clave) or [])
        for n in nombres:
            if n in nuevas and n not in lista and n not in ocultas:
                lista.append(n)
        est[clave] = lista
    est["automaticas_defecto"] = DEFECTO_V
    est["automaticas_marcadas"] = sorted(marcadas | set(nuevas))
    return True


if __name__ == "__main__":
    preparar(print)
    import plantilla_ref
    for p in plantilla_ref.lista(todas=True):
        if p.get("automatico"):
            print("%-14s %5.1f s  %2d planos  %s  %s" % (p["nombre"], p["dur"], len(p["planos"]),
                                                       "vertical" if p.get("vertical") else "horizontal",
                                                       " ".join("%.1f" % x["dur"] for x in p["planos"])))

# -*- coding: utf-8 -*-
"""
musica_cristiana.py - (21-dic, mejora 2502; la persona: «sigue puliendo la música cristiana: sonará en todas las
plantillas horizontales manteniendo el armado, solo se reemplaza la música») Con «Música cristiana» encendida, una
plantilla HORIZONTAL de referencia (fábrica o de la persona, «Con plantilla») ya no suena con su canción: se arma IGUAL
(los mismos planos, cortes y largo) y debajo va una pista hecha a su medida con las canciones del estilo cristiano:

  - por su ESTRUCTURA (plantilla_ref.estructura): maquillaje e iglesia con la épica / romántica y, desde el CORTE donde
    empieza la fiesta que llega al final, la canción de FIESTA entrando de golpe en ese corte (cruce corto). Sin
    estructura, la fiesta entra en un corte hacia el último tercio (plantillas de 90 s o más).
  - cada canción suena a la velocidad que hace su compás igual al de la plantilla (hasta ±AJUSTE_MAX, con su tono) y
    arranca donde sus golpes caen en más cortes (cada centésima en BUSCA_COMPASES compases desde su primer golpe
    fuerte): el armado no cambia, la música se acomoda a él.
  - si una canción no llega, sigue otra del mismo papel (o vecino), cruzada en un corte; la última se apaga al final.
  - cada tramo, a la sonoridad (LUFS) de la canción original de la plantilla en ese tramo: la mezcla queda igual.
  - entre plantillas del mismo evento se reparten las canciones (musica_propia.usos_evento).

Horizontal 1 y 2 (automáticas) también: se preparan siempre con su canción de siempre (automaticas._sin_cristiana_h)
y aquí se cambia solo la música, con la fiesta desde su «fiesta_desde». AUTOMATICO 1-3 (verticales) se hacen con las
canciones cristianas (automaticas.preparar) y las del programa (1 min, película, largas) cambian cada canción por la
de su papel (musica_propia): aquí no se tocan. El archivo queda en
DATOS/analisis/musica_cristiana/<firma>.m4a (se reusa mientras no cambien la plantilla ni las canciones).
"""
import hashlib
import os
import subprocess

import rutas

VERSION = 6                      # al subirlo se rehacen las pistas
CARPETA = os.path.join(rutas.ANALISIS, "musica_cristiana")
CRUCE_S = 1.5                    # la que sale se apaga en esto, hasta el corte
PRE_S = 0.5                      # la que entra sube en esto, antes del corte
# (22-dic, mejoras 2540 y 2542; la persona, tras oír el tráiler del XV 13-dic: «el tráiler tiene un corte a otra música
# muy brusco y no lo difumina con un corte de otra toma», «con un eco reverb para que suene calidad, también en los
# últimos segundos». MEDIDO: la de fiesta entraba por su principio flojo, a -17…-29 dB contra los -13 de la que salía,
# y a mitad del vals: el corte de la plantilla unía dos tomas que se ven igual)
CRUCE_SALE_S = 2.4               # (2540) la que sale se apaga en esto…
CRUCE_PASA_S = 0.5               # …y acaba de apagarse esto DESPUÉS del corte, debajo de la que entra
CRUCE_ENTRA_S = 2.0              # la que entra sube en esto hasta el corte (la subida hacia su golpe)
CORTE_VISTO_S = 9.0              # el cambio de canción se corre hasta esto para caer en un corte que SE VE
# (22-dic, VISTO en la hoja del armado del XV 13-dic: el cambio caía en el 120,1 s entre dos trozos del MISMO baile —toma
# 025 > 023, CLIP 0,857 y DINOv2 0,796: por un pelo «no se ven igual»— y seguía sin notarse) antes que eso, el corte
# donde empieza OTRA escena (otro sitio u otro momento: ahí, el dron > el baile del 105,7 s), aunque quede más lejos
CORTE_ESCENA_S = 16.0
FUERZA_BUSCA_S = 150.0           # «ya suena con fuerza» se busca en lo primero de la canción:
FUERZA_VENTANA_S = 8.0           # el primer momento desde el que lo que sigue (esto)…
FUERZA_BAJO_DB = 3.5             # …suena a menos de esto de su nivel alto (percentil 80)
ECO_TOMA_S = 1.0                 # lo último que suena antes del corte entra al eco…
ECO_COLA_S = 3.2                 # …que queda sonando esto, con su reverberación, debajo de la que entra
ECO_PULSO_S = (0.34, 0.68)       # el eco repite al pulso de la canción (dentro de esto: su mitad o su doble si no cabe)
ECO_TOMAS = 8                    # repeticiones como mucho
ECO_PRIMERA_DB = -2.5            # la primera repetición, a esto de lo que sonó…
ECO_CAE_DB_S = 5.5               # …y cada una más baja: esto por segundo como poco (la última, a ECO_ULTIMA_DB)
ECO_ULTIMA_DB = -24.0
ECO_DB = -2.0                    # la cola entera, a esto de la canción
REVERB_S = 3.2                   # la sala de la cola (cae 100 dB en esto: unos 1,9 s de reverberación)
REVERB_DB = -5.0                 # la sala, contra las repeticiones
FINAL_COLA_S = 3.2               # (2542) al final: la canción se corta en un golpe a esto del final y queda su cola
FINAL_COLA_MAX_S = 5.0           # …o en el último corte de la imagen, si queda entre 2,5 s y esto del final
FINAL_TOMA_S = (0.5, 0.45)       # al final entra al eco esto de antes del golpe y esto del golpe mismo
CIERRE_BAJO_DB = 5.0             # (2708) en las músicas ya hechas (cerrar), la cola, al menos esto bajo su golpe
ENTRA_S = 0.25                   # fundido al entrar una canción a media canción
FUNDIDO_S = 2.0                  # al final del video
FIESTA_MIN_S = 12.0              # la fiesta del final, al menos esto (si no, todo con la misma canción)
SUAVE_MIN_S = 15.0               # lo de antes de la fiesta, al menos esto (si no, todo es fiesta)
SIN_ESTRUCTURA = (0.62, 0.75)    # sin estructura: la fiesta entra en un corte entre esta parte del video
SIN_ESTRUCTURA_MIN_S = 90.0
AJUSTE_MAX = 0.08               # la canción se acelera o frena hasta esto para ir al compás de la plantilla
BUSCA_COMPASES = 4              # el arranque se busca en estos compases desde su primer golpe fuerte
GOLPE_TOL_S = 0.045              # un corte «cae en el golpe» a esto o menos (poco más de un cuadro a 30)
GANANCIA = (-10.0, 10.0)
# (23-dic, mejora 2700; MEDIDO en el tráiler del XV 19-dic: la plantilla baja sola 5 dB cuando empieza su fiesta y copiarla
# dejaba la que entra a -13,9 LUFS contra los -9,5 con que acababa la que sale: el cambio sonaba a que se apagaba)
CAMBIO_BAJA_DB = 1.0             # la que entra suena, como mucho, esto por debajo de como acababa la que sale…
CAMBIO_MIDE_S = 12.0             # …medido en esto de cada lado del corte…
CAMBIO_SUBE_DB = 5.0             # …y por eso se sube, como mucho, esto sobre el nivel de la plantilla
SIEMPRE_SU_MUSICA = ("TRAILER PLANTILLA 5",)     # (mejora 2516) Horizontal 2: nunca otra música que la suya


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def aplica(info):
    """¿Esta plantilla suena con la pista cristiana? Horizontal, de referencia (no automática) y la opción encendida."""
    try:
        import musica_propia
        if not (_mejora(2502) and musica_propia.cristiana()):
            return False
    except Exception:
        return False
    if info.get("vertical", True) or info.get("solo") == "dron":
        return False
    if not info.get("automatico"):
        return True
    # (21-dic, mejora 2516; la persona: «LA PLANTILLA HORIZONTAL 2 es la música que tiene, no debe tener otra») Horizontal 2
    # (TRAILER PLANTILLA 5) suena SIEMPRE con su canción, también con la música cristiana encendida
    if _mejora(2516) and str(info.get("nombre") or "").upper() in SIEMPRE_SU_MUSICA:
        return False
    try:                                         # las horizontales automáticas (Horizontal 1 y 2): mismo armado
        import automaticas
        return str(info.get("nombre") or "").upper() in automaticas.HORIZONTALES
    except Exception:
        return False


def _durar(ruta):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                           capture_output=True, text=True, timeout=60, creationflags=rutas.SIN_VENTANA)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0


def _cortes(info):
    return sorted(float(p.get("ini") or 0) for p in (info.get("planos") or [])[1:] if float(p.get("ini") or 0) > 0.3)


def cambio_a_fiesta(info, dur):
    """Segundo (un corte de la plantilla) donde entra la fiesta que llega al final, o None (todo una sola parte).
    Una automática dice dónde (info «fiesta_desde»: ahí pone el armado las tomas de fiesta)."""
    try:
        import automaticas
        if automaticas.una_cancion(info.get("nombre")):      # (mejora 2779) la Horizontal 2: una canción, entera
            return None
    except Exception:
        pass
    fd = info.get("fiesta_desde")
    if fd is not None and FIESTA_MIN_S <= dur - float(fd) and float(fd) >= SUAVE_MIN_S:
        cortes = _cortes(info)
        return min(cortes, key=lambda c: abs(c - float(fd))) if cortes else float(fd)
    tramos = info.get("estructura")
    if not tramos:
        try:
            import plantilla_ref
            tramos = plantilla_ref.estructura(dict(info, planos=[dict(p) for p in info.get("planos") or []]))
        except Exception:
            tramos = []
    if tramos:
        desde = None
        for t in reversed(tramos):                   # la fiesta seguida que llega hasta el final
            if t.get("momento") != "FIESTA":
                break
            desde = float(t["desde"])
        if desde is None or dur - desde < FIESTA_MIN_S:
            return None
        return 0.0 if desde < SUAVE_MIN_S else desde
    if dur < SIN_ESTRUCTURA_MIN_S:
        return None
    en = [c for c in _cortes(info) if dur * SIN_ESTRUCTURA[0] <= c <= dur * SIN_ESTRUCTURA[1]]
    obj = dur * (SIN_ESTRUCTURA[0] + SIN_ESTRUCTURA[1]) / 2.0
    return min(en, key=lambda c: abs(c - obj)) if en else None


def _ritmo(ruta):
    try:
        import musica_ia
        r = musica_ia.analizar(ruta, 0.0, None) or {}
        return list(r.get("golpes") or []), list(r.get("compases") or [])
    except Exception:
        return [], []


def _util(ruta):
    """(desde, hasta) lo que se usa de una canción: de su primer golpe fuerte a su final natural."""
    import musica_propia
    try:
        ent, fin, _imp, ent_f, fin_f = musica_propia.medidas(ruta)
        return float(ent_f if ent_f is not None else ent), float(fin_f or fin)
    except Exception:
        return 0.0, _durar(ruta)


def _primer_sonido(ruta):
    """Segundo donde empieza a sonar la canción (musica_propia.medidas: su entrada)."""
    import musica_propia
    try:
        return float(musica_propia.medidas(ruta)[0] or 0.0)
    except Exception:
        return 0.0


def _compas(compases, defecto=0.0):
    if len(compases) > 2:
        pasos = sorted(b - a for a, b in zip(compases, compases[1:]) if b > a)
        if pasos:
            return pasos[len(pasos) // 2]
    return defecto


_NIVELES = {}


def _niveles(ruta, hasta=FUERZA_BUSCA_S):
    """dB (RMS) de cada medio segundo de lo primero de la canción (8 kHz mono, como musica_propia._medir)."""
    clave = (ruta, hasta)
    if clave not in _NIVELES:
        import array
        import math
        out = []
        try:
            crudo = subprocess.run(["ffmpeg", "-v", "error", "-t", "%.1f" % hasta, "-i", ruta, "-ac", "1", "-ar", "8000",
                                    "-f", "s16le", "-"], capture_output=True, timeout=300,
                                   creationflags=rutas.SIN_VENTANA).stdout
            m = array.array("h")
            m.frombytes(crudo[:len(crudo) // 2 * 2])
            n = 4000
            for i in range(0, len(m) - n + 1, n):
                e = sum(x * x for x in m[i:i + n]) / float(n)
                out.append(10.0 * math.log10(e / 1073741824.0) if e > 0 else -120.0)
        except Exception:
            out = []
        _NIVELES[clave] = out
    return _NIVELES[clave]


def _con_fuerza(ruta):
    """(22-dic, mejora 2540) El segundo desde el que la canción YA suena con fuerza: el primer medio segundo fuerte desde
    el que los FUERZA_VENTANA_S siguientes suenan, de media, a menos de FUERZA_BAJO_DB de su nivel alto (percentil 80
    de lo primero) y sin ningún medio segundo flojo, llevado al principio de su compás. None si no se pudo medir.
    MEDIDO: «03 FIESTA (3)» empieza con 25 s flojos (-19…-25 dB) y entraba por ahí en el cambio de canción del
    tráiler; hasta su segundo 77 (donde entra el coro) cada frase acaba en un hueco de -23…-31 dB."""
    import math
    nv = _niveles(ruta)
    v = int(FUERZA_VENTANA_S * 2)
    if len(nv) < v + 4:
        return None
    alto = sorted(nv)[int(len(nv) * 0.8)]
    t = None
    for i in range(0, len(nv) - v):
        if nv[i] < alto - FUERZA_BAJO_DB - 2.0:
            continue
        tr = nv[i:i + v]
        if min(tr) < alto - 2.0 * FUERZA_BAJO_DB:    # sin huecos: ni un medio segundo flojo en lo que sigue
            continue
        if 10.0 * math.log10(sum(10.0 ** (x / 10.0) for x in tr) / len(tr)) >= alto - FUERZA_BAJO_DB:
            t = i * 0.5
            break
    if t is None:
        return None
    cerca = [c for c in _ritmo(ruta)[1] if t - 0.5 <= c <= t + 4.0]
    return float(cerca[0]) if cerca else t


def _pulso(ruta, f=1.0, golpes=None):
    """Lo que dura un pulso de la canción en la línea (a la velocidad f), llevado dentro de ECO_PULSO_S: a eso repite
    el eco de la cola. golpes: los de un tramo ya medido (musica_propia); sin ellos, los de la canción entera."""
    golpes = _ritmo(ruta)[0] if golpes is None else golpes
    pasos = sorted(b - a for a, b in zip(golpes, golpes[1:]) if 0.15 < b - a < 2.5)
    p = (pasos[len(pasos) // 2] / (f or 1.0)) if pasos else 0.42
    while p < ECO_PULSO_S[0]:
        p *= 2.0
    while p > ECO_PULSO_S[1]:
        p /= 2.0
    return p


def cerrar(ruta, dur, golpes, cola_s, log=print):
    """(23-dic, mejora 2708; la persona: «mejora el final», «con un eco… para que suene de calidad también en los últimos
    segundos») El final de una música ya hecha (la de una plantilla automática, la del video de dron) como el del
    tráiler: en vez de solo apagarse, se corta en el golpe más cercano a `cola_s` del final (donde la imagen empieza a
    irse a negro) y queda su cola de eco hasta el último cuadro. Cambia `ruta` en su sitio, con el mismo largo; si no se
    puede, la deja como estaba. True si quedó."""
    obj = dur - cola_s
    cerca = [g for g in golpes or [] if abs(g - obj) <= 0.6 and dur - g >= 1.2]
    corte = min(cerca, key=lambda g: abs(g - obj)) if cerca else obj
    if corte < 4.0:
        return False
    tmp = "%s.eco%d.tmp" % (ruta, os.getpid())       # (un .m4a suelto ahí sería «la canción completa» de la persona)
    filtros = ["[0:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur=%.3f,atrim=0:%.3f,"
               "asplit=2[d0][s0]" % (dur, dur),
               "[d0]afade=t=out:st=%.3f:d=0.600:curve=qsin[p0]" % (corte + 0.10)]
    filtros += _cola(0, "s0", corte, _pulso(ruta, 1.0, golpes or []), dur - corte, 0, FINAL_TOMA_S)

    def hacer_(baja):
        junta = ("[w0]volume=%.1fdB[x0];[p0][x0]amix=inputs=2:normalize=0:dropout_transition=0,apad=whole_dur=%.3f,"
                 "atrim=0:%.3f,alimiter=limit=0.95[o]" % (baja, dur, dur))
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", ruta, "-filter_complex", ";".join(filtros + [junta]),
                            "-map", "[o]", "-c:a", "aac", "-b:a", "256k", "-f", "ipod", tmp], capture_output=True,
                           timeout=300, creationflags=rutas.SIN_VENTANA)
        if r.returncode != 0 or not os.path.isfile(tmp):
            raise RuntimeError((r.stderr or b"")[-160:].decode("utf-8", "replace"))

    def nivel(f, a, b):
        import numpy as np
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % a, "-t", "%.3f" % (b - a), "-i", f, "-vn", "-ac", "1",
                            "-ar", "22050", "-f", "f32le", "-"], capture_output=True, timeout=120,
                           creationflags=rutas.SIN_VENTANA)
        x = np.frombuffer(r.stdout, np.float32)
        return 10.0 * float(np.log10(float((x * x).mean()) + 1e-9)) if len(x) else -90.0
    try:
        hacer_(0.0)
        # (MEDIDO en AUTOMATICO 1, un piano: su golpe a -10 dB y la cola a -8, más fuerte que él; en las otras dos, 5-7 dB
        # por debajo) la cola nunca suena más fuerte que esto bajo su golpe
        de_mas = nivel(tmp, corte + 0.7, corte + 1.5) - nivel(ruta, corte - 0.05, corte + 0.35) + CIERRE_BAJO_DB
        if de_mas > 0.5:
            hacer_(-de_mas)
        os.replace(tmp, ruta)
        return True
    except Exception as ex:
        try:
            os.remove(tmp)
        except OSError:
            pass
        log("Aviso: la música de «%s» acaba sin su cola de eco (%s)." % (os.path.basename(os.path.dirname(ruta)), ex))
        return False


def _golpe_final(ruta, s0, a, b, f, cortes=()):
    """(22-dic, mejora 2542) El segundo de la línea donde la última canción se corta para dejar su cola de eco: el
    principio de compás (si no, el golpe) más cercano al ÚLTIMO CORTE de la imagen si este queda entre 2,5 s y
    FINAL_COLA_MAX_S del final (el golpe abre el último plano), y si no a FINAL_COLA_S del final; a 1,2 s como mucho
    (un golpe suelto, a 0,5); sin ritmo, ahí mismo."""
    obj = b - FINAL_COLA_S
    ult = [c for c in cortes if b - FINAL_COLA_MAX_S <= c <= b - 2.5]
    if ult:
        obj = max(ult)
    golpes, compases = _ritmo(ruta)
    for lista, tol in ((compases, 1.2), (golpes, 0.5)):
        en = [a + (c - s0) / (f or 1.0) for c in lista]
        en = [t for t in en if abs(t - obj) <= tol and t > a + 2.0 and b - t >= 2.0]
        if en:
            return min(en, key=lambda t: abs(t - obj))
    return max(a, obj)


def _cola(k, etiqueta, corte, pulso, cola_s, d_ms, toma=(ECO_TOMA_S, 0.05)):
    """Los filtros de la COLA de eco y reverberación de una parte ([etiqueta] = la parte ya a su volumen; `corte` = el
    segundo de la parte donde se corta): lo que sonó alrededor del corte (`toma` = segundos de antes y de después) se
    repite al pulso, cada vez más bajo (ECO_PRIMERA_DB y ECO_CAE_DB_S por segundo), y esas repeticiones suenan además
    en una sala (ruido que cae en REVERB_S, afir con la respuesta a energía 1); todo se apaga en `cola_s`. Deja
    [w<k>], ya retrasada a su sitio de la línea."""
    t0 = max(0.0, corte - toma[0])
    t1 = corte + toma[1]
    n = max(2, min(ECO_TOMAS, int(cola_s / pulso + 0.999)))
    cae = max(ECO_CAE_DB_S, (-ECO_ULTIMA_DB + ECO_PRIMERA_DB) / max(0.5, (n - 1) * pulso))
    gan = [10.0 ** ((ECO_PRIMERA_DB - cae * j * pulso) / 20.0) for j in range(n)]
    p_ms = int(round(pulso * 1000))
    eco = "aecho=%.3f:1:%s:%s" % (gan[0], "|".join("%d" % (p_ms * j) for j in range(1, n)),
                                  "|".join("%.3f" % x for x in gan[1:]))
    largo = corte + cola_s
    apaga = min(1.2, cola_s / 2.5)
    return [
        "anoisesrc=d=%.2f:c=white:r=44100:a=0.9:seed=%d,aformat=sample_fmts=fltp:channel_layouts=mono[n%da]"
        % (REVERB_S, 11 + 2 * k, k),
        "anoisesrc=d=%.2f:c=white:r=44100:a=0.9:seed=%d,aformat=sample_fmts=fltp:channel_layouts=mono[n%db]"
        % (REVERB_S, 12 + 2 * k, k),
        "[n%da][n%db]join=inputs=2:channel_layout=stereo,afade=t=out:st=0:d=%.2f:curve=exp,highpass=f=350,"
        "lowpass=f=5200[ir%d]" % (k, k, REVERB_S, k),
        "[%s]afade=t=in:st=%.3f:d=%.3f,afade=t=out:st=%.3f:d=0.090,atrim=0:%.3f,apad=whole_dur=%.3f,"
        "adelay=%d|%d,%s,atrim=0:%.3f,asplit=2[e%da][e%db]"
        % (etiqueta, t0, min(0.25, (t1 - t0) / 3.0), t1, t1 + 0.15, largo + 0.5, p_ms, p_ms, eco, largo + 0.5, k, k),
        "[e%db][ir%d]afir=dry=1:wet=1:irnorm=2:irlink=1,volume=%.1fdB[rv%d]" % (k, k, REVERB_DB, k),
        "[e%da][rv%d]amix=inputs=2:normalize=0:dropout_transition=0,highpass=f=160,lowpass=f=7000,volume=%.1fdB,"
        "afade=t=out:st=%.3f:d=%.3f,atrim=0:%.3f,adelay=%d|%d[w%d]"
        % (k, k, ECO_DB, largo - apaga, apaga, largo, d_ms, d_ms, k),
    ]


def _factor(ruta, ref_comp):
    """La velocidad a la que suena la canción para que su compás mida lo de la plantilla (sus cortes van a ese compás):
    entre 1 - AJUSTE_MAX y 1 + AJUSTE_MAX (sin cambiar el tono); si no se puede acercar, 1."""
    if not ref_comp:
        return 1.0
    c = _compas(_ritmo(ruta)[1])
    if not c:
        return 1.0
    f = min((c * m / ref_comp for m in (0.5, 1.0, 2.0)), key=lambda x: abs(x - 1.0))
    return round(f, 4) if abs(f - 1.0) <= AJUSTE_MAX else 1.0


def _mejor_inicio(ruta, t0, t1, cortes, entra_en_corte, f=1.0):
    """El segundo de la canción que suena en t0 para que sus golpes caigan en más cortes de [t0, t1) (sonando a la
    velocidad f: en t0 + c suena s0 + f·c). Si entra en un corte (fiesta), su primer golpe fuerte cae justo ahí y solo se
    busca dentro de medio compás hacia atrás; si no, en los BUSCA_COMPASES compases desde su primer golpe fuerte."""
    golpes, compases = _ritmo(ruta)
    desde, _hasta = _util(ruta)
    if entra_en_corte and _mejora(2540):             # (22-dic) la que entra en un corte, donde YA suena con fuerza: no
        fz = _con_fuerza(ruta)                       # por su principio flojo (si desde ahí llega, o está cerca)
        if fz is not None and fz > desde and ((_hasta - fz) / (f or 1.0) >= t1 - t0 or fz - desde <= 15.0):
            return round(max(fz, _primer_sonido(ruta)), 3)   # su golpe fuerte (principio de compás), justo en el corte
    suena = _primer_sonido(ruta)                     # nunca antes: en el corte quedaría su silencio del principio
    if not golpes:
        return max(suena, desde)
    comp = _compas(compases, 2.0)
    import bisect
    fuertes = set(round(c, 2) for c in compases)
    dentro = [(c - t0) * f for c in cortes if t0 <= c < t1]

    def puntos(s0):
        n = 0.0
        for c in dentro:
            x = s0 + c
            i = bisect.bisect_left(golpes, x)
            for g in golpes[max(0, i - 1):i + 1]:
                if abs(g - x) <= GOLPE_TOL_S * f:
                    n += 2.0 if round(g, 2) in fuertes else 1.0
                    break
        return n
    if entra_en_corte:                               # la fiesta: de golpe en el corte; afinar a lo más medio compás
        lo, hi = max(suena, desde - comp / 2.0), max(suena, desde)
    else:
        lo, hi = max(suena, desde - comp / 2.0), max(suena, desde) + comp * BUSCA_COMPASES
    desde = max(suena, desde)
    mejor, pm = desde, puntos(desde) + 0.5           # a igual puntaje, su primer golpe fuerte
    s = lo
    while s <= hi + 1e-6:
        p = puntos(s)
        if p > pm:
            mejor, pm = s, p
        s += 0.01
    return round(mejor, 3)


def _orden(cat, grupos, usos, ref_comp, sin=()):
    """Las canciones de esos grupos de papeles, el primero antes ((("epica", "romantica"), ("fiesta",)): la fiesta solo
    si no hay otra); dentro de un grupo, la menos usada en el evento y la de compás más parecido. `sin`: al final."""
    import math
    import musica_propia
    out, vistas = [], set()
    for k, papeles in enumerate(grupos):
        for papel in papeles:
            for r in cat.get(papel) or []:
                if r in vistas or not os.path.isfile(r):
                    continue
                vistas.add(r)
                dif = 0.0
                c = _compas(_ritmo(r)[1]) if ref_comp else 0.0
                if c:
                    dif = min(abs(math.log(c * m / ref_comp)) for m in (0.5, 1.0, 2.0))
                out.append(((r in sin, k, usos.get(musica_propia._cancion(r), 0), round(dif, 2)), r))
    return [r for _, r in sorted(out, key=lambda x: x[0])]


def _llenar(lista, t0, t1, cortes, entra_en_corte, ref_comp, vistos=()):
    """[(ruta, s0, t_ini, t_fin, f)] de t0 a t1 con las canciones de la lista seguidas (a su velocidad f): cada una suena
    hasta su final natural y la siguiente entra en el último corte antes de ese final (mejora 2540: si los hay, en uno
    de los `vistos`, los cortes donde la imagen cambia de verdad)."""
    out, t, k = [], t0, 0
    while t < t1 - 0.5 and lista:
        r = lista[k % len(lista)]
        if out and r == out[-1][0] and len(lista) > 1:
            k += 1
            r = lista[k % len(lista)]
        f = _factor(r, ref_comp)
        s0 = _mejor_inicio(r, t, t1, cortes, entra_en_corte or bool(out), f)
        _d, fin = _util(r)
        alcanza = t + (fin - s0) / f
        if alcanza >= t1 - 0.3:
            out.append((r, s0, t, t1, f))
            break
        sig = [c for c in vistos if t + 8.0 <= c <= alcanza - CRUCE_S] or \
            [c for c in cortes if t + 8.0 <= c <= alcanza - CRUCE_S]
        corte = sig[-1] if sig else max(t + 8.0, alcanza - CRUCE_S)
        if corte <= t + 1.0:                         # canción demasiado corta: la siguiente
            k += 1
            if k > 2 * len(lista):
                break
            continue
        out.append((r, s0, t, corte, f))
        t, k = corte, k + 1
    return out


def _gain(ref, ruta, s0, t0, largo):
    try:
        import mezcla
        a = mezcla.medir_lufs(ref, t0, largo)          # el tramo entero: la original puede bajar y subir
        b = mezcla.medir_lufs(ruta, s0, largo)
        if a is None or b is None:
            return 0.0
        return round(max(GANANCIA[0], min(GANANCIA[1], a - b)), 1)
    except Exception:
        return 0.0


def _ganancias(ref, partes):
    """Los dB de cada parte: los que la llevan a lo que suena la original en su tramo (_gain) y, (23-dic, mejora 2700) si
    entra detrás de otra canción, los que falten para que el cambio no suene a bajón (CAMBIO_BAJA_DB)."""
    hay, out = os.path.isfile(ref), []
    for k, (r, s0, a, b, f) in enumerate(partes):
        g = _gain(ref, r, s0, a, b - a) if hay else 0.0
        if k and _mejora(2700):
            try:
                import mezcla
                rs, ss, as_, bs, fs = partes[k - 1]
                t = min(CAMBIO_MIDE_S, (bs - as_) / 2.0, (b - a) / 2.0)
                sale = mezcla.medir_lufs(rs, ss + (bs - as_ - t) * fs, t * fs)
                entra = mezcla.medir_lufs(r, s0, t * f)
                if sale is not None and entra is not None:
                    falta = (sale + out[-1] - CAMBIO_BAJA_DB) - (entra + g)
                    g = round(min(GANANCIA[1], g + max(0.0, min(CAMBIO_SUBE_DB, falta))), 1)
            except Exception:
                pass
        out.append(g)
    return out


def plan(info, tipo_evento=None, cortes_vistos=None, cortes_escena=None):
    """[(ruta, s0, t_ini, t_fin, f)] de la pista cristiana de esta plantilla (sin hacerla), o []. cortes_vistos:
    (22-dic, mejora 2540) los segundos donde la imagen del armado CAMBIA de verdad (otra toma que no se ve igual): el
    cambio de canción cae en el más cercano (a CORTE_VISTO_S como mucho), no a mitad de una misma escena.
    cortes_escena: de esos, donde empieza OTRA escena: si hay uno a CORTE_ESCENA_S o menos, el cambio cae ahí."""
    import musica_propia
    dur = float(info.get("dur") or 0)
    if dur < 3:
        return []
    cat = musica_propia.catalogo(tipo_evento)
    if not any(cat.get(p) for p in ("romantica", "epica", "fiesta")):
        return []
    usos = musica_propia.usos_evento(info.get("nombre") or "")
    ref = os.path.join(info.get("carpeta") or "", "musica.m4a")
    ref_comp = _compas(_ritmo(ref)[1]) if os.path.isfile(ref) else 0.0
    cortes = _cortes(info)
    cambio = cambio_a_fiesta(info, dur) if cat.get("fiesta") else None
    vistos = sorted(float(c) for c in (cortes_vistos or ())) if _mejora(2540) else []
    if cambio and vistos:                        # (mejora 2540) el cambio, en un corte donde la imagen cambia
        cerca = [c for c in vistos if abs(c - cambio) <= CORTE_VISTO_S and c >= SUAVE_MIN_S and dur - c >= FIESTA_MIN_S]
        escena = [c for c in sorted(float(x) for x in (cortes_escena or ()))
                  if abs(c - cambio) <= CORTE_ESCENA_S and c >= SUAVE_MIN_S and dur - c >= FIESTA_MIN_S]
        if escena or cerca:
            cambio = min(escena or cerca, key=lambda c: abs(c - cambio))
    suaves = (("epica", "romantica"), ("fiesta",))
    fiestas = (("fiesta",), ("epica", "romantica"))
    if cambio is None:
        return _llenar(_orden(cat, suaves, usos, ref_comp), 0.0, dur, cortes, False, ref_comp, vistos)
    if cambio <= 0.0:
        return _llenar(_orden(cat, fiestas, usos, ref_comp), 0.0, dur, cortes, False, ref_comp, vistos)
    a = _llenar(_orden(cat, suaves, usos, ref_comp), 0.0, cambio, cortes, False, ref_comp, vistos)
    ya = set(p[0] for p in a)                    # la fiesta, nunca la misma canción que acaba de sonar
    b = _llenar(_orden(cat, fiestas, usos, ref_comp, sin=ya), cambio, dur, cortes, True, ref_comp, vistos)
    return a + b


def hacer(info, tipo_evento=None, log=print, cortes_vistos=None, cortes_escena=None):
    """La ruta del .m4a cristiano de esta plantilla (del largo de su video), o None (suena la suya). Deja en
    `hacer.cambios` los segundos donde cambia de canción (para el golpe del diseño sonoro)."""
    hacer.cambios, hacer.golpe_final = [], None
    if not aplica(info):
        return None
    try:
        partes = plan(info, tipo_evento, cortes_vistos, cortes_escena)
    except Exception as ex:
        log("Aviso: música cristiana para «%s» no se pudo planear (%s): suena la suya." % (info.get("nombre"), ex))
        return None
    if not partes:
        log("Aviso: «%s» sin canciones cristianas para su música: suena la suya." % info.get("nombre"))
        return None
    dur = float(info["dur"])
    ref = os.path.join(info.get("carpeta") or "", "musica.m4a")
    cruce, cola_fin = _mejora(2540), _mejora(2542)
    hacer.cambios = [a for k, (_r, _s, a, _b, _f) in enumerate(partes) if k]
    cortes_fin = _cortes(info)                   # el golpe final, en el último corte de la línea (si queda cerca)
    ajustes = repr((CRUCE_SALE_S, CRUCE_PASA_S, CRUCE_ENTRA_S, ECO_TOMA_S, ECO_COLA_S, ECO_PULSO_S, ECO_TOMAS,
                    ECO_PRIMERA_DB, ECO_CAE_DB_S, ECO_ULTIMA_DB, ECO_DB, REVERB_S, REVERB_DB, FINAL_COLA_S,
                    FINAL_COLA_MAX_S, FINAL_TOMA_S, [round(c, 2) for c in cortes_fin if c >= dur - FINAL_COLA_MAX_S],
                    (CAMBIO_BAJA_DB, CAMBIO_MIDE_S, CAMBIO_SUBE_DB) if _mejora(2700) else 0))
    firma = "|".join(["%d" % VERSION, info.get("nombre") or "", "%.2f" % dur, "c%d%d" % (cruce, cola_fin), ajustes]
                     + ["%s:%d:%.3f:%.3f:%.3f:%.4f" % (os.path.basename(r), os.path.getsize(r), s0, a, b, f)
                        for r, s0, a, b, f in partes]
                     + ["%d" % (os.path.getsize(ref) if os.path.isfile(ref) else 0)])
    salida = os.path.join(CARPETA, "%s.m4a" % hashlib.sha1(firma.encode("utf-8")).hexdigest()[:12])
    if not os.path.isfile(salida):
        os.makedirs(CARPETA, exist_ok=True)
        entradas, filtros, etiquetas = [], [], []
        ganancias = _ganancias(ref, partes)
        for k, (r, s0, a, b, f) in enumerate(partes):
            ultima = k == len(partes) - 1
            # la que sale se apaga en los CRUCE_S de antes del corte; la que entra sube en los PRE_S de antes y en el
            # corte ya suena entera (su golpe cae ahí): de golpe, sin las dos a todo volumen.
            # (22-dic, mejora 2540) cruce de verdad: la que entra sube CRUCE_ENTRA_S hasta el corte (despacio al
            # principio: se oye llegar) y la que sale se apaga en CRUCE_SALE_S, acabando CRUCE_PASA_S DESPUÉS del
            # corte, y deja su cola de eco y reverberación (_cola) debajo de la que entra
            pre = min((CRUCE_ENTRA_S if cruce else PRE_S) if k else 0.0, s0 / f, a)
            pasa = CRUCE_PASA_S if (cruce and not ultima) else 0.0
            largo = (b - a) + pre + pasa             # en la línea; de la canción se usa largo·f
            g = ganancias[k]
            ent = pre if k else (ENTRA_S if s0 > 0.5 else 0.0)
            d_ms = int(round((a - pre) * 1000))
            # (22-dic, mejora 2542) la última no se apaga sin más: se corta en un golpe a unos FINAL_COLA_S del final
            # y queda su cola de eco y reverberación hasta el último cuadro (la imagen se funde a negro con ella)
            corte = None
            if ultima and cola_fin and b - a >= 3.0 * FINAL_COLA_S:
                corte = pre + (_golpe_final(r, s0, a, b, f, cortes_fin) - a)
            elif not ultima and cruce and b - a >= 4.0:
                corte = pre + (b - a)
            entradas += ["-i", r]
            fl = ("[%d:a]atrim=start=%.3f:duration=%.3f,asetpts=PTS-STARTPTS,aresample=44100,"
                  "aformat=sample_fmts=fltp:channel_layouts=stereo" % (k, s0 - pre * f, largo * f + 0.05))
            if abs(f - 1.0) > 0.001:                 # a la velocidad del compás de la plantilla, con su tono
                fl += ",atempo=%.4f,asetpts=PTS-STARTPTS" % f
            fl += ",atrim=0:%.3f,volume=%.1fdB" % (largo, g)
            if corte is not None:
                fl += ",asplit=2[d%d][s%d]" % (k, k)
                filtros.append(fl)
                fl = "[d%d]anull" % k
            if ent > 0:
                fl += ",afade=t=in:st=0:d=%.3f%s" % (min(ent, largo / 3), ":curve=qua" if (cruce and k) else "")
            if ultima and corte is not None:         # el golpe suena entero y se va en un momento: sigue su cola
                fl += ",afade=t=out:st=%.3f:d=0.600:curve=qsin" % (corte + 0.10)
            elif ultima:
                fl += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, largo - FUNDIDO_S), min(FUNDIDO_S, largo / 3))
            elif cruce:
                sal = min(CRUCE_SALE_S, largo / 3)
                fl += ",afade=t=out:st=%.3f:d=%.3f:curve=qsin" % (max(0.0, largo - sal), sal)
            else:
                fl += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, largo - CRUCE_S), min(CRUCE_S, largo / 3))
            fl += ",adelay=%d|%d[p%d]" % (d_ms, d_ms, k)
            filtros.append(fl)
            etiquetas.append("[p%d]" % k)
            if corte is not None:
                filtros += _cola(k, "s%d" % k, corte, _pulso(r, f),
                                 (pre + (b - a) - corte) if ultima else ECO_COLA_S, d_ms,
                                 FINAL_TOMA_S if ultima else (ECO_TOMA_S, 0.05))
                if ultima:
                    hacer.golpe_final = round(a - pre + corte, 3)
                etiquetas.append("[w%d]" % k)
        filtros.append("%samix=inputs=%d:normalize=0:dropout_transition=0,atrim=0:%.3f,afade=t=out:st=%.3f:d=0.200,"
                       "alimiter=limit=0.95[o]" % ("".join(etiquetas), len(etiquetas), dur, max(0.0, dur - 0.2)))
        tmp = salida + ".tmp.m4a"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error"] + entradas + ["-filter_complex", ";".join(filtros),
                           "-map", "[o]", "-c:a", "aac", "-b:a", "256k", tmp], capture_output=True, timeout=900,
                           creationflags=rutas.SIN_VENTANA)
        if r.returncode != 0 or not os.path.isfile(tmp):
            log("Aviso: música cristiana para «%s» no se pudo hacer (%s): suena la suya." % (
                info.get("nombre"), (r.stderr or b"")[-200:].decode("utf-8", "replace")))
            return None
        rutas.reemplazar(tmp, salida)
    try:
        import musica_propia
        musica_propia._anotar_usos(info.get("nombre") or "", [p[0] for p in partes])
    except Exception:
        pass
    log("  plantilla: Música cristiana, mismo armado: %s." % " > ".join(
        "%s (%d-%d s%s)" % (os.path.splitext(os.path.basename(r))[0], a, b,
                            "" if abs(f - 1.0) < 0.001 else ", al %+.0f %%" % ((f - 1.0) * 100))
        for r, _s, a, b, f in partes))
    return salida

# -*- coding: utf-8 -*-
"""
derivados.py - (21-dic, lista «100 mejoras de análisis y metadatos», números 1-12: mejoras 2401-2412) Datos NUEVOS
sacados de lo que el análisis YA midió, sin tarjeta de video y sin volver a leer el material: el lugar de cada archivo
(por su GPS), el traslado de la iglesia al salón, la luz del día (puesta de sol calculada), el subcapítulo dentro del
momento (votos, anillos, primer baile, pastel…) y la confianza del momento (seguro, probable, dudoso) con su porqué.

Todo va en it["der"] (un diccionario de valores simples que se guarda con el item en material.json). Este módulo es
además la PUERTA de los módulos hermanos (derivados_calidad, derivados_personas, derivados_fotos, derivados_voz), todos
con la misma forma:

    aplicar(items, log=None) -> {"dato": cuántos items lo llevan}     (no lanza nunca)
    lineas(it)               -> [(GRUPO, texto)] para los metadatos legibles de ese item

Lo llama analizar_material._organizar cuando los items ya tienen su momento y antes de guardarlos (análisis y
reclasificar). No cambia el momento de ningún archivo: solo deja datos. Cada dato va tras su interruptor
(mejoras.activa(2400 + número)); con todos apagados el item queda exactamente como antes (sin «der»).

Claves propias en it["der"]:
    lugar       1, 2…  (LUGAR 1 = el primero del día)                                   (2403, 2404)
    lugar_mom   el momento más visto en ese lugar: «IGLESIA» o «FIESTA»
    lugar_por   «gps» (el suyo) · «cercano» (el archivo con GPS más cercano en hora) · «momento» (reloj dudoso)
    lugar_min   minutos hasta ese archivo con GPS (solo «cercano»)
    traslado    «sale» (lo último antes del traslado) · «llega» (lo primero después)    (2405)
    luz_dia     «dia» · «atardecer» · «noche»; sol = minutos desde la puesta (negativo: antes); puesta = «17:37»  (2406)
    luz_de      el lugar a cuya luz se parece (videos); luz_ok = si es el suyo          (2407)
    sub         el subcapítulo: «votos», «anillos», «primer baile», «pastel», «baile libre»…  (2408)
    sub_mom     el momento al que pertenece («IGLESIA» o «FIESTA»); sub_n = su orden dentro del momento
    sub_por     de dónde sale: «clave» (la 12B, toda la toma) · «instantes» · «etiquetas» · «accion» · «video» · «clip»
    subs        [[inicio s, fin s, subcapítulo]…] de una toma larga con varios
    conf        «seguro» · «probable» · «dudoso»;  conf_por = por qué                    (2409)
    mom_hora    el momento que le tocaba SOLO por la hora, si no es el que quedó        (2410)
    hora_gemela la hora de un video de reloj dudoso según las fotos de su misma cámara; hora_gemela_de = cuál  (2411)
    hora_nombre la hora del nombre DJI_AAAAMMDDhhmmss si no es la del item              (2412)
    nombre_mom  el momento que dice el NOMBRE del archivo cuando no es el suyo de hoy   (2401)
    grupo_ia    el grupo de fotos seguidas al que pertenece; rep_ia = True la que miraría la IA grande  (2402)

Las coordenadas NO van en el item ni en los metadatos del archivo (la regla de analizar_material: «la ubicación no se
guarda»): se leen del archivo una vez y quedan en datos/analisis/gps.json (nombre|tamaño, como las demás cachés: sigue
al archivo cuando se renombra o se le escriben los metadatos); en el item va solo el número del lugar.
"""
import datetime
import json
import math
import os
import re
import subprocess
import threading
import time

import rutas

MOMENTOS = ("MAQUILLAJE", "IGLESIA", "FIESTA")
NOMBRE = {"MAQUILLAJE": "maquillaje", "IGLESIA": "ceremonia", "FIESTA": "fiesta"}
HERMANOS = ("derivados_calidad", "derivados_personas", "derivados_fotos", "derivados_voz")

CACHE_GPS = os.path.join(rutas.ANALISIS, "gps.json")
RADIO_LUGAR_M = 200.0        # dos sitios a más de esto son dos lugares (la lista: «a más de 200 m»)
PRECISION_MAX_M = 150.0      # un GPS que dice «más o menos 150 m» no sirve para separar iglesia y salón
LUGAR_MIN = 2                # un solo archivo lejos de todo es un salto del GPS, no un lugar
HEREDA_MAX_MIN = 45.0        # antes del primer GPS o después del último: hereda si está a menos de esto
VAIVEN_MAX = 4               # con más cambios de lugar que esto no hay «traslado»: van y vienen
HORA_DORADA_MIN = 60.0       # «atardecer» = la última hora de sol y hasta el fin del crepúsculo civil
LUZ_MIN_VIDEOS = 4           # videos con GPS por lugar para comparar la luz
LUZ_ACIERTO = 0.85           # la luz separa los lugares si acierta al menos esto (sacando cada video de su grupo);
                             # MEDIDO en la boda 19-dic: 34 de 45 (76 %), no llega: se guarda la medida y nada más
UNICO_HUECO_S = 900.0        # lo que pasa UNA vez (primer baile, pastel…): tomas a menos de esto son el mismo momento
CONTRADICCIONES_AVISO = 10   # (2410) con más tomas que esto en que la IA y la hora no cuadran, se avisa
DESORDEN_RELOJ = 0.15        # parte de lo que la IA vio fuera del orden del día para culpar al reloj
FOTOS_IA_TOPE = 60           # (2402) fotos que miraría la IA grande cuando hay más de MAX_FOTOS_IA
FOTOS_CASI_IGUAL = 10        # bits distintos (de 64) del dhash para decir «casi la misma foto»
FOTOS_RAFAGA_S = 3.0         # y seguidas a menos de esto
FOTOS_PAUSA_S = 120.0        # una pausa del fotógrafo de más de esto separa dos grupos

RESUMEN = {}                 # lo del último aplicar(): lugares, traslados, puesta de sol, cuentas, segundos
AVISOS = []                  # los avisos del último aplicar() (analizar_material los suma a los del evento)
_candado = threading.Lock()


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _dt(it, campo="hora"):
    try:
        return datetime.datetime.fromisoformat(str(it[campo])).replace(tzinfo=None)
    except (KeyError, TypeError, ValueError):
        return None


def _hhmm(dt):
    return dt.strftime("%H:%M") if dt else "?"


def _fiable(it):
    return it.get("reloj") != "dudoso"


def _ia_mom(it):
    m = (it.get("ia") or {}).get("momento")
    return m if m in MOMENTOS else None


# ------------------------------------------------------------------ GPS de cada archivo (una vez, a gps.json)
_ISO6709 = re.compile(r"([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)")
_ZONA = re.compile(r"([+-])(\d{2}):?(\d{2})\s*$")


def _gps_video(ruta):
    """[lat, lon, precisión m o None, minutos de la zona horaria o None] de un video, o [] si no trae ubicación. Solo
    las etiquetas del contenedor (ffprobe, sin leer la imagen): ~60 ms."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", ruta],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
                       creationflags=rutas.SIN_VENTANA)
    tags = {str(k).lower(): v for k, v in ((json.loads(r.stdout or "{}").get("format") or {}).get("tags") or {}).items()}
    m = _ISO6709.match(str(tags.get("com.apple.quicktime.location.iso6709") or tags.get("location") or "").strip())
    if not m:
        return []
    lat, lon = float(m.group(1)), float(m.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return []
    try:
        prec = round(float(tags.get("com.apple.quicktime.location.accuracy.horizontal")), 1)
    except (TypeError, ValueError):
        prec = None
    z = _ZONA.search(str(tags.get("com.apple.quicktime.creationdate") or ""))
    zona = (1 if z.group(1) == "+" else -1) * (int(z.group(2)) * 60 + int(z.group(3))) if z else None
    return [lat, lon, prec, zona]


def _gps_foto(ruta):
    """Lo mismo de una foto, por su EXIF (solo se abre la cabecera)."""
    from PIL import Image
    with Image.open(ruta) as im:
        g = im.getexif().get_ifd(0x8825)
    if not g or not g.get(2) or not g.get(4):
        return []

    def grados(v, ref):
        x = float(v[0]) + float(v[1]) / 60.0 + float(v[2]) / 3600.0
        return -x if str(ref).strip().upper() in ("S", "W") else x
    lat, lon = grados(g[2], g.get(1, "N")), grados(g[4], g.get(3, "E"))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return []
    try:
        prec = round(float(g.get(31)), 1) if g.get(31) is not None else None
    except (TypeError, ValueError):
        prec = None
    return [lat, lon, prec, None]


def _leer_json(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _guardar_json(ruta, datos):
    tmp = "%s.%d-%d.tmp" % (ruta, os.getpid(), threading.get_ident())
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
        os.replace(tmp, ruta)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _gps_de(items):
    """{id(item): [lat, lon, precisión, zona]} de los archivos que traen ubicación. Los videos y las fotos que el
    análisis marcó con «gps» (y los videos de antes del 15-dic, sin esa marca) se leen UNA vez; lo leído, también el
    «no trae», queda en gps.json por nombre|tamaño."""
    cand = [it for it in items if it.get("ruta") and (it.get("gps") or (it.get("tipo") == "video" and "gps" not in it
                                                                         and "codec" not in it))]
    if not cand:
        return {}
    with _candado:
        cache = _leer_json(CACHE_GPS)
        claves, falta = {}, []
        for it in cand:
            try:
                k = "%s|%d" % (os.path.basename(it["ruta"]), os.path.getsize(it["ruta"]))
            except OSError:
                continue
            claves[id(it)] = k
            if k not in cache:
                falta.append(it)
        if falta:
            def uno(it):
                try:
                    return _gps_foto(it["ruta"]) if it.get("tipo") == "foto" else _gps_video(it["ruta"])
                except Exception:
                    return None                              # no se pudo leer ahora: se intenta la próxima vez
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max(1, min(12, len(falta)))) as ex:
                leidos = list(ex.map(uno, falta))
            nuevos = 0
            for it, g in zip(falta, leidos):
                if g is not None:
                    cache[claves[id(it)]] = g
                    nuevos += 1
            if nuevos:
                try:
                    _guardar_json(CACHE_GPS, cache)
                except Exception:
                    pass
            RESUMEN["gps_leidos"] = nuevos
    out = {}
    for it in cand:
        g = cache.get(claves.get(id(it)))
        if g and len(g) >= 2:
            out[id(it)] = g
    return out


def _metros(a, b):
    """Metros entre dos puntos (lat, lon) cercanos (plano local: sobra para unos kilómetros)."""
    dy = (b[0] - a[0]) * 111320.0
    dx = (b[1] - a[1]) * 111320.0 * math.cos(math.radians((a[0] + b[0]) / 2.0))
    return math.hypot(dx, dy)


def _centro(puntos):
    return (sum(p[0] for p in puntos) / len(puntos), sum(p[1] for p in puntos) / len(puntos))


def _agrupar(puntos):
    """[(lat, lon)] en orden de hora -> el grupo de cada uno (0, 1…) o None si queda suelto. Cada punto va al grupo
    cuyo centro tiene a menos de RADIO_LUGAR_M, o abre uno; luego se juntan los grupos con centros a menos de eso y los
    de un solo punto (un salto del GPS) se quitan."""
    grupos = []                                             # cada uno: lista de índices
    for k, p in enumerate(puntos):
        mejor, d_mejor = None, RADIO_LUGAR_M
        for g in grupos:
            d = _metros(_centro([puntos[i] for i in g]), p)
            if d <= d_mejor:
                mejor, d_mejor = g, d
        if mejor is None:
            grupos.append([k])
        else:
            mejor.append(k)
    juntado = True
    while juntado and len(grupos) > 1:
        juntado = False
        for a in range(len(grupos)):
            for b in range(a + 1, len(grupos)):
                if _metros(_centro([puntos[i] for i in grupos[a]]), _centro([puntos[i] for i in grupos[b]])) \
                        <= RADIO_LUGAR_M:
                    grupos[a] += grupos.pop(b)
                    juntado = True
                    break
            if juntado:
                break
    if len(grupos) > 1 or (grupos and len(grupos[0]) >= LUGAR_MIN):
        grupos = [g for g in grupos if len(g) >= LUGAR_MIN]
    grupos.sort(key=min)                                    # LUGAR 1 = el primero del día
    de = [None] * len(puntos)
    for n, g in enumerate(grupos):
        for i in g:
            de[i] = n
    return de, [_centro([puntos[i] for i in g]) for g in grupos]


def _lugares(items, log):
    """(2403, 2404, 2405) El lugar de cada archivo. Devuelve el resumen de los lugares."""
    gps = _gps_de(items)
    anclas = sorted((it for it in items if id(it) in gps and _fiable(it) and _dt(it) is not None
                     and (gps[id(it)][2] is None or gps[id(it)][2] <= PRECISION_MAX_M)), key=_dt)
    RESUMEN["con_gps"] = len(gps)
    if not anclas:
        return []
    puntos = [(gps[id(it)][0], gps[id(it)][1]) for it in anclas]
    de, centros = _agrupar(puntos)
    if not centros:
        return []
    zonas = sorted(gps[id(it)][3] for it in anclas if len(gps[id(it)]) > 3 and gps[id(it)][3] is not None)
    centro = _centro(puntos)
    RESUMEN["centro"] = (centro[0], centro[1], zonas[len(zonas) // 2] if zonas else None)   # para el sol; no se guarda
    lugares = []
    for n in range(len(centros)):
        suyos = [it for it, g in zip(anclas, de) if g == n]
        votos = [_ia_mom(it) for it in suyos if _ia_mom(it)] or [it.get("momento") for it in suyos
                                                                  if it.get("momento") in MOMENTOS]
        mom = max(sorted(set(votos)), key=votos.count) if votos else None
        lugares.append({"n": n + 1, "mom": mom, "gps": len(suyos), "desde": _hhmm(_dt(suyos[0])),
                        "hasta": _hhmm(_dt(suyos[-1])),
                        "m": [int(round(_metros(centros[n], c))) for c in centros]})
    for it, g in zip(anclas, de):
        if g is not None:
            it["der"].update(lugar=g + 1, lugar_por="gps")
            if lugares[g]["mom"]:
                it["der"]["lugar_mom"] = lugares[g]["mom"]
    # ---- el traslado: entre dos archivos con GPS seguidos de lugares distintos, el hueco más largo sin ninguna toma
    firmes = [(it, g) for it, g in zip(anclas, de) if g is not None]
    cambios = [(a, b) for a, b in zip(firmes, firmes[1:]) if a[1] != b[1]]
    traslados, cortes = [], []                            # cortes: (desde, hasta, lugar antes, lugar después)
    fiables = sorted((it for it in items if _fiable(it) and _dt(it) is not None), key=_dt)
    if _mejora(2405) and 0 < len(cambios) <= VAIVEN_MAX:
        for (a, ga), (b, gb) in cambios:
            ta, tb = _dt(a) + datetime.timedelta(seconds=float(a.get("dur") or 0)), _dt(b)
            if tb <= ta:
                ta = _dt(a)
            dentro = [it for it in fiables if ta < _dt(it) < tb and id(it) not in gps]
            marcas = [(ta, a)] + [(_dt(it), it) for it in dentro] + [(tb, b)]
            fin = [(t + datetime.timedelta(seconds=float(x.get("dur") or 0)) if x is not a else t)
                   for t, x in marcas]                     # una toma larga llena su hueco
            k = max(range(len(marcas) - 1), key=lambda i: (marcas[i + 1][0] - min(fin[i], marcas[i + 1][0])))
            desde, hasta = min(fin[k], marcas[k + 1][0]), marcas[k + 1][0]
            cortes.append((desde, hasta, ga, gb))
            marcas[k][1]["der"]["traslado"] = "sale"
            marcas[k + 1][1]["der"]["traslado"] = "llega"
            traslados.append({"de": ga + 1, "a": gb + 1, "desde": _hhmm(desde), "hasta": _hhmm(hasta),
                              "min": round((hasta - desde).total_seconds() / 60.0, 1),
                              "gps_desde": _hhmm(ta), "gps_hasta": _hhmm(tb),      # último y primer archivo con GPS
                              "m": int(round(_metros(centros[ga], centros[gb])))})
    elif len(cambios) > VAIVEN_MAX:
        RESUMEN["vaiven"] = len(cambios)
    RESUMEN["traslados"] = traslados
    # ---- (2404) lo que no trae GPS hereda el lugar del archivo con GPS más cercano en hora
    if _mejora(2404) and firmes:
        horas = [_dt(it) for it, _ in firmes]
        fines = [_dt(it) + datetime.timedelta(seconds=float(it.get("dur") or 0)) for it, _ in firmes]
        import bisect
        for it in fiables:
            if "lugar" in it["der"]:
                continue
            t = _dt(it)
            k = bisect.bisect_right(horas, t)             # firmes[k-1] empieza antes o a la vez; firmes[k], después
            antes = (max(0.0, (t - fines[k - 1]).total_seconds()), firmes[k - 1][1]) if k > 0 else None
            despues = ((horas[k] - t).total_seconds(), firmes[k][1]) if k < len(firmes) else None
            if antes and despues and antes[1] != despues[1]:
                corte = next((c for c in cortes if c[2] == antes[1] and c[3] == despues[1]
                              and fines[k - 1] - datetime.timedelta(seconds=1) <= c[0] and c[1] <= horas[k]), None)
                if corte:                                 # en la ventana del traslado: antes o después del hueco
                    g = antes[1] if t <= corte[0] else despues[1]
                    d = antes[0] if g == antes[1] else despues[0]
                else:
                    d, g = min(antes, despues)
            elif antes and despues:
                d, g = min(antes[0], despues[0]), antes[1]
            else:
                d, g = antes or despues
                if d > HEREDA_MAX_MIN * 60.0:
                    continue                              # muy lejos de todo lo que tiene GPS: no se sabe
            it["der"].update(lugar=g + 1, lugar_por="cercano", lugar_min=round(d / 60.0, 1))
            if lugares[g]["mom"]:
                it["der"]["lugar_mom"] = lugares[g]["mom"]
        # los de reloj dudoso: si lo que se ve es el momento de UN solo lugar, ese
        por_mom = {}
        for lg in lugares:
            por_mom.setdefault(lg["mom"], []).append(lg["n"])
        for it in items:
            if "lugar" in it["der"] or _fiable(it):
                continue
            m = _ia_mom(it) or it.get("momento")
            if m and len(por_mom.get(m) or ()) == 1:
                it["der"].update(lugar=por_mom[m][0], lugar_por="momento", lugar_mom=m)
    for lg in lugares:
        lg["items"] = sum(1 for it in items if it["der"].get("lugar") == lg["n"])
    if log:
        txt = " y ".join("LUGAR %d (%s, %d con GPS, %d en total)" % (
            lg["n"], NOMBRE.get(lg["mom"], "sin momento claro"), lg["gps"], lg["items"]) for lg in lugares)
        if len(lugares) > 1:
            txt += ", a %d m" % max(max(lg["m"]) for lg in lugares)
        for tr in traslados:
            txt += ". Traslado de LUGAR %d a LUGAR %d entre las %s y las %s (%.0f min sin tomas)" % (
                tr["de"], tr["a"], tr["desde"], tr["hasta"], tr["min"])
        if RESUMEN.get("vaiven"):
            txt += ". Van y vienen entre los lugares (%d cambios): no se marca un traslado" % RESUMEN["vaiven"]
        log("Lugares por GPS: %s." % txt)
    return lugares


# ------------------------------------------------------------------ (2406) el sol de ese día y de ese lugar
def sol(fecha, lat, lon):
    """(amanecer, puesta, fin del crepúsculo civil, inicio del crepúsculo civil) en minutos UTC desde las 00:00 de esa
    fecha (pueden pasar de 1440 o ser negativos), con la fórmula de la NOAA (error de 1-2 min); None donde el sol no
    sale o no se pone ese día."""
    n = fecha.timetuple().tm_yday
    g = 2.0 * math.pi / 365.0 * (n - 1)
    ecu = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                    - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
           + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)

    def angulo(cenit):
        x = math.cos(math.radians(cenit)) / (math.cos(la) * math.cos(dec)) - math.tan(la) * math.tan(dec)
        return math.degrees(math.acos(x)) if -1.0 <= x <= 1.0 else None
    dia, civil = angulo(90.833), angulo(96.0)
    medio = 720.0 - 4.0 * lon - ecu
    return (medio - 4.0 * dia if dia is not None else None, medio + 4.0 * dia if dia is not None else None,
            medio + 4.0 * civil if civil is not None else None, medio - 4.0 * civil if civil is not None else None)


def _luz_del_dia(items, log):
    c = RESUMEN.get("centro")
    if not c:                                             # con el lugar por GPS apagado (2403): el sol se calcula igual
        gps = _gps_de(items)
        if not gps:
            return
        zonas = sorted(g[3] for g in gps.values() if len(g) > 3 and g[3] is not None)
        c = _centro([(g[0], g[1]) for g in gps.values()]) + (zonas[len(zonas) // 2] if zonas else None,)
    lat, lon, zona = c
    if zona is None:
        zona = int(round(lon / 15.0)) * 60               # sin la zona del celular: la del huso de esa longitud
    cuenta = {}
    por_dia = {}
    for it in items:
        t = _dt(it)
        if t is None or not _fiable(it):
            continue
        dia = (t - datetime.timedelta(hours=6)).date()    # la fiesta pasa de medianoche: es el mismo día
        if dia not in por_dia:
            am, pu, civ, civ0 = sol(dia, lat, lon)
            base = datetime.datetime.combine(dia, datetime.time())
            por_dia[dia] = tuple(base + datetime.timedelta(minutes=x + zona) if x is not None else None
                                 for x in (am, pu, civ, civ0))
        am, pu, civ, civ0 = por_dia[dia]
        if pu is None:
            continue
        if t >= (civ or pu) or (civ0 is not None and t < civ0):
            luz = "noche"
        elif t >= pu - datetime.timedelta(minutes=HORA_DORADA_MIN):
            luz = "atardecer"
        else:
            luz = "dia"
        it["der"].update(luz_dia=luz, sol=int(round((t - pu).total_seconds() / 60.0)), puesta=_hhmm(pu))
        cuenta[luz] = cuenta.get(luz, 0) + 1
    if por_dia:
        d0 = min(por_dia)
        RESUMEN["sol"] = {"amanecer": _hhmm(por_dia[d0][0]), "puesta": _hhmm(por_dia[d0][1]),
                          "noche": _hhmm(por_dia[d0][2]), "zona_min": zona, **cuenta}
        if log and por_dia[d0][1]:
            log("Puesta de sol a las %s (noche cerrada a las %s): %d archivos de día, %d al atardecer y %d de noche." % (
                _hhmm(por_dia[d0][1]), _hhmm(por_dia[d0][2]), cuenta.get("dia", 0), cuenta.get("atardecer", 0),
                cuenta.get("noche", 0)))


# ------------------------------------------------------------------ (2407) la luz de cada lugar
def _rasgos(it):
    """[luz, negro, saturación, calidez, grises] medios de la toma (lo de analizar_material._rasgos, sin los negros)."""
    c = [x for x in (it.get("color") or []) if isinstance(x, (list, tuple)) and len(x) >= 7 and x[0] > 0.05]
    if not c:
        return None
    n = float(len(c))
    cg = [x for x in c if x[6] > 0.02 and sum(x[3:6]) > 0]
    cal = sum((x[3] - x[5]) / (x[3] + x[4] + x[5]) for x in cg) / len(cg) if cg else 0.0
    return [sum(x[0] for x in c) / n, sum(x[1] for x in c) / n, sum(x[2] for x in c) / n, cal, sum(x[6] for x in c) / n]


def _mediana(v):
    v = sorted(v)
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2.0


def _luz_del_lugar(items, lugares, log):
    """La luz de cada lugar como PISTA (no cambia nada): con los videos que traen GPS se saca la luz típica de cada
    lugar (mediana de luz, negros, saturación, calidez y grises) y se mide cuántos de esos mismos videos caerían en su
    lugar solo por la luz (sacando cada uno de su grupo). Si acierta LUZ_ACIERTO o más, cada video lleva a qué lugar se
    parece su luz («luz_de») y si es el suyo («luz_ok»)."""
    if len(lugares) < 2:
        return
    vids = [(it, _rasgos(it)) for it in items if it.get("tipo") == "video"]
    vids = [(it, r) for it, r in vids if r]
    ref = [(it, r) for it, r in vids if it["der"].get("lugar_por") == "gps"]
    por = {}
    for it, r in ref:
        por.setdefault(it["der"]["lugar"], []).append(r)
    por = {n: rs for n, rs in por.items() if len(rs) >= LUZ_MIN_VIDEOS}
    if len(por) < 2:
        return
    todos = [r for rs in por.values() for r in rs]
    esc = []
    for k in range(5):
        med = _mediana([r[k] for r in todos])
        esc.append(max(1e-4, 1.4826 * _mediana([abs(r[k] - med) for r in todos])))

    def cerca(r, centros):
        return min(centros, key=lambda n: sum(((r[k] - centros[n][k]) / esc[k]) ** 2 for k in range(5)))
    centros = {n: [_mediana([r[k] for r in rs]) for k in range(5)] for n, rs in por.items()}
    bien = total = 0
    for it, r in ref:
        n = it["der"]["lugar"]
        if n not in por:
            continue
        sin = [x for x in por[n] if x is not r]
        c2 = dict(centros)
        c2[n] = [_mediana([x[k] for x in sin]) for k in range(5)]
        bien += cerca(r, c2) == n
        total += 1
    acierto = bien / float(total) if total else 0.0
    RESUMEN["luz_lugar"] = {"videos": total, "aciertos": bien, "acierto": round(acierto, 3),
                            "lugares": {n: [round(x, 3) for x in c] for n, c in centros.items()}}
    if acierto < LUZ_ACIERTO:
        if log:
            log("La luz no distingue los lugares en este evento (acierta %d de %d videos con GPS): no se usa de pista." % (
                bien, total))
        return
    distinta = 0
    for it, r in vids:
        n = cerca(r, centros)
        it["der"]["luz_de"] = n
        if "lugar" in it["der"]:
            it["der"]["luz_ok"] = n == it["der"]["lugar"]
            distinta += n != it["der"]["lugar"]
    RESUMEN["luz_lugar"]["distinta"] = distinta
    if log:
        log("La luz de cada lugar es distinta y estable: sola acierta el lugar de %d de %d videos con GPS (%d %%); %d "
            "videos tienen la luz de otro lugar que el suyo (solo se anota)." % (bien, total, round(100 * acierto),
                                                                               distinta))


# ------------------------------------------------------------------ (2408) el subcapítulo dentro del momento
ORDEN_SUB = {"IGLESIA": ("entrada", "lectura", "votos", "lazo", "anillos", "bendición", "beso", "firma", "salida"),
             "FIESTA": ("entrada", "primer baile", "vals", "brindis", "comida", "pastel", "ramo", "liga",
                        "última muñeca", "zapatilla", "coronación", "baile sorpresa", "velas", "piñata", "bengalas",
                        "baile libre")}
# lo que dicen la 12B (detalle.clave, instantes, etiquetas) y CLIP (ia_tomas.clave) -> (momento, subcapítulo);
# momento None = vale en los dos (la entrada a la iglesia y la entrada al salón)
CLAVE_SUB = {
    "entrada": (None, "entrada"), "votos": ("IGLESIA", "votos"), "anillos": ("IGLESIA", "anillos"),
    "beso": ("IGLESIA", "beso"), "firma": ("IGLESIA", "firma"), "salida": ("IGLESIA", "salida"),
    "lazo": ("IGLESIA", "lazo"), "bendicion": ("IGLESIA", "bendición"), "agua": ("IGLESIA", "agua"),
    "vela": ("IGLESIA", "vela"), "diploma": ("IGLESIA", "diploma"), "birrete": ("IGLESIA", "birrete"),
    "primer_baile": ("FIESTA", "primer baile"), "primer baile": ("FIESTA", "primer baile"), "vals": ("FIESTA", "vals"),
    "brindis": ("FIESTA", "brindis"), "pastel": ("FIESTA", "pastel"), "ramo": ("FIESTA", "ramo"),
    "liga": ("FIESTA", "liga"), "bengalas": ("FIESTA", "bengalas"), "ultima_muneca": ("FIESTA", "última muñeca"),
    "zapatilla": ("FIESTA", "zapatilla"), "zapatillas": ("FIESTA", "zapatilla"),
    "coronacion": ("FIESTA", "coronación"), "corona": ("FIESTA", "coronación"),
    "baile_sorpresa": ("FIESTA", "baile sorpresa"), "velas": ("FIESTA", "velas"), "pinata": ("FIESTA", "piñata"),
    "baile": ("FIESTA", "baile libre")}
UNA_VEZ = ("entrada", "anillos", "beso", "firma", "salida", "primer baile", "vals", "pastel", "ramo", "liga",
           "última muñeca", "zapatilla", "coronación")
PRIMERO = ("entrada", "primer baile", "vals")            # de varios tramos parecidos, vale el primero del día
# lo que solo existe en un tipo de evento (como vision_ia.DETALLE_CLAVES): CLIP ve «velas» y «vals» en una boda
SUB_SOLO = {"votos": ("boda",), "anillos": ("boda", "xv"), "beso": ("boda",), "firma": ("boda",), "lazo": ("boda",),
            "primer baile": ("boda", "xv"), "ramo": ("boda",), "liga": ("boda",), "bengalas": ("boda",),
            "vals": ("xv",), "última muñeca": ("xv",), "zapatilla": ("xv",), "coronación": ("xv",),
            "baile sorpresa": ("xv",), "velas": ("cumpleanos",), "piñata": ("cumpleanos",),
            "agua": ("bautizo",), "vela": ("bautizo",), "diploma": ("graduacion",), "birrete": ("graduacion",)}
FASE_MOM = {"ceremonia": "IGLESIA", "recepcion": "FIESTA", "fiesta": "FIESTA", "preparativos": "MAQUILLAJE"}
CLIP_MIN = 0.8


def _tipo_evento():
    """«boda», «xv»… del estado del programa, o "" si no se sabe (entonces vale todo)."""
    try:
        with open(rutas.ESTADO, encoding="utf-8") as f:
            return str(json.load(f).get("tipo_evento") or "").lower()
    except Exception:
        return ""


def _sub_de(clave, base, tipo=""):
    """(momento, subcapítulo) de una palabra de la IA si vale en el momento `base` (None = el que diga la palabra) y
    en ese tipo de evento."""
    par = CLAVE_SUB.get(str(clave or "").strip().lower())
    if not par or (tipo and par[1] in SUB_SOLO and tipo not in SUB_SOLO[par[1]]):
        return None
    mom = par[0] or (base if base in ORDEN_SUB else None)
    if mom is None or (base in ORDEN_SUB and mom != base):
        return None
    return mom, par[1]


def _subcapitulos(items):
    cuenta = 0
    tipo = _tipo_evento()
    con = []                                               # (item, peso) de los que llevan sub, para lo que pasa una vez
    for it in items:
        ia = it.get("ia") or {}
        det = ia.get("detalle") or {}
        base = FASE_MOM.get(det.get("fase")) or (it.get("momento") if it.get("momento") in MOMENTOS else None)
        if base == "MAQUILLAJE":
            continue
        inst = [x for x in ia.get("instantes") or [] if isinstance(x, (list, tuple)) and len(x) > 1]
        visto = {}                                         # subcapítulo -> cuántos instantes
        linea = []                                         # (segundo, subcapítulo) en orden
        for x in inst:
            for e in x[1] or []:
                p = _sub_de(e, base, tipo)
                if p:
                    visto[p] = visto.get(p, 0) + 1
                    try:
                        linea.append((float(x[0]), p))
                    except (TypeError, ValueError):
                        pass
        par = por = None
        p = _sub_de(det.get("clave"), base, tipo)
        if p:
            par, por = p, "clave"
        if par is None and visto:
            fuertes = {k: n for k, n in visto.items() if k[1] != "baile libre"} or visto
            mejor = max(sorted(fuertes), key=lambda k: fuertes[k])
            if fuertes[mejor] >= 2 or fuertes[mejor] * 3 >= len(inst):
                par, por = mejor, "instantes"
        if par is None:
            for e in ia.get("etiquetas") or []:
                p = _sub_de(e, base, tipo)
                if p:
                    par, por = p, "etiquetas"
                    break
        if par is None and base in ORDEN_SUB:
            if base == "FIESTA" and det.get("accion") == "bailan":
                par, por = ("FIESTA", "baile libre"), "accion"
            elif base == "FIESTA" and det.get("accion") == "comen":
                par, por = ("FIESTA", "comida"), "accion"
            elif base == "IGLESIA" and det.get("accion") == "hablan":
                par, por = ("IGLESIA", "lectura"), "accion"
        if par is None and not ia.get("v"):                # lo que la 12B no miró (fotos): lo que dice CLIP, si es claro
            for c in (it.get("ia_tomas") or {}).get("clave") or ():
                try:
                    if len(c) == 3 and float(c[2]) >= CLIP_MIN:
                        p = _sub_de(c[1], it.get("momento") if it.get("momento") in ORDEN_SUB else base, tipo)
                        if p:
                            par, por = p, "clip"
                            break
                except (TypeError, ValueError):
                    pass
        if par is None:
            continue
        it["der"].update(sub=par[1], sub_mom=par[0], sub_por=por)
        con.append((it, (2.0 if por == "clave" else 1.0) + min(1.0, visto.get(par, 0) / 10.0)))
        # los tramos de una toma con varios subcapítulos (del cuadro por cuadro de la IA)
        en_t = {}                                          # un solo subcapítulo por cuadro: el de la toma si está
        for t, p in sorted(linea):
            if p[0] == par[0] and (t not in en_t or p[1] == par[1]):
                en_t[t] = p[1]
        linea = sorted(en_t.items())
        if len({s for _, s in linea}) >= 2:
            tramos = []
            for t, s in linea:
                if tramos and tramos[-1][2] == s:
                    tramos[-1][1] = t
                else:
                    if tramos:
                        tramos[-1][1] = max(tramos[-1][1], t)
                    tramos.append([t, t, s])
            dur = float(it.get("dur") or 0)
            if tramos and dur > tramos[-1][1]:
                tramos[-1][1] = dur
            tramos = [[round(a, 1), round(b, 1), s] for a, b, s in tramos if b > a]
            if len(tramos) >= 2:
                it["der"]["subs"] = tramos[:12]
    # lo que pasa UNA vez: vale su tramo del día (tomas seguidas a menos de UNICO_HUECO_S); lo de fuera no lo es
    for sub in UNA_VEZ:
        for mom in ORDEN_SUB:
            sel = sorted(((it, w) for it, w in con if it["der"].get("sub") == sub and it["der"].get("sub_mom") == mom
                          and _fiable(it) and _dt(it) is not None), key=lambda p: _dt(p[0]))
            if len(sel) < 2:
                continue
            tramos = [[sel[0]]]
            for a, b in zip(sel, sel[1:]):
                fin_a = _dt(a[0]) + datetime.timedelta(seconds=float(a[0].get("dur") or 0))
                if (_dt(b[0]) - fin_a).total_seconds() <= UNICO_HUECO_S:
                    tramos[-1].append(b)
                else:
                    tramos.append([b])
            if len(tramos) < 2:
                continue
            pesos = [sum(w for _, w in t) for t in tramos]
            if sub in PRIMERO:
                k = next(i for i, p in enumerate(pesos) if p * 2 >= max(pesos))
            else:
                k = pesos.index(max(pesos))
            for i, t in enumerate(tramos):
                if i == k:
                    continue
                for it, _w in t:
                    det = (it.get("ia") or {}).get("detalle") or {}
                    baila = det.get("accion") == "bailan" or "baile" in ((it.get("ia") or {}).get("etiquetas") or [])
                    if mom == "FIESTA" and sub in ("primer baile", "vals") and baila:
                        it["der"].update(sub="baile libre", sub_por="fuera del %s" % sub)
                    else:
                        for c in ("sub", "sub_mom", "sub_por"):
                            it["der"].pop(c, None)
                    it["der"].pop("subs", None)
    # las fotos sin subcapítulo toman el del video que se grababa a esa hora en su mismo momento
    vids = sorted(((_dt(it), it) for it in items if it.get("tipo") != "foto" and "sub" in it["der"] and _fiable(it)
                   and _dt(it) is not None), key=lambda p: p[0])
    if vids:
        import bisect
        horas = [t for t, _ in vids]
        for it in items:
            if it.get("tipo") != "foto" or "sub" in it["der"] or not _fiable(it):
                continue
            t = _dt(it)
            if t is None:
                continue
            k = bisect.bisect_right(horas, t + datetime.timedelta(seconds=30))
            for t0, v in reversed(vids[max(0, k - 4):k]):
                seg = (t - t0).total_seconds()
                if -30.0 <= seg <= float(v.get("dur") or 0) + 30.0 and v["der"].get("sub_mom") == it.get("momento"):
                    s = v["der"]["sub"]
                    for a, b, s2 in v["der"].get("subs") or ():
                        if a <= seg <= b:
                            s = s2
                    it["der"].update(sub=s, sub_mom=v["der"]["sub_mom"], sub_por="video")
                    break
    for it in items:
        d = it["der"]
        if "sub" in d:
            orden = ORDEN_SUB.get(d.get("sub_mom")) or ()
            if d["sub"] in orden:
                d["sub_n"] = orden.index(d["sub"]) + 1
            cuenta += 1
    return cuenta


# ------------------------------------------------------------------ (2409) la confianza del momento
def _confianza(items, lugares):
    fiables = sorted((it for it in items if _fiable(it) and _dt(it) is not None and it.get("momento") in MOMENTOS),
                     key=_dt)
    pos = {id(it): k for k, it in enumerate(fiables)}
    dos_lugares = len({lg["mom"] for lg in lugares if lg["mom"] in ("IGLESIA", "FIESTA")}) >= 2
    cuenta = {}
    for it in items:
        m = it.get("momento")
        if m not in MOMENTOS:
            continue
        d = it["der"]
        favor, contra, firme, grave = [], [], 0, 0
        gps_si = gps_no = False                            # su propio GPS: lo más firme que hay (más que la IA)
        if it.get("por") == "manual":
            d.update(conf="seguro", conf_por="lo pusiste a mano")
            cuenta["seguro"] = cuenta.get("seguro", 0) + 1
            continue
        ia = _ia_mom(it)
        if ia == m:
            favor.append("la IA lo vio")
            firme += 1
        elif ia:
            contra.append("la IA vio %s" % NOMBRE[ia])
            grave += 1
        else:
            clip = (it.get("ia_tomas") or {}).get("mom")
            if isinstance(clip, dict) and clip:
                try:
                    arg = max(sorted(clip), key=lambda k: float(clip[k] or 0))
                    p = float(clip[arg] or 0)
                    if arg == m and p >= 0.6:
                        favor.append("CLIP de acuerdo")
                    elif arg != m and arg in MOMENTOS and p >= 0.8:
                        contra.append("CLIP ve %s" % NOMBRE[arg])
                except (TypeError, ValueError):
                    pass
        lm = d.get("lugar_mom")
        if dos_lugares and m in ("IGLESIA", "FIESTA") and lm in ("IGLESIA", "FIESTA") and \
                d.get("lugar_por") in ("gps", "cercano"):
            suyo = d["lugar_por"] == "gps"
            if lm == m:
                favor.append("su GPS es el de LUGAR %d" % d["lugar"] if suyo else "a esa hora se grababa en LUGAR %d"
                             % d["lugar"])
                firme += suyo
                gps_si = suyo
            else:
                contra.append(("su GPS es el de LUGAR %d (%s)" if suyo else "a esa hora se grababa en LUGAR %d (%s)")
                              % (d["lugar"], NOMBRE[lm]))
                grave += suyo
                gps_no = suyo
        elif m == "MAQUILLAJE" and lm in ("IGLESIA", "FIESTA") and d.get("lugar_por") in ("gps", "cercano"):
            # arreglarse en el mismo sitio de la ceremonia o del salón pasa: cuenta en contra, pero nunca sola
            contra.append("a esa hora se grababa en LUGAR %d (%s)" % (d["lugar"], NOMBRE[lm]))
        if not _fiable(it):
            contra.append("reloj dudoso" + (" (por las fotos de su misma cámara serían las %s)" % d["hora_gemela"][11:16]
                                           if d.get("hora_gemela") else ""))
        elif id(it) in pos:
            k = pos[id(it)]
            vec = fiables[max(0, k - 2):k] + fiables[k + 1:k + 3]
            iguales = sum(1 for v in vec if v.get("momento") == m)
            if vec and iguales == len(vec):
                favor.append("la hora cuadra con sus vecinas")
            elif len(vec) >= 2 and iguales == 0:
                contra.append("sola entre tomas de otro momento")
        if gps_no or (grave and not gps_si) or len(contra) >= 2:
            conf = "dudoso"
        elif not contra and ((firme and len(favor) >= 2) or len(favor) >= 3):
            conf = "seguro"
        else:
            conf = "probable"
        d["conf"] = conf
        d["conf_por"] = ", ".join(favor) + ("; en contra: " if favor and contra else "en contra: " if contra else "") \
            + ", ".join(contra) if (favor or contra) else "solo por la hora"
        cuenta[conf] = cuenta.get(conf, 0) + 1
    return cuenta


# ------------------------------------------------------------------ (2410) la IA y la hora no cuadran
def _fuera_de_orden(seq):
    """Cuántos de una lista de momentos (ya en orden de hora) sobran para que vaya MAQUILLAJE -> IGLESIA -> FIESTA."""
    mejor = [0, 0, 0]                                     # la subsecuencia en orden más larga que acaba en cada momento
    for m in seq:
        k = MOMENTOS.index(m)
        mejor[k] = max(mejor[:k + 1]) + 1
    return len(seq) - max(mejor) if seq else 0


def _ia_contra_hora(items, log):
    """Con más de CONTRADICCIONES_AVISO tomas en que lo que vio la IA no es lo que tocaba por la hora, se dice (antes se
    resolvía en silencio) y se dice de qué tiene pinta: si lo que la IA vio SÍ va en el orden del día según el reloj,
    los cortes por la hora salieron corridos (no es el reloj); si no, el reloj de esa cámara o material de otro evento."""
    vistos = [it for it in items if _ia_mom(it) and _fiable(it) and _dt(it) is not None]
    contra = [it for it in vistos if it["der"].get("mom_hora") in MOMENTOS and it["der"]["mom_hora"] != _ia_mom(it)]
    RESUMEN["ia_contra_hora"] = {"vistas": len(vistos), "contra": len(contra)}
    if len(contra) <= CONTRADICCIONES_AVISO:
        return
    camaras = {}
    for it in vistos:
        camaras.setdefault((str(it.get("camara") or "sin nombre"), "fotos" if it.get("tipo") == "foto" else "videos"),
                           []).append(it)
    malas = []
    for (cam, clase), g in sorted(camaras.items()):
        g.sort(key=_dt)
        fuera = _fuera_de_orden([_ia_mom(i) for i in g])
        if len(g) >= 6 and fuera >= 3 and fuera > DESORDEN_RELOJ * len(g):
            malas.append("%s (%s): %d de %d" % (cam, clase, fuera, len(g)))
    RESUMEN["ia_contra_hora"]["camaras"] = malas
    if malas:
        porque = ("lo que la IA ve no sigue el orden del día según el reloj de %s fuera de orden: ese reloj está mal "
                  "puesto o hay material de otro evento" % "; ".join(malas))
    else:
        primeras = {}
        for it in sorted(vistos, key=_dt):
            primeras.setdefault(_ia_mom(it), _hhmm(_dt(it)))
        porque = ("lo que la IA ve sí va en el orden del día, así que no es el reloj: los cortes por la hora salieron "
                  "corridos (la IA ve %s)" % ", ".join("%s desde las %s" % (NOMBRE[m], primeras[m]) for m in MOMENTOS
                                                        if m in primeras))
    aviso = ("La IA y la hora no cuadran en %d de las %d tomas que la IA vio: %s. Manda lo que vio la IA; mira la "
             "Línea del día si algo quedó en el momento equivocado." % (len(contra), len(vistos), porque))
    AVISOS.append(aviso)
    if log:
        log("Aviso: " + aviso)


# ------------------------------------------------------------------ (2411) el video de la cámara de fotos
GEMELA_PEGADA_S = 120.0      # una foto de esa cámara a menos de esto del inicio o del final del video
GEMELA_FOTOS_MIN = 20        # fotos de la cámara con el reloj ya corregido para fiarse de su corrimiento


def _hora_gemela(items):
    """Los relojes de varias cámaras por el SONIDO ya existen (analizar_material._sincronizar_por_audio), y «fotos y
    videos del mismo aparato, mismo reloj» también (_misma_camara, mejora 1814, apagada de fábrica). Aquí solo el DATO
    para el caso que ninguna de las dos resuelve, MEDIDO en la boda 19-dic: la Sony de las fotos (reloj sin poner,
    alineado con sus 479 fotos) grabó además 2 videos «C0001/C0002» que quedaron con el reloj «dudoso» porque el video
    guarda su hora en UTC y la foto en hora local: con la zona horaria de la propia cámara (la de sus fotos, -04:00)
    caen a las 16:20:24 y 16:25:20, justo en los huecos entre dos fotos (7 s después de una y 4 s antes de la
    siguiente). Una cámara no hace fotos mientras graba: si con ese corrimiento el video cae en un hueco de sus fotos
    y pegado a ellas, esa es su hora. Queda en der["hora_gemela"] (y de qué cámara); la hora del item no se toca."""
    por_cam = {}
    for it in items:
        if it.get("tipo") == "foto" and it.get("reloj") == "corregido" and it.get("camara"):
            a, b = _dt(it), _dt(it, "hora_camara")
            if a is not None and b is not None:
                por_cam.setdefault(str(it["camara"]), []).append((a, b, it))
    camaras = []
    for cam, fs in por_cam.items():
        if len(fs) < GEMELA_FOTOS_MIN:
            continue
        difs = sorted(int((a - b).total_seconds()) for a, b, _ in fs)
        dif = difs[len(difs) // 2]
        if sum(1 for d in difs if abs(d - dif) <= 2) < 0.9 * len(fs):
            continue                                       # sus fotos no llevan todas el mismo corrimiento
        zonas = {0}
        for _a, _b, f in fs[:50]:
            z = _ZONA.search(str(f.get("zona_horaria") or ""))
            if z:
                zonas.add((1 if z.group(1) == "+" else -1) * (int(z.group(2)) * 60 + int(z.group(3))))
        camaras.append((cam, dif, sorted(zonas), sorted(a for a, _b, _f in fs), sorted(b for _a, b, _f in fs)))
    if not camaras:
        return 0
    import bisect
    n = 0
    for it in items:
        if it.get("tipo") != "video" or _fiable(it) or it.get("origen_hora") != "camara":
            continue
        hc, dur = _dt(it, "hora_camara"), float(it.get("dur") or 0)
        if hc is None:
            continue
        mejor = None
        for cam, dif, zonas, reales, crudas in camaras:
            if not (crudas[0] - datetime.timedelta(days=1) <= hc <= crudas[-1] + datetime.timedelta(days=1)):
                continue                                   # no es el mismo reloj sin poner
            for z in zonas:
                t0 = hc + datetime.timedelta(minutes=z, seconds=dif)
                t1 = t0 + datetime.timedelta(seconds=dur)
                k0, k1 = bisect.bisect_left(reales, t0), bisect.bisect_right(reales, t1)
                if k1 > k0:
                    continue                               # hay fotos de esa cámara mientras «grababa»: no es
                antes = (t0 - reales[k0 - 1]).total_seconds() if k0 > 0 else None
                despues = (reales[k1] - t1).total_seconds() if k1 < len(reales) else None
                pegada = min(x for x in (antes, despues, 1e9) if x is not None)
                if pegada <= GEMELA_PEGADA_S and (mejor is None or pegada < mejor[0]):
                    mejor = (pegada, t0, cam)
        if mejor:
            it["der"].update(hora_gemela=mejor[1].isoformat(timespec="seconds"), hora_gemela_de=mejor[2])
            n += 1
    return n


# ------------------------------------------------------------------ (2412) la hora del dron por su nombre
_DJI = re.compile(r"DJI_(20\d{12})")


def _hora_dron(items):
    """El análisis YA usa la hora del nombre DJI_AAAAMMDDhhmmss (analizar_material._info_video, origen «dji»; ya
    renombrado, _hora_del_nombre_original). Aquí solo se deja el dato cuando la hora del item NO es esa (otra regla la
    movió, o el nombre original llegó después): para verlo, sin cambiar nada."""
    n = 0
    for it in items:
        m = _DJI.search(str(it.get("nombre_original") or "")) or _DJI.search(str(it.get("nombre") or ""))
        if not m:
            continue
        try:
            h = datetime.datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
        except ValueError:
            continue
        t = _dt(it)
        if t is None or abs((t - h).total_seconds()) > 1.0:
            it["der"]["hora_nombre"] = h.isoformat()
            n += 1
    return n


# ------------------------------------------------------------------ (2401) el nombre del archivo y su momento
_NOMBRE_PROG = re.compile(r"^(?:FOTO|DRON|VIDEO HORIZONTAL|VIDEO VERTICAL) \d{3,}\b.*?\((MAQUILLAJE|CEREMONIA|FIESTA)\)",
                          re.I)
_MOM_DE_NOMBRE = {"MAQUILLAJE": "MAQUILLAJE", "CEREMONIA": "IGLESIA", "FIESTA": "FIESTA"}


def _nombre_y_momento(items, log):
    """(2401) La comprobación: ¿el nombre que el programa le puso al archivo («VIDEO HORIZONTAL 015 … (MAQUILLAJE)»)
    dice el momento que tiene HOY? Al armar, motor.renombrar_material cambia el nombre cuando cambia el momento
    (_nombre_vigente compara tipo, número, papel y MOMENTO); aquí se cuenta lo que aún no lo sigue —antes de ese
    renombrado, o si el archivo estaba ocupado o la persona restauró los nombres— y se deja en der["nombre_mom"]."""
    mal = []
    for it in items:
        m = _NOMBRE_PROG.match(os.path.basename(str(it.get("ruta") or it.get("nombre") or "")))
        if m and it.get("momento") in MOMENTOS and _MOM_DE_NOMBRE[m.group(1).upper()] != it["momento"]:
            it["der"]["nombre_mom"] = _MOM_DE_NOMBRE[m.group(1).upper()]
            mal.append(it)
    RESUMEN["nombre_mom"] = len(mal)
    if mal and log:
        ej = mal[0]
        log("El nombre de %d archivos dice un momento que ya no es el suyo (p. ej. «%s», que es de %s): el armado los "
            "renombra; si sigue saliendo después de armar, estaban ocupados o los nombres están restaurados." % (
                len(mal), os.path.basename(str(ej.get("ruta") or ej.get("nombre")))[:48].strip() + "…",
                NOMBRE[ej["momento"]]))
    return len(mal)


# ------------------------------------------------------------------ (2402) las fotos que miraría la IA grande
def _ham(a, b):
    try:
        return bin(int(str(a), 16) ^ int(str(b), 16)).count("1")
    except (TypeError, ValueError):
        return 64


def fotos_para_ia(fotos, tope=FOTOS_IA_TOPE):
    """(2402) Con más fotos de las que la IA grande mira (analizar_material.MAX_FOTOS_IA), UNA foto por grupo, hasta
    `tope`. fotos: los items (o las entradas de la caché) de tipo foto, con «hora» (o «hora_camara»), «dhash» y «ruta».
    Devuelve [{"rep": foto, "fotos": [fotos en orden]}…] en orden de hora.

    Cómo se agrupa (cada cámara por su reloj, sin mezclar cámaras):
      1. casi iguales: seguidas a menos de FOTOS_RAFAGA_S o con el dhash a FOTOS_CASI_IGUAL bits o menos (la ráfaga y
         la misma pose repetida) nunca se separan;
      2. una pausa del fotógrafo de más de FOTOS_PAUSA_S separa dos grupos (las más largas primero, si no caben);
      3. si sobran preguntas, el grupo que más dura se parte en su pausa más larga, hasta el tope.
    La representante: la del medio del grupo en hora entre las nítidas (nitidez >= la mediana del grupo).
    Lo que la IA vea en la representante lo heredan las demás sin tocar nada más: analizar_material._por_lo_visto da a
    cada archivo sin ver el momento del visto más cercano en la hora, y la representante es de su mismo tramo."""
    por_camara = {}
    for f in fotos:
        t = _dt(f, "hora_camara") or _dt(f)
        if t is not None:
            por_camara.setdefault(str(f.get("camara") or ""), []).append((t, f))
    if not por_camara or tope < 1:
        return []
    bloques, cam_de = [], []                               # bloque = fotos «casi iguales» (no se separan)
    for cam in sorted(por_camara):
        seq = sorted(por_camara[cam], key=lambda p: (p[0], str(p[1].get("nombre") or "")))
        ini = len(bloques)
        for t, f in seq:
            if len(bloques) > ini:
                t0, f0 = bloques[-1][-1]
                if (t - t0).total_seconds() <= FOTOS_RAFAGA_S or (
                        (t - t0).total_seconds() <= 60.0 and f.get("dhash") and f0.get("dhash")
                        and _ham(f["dhash"], f0["dhash"]) <= FOTOS_CASI_IGUAL):
                    bloques[-1].append((t, f))
                    continue
            bloques.append([(t, f)])
            cam_de.append(cam)
    # grupos = rangos [a, b) de bloques; una cámara nueva siempre abre grupo
    grupos = []
    a = 0
    for k in range(1, len(bloques) + 1):
        if k == len(bloques) or cam_de[k] != cam_de[a]:
            grupos.append([a, k])
            a = k

    def hueco(k):                                          # segundos entre el bloque k-1 y el k
        return (bloques[k][0][0] - bloques[k - 1][-1][0]).total_seconds()

    def dura(g):
        return (bloques[g[1] - 1][-1][0] - bloques[g[0]][0][0]).total_seconds()
    pausas = sorted(((hueco(k), k) for g in grupos for k in range(g[0] + 1, g[1]) if hueco(k) >= FOTOS_PAUSA_S),
                    reverse=True)
    cortes = {k for _h, k in pausas[:max(0, tope - len(grupos))]}
    if cortes:
        nuevos = []
        for g in grupos:
            a = g[0]
            for k in range(g[0] + 1, g[1]):
                if k in cortes:
                    nuevos.append([a, k])
                    a = k
            nuevos.append([a, g[1]])
        grupos = nuevos
    while len(grupos) < tope:
        partibles = [g for g in grupos if g[1] - g[0] > 1]
        if not partibles:
            break
        g = max(partibles, key=dura)
        k = max(range(g[0] + 1, g[1]), key=hueco)
        i = grupos.index(g)
        grupos[i:i + 1] = [[g[0], k], [k, g[1]]]
    out = []
    for g in grupos:
        suyas = [p for b in bloques[g[0]:g[1]] for p in b]
        nit = sorted(float(f.get("nitidez") or 0) for _t, f in suyas)
        piso = nit[len(nit) // 2]
        medio = suyas[0][0] + (suyas[-1][0] - suyas[0][0]) / 2
        buenas = [p for p in suyas if float(p[1].get("nitidez") or 0) >= piso] or suyas
        vistas = [p for p in suyas if (p[1].get("ia") or {}).get("v")]     # ya mirada por la IA: esa, sin otra pregunta
        rep = min(vistas or buenas, key=lambda p: (abs((p[0] - medio).total_seconds()),
                                                   -float(p[1].get("nitidez") or 0)))
        out.append({"rep": rep[1], "fotos": [f for _t, f in suyas], "desde": suyas[0][0], "hasta": suyas[-1][0]})
    out.sort(key=lambda g: g["desde"])
    return out


def _grupos_de_fotos(items):
    """Deja en cada foto su grupo y cuál es la representante, cuando el evento tiene más fotos de las que la IA mira."""
    fotos = [it for it in items if it.get("tipo") == "foto"]
    try:
        import sys
        maximo = int(sys.modules["analizar_material"].MAX_FOTOS_IA)
    except Exception:
        maximo = 200
    if len(fotos) <= maximo:
        return 0
    grupos = fotos_para_ia(fotos)
    for n, g in enumerate(grupos, 1):
        for f in g["fotos"]:
            f["der"]["grupo_ia"] = n
        g["rep"]["der"]["rep_ia"] = True
    RESUMEN["fotos_ia"] = {"fotos": len(fotos), "grupos": len(grupos)}
    return len(grupos)


# ------------------------------------------------------------------ todo junto
def aplicar(items, log=None):
    """Añade a cada item it["der"] con lo de este módulo y lo de los hermanos. No lanza nunca. Devuelve
    {"dato": cuántos items lo llevan}."""
    t0 = time.time()
    RESUMEN.clear()
    del AVISOS[:]
    cuenta = {}
    try:
        items = [it for it in items if isinstance(it, dict)]
        for it in items:
            it["der"] = {}                                 # de cero: nada viejo (y nunca el de la caché)
            mh = it.pop("mom_hora", None)                  # (2410) lo deja analizar_material.clasificar
            if mh in MOMENTOS and mh != it.get("momento"):
                it["der"]["mom_hora"] = mh
            elif mh in MOMENTOS and _ia_mom(it) and _ia_mom(it) != mh:
                it["der"]["mom_hora"] = mh
    except Exception:
        return cuenta

    def paso(nombre, f):
        try:
            return f()
        except Exception as ex:
            if log:
                try:
                    log("Aviso: no se pudo sacar %s de lo analizado (%s)." % (nombre, ex))
                except Exception:
                    pass
            return None
    if _mejora(2411):
        paso("la hora por las fotos de la misma cámara", lambda: _hora_gemela(items))
    lugares = (paso("el lugar por GPS", lambda: _lugares(items, log)) if _mejora(2403) else None) or []
    RESUMEN["lugares"] = lugares
    if _mejora(2406):
        paso("la luz del día", lambda: _luz_del_dia(items, log))
    if _mejora(2407):
        paso("la luz de cada lugar", lambda: _luz_del_lugar(items, lugares, None))
    if _mejora(2408):
        paso("los subcapítulos", lambda: _subcapitulos(items))
    conf = (paso("la confianza del momento", lambda: _confianza(items, lugares)) if _mejora(2409) else None) or {}
    if _mejora(2410):
        paso("el aviso de la IA contra la hora", lambda: _ia_contra_hora(items, log))
    if _mejora(2412):
        paso("la hora del dron", lambda: _hora_dron(items))
    if _mejora(2402):
        paso("los grupos de fotos", lambda: _grupos_de_fotos(items))
    if _mejora(2401):
        paso("el nombre contra el momento", lambda: _nombre_y_momento(items, log))
    RESUMEN.pop("centro", None)                            # las coordenadas no salen de aquí
    if conf and log:
        try:
            ll = RESUMEN.get("luz_lugar") or {}
            log("Momento de cada archivo: %d seguros, %d probables y %d dudosos%s." % (
                conf.get("seguro", 0), conf.get("probable", 0), conf.get("dudoso", 0),
                "; la luz sola acierta el lugar de %d de %d videos" % (ll["aciertos"], ll["videos"]) if ll else ""))
        except Exception:
            pass
    RESUMEN["confianza"] = conf
    for campo in ("lugar", "traslado", "luz_dia", "luz_de", "sub", "subs", "conf", "mom_hora", "hora_nombre",
                  "grupo_ia", "rep_ia", "nombre_mom", "hora_gemela"):
        n = sum(1 for it in items if campo in it["der"])
        if n:
            cuenta[campo] = n
    cuenta["lugar_gps"] = sum(1 for it in items if it["der"].get("lugar_por") == "gps")
    if not cuenta["lugar_gps"]:
        del cuenta["lugar_gps"]
    RESUMEN["segundos"] = round(time.time() - t0, 3)
    # los hermanos (cada uno de otro ayudante): si existe y no falla, suma lo suyo
    import importlib
    for nombre in HERMANOS:
        try:
            mod = importlib.import_module(nombre)
        except ImportError:
            continue
        except Exception as ex:
            if log:
                log("Aviso: %s no se pudo cargar (%s)." % (nombre, ex))
            continue
        try:
            r = mod.aplicar(items, log)
            if isinstance(r, dict):
                for k, v in r.items():
                    cuenta.setdefault(str(k), v)
        except Exception as ex:
            if log:
                try:
                    log("Aviso: %s falló y se sigue sin sus datos (%s)." % (nombre, ex))
                except Exception:
                    pass
    for it in items:
        if not it.get("der"):
            it.pop("der", None)                            # nada que decir: el item, como antes
    RESUMEN["segundos_todo"] = round(time.time() - t0, 3)
    RESUMEN["cuenta"] = dict(cuenta)
    return cuenta


def avisos():
    """Los avisos del último aplicar() (para sumarlos a los del evento)."""
    return list(AVISOS)


def _minutos(n):
    n = abs(int(n))
    return "%d min" % n if n < 60 else "%d h %02d min" % (n // 60, n % 60)


def lineas(it):
    """[(GRUPO, texto)] para los metadatos legibles de ese item: lo de este módulo y lo de los hermanos."""
    out = []
    d = it.get("der") if isinstance(it, dict) else None
    if isinstance(d, dict) and d:
        try:
            if d.get("lugar"):
                de = " (%s)" % NOMBRE[d["lugar_mom"]] if d.get("lugar_mom") in NOMBRE else ""
                por = {"gps": "por su GPS", "momento": "por lo que se ve (reloj dudoso)"}.get(d.get("lugar_por")) or (
                    "por el archivo con GPS más cercano en hora (a %s)" % _minutos(round(d.get("lugar_min") or 0))
                    if d.get("lugar_min", 0) >= 1 else "por el archivo con GPS de esa misma hora")
                t = "LUGAR %d%s, %s" % (d["lugar"], de, por)
                if d.get("traslado") == "sale":
                    t += " · lo último antes del traslado"
                elif d.get("traslado") == "llega":
                    t += " · lo primero tras el traslado"
                out.append(("LUGAR", t))
            if d.get("luz_dia"):
                s = d.get("sol")
                cuando = ""
                if isinstance(s, (int, float)) and d.get("puesta"):
                    cuando = " (%s %s de la puesta de sol, %s)" % (_minutos(s), "antes" if s < 0 else "después",
                                                                    d["puesta"])
                txt = {"dia": "de día", "atardecer": "atardecer", "noche": "de noche"}.get(d["luz_dia"], d["luz_dia"])
                if d.get("luz_ok") is False and d.get("luz_de"):
                    cuando += " · su luz se parece más a la de LUGAR %d" % d["luz_de"]
                out.append(("LUZ", txt + cuando))
            if d.get("sub"):
                t = "%s: %s" % (NOMBRE.get(d.get("sub_mom"), "momento"), d["sub"])
                if d.get("subs"):
                    t += " (" + ", ".join(("%g-%g s %s" % (a, b, s)).replace(".", ",") for a, b, s in d["subs"][:6]) + ")"
                if d.get("sub_por") in ("video", "clip"):
                    t += " · %s" % {"video": "por el video de esa hora", "clip": "según CLIP"}[d["sub_por"]]
                out.append(("CAPÍTULO", t))
            if d.get("conf"):
                out.append(("CONFIANZA", "momento %s: %s" % (d["conf"], d.get("conf_por") or "")))
            if d.get("hora_gemela"):
                out.append(("HORA", "por las fotos de la misma cámara (%s) se grabó a las %s; el reloj del video no "
                                    "sirve" % (d.get("hora_gemela_de") or "?", str(d["hora_gemela"])[11:19])))
            if d.get("hora_nombre"):
                out.append(("HORA", "el nombre del dron dice %s" % str(d["hora_nombre"]).replace("T", " ")))
        except Exception:
            pass
    import importlib
    for nombre in HERMANOS:
        try:
            mod = importlib.import_module(nombre)
            for par in mod.lineas(it) or []:
                if isinstance(par, (list, tuple)) and len(par) == 2 and par[1]:
                    out.append((str(par[0]), str(par[1])))
        except Exception:
            continue
    return out

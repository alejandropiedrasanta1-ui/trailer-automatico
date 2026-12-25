# -*- coding: utf-8 -*-
"""banco_ia.py - Banco de pruebas fijo de la IA grande (8-dic-2026, mejoras 95 y 33).

Cada cambio en lo que mira la IA grande (menos cuadros, otra pregunta, otro formato) se mide contra LAS MISMAS tomas:
cuánto tarda y si contesta lo mismo. Sin esto no se sabe si «más rápido» salió «peor».

    python PROGRAMA/herramientas/banco_ia.py elegir [20]        elige las tomas del evento analizado (una vez) y guarda
                                                                 lo que la IA contestó de cada una: la REFERENCIA
    python PROGRAMA/herramientas/banco_ia.py correr <nombre> [VAR=valor ...]
                                                                 pregunta otra vez con el código de hoy (y esas
                                                                 variables) y guarda tiempos y respuestas
    python PROGRAMA/herramientas/banco_ia.py comparar <a> [<b>]  <a> contra <b> (sin <b>: contra la referencia)
    python PROGRAMA/herramientas/banco_ia.py lista               las corridas guardadas
    python PROGRAMA/herramientas/banco_ia.py juzgar [<a> <b> …]  cada corrida (sin nombres: todas) contra la VERDAD:
                                                                 lo que alguien vio mirando las tomas (verdad.json).
                                                                 No usa la tarjeta
    python PROGRAMA/herramientas/banco_ia.py guardado <nombre> <carpeta del material>
                                                                 hace una corrida con lo que el análisis del evento
                                                                 tiene GUARDADO hoy (sin tarjeta), para juzgarla
    python PROGRAMA/herramientas/banco_ia.py traer <bóveda o material.json> [<toma> …]
                                                                 hace el banco con un análisis ya hecho (sin tarjeta):
                                                                 esas tomas («VIDEO HORIZONTAL 034»; sin nombres, todas)
    python PROGRAMA/herramientas/banco_ia.py preparar            saca y GUARDA los cuadros que se le van a enseñar a la
                                                                 IA (con el procesador): después «correr» no necesita el
                                                                 material ni hace esperar a la tarjeta

VARIOS BANCOS: `--banco <nombre>` delante de la orden (vive en DATOS/banco_ia/<nombre>); sin él, el de siempre. Los que
hay (24-dic) y qué mide cada uno: `mapa id=analisis vigente banco`. `juzgar … --fallos` dice en qué toma falla cada campo.

«comparar» mide si dos respuestas COINCIDEN, y eso no dice cuál acierta (18-dic: la Gemma de hoy coincidía con su
propia referencia menos que Qwen). «juzgar» mide si ACIERTAN, y sobre todo los dos errores que cuestan: dar por mala
una toma que sirve (se pierde) y dar por buena entera una que trae un tramo al piso o tapado (entra basura).

Queda en DATOS/banco_ia. Usa la tarjeta (~9,5 GB): nunca con un armado o un render en marcha. No toca el análisis
guardado del evento (lo analizado no se vuelve a analizar): las respuestas del banco viven aparte.
"""
import inspect
import json
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
os.environ.setdefault("TRAILER_LIBERAR", "0")
# (24-dic, VISTO dos veces: con la PC al 100 % por otras pruebas una pregunta pasó de los 40 s, el vigilante del programa reinició la
# IA y el banco se quedó con tomas sin contestar) midiendo, nadie da por colgada una pregunta que solo va lenta
os.environ.setdefault("TRAILER_IA_TRABADA_S", "120")
import rutas  # noqa: E402  (pone el código del programa en sys.path)

CAMPOS = ("veredicto", "mala", "fase", "papel", "quien", "plano", "camara")
BANCO = os.environ.get("TRAILER_BANCO", "").strip()      # «--banco <nombre>»: cada uno en su carpeta


def _carpeta():
    d = os.path.join(rutas.DATOS, "banco_ia", *([BANCO] if BANCO else []))
    os.makedirs(d, exist_ok=True)
    return d


def _leer(nombre):
    with open(os.path.join(_carpeta(), nombre + ".json"), encoding="utf-8") as f:
        return json.load(f)


def _guardar(nombre, d):
    ruta = os.path.join(_carpeta(), nombre + ".json")
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    for vez in range(20):
        try:
            os.replace(ruta + ".tmp", ruta)
            break
        except PermissionError:                  # (24-dic, VISTO) alguien la estaba leyendo: con 99 de 110 tomas, la corrida se cayó
            if vez == 19:
                raise
            time.sleep(0.3)
    return ruta


def _repartidas(lista, n):
    """n de la lista (ya ordenada), repartidas de punta a punta."""
    if n <= 0 or not lista:
        return []
    if len(lista) <= n:
        return list(lista)
    return [lista[int(round(k * (len(lista) - 1) / float(max(1, n - 1))))] for k in range(n)]


def elegir(n=20):
    import analizar_material as am
    import motor
    with open(am._cache_ruta(), encoding="utf-8") as f:
        j = json.load(f)
    tipo = motor.leer_estado().get("tipo_evento", "xv")
    videos = [it for it in (j.get("items") or []) if it.get("tipo") != "foto" and not it.get("error")
              and float(it.get("dur") or 0) >= 1.0 and isinstance((it.get("ia") or {}).get("detalle"), dict)
              and os.path.isfile(it.get("ruta") or "")]
    if not videos:
        print("No hay tomas con el pase de detalle guardado: primero se analiza el evento.")
        return 1
    por = {}
    for it in sorted(videos, key=lambda x: float(x.get("dur") or 0)):
        por.setdefault(it["ia"]["detalle"].get("veredicto") or "?", []).append(it)
    cuota = {"mala": max(2, n // 5), "recortar": max(3, n // 4)}
    elegidas = []
    for v in ("mala", "recortar"):
        elegidas += _repartidas(por.get(v) or [], cuota[v])
    resto = [it for v, l in por.items() if v not in ("mala", "recortar") for it in l]
    resto.sort(key=lambda x: float(x.get("dur") or 0))
    elegidas += _repartidas(resto, n - len(elegidas))
    notas, oyen = {}, {}
    try:
        import receta
        notas = receta.notas_tecnicas(videos, tipo)
    except Exception as ex:
        print("sin notas técnicas:", ex)
    try:
        import escenas_ia
        voces = escenas_ia.leer_cache() or {}
        for it in elegidas:
            v = voces.get(am._clave(it["ruta"])) or {}
            trozos = sorted(((float(x.get("ini") or 0), float(x.get("fin") or 0), str(x.get("texto") or "").strip(),
                              str(x.get("tipo") or "").lower())
                             for x in (v.get("pasajes") or []) + (v.get("cortos") or []) if x.get("texto")),
                            key=lambda x: x[0])
            if trozos:
                oyen[it["ruta"]] = " ".join("de %d a %d s%s: «%s»" % (a, b, " (%s)" % t if t else "", tx[:140])
                                            for a, b, tx, t in trozos[:4])
    except Exception as ex:
        print("sin lo que se oye:", ex)
    momentos = getattr(motor, "MOMENTO_NOMBRE", {})
    orden = sorted(videos, key=lambda x: (str(x.get("hora") or ""), os.path.basename(x.get("ruta") or "")))
    pos = {it["ruta"]: k for k, it in enumerate(orden)}

    def que(it):
        return str((it.get("ia") or {}).get("escena") or "")
    tomas = []
    for it in elegidas:
        k = pos[it["ruta"]]
        tomas.append({"ruta": it["ruta"], "dur": float(it.get("dur") or 0), "nota": notas.get(it["ruta"], ""),
                      "oye": oyen.get(it["ruta"], ""),
                      "momento": str(momentos.get(it.get("momento"), it.get("momento") or "")).lower(),
                      "antes": que(orden[k - 1]) if k > 0 else "", "despues": que(orden[k + 1]) if k + 1 < len(orden) else "",
                      "cambios": _cambios(it), "ref": it["ia"]["detalle"],
                      "instantes": [list(x) for x in (it["ia"].get("instantes") or [])]})
    ruta = _guardar("banco", {"tipo": tipo, "hecho": time.strftime("%Y-%m-%d %H:%M"), "tomas": tomas})
    cuenta = {}
    for t in tomas:
        cuenta[t["ref"].get("veredicto")] = cuenta.get(t["ref"].get("veredicto"), 0) + 1
    print("Banco: %d tomas (%s), de %.1f a %.0f s, %.0f s en total -> %s" % (
        len(tomas), ", ".join("%s %d" % kv for kv in sorted(cuenta.items(), key=str)),
        min(t["dur"] for t in tomas), max(t["dur"] for t in tomas), sum(t["dur"] for t in tomas), ruta))
    return 0


def _cambios(it):
    """Los segundos donde la toma CAMBIA según las medidas guardadas (para la mejora 9), o []."""
    try:
        import vision_ia
        f = getattr(vision_ia, "cambios_de", None)
        return [round(float(x), 2) for x in f(it)] if f else []
    except Exception:
        return []


def _numero(ruta):
    """El nombre corto y sin espacios de una toma del banco, para sus cuadros guardados."""
    return re.sub(r"[^\w]+", "_", _clave_toma(ruta))


def _cuadros_guardados(tomas):
    """(24-dic; VISTO: el material de los bancos se mudó dos veces en una semana, y sacar los cuadros de un
    disco de red tenía a la tarjeta esperando) Desde aquí los cuadros de las tomas del banco se leen de su carpeta
    («cuadros»); el que falta se saca una vez con el procesador y se guarda. Así las pruebas miran SIEMPRE lo mismo, el
    turno de la tarjeta es solo de la IA y el banco sigue sirviendo cuando los videos ya no están."""
    import base64
    import vision_ia
    d = os.path.join(_carpeta(), "cuadros")
    os.makedirs(d, exist_ok=True)
    de = {t.get("abre") or t["ruta"]: _numero(t["ruta"]) + "_%.0f" % (100 * float(t["dur"])) for t in tomas}
    sacar = vision_ia._cuadro
    vision_ia._guardar_cuadro = lambda *a, **k: None       # nada de esto va a los cuadros del programa

    def cuadro(ruta, t, lado=None, sin_tarjeta=False, _antes=True):
        lado = lado or vision_ia.lado_ia()
        if ruta not in de:
            return sacar(ruta, t, lado, True)
        f = os.path.join(d, "%s_%d_%05.0f.jpg" % (de[ruta], lado, 100.0 * t))
        if os.path.isfile(f):
            with open(f, "rb") as h:
                return base64.b64encode(h.read()).decode()
        img = sacar(ruta, t, lado, True) if os.path.isfile(ruta) else None
        if img:
            with open(f + ".tmp", "wb") as h:
                h.write(base64.b64decode(img))
            os.replace(f + ".tmp", f)
        return img
    vision_ia._cuadro = cuadro
    return d


def _tiempos_vista(dur):
    """Los 3 segundos que mira la primera mirada (vision_ia.describir)."""
    return [dur * (k + 1) / 4.0 for k in range(3)] if dur > 0.1 else [0.0]


def preparar():
    """Saca y guarda los cuadros de todas las tomas del banco: la primera mirada y «de principio a fin»."""
    import vision_ia
    tomas = _hallar(_leer("banco")["tomas"], faltan_ok=True)
    d = _cuadros_guardados(tomas)
    t0, pedidos = time.time(), []
    for t in tomas:
        s = _tiempos_vista(t["dur"]) + vision_ia.tiempos_detalle(t["dur"], t.get("cambios"))
        pedidos += [(t, f) for f in vision_ia.cuadros(t["abre"], s, vision_ia.LADO_CHICO)]
    malos = {}
    for t, f in pedidos:
        try:
            ok = f.result()
        except Exception:
            ok = None
        if not ok:
            malos[_clave_toma(t["ruta"])] = malos.get(_clave_toma(t["ruta"]), 0) + 1
    print("%d cuadros de %d tomas en %.0f s -> %s%s" % (len(pedidos), len(tomas), time.time() - t0, d, (
        " · sin cuadro: " + ", ".join("%s (%d)" % x for x in malos.items())) if malos else ""))
    return 0


def _hallar(tomas, faltan_ok=False):
    """(22-dic, VISTO: el armado le cambia el nombre a cada archivo y el banco preguntaba por 20 que ya no estaban: «0 de
    20 tomas en 1 s») t["abre"] = dónde está HOY cada toma del banco: la del material analizado que dura lo mismo. En
    las respuestas sigue el nombre de cuando se eligió (con él se busca su verdad)."""
    import analizar_material as am
    try:
        with open(am._cache_ruta(), encoding="utf-8") as f:
            hoy = [i for i in json.load(f).get("items") or [] if i.get("tipo") in ("video", "dron")]
    except (OSError, ValueError):
        hoy = []
    for t in tomas:
        t["abre"] = t.get("abre_hoy") or t["ruta"]
        if not os.path.exists(t["abre"]):
            iguales = [i for i in hoy if abs(float(i.get("dur") or 0.0) - float(t["dur"])) < 0.02]
            if len(iguales) > 1:
                iguales = [i for i in iguales if _clave_toma(i["ruta"]) == _clave_toma(t["ruta"])]
            if len(iguales) == 1:
                t["abre"] = iguales[0]["ruta"]
    d = os.path.join(_carpeta(), "cuadros")
    hay = {re.sub(r"_\d+_\d+\.jpg$", "", f) for f in (os.listdir(d) if os.path.isdir(d) else ())}

    def sirve(t):                                # está su video, o ya están sus cuadros
        return os.path.exists(t["abre"]) or _numero(t["ruta"]) + "_%.0f" % (100 * float(t["dur"])) in hay
    faltan = [_clave_toma(t["ruta"]) for t in tomas if not sirve(t)]
    if faltan:
        print("No están (¿el material se movió o se analizó otro evento?): %s" % ", ".join(faltan))
    return [t for t in tomas if faltan_ok or sirve(t)]


def _a_medias(nombre, variables):
    """(24-dic, VISTO: con otras pruebas en la tarjeta la 12B iba a la cuarta parte y el turno se acabó con una corrida casi
    entera sin guardar) Lo que esa corrida, con esas mismas variables, dejó contestado al cortarse: {"vistas", "tomas",
    "total_s"}; vacío si no hay o si acabó."""
    try:
        v = _leer("corrida_" + nombre)
    except (OSError, ValueError):
        v = {}
    if not v.get("a_medias") or v.get("variables") != variables:
        return {"vistas": {}, "tomas": {}, "total_s": 0.0}
    return {"vistas": v.get("vistas") or {}, "tomas": {t["ruta"]: t for t in v.get("tomas") or [] if t.get("r")},
            "total_s": float(v.get("total_s") or 0.0)}


VUELTAS = 6                   # las veces que el banco pregunta lo que faltó antes de dejar la corrida a medias


def _paciente(vision_ia):
    """(24-dic, VISTO cuatro veces con la PC al 100 % por otras pruebas) Midiendo, un «¿sigues ahí?» lento no es una IA caída: el
    programa los corta en 1-3 s, da la IA por muerta y no la vuelve a buscar en 2 minutos (así debe ser en un armado)."""
    if getattr(vision_ia, "_del_banco", False):
        return
    pedir = vision_ia._pedir_uno
    vision_ia._pedir_uno = lambda camino, cuerpo=None, timeout=5.0, base=None: pedir(camino, cuerpo, max(timeout, 25.0), base)
    vision_ia._del_banco = True


def _otra_vuelta(vision_ia):
    """Olvida las pausas del programa (la IA «no contestaba») y espera a que su servidor diga que está."""
    print("la IA no contestaba: pregunto otra vez lo que faltó", flush=True)
    time.sleep(3.0)
    vision_ia._corte.update(seguidos=0, hasta=0.0)
    vision_ia._volver["fallo"] = 0.0
    vision_ia._estado["probado"] = vision_ia._gemma["probado"] = 0.0
    vision_ia.modelo()


def correr(nombre, variables):
    for v in variables:
        if "=" in v:
            k, x = v.split("=", 1)
            os.environ[k] = x
    import vision_ia
    banco = _leer("banco")
    tomas, tipo = _hallar(banco["tomas"]), banco.get("tipo", "xv")
    if not tomas:
        return 1
    _cuadros_guardados(tomas)
    acepta = set(inspect.signature(vision_ia.detalle).parameters)
    from concurrent.futures import ThreadPoolExecutor
    import threading
    t0 = time.time()
    previo = _a_medias(nombre, variables)
    res = [(previo["tomas"].get(t["ruta"]) or {}).get("r") for t in tomas]
    seg = [(previo["tomas"].get(t["ruta"]) or {}).get("s") or 0.0 for t in tomas]
    if any(res) or previo["vistas"]:
        print("sigue donde iba: %d de %d tomas y %d primeras miradas ya contestadas" % (
            sum(map(bool, res)), len(tomas), len(previo["vistas"])), flush=True)
    candado, guardado_a = threading.Lock(), [0.0]

    def guardar_medias(total):
        """Lo contestado hasta ahora, como mucho cada 5 s."""
        with candado:
            if time.time() - guardado_a[0] < 5.0:
                return
            guardado_a[0] = time.time()
            _guardar("corrida_" + nombre, {
                "nombre": nombre, "hecho": time.strftime("%Y-%m-%d %H:%M"), "variables": variables, "a_medias": True,
                "total_s": round(total, 1), "vistas": dict(vistas),
                "tomas": [{"ruta": t["ruta"], "dur": t["dur"], "s": round(s, 2), "r": r}
                          for t, s, r in zip(tomas, list(seg), list(res)) if r]})
    _paciente(vision_ia)
    vision_ia.modelo(print)                       # la IA grande que ve todo (el servidor de siempre)
    for _ in range(VUELTAS):                      # con la PC ahogada, abrir su servidor puede tardar más de lo que espera el programa
        if vision_ia.grande():
            break
        vision_ia._gemma["grande"] = None
        _otra_vuelta(vision_ia)
    if not vision_ia.grande():
        print("La IA grande no es la que encendió (¿tarjeta ocupada?): no se mide.")
        return 1
    # 1) la revisión cuadro por cuadro (un cuadro cada 3 s, una pregunta por cuadro): lo más largo del análisis
    solo = os.environ.get("BANCO_SOLO", "")      # «instantes», «vista» o «detalle»: solo esa parte (para probar rápido)
    carga = time.time() - t0
    vistas, t_v = dict(previo["vistas"]), time.time()   # (24-dic) la primera mirada: 3 cuadros, el momento del día y la escena
    if solo in ("", "vista") and BANCO:
        for vuelta in range(VUELTAS):
            faltan = [t for t in tomas if t["ruta"] not in vistas]
            if not faltan:
                break
            if vuelta:
                _otra_vuelta(vision_ia)
            with ThreadPoolExecutor(vision_ia.TOMAS_A_LA_VEZ) as ex:
                for t, v in zip(faltan, ex.map(lambda t: vision_ia.describir("video", t["abre"], t["dur"]), faltan)):
                    if isinstance(v, dict):
                        vistas[t["ruta"]] = v
                        guardar_medias(previo["total_s"])
        t_v = time.time() - t_v
        print("primera mirada: %d de %d tomas en %.0f s (%.2f por toma)" % (
            len(vistas), len(tomas), t_v, t_v / max(1, len(tomas) - len(previo["vistas"]))), flush=True)
    cortas, n_c = [], 0                          # unas 80 preguntas: se compara el tiempo POR cuadro
    for t in (tomas if solo == "instantes" or (solo == "" and not BANCO) else []):
        if t["dur"] <= 90.0 and t.get("instantes") and n_c < int(os.environ.get("BANCO_CUADROS", "80")):
            cortas.append(t)
            n_c += len(t["instantes"])
    t_i = time.time()
    inst = []
    with ThreadPoolExecutor(vision_ia.TOMAS_A_LA_VEZ) as ex:      # como el análisis (_instantes_en_pozo)
        inst = list(ex.map(lambda t: vision_ia.instantes(t["abre"], t["dur"], None), cortas))
    total_i = time.time() - t_i
    n_i = sum(len(x or []) for x in inst)
    igual_i = total_c = 0
    for t, x in zip(cortas, inst):
        viejo = {round(float(c[0]), 1): c for c in t["instantes"] if len(c) >= 3 and c[2] is not None}
        for c in x or []:
            v = viejo.get(round(float(c[0]), 1))
            if v is not None and c[2] is not None:
                total_c += 1
                igual_i += bool(v[2]) == bool(c[2])
    print("cuadro por cuadro: %d cuadros de %d tomas en %.0f s (%.2f s por cuadro); sirve / no sirve igual que la "
          "referencia en %d de %d" % (n_i, len(cortas), total_i, total_i / max(1, n_i), igual_i, total_c))
    try:
        v = vision_ia._pedir_uno("/api/version", timeout=3.0, base=vision_ia.url_gemma())
        print("  servidor tras el cuadro por cuadro: leer %.0f s, escribir %.0f s, %d pasos en %d lotes (%.0f ms por paso), "
              "%.0f casillas por pregunta, memoria %.1f GB en uso / %.1f apartada / %.1f de pico, lote %s, atención %s" % (
                  v.get("t_leer", 0), v.get("t_escribir", 0), v.get("pasos", 0), v.get("lotes", 0),
                  1000.0 * v.get("t_escribir", 0) / max(1, v.get("pasos", 0)),
                  v.get("casillas", 0) / float(max(1, v.get("juntas", 0) + v.get("solas", 0))),
                  v.get("mem_en_uso", 0), v.get("mem_apartada", 0), v.get("mem_pico", 0), v.get("lote"), v.get("atencion")))
    except Exception as ex:
        print("  (sin datos del servidor: %s)" % ex)
    if solo == "instantes":
        tomas = []
    if solo == "vista":                          # sin el pase de detalle: lo que ya contestó otra corrida no se repite
        d = {"nombre": nombre, "hecho": time.strftime("%Y-%m-%d %H:%M"), "variables": variables, "carga_s": round(carga, 1),
             "total_s": round(t_v, 1), "tomas": [{"ruta": t["ruta"], "dur": t["dur"], "s": None,
                                                  "r": {"vista": vistas[t["ruta"]]}} for t in tomas if t["ruta"] in vistas]}
        if len(vistas) < len(tomas):             # la próxima vez pregunta solo las que faltaron
            d.update(a_medias=True, vistas=vistas)
        _guardar("corrida_" + nombre, d)
        return juzgar([nombre])
    with vision_ia._Servidor12b(print) as url:
        if not url:
            print("La IA grande no encendió (¿tarjeta ocupada?): no se mide.")
            return 1
        t1 = time.time()

        def ver(k):
            t = tomas[k]
            if res[k]:                           # contestada antes de cortarse
                return
            extra = {c: t.get(c) for c in ("antes", "despues", "cambios") if c in acepta}
            a = time.time()
            r = vision_ia.detalle(t["abre"], t["dur"], None, tipo, base=url, nota=t.get("nota", ""),
                                  oye=t.get("oye", ""), momento=t.get("momento", ""), **extra)
            seg[k] = time.time() - a
            res[k] = r if isinstance(r, dict) else None
            if res[k] and vistas.get(t["ruta"]):
                res[k]["vista"] = vistas[t["ruta"]]
            guardar_medias(previo["total_s"] + time.time() - t1)
        for vuelta in range(VUELTAS):
            if all(res):
                break
            if vuelta:
                _otra_vuelta(vision_ia)
            with ThreadPoolExecutor(vision_ia.DETALLE_A_LA_VEZ_12B) as ex:
                list(ex.map(ver, range(len(tomas))))
        total = previo["total_s"] + time.time() - t1
        memoria = None
        try:
            v = vision_ia._pedir_uno("/api/version", timeout=3.0, base=url)
            memoria = {k: x for k, x in v.items() if isinstance(x, (int, float)) and not isinstance(x, bool)}
        except Exception:
            pass
    d = {"nombre": nombre, "hecho": time.strftime("%Y-%m-%d %H:%M"), "variables": variables, "carga_s": round(carga, 1),
         "total_s": round(total, 1), "memoria": memoria,
         "instantes": {"cuadros": n_i, "s": round(total_i, 1), "igual": igual_i, "comparados": total_c},
         "tomas": [{"ruta": t["ruta"], "dur": t["dur"], "s": round(s, 2), "r": r} for t, s, r in zip(tomas, seg, res)]}
    if tomas and not all(res):                   # la próxima vez pregunta solo las que faltaron
        d.update(a_medias=True, vistas=vistas)
    _guardar("corrida_" + nombre, d)
    hechas = sum(1 for r in res if r)
    cuadros = sum(len(r.get("cuadros") or []) for r in res if r)
    print("%s: %d de %d tomas en %.0f s (%.1f s por toma, %d cuadros, %.2f s por cuadro; carga %.0f s)%s" % (
        nombre, hechas, len(tomas), total, total / max(1, len(tomas)), cuadros, total / max(1, cuadros), carga,
        " | memoria %s" % memoria if memoria else ""))
    if not BANCO:
        comparar(nombre, None)
    if os.path.exists(os.path.join(_carpeta(), "verdad.json")):
        juzgar([nombre])
    return 0


def _malos(r, dur):
    """La parte de los cuadros que la IA da por mala (0-1)."""
    c = r.get("cuadros") or []
    return sum(1 for _t, e in c if e != "bien") / float(max(1, len(c)))


def comparar(a, b=None):
    banco = _leer("banco")
    ca = _leer("corrida_" + a)
    ra = {t["ruta"]: t["r"] for t in ca["tomas"]}
    if b:
        cb = _leer("corrida_" + b)
        rb = {t["ruta"]: t["r"] for t in cb["tomas"]}
        nb, tb = b, cb.get("total_s")
    else:
        rb = {t["ruta"]: t["ref"] for t in banco["tomas"]}
        nb, tb = "referencia", None
    n = igual = 0
    por = dict.fromkeys(CAMPOS, 0)
    emo = puntas = malos = 0
    distintas = []
    for t in banco["tomas"]:
        x, y = ra.get(t["ruta"]), rb.get(t["ruta"])
        if not x or not y:
            continue
        n += 1
        dif = [c for c in CAMPOS if x.get(c) != y.get(c)]
        for c in CAMPOS:
            por[c] += c not in dif
        emo += abs(int(x.get("emocion") or 0) - int(y.get("emocion") or 0)) <= 1
        puntas += abs(float(x.get("ini_s") or 0) - float(y.get("ini_s") or 0)) <= 1.0 and \
            abs(float(x.get("fin_s") or 0) - float(y.get("fin_s") or 0)) <= 1.0
        malos += abs(_malos(x, t["dur"]) - _malos(y, t["dur"])) <= 0.2
        igual += not dif
        if "veredicto" in dif or "mala" in dif:
            distintas.append("  %s (%.0f s): %s -> %s | %s" % (
                os.path.basename(t["ruta"])[:22], t["dur"], y.get("veredicto"), x.get("veredicto"),
                str(x.get("que_pasa") or "")[:90]))
    if not n:
        print("Nada que comparar.")
        return 1
    print("%s contra %s (%d tomas)%s:" % (a, nb, n, " | %.0f s contra %.0f s (%+.0f %%)" % (
        ca["total_s"], tb, 100.0 * (ca["total_s"] - tb) / tb) if tb else ""))
    print("  " + " · ".join("%s %d/%d" % (c, por[c], n) for c in CAMPOS))
    print("  emoción ±1: %d/%d · puntas (ini/fin ±1 s): %d/%d · parte mala ±20 %%: %d/%d · todo igual: %d/%d" % (
        emo, n, puntas, n, malos, n, igual, n))
    for d in distintas[:12]:
        print(d)
    return 0


def lista():
    for f in sorted(os.listdir(_carpeta())):
        if f.startswith("corrida_"):
            d = _leer(f[:-5])
            print("%-22s %s  %5.0f s  %s" % (d.get("nombre"), d.get("hecho"), d.get("total_s") or 0,
                                           " ".join(d.get("variables") or [])))
    return 0


# ------------------------------------------------------------------------------------------- contra la VERDAD
# (21-dic, la persona: «sigue mejorando las IA locales») verdad.json, junto al banco: de cada toma, lo que VALE en cada
# campo (un valor o varios) según alguien que la miró, y «basura»: trae un tramo que no sirve (al piso, al techo,
# tapado). Las tomas se reconocen por su comienzo («VIDEO HORIZONTAL 034») y su duración, no por la ruta: el programa
# renombra el archivo con lo que ve y la carpeta se mueve.
VERDAD = ("veredicto", "fase", "quien", "plano", "camara")
VERDAD_MAS = ("accion", "clave", "papel", "momento")      # (24-dic) los que algunos bancos además tienen con verdad


def _dicho(r, campo):
    """Lo que la IA dijo de ese campo; «momento» es el de la primera mirada (vision_ia.describir)."""
    return ((r.get("vista") or {}).get("momento") if campo == "momento" else r.get(campo))


def _verdad_de(v, campo):
    """Lo que vale en ese campo; el momento clave va en «clave_v» («clave» es el nombre de la toma)."""
    return v.get("clave_v" if campo == "clave" else campo)


def _clave_toma(ruta):
    m = re.match(r"((?:VIDEO \w+|DRON|\w+) \d{3})", os.path.basename(ruta))
    return m.group(1) if m else os.path.basename(ruta)[:24]


def _vale(dicho, vale):
    """True/False si lo que dijo la IA está entre lo que vale; None si de ese campo no hay verdad (no se cuenta)."""
    if vale is None:
        return None
    return dicho in (vale if isinstance(vale, list) else [vale])


def juzgar(nombres=(), fallos=False):
    try:
        verdad = _leer("verdad")
    except OSError:
        print("No hay verdad.json en %s: alguien tiene que mirar las tomas del banco y escribirla." % _carpeta())
        return 1
    banco = _leer("banco")
    de = {(v["clave"], round(float(v["dur"]))): v for v in verdad["tomas"]}
    nombres = list(nombres) or sorted(f[8:-5] for f in os.listdir(_carpeta()) if f.startswith("corrida_"))
    campos = [c for c in VERDAD + VERDAD_MAS if any(_verdad_de(v, c) is not None for v in verdad["tomas"])]
    filas = [("referencia", None, {t["ruta"]: (t["ref"], t["dur"]) for t in banco["tomas"]})]
    for n in nombres:
        c = _leer("corrida_" + n)
        filas.append((n, c.get("total_s"), {t["ruta"]: (t["r"], t["dur"]) for t in c["tomas"]}))
    print("Verdad: %s (%s), %d tomas." % (verdad.get("quien", "?"), verdad.get("hecho", "?"), len(de)))
    print("%-14s %s  tira buenas  deja basura  segundos" % ("", "  ".join("%-9s" % c for c in campos)))
    for nombre, total, resp in filas:
        bien, hay, mal = dict.fromkeys(campos, 0), dict.fromkeys(campos, 0), {}
        tira, deja, n_basura, n_sirven = [], [], 0, 0
        for ruta, (r, dur) in resp.items():
            v = de.get((_clave_toma(ruta), round(float(dur))))
            if not v or not r:
                continue
            for c in campos:
                ok = None if _dicho(r, c) is None else _vale(_dicho(r, c), _verdad_de(v, c))
                if ok is not None:
                    hay[c] += 1
                    bien[c] += ok
                    if not ok:
                        mal.setdefault(c, []).append("%s=%s" % (v.get("corto") or _clave_toma(ruta), _dicho(r, c)))
            corto = _clave_toma(ruta).split()[-1]
            if r.get("veredicto") and v.get("veredicto") is not None and \
                    "mala" not in (v["veredicto"] if isinstance(v["veredicto"], list) else [v["veredicto"]]):
                n_sirven += 1
                if r.get("veredicto") == "mala" or r.get("mala"):
                    tira.append(corto)
            if v.get("basura"):                    # la deja pasar si la da por buena Y no marca ningún cuadro malo
                n_basura += 1                      # (con cuadros malos el programa ya saca los tramos que sirven)
                if r.get("veredicto") == "buena" and _malos(r, dur) < 0.1:
                    deja.append(corto)
        print("%-14s %s  %-11s  %-11s  %s" % (
            nombre[:14], "  ".join("%-9s" % ("%d/%d" % (bien[c], hay[c]) if hay[c] else "-") for c in campos),
            "%d/%d" % (len(tira), n_sirven), "%d/%d" % (len(deja), n_basura), ("%.0f" % total) if total else "-"))
        if tira or deja:
            print("%-14s   tira: %s · deja pasar: %s" % ("", " ".join(tira) or "-", " ".join(deja) or "-"))
        for c in (campos if fallos else ()):
            if mal.get(c):
                print("%-14s   %s: %s" % ("", c, " · ".join(mal[c])))
    return 0


def traer(boveda, claves=()):
    """(24-dic) El banco con lo que un análisis ya hecho tiene guardado, sin tarjeta: una bóveda (`.trailer/analisis.json`)
    o un material.json. Lleva lo mismo que «elegir» (nota técnica, momento, vecinas, vistas distintas) y, de referencia,
    lo que la IA contestó ese día. El video se busca por su nombre y, si se lo cambiaron, por su tamaño."""
    import motor
    import vision_ia
    with open(boveda, encoding="utf-8") as f:
        j = json.load(f)
    todo = {str(n): v for n, v in enumerate(j.get("items") or [])} or {
        k: v for k, v in (j.get("cache") or {}).items() if isinstance(v, dict)}
    videos = [(k, v) for k, v in todo.items() if v.get("tipo") in ("video", "dron") and not v.get("error") and v.get("dur")]
    carpeta = os.path.dirname(os.path.dirname(os.path.abspath(boveda)))
    por_tam = {}
    for raiz, dirs, archivos in (() if j.get("items") else os.walk(carpeta)):      # (un material.json ya dice la ruta)
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for a in archivos:
            if a.lower().endswith((".mp4", ".mov", ".mxf", ".avi", ".mts")):
                por_tam.setdefault(os.path.getsize(os.path.join(raiz, a)), os.path.join(raiz, a))
    tipo = os.environ.get("BANCO_TIPO") or motor.leer_estado().get("tipo_evento", "xv")
    momentos = getattr(motor, "MOMENTO_NOMBRE", {})
    orden = sorted((v for _k, v in videos), key=lambda x: (str(x.get("hora") or ""), str(x.get("nombre") or "")))
    pos = {id(v): k for k, v in enumerate(orden)}
    tomas = []
    for k, it in videos:
        nombre = str(it.get("nombre") or os.path.basename(it.get("ruta") or ""))
        if claves and _clave_toma(nombre) not in claves:
            continue
        tam = k.rsplit("|", 1)[-1]
        ruta = it.get("ruta") if os.path.isfile(it.get("ruta") or "") else por_tam.get(int(tam) if tam.isdigit() else -1)
        i, ia = pos[id(it)], it.get("ia") or {}

        def que(n):
            return str((orden[n].get("ia") or {}).get("escena") or "") if 0 <= n < len(orden) else ""
        tomas.append({"ruta": os.path.join(os.path.dirname(ruta or carpeta), nombre), "abre_hoy": ruta or "",
                      "dur": float(it["dur"]), "nota": "", "oye": "", "antes": que(i - 1), "despues": que(i + 1),
                      "momento": str(momentos.get(it.get("momento"), it.get("momento") or "")).lower(), "cambios": _cambios(it),
                      "hora": it.get("hora"), "ref": dict(ia.get("detalle") or {}, vista={
                          c: ia.get(c) for c in ("momento", "escena", "etiquetas", "util", "belleza")}), "instantes": []})
    ruta = _guardar("banco", {"tipo": tipo, "hecho": time.strftime("%Y-%m-%d %H:%M"), "de": boveda, "tomas": tomas})
    print("Banco: %d tomas (%d con su video) -> %s" % (len(tomas), sum(bool(t["abre_hoy"]) for t in tomas), ruta))
    return 0


def guardado(nombre, carpeta):
    """(21-dic) Una «corrida» SIN tarjeta: lo que el análisis del evento tiene GUARDADO hoy de las tomas del banco (las
    bóvedas `.trailer/analisis.json` que el programa deja junto al material, bajo `carpeta`). Es lo que el programa de
    verdad contestó, con el código y las preguntas del día en que analizó: se juzga como cualquier otra corrida."""
    banco = _leer("banco")
    hay = {}
    for raiz, dirs, archivos in os.walk(carpeta):
        if os.path.basename(raiz) == ".trailer" and "analisis.json" in archivos:
            with open(os.path.join(raiz, "analisis.json"), encoding="utf-8") as f:
                for it in (json.load(f).get("cache") or {}).values():
                    if isinstance(it, dict) and it.get("nombre") and it.get("dur"):
                        hay[(_clave_toma(it["nombre"]), round(float(it["dur"])))] = it
    tomas, faltan = [], []
    for t in banco["tomas"]:
        it = hay.get((_clave_toma(t["ruta"]), round(float(t["dur"]))))
        ia = (it or {}).get("ia") or {}
        if not ia.get("detalle"):
            faltan.append(_clave_toma(t["ruta"]))
            continue
        r = dict(ia["detalle"])
        r.update({"util": ia.get("util"), "belleza": ia.get("belleza"), "escena": ia.get("escena"),
                  "nombre_hoy": it["nombre"], "ia": ia.get("modelo")})
        tomas.append({"ruta": t["ruta"], "dur": t["dur"], "s": None, "r": r})
    if not tomas:
        print("En %s no hay ninguna bóveda con las tomas del banco." % carpeta)
        return 1
    ruta = _guardar("corrida_" + nombre, {"nombre": nombre, "hecho": time.strftime("%Y-%m-%d %H:%M"),
                                          "variables": ["guardado en " + carpeta], "total_s": None, "tomas": tomas})
    print("%s: %d tomas de lo guardado%s" % (ruta, len(tomas), (" · faltan: " + ", ".join(faltan)) if faltan else ""))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)      # con la salida a un archivo, cada línea al momento
    a = sys.argv[1:]
    if len(a) > 1 and a[0] == "--banco":
        BANCO, a = re.sub(r"[^\w\-]+", "_", a[1]), a[2:]
    if not a or a[0] not in ("elegir", "correr", "comparar", "lista", "juzgar", "guardado", "traer", "preparar") or (
            a[0] in ("correr", "comparar", "traer") and len(a) < 2):
        print(__doc__)
        sys.exit(1)
    if a[0] == "juzgar":
        sys.exit(juzgar([x for x in a[1:] if x != "--fallos"], "--fallos" in a))
    if a[0] == "traer":
        sys.exit(traer(a[1], a[2:]))
    if a[0] == "preparar":
        sys.exit(preparar())
    if a[0] == "guardado":
        sys.exit(guardado(a[1], a[2]) if len(a) > 2 else (print(__doc__) or 1))
    if a[0] == "elegir":
        sys.exit(elegir(int(a[1]) if len(a) > 1 else 20))
    if a[0] == "correr":
        sys.exit(correr(a[1], a[2:]))
    if a[0] == "comparar":
        sys.exit(comparar(a[1], a[2] if len(a) > 2 else None))
    sys.exit(lista())

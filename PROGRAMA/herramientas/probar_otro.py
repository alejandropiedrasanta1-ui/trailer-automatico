# -*- coding: utf-8 -*-
"""
probar_otro.py - (24-dic) Subir una referencia de CUALQUIER tema y el tipo «Otro», sin DaVinci, sin tarjeta y sin material de nadie
(unos 40 s). Correrlo tras tocar plantilla_ref, elegir_otro, otro, vision_otro o la parte de «otro» de armar_ref y build_trailers.

    python PROGRAMA/herramientas/probar_otro.py            todo
    python PROGRAMA/herramientas/probar_otro.py elegir     solo una parte: textos | preguntas | cortes | elegir | plantillas

  textos       el tipo «Otro» no trae ni un texto de fiesta, ni «MI BODA» en el nombre del video
  preguntas    a la IA grande no se le habla de novios; en boda y XV, sus preguntas de siempre
  cortes       una referencia hecha aquí con cortes conocidos (también de 0,2 s): cuántos se ven y cuántos sobran
  elegir       tomas inventadas de seis temas: cada hueco lleva una de su tema, lo borroso no entra, nadie sale tres veces si hay otra
               y ningún corte se mueve
  plantillas   la que sube la persona se ve y se arma; las que quitó el 8-dic, no

La ventana (subirla de verdad, que quede elegida) se prueba con `capturas_web/capturar.py referencia`. Sale con 1 si algo falla."""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
ZONA = tempfile.mkdtemp(prefix="probar_otro_")
os.environ.update(TRAILER_DATOS=ZONA, TRAILER_LIBERAR="0", TRAILER_AVISOS="0", TRAILER_IA_DESCARGA="0", TRAILER_SIN_DAVINCI="1",
                  TRAILER_NO_ESCRIBIR_MATERIAL="1", CUDA_VISIBLE_DEVICES="-1", TRAILER_DML="0", TRAILER_ACEL_CUDA="0",
                  TRAILER_IA_LOCAL="0")
sys.path.insert(0, os.path.join(PROG, "nucleo"))
import rutas  # noqa: E402

FIESTA = ("novi", "quincea", "festejad", "boda", "xv", "vals", "ceremonia", "altar", "sacerdote", "padrino", "celebrar")
FALLOS = []


def di(bien, que):
    print(("  bien   " if bien else "  FALLA  ") + que, flush=True)
    if not bien:
        FALLOS.append(que)


def poner_tipo(tipo, **mas):
    os.makedirs(os.path.dirname(rutas.ESTADO), exist_ok=True)
    with open(rutas.ESTADO, "w", encoding="utf-8") as f:
        json.dump(dict({"tipo_evento": tipo}, **mas), f)
    t = os.stat(rutas.ESTADO).st_mtime_ns + random.randint(1, 10 ** 6) * 1000        # (dos escrituras en el mismo instante)
    os.utime(rutas.ESTADO, ns=(t, t))


def textos():
    import motor
    import otro
    with open(os.path.join(PROG, "config", "perfiles_evento.json"), encoding="utf-8") as f:
        p = json.load(f).get("otro") or {}
    t = json.dumps({k: v for k, v in p.items() if k != "nombre"}, ensure_ascii=False).lower()
    di(bool(p) and not any(x in t for x in FIESTA), "el perfil «otro» no trae textos de fiesta")
    di(p == otro.PERFIL, "y es el mismo que lleva el programa por si la persona tiene unos perfiles editados de antes")
    poner_tipo("otro")
    di(otro.activo() and rutas.titulo_videos() == "MI VIDEO", "sin nombre, el video se llama «MI VIDEO»")
    n = motor.nombre_detallado("VIDEO HORIZONTAL 001", {"momento": "FIESTA", "tipo": "video", "ia": {"escena": "un gol"},
                                                       "ia_tomas": {"festejada": [0.1], "clave": [[1, "vals", 0.99]]}}, None, "otro", ".MP4", "D:/x")
    di(not any(x in n.lower() for x in FIESTA + ("fiesta",)), "el nombre de una toma no dice fiesta ni vals: %s" % n)
    poner_tipo("boda")
    di(not otro.activo() and rutas.titulo_videos() == "MI BODA", "y en una boda, todo como siempre")


def preguntas():
    import vision_ia
    import vision_otro
    for n, x in (("la toma", vision_otro.PROMPT_TOMA), ("un cuadro", vision_otro.PROMPT_INSTANTE_EDITOR + vision_otro.PROMPT_INSTANTE),
                 ("de principio a fin", vision_otro.PROMPT_DETALLE + vision_otro.PROMPT_DETALLE_2), ("el juez", vision_otro.PROMPT_JUEZ)):
        malas = [p for p in FIESTA if p in x.lower()]
        di(not malas, "%s, sin una fiesta%s" % (n, " (dice %s)" % malas if malas else ""))
    datos = {"evento": vision_otro.EVENTO, "n": 6, "dur": "9", "seg": "1, 2"}
    di("%(" not in vision_otro.PROMPT_DETALLE % datos + vision_otro.PROMPT_DETALLE_2 % {"n": 6, "claves": ""}, "los huecos de la pregunta se llenan")
    poner_tipo("otro")
    en_otro = json.dumps(vision_ia._cuerpo_instante("x", "img", True), ensure_ascii=False)
    poner_tipo("xv")
    en_xv = json.dumps(vision_ia._cuerpo_instante("x", "img", True), ensure_ascii=False)
    di("cualquier tema" in en_otro and "cualquier tema" not in en_xv, "cada tipo recibe la suya")
    dichas, pedir = [], vision_ia._pedir                      # lo que de verdad se le manda, sin mandarlo
    vision_ia._pedir = lambda _u, cuerpo, **_k: dichas.append(cuerpo["messages"][0]["content"]) or {}
    for t in ("otro", "boda"):
        poner_tipo(t)
        vision_ia.juez_cuadro("x", "img")
    vision_ia._pedir = pedir
    di("cualquier tema" in dichas[0] and dichas[1] == vision_ia.PROMPT_JUEZ, "y el juez de cuadros, también")


def cortes():
    """Una referencia con cortes conocidos: dibujos de ffmpeg que no se parecen entre sí, con planos de 0,2 a 1,6 s."""
    import plantilla_ref
    fps, rnd = 30, random.Random(8)
    fuentes = [x % "s=640x360:r=30" for x in ("testsrc2=%s", "testsrc=%s", "mandelbrot=%s:start_scale=2", "smptebars=%s", "rgbtestsrc=%s",
                                              "sierpinski=%s:seed=5", "cellauto=%s:rule=110:seed=5",
                                              "gradients=%s:c0=0x102040:c1=0xE0A030:n=2:speed=0.02:seed=5")]
    largos = [rnd.choice((0.2, 0.27, 0.34, 0.5, 0.7, 1.0, 1.6)) for _ in range(22)] + [8.0]        # y un plano largo, de viaje
    partes, orden, ant = [], [], None
    for k, d in enumerate(largos):
        f = rnd.choice([x for x in fuentes if x != ant])
        ant = f
        partes += ["-f", "lavfi", "-t", "%.4f" % (round(d * fps) / fps), "-i", f]
        orden.append("[%d:v]format=yuv420p,setsar=1[v%d];" % (k, k))
    video = os.path.join(ZONA, "referencia.mp4")
    n = len(largos)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y"] + partes + ["-f", "lavfi", "-t", "30", "-i", "sine=f=330", "-filter_complex",
                        "".join(orden) + "".join("[v%d]" % k for k in range(n)) + "concat=n=%d:v=1[v]" % n, "-map", "[v]", "-map", "%d:a" % n,
                        "-r", str(fps), "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-c:a", "aac", video],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return di(False, "ffmpeg no hizo la referencia de prueba: %s" % (r.stderr or "")[-200:])
    verdad, t = [], 0
    for d in largos[:-1]:
        t += round(d * fps)
        verdad.append(t / fps)
    poner_tipo("otro")
    info = plantilla_ref.importar(video, seccion="trailer", log=lambda *_a: None)
    hay = [p["ini"] for p in info["planos"][1:]]
    ok = sum(1 for v in verdad if any(abs(v - h) <= 1.01 / fps for h in hay))
    mas = sum(1 for h in hay if not any(abs(v - h) <= 1.01 / fps for v in verdad))
    di(ok >= 0.9 * len(verdad) and mas <= 1, "ve %d de %d cortes en su cuadro (con planos de 0,2 s) y le sobran %d" % (ok, len(verdad), mas))
    di(info["planos"][-1]["dur"] > 7.9, "un plano de 8 s se queda entero (en una boda se parte en trozos con fundido)")
    di(info["nombre"].startswith("REFERENCIA ") and bool(info.get("subida")) and info.get("tema") == "otro",
       "se llama «%s» y sabe que es de otro tema" % info["nombre"])


def _tomas_inventadas(rnd, temas, por_tema):
    """Lo que el análisis sabría de unas tomas de `temas`, con su huella de imagen: las de un tema se parecen entre sí."""
    import numpy as np
    g = np.random.default_rng(5)
    ejes = g.normal(size=(len(temas), 768))
    comun = g.normal(size=768)
    items, huellas = [], {}
    for k, tema in enumerate(temas):
        for j in range(por_tema):
            n = 20                                       # 10 s
            borrosa = j == 0
            nit = [1.0 if borrosa else rnd.uniform(18, 26) for _ in range(n)]
            h = 2.2 * comun + 1.6 * ejes[k] + 0.5 * g.normal(size=(5, 768))
            r = "%s_%d.mp4" % (tema, j)
            huellas[r] = ([1.0, 3.0, 5.0, 7.0, 9.0], (h / np.linalg.norm(h, axis=1, keepdims=True)).astype(np.float32))
            items.append({"ruta": r, "nombre": r, "tipo": "video", "dur": 10.0, "horizontal": True, "hora": "2026-01-%02dT10:%02d:00" % (1 + j, k),
                          "vista": {"nit": nit, "pan": [[rnd.uniform(-1, 1), 0.0] for _ in range(n)], "quem": [0.0] * n},
                          "temblor": [0.3] * n, "color": [[0.4]] * n, "tema": tema, "borrosa": borrosa})
    return items, huellas, ejes, comun


def elegir():
    import base64

    import armar_ref
    import elegir_otro as eo
    import numpy as np
    rnd = random.Random(3)
    temas = ["futbol", "playa", "cocina", "desfile", "motos", "montaña"]
    items, huellas, ejes, comun = _tomas_inventadas(rnd, temas, 5)

    class Plan:
        def vista(self, v):
            return eo.vista(v, 22.0)[:2]
    tomas = []
    for v in items:
        t = eo._Toma(v, Plan(), False, armar_ref.VERTICAL_ESCALA)
        t.huellas(huellas[v["ruta"]])
        tomas.append(t)
    g = np.random.default_rng(9)
    huecos, x, de = [], 0.0, []
    for k in range(40):
        d = rnd.choice((0.2, 0.4, 0.6, 1.2, 2.0))
        tema = rnd.randrange(len(temas))
        h = 2.2 * comun + 1.6 * ejes[tema] + 0.6 * g.normal(size=768)
        q = np.clip(np.round(h * 127 / np.abs(h).max()), -127, 127).astype(np.int8)
        huecos.append({"ini": round(x, 3), "fin": round(x + d, 3), "dur": d, "entra": "corte", "mov": [rnd.choice((0, 1.2, -1.2)), 0.0, 0.0],
                       "clip": base64.b64encode(q.tobytes()).decode("ascii")})
        de.append(temas[tema])
        x += d
    antes = json.dumps(huecos)
    rep = eo.Reparto(armar_ref, Plan(), tomas, eo._partir_largos(huecos, tomas, print), {"nombre": "PRUEBA"})
    van = rep.repartir()
    m = rep.medidas()
    bien = sum(1 for e, t in zip(van, de) if e["t"].v["tema"] == t)
    di(all(e is not None for e in van) and json.dumps(huecos) == antes, "los 40 huecos llenos y ningún corte movido")
    di(bien >= 34, "%d de 40 planos con una toma de su tema (al azar, 7)" % bien)
    di(not any(e["t"].v["borrosa"] for e in van), "ninguna toma borrosa")
    di(m["mas_usada"] <= 3, "la toma que más sale, %d veces (40 planos y 24 tomas buenas)" % m["mas_usada"])
    igual = [float(rep.ref[i] @ rep.ref[i + 1]) >= eo.REF_SIGUE for i in range(39)]          # la referencia sigue en el mismo plano
    di(not any(a["t"] is b["t"] and not igual[i] for i, (a, b) in enumerate(zip(van, van[1:]))),
       "nunca la misma toma a los dos lados de un corte (salvo si la referencia tampoco cambia: %d)" % sum(igual))
    pisan = [1 for i, a in enumerate(van) for j, b in enumerate(van) if j > i and a["t"] is b["t"]
             and a["x"] < b["x"] + huecos[j]["dur"] - 0.05 and b["x"] < a["x"] + huecos[i]["dur"] - 0.05]
    di(not pisan, "ni el mismo trozo dos veces")
    largo = [dict(huecos[0], ini=0.0, fin=24.0, dur=24.0)]
    partes = eo._partir_largos(largo, tomas, lambda *_a: None)
    di(len(partes) == 3 and abs(sum(p["dur"] for p in partes) - 24.0) < 0.01, "un plano más largo que todas las tomas se parte (%d), sin hueco negro" % len(partes))
    pocas = eo.Reparto(armar_ref, Plan(), [t for t in tomas if t.v["tema"] == "playa"], huecos, {"nombre": "PRUEBA"}).repartir()
    di(all(e is not None for e in pocas), "con cinco tomas para 40 planos, también se llena")
    sin = eo.Reparto(armar_ref, Plan(), [eo._Toma(v, Plan(), False, armar_ref.VERTICAL_ESCALA) for v in items],
                     [{k: x for k, x in h.items() if k != "clip"} for h in huecos], {"nombre": "PRUEBA"}).repartir()
    di(all(e is not None and not e["t"].v["borrosa"] for e in sin), "sin la IA que mide el parecido, elige por lo bien que se ve")


def juez():
    """(29-dic, mejoras 3270 y 3271) Lo que el juez da por malo cede a otra toma, sin repetir trozo ni dejar huecos; y el nombre que dice boda."""
    import armar_ref
    import elegir_otro as eo
    import otro
    rnd = random.Random(3)
    items, _h, _e, _c = _tomas_inventadas(rnd, ["futbol", "playa", "cocina", "desfile"], 5)

    class Plan:
        def vista(self, v):
            return eo.vista(v, 22.0)[:2]
    huecos = [{"ini": 2.0 * k, "fin": 2.0 * k + 2.0, "dur": 2.0, "entra": "corte"} for k in range(12)]

    def armar():
        rep = eo.Reparto(armar_ref, Plan(), [eo._Toma(v, Plan(), False, armar_ref.VERTICAL_ESCALA) for v in items], huecos, {"nombre": "PRUEBA"})
        rep.repartir()
        return rep
    rep = armar()
    tapadas = {rep.elegido[k]["t"].ruta for k in (2, 5, 9)}
    antes = list(rep.elegido)
    r = rep.con_el_juez(lambda e, _d, _r: "algo delante" if e["t"].ruta in tapadas else "", {0})
    malos = [k for k, e in enumerate(antes) if k and e["t"].ruta in tapadas]
    di(r["vistos"] == 11 and r["malos"] == len(malos), "mira los 11 planos (la intro no) y encuentra los %d tapados" % len(malos))
    di(r["cambiados"] == len(malos) and not any(e["t"].ruta in tapadas for e in rep.elegido[1:]), "los %d ceden a otra toma" % len(malos))
    di(all(rep.elegido[k] is antes[k] for k in range(12) if k not in malos), "los demás, donde estaban")
    van = rep.elegido
    di(not any(a["t"] is b["t"] and a["x"] < b["x"] + 1.95 and b["x"] < a["x"] + 1.95 for i, a in enumerate(van) for b in van[i + 1:]), "ningún trozo dos veces")
    rep = armar()
    antes = list(rep.elegido)
    r = rep.con_el_juez(lambda *_a: "oscura")
    di(rep.elegido == antes and len(r["quedan"]) == 12, "si todo es malo, se queda lo que había: ni un hueco vacío")
    b62 = [r"D:\BODA 62 - 14 NOV 2026\03 VIDEO ORIGINAL\DRON", r"D:\BODA 62 - 14 NOV 2026\02 FOTOS EDITADAS"]
    di(otro.fiesta_de(otro.carpetas_de_arriba(b62)) == "boda" and otro.fiesta_de(["BODA 2026-11-14"]) == "boda" and otro.fiesta_de(["XV_Ana"]) == "xv",
       "la carpeta de arriba o el nombre dicen boda y XV")
    di(not any(otro.fiesta_de(x) for x in (["Torneo de futbol"], ["VIDEO 2026-11-14"], ["Bodas y XV"], [None], ["boda", "xv"], ["Bodega"])),
       "un torneo, una bodega o las dos cosas a la vez: no se pregunta")


def relojes():
    import otro
    def t(dia, hora, reloj, foto=False, camara_dia=None, **mas):
        return dict({"tipo": "foto" if foto else "video", "nombre": "%s %s" % (dia, hora), "hora": "%sT%s:00" % (dia, hora), "reloj": reloj,
                     "hora_camara": "%sT%s:00" % (camara_dia or dia, hora), "origen_hora": "exif"}, **mas)
    malo = [t("2026-11-14", "%02d:10" % h, "ok") for h in range(10, 22)] + \
           [t("2026-11-14", "%02d:20" % h, "corregido", True, "2018-12-02") for h in range(10, 22)]
    otro.ordenar(malo)
    di(all(any(i["momento"] == m and i["tipo"] == "video" for i in malo) and any(i["momento"] == m and i["tipo"] == "foto" for i in malo) for m in otro.MOMENTOS),
       "una cámara que marca 2018 queda entre las demás: hay videos y fotos en el inicio, el medio y el final")
    viaje = [t("2026-11-14", "10:00", "ok")] + [t("2026-11-14", "11:%02d" % d, "corregido", False, "2026-11-%02d" % d) for d in range(10, 20)]
    otro.ordenar(viaje)
    di([i["hora"][:10] for i in viaje[1:]] == ["2026-11-%02d" % d for d in range(10, 20)], "un viaje de diez días conserva sus días")
    solas = [t("2026-11-14", "%02d:00" % h, "corregido", False, "2018-12-02") for h in range(5)]
    otro.ordenar(solas)
    di(all(i["hora"].startswith("2018") for i in solas), "si ninguna está en hora, como antes")
    poner_tipo("otro")
    si = otro.activo()
    import builtins
    abre = builtins.open

    def ocupado(ruta, *a, **k):
        if str(ruta) == str(rutas.ESTADO):
            raise PermissionError(13, "ocupado")
        return abre(ruta, *a, **k)
    os.utime(rutas.ESTADO)
    builtins.open = ocupado
    try:
        sigue = otro.activo()
    finally:
        builtins.open = abre
    di(si and sigue, "con el estado ocupado por otro proceso, sigue siendo un «Otro»")


def plantillas():
    import motor
    import plantilla_ref as pr

    def hacer(n, **mas):
        d = os.path.join(pr.carpeta(), n)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "info.json"), "w", encoding="utf-8") as f:
            json.dump(dict({"nombre": n, "dur": 33.3, "vertical": True, "planos": [{"ini": 0, "fin": 33.3, "dur": 33.3}]}, **mas), f)
    hacer("BODA 40")
    hacer("HORIZONTAL 9", vertical=False, seccion="trailer")
    hacer("REFERENCIA 8", subida="2026-12-24", dur=24.6)
    hacer("REFERENCIA 9", subida="2026-12-24", vertical=False, seccion="trailer")
    vistas = {i["nombre"] for i in pr.lista(todas=True) if not pr.escondida(i)}
    di({"REFERENCIA 8", "REFERENCIA 9"} <= vistas, "las que se suben desde hoy se ven, de pie y acostadas")
    di(not {"BODA 40", "HORIZONTAL 9", "BODA 1"} & vistas, "las de fábrica y las que subió antes siguen sin salir")
    di("REFERENCIA 8" in {i["nombre"] for i in pr.lista()}, "la de pie, en la página Vertical (aunque dure lo mismo que una de fábrica)")
    for cat in ("boda", "xv"):
        poner_tipo("otro", plantillas_ref=["REFERENCIA 8", "BODA 40"], plantillas_trailer=["REFERENCIA 9", "HORIZONTAL 9"], plantillas_categoria=cat)
        est = motor.leer_estado()
        motor.ordenar_horizontal(est)
        van = motor._plantillas_a_armar(est)[0]
        di({"REFERENCIA 8", "REFERENCIA 9"} <= set(van) and not {"BODA 40", "HORIZONTAL 9"} & set(van), "con la pestaña en «%s» se arman %s" % (cat, van))
    di(pr.siguiente_referencia() == "REFERENCIA 10", "la siguiente será la 10")
    pr.renombrar_todas(lambda *_a: None)
    di(os.path.isdir(os.path.join(pr.carpeta(), "REFERENCIA 9")), "al abrir el programa no se le cambia el nombre")


def herencia():
    """(25-dic) El evento que sigue a un «Otro» vuelve a la fiesta de antes, y lo mirado como «Otro» se mira otra vez como fiesta."""
    import time
    import analizar_material as am
    import motor
    ahora = time.time()
    poner_tipo("otro", tipo_fiesta="xv", nombre_xv="Torneo", terminado_t=ahora, _datos_t=ahora - 100)
    motor.archivar_material("Torneo")
    di(motor.leer_estado().get("tipo_evento") == "xv", "tras un «Otro», el evento nuevo vuelve al tipo de antes (%s)" % motor.leer_estado().get("tipo_evento"))
    poner_tipo("otro", tipo_fiesta="xv", nombre_xv="Otro torneo", terminado_t=ahora - 100, _datos_t=ahora)
    motor.archivar_material("Torneo")
    di(motor.leer_estado().get("tipo_evento") == "otro", "pero si «Otro» se eligió para el nuevo, se queda")
    poner_tipo("boda", nombre_xv="Ana", terminado_t=ahora, _datos_t=ahora - 100)
    motor.archivar_material("Ana")
    di(motor.leer_estado().get("tipo_evento") == "boda", "una boda sigue siendo boda")

    class Alto(Exception):
        pass

    def alto(*_a):
        raise Alto()
    import vision_ia as via
    guarda = am._de_nuevo_con_la_grande, am._clave, via.modo_vista, via.modelo, via.en_gpu
    am._de_nuevo_con_la_grande, am._clave = alto, (lambda r: r)      # (se para ahí: lo que sigue enciende la IA)
    via.modo_vista, via.modelo, via.en_gpu = (lambda *_a: "grande"), (lambda *_a: "gemma"), (lambda *_a: True)
    try:
        for tipo, queda in (("boda", False), ("otro", True)):
            poner_tipo(tipo)
            cache = {"a": {"ia": {"tema": "otro", "v": 99}}, "b": {"ia": {"momento": "FIESTA", "v": 99}}}
            try:
                am._ver_con_ia(cache, [("video", "a"), ("video", "b")], lambda *_a: None)
            except Alto:
                pass
            di(bool(cache["a"]["ia"]) == queda and cache["b"]["ia"].get("v") == 99,
               "siendo «%s», lo mirado como «Otro» %s y lo de una fiesta no se toca" % (tipo, "vale" if queda else "se vuelve a mirar"))
        via.modelo = lambda *_a: None
        poner_tipo("boda")
        cache = {"a": {"ia": {"tema": "otro", "sirve": False, "v": 99}}}
        try:
            am._ver_con_ia(cache, [("video", "a")], lambda *_a: None)
        except Alto:
            pass
        di(cache["a"]["ia"].get("sirve") is False, "si la IA no puede contestar ahora, la toma no pierde lo que ya se sabía de ella")
    finally:
        am._de_nuevo_con_la_grande, am._clave, via.modo_vista, via.modelo, via.en_gpu = guarda


PARTES = {"herencia": herencia, "textos": textos, "preguntas": preguntas, "plantillas": plantillas, "relojes": relojes, "elegir": elegir, "juez": juez, "cortes": cortes}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        for n in [a for a in sys.argv[1:] if a in PARTES] or list(PARTES):
            print(n)
            try:
                PARTES[n]()
            except Exception as ex:
                import traceback
                di(False, "%s revienta: %r\n%s" % (n, ex, traceback.format_exc()[-900:]))
    finally:
        shutil.rmtree(ZONA, ignore_errors=True)
    print("TODO BIEN" if not FALLOS else "%d FALLOS" % len(FALLOS))
    sys.stdout.flush()
    os._exit(1 if FALLOS else 0)                     # (los motores que quedan abiertos no retrasan la salida)


if __name__ == "__main__":
    main()

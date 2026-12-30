# -*- coding: utf-8 -*-
"""
probar_voces.py - (25-dic) Las IA que limpian, escriben y separan voces (mejoras 3051 a 3054 y 3057), probadas en segundos, sin tarjeta,
sin modelos y sin tocar nada de la persona: con motores DE MENTIRA que hablan las mismas líneas JSON. Comprueba:

  - voz limpia: qué IA se elige y qué pasa si falta; que lo ya limpiado (o un trozo de algo ya limpiado) no se repita; que en
    vivo se guarde aparte y se quede con los aplausos; que un fallo o una IA que no arranca deje la voz para DaVinci;
  - el eco: se le quita a todas las voces (3075; apagada, solo a lo dicho en una nave que retumba) sin comerse lo que dicen, y lo ya
    hecho con eco no se confunde con lo hecho sin él;
  - lo que rodea a la voz: se baja en todo el tramo, y donde la gente aplaude vuelve, sin saltos;
  - quien escribe (Cohere): cada palabra en su cuadro, las frases cortadas en el punto o en el silencio y no en los 35 s, el eco
    de una iglesia y la voz lejana marcados, y la voz cercana no; que si no está, no cabe o no arranca escriba Whisper;
  - quién habla (Nemotron): cada frase, de quien más habla encima; y si falla, la IA de antes;
  - los discursos: una pausa de emoción de la misma persona no parte el suyo; otra persona, sí;
  - el timbre (3140 y 3141), con voces inventadas: a cada persona lo suyo, sin tocar a quien ya suena bien ni los aplausos, al mismo
    volumen; el clic de la cámara de fotos; y que lo que ya limpió la IA no se vuelva a limpiar.

    python PROGRAMA/herramientas/probar_voces.py            sale con 1 si algo falla
    python PROGRAMA/herramientas/probar_voces.py --motor    además, con el Python del motor de IA (sin modelos): que el recorrido
                                                            propio de Mamba dé lo mismo que la cuenta de libro, cuadro a cuadro
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "nucleo"))
os.environ.setdefault("TRAILER_LIBERAR", "0")
os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")
CASA = tempfile.mkdtemp(prefix="probar_voces_")
os.environ["TRAILER_DATOS"] = CASA
os.environ["TRAILER_EDITOR"] = "studio"
for _n in (3051, 3052, 3053, 3054):
    os.environ["TRAILER_MEJORA_%d" % _n] = "1"
os.environ["TRAILER_MEJORA_2575"] = "0"
import numpy as np  # noqa: E402
import rutas  # noqa: E402
import ia_propia  # noqa: E402

FALLOS = []


def vale(que, bien, dato=""):
    print("  %s %s%s" % ("bien " if bien else "FALLA", que, "" if bien else "  -> %s" % (dato,)), flush=True)
    if not bien:
        FALLOS.append(que)


def archivo(ruta, texto=""):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)
    return ruta


# ---------------------------------------------------------------- voz limpia
LIMPIADOR = '''import json, sys
t = json.load(open(sys.argv[1], encoding="utf-8"))
open(t["modelo"] + ".pedido", "a", encoding="utf-8").write(json.dumps(t["tramos"]) + "\\n")
open(t["modelo"] + ".tarea", "w", encoding="utf-8").write(json.dumps(t))
modo = open(t["modelo"], encoding="utf-8").read()
if modo == "roto": sys.exit(1)
if modo == "sin sitio": print(json.dumps({"error": "sin sitio en la tarjeta"})); sys.exit(0)
for q in t["tramos"]:
    if "falla" in q["ruta"]: print(json.dumps({"sale": q["sale"], "error": "sin audio"})); continue
    open(q["sale"], "w").write("wav"); print(json.dumps({"sale": q["sale"], "voz_db": -20, "resto_db": -30}))
print(json.dumps({"fin": 1}))
'''


def voz_limpia_():
    print("VOZ LIMPIA")
    import voz_limpia as V
    rutas_codigo, py, var = rutas.codigo, ia_propia.python_torch, ia_propia.variante
    ia_propia.variante = lambda: "win-cuda"
    falso = archivo(os.path.join(CASA, "limpiador.py"), LIMPIADOR)
    rutas.codigo = lambda n: falso if n in ("motor_isolator.py", "motor_roformer.py") else rutas_codigo(n)
    ia_propia.python_torch = lambda: sys.executable
    dicho = []
    toma = archivo(os.path.join(CASA, "toma.mov"), "x" * 50)
    try:
        vale("sin ninguna de las dos IA, nada: la limpia DaVinci", V.limpiar([(toma, 10.0, 20.0)], dicho.append) == {})
        nueva = archivo(os.path.join(rutas.DATOS, "ia", "modelos", *V.MOTORES[0][3]), "bien")
        vieja = archivo(os.path.join(rutas.DATOS, "ia", "modelos", *V.MOTORES[1][3]), "bien")
        vale("con las dos, la nueva", V.motor()[0] == "isolator", V.motor())
        ia_propia.variante = lambda: "win-cpu"
        vale("sin tarjeta NVIDIA, ni se intenta: la limpia DaVinci", V.motor() is None, V.motor())
        ia_propia.variante = lambda: "win-cuda"
        os.environ["TRAILER_MEJORA_3051"] = "0"
        vale("la nueva apagada y la de antes también: ninguna", V.motor() is None, V.motor())
        os.environ["TRAILER_MEJORA_2575"] = "1"
        vale("la nueva apagada y la de antes encendida: la de antes", V.motor()[0] == "roformer", V.motor())
        os.environ.update(TRAILER_MEJORA_3051="1", TRAILER_MEJORA_2575="0")
        r = V.limpiar([(toma, 10.0, 60.0), (toma, 10.0, 60.0)], dicho.append)
        wav, desde = r[(toma, 10.0, 60.0)]
        vale("el tramo sale con 2 s de aire a cada lado", desde == 8.0 and wav.endswith("_800_6200.wav"), (wav, desde))
        def veces(m):
            try:
                with open(m + ".pedido", encoding="utf-8") as f:
                    return len(f.read().splitlines())
            except OSError:
                return 0
        antes = veces(nueva)
        r2 = V.limpiar([(toma, 10.0, 60.0)], dicho.append)
        vale("lo ya limpiado no se repite", veces(nueva) == antes and r2 == r, (antes, veces(nueva)))
        r3 = V.limpiar([(toma, 25.0, 40.0)], dicho.append)
        vale("ni un trozo de algo ya limpiado", veces(nueva) == antes and r3[(toma, 25.0, 40.0)] == (wav, 8.0), r3)
        it = {"oido": {"clap": {"aplausos": [[30.0, 35.0, 5.0, "strong"], [50.0, 55.0, 2.0, "plausible"]],
                                "vitores": [[35.2, 37.0, 6.0, "strong"]], "risas": [[90.0, 92.0, 6.0, "strong"]]}}}
        q = V.reacciones(it, 10.0, 60.0)
        vale("las reacciones seguras y juntas, sin las dudosas ni las de fuera", q == [[29.7, 37.3]], q)
        dice = {"pasajes": [{"ini": 12.0, "fin": 25.0}], "cortos": [{"ini": 20.0, "fin": 31.0}]}
        vale("un discurso en vivo se limpia; un beso o un baile sin palabras, no", V.hablado(dice, 10.0, 60.0) and
             not V.hablado(dice, 30.0, 60.0) and not V.hablado({}, 10.0, 60.0))
        k = (toma, 10.0, 60.0)
        rv = V.limpiar([k], dicho.append, vivas={k: q})
        with open(nueva + ".pedido", encoding="utf-8") as f:
            ult = json.loads(f.read().splitlines()[-1])[0]
        vale("en vivo se guarda aparte, para que conserve su volumen", os.path.basename(os.path.dirname(rv[k][0])) ==
             "voz_limpia_vivo" and rv[k][0] != wav, rv[k][0])
        vale("en vivo el lugar baja menos y los aplausos se quedan", ult["resto_db"] == V.RESTO_VIVO_DB > V.RESTO_DB
             and ult["deja"] == q and ult["deja_db"] == V.REACCION_DB, ult)
        import mezcla
        vale("la mezcla la distingue por su carpeta", mezcla.es_voz_limpia(wav) and not mezcla.es_voz_limpia(rv[k][0]))
        mala = archivo(os.path.join(CASA, "falla.mov"), "y" * 70)
        r4 = V.limpiar([(toma, 100.0, 110.0), (mala, 1.0, 9.0)], dicho.append)
        vale("si una falla, las demás salen y esa queda para DaVinci", list(r4) == [(toma, 100.0, 110.0)], r4)
        for modo, frase in (("roto", "no arrancó"), ("sin sitio", "sin sitio")):
            archivo(nueva, modo)
            dicho.clear()
            vale("motor «%s»: {} y se dice" % modo, V.limpiar([(toma, 200.0, 210.0)], dicho.append) == {}
                 and any(frase in d and "DaVinci" in d for d in dicho), dicho)
        archivo(nueva, "bien")
        eco_(V, nueva, dicho)
        vale("no queda ninguna tarea a medias", not [f for f in os.listdir(V.CARPETA) if f.startswith("tarea_")])
        os.remove(nueva), os.remove(vieja)
    finally:
        rutas.codigo, ia_propia.python_torch, ia_propia.variante = rutas_codigo, py, var


def volumen_():
    """La voz limpia sale a un volumen que se oiga, sin subir el lugar ni dejar que un aplauso la tape (voz_archivo.limpio)."""
    import voz_archivo as A
    rng, n = np.random.default_rng(8), 20 * 48000
    habla = (np.sin(2 * np.pi * 180 * np.arange(n) / 48000) * (np.arange(n) // 24000 % 3 > 0)).astype(np.float32)
    lado = rng.standard_normal((2, n)).astype(np.float32)

    def sale(voz_db, lugar_db, aplauso_db=None):
        v = habla * 10 ** (voz_db / 20.0) * 2 ** 0.5
        o = lado * 10 ** (lugar_db / 20.0)
        t = {"ini": 100.0, "resto_db": -14.0, "deja": [], "deja_db": -2.0}
        if aplauso_db is not None:
            o[:, 10 * 48000:14 * 48000] *= 10 ** ((aplauso_db - lugar_db) / 20.0)
            t["deja"] = [[110.0, 114.0]]
        y = A.limpio(t, v + o, v, -18.0)
        calla = habla == 0
        if aplauso_db is not None:
            calla[:11 * 48000] = calla[13 * 48000:] = False
        return A.habla_db(y[:, 15 * 48000:]), 10 * np.log10((y[:, calla] ** 2).mean()), 20 * np.log10(np.abs(y).max())
    v, _l, _p = sale(-39.0, -45.0)
    vale("unos votos grabados a -39 dB salen a -23", abs(v - A.VOZ_DB) < 0.7, "%.1f" % v)
    v, _l, _p = sale(-18.0, -40.0)
    vale("una voz ya fuerte se queda como está", abs(v + 18.0) < 0.5, "%.1f" % v)
    _v, l, _p = sale(-45.0, -30.0)
    vale("si el lugar es más fuerte que la voz, no se sube con ella", l <= A.PISO_DB + 0.5 or abs(l + 44.0) < 1.0, "%.1f" % l)
    v, l, p = sale(-37.0, -50.0, -18.0)
    vale("un aplauso junto a la cámara no tapa a quien habla", abs(v - A.VOZ_DB) < 1.0 and l - v < A.REACCION_SOBRE_DB + 1.5
         and p < A.PICO_DB + 0.1, "voz %.1f, aplauso %.1f, pico %.1f" % (v, l, p))
    v, l, _p = sale(-22.0, -50.0, -28.0)
    vale("y uno normal se queda casi entero", abs(l + 30.0) < 1.0, "%.1f" % l)


def eco_(V, nueva, dicho):
    """Menos eco (mejora 3057): a quién se le quita, y que encenderla no reutilice lo limpiado con eco."""
    import mejoras
    import voz_archivo as A
    vale("encendida: la persona oyó los votos y los quiso sin eco", mejoras.TABLA[3057][1])
    sr, n = 48000, 26 * 48000
    t, rng = np.arange(n) / sr, np.random.default_rng(3)      # (con esta, la nave mide como las de verdad: cae 2 dB y late un 11 %)
    ritmo = np.cumsum(np.interp(t, np.arange(0, 27, 0.35), rng.uniform(2.6, 6.5, 78))) / sr
    lenta = np.interp(t, np.arange(0, 27, 0.45), rng.uniform(0.0, 1.0, 60)) ** 1.6
    voz = lenta * (0.25 + 0.75 * np.clip(np.sin(2 * np.pi * ritmo), 0, 1)) * \
        sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 22)) * 0.05 + rng.standard_normal(n) * 0.0006
    cola = rng.standard_normal(int(2.5 * sr)) * 10 ** (-3 * np.arange(int(2.5 * sr)) / (2.5 * sr))
    cola = np.concatenate(([1.0], cola / np.sqrt((cola ** 2).sum()) * 7.0))
    nave = np.fft.irfft(np.fft.rfft(voz, 4 * n) * np.fft.rfft(cola, 4 * n))[:n]
    vale("una voz cercana no retumba; la misma en una nave, sí", not A.retumba(voz.astype(np.float32)) and
         A.retumba(nave.astype(np.float32)))
    vale("de una palabra suelta no se fía", not A.retumba(nave[:6 * sr].astype(np.float32)))
    x = np.stack([nave, nave]).astype(np.float32)
    seca = (voz * 0.5).astype(np.float32)
    y = A.limpio({"ini": 0.0, "resto_db": -90.0}, x, nave.astype(np.float32), -18.0, sr, seca)
    vale("lo que suena es la voz sin eco, y el lugar no la trae de vuelta", np.corrcoef(y[0], voz)[0, 1] > 0.999, y.shape)
    rota = voz.copy()
    rota[8 * sr:14 * sr] *= 0.01
    vale("si al quitar el eco falta un trozo de lo dicho, se nota; más bajito y entera, no (3075)",
         A.se_come(voz, rota) > A.COME_MAX and A.se_come(voz, voz * 0.3) < 0.01, (A.se_come(voz, rota), A.se_come(voz, voz * 0.3)))
    toma = archivo(os.path.join(CASA, "eco.mov"), "z" * 60)
    con = V.limpiar([(toma, 5.0, 15.0)], dicho.append)[(toma, 5.0, 15.0)][0]
    os.environ["TRAILER_MEJORA_3057"] = "1"
    try:
        vale("encendida y sin su modelo, como si no estuviera", V.sin_eco() is None and
             V.limpiar([(toma, 5.0, 15.0)], dicho.append)[(toma, 5.0, 15.0)][0] == con)
        peso = archivo(os.path.join(rutas.DATOS, "ia", "modelos", *V.ECO), "bien")
        sin = V.limpiar([(toma, 5.0, 15.0)], dicho.append)[(toma, 5.0, 15.0)][0]
        with open(nueva + ".tarea", encoding="utf-8") as f:
            vale("con su modelo se le pasa al motor, y se guarda aparte de lo hecho con eco", json.load(f)["sin_eco"] == peso
                 and sin != con and os.path.isfile(con), (con, sin))
        with open(nueva + ".tarea", encoding="utf-8") as f:
            vale("y a todas las voces, no solo a las de la iglesia (3075)", json.load(f).get("eco_todas") is True)
        os.environ["TRAILER_MEJORA_3075"] = "0"
        try:
            nave_ = V.limpiar([(toma, 5.0, 15.0)], dicho.append)[(toma, 5.0, 15.0)][0]
            with open(nueva + ".tarea", encoding="utf-8") as f:
                vale("apagada, solo la iglesia, y lo de una no se confunde con lo de la otra",
                     json.load(f).get("eco_todas") is False and nave_ not in (sin, con))
        finally:
            del os.environ["TRAILER_MEJORA_3075"]
        vale("detrás de RoFormer no va", V.sin_eco("roformer") is None)
        os.remove(peso)
    finally:
        os.environ["TRAILER_MEJORA_3057"] = "0"


def cliente_():
    """Un equipo que se actualiza y no tiene los modelos nuevos: nada cambia, nada espera y nada se baja solo."""
    print("UN CLIENTE SIN LOS MODELOS NUEVOS")
    import voz_limpia as V
    import voz_local as L
    vale("ninguna de las que limpian está", V.modelo() is None and V.motor() is None and V.sin_eco() is None)
    t0 = time.time()
    dicho = []
    vale("la voz va como siempre, sin un solo aviso", V.limpiar([(__file__, 1.0, 9.0)], dicho.append) == {} and not dicho, dicho)
    vale("escribe Whisper", L._cohere() is None and L._sitio_gb() == L.SITIO_GB)
    vale("y sin esperar", time.time() - t0 < 3.0, "%.1f s" % (time.time() - t0))
    var, py = ia_propia.variante, ia_propia.python_torch
    ia_propia.variante, ia_propia.python_torch = (lambda: "win-cuda"), (lambda: sys.executable)
    try:
        nuevos = {"voz_isolator_v15", "nemotron3_diarization", "cohere_transcribe_2", "voz_reuse", "gaze_lle"}
        baja = {p["id"] for p, _e, _n in ia_propia.plan()}
        espera = {p["id"] for p in ia_propia.manifiesto()["paquetes"] if p.get("espera")}
        vale("los que están en espera no se bajan solos", not baja & espera and espera <= nuevos, sorted(baja & espera))
    finally:
        ia_propia.variante, ia_propia.python_torch = var, py


# ---------------------------------------------------------------- quien escribe y quien habla
def escribe_():
    print("QUIEN ESCRIBE (motor_oye)")
    sys.path.insert(0, os.path.join(RAIZ, "analisis"))
    import motor_oye as M
    rng = np.random.default_rng(3)
    y, hueco = [4, 4, 7, 2, 9], 0
    T, verdad = 40, {4: (3, 6), 5: (9, 11), 7: (15, 19), 2: (19, 22), 9: (30, 33)}
    p = rng.uniform(0, 0.05, (T, 12))
    p[:, hueco] = 1.0
    for (a, b), e in zip([(3, 6), (9, 11), (15, 19), (19, 22), (30, 33)], y):
        p[a:b, hueco], p[a:b, e] = 0.05, 1.0
    r = M.alinear(np.log(p / p.sum(1, keepdims=True)), y, hueco)
    vale("cada letra en su cuadro, también dos iguales seguidas", r == [(4, 3, 6), (4, 9, 11), (7, 15, 19), (2, 19, 22),
                                                                          (9, 30, 33)], (r, verdad))
    y = [int(v) for v in rng.integers(1, 12, 130)]              # un trozo largo: más de 127 estados
    p = np.full((400, 12), 0.01)
    p[:, hueco] = 1.0
    for k, e in enumerate(y):
        p[3 * k + 1, hueco], p[3 * k + 1, e] = 0.01, 1.0
    r = M.alinear(np.log(p / p.sum(1, keepdims=True)), y, hueco)
    vale("y 130 letras seguidas, sin perder ninguna", r == [(e, 3 * k + 1, 3 * k + 2) for k, e in enumerate(y)], r[:5])

    def trozo(ini, texto, paso=0.4, lp=-0.1):
        w = texto.split()
        return {"palabras": [[round(ini + k * paso, 2), round(ini + k * paso + 0.3, 2), x] for k, x in enumerate(w)],
                "lp": [lp] * len(w), "texto": texto}
    f = M.frases([trozo(0, "Lo que Dios ha unido, que no lo separe"), trozo(3.4, "el hombre. Amén.")])
    vale("el corte de los 35 s no parte la frase; el punto sí", [s["texto"] for s in f] ==
         ["Lo que Dios ha unido, que no lo separe el hombre.", "Amén."], f)
    f = M.frases([trozo(0, "Esta noche"), trozo(40, "tan especial")])
    vale("un silencio largo son dos frases", len(f) == 2 and f[0]["fin"] < 2 and f[1]["ini"] == 40.0, f)
    largo = trozo(0, " ".join("palabra%d" % k for k in range(100)))
    f = M.frases([largo])
    vale("una frase sin puntos no pasa de 28 s", all(s["fin"] - s["ini"] <= M.FRASE_S + 0.1 for s in f) and
         sum(len(s["palabras"]) for s in f) == 100, [(s["ini"], s["fin"]) for s in f])
    f = M.frases([trozo(0, "se han se han se han se han se han se han se han", lp=-0.5)])
    vale("una frase en bucle y sin confianza, fuera", f == [], f)
    f = M.frases([trozo(0, "santo santo santo es el señor dios santo santo santo santo es el señor", lp=-0.05)])
    vale("una oración que se repite de verdad, dentro", len(f) == 1, f)
    f = M.frases([trozo(0, "E tu és a princesa de Deus.", lp=-1.2), trozo(9, "Chau, papayito.", lp=-0.47)])
    vale("lo que ni ella entiende no se escribe; lo dicho entre el ruido, sí", [s["texto"] for s in f] == ["Chau, papayito."], f)
    rapido = [dict(palabras=[[k * 0.2 + i * 0.06, k * 0.2 + i * 0.06 + 0.05, w] for i, w in enumerate("¡No me gusta!".split())],
                   lp=[-0.3] * 3, texto="¡No me gusta!") for k in range(30)]
    vale("la misma frase 30 veces, más rápido de lo que nadie habla: fuera", M.frases(rapido) == [], len(M.frases(rapido)))
    f = M.frases([trozo(1.5 * k, "¡Que se besen!") for k in range(8)])
    vale("un coro de verdad se queda, sin repetirlo ocho veces", len(f) == 2, len(f))
    vale("reconoce el inglés y no se confunde con el español", M._lengua("and you are the one that I want to be with for my life")
         == "en" and M._lengua("y que la vida les sonría porque el amor es lo que nos une en esta noche") == "es"
         and M._lengua("eh eh eh oh oh la la") in (None,))
    # una voz inventada: sílabas de 5 por segundo; cerca, en una nave (cola de 2,5 s) y lejos, debajo de una canción
    sr, n = M.SR, 12 * M.SR
    t = np.arange(n) / sr
    voces = np.random.default_rng(1)                                    # sílabas desiguales, unas fuertes y otras no
    ritmo = np.cumsum(np.interp(t, np.arange(0, 13, 0.35), voces.uniform(2.6, 6.5, 38))) / sr
    lenta = np.interp(t, np.arange(0, 13, 0.45), voces.uniform(0.0, 1.0, 29)) ** 1.6
    sil = lenta * (0.25 + 0.75 * np.clip(np.sin(2 * np.pi * ritmo), 0, 1))
    voz = sil * sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 22)) * 0.05 + voces.standard_normal(n) * 0.0006
    cola = voces.standard_normal(int(2.5 * sr)) * 10 ** (-3 * np.arange(int(2.5 * sr)) / (2.5 * sr))
    cola = cola / np.sqrt((cola ** 2).sum()) * 4.0
    nave = np.fft.irfft(np.fft.rfft(voz, 2 * n) * np.fft.rfft(np.concatenate(([1.0], cola)), 2 * n))[:n]
    lejos = voz * 0.12 + sum(np.sin(2 * np.pi * h * t) for h in (110, 220, 277, 330, 440, 660)) * 0.03
    for que, x, con in (("cercana", voz, False), ("en una nave", nave, True), ("lejana, bajo la canción", lejos, True)):
        s = M.con_eco(x.astype(np.float32), [{"ini": 1.0, "fin": 11.0}])[0]
        vale("voz %s: %s eco" % (que, "con" if con else "sin"), bool(s.get("eco")) == con, s)


ESCRITOR = '''import json, os, sys
q = "cohere" if "--cohere" in sys.argv else "nemotron" if "--nemotron" in sys.argv else "whisper"
modo = os.environ.get("PRUEBA_" + q.upper(), "bien")
if modo == "no arranca": print(json.dumps({"listo": 0})); sys.exit(0)
print(json.dumps({"listo": 1}), flush=True)
for l in sys.stdin:
    p = json.loads(l)
    if p.get("fin"): break
    if p.get("voces"):
        if modo == "se cae": sys.exit(3)
        print(json.dumps({"turnos": [[0, 9, "0"], [9, 12, "1"], [12, 30, "0"]]} if modo == "bien" else {"error": "x"}), flush=True); continue
    print(json.dumps({"segmentos": [{"ini": 1, "fin": 2, "texto": q, "lp": -0.1, "palabras": [[1, 2, q]]}], "idioma": "es",
                      **({"motor": q} if q == "cohere" else {})}), flush=True)
'''


def quien_():
    print("QUIÉN ESCRIBE Y QUIÉN HABLA, por el programa")
    import hablantes as H
    import oido
    import rendimiento
    import vision_ia
    import voz_local as L
    # la canción del baile (música al 0,85, el oído no oye hablar), el animador encima de ella y la misa: lo que oyó de verdad
    oyo = {"paso": 4.0, "ventana": 8.0, "habla": [0.02] * 6 + [0.45, 0.52, 0.55] + [0.47] * 4,
            "musica": [0.86] * 6 + [0.6, 0.5, 0.4] + [0.01] * 4}
    frases = [{"ini": 4.0, "fin": 9.0, "texto": "canta"}, {"ini": 29.0, "fin": 33.0, "texto": "el animador"},
              {"ini": 42.0, "fin": 50.0, "texto": "la misa"}]
    vale("la letra de la canción no se escribe; el animador y la misa sí", [s["texto"] for s in L.sin_cantar(frases, oyo)] ==
         ["el animador", "la misa"], L.sin_cantar(frases, oyo))
    vale("alguien que habla encima de música muy fuerte se queda; el que canta con la gente, no",
         [s["texto"] for s in L.sin_cantar([{"ini": 0, "fin": 8, "texto": "brinda"}], dict(oyo, habla=[0.56] * 3, musica=[0.83] * 3))]
         == ["brinda"] and L.sin_cantar([{"ini": 0, "fin": 8}], dict(oyo, habla=[0.45] * 3, musica=[0.9] * 3)) == [])
    vale("sin oído no se quita nada", L.sin_cantar(frases, None) == frases)
    falso = archivo(os.path.join(CASA, "escritor.py"), ESCRITOR)
    guarda = (rutas.codigo, ia_propia.python_torch, ia_propia.python_voz, ia_propia.modelo, ia_propia.conoce,
              ia_propia.variante, vision_ia.memoria_video, rendimiento.liviano, oido.python_earshot)
    libres, sabe = [12.0], [True]
    rutas.codigo = lambda n: falso if n.startswith("motor_") else guarda[0](n)
    ia_propia.python_torch = ia_propia.python_voz = lambda: sys.executable
    ia_propia.modelo = lambda n: CASA
    ia_propia.conoce = lambda py, f: sabe[0]
    ia_propia.variante = lambda: "win-cuda"
    vision_ia.memoria_video = lambda *a: (16.0 - libres[0], 16.0)
    rendimiento.liviano = lambda: False
    oido.python_earshot = lambda: sys.executable
    os.environ["TRAILER_MEJORA_2579"] = "0"

    def quien(**env):
        os.environ.update(env)
        L.apagar(ya=True)
        L._m["probado"] = 0.0
        c = L.crudo("x.mov", voces=False)
        return c and c["segmentos"][0]["texto"]
    try:
        vale("con sitio, escribe Cohere", quien() == "cohere")
        libres[0] = 5.5
        vale("sin sitio para ella, Whisper", quien() == "whisper")
        libres[0] = 12.0
        vale("si no arranca, Whisper en la misma llamada", quien(PRUEBA_COHERE="no arranca") == "whisper")
        os.environ["PRUEBA_COHERE"] = "bien"
        sabe[0] = False
        vale("con un motor de IA viejo que no la conoce, Whisper", quien() == "whisper")
        sabe[0] = True
        oido.python_earshot = lambda: None
        vale("sin el oído, que sabe qué está cantado, Whisper", quien() == "whisper")
        oido.python_earshot = lambda: sys.executable
        vale("apagada (TRAILER_MEJORA_3053=0), Whisper", quien(TRAILER_MEJORA_3053="0") == "whisper")
        os.environ["TRAILER_MEJORA_3053"] = "1"
        canta = dict(oyo, habla=[0.02] * 3, musica=[0.9] * 3)
        L.apagar(ya=True)
        L._m["probado"] = 0.0
        vale("por el programa: a Cohere se le quita lo cantado", L.crudo("x.mov", voces=False, oido=canta)["segmentos"] == [])
        os.environ["PRUEBA_COHERE"] = "no arranca"
        L.apagar(ya=True)
        L._m["probado"] = 0.0
        vale("y a Whisper, que ya se la salta, no se le toca", len(L.crudo("x.mov", voces=False, oido=canta)["segmentos"]) == 1)
        os.environ["PRUEBA_COHERE"] = "bien"
        L.SOLO_CPU = True
        vale("en un equipo que solo tiene procesador, Whisper", quien() == "whisper")
        L.SOLO_CPU = False
        L.apagar(ya=True)
        segs = [{"ini": 1, "fin": 5}, {"ini": 9.5, "fin": 11}, {"ini": 13, "fin": 20}, {"ini": 31, "fin": 32}]
        au = np.zeros(30 * 16000, np.float32)
        antes = len(os.listdir(tempfile.gettempdir()))
        vale("cada frase, de quien habla encima", H._con_nemotron(au, segs) == ["1", "2", "1", "1"])
        vale("sin dejar su sonido temporal", not [f for f in os.listdir(tempfile.gettempdir()) if f.startswith("trailer_quien_")], antes)
        vivo = H._n["proc"]
        L.apagar()
        vivo.wait(5)
        vale("al acabar de escuchar, también suelta la tarjeta", H._n["proc"] is None and vivo.poll() is not None)
        os.environ["PRUEBA_NEMOTRON"] = "se cae"
        H.apagar()
        t0 = time.time()
        vale("si se cae, None (sigue la IA de antes) y pronto", H._con_nemotron(au, segs) is None and time.time() - t0 < 20)
        os.environ["PRUEBA_NEMOTRON"] = "bien"
        vale("y no se insiste con cada toma", H._con_nemotron(au, segs) is None)
        H._n["malo"] = 0.0
        vale("pasado un rato, vuelve", H._con_nemotron(au, segs) == ["1", "2", "1", "1"])
        os.environ["TRAILER_MEJORA_3054"] = "0"
        vale("apagada, None", H._con_nemotron(au, segs) is None)
        os.environ["TRAILER_MEJORA_3054"] = "1"
    finally:
        L.apagar(ya=True)
        H.apagar()
        (rutas.codigo, ia_propia.python_torch, ia_propia.python_voz, ia_propia.modelo, ia_propia.conoce, ia_propia.variante,
         vision_ia.memoria_video, rendimiento.liviano, oido.python_earshot) = guarda


def discursos_():
    print("LOS DISCURSOS (escenas_ia)")
    import escenas_ia as E
    import voz_local as L

    def dice(*trozos):
        """[(ini, fin, voz, texto)] -> los pasajes que salen."""
        seg, voces = [], []
        for a, b, v, x in trozos:
            w = x.split()
            p = (b - a) / len(w)
            seg.append({"ini": a, "fin": b, "texto": x, "palabras": [[a + k * p, a + (k + 1) * p, y] for k, y in enumerate(w)]})
            voces.append(v)
        return E.pasajes_de(L.a_resolve({"segmentos": seg, "voces": voces}, 30.0), 0.0, 30.0, 300.0)
    largo = "Hoy es un día muy grande para toda nuestra familia porque nuestra hija empieza una vida nueva con un hombre bueno."
    papa = [(0.0, 8.3, "1", "Quiero agradecerles a todos por este acompañamiento que nos han dado en este paso tan importante."),
            (19.9, 21.5, "1", "No tengo palabras."), (26.4, 27.2, "1", "Perdón, familia."),
            (30.0, 52.0, "1", largo + " Le pido a Dios que los cuide siempre y que nunca les falte el pan ni la paciencia en su casa.")]
    r = dice(*papa)
    vale("el papá calla 11 s, emocionado, y sigue: un solo discurso, entero", len(r) == 1 and r[0]["ini"] < 0.1 and r[0]["fin"] > 51
         and any("No tengo palabras" in o[3] for o in r[0]["oraciones"]), [(p["ini"], p["fin"]) for p in r])
    r = dice(papa[0], (20.0, 33.0, "2", largo))
    vale("si quien sigue es otra persona, son dos", len(r) == 2, [(p["ini"], p["fin"]) for p in r])
    r = dice((0.0, 6.0, "1", "Señoras y señores, les pedimos que pasen a sus mesas porque vamos a empezar la cena."),
             (17.0, 23.0, "1", "Atención, familia, que ya vienen los novios y queremos ese aplauso fuerte de toda la sala."))
    vale("el animador que calla mucho entre aviso y aviso, por separado", len(r) == 2, [(p["ini"], p["fin"]) for p in r])
    os.environ["TRAILER_MEJORA_3054"] = "0"
    vale("con la mejora 3054 apagada, como antes: se parte en las pausas", len(dice(*papa)) == 2, len(dice(*papa)))
    os.environ["TRAILER_MEJORA_3054"] = "1"
    vale("«¡Salud!» brinda; «en salud perfecta» y «mucha salud» desean", E.tipo_de("¡Salud!") == "BRINDIS" and
         E.tipo_de("que brille siempre en salud perfecta") != "BRINDIS" and E.tipo_de("que tengan mucha salud") != "BRINDIS"
         and E.tipo_de("en la salud y en la enfermedad") == "VOTOS")
    vale("los anillos y las arras son votos; un aplauso, no", E.tipo_de("recibe este anillo como símbolo de mi amor") == "VOTOS"
         and E.tipo_de("Recibe estas arras") == "VOTOS" and E.tipo_de("reciban un fuerte aplauso") is None)


MOTOR = '''import sys, numpy as np, torch
sys.path.insert(0, sys.argv[1])
import motor_isolator as M
torch.manual_seed(5)
b, t, c, n = 3, 150, 12, 16
u, paso, z = torch.randn(b, t, c), torch.rand(b, t, c) * 0.2 + 1e-3, torch.randn(b, t, c)
a, B, C, d = -torch.rand(c, n) * 8, torch.randn(b, t, n), torch.randn(b, t, n), torch.randn(c)
h, ys = torch.zeros(b, c, n), []
for k in range(t):
    h = torch.exp(paso[:, k, :, None] * a) * h + paso[:, k, :, None] * B[:, k, None, :] * u[:, k, :, None]
    ys.append((h * C[:, k, None, :]).sum(-1) + d * u[:, k])
libro = torch.stack(ys, 1) * torch.nn.functional.silu(z)
with torch.inference_mode():
    mio = M.recorrer(u, paso, a, B, C, d, z)
print("%.1e" % float((mio - libro).abs().max() / libro.abs().max()))
import voz_archivo
g = voz_archivo.lugar({"ini": 10.0, "deja": [[14.0, 16.0]], "deja_db": -2.0, "resto_db": -14.0}, 10 * M.SR, -18.0)
db = 20 * np.log10(g); s = lambda x: int((x - 10.0) * M.SR)
print("%.2f %.2f %.2f %.5f" % (db[s(12)], db[s(15)], db[s(18)], np.abs(np.diff(g)).max()))
print(len(M._bandas()), M._bandas()[0], M._bandas()[-1][1])
import motor_sineco as Q
torch.manual_seed(1)
m, a = Q.SinEco(1).eval(), np.sin(np.arange(int(5.3 * M.SR)) * 0.05).astype(np.float32) * 0.1
y = Q.quitar(m, a, "cpu")
z = Q._cambia_hz(Q._cambia_hz(a, M.SR, Q.HZ), Q.HZ, M.SR)
print(len(y) == len(a), y.dtype, bool(np.isfinite(y).all()), "%.1e" % np.abs(z[:len(a)] - a[:len(z)])[4000:-4000].max())
'''


def motor_():
    print("EL MOTOR DE VERDAD, sin modelo (Python del motor de IA)")
    py = ia_propia.python_torch()
    if not py:
        print("  (este equipo no tiene el motor de IA: no se prueba)")
        return
    r = subprocess.run([py, "-c", MOTOR, os.path.join(RAIZ, "analisis")], capture_output=True, text=True, timeout=300,
                       env=dict(os.environ, CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="4"))
    s = r.stdout.splitlines()
    if len(s) < 3:
        vale("arranca", False, r.stderr[-400:])
        return
    vale("el recorrido de Mamba da lo mismo que la cuenta de libro", float(s[0]) < 1e-5, s[0])
    bajo, alto, fin, salto = map(float, s[1].split())
    vale("el lugar baja 14 dB, vuelve a -2 en los aplausos y vuelve a bajar", abs(bajo + 14) < 0.1 and abs(alto + 2) < 0.1
         and abs(fin + 14) < 0.1, s[1])
    vale("sin saltos (nada cambia de golpe)", salto < 1e-3, salto)
    vale("46 bandas que cubren todas las frecuencias", s[2] == "46 (0, 4) 1025", s[2])
    vale("el quita-eco devuelve la voz igual de larga y entera, y cambiar de 48 a 24 kHz y volver no la toca", len(s) > 3 and
         s[3].startswith("True float32 True") and float(s[3].split()[-1]) < 1e-3, s[3:] or r.stderr[-400:])


def pausas_():
    """(27-dic, mejora 3180) En vivo, una pausa larga no se queda muda: vuelve el lugar, despacio y por debajo de quien habla."""
    import voz_archivo as A
    print("Las pausas de un discurso:")
    sr, rng = 48000, np.random.default_rng(4)
    s = np.arange(30 * sr) / float(sr)
    voz = (0.12 * np.sin(2 * np.pi * 190 * s) * (np.sin(2 * np.pi * 3.0 * s) > -0.6) * ((s < 10) | (s > 18)) * ~((s > 5) & (s < 6))).astype(np.float32)
    lado = rng.standard_normal((2, len(s))).astype(np.float32)
    nivel = lambda y, a, b: 20 * float(np.log10(np.sqrt((y[:, int(a * sr):int(b * sr)] ** 2).mean()) + 1e-9))

    def sale(lugar_db, pausas=True):
        return A.limpio({"ini": 50.0, "resto_db": -14.0, "deja": [], "pausas": pausas}, voz + lado * 10 ** (lugar_db / 20.0), voz, -14.0)
    y, z = sale(-44.0), sale(-44.0, False)
    vale("en la pausa larga vuelve el lugar", nivel(y, 13, 15) - nivel(z, 13, 15) > 9.0, "%.1f y %.1f" % (nivel(y, 13, 15), nivel(z, 13, 15)))
    vale("mientras habla, y en una pausa corta, sigue igual de bajo", np.abs(y[:, :10 * sr] - z[:, :10 * sr]).max() < 1e-4 and np.abs(y[:, 18 * sr:] - z[:, 18 * sr:]).max() < 1e-4)
    vale("siempre por debajo de quien habla", A.habla_db(y[:, 19 * sr:], sr) - nivel(sale(-26.0), 13, 15) > 12.0)
    pasos = np.diff([nivel(y, k / 10.0, k / 10.0 + 0.1) for k in range(106, 176)])
    vale("y vuelve poco a poco", np.abs(pasos).max() < 4.0, "%.1f" % np.abs(pasos).max())
    vale("un golpe suelto no parte la pausa", len(A.pausas(voz[None] + 0.1 * ((s > 14) & (s < 14.06)).astype(np.float32))) == 1)


def parejas_():
    """(26-dic, mejoras 3110, 3111, 3112 y 3113) En la misma toma, uno pegado al micrófono y otro no; lo de en vivo con su música; el volumen final."""
    import subprocess
    import types
    import numpy as np
    import masterizar
    import mezcla
    import voz_archivo as A
    import voz_limpia as V
    print("Todos a la misma altura:")
    sr = 48000
    t = np.arange(30 * sr) / float(sr)
    habla = np.random.default_rng(3).normal(0, 1, len(t)) * np.clip(np.sin(2 * np.pi * 4.0 * t), 0, 1) ** 2 * (np.sin(2 * np.pi * t / 5.0) > -0.8)
    nivel = lambda x: A.habla_db(x[None].astype(np.float32), sr)
    lejos = np.where(t < 14.0, 0.03, 0.15)                   # 14 dB entre uno y otro, como los votos y el sacerdote
    v = (habla * lejos).astype(np.float32)
    y = v * A.pareja(v[None], sr)
    antes, luego = nivel(v[16 * sr:]) - nivel(v[:12 * sr]), nivel(y[16 * sr:]) - nivel(y[:12 * sr])
    vale("el que habla lejos sube hasta donde está el otro", antes > 13.0 and abs(luego) < 4.0, "%.1f y ahora %.1f dB" % (antes, luego))
    vale("al que se oía bien no se le toca", abs(nivel(y[18 * sr:]) - nivel(v[18 * sr:])) < 1.0)
    vale("una sola persona, con sus acentos, se queda como está", A.pareja((habla * np.where(t % 6 < 3, 0.1, 0.12))[None].astype(np.float32), sr) is None)
    mudo = v.copy()
    mudo[14 * sr:20 * sr] *= 0.002
    g = A.pareja(mudo[None], sr)
    vale("en un silencio largo no sube el fondo de golpe", np.abs(np.diff(20 * np.log10(g[::sr // 10]))).max() < 2.5)
    clip = lambda aislado: types.SimpleNamespace(GetVoiceIsolationState=lambda: {"isEnabled": aislado})
    vale("lo de en vivo va 3 dB sobre la música; lo que DaVinci aísla, como siempre", mezcla.VIVO - dict(mezcla.OBJETIVOS)["MUSICA"] == 3.0 and
         mezcla._tal_cual(clip(False)) and not mezcla._tal_cual(clip(True)))
    f = os.path.join(CASA, "volumen_final.mp4")               # 20 s de música sola y 20 de algo más fuerte con golpes hasta el tope
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=40", "-f", "lavfi", "-i",
                    "aevalsrc='(random(0)-0.5)*if(lt(t,20),0.12,0.30)+if(gt(t,20),0.42*lt(mod(t,1),0.01)*sin(2*PI*900*t),0)':s=48000:d=40",
                    "-shortest", "-c:v", "libx264", "-c:a", "pcm_s16le" if f.endswith("mov") else "aac", "-b:a", "320k", f], check=True, capture_output=True)

    def suena(a, b):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", str(a), "-t", str(b - a), "-i", f, "-vn", "-af", "ebur128", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
    dif = suena(24, 38) - suena(2, 16)
    ok = masterizar.masterizar(f, lambda *a: None)
    vale("el volumen final no cambia lo que hay entre una parte y otra", ok is not False and abs(suena(24, 38) - suena(2, 16) - dif) < 1.0,
         "%.1f y ahora %.1f dB" % (dif, suena(24, 38) - suena(2, 16)))
    est = {"carpetas": [os.path.join(CASA, "boda")], "voz": {"3min": True, "15min": True}}
    vale("sin quien limpie la voz no se cuenta su tiempo", V.segundos({"15min": 900.0}, est) == 0.0)


def voz_inventada(tono, s=14.0, semilla=1, sr=48000):
    """(muestras,) Alguien que habla, sin grabar a nadie: sílabas con el espectro del habla natural, eses y una pausa cada 2,6 s."""
    import voz_timbre as T
    az, n = np.random.default_rng(semilla), int(s * sr)
    t, silabas = np.arange(n) / float(sr), int(s / 0.2) + 2
    hz = tono * (1.0 + 0.10 * np.sin(2 * np.pi * 0.35 * t) + 0.03 * np.sin(2 * np.pi * 1.9 * t))
    fase, centros = 2 * np.pi * np.cumsum(hz) / sr, np.arange(silabas) * 0.2
    natural, y = (T.HOMBRE if tono < 160 else T.MUJER) - 10 * np.log10(T.HZ), np.zeros(n)
    for h in range(1, int(9000 / tono)):
        vocal = az.normal(0.0, 3.0, silabas)                 # cada sílaba, con su vocal
        y += np.sin(h * fase + az.uniform(0, 6.28)) * 10 ** ((np.interp(np.log2(h * tono), np.log2(T.HZ), natural) + np.interp(t, centros, vocal)) / 20.0)
    y *= np.interp(t, centros, 10 ** (az.uniform(-7.0, 2.0, silabas) / 20.0)) * (0.25 + 0.75 * np.sin(np.pi * t / 0.2) ** 2)
    y /= np.sqrt((y ** 2).mean())
    siseo = np.fft.irfft(np.fft.rfft(az.normal(0, 1, n)) * ((np.fft.rfftfreq(n, 1.0 / sr) > 5000) & (np.fft.rfftfreq(n, 1.0 / sr) < 9500)), n)
    ese = np.clip(np.sin(2 * np.pi * t / 0.8) * 6.0 - 5.0, 0, 1)
    calla = np.clip((np.abs((t % 2.6) - 2.3) - 0.22) * 40.0, 0, 1)
    return (y * (1 - ese) + siseo / np.sqrt((siseo ** 2).mean()) * 0.22 * ese) * calla * 0.07


def _con_filtro(x, puntos, sr=48000):
    f = np.maximum(np.fft.rfftfreq(len(x), 1.0 / sr), 1.0)
    return np.fft.irfft(np.fft.rfft(x) * 10 ** (np.interp(np.log2(f), np.log2([a for a, _ in puntos]), [b for _, b in puntos]) / 20.0), len(x))


APAGADA = ((60, 3), (900, 3), (2500, -4), (5000, -14), (12000, -20))
CHILLONA = ((60, -12), (250, -8), (900, 0), (2800, 9), (4500, 9), (7000, 4))


def timbre_():
    """(27-dic, mejoras 3140 y 3141) El timbre de la voz ya limpia (voz_timbre.py): sin modelos y con voces inventadas."""
    import mezcla
    import voz_archivo as A
    import voz_timbre as T
    print("EL TIMBRE DE LA VOZ")
    sr, az = 48000, np.random.default_rng(5)
    dos = lambda v: np.stack([v, v]).astype(np.float32)
    lugar = az.normal(0, 1, (2, 14 * sr)) * 0.0011
    db = lambda q: 10 * np.log10((np.asarray(q, np.float64) ** 2).mean() + 1e-15)

    def claro(x, a=0.0, b=99.0):
        p = np.abs(np.fft.rfft(np.asarray(x[0, int(a * sr):int(b * sr)], np.float64))) ** 2
        f = np.fft.rfftfreq(min(x.shape[1], int(b * sr)) - int(a * sr), 1.0 / sr)
        return 10 * np.log10(p[(f > 2200) & (f < 9000)].sum() / p[(f > 90) & (f < 900)].sum())
    el, ella = voz_inventada(118.0), voz_inventada(212.0, semilla=2)
    for quien, v in (("un hombre", el), ("una mujer", ella)):
        bien = dos(v) + lugar.astype(np.float32)
        y, q = T.arreglar(bien)
        lo = np.abs(q["personas"][0]["curva"][2:21])
        vale("%s que ya suena bien casi no se toca" % quien, len(q["personas"]) == 1 and lo.max() <= 3.0 and lo.mean() < 0.8, q["personas"])
        mal, chilla = dos(_con_filtro(v, APAGADA)) + lugar.astype(np.float32), dos(_con_filtro(v, CHILLONA)) + lugar.astype(np.float32)
        (ya, _), (yc, _) = T.arreglar(mal), T.arreglar(chilla)
        c = [round(claro(z), 1) for z in (bien, mal, ya, chilla, yc)]
        vale("%s con la voz apagada se aclara, y con la voz chillona gana cuerpo, sin pasarse" % quien,
             c[2] - c[1] > 2.5 and c[2] < c[0] + 3.0 and c[3] - c[4] > 4.0 and c[4] > c[0] - 3.0, c)
        pausa = slice(int(2.22 * sr), int(2.38 * sr))
        vale("lo que suena entre palabras no sube", all(db(b[:, pausa]) - db(a[:, pausa]) < 1.0 for a, b in ((bien, y), (mal, ya), (chilla, yc))),
             [round(db(b[:, pausa]) - db(a[:, pausa]), 1) for a, b in ((bien, y), (mal, ya), (chilla, yc))])
    # el volumen, con la misma regla con que lo mide mezcla.py
    lufs = []
    for i, z in enumerate((mal, ya)):
        A.guardar("ffmpeg", os.path.join(CASA, "timbre_%d.wav" % i), z)
        lufs.append(mezcla.medir_lufs(os.path.join(CASA, "timbre_%d.wav" % i), 0.0, 14.0))
    vale("sale al mismo volumen y sin picos más altos", abs(lufs[0] - lufs[1]) <= 0.3 and np.abs(ya).max() <= np.abs(mal).max() + 1e-6, lufs)
    junta = np.fft.irfft(np.fft.rfft(mal[0], 2 ** 20).conj() * np.fft.rfft(ya[0], 2 ** 20))
    vale("dura lo mismo y no se mueve ni una muestra (la boca y la voz, juntas)", mal.shape == ya.shape and int(junta.argmax()) == 0, int(junta.argmax()))
    bajita = mal * np.float32(10 ** (-30 / 20.0))
    vale("una voz muy bajita da lo mismo, 30 dB más abajo", np.abs(T.arreglar(bajita)[0] * 10 ** (30 / 20.0) - ya).max() < 2e-3)
    # lo que queda del eco al final de cada frase, 14 dB por debajo: que acercar las sílabas no lo traiga de vuelta
    cola = az.normal(0, 1, sr) * np.exp(-np.arange(sr) / (0.09 * sr))
    seca = _con_filtro(el, APAGADA)
    eco = np.fft.irfft(np.fft.rfft(seca, 2 ** 20) * np.fft.rfft(cola, 2 ** 20))[:len(el)]
    x = dos(seca + eco * 10 ** ((db(seca) - db(eco) - 14.0) / 20.0))
    oye = lambda z: 10 * np.log10(np.concatenate([T._energia(T._pasa(z, T._peso_k()), 480)[int((2.6 * i + 2.22) * 100):int((2.6 * i + 2.36) * 100)] for i in range(5)]).mean())
    antes, luego = oye(x), oye(T.arreglar(x)[0])
    vale("el eco del final de cada frase no vuelve", luego - antes < 1.0, (round(antes, 1), round(luego, 1)))
    # dos personas en la misma toma: él lejos (apagado), ella chillona
    junto = dos(np.concatenate([_con_filtro(el, APAGADA)[:13 * sr], _con_filtro(ella, CHILLONA)[:13 * sr]])) + np.tile(lugar, 2)[:, :26 * sr].astype(np.float32)
    y, q = T.arreglar(junto)
    c = [round(claro(z, a, b), 1) for z in (junto, y) for a, b in ((0, 13), (13, 26))]
    vale("dos personas en la misma toma: a cada una, lo suyo", len(q["personas"]) == 2 and [p["hz"] < 150 for p in q["personas"]] == [True, False] and
         c[2] - c[0] > 2.5 and c[1] - c[3] > 3.0, (c, q["personas"]))
    # los aplausos que se dejaron
    zona, x = slice(5 * sr, 8 * sr), dos(_con_filtro(el, APAGADA)) + lugar.astype(np.float32)
    x[:, zona] += (az.normal(0, 1, (2, 3 * sr)) * 0.09).astype(np.float32)
    y, _ = T.arreglar(x, [[5.0, 8.0]])
    vale("donde la gente aplaude no se toca nada", np.array_equal(x[:, zona], y[:, zona]) and np.abs(x - y).max() > 0.01)
    # las eses
    fuerte = lambda v: 10 * np.log10(np.percentile(A._cuadros(dos(np.fft.irfft(np.fft.rfft(v) * (np.fft.rfftfreq(len(v), 1.0 / sr) > 5000), len(v))), sr), 96))
    siseosa = el + 1.6 * np.fft.irfft(np.fft.rfft(el) * (np.fft.rfftfreq(len(el), 1.0 / sr) > 5000), len(el))
    antes, luego = fuerte(siseosa), fuerte(T.arreglar(dos(siseosa))[0][0])
    vale("las eses que pinchan bajan", antes - luego > 2.0, (round(antes, 1), round(luego, 1)))
    # el clic de una cámara de fotos, más fuerte que la voz: 3 ms de golpe seco. Frena el volumen de limpio (un pico a -3 dB)
    golpe = az.normal(0, 1, 144) * np.exp(-np.arange(144) / 40.0)
    x = dos(el * 0.25) + (lugar * 0.25).astype(np.float32)
    for s in (3.31, 3.41, 9.05):
        x[:, int(s * sr):int(s * sr) + 144] += (golpe / np.abs(golpe).max() * 0.7).astype(np.float32)
    y, q = T.arreglar(x)
    sin, _ = T.arreglar(x, clic=False)
    pico = lambda z, a, b: float(np.abs(z[:, int(a * sr):int(b * sr)]).max())
    vale("el clic de la cámara de fotos se va", q["clics"] == 3 and pico(x, 3.3, 3.42) > 4 * pico(x, 3.5, 8.5) and
         pico(y, 3.3, 3.42) < 1.1 * pico(y, 3.5, 8.5), (q["clics"], [round(pico(z, a, b), 2) for z in (x, y) for a, b in ((3.3, 3.42), (3.5, 8.5))]))
    vale("y la voz que él frenaba llega a su volumen (3141); con el clic, se queda donde estaba", A.habla_db(y) > A.VOZ_DB - 1.5 and
         abs(A.habla_db(sin) - A.habla_db(x)) < 1.5, [round(A.habla_db(z), 1) for z in (x, sin, y)])
    vale("sin clic, ninguno (ni una T ni una ese)", all(T.arreglar(dos(v))[1]["clics"] == 0 for v in (el, ella)))
    ruido = az.normal(0, 0.01, (2, 5 * sr)).astype(np.float32)
    vale("donde nadie habla no se inventa nada", np.array_equal(T.arreglar(np.zeros((2, 5 * sr), np.float32))[0], np.zeros((2, 5 * sr), np.float32))
         and np.abs(np.array(T.arreglar(ruido)[1].get("personas", [{"curva": [0]}])[0]["curva"])).max() < 0.1)
    r = subprocess.run([sys.executable, "-c", "import sys; sys.modules['scipy'] = None; sys.path.insert(0, sys.argv[1]); import numpy as np, voz_timbre as T; "
                        "print(T.arreglar(np.random.default_rng(1).normal(0, 0.01, (2, 96000)).astype('f4'))[0].shape)", os.path.join(RAIZ, "analisis")],
                       capture_output=True, text=True, timeout=120)
    vale("solo pide numpy (en el programa instalado no hay scipy)", "(2, 96000)" in r.stdout, r.stderr[-300:])
    timbre_guardado_(mal)


def timbre_guardado_(voz):
    """Lo que ya limpió la IA no se vuelve a limpiar: solo se le añade el timbre, en un wav aparte."""
    import mezcla
    import voz_archivo as A
    import voz_limpia as V
    base = os.path.join(CASA, "base.wav")
    A.guardar("ffmpeg", base, voz)
    falso = archivo(os.path.join(CASA, "limpiador_wav.py"), "import json, shutil, sys\n"
                    "for t in json.load(open(sys.argv[1], encoding='utf-8'))['tramos']:\n"
                    "    open(%r, 'a').write('x'); shutil.copyfile(%r, t['sale']); print(json.dumps({'sale': t['sale']}))\n" % (base + ".veces", base))
    guarda = rutas.codigo, ia_propia.python_torch, ia_propia.variante
    rutas.codigo = lambda n: falso if n == "motor_isolator.py" else guarda[0](n)
    ia_propia.python_torch, ia_propia.variante = lambda: sys.executable, lambda: "win-cuda"
    peso = archivo(os.path.join(rutas.DATOS, "ia", "modelos", *V.MOTORES[0][3]), "bien")
    toma, dicho = archivo(os.path.join(CASA, "timbre.mov"), "t" * 80), []
    veces = lambda: os.path.getsize(base + ".veces") if os.path.isfile(base + ".veces") else 0
    k = (toma, 10.0, 20.0)
    try:
        os.environ["TRAILER_MEJORA_3140"] = "0"
        como_hoy = V.limpiar([k], dicho.append)[k]
        with open(como_hoy[0], "rb") as f, open(base, "rb") as g:
            vale("apagada (3140), sale lo que dejó la IA, tal cual", f.read() == g.read() and veces() == 1)
        os.environ["TRAILER_MEJORA_3140"] = "1"
        r = V.limpiar([k], dicho.append)[k]
        vale("encendida, a lo ya limpiado solo se le añade el timbre: la IA no vuelve a trabajar", veces() == 1 and r[0] != como_hoy[0] and
             os.path.isfile(r[0]) and os.path.isfile(como_hoy[0]) and any("timbre de 1" in d for d in dicho), dicho)
        vale("en la misma carpeta y desde el mismo segundo (la mezcla la reconoce)", mezcla.es_voz_limpia(r[0]) and r[1] == como_hoy[1] and
             r[0].split("_")[-2:] == como_hoy[0].split("_")[-2:], (r, como_hoy))
        dicho.clear()
        trozo = (toma, 13.0, 16.0)
        vale("ni ella ni un trozo suyo se rehacen", V.limpiar([k, trozo], dicho.append) == {k: r, trozo: r} and veces() == 1 and not dicho, dicho)
        os.environ["TRAILER_MEJORA_3141"] = "0"
        vale("sin quitar los clics se guarda aparte (3141)", V.limpiar([k], dicho.append)[k][0] not in (r[0], como_hoy[0]) and veces() == 1)
        del os.environ["TRAILER_MEJORA_3141"]
        viva = V.limpiar([k], dicho.append, vivas={k: [[14.0, 16.0]]})[k][0]
        x, y = (np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-"], capture_output=True).stdout, np.float32) for f in (base, viva))
        a, b = int(6.0 * 96000), int(8.0 * 96000)
        vale("en vivo, con sus aplausos intactos en su segundo", "voz_limpia_vivo" in viva and np.abs(x[a:b] - y[a:b]).max() < 1e-5 and
             np.abs(x - y).max() > 0.005, (viva, float(np.abs(x[a:b] - y[a:b]).max())))
        rota = archivo(os.path.join(CASA, "rota.mov"), "r" * 90)
        with open(falso, encoding="utf-8") as f:
            archivo(falso, f.read().replace("shutil.copyfile(%r, t['sale'])" % base, "open(t['sale'], 'w').write('esto no es sonido')"))
        dicho.clear()
        q = V.limpiar([(rota, 1.0, 9.0)], dicho.append)
        vale("si el timbre no se puede, va como la dejó la IA y se dice", len(q) == 1 and any("timbre" in d and "Aviso" in d for d in dicho), dicho)
    finally:
        rutas.codigo, ia_propia.python_torch, ia_propia.variante = guarda
        os.environ.pop("TRAILER_MEJORA_3140", None), os.environ.pop("TRAILER_MEJORA_3141", None)
        os.remove(peso)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cliente_()
    voz_limpia_()
    volumen_()
    parejas_()
    pausas_()
    timbre_()
    escribe_()
    quien_()
    discursos_()
    if "--motor" in sys.argv:
        motor_()
    import shutil
    shutil.rmtree(CASA, ignore_errors=True)              # solo la carpeta temporal que hizo esta prueba
    print("TODO BIEN" if not FALLOS else "FALLAN %d: %s" % (len(FALLOS), "; ".join(FALLOS)))
    sys.exit(1 if FALLOS else 0)

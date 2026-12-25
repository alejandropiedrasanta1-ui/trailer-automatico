# -*- coding: utf-8 -*-
"""
probar_voces.py - (25-dic) Las IA que limpian, escriben y separan voces (mejoras 3051 a 3056), probadas en segundos, sin tarjeta,
sin modelos y sin tocar nada de la persona: con motores DE MENTIRA que hablan las mismas líneas JSON. Comprueba:

  - voz limpia: qué IA se elige y qué pasa si falta; que lo ya limpiado (o un trozo de algo ya limpiado) no se repita; que en
    vivo se guarde aparte y se quede con los aplausos; que un fallo o una IA que no arranca deje la voz para DaVinci;
  - sin DaVinci Studio: que limpie el procesador lo que la tarjeta no limpió (la IA de verdad, que va dentro del programa), la voz
    en su muestra y sin que se note dónde se partió;
  - lo que rodea a la voz: se baja en todo el tramo, y donde la gente aplaude vuelve, sin saltos;
  - quien escribe (Cohere): cada palabra en su cuadro, las frases cortadas en el punto o en el silencio y no en los 35 s, el eco
    de una iglesia y la voz lejana marcados, y la voz cercana no; que si no está, no cabe o no arranca escriba Whisper;
  - la segunda lectura con la voz limpia: solo de lo dudoso, sin tocar la frase de al lado, y solo se queda si no es peor;
  - quién habla (Nemotron): cada frase, de quien más habla encima; y si falla, la IA de antes;
  - los discursos: una pausa de emoción de la misma persona no parte el suyo; otra persona, sí.

    python PROGRAMA/herramientas/probar_voces.py            sale con 1 si algo falla
    python PROGRAMA/herramientas/probar_voces.py --motor    además, con el Python del motor de IA (sin modelos): que el recorrido
                                                            propio de Mamba dé lo mismo que la cuenta de libro, cuadro a cuadro
"""
import json
import os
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
for _n in (3051, 3052, 3053, 3054, 3055, 3056):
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
        sin_davinci_(V, nueva, dicho)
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


def sin_davinci_(V, nueva, dicho):
    """Con TRAILER_EDITOR=propio: lo que la tarjeta no limpió lo limpia el procesador (voz_ligera), con su IA de verdad."""
    import voz_archivo
    import voz_ligera as G
    if not G.disponible():                                   # en prueba: su modelo aún no va dentro del programa
        G.MODELO = os.path.join(RAIZ, "datos", "ia", "modelos", "voz_ligera", "onnx", "dpdfnet8_48khz_hr.onnx")
    if not G.disponible():
        print("  (sin el modelo de la ligera: no se prueba)")
        return
    sr, n = G.SR, 26 * G.SR                                  # 26 s: pasa de un trozo de 20 s
    t = np.arange(n) / sr
    rng = np.random.default_rng(4)
    tono = 120 + 25 * np.interp(t, np.arange(0, 27, 0.5), rng.uniform(-1, 1, 54))
    fase = 2 * np.pi * np.cumsum(tono) / sr
    sil = np.interp(t, np.arange(0, 27, 0.11), rng.uniform(0, 1, 246) ** 2) * (np.sin(2 * np.pi * 0.21 * t) > -0.6)
    forma = [np.interp(k * 120, [0, 500, 1500, 2500, 3500, 6000], [0.5, 1, 0.5, 0.35, 0.1, 0.02]) for k in range(1, 40)]
    voz = (sil * sum(f * np.sin(k * fase) for k, f in enumerate(forma, 1)) * 0.06).astype(np.float32)
    ruido = (rng.standard_normal(n) * 0.02).astype(np.float32)
    toma = os.path.join(CASA, "sin davinci.wav")
    voz_archivo.guardar("ffmpeg", toma, np.stack([voz + ruido, voz + ruido]), sr)
    k, partido = (toma, 2.0, 24.0), G.TROZO
    try:
        archivo(nueva, "sin sitio")
        vale("con DaVinci Studio, la del procesador no se mete", V.limpiar([k], dicho.append) == {})
        os.environ["TRAILER_EDITOR"] = "propio"
        os.environ["TRAILER_MEJORA_3056"] = "0"
        vale("apagada, tampoco", V.limpiar([k], dicho.append) == {} and "suena como se grabó" in dicho[-1], dicho[-1:])
        os.environ["TRAILER_MEJORA_3056"] = "1"
        r = V.limpiar([k], dicho.append)
        vale("sin DaVinci y sin sitio en la tarjeta: limpia el procesador, y se dice", list(r) == [k] and
             any("la limpia el procesador" in d for d in dicho), dicho[-3:])
        if k in r:
            x = voz_archivo.leer("ffmpeg", r[k][0], 0.0, 26.0, sr)
            a, v = x[0, :n][sr:-sr], voz[sr:-sr]
            c = np.fft.irfft(np.fft.rfft(a, 2 * len(a)) * np.conj(np.fft.rfft(v, 2 * len(v))))
            vale("la voz queda en su muestra", r[k][1] == 0.0 and int(np.argmax(c)) == 0, (r[k][1], int(np.argmax(c))))
            calla, solo = sil[sr:-sr] < 1e-6, G.separar(voz + ruido)
            igual = (solo + (voz + ruido - solo) * 10 ** (V.RESTO_DB / 20.0))[sr:-sr]
            sube = float(a @ igual / (igual @ igual))                              # (grabada bajito, sale más fuerte)
            baja = 20 * np.log10(np.sqrt((a[calla] ** 2).mean()) / ruido.std() / sube)
            vale("en los silencios el ruido baja a donde debe (18 dB)", 1.0 <= sube < 16.0 and -19.5 < baja < -15.0 and
                 np.abs(a - sube * igual).max() < 1e-3, "%.1f dB, por %.1f" % (baja, sube))
        entero = G.separar(voz + ruido)
        G.TROZO = 10 ** 9
        dif = entero - G.separar(voz + ruido)
        vale("partida en trozos de 20 s suena igual que seguida", 20 * np.log10(dif.std() / entero.std()) < -30,
             "%.0f dB" % (20 * np.log10(dif.std() / entero.std())))
        antes = os.path.getmtime(r[k][0]) if k in r else 0
        vale("y lo limpiado así tampoco se repite", k in r and V.limpiar([k], dicho.append) == r and
             os.path.getmtime(r[k][0]) == antes)
    finally:
        G.TROZO = partido
        os.environ["TRAILER_EDITOR"] = "studio"
        archivo(nueva, "bien")


def cliente_():
    """Un equipo que se actualiza y no tiene los modelos nuevos: nada cambia, nada espera y nada se baja solo."""
    print("UN CLIENTE SIN LOS MODELOS NUEVOS")
    import mejoras
    import voz_limpia as V
    import voz_local as L
    vale("ninguna de las que limpian está", V.modelo() is None and V.motor() is None and not V.ligera())
    t0 = time.time()
    dicho = []
    vale("la voz va como siempre, sin un solo aviso", V.limpiar([(__file__, 1.0, 9.0)], dicho.append) == {} and not dicho, dicho)
    vale("escribe Whisper", L._cohere() is None and L._sitio_gb() == L.SITIO_GB)
    vale("y sin esperar", time.time() - t0 < 3.0, "%.1f s" % (time.time() - t0))
    var, py = ia_propia.variante, ia_propia.python_torch
    ia_propia.variante, ia_propia.python_torch = (lambda: "win-cuda"), (lambda: sys.executable)
    try:
        nuevos = {"voz_isolator_v15", "nemotron3_diarization", "cohere_transcribe_2"}
        baja = {p["id"] for p, _e, _n in ia_propia.plan()}
        espera = {p["id"] for p in ia_propia.manifiesto()["paquetes"] if p.get("espera")}
        vale("los que están en espera no se bajan solos", not baja & espera and espera <= nuevos, sorted(baja & espera))
    finally:
        ia_propia.variante, ia_propia.python_torch = var, py
    vale("las dos que están en prueba, apagadas de fábrica", not mejoras.TABLA[3055][1] and not mejoras.TABLA[3056][1])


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


    repasa_(M, trozo)


def repasa_(M, trozo):
    """La segunda lectura (mejora 3055): qué se vuelve a leer y cuándo se cree."""
    x = np.random.default_rng(2).standard_normal(100 * M.SR).astype(np.float32) * 0.01

    def frase(ini, texto, lp=-0.1, eco=False):
        f = M.frases([trozo(ini, texto, lp=lp)])[0]
        return dict(f, eco=1) if eco else f
    clara = frase(2.0, "Buenas noches a todos los que nos acompañan hoy.")
    lejos = frase(10.0, "Hermanos, estamos aquí ante el altar de Dios.", lp=-0.2, eco=True)
    duda = frase(14.5, "Para que él garantice la voluntad que traen contra el matrimonio.", lp=-0.4)
    grito = frase(30.0, "¡Vivan los novios!", lp=-0.5)
    segs = [clara, lejos, duda, grito]
    vale("se repasa lo que tiene eco o dudas, junto; lo claro y un grito suelto, no", M.dudosos(segs) == [(1, 2)], M.dudosos(segs))
    larga = [frase(5.0 * k, "una frase con eco de ocho palabras justas.", eco=True) for k in range(30)]
    vale("una homilía entera, por minutos", all(larga[j]["fin"] - larga[i]["ini"] <= M.REPASA_LARGO_S for i, j in M.dudosos(larga))
         and M.dudosos(larga)[0][0] == 0 and M.dudosos(larga)[-1][1] == 29, M.dudosos(larga))
    pedido = []

    def voz(a, b):
        pedido.append((a, b))
        return x[int(a * M.SR):int(b * M.SR)]

    def lee(texto, lp, desde=2.0):
        return lambda v: [trozo(desde, texto, lp=lp)]
    bueno = "Hermanos, estamos aquí ante el altar de Dios. Para que él garantice la voluntad que traen de contraer matrimonio."
    r, n, m = M.repasar(x, segs, voz, lee("compañan hoy. " + bueno, -0.05, desde=2.0 - 0.8), 99)
    vale("lo nuevo entra en su sitio, y lo demás queda igual", (n, m) == (1, 1) and r[0] is clara and r[-1] is grito and
         " ".join(s["texto"] for s in r[1:-1]).endswith("traen de contraer matrimonio.") and
         abs(r[-2]["fin"] - (8.0 + 2.0 + 0.4 * 18 + 0.3)) < 0.9, [(s["ini"], s["texto"]) for s in r])
    vale("se oye 2 s antes y 2 después", len(pedido) == 1 and abs(pedido[0][0] - 8.0) < 0.01, pedido)
    cerca = [frase(6.0, "Esto lo dijo otra persona, muy cerca.", lp=-0.05), dict(lejos)]
    r, _n, _m = M.repasar(x, cerca, voz, lambda v: [trozo(0.2, "muy cerca.", lp=-0.01), trozo(2.0, lejos["texto"], lp=-0.01)], 99)
    vale("lo de la frase de al lado no se repite", [s["texto"] for s in r] == [cerca[0]["texto"], lejos["texto"]],
         [s["texto"] for s in r])
    r, n, m = M.repasar(x, segs, voz, lee(bueno, -0.6), 99)
    vale("con menos seguridad que la primera vez, se queda la primera", (n, m) == (1, 0) and r == segs, m)
    r, n, m = M.repasar(x, segs, voz, lee("Hermanos, estamos aquí.", -0.01), 99)
    vale("si se comió palabras, también", m == 0 and r == segs, m)
    r, n, m = M.repasar(x, segs, voz, lambda v: [], 99)
    vale("y si no oyó nada", m == 0 and r == segs, m)
    r, n, m = M.repasar(x, segs, voz, lee(bueno, -0.05), -1)
    vale("sin tiempo, ni empieza", n == 0 and r == segs, n)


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


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cliente_()
    voz_limpia_()
    volumen_()
    escribe_()
    quien_()
    discursos_()
    if "--motor" in sys.argv:
        motor_()
    import shutil
    shutil.rmtree(CASA, ignore_errors=True)              # solo la carpeta temporal que hizo esta prueba
    print("TODO BIEN" if not FALLOS else "FALLAN %d: %s" % (len(FALLOS), "; ".join(FALLOS)))
    sys.exit(1 if FALLOS else 0)

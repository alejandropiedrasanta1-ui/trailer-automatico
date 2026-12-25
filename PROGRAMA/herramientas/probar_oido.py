# -*- coding: utf-8 -*-
"""
probar_oido.py - (24-dic) El oído y las voces, probados en segundos, sin tarjeta, sin modelos y sin tocar nada de la persona:
con una tarjeta, un oído y un Whisper DE MENTIRA. Comprueba lo que ya se rompió o se midió una vez:

  - cuándo entra el oído en la tarjeta, cuánto espera, cuándo sale y cuándo vuelve (mejora 2940) y cuánta memoria pide
    según la IA grande que esté cargada;
  - que una risa se oiga y un llanto, el silencio de una iglesia o una ventana dudosa no salgan «risas» (2943);
  - que Whisper no cambie de idioma por un segundo de canción, y sí con inglés de verdad (2941); sin frases en bucle (2945);
  - que un discurso largo no se tire por repetir palabras, y un estribillo sí (2944); y que la carta del papá no se pierda
    porque detrás hable el animador (2942);
  - que al Python del motor de IA le llegue USE_HUB_KERNELS=0 (ia_propia): sin eso, transformers 5.27 no carga nada.

    python PROGRAMA/herramientas/probar_oido.py            sale con 1 si algo falla
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
os.environ.setdefault("TRAILER_LIBERAR", "0")
os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")
for _n in (2570, 2571, 2577, 2940, 2941, 2942, 2943, 2944, 2945):      # como de fábrica, diga lo que diga este equipo
    os.environ["TRAILER_MEJORA_%d" % _n] = "1"
import rutas  # noqa: E402

FALLOS = []


def vale(que, bien, dato=""):
    print("  %s %s%s" % ("bien " if bien else "FALLA", que, "" if bien else "  -> %s" % (dato,)), flush=True)
    if not bien:
        FALLOS.append(que)


# ---------------------------------------------------------------- una tarjeta de mentira
class _SinMemoria(RuntimeError):
    pass


def _torch_de_mentira():
    t = types.ModuleType("torch")
    t.cuda = types.SimpleNamespace(
        is_available=lambda: True, set_per_process_memory_fraction=lambda f: None, is_bf16_supported=lambda **k: True,
        get_device_properties=lambda i: types.SimpleNamespace(total_memory=16 * 2 ** 30), empty_cache=lambda: None,
        max_memory_reserved=lambda: 0, OutOfMemoryError=_SinMemoria)
    t.bfloat16, t.float32, t.OutOfMemoryError, t.is_tensor = "bf16", "fp32", _SinMemoria, lambda o: False
    t.nn = types.SimpleNamespace(Identity=object)
    return t


def _ayudante(oido, carpeta):
    f = os.path.join(carpeta, "ayudante.py")
    with open(f, "w", encoding="utf-8") as a:
        a.write(oido.AYUDANTE)
    sp = importlib.util.spec_from_file_location("ayudante_de_prueba", f)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


class _Modelo:
    def __init__(self):
        self.donde, self.tipo = "cpu", "fp32"

    def to(self, *a):
        for x in a:
            if x in ("cpu", "cuda"):
                self.donde = x
            else:
                self.tipo = x
        return self


class _Caja:
    def __init__(self):
        self.model, self.dtype = _Modelo(), "fp32"


def la_tarjeta(ayu):
    print("El oído y la tarjeta:")
    libres, reloj = [], [0.0]
    guardado = (ayu.libre_gb, ayu.decir, time.sleep, time.time)
    ayu.libre_gb = lambda: libres.pop(0) if len(libres) > 1 else libres[0]
    ayu.decir = lambda **k: None
    time.sleep = lambda s: reloj.__setitem__(0, reloj[0] + s)
    time.time = lambda: reloj[0]

    def sitio(hay, **k):
        libres[:], reloj[0] = list(hay), 0.0
        a, b = _Caja(), _Caja()
        return ayu.Sitio(dict({"tarjeta": True, "libre_gb": 2.0, "tope_gb": 1.5, "vuelve": True, "espera_s": 90.0}, **k),
                         ["cpu"], a, b), a
    try:
        s, a = sitio([8.0])
        vale("con sitio de sobra entra, en media precisión y de 16 en 16",
             s.entrar(60) and s.lote == 16 and a.model.m.donde == "cuda" and a.model.m.tipo == "bf16", s.lote)
        s, a = sitio([2.4])
        vale("si va justo, entra de 8 en 8", s.entrar(60) and s.lote == 8, s.lote)
        s, a = sitio([1.0, 1.0, 1.0, 5.0])
        vale("llena: espera y entra en cuanto hay sitio", s.entrar(60) and reloj[0] == 3.0, reloj[0])
        s, a = sitio([1.0])
        r = [s.entrar(200) for _ in range(6)]
        vale("siempre llena: va en el procesador y no espera más de 90 s en total",
             not any(r) and reloj[0] <= 91 and a.model.donde == "cpu", (r, reloj[0]))
        libres[:] = [6.0]
        vale("y al liberarse, vuelve", s.entrar(10), "")
        s, a = sitio([6.0])
        s.entrar(5)
        a.model.gpu = False
        vale("si se queda sin memoria a media toma, sale y vuelve con la mitad de ventanas",
             s.entrar(5) and s.lote == 8 and a.model.gpu, s.lote)
        s, a = sitio([1.0], vuelve=False, espera_s=0.0)
        r = [s.entrar(60)]
        libres[:] = [9.0]
        vale("con la mejora 2940 apagada, como antes: mira una vez", not any(r + [s.entrar(60)]) and reloj[0] == 0, r)
    finally:
        ayu.libre_gb, ayu.decir, time.sleep, time.time = guardado


def lo_que_pide(oido):
    print("Cuánta memoria pide:")
    import vision_ia
    guardado = (vision_ia.url_gemma, vision_ia.memoria_video, vision_ia._pedir_uno)
    vision_ia.url_gemma, vision_ia.memoria_video = lambda: "x", lambda: (13.0, 16.0, [])
    try:
        for que, v, gb in (("sin la IA grande", {}, 2.0), ("con la grande en llama.cpp", {"cargado": True, "motor": "llama.cpp"}, 2.0),
                           ("con la grande en bitsandbytes", {"cargado": True, "filas_max": 12}, 2.0),
                           ("con la E4B, que crece", {"cargado": True, "filas_max": 0}, 4.5)):
            vision_ia._pedir_uno = lambda *a, **k: v
            n = oido._libre_necesario()
            vale("%s: %.1f GB" % (que, gb), n == gb, n)
    finally:
        vision_ia.url_gemma, vision_ia.memoria_video, vision_ia._pedir_uno = guardado


# ---------------------------------------------------------------- la risa, con un oído de mentira
def la_risa(ayu, oido):
    """Cada segundo del sonido de mentira lleva escrito qué es (el valor de sus muestras); los dos modelos lo «oyen»."""
    print("La risa:")
    import numpy as np
    sr, fino, dicho = 48000, oido.FINO, []
    etiquetas = sorted({x for g in oido.GRUPOS.values() for x in g})
    ix = {x: i for i, x in enumerate(etiquetas)}
    risas = [ix[x] for x in oido.GRUPOS["risas"]]
    NADA, RISA, LLANTO, SILENCIO, DUDA = 1000, 2000, 3000, 1, 4000
    # lo que de verdad dieron: la risa H009, el llanto H047 y el silencio H022 de la boda 62. [cuánto sube AST la risa sobre
    # -9; parecido de CLAP a una risa, a un llanto y a lo contrario]
    OYE = {NADA: (0.0, 0.05, 0.10, 0.25), RISA: (5.5, 0.20, 0.15, 0.14), LLANTO: (5.8, 0.07, 0.18, 0.15),
           SILENCIO: (4.0, 0.16, 0.12, 0.10), DUDA: (3.5, 0.10, 0.11, 0.12)}

    def mezcla(x):
        v = np.round(np.abs(np.asarray(x)) * 32768.0).astype(int)
        return {c: float((v == c).mean()) for c in (NADA, RISA, LLANTO, SILENCIO, DUDA)}

    class Ast:
        labels, index = etiquetas, ix
        model, dtype = _Modelo(), "fp32"

        def probs(self, trozos, batch=8):
            P = np.full((len(trozos), len(etiquetas)), 1e-4, np.float32)
            for k, x in enumerate(trozos):
                P[k, risas] = 1 / (1 + np.exp(9.0 - max(OYE[c][0] * q ** 0.5 for c, q in mezcla(x).items())))
            return P

    # direcciones de mentira: 0 risa, 1 llanto, 2 lo contrario, 3 lo demás
    class Clap:
        model, dtype = _Modelo(), "fp32"

        def embed_text(self, frases):
            de = dict.fromkeys(fino["dice"]["risas"], 0)
            de.update(dict.fromkeys(fino["dice"]["llanto"], 1))
            de.update(dict.fromkeys(fino["contra"] + (fino["suma"]["risas"].get("contra") or []), 2))
            return np.stack([np.eye(4, dtype=np.float32)[de.get(f, 3)] for f in frases])

        def embed_audio(self, trozos, batch=8):
            out = []
            for x in trozos:
                v = sum(q * np.array(OYE[c][1:], np.float32) for c, q in mezcla(x).items())
                out.append(np.append(v, (1.0 - float(v @ v)) ** 0.5))
            return np.stack(out).astype(np.float32)

    def segundos(*partes):
        x = np.concatenate([np.full(int(s * sr), c, np.int16) for c, s in partes])
        x[1::2] *= -1
        return x
    casos = {
        "una risa de 2 s en medio de la charla se oye, y en su sitio": (segundos((NADA, 9), (RISA, 2), (NADA, 9)), True),
        "una madre que habla entre sollozos no es risa": (segundos((NADA, 6), (LLANTO, 8), (NADA, 6)), False),
        "el silencio de una iglesia no es risa": (segundos((NADA, 12), (SILENCIO, 3), (NADA, 12)), False),
        "lo dudoso de cerca no es risa": (segundos((NADA, 6), (DUDA, 4), (NADA, 6)), False),
        "una toma de un segundo no se cae": (segundos((RISA, 1),), None)}
    modelos = types.ModuleType("earshot.models")
    modelos.ast, modelos.clap = types.SimpleNamespace(get=lambda: Ast()), types.SimpleNamespace(get=lambda: Clap())
    paquete = types.ModuleType("earshot")
    paquete.models = modelos
    guardado = (ayu.subprocess, ayu.decir, ayu.espectro_rapido, ayu.sin_texto)
    sys.modules.update({"earshot": paquete, "earshot.models": modelos})
    ayu.subprocess = types.SimpleNamespace(DEVNULL=None, run=lambda o, **k: types.SimpleNamespace(
        stdout=casos[o[o.index("-i") + 1]][0].tobytes()))
    ayu.decir, ayu.espectro_rapido, ayu.sin_texto = lambda **k: dicho.append(k), lambda *a: ["cpu"], lambda c: None
    try:
        ayu.escuchar_fino({"grupos": oido.GRUPOS, "ventana": oido.VENTANA_S, "paso": oido.PASO_S, "afinar": list(oido.UMBRAL),
                           "piso": oido.PISO_AFINAR, "tomas": list(casos), "fino": fino, "clap": {"x": "x"}, "ffmpeg": "x"})
    finally:
        ayu.subprocess, ayu.decir, ayu.espectro_rapido, ayu.sin_texto = guardado
        for n in ("earshot", "earshot.models"):
            sys.modules.pop(n, None)
    oyo = {d["ruta"]: d for d in dicho if d.get("clap") is not None}
    malos = [d for d in dicho if d.get("error") or d.get("clap_error")]
    vale("ninguna toma falla", not malos and len(oyo) == len(casos), malos)
    for que, (_x, hay) in casos.items():
        r = (oyo.get(que) or {}).get("clap", {}).get("risas")
        if hay is None:
            vale(que, r is not None, r)
        elif hay:
            vale(que, bool(r) and len(r) == 1 and r[0][0] >= 8.0 and r[0][1] <= 12.5 and r[0][3] == "strong", r)
        else:
            vale(que, r == [], r)


# ---------------------------------------------------------------- Whisper de mentira (en su propio proceso, como el de verdad)
_FALSO = '''
from types import SimpleNamespace as N
CASOS = ["", "nada", "un segundo de cancion", "ingles", "coreano", "espanol", "bucle", "rezo", "cancion y animador"]
def _s(t, lp, ini=0.0, dur=6.0):
    w = t.split(); d = dur / len(w)
    return N(start=ini, end=ini + dur, text=" " + t, avg_logprob=lp, no_speech_prob=0.05, compression_ratio=1.2,
             words=[N(start=ini + i * d, end=ini + (i + 1) * d, word=x, probability=0.9) for i, x in enumerate(w)])
def caso(a): return CASOS[int(round(float(a[500]) * 10))]
class WhisperModel:
    def __init__(self, *a, **k): pass
    def detect_language(self, a, **k):
        r = {"ingles": ("en", 0.99), "coreano": ("ko", 0.91), "un segundo de cancion": ("en", 0.97),
             "cancion y animador": ("en", 0.98)}.get(caso(a), ("es", 0.99))
        return r[0], r[1], [r]
    def transcribe(self, a, language=None, vad_filter=False, **k):
        c, es = caso(a), language == "es"
        o = {"nada": [], "ingles": [_s("Good evening everyone raise your glasses", -0.1 if not es else -0.4)],
             "coreano": [_s("ban ji reum ki seu", -0.8)] if not es else [_s("letra que no se entiende", -0.7)],
             "un segundo de cancion": ([] if es else [_s("What?", -0.3, dur=1.0)]) if vad_filter else
                 [_s("que hoy entrega a su hijo a una nueva etapa", -0.23) if es else _s("who today brings his son to a new", -0.4)],
             "cancion y animador": [_s("I will always love you", -0.2 if not es else -0.5, dur=4.0)] if vad_filter else
                 [_s("que hoy entrega a su hijo a una nueva etapa", -0.23) if es else _s("who today brings his son to a new", -0.4)],
             "bucle": [_s("que Dios bendiga este hogar siempre", -0.2), _s("siempre se han " + "se han " * 7, -0.5, ini=7.0)],
             "rezo": [_s("cordero de Dios que quitas el pecado del mundo ten piedad " * 2, -0.12)]}.get(c)
        return iter(o if o is not None else [_s("gracias por estar aqui con nosotros", -0.2)]), None
'''
_FALSO_VAD = '''
from faster_whisper import caso
class VadOptions:
    def __init__(self, **k): pass
def get_speech_timestamps(a, o=None):
    c = caso(a)
    return [] if c == "nada" else [{"start": 0, "end": 16000 if c == "un segundo de cancion" else len(a)}]
'''


def whisper(carpeta):
    print("Whisper:")
    import numpy as np
    os.makedirs(os.path.join(carpeta, "faster_whisper"))
    for n, t in (("__init__.py", _FALSO), ("vad.py", _FALSO_VAD)):
        with open(os.path.join(carpeta, "faster_whisper", n), "w", encoding="utf-8") as f:
            f.write(t)
    p = subprocess.Popen([sys.executable, rutas.codigo("motor_whisper.py"), "--modelo", "x"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         creationflags=rutas.SIN_VENTANA, env=dict(os.environ, PYTHONPATH=carpeta, PYTHONIOENCODING="utf-8"))
    p.stdout.readline()

    def oye(caso, sin=()):
        f = os.path.join(carpeta, "caso.f32")
        np.full(16000 * 14, caso / 10.0, np.float32).tofile(f)
        p.stdin.write(json.dumps({"ruta": "x", "audio": f, "detectar": True, "habla": [[0, 14]], "sin": list(sin)}) + "\n")
        p.stdin.flush()
        r = json.loads(p.stdout.readline())
        return r.get("idioma"), " / ".join(dict.fromkeys(s["texto"] for s in r.get("segmentos") or [])), r
    try:
        for que, caso, idioma, texto in (
                ("por un segundo de canción en inglés, el animador no sale en inglés", 2, "es", "que hoy entrega a su hijo"),
                ("el inglés de verdad se queda en inglés", 3, "en", "Good evening everyone"),
                ("una canción en otro idioma que no se entiende mejor así, en español", 4, "es", "letra que no"),
                ("una canción en inglés de verdad se queda en inglés", 8, "en", "I will always love you"),
                ("y el animador que habla encima, en español", 8, "en", "que hoy entrega a su hijo"),
                ("una oración que se repite de verdad se queda", 7, "es", "cordero de Dios")):
            i, t, r = oye(caso)
            vale(que, i == idioma and texto in t, r if r.get("error") else (i, t))
        i, t, _r = oye(6)
        vale("una frase en bucle no se escribe", "bendiga este hogar" in t and "se han se han" not in t, t)
        i, t, _r = oye(6, (2945,))
        vale("con la mejora 2945 apagada, como antes", "se han se han" in t, t)
        i, t, _r = oye(2, (2941,))
        vale("con la mejora 2941 apagada, como antes", i == "en", (i, t))
        i, t, r = oye(1)
        vale("sin voz, nada y en español", i == "es" and not t, (i, t))
    finally:
        try:
            p.stdin.write('{"fin": 1}\n')
            p.stdin.flush()
            p.wait(10)
        except (OSError, subprocess.SubprocessError):
            p.kill()


# ---------------------------------------------------------------- los pasajes
def los_pasajes():
    print("Los discursos:")
    import escenas_ia
    frases = ["Hoy damos gracias Señor Jesús por este matrimonio que tú nos permites bendecir Padre Celestial",
              "sabemos que cuando ellos sientan caer Señor Jesús el otro lo ayude a levantarse",
              "te pido Padre Celestial que este hogar sea sagrado y que tu Espíritu Santo se quede con ellos",
              "pues como sus abuelos queremos decirles que los hemos visto crecer desde pequeños con mucho orgullo",
              "y que cada mañana al despertar encuentren una razón nueva para quererse más que el día anterior"]

    def pasajes(textos, veces):
        segs, t = [], 0.0
        for k in range(veces):
            for f in textos:
                d = len(f.split()) / 2.5
                segs.append({"start": "%02d:%02d:%02d:00" % (t // 3600, t // 60 % 60, t % 60),
                             "end": "%02d:%02d:%02d:00" % ((t + d) // 3600, (t + d) // 60 % 60, (t + d) % 60),
                             "text": f if veces < 4 or len(textos) == 1 else "%s %d %s" % (f, k, "abcdefghij"[k % 10] * 4), "words": []})
                t += d
        return escenas_ia.pasajes_de({"segments": segs}, 0.0, 30, t + 1), t
    p, t = pasajes(frases, 2)
    vale("un discurso se queda", len(p) == 1 and p[0]["fin"] - p[0]["ini"] > 0.9 * t, p)
    largo = " ".join(frases).lower().split()
    total = largo + [w for k in range(6) for w in (largo[k * 7:k * 7 + 30] + largo[60 - k * 5:75 - k * 5])]
    todas = len(set(total)) / float(len(total))
    vale("uno largo repite palabras (%.2f) pero no por tramos (%.2f)" % (todas, escenas_ia._variedad(total)),
         todas < 0.45 <= escenas_ia._variedad(total), "")
    p, t = pasajes(["El meneadito, el meneadito, el meneadito, el meneadito"], 8)
    vale("un estribillo no entra", p == [], p)


def dos_voces():
    print("Quién habla:")
    import escenas_ia
    import voz_local
    carta = ["Querida Andrea María quién diría que ya han pasado quince años", "parece que fue ayer cuando te cargaba entre mis brazos",
             "gracias por llenar de alegría la vida de tu familia y de tus abuelos", "que Dios siempre guíe tus pasos e ilumine tu camino",
             "y recuerda que aquí tendrás siempre una familia que te quiere y te apoya"]
    gracias = ["muchas felicidades para ti Andrea de parte de todos nosotros", "que disfruten esta noche especial con su familia y amigos"]

    def seg(texto, t, por=0.4, hueco=None):
        p = [[round(t + k * por + (52.0 if hueco is not None and k >= hueco else 0.0), 2), 0.0, w] for k, w in enumerate(texto.split())]
        for x in p:
            x[1] = round(x[0] + por * 0.9, 2)
        return {"ini": p[0][0], "fin": p[-1][1], "texto": texto, "palabras": p}

    def pasajes(partes):
        segs, voces, t = [], [], 0.0
        for texto, voz, hueco in partes:
            segs.append(seg(texto, t, hueco=hueco))
            voces.append(voz)
            t = segs[-1]["fin"] + 0.2
        return escenas_ia.pasajes_de(voz_local.a_resolve({"segmentos": segs, "voces": voces}, 30), 0.0, 30, t + 1)
    todo = [(x, "1", None) for x in carta] + [(x, "2", None) for x in gracias] + [("esta noche tan especial", "2", 2)]
    p = pasajes(todo)
    vale("la carta del papá se queda entera aunque detrás hable el animador", len(p) >= 1 and p[0]["hablante"] == "1"
         and p[0]["pureza"] == 1.0 and "Querida Andrea" in p[0]["texto"] and "te apoya" in p[0]["texto"] and "nosotros" not in p[0]["texto"], p)
    vale("y lo del animador va aparte, sin la canción de en medio", len(p) == 2 and p[1]["hablante"] == "2"
         and p[1]["fin"] - p[1]["ini"] < 15, [(x["ini"], x["fin"]) for x in p])
    s = voz_local._sin_huecos({"ini": 0.0, "fin": 9.0, "texto": "Tú supiste cuánto sufrí",
                               "palabras": [[0.0, 0.4, "Tú"], [5.0, 5.5, "supiste"], [5.6, 6.0, "cuánto"], [6.1, 6.6, "sufrí"]]})
    vale("una pausa de emoción no corta la frase", len(s) == 1, s)
    p = pasajes([(x, "1", None) for x in carta[:3]] + [("amén así sea", "2", None)] + [(x, "1", None) for x in carta[3:]])
    vale("un «amén» de otro no parte el discurso", len(p) == 1 and "Querida" in p[0]["texto"] and "te apoya" in p[0]["texto"], p)
    os.environ["TRAILER_MEJORA_2942"] = "0"
    vale("con la mejora 2942 apagada, como antes (se perdía)", pasajes(todo) == [], "")
    os.environ["TRAILER_MEJORA_2942"] = "1"


# ---------------------------------------------------------------- el Python del motor de IA
def el_motor(oido, carpeta):
    """(24-dic, VISTO) si al motor le falta el paquete «kernels», transformers 5.27 no carga NINGÚN modelo sin
    USE_HUB_KERNELS=0: lo pone ia_propia al importarse y de ahí lo hereda cada ayudante."""
    print("El Python del motor:")
    codigo = "import os, sys; sys.path.insert(0, sys.argv[1]); import ia_propia; print(os.environ.get('USE_HUB_KERNELS'))"
    for que, puesta, sale in (("ia_propia apaga los kernels del hub", None, "0"),
                              ("y si la persona los puso a mano, manda la suya", "YES", "YES")):
        e = {k: v for k, v in os.environ.items() if k != "USE_HUB_KERNELS"}
        if puesta:
            e["USE_HUB_KERNELS"] = puesta
        r = subprocess.run([sys.executable, "-c", codigo, os.path.dirname(rutas.__file__)], env=e, capture_output=True,
                           text=True, creationflags=rutas.SIN_VENTANA)
        vale(que, r.stdout.strip() == sale, r.stdout.strip() or r.stderr[-200:])
    __import__("ia_propia")
    visto, abrir, datos = [], subprocess.Popen, rutas.DATOS

    def no_abre(_args, **k):
        visto.append((k.get("env") or os.environ).get("USE_HUB_KERNELS"))
        raise OSError("prueba: no se arranca")
    subprocess.Popen, rutas.DATOS = no_abre, carpeta
    try:
        oido._correr_con(sys.executable, {}, lambda m: None, lambda m: None, "prueba")
    finally:
        subprocess.Popen, rutas.DATOS = abrir, datos
    vale("el ayudante del oído, que arma su propio entorno, la hereda", visto == [os.environ["USE_HUB_KERNELS"]], visto)


def main():
    import oido
    carpeta = tempfile.mkdtemp(prefix="trailer_probar_oido_")
    de_verdad = sys.modules.get("torch")
    try:
        sys.modules["torch"] = _torch_de_mentira()
        ayu = _ayudante(oido, carpeta)
        la_tarjeta(ayu)
        lo_que_pide(oido)
        la_risa(ayu, oido)
        whisper(carpeta)
        los_pasajes()
        dos_voces()
        el_motor(oido, carpeta)
    finally:
        sys.modules.pop("torch", None)
        if de_verdad is not None:
            sys.modules["torch"] = de_verdad
        shutil.rmtree(carpeta, ignore_errors=True)
    print("TODO BIEN" if not FALLOS else "FALLAN %d: %s" % (len(FALLOS), "; ".join(FALLOS)))
    return 1 if FALLOS else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

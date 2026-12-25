# -*- coding: utf-8 -*-
"""
probar_motor_ia.py - (25-dic) Los motores de IA de Mac recien armados (flujo «Motores de IA»), usados como los usa el programa: los instala
nucleo/ia_propia.py en una carpeta con espacios y tildes, con sus modelos de verdad, y contestan sobre fotos de boda y voz de verdad.

    python3 PROGRAMA/compilar/mac/probar_motor_ia.py <carpeta de las piezas, con ia-mac-arm64.json> <carpeta de salida>

SOLO en GitHub (baja unos 6 GB). NO publica nada. Lo que la Mac de GitHub no puede decir: la velocidad con la grafica de una Mac de verdad
(la suya es virtual) y la Gemma 4 12B entera (tiene 7 GB de memoria); en su lugar mira una chica con el mismo motor y el mismo puente.
"""
import base64
import json
import os
import pathlib
import queue
import re
import struct
import subprocess
import sys
import threading
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(os.path.dirname(AQUI))
FOTOS = [os.path.join(PROGRAMA, "compilar", "windows", "banner", "peli_%d.jpg" % i) for i in range(1, 8)]
FRASES = ["a bride and groom at their wedding", "a red sports car on a road", "a plate of food on a table", "a computer screen with code"]
DISCURSO = "Hoy celebramos la boda de Ana y José. Que vivan los novios y que sean muy felices para siempre."
CHICA = "https://huggingface.co/ggml-org/SmolVLM-256M-Instruct-GGUF/resolve/main/"
CHICAS = ("SmolVLM-256M-Instruct-Q8_0.gguf", "mmproj-SmolVLM-256M-Instruct-Q8_0.gguf")

# lo que se le pregunta al Python con torch: que trae, si ve la grafica y si CLIP da lo mismo en ella
INFO = r'''
import json, platform, sys, time
import accelerate, numpy, PIL, safetensors, sentencepiece, tokenizers, torch, transformers
r = {"python": platform.python_version(), "torch": torch.__version__, "transformers": transformers.__version__, "numpy": numpy.__version__,
     "metal_en_torch": torch.backends.mps.is_built(), "metal_en_esta_mac": torch.backends.mps.is_available()}
from transformers import CLIPModel, CLIPProcessor
ims = [PIL.Image.open(x).convert("RGB") for x in sys.argv[2:]]
ent = CLIPProcessor.from_pretrained(sys.argv[1])(images=ims, return_tensors="pt")["pixel_values"]
def huellas(disp, tipo):
    m = CLIPModel.from_pretrained(sys.argv[1], dtype=tipo).to(disp).eval()
    with torch.no_grad():
        for _ in range(2):                       # (la primera pasada prepara la grafica)
            t = time.time()
            e = m.get_image_features(pixel_values=ent.to(disp, tipo))
            e = getattr(e, "pooler_output", e).float().cpu()
    return torch.nn.functional.normalize(e, dim=-1), round(time.time() - t, 2)
a, r["clip_procesador_s"] = huellas("cpu", torch.float32)
try:
    b, r["clip_metal_s"] = huellas("mps", torch.float16)
    r["clip_metal_igual"] = round(float((a * b).sum(-1).min()), 4)
except Exception as ex:
    r["clip_metal_error"] = str(ex)[:220]
print(json.dumps(r))
'''


# torchvision, torchaudio y torchcodec con ESTE torch: las piden las IA que siguen a personas, separan voces y miden la profundidad
JUNTAS = r'''
import sys
sys.path.insert(0, sys.argv[1])
import torch, torchaudio, torchvision
from torchvision.transforms.v2 import functional as F
cajas = torch.tensor([[0., 0, 10, 10], [1, 1, 10, 10], [20, 20, 30, 30]])
assert torchvision.ops.nms(cajas, torch.tensor([.9, .8, .7]), .5).tolist() == [0, 2]
assert F.resize(torch.rand(3, 64, 64), [32, 32], antialias=True).shape == (3, 32, 32)
assert torchaudio.functional.resample(torch.rand(1, 16000), 16000, 8000).shape == (1, 8000)
print("torch", torch.__version__, "torchvision", torchvision.__version__, "torchaudio", torchaudio.__version__)
'''


class Prueba:
    def __init__(self, salida):
        self.malas = 0
        self.f = open(os.path.join(salida, "resultado.txt"), "w", encoding="utf-8")

    def di(self, bien, texto, detalle=""):
        self.malas += 0 if bien else 1
        self.nota("%s %s%s" % ("OK    " if bien else "FALLA ", texto, " · " + str(detalle)[:300] if detalle else ""))

    def nota(self, texto):
        print(texto, flush=True)
        self.f.write(texto + "\n")
        self.f.flush()


class Motor:
    """Un motor del programa: lineas JSON por stdin y stdout."""
    def __init__(self, orden, errores):
        self.p = subprocess.Popen(orden, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(errores, "w", encoding="utf-8"), text=True,
                                  encoding="utf-8", bufsize=1, env=dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                                                                       PYTHONIOENCODING="utf-8"))
        self.cola = queue.Queue()
        threading.Thread(target=lambda: [self.cola.put(x) for x in self.p.stdout] and None, daemon=True).start()

    def lee(self, tope):
        try:
            return json.loads(self.cola.get(timeout=tope))
        except (queue.Empty, ValueError):
            return {}

    def pide(self, d, tope=600):
        t = time.time()
        try:
            self.p.stdin.write(json.dumps(d) + "\n")
            self.p.stdin.flush()
        except OSError:
            return {}, 0.0
        return self.lee(tope), time.time() - t

    def fin(self):
        try:
            self.p.stdin.write('{"fin": 1}\n')
            self.p.stdin.flush()
            self.p.wait(timeout=20)
        except Exception:
            self.p.kill()


def cola(ruta, n=300):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read()[-n:].replace("\n", " / ")
    except OSError:
        return ""


def huella(b64):
    d = base64.b64decode(b64)
    return struct.unpack("<%de" % (len(d) // 2), d)


def parecido(a, b):
    return sum(x * y for x, y in zip(a, b)) / ((sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5 or 1.0)


def aciertos(imagenes, frases):
    """En cuantas fotos gana la frase de la boda."""
    t = [huella(x) for x in frases]
    return sum(1 for i in imagenes if max(range(len(t)), key=lambda k: parecido(huella(i), t[k])) == 0)


def desde_macos(carpeta):
    """El macOS mas viejo en el que cargan sus librerias, y cuantas miro: el «minos» de cada Mach-O arm64."""
    peor, cual, n = (0, 0), "", 0
    for c, _, fs in os.walk(carpeta):
        for x in fs:
            ruta = os.path.join(c, x)
            if os.path.islink(ruta):
                continue
            with open(ruta, "rb") as f:
                cab = f.read(4096)
                base = 0
                if cab[:4] == b"\xca\xfe\xba\xbe":
                    k = struct.unpack(">I", cab[4:8])[0]
                    if k > 8:
                        continue                                    # (una clase de Java empieza igual)
                    trozos = [struct.unpack(">5I", cab[8 + 20 * i:28 + 20 * i]) for i in range(k)]
                    base = next((o for cpu, _s, o, _t, _a in trozos if cpu == 0x0100000C), None)
                    if base is None:
                        continue
                    f.seek(base)
                    cab = f.read(4096)
                if cab[:4] != b"\xcf\xfa\xed\xfe":
                    continue
                orden, tam = struct.unpack("<2I", cab[16:24])
                f.seek(base + 32)
                mandos = f.read(tam)
            n += 1
            p = 0
            for _ in range(orden):
                que, largo = struct.unpack("<2I", mandos[p:p + 8])
                v = mandos[p + 12:p + 16] if que == 0x32 else (mandos[p + 8:p + 12] if que == 0x24 else b"")
                if v:
                    v = struct.unpack("<I", v)[0]
                    if (v >> 16, v >> 8 & 255) > peor:
                        peor, cual = (v >> 16, v >> 8 & 255), os.path.relpath(ruta, carpeta)
                p += largo
    return "%d.%d" % peor, cual, n


def voz(texto, quien, carpeta):
    """La frase dicha por una voz de macOS, en 16 kHz float32 (la ruta del archivo sin cabecera)."""
    base = os.path.join(carpeta, "voz_%s_%d" % (re.sub(r"\W", "", quien), len(texto)))
    subprocess.run(["say", "-v", quien, "-o", base + ".aiff", texto], check=True, timeout=120)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEF32@16000", "-c", "1", base + ".aiff", base + ".wav"], check=True, timeout=120)
    with open(base + ".wav", "rb") as f:
        d = f.read()
    i = d.index(b"data")
    with open(base + ".f32", "wb") as f:
        f.write(d[i + 8:i + 8 + struct.unpack("<I", d[i + 4:i + 8])[0]])
    return base + ".f32"


def b64(ruta):
    with open(ruta, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def grande(t, ia_propia, py, salida):
    """llama.cpp con el puente del programa (servidor_llama.py) y una IA chica que ve."""
    raiz = os.path.join(ia_propia.CARPETA, "llama_cpp")
    motor = next((os.path.join(raiz, v, "llama-server") for v in sorted(os.listdir(raiz)) if os.path.isfile(os.path.join(raiz, v, "llama-server"))),
                 None) if os.path.isdir(raiz) else None
    t.di(bool(motor), "llama.cpp: queda en DATOS/ia/llama_cpp/<version>/llama-server")
    if not motor:
        return
    r = subprocess.run([motor, "--version"], capture_output=True, text=True, timeout=120)
    t.di(r.returncode == 0, "llama.cpp: arranca", " ".join((r.stderr + r.stdout).split())[:200])
    r = subprocess.run([motor, "--list-devices"], capture_output=True, text=True, timeout=120)
    t.nota("       graficas que ve: %s" % " ".join(r.stdout.split())[:200])
    carpeta = os.path.join(ia_propia.CARPETA, "gguf", "prueba")
    os.makedirs(carpeta, exist_ok=True)
    for n in CHICAS:
        with urllib.request.urlopen(CHICA + n, timeout=300) as w, open(os.path.join(carpeta, n), "wb") as f:
            for b in iter(lambda: w.read(1 << 20), b""):
                f.write(b)
    for k, (donde, extra) in enumerate((("con Metal, como lo pide el programa", ""), ("sin la grafica", "-ngl 0 --no-mmproj-offload"))):
        puerto = 11470 + 50 * k
        log = os.path.join(salida, "llama_%d.log" % k)
        p = subprocess.Popen([py, os.path.join(PROGRAMA, "analisis", "servidor_llama.py"), "--puerto", str(puerto), "--motor", motor, "--modelo",
                              os.path.join(carpeta, CHICAS[0]), "--mmproj", os.path.join(carpeta, CHICAS[1]), "--padre", str(os.getpid())],
                             stderr=open(log, "w", encoding="utf-8"), stdout=subprocess.DEVNULL,
                             env=dict(os.environ, TRAILER_LLAMA_EXTRA=extra, TRAILER_LLAMA_CTX="2048"))
        dicho, t0 = "", time.time()
        try:
            for _ in range(60):
                time.sleep(0.5)
                try:
                    urllib.request.urlopen("http://127.0.0.1:%d/api/version" % puerto, timeout=2).read()
                    break
                except OSError:
                    pass
            cuerpo = {"messages": [{"role": "user", "content": "Describe this picture in one short sentence.", "images": [b64(FOTOS[2])]}],
                      "options": {"num_predict": 60, "temperature": 0}}
            pedido = urllib.request.Request("http://127.0.0.1:%d/api/chat" % puerto, json.dumps(cuerpo).encode(),
                                            {"Content-Type": "application/json"})
            dicho = json.load(urllib.request.urlopen(pedido, timeout=600)).get("message", {}).get("content", "")
        except Exception as ex:
            dicho = "" if not hasattr(ex, "read") else "ERROR " + ex.read().decode("utf-8", "replace")[:200]
        finally:
            __import__("apagar").matar_arbol(p.pid)                 # como lo apaga el programa (vision_ia._apagar_gemma)
            p.wait(timeout=30)
            time.sleep(4)
            queda = subprocess.run(["pgrep", "-f", "llama-server.*--port %d" % (puerto + 20)], capture_output=True, text=True).stdout.split()
            t.di(not queda, "al apagarla no queda llama-server ocupando la memoria (%d)" % (k + 1), "sigue vivo: %s" % queda if queda else "")
            for x in queda:
                os.kill(int(x), 9)
        bien = bool(dicho) and not dicho.startswith("ERROR")
        texto = "la IA grande %s: el puente del programa contesta sobre una foto" % donde
        if bien:
            t.di(True, texto, "%.0f s · «%s»" % (time.time() - t0, " ".join(dicho.split())[:160]))
            return
        if k:
            t.di(False, texto, dicho or cola(log))
        else:                       # la grafica de la Mac de GitHub es virtual: que falle ahi no dice nada de una de verdad
            t.nota("NOTA   %s: aqui NO (la grafica de esta Mac es virtual) · %s" % (texto, dicho or cola(log)))


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "darwin":
        sys.exit("Solo en las Mac de GitHub: baja unos 6 GB.")
    piezas, salida = (os.path.abspath(x) for x in sys.argv[1:3])
    os.makedirs(salida, exist_ok=True)
    datos = os.path.join(os.environ["RUNNER_TEMP"], "Mis Datos de Tráiler")          # con espacio y tilde, como «Application Support»
    os.environ.update(TRAILER_DATOS=datos, TRAILER_SIN_CINECAPTIONS="1", TRAILER_IA_GEMMA="0",
                      TRAILER_IA_MANIFIESTO=os.path.join(piezas, "ia-mac-arm64.json"), TRAILER_URL_IA=pathlib.Path(piezas).as_uri() + "/")
    sys.path.insert(0, os.path.join(PROGRAMA, "nucleo"))
    import rutas  # noqa: F401
    import ia_propia
    t = Prueba(salida)
    t.nota("equipo: macOS %s · %s" % (subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True).stdout.strip(),
                                     subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()))

    # 1. instalarlos, por el camino del programa
    t0 = time.time()
    r = ia_propia.bajar(log=lambda s: t.nota("       " + s))
    t.di(not r["fallos"] and "motor" in r["hechos"] and "motor_voz" in r["hechos"],
         "el programa instala sus motores y %d modelos (%.0f s)" % (len(r["hechos"]) - 2, time.time() - t0), r["fallos"] or "")
    py, pv = ia_propia.python_torch(), ia_propia.python_voz()
    t.di(bool(py), "el Python con torch, en su sitio", py)
    t.di(bool(pv), "el Python de la voz, en su sitio", pv)
    if not py or not pv:
        return 1
    for n in ("motor", "motor_voz"):
        c = os.path.join(ia_propia.CARPETA, n)
        v, cual, cuantas = desde_macos(c)
        tam = sum(os.path.getsize(os.path.join(a, x)) for a, _, fs in os.walk(c) for x in fs if not os.path.islink(os.path.join(a, x)))
        t.nota("       %s: %.2f GB puesto · pide macOS %s o mas nuevo (%s; %d librerias)" % (n, tam / 1e9, v, cual, cuantas))

    # 2. el Python con torch, y la grafica
    clip = ia_propia.modelo("clip")
    x = subprocess.run([py, "-c", INFO, clip] + FOTOS, capture_output=True, text=True, timeout=900, env=dict(os.environ, HF_HUB_OFFLINE="1"))
    info = json.loads(x.stdout.strip().splitlines()[-1]) if x.returncode == 0 and x.stdout.strip() else {}
    t.di(bool(info), "torch y transformers cargan", json.dumps(info, ensure_ascii=False) if info else x.stderr[-300:])
    if info:
        t.di(info["metal_en_torch"], "torch trae Metal (MPS)")
        if "clip_metal_igual" in info:
            t.di(info["clip_metal_igual"] > 0.99, "CLIP da lo mismo en la grafica que en el procesador", "%.4f · %s s contra %s s" % (
                info["clip_metal_igual"], info["clip_metal_s"], info["clip_procesador_s"]))
        else:
            t.nota("NOTA   la grafica de esta Mac (virtual) no deja probar Metal con torch: %s" % info.get("clip_metal_error"))

    # 3. el motor de las tomas, con sus lineas de siempre
    estetica = os.path.join(PROGRAMA, "recursos", "modelos", "sac+logos+ava1-l14-linearMSE.pth")
    err = os.path.join(salida, "motor_clip.txt")
    orden = [py, os.path.join(PROGRAMA, "analisis", "motor_clip.py"), "--modelo", clip, "--padre", str(os.getpid())]
    for op, n in (("--siglip", "siglip"), ("--wavlm", "wavlm"), ("--florence", "florence")):
        orden += [op, ia_propia.modelo(n)] if ia_propia.modelo(n) else []
    m = Motor(orden + (["--estetica", estetica] if os.path.isfile(estetica) else []), err)
    t0 = time.time()
    listo = m.lee(300)
    t.di(bool(listo), "motor_clip: listo en %.0f s" % (time.time() - t0), listo or cola(err))
    fotos = [b64(f) for f in FOTOS]
    r, s = m.pide({"imgs": fotos})
    f, _ = m.pide({"textos": FRASES})
    n = aciertos(r.get("emb") or [], f.get("emb") or [""]) if r.get("emb") and f.get("emb") else 0
    t.di(n >= 6, "CLIP: ve la boda en %d de %d fotos (%.1f s)" % (n, len(FOTOS), s), "" if n >= 6 else r.get("error") or cola(err))
    if r.get("nota"):
        t.nota("       belleza de cada foto: %s" % " · ".join("%.1f" % x for x in r["nota"]))
    f, _ = m.pide({"textos2": FRASES})
    n = aciertos(r.get("emb2") or [], f.get("emb") or [""]) if r.get("emb2") and f.get("emb") else 0
    t.di(n >= 6, "SigLIP 2: ve la boda en %d de %d fotos" % (n, len(FOTOS)), "" if n >= 6 else f.get("error") or cola(err))
    r, s = m.pide({"florence": fotos[:3]})
    dicho = r.get("textos") or []
    bien = sum(1 for x in dicho if re.search(r"bride|groom|wedding|couple|woman|man|dress|people", x or "", re.I))
    t.di(bien >= 2, "Florence-2: describe las fotos (%.1f s)" % s, "«%s»" % dicho[0][:150] if dicho else r.get("error") or cola(err))

    # 4. la voz: quien habla y que dice
    lista = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
    voces = [x.group(1) for x in (re.match(r"(.+?)\s+es_(?:MX|ES)\s+#", y) for y in lista.splitlines()) if x]
    voces.sort(key=lambda x: not re.match(r"Paulina|M.+nica", x))                 # las de siempre, primero: son dos personas distintas
    t.nota("       voces en español de esta Mac: %s" % ", ".join(voces[:8]))
    if len(voces) >= 2:
        a1, a2, b1 = voz(DISCURSO, voces[0], salida), voz("Gracias a todos por venir esta noche tan especial.", voces[0], salida), \
            voz(DISCURSO, voces[1], salida)
        r, s = m.pide({"voces": [b64(x) for x in (a1, a2, b1)]})
        h = [huella(x) for x in r.get("emb") or []]
        t.di(len(h) == 3 and parecido(h[0], h[1]) > parecido(h[0], h[2]), "WavLM: distingue a dos personas (%.1f s)" % s,
             "la misma %.2f · otra %.2f" % (parecido(h[0], h[1]), parecido(h[0], h[2])) if len(h) == 3 else r.get("error") or cola(err))
    m.fin()
    if voces:
        err = os.path.join(salida, "motor_whisper.txt")
        m = Motor([pv, os.path.join(PROGRAMA, "analisis", "motor_whisper.py"), "--modelo", ia_propia.modelo("whisper"), "--padre", str(os.getpid())], err)
        t0 = time.time()
        listo = m.lee(300)
        t.di(listo.get("listo") == 1, "motor_whisper: listo en %.0f s" % (time.time() - t0), listo or cola(err))
        r, s = m.pide({"ruta": "", "audio": voz(DISCURSO, voces[0], salida)})
        dicho = " ".join(x.get("texto", "") for x in r.get("segmentos") or [])
        bien = sum(1 for x in ("boda", "ana", "jos", "novios", "felices") if x in dicho.lower())
        t.di(bien >= 4, "Whisper: escribe lo que oye (%.1f s)" % s, "«%s»" % dicho if dicho else r.get("error") or cola(err))
        m.fin()

    # 5. las librerias que piden las demas IA (seguir a una persona, separar voces, la profundidad)
    libs = os.path.join(datos, "libs_juntas")
    x = subprocess.run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-deps", "--target", libs, "torchvision", "torchaudio",
                        "torchcodec"], capture_output=True, text=True, timeout=900)
    if x.returncode == 0:
        x = subprocess.run([py, "-c", JUNTAS, libs], capture_output=True, text=True, timeout=300)
    t.di(x.returncode == 0, "torchvision y torchaudio van con este torch", x.stdout.strip() if x.returncode == 0 else x.stderr.strip()[-300:])

    # 6. la IA grande
    try:
        grande(t, ia_propia, py, salida)
    except Exception as ex:
        t.di(False, "llama.cpp", "%s: %s" % (type(ex).__name__, ex))
    t.nota("\n%s" % ("TODO BIEN" if not t.malas else "%d FALLAS" % t.malas))
    return 1 if t.malas else 0


if __name__ == "__main__":
    sys.exit(main())

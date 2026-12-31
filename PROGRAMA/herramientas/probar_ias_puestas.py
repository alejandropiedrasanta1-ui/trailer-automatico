# -*- coding: utf-8 -*-
"""
probar_ias_puestas.py - Cada IA del instalador, de verdad: se pone desde sus piezas en una carpeta vacía, se enciende como la enciende el
programa, contesta una pregunta de respuesta conocida y se apaga. En un equipo limpio de mentira: sin la caché de Hugging Face, sin
CineCaptions, sin el Python del oído, y con un proxy trampa que apunta (y corta) cualquier intento de salir a internet.

    python PROGRAMA/herramientas/probar_ias_puestas.py [--nivel w12,w6,w0] [--piezas "D:/TRAILER PAQUETE IA/IA"] [--en D:/prueba_ias]
                                                       [--solo clip,whisper] [--datos <DATOS ya puestos>] [--dejar] [--json <archivo>]

    --nivel   el equipo que se finge (paquete_ia.nivel): w12, w6 y w0 cubren todas las de Windows (w4 son las de w0 con el motor
              de w6); en una Mac, m24 o m8
    --sigue   con --json: las que ya salieron bien ahí no se repiten (el turno de la tarjeta se puede cortar a la mitad)
    --prisa   con prioridad normal (con turno de tarjeta, para no alargarlo)
    --datos   no pone nada: prueba las que ya hay en esa carpeta (la del programa instalado, para comprobar una instalación)
    --probar-cierre   comprueba que solo cierra lo que abre ella, con otros motores encendidos al lado (sin tarjeta, medio minuto)
Con tarjeta, siempre por turno: python PROGRAMA/herramientas/turno_tarjeta.py correr <quién> <minutos> -- python …/probar_ias_puestas.py

Las preguntas usan solo lo que está en el repositorio: siete fotos de boda (compilar/windows/banner) y los avisos hablados del programa.
Sale con 1 si alguna falla. Una IA nueva: su pregunta es la función p_<id> (sin ella, sale como FALTA PREGUNTA y cuenta como fallo).
"""
import argparse
import base64
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

PROGRAMA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOTOS = [os.path.join(PROGRAMA, "compilar", "windows", "banner", "peli_%d.jpg" % i) for i in range(1, 8)]
AVISOS = os.path.join(PROGRAMA, "recursos", "avisos")
CANCION = os.path.join(PROGRAMA, "recursos", "musica", "1 CINE LATINO", "03 FIESTA A.mp3")
FRASES = ["a bride and groom at their wedding", "a red sports car on a road", "a plate of food on a table", "a computer screen with code"]
WIN = os.name == "nt"
SIN_VENTANA = 0x08000000 if WIN else 0
VRAM = {"w0": "0", "w4": "4", "w6": "8", "w10": "10"}


# ------------------------------------------------------------------------------------------------------- las preguntas
def b64(ruta):
    with open(ruta, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def huella(x):
    d = base64.b64decode(x)
    return struct.unpack("<%de" % (len(d) // 2), d)


def parecido(a, b):
    return sum(x * y for x, y in zip(a, b)) / ((sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5 or 1.0)


def sonido(ruta, filtro="", sr=16000):
    """La ruta de ese sonido en float32 mono."""
    d = os.path.join(tempfile.gettempdir(), "prueba_%s_%d.f32" % (re.sub(r"\W", "", os.path.basename(ruta) + filtro)[:40], os.getpid()))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ruta] + (["-af", filtro] if filtro else []) +
                   ["-ac", "1", "-ar", str(sr), "-f", "f32le", d], check=True, creationflags=SIN_VENTANA)
    return d


OTRO = "asetrate=16000*0.78,aresample=16000,atempo=1.15"     # la misma frase, como dicha por otra persona (más grave)


class Motor:
    """Un motor del programa: líneas JSON por stdin y stdout."""

    def __init__(self, py, script, *op):
        self.err = os.path.join(tempfile.gettempdir(), "motor_%d.log" % os.getpid())
        self.p = subprocess.Popen([py, os.path.join(PROGRAMA, "analisis", script)] + list(op) + ["--padre", str(os.getpid())], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=open(self.err, "w", encoding="utf-8"), text=True, encoding="utf-8",
                                  bufsize=1, creationflags=SIN_VENTANA)
        r = self.lee()
        if not r.get("listo"):
            raise RuntimeError("no arrancó: %s" % self.cola())

    def cola(self):
        with open(self.err, encoding="utf-8", errors="replace") as f:
            return " / ".join(f.read().strip().splitlines()[-4:])[-400:]

    def lee(self):
        return json.loads(self.p.stdout.readline() or "{}")

    def pide(self, d):
        self.p.stdin.write(json.dumps(d) + "\n")
        self.p.stdin.flush()
        r = self.lee()
        if not r or r.get("error"):
            raise RuntimeError(r.get("error") or self.cola() or "no contestó")
        return r

    def fin(self):
        self.p.stdin.write('{"fin": 1}\n')
        self.p.stdin.flush()
        self.p.wait(30)


def _ip():
    import ia_propia
    return ia_propia


def _clip(*op):
    ip = _ip()
    return Motor(ip.python_torch(), "motor_clip.py", "--modelo", ip.modelo("clip"), *op)


def _boda(imagenes, frases):
    """En cuántas fotos gana la frase de la boda."""
    t = [huella(x) for x in frases]
    return sum(1 for i in imagenes if max(range(len(t)), key=lambda k: parecido(huella(i), t[k])) == 0)


def p_motor(cuda=True):
    codigo = ("import json,torch,torchvision,transformers,cv2,scipy,soxr,einops,sys\n"
              "d='cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'\n"
              "k='cpu' if d=='mps' else d\n"
              "c=torch.tensor([[0.,0,10,10],[1,1,10,10],[20,20,30,30]],device=k)\n"
              "n=torchvision.ops.nms(c,torch.tensor([.9,.8,.7],device=k),.5).tolist()\n"
              "print(json.dumps([d,n,torch.__version__,torchvision.__version__,transformers.__version__]))")
    r = subprocess.run([_ip().python_torch(), "-I", "-c", codigo], capture_output=True, text=True, creationflags=SIN_VENTANA)
    x = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else [r.stderr[-300:]]
    return len(x) > 1 and x[1] == [0, 2] and (x[0] == "cuda") == bool(cuda), " · ".join(str(y) for y in x if not isinstance(y, list))


def p_motor_cuda():
    return p_motor()


def p_motor_cpu():
    ok, dicho = p_motor(False)
    r = subprocess.run([_ip().python_torch(), "-I", "-c", "import onnxruntime as o, onnx; print(o.get_available_providers())"], capture_output=True,
                       text=True, creationflags=SIN_VENTANA)
    return ok and "Dml" in r.stdout, dicho + " · " + (r.stdout.strip() or r.stderr[-200:])


def p_motor_mac():
    return p_motor(False)


def p_motor_voz():
    r = subprocess.run([_ip().python_voz(), "-I", "-c", "import faster_whisper, ctranslate2, av; print(faster_whisper.__version__, ctranslate2.__version__, "
                        "'PyAV:', hasattr(av, 'open'))"], capture_output=True, text=True, creationflags=SIN_VENTANA)
    return r.returncode == 0 and "PyAV: False" in r.stdout, r.stdout.strip() or r.stderr[-300:]


p_motor_voz_mac = p_motor_voz


def p_llama_cpp():
    import decide
    m = decide._motor()
    r = subprocess.run([m, "--version"], capture_output=True, text=True, errors="replace", creationflags=SIN_VENTANA)
    d = subprocess.run([m, "--list-devices"], capture_output=True, text=True, errors="replace", creationflags=SIN_VENTANA)
    return r.returncode == 0, " ".join((r.stderr + r.stdout).split())[:90] + " · " + " ".join(d.stdout.split())[:120]


p_llama_cpp_mac = p_llama_cpp


def p_clip():
    m = _clip("--estetica", os.path.join(PROGRAMA, "recursos", "modelos", "sac+logos+ava1-l14-linearMSE.pth"))
    r, t = m.pide({"imgs": [b64(f) for f in FOTOS], "dino": False}), m.pide({"textos": FRASES})
    m.fin()
    n = _boda(r["emb"], t["emb"])
    return n >= 6 and all(4 < x < 9 for x in r["nota"]), "ve la boda en %d de 7 · belleza %.1f a %.1f" % (n, min(r["nota"]), max(r["nota"]))


def _siglip(nombre):
    m = _clip("--siglip", _ip().modelo(nombre))
    r, t = m.pide({"imgs": [b64(f) for f in FOTOS], "dino": False}), m.pide({"textos2": FRASES})
    m.fin()
    n = _boda(r["emb2"], t["emb"])
    return n >= 6, "ve la boda en %d de 7" % n


def p_siglip():
    return _siglip("siglip")


def p_siglip_grande():
    return _siglip("siglip_grande")


def p_siglip_gigante():
    """(31-dic, mejora 3306) SigLIP 2 gigante y CLIP bigG miran juntas: una prueba para las dos, con sus frases ya calculadas."""
    import frases_capitulo
    g, b = _ip().modelo("siglip_gigante"), _ip().modelo("clip_bigg")
    if not g or not b:
        return False, "falta una de las dos"
    m = _clip("--gigante", g, "--bigg", b)
    r = m.pide({"imgs": [b64(f) for f in FOTOS], "dino": False, "juntas": 1})
    m.fin()
    if not r.get("emb5"):
        return False, "no entraron: %s" % r.get("juntas_falla")
    import ia_tomas
    h, t = ia_tomas._vectores(r["emb5"]), frases_capitulo._juntas()
    boda, otra = t["a photo of a bride and groom at the altar" if "a photo of a bride and groom at the altar" in t else
                   "a photo of the bride and groom together"], t["a photo of animals, plants or nature"]
    n = int((h @ boda > h @ otra).sum())
    return n >= 6, "ven la boda en %d de %d" % (n, len(h))


p_clip_bigg = p_siglip_gigante


def p_dinov3_grande():
    from PIL import Image
    a = os.path.join(tempfile.gettempdir(), "corrida_%d.jpg" % os.getpid())
    im = Image.open(FOTOS[0]).convert("RGB")
    im.crop((12, 6, 240, 158)).save(a, quality=92)              # el mismo sitio, con la cámara un poco corrida
    m = _clip("--dino3", _ip().modelo("dinov3_grande"))
    h = [huella(x) for x in m.pide({"imgs": [b64(FOTOS[0]), b64(a), b64(FOTOS[1]), b64(FOTOS[2])]})["emb4"]]
    m.fin()
    igual, otras = parecido(h[0], h[1]), max(parecido(h[0], h[2]), parecido(h[0], h[3]))
    return igual > 0.82 > otras, "el mismo sitio %.2f · otro %.2f" % (igual, otras)


ACCIONES = ["a bride and groom standing together", "a person cooking in a kitchen", "people playing football", "a man driving a car"]


def _accion(*op):
    m = _clip(*op)
    r = m.pide({"xclip": [[b64(FOTOS[6])] * 8], "textos": ACCIONES})
    m.fin()
    p = (r.get("probs") or r.get("xclip") or [v for v in r.values() if isinstance(v, list)][0])[0]
    return p, r


def p_xclip_grande():
    p, _ = _accion("--xclip2", _ip().modelo("xclip_grande"), "--xclip_sin_base")
    return max(range(4), key=lambda k: p[k]) == 0, "los novios, %.0f %%" % (100 * p[0])


def p_videoprism_lvt():
    ip = _ip()
    sola, r1 = _accion("--xclip2", ip.modelo("xclip_grande"), "--xclip_sin_base")
    dos, r2 = _accion("--xclip2", ip.modelo("xclip_grande"), "--xclip_sin_base", "--videoprism", ip.modelo("videoprism_lvt"), "--mezcla_acciones")
    n = [next((v for v in r.values() if isinstance(v, int)), None) for r in (r1, r2)]
    return max(range(4), key=lambda k: dos[k]) == 0 and dos != sola and n[1] == 2, "miran %s IA · los novios, %.0f %%" % (n[1], 100 * dos[0])


def _florence(nombre):
    m = _clip("--florence", _ip().modelo(nombre))
    t = m.pide({"florence": [b64(f) for f in FOTOS[:3]]})["textos"]
    m.fin()
    n = sum(1 for x in t if re.search(r"bride|groom|wedding|couple|dress|gown", x or "", re.I))
    return n >= 2, "«%s»" % (t[0] or "")[:110]


def p_florence():
    return _florence("florence")


def p_florence_grande():
    return _florence("florence_grande")


def p_wavlm():
    a, b, c = sonido(os.path.join(AVISOS, "AVISO_ERROR.wav")), sonido(os.path.join(AVISOS, "AVISO_TERMINADO.wav")), \
        sonido(os.path.join(AVISOS, "AVISO_ERROR.wav"), OTRO)
    m = _clip("--wavlm", _ip().modelo("wavlm"))
    h = [huella(x) for x in m.pide({"voces": [b64(x) for x in (a, b, c)]})["emb"]]
    m.fin()
    return parecido(h[0], h[1]) > parecido(h[1], h[2]), "la misma voz %.2f · otra %.2f" % (parecido(h[0], h[1]), parecido(h[1], h[2]))


def _escribe(m):
    r = m.pide({"ruta": "", "audio": sonido(os.path.join(AVISOS, "AVISO_ERROR.wav")), "detectar": 1})
    m.fin()
    t = " ".join(x.get("texto", "").strip() for x in r.get("segmentos") or [])
    n = sum(1 for x in ("error", "revisa", "programa", "favor") if x in t.lower())
    return n >= 3, "«%s»" % t[:110]


def p_whisper():
    return _escribe(Motor(_ip().python_voz(), "motor_whisper.py", "--modelo", _ip().modelo("whisper")))


def p_whisper_grande():
    return _escribe(Motor(_ip().python_voz(), "motor_whisper.py", "--modelo", _ip().modelo("whisper_grande")))


def p_cohere_transcribe_2():
    return _escribe(Motor(_ip().python_torch(), "motor_oye.py", "--cohere", _ip().modelo("cohere_transcribe_2")))


def p_nemotron3_diarization():
    """Una voz (tres frases), otra (tres) y la primera otra vez (dos)."""
    a, b = (os.path.join(AVISOS, "AVISO_%s.wav" % x) for x in ("ERROR", "TERMINADO"))
    limpia = "highpass=f=120,atrim=start=0.9"
    otra = limpia + ",aresample=16000," + OTRO
    junto = os.path.join(tempfile.gettempdir(), "dos_%d.f32" % os.getpid())
    with open(junto, "wb") as f:
        for r, filtro in ((a, limpia), (b, limpia), (a, limpia), (a, otra), (b, otra), (a, otra), (a, limpia), (b, limpia)):
            with open(sonido(r, filtro), "rb") as g:
                f.write(g.read() + b"\0" * 64000)
    m = Motor(_ip().python_torch(), "motor_oye.py", "--nemotron", _ip().modelo("nemotron3_diarization"))
    t = [x[2] for x in m.pide({"voces": junto})["turnos"]]
    m.fin()
    return len(t) == 8 and t[0] == t[1] == t[2] == t[6] == t[7] != t[3] == t[4] == t[5], "turnos: %s" % " ".join(str(x) for x in t)


def _limpia(cual):
    """La voz del aviso bajo una canción: lo que sale se parece más a la voz sola que lo que entró."""
    import numpy as np
    import voz_limpia
    d = tempfile.gettempdir()
    voz, mezcla, sale = (os.path.join(d, "%s_%d.wav" % (x, os.getpid())) for x in ("voz", "mezcla", "sale"))
    aviso = os.path.join(AVISOS, "AVISO_ERROR.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.9", "-i", aviso, "-ar", "48000", "-ac", "2", voz], check=True, creationflags=SIN_VENTANA)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", voz, "-ss", "30", "-i", CANCION, "-filter_complex",
                    "[1:a]volume=0.5[m];[0:a][m]amix=inputs=2:duration=first:normalize=0", "-ar", "48000", mezcla], check=True, creationflags=SIN_VENTANA)
    m = next(x for x in voz_limpia.MOTORES if x[0] == cual)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", voz], capture_output=True, text=True,
                               creationflags=SIN_VENTANA).stdout)
    os.makedirs(voz_limpia.CARPETA, exist_ok=True)
    dicho = []
    hechos, _ = voz_limpia._correr((m[0], m[2], voz_limpia.modelo(m[3]), m[4]), [{"ruta": mezcla, "ini": 0.0, "fin": dur, "sale": sale}], dicho.append)
    if not hechos:
        return False, "; ".join(dicho)[:300]
    v, a, b = (np.fromfile(sonido(x), np.float32) for x in (voz, mezcla, sale))
    n = min(len(v), len(a), len(b))
    c = [float(np.corrcoef(v[:n], x[:n])[0, 1]) for x in (a, b)]
    return c[1] > c[0] + 0.03 and c[1] > 0.85, "parecido a la voz sola: %.2f antes, %.2f después" % tuple(c)


def p_voz_isolator_v15():
    return _limpia("isolator")


def p_melbandroformer():
    return _limpia("roformer")


def p_voz_reuse():
    """El aviso dicho en una nave que retumba: va detrás de Voice Isolator y le quita el eco."""
    import voz_limpia
    os.environ["TRAILER_MEJORA_3057"] = "1"
    d = tempfile.gettempdir()
    nave, sale = os.path.join(d, "nave_%d.wav" % os.getpid()), os.path.join(d, "seca_%d.wav" % os.getpid())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "2", "-ss", "0.9", "-i", os.path.join(AVISOS, "AVISO_ERROR.wav"), "-t", "9", "-af",
                    "aecho=0.7:0.9:47|71|103|149|211|293|401|547:0.7|0.62|0.55|0.48|0.4|0.32|0.24|0.16", "-ar", "48000", nave], check=True, creationflags=SIN_VENTANA)
    os.makedirs(voz_limpia.CARPETA, exist_ok=True)
    m, dicho = voz_limpia.MOTORES[0], []
    hechos, secos = voz_limpia._correr((m[0], m[2], voz_limpia.modelo(m[3]), m[4]), [{"ruta": nave, "ini": 0.0, "fin": 9.0, "sale": sale}], dicho.append)
    return hechos == 1 and secos == 1, "tramos limpios: %d · sin eco: %d %s" % (hechos, secos, "; ".join(dicho)[:200])


def _oido():
    import oido
    d = tempfile.gettempdir()
    a, b = os.path.join(d, "habla_%d.wav" % os.getpid()), os.path.join(d, "suena_%d.wav" % os.getpid())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "5", "-i", os.path.join(AVISOS, "AVISO_ERROR.wav"), "-t", "20", "-af",
                    "highpass=f=250", a], check=True, creationflags=SIN_VENTANA)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "20", "-i", CANCION, "-t", "20", b], check=True, creationflags=SIN_VENTANA)
    ts, dicho = [{"ruta": x, "dur": 20.0} for x in (a, b)], []
    py = oido.python_earshot()
    if not py or not os.path.normcase(os.path.abspath(py)).startswith(os.path.normcase(os.path.abspath(oido.rutas.DATOS))):
        raise RuntimeError("no encuentra el oído del paquete (%s)" % py)
    oido.escuchar(ts, dicho.append)
    return [t.get("oido") or {} for t in ts], dicho


def p_oido_ast():
    r, dicho = _oido()
    if not all("musica" in x for x in r):
        return False, "%s %s" % (r, dicho)
    h, m = [max(x["habla"]) for x in r], [max(x["musica"]) for x in r]
    return h[0] > 0.6 > h[1] and m[1] > 0.6, "habla: %.2f en el aviso y %.2f en la canción · música en la canción: %.2f" % (h[0], h[1], m[1])


def p_oido_clap():
    r, dicho = _oido()
    return all("clap" in x and x.get("clap_v") for x in r), "busca %d sonidos en cada toma%s" % (
        len(r[0].get("clap") or {}), "" if all("clap" in x for x in r) else " · " + "; ".join(dicho)[-250:])


def _foto(i, alto=640):
    import numpy as np
    from PIL import Image
    im = Image.open(FOTOS[i]).convert("RGB")
    return np.asarray(im.resize((im.width * alto // im.height, alto), Image.LANCZOS))


def p_dfine_x():
    import ia_local
    r = ia_local.personas([_foto(4), _foto(1), _foto(6)])
    ia_local.apagar()
    if not r:
        return False, "no contestó"
    n = [len([p for p in x if p[4] >= 0.5 and p[3] - p[1] >= 0.3]) for x in r]      # las de cerca: en la tercera hay gente al fondo, y también la ve
    return n == [2, 1, 2], "personas en tres fotos: %s (son 2, 1 de espaldas y 2)" % n


def p_vitpose_large():
    import ia_local
    r = ia_local.personas([_foto(5), _foto(1)])
    ia_local.apagar()
    if not r or not r[0] or not r[1]:
        return False, "no contestó"
    a, b = max(r[0], key=lambda p: p[4]), max(r[1], key=lambda p: p[4])
    # la quinceañera de frente: la cabeza arriba y al centro; la que está de espaldas: se le ve menos la cara
    return a[5] > 0.8 and 0.45 < a[6] < 0.65 and a[7] < 0.35, "de frente: cabeza en %.2f, %.2f (%.2f) · de espaldas: %.2f" % (a[6], a[7], a[5], b[5])


def p_sam21_tiny():
    import numpy as np
    import ia_local
    im = _foto(6)
    h, w = im.shape[:2]
    ims = [np.roll(im, k * 24, axis=1) for k in range(6)]            # la cámara se corre 24 px en cada cuadro
    caja = [0.27 * 1.0, 0.08, 0.68, 0.98]
    r = ia_local.seguir(ims, caja, 0)
    ia_local.apagar()
    if not r or not all(r):
        return False, "la perdió: %s" % (r,)
    mueve = (r[-1][0] + r[-1][2] - r[0][0] - r[0][2]) / 2 * w
    return abs(mueve - 120) < 25, "la siguió %.0f px (se movió 120)" % mueve


p_sam21_grande = p_sam21_tiny          # (31-dic) motor_local usa la grande si está


def p_da3_mono_large():
    import ia_local
    import numpy as np
    r = ia_local.profundidad([_foto(2)])
    ia_local.apagar()
    if not r or r[0] is None:
        return False, "no contestó"
    p = r[0]
    h, w = p.shape
    novios, lejos = float(np.median(p[int(.4 * h):int(.9 * h), int(.5 * w):int(.6 * w)])), float(np.median(p[int(.3 * h):int(.45 * h), :int(.3 * w)]))
    return novios < 0.7 * lejos, "los novios a %.2f · el paisaje a %.2f" % (novios, lejos)


def p_lr_asd():
    import ia_local
    from PIL import Image
    im = Image.open(FOTOS[5]).convert("RGB").crop((100, 0, 190, 60)).resize((1280, 854), Image.LANCZOS).crop((0, 60, 1280, 780))
    d = tempfile.gettempdir()
    f, v = os.path.join(d, "cara_%d.png" % os.getpid()), os.path.join(d, "cara_%d.mp4" % os.getpid())
    im.save(f)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", f, "-i", os.path.join(AVISOS, "AVISO_ERROR.wav"), "-t", "3", "-r", "25", "-pix_fmt",
                    "yuv420p", "-c:v", "libx264", "-c:a", "aac", v], check=True, creationflags=SIN_VENTANA)
    r = ia_local.quien_habla(v, 0.0, 3.0)
    ia_local.apagar()
    return bool(r) and max(x[3] for x in r) < 0, "una foto quieta no habla: %s" % ([round(x[3], 1) for x in r] if r else r)


def p_qwen3_17b():
    import ia_local
    r = ia_local.traducir(["The image shows a bride holding a bouquet of flowers in a garden."])
    ia_local.apagar()
    t = (r or [None])[0] or ""
    return "novia" in t.lower() and bool(re.search("ramo|flores", t.lower())), "«%s»" % t


def p_gemma_12b_qat():
    import vision_ia
    dicho = []
    try:
        r = vision_ia.describir("foto", FOTOS[6], log=dicho.append)
    finally:
        vision_ia._apagar_gemma()
    t = json.dumps(r, ensure_ascii=False) if r else ""
    return bool(r) and bool(re.search("novi|pareja|boda", t.lower())), (str((r or {}).get("escena") or "") + " · " + "; ".join(dicho))[:200]


def _decide(nombre):
    import decide
    os.environ["TRAILER_DECIDE"] = nombre
    with decide.Decide() as d:
        r = d.preguntar([FOTOS[4]] * 4, "Frames of one shot of a wedding video.", {
            "novia": decide.si("Is there a bride in the picture?"), "carro": decide.si("Is there a car in the picture?")})
    if not r:
        return False, "no contestó"
    return r["novia"] > 0.7 and r["carro"] < 0.3, "novia %.2f · carro %.2f" % (r["novia"], r["carro"])


def p_d3_flash():
    return _decide("d3_flash")


def p_d3_mini():
    return _decide("d3_mini")


# ----------------------------------------------------------------------------------------------------- el equipo limpio
class Trampa:
    """Un proxy que apunta quién quiso salir a internet y le corta."""

    def __init__(self):
        self.s = socket.create_server(("127.0.0.1", 0))
        self.puerto, self.visto = self.s.getsockname()[1], []
        threading.Thread(target=self._oye, daemon=True).start()

    def _oye(self):
        while True:
            c, _ = self.s.accept()
            try:
                c.settimeout(2)
                self.visto.append(c.recv(300).split(b"\r\n")[0].decode("latin-1"))
            except OSError:
                pass
            c.close()

    def entorno(self):
        u = "http://127.0.0.1:%d" % self.puerto
        return dict({k: u for x in ("http_proxy", "https_proxy", "all_proxy") for k in (x, x.upper())}, no_proxy="127.0.0.1,localhost",
                    NO_PROXY="127.0.0.1,localhost")


def _limpio(datos, nivel, trampa):
    casa = os.path.join(datos, "casa")
    os.makedirs(os.path.join(casa, "tmp"), exist_ok=True)
    e = {k: v for k, v in os.environ.items() if not k.startswith(("TRAILER_", "HF_", "EARSHOT_", "UV_", "TRANSFORMERS_", "PYTHON"))}
    e.update(USERPROFILE=casa, HOME=casa, APPDATA=casa, LOCALAPPDATA=casa, TEMP=os.path.join(casa, "tmp"), TMP=os.path.join(casa, "tmp"),
             TMPDIR=os.path.join(casa, "tmp"), PYTHONIOENCODING="utf-8", TRAILER_DATOS=datos, TRAILER_IA_NIVEL=nivel, TRAILER_SIN_CINECAPTIONS="1",
             TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_PERFIL="liviano" if nivel in ("w0", "w4", "w6", "m8") else "normal",
             **trampa.entorno())
    if nivel in VRAM:
        e["TRAILER_VRAM_GB"] = VRAM[nivel]
    if nivel == "w0":
        e["CUDA_VISIBLE_DEVICES"] = "-1"
    return e


class Abiertos:
    """Los procesos que abre una pregunta, y solo esos. En Windows, un «job»: ahí quedan apuntados el que se abre dentro y todos los que ese abra,
    aunque se queden huérfanos; en Mac, una sesión aparte. (25-dic: se buscaban por el nombre, y la prueba cerró dos motores de otra; en la PC
    puede estar el de la persona.) Si no se sabe cuáles son suyos, no se cierra ninguno."""

    def __init__(self):
        self.job = self.sesion = None
        if WIN:
            import ctypes
            self.c, v = ctypes, ctypes.c_void_p
            self.k, self.nt = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("ntdll")
            self.k.CreateJobObjectW.restype, self.k.CreateJobObjectW.argtypes = v, [v, v]
            self.k.AssignProcessToJobObject.argtypes = [v, v]
            self.k.QueryInformationJobObject.argtypes = [v, ctypes.c_int, v, ctypes.c_uint32, v]
            self.k.TerminateJobObject.argtypes = [v, ctypes.c_uint32]
            self.k.CloseHandle.argtypes = self.nt.NtResumeProcess.argtypes = [v]
            self.job = self.k.CreateJobObjectW(None, None)

    def abre(self, orden, **op):
        if not WIN:
            p = subprocess.Popen(orden, start_new_session=True, **op)
            self.sesion = p.pid
            return p
        p = subprocess.Popen(orden, creationflags=SIN_VENTANA | 0x4, **op)         # nace parado: no abre nada antes de estar apuntado
        if self.job and not self.k.AssignProcessToJobObject(self.job, int(p._handle)):
            self.job = None
        self.nt.NtResumeProcess(int(p._handle))
        return p

    def vivos(self):
        """Los pid de los suyos que siguen encendidos, o None si no se sabe."""
        if WIN:
            if not self.job:
                return None

            class Lista(self.c.Structure):
                _fields_ = [("todos", self.c.c_uint32), ("n", self.c.c_uint32), ("pid", self.c.c_size_t * 1024)]
            x = Lista()
            return set(x.pid[:x.n]) if self.k.QueryInformationJobObject(self.job, 3, self.c.byref(x), self.c.sizeof(x), None) else None
        if not self.sesion:
            return None
        out = set()
        for t in subprocess.run(["ps", "-axo", "pid="], capture_output=True, text=True).stdout.split():
            try:
                if os.getsid(int(t)) == self.sesion:
                    out.add(int(t))
            except OSError:
                pass
        return out

    def cierra(self):
        if WIN and self.job:
            self.k.TerminateJobObject(self.job, 1)
        for x in () if WIN else self.vivos() or ():
            try:
                os.kill(x, 9)
            except OSError:
                pass

    def fin(self):
        if WIN and self.job:
            self.k.CloseHandle(self.job)
            self.job = None


def _pregunta(que, e, tope, espera=10.0):
    """[bien, lo que dijo, segundos] de la pregunta p_<que> en ese equipo de mentira, en otro proceso. Lo que deje encendido se dice y se cierra."""
    suyos = Abiertos()
    try:
        p = suyos.abre([sys.executable, os.path.abspath(__file__), "--dentro", que], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       encoding="utf-8", errors="replace")
        try:
            dijo = p.communicate(timeout=tope)[0]
        except subprocess.TimeoutExpired:
            suyos.cierra()
            p.kill()
            return [False, "pasó de %.0f s" % tope, tope]
        linea = next((x for x in dijo.splitlines() if x.startswith("@@")), None)
        r = json.loads(linea[2:]) if linea else [False, "se cayó: " + " / ".join(dijo.strip().splitlines()[-3:])[-300:], 0]
        hasta = time.monotonic() + espera             # apagada de verdad: ningún motor suyo sigue vivo
        while suyos.vivos() and time.monotonic() < hasta:
            time.sleep(0.5)
        quedan = suyos.vivos()
        if quedan:
            r[0], r[1] = False, r[1] + " · SIGUE ENCENDIDA %s" % sorted(quedan)
            suyos.cierra()
        elif quedan is None:
            r[1] += " · (no sé si se apagó: no cierro nada)"
        return r
    finally:
        suyos.fin()


def _parado():
    """La orden de un «motor» que no hace nada, con el nombre y la carpeta de los de verdad (TRAILER_DATOS)."""
    return [os.path.join(os.environ["TRAILER_DATOS"], "ia", "motor", "python", "python.exe" if WIN else "python3.14")] + (
        ["-c", "import time; time.sleep(90)"] if WIN else ["90"])


def p__deja_encendida():
    p = subprocess.Popen(_parado(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SIN_VENTANA)
    return True, "abrió %d" % p.pid


def p__se_cuelga():
    p__deja_encendida()
    time.sleep(90)


def probar_cierre():
    """Con otros motores encendidos al lado, iguales en nombre y carpeta: cierra el que ella dejó y los otros siguen vivos."""
    d, mal = tempfile.mkdtemp(prefix="probar_cierre_"), 0

    def di(ok, que):
        nonlocal mal
        mal += not ok
        print("  %s %s" % ("bien " if ok else "FALLA", que), flush=True)
        return ok
    e = dict(os.environ, TRAILER_DATOS=d, PYTHONIOENCODING="utf-8")
    if WIN:
        e["PYTHONHOME"] = sys.base_prefix
    os.environ["TRAILER_DATOS"] = d
    motor = _parado()
    servidor = os.path.join(d, "ia", "llama_cpp", "b13435", "llama-server.exe" if WIN else "llama-server")
    for x in (motor[0], servidor):
        os.makedirs(os.path.dirname(x))
        if WIN:                                       # Python con otro nombre, y sus .dll al lado
            for n in os.listdir(sys.base_prefix):
                if re.fullmatch(r"(python3\d*|vcruntime\d+(_1)?)\.dll", n, re.I):
                    shutil.copy(os.path.join(sys.base_prefix, n), os.path.dirname(x))
        shutil.copy(os.path.join(sys.base_prefix, "python.exe") if WIN else "/bin/sleep", x)
    nada = dict(env=e, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SIN_VENTANA)
    ajenos = [subprocess.Popen(motor, **nada), subprocess.Popen([servidor] + motor[1:], **nada)]
    vivos = lambda: [x.poll() is None for x in ajenos] == [True, True]
    suelto = None
    try:
        time.sleep(1.5)
        di(vivos(), "hay dos motores ajenos encendidos: %s" % [x.pid for x in ajenos])
        r = _pregunta("_deja_encendida", e, 60, 2.0)
        suyo = int(re.search(r"abrió (\d+)", r[1]).group(1)) if "abrió" in r[1] else 0
        di(suyo and not r[0] and str(suyo) in r[1].split("ENCENDIDA")[-1], "la que se deja un motor encendido, falla y lo dice: %s" % r[1])
        time.sleep(0.5)
        di(suyo and not _vive(suyo), "ese se cierra")
        di(vivos(), "y los ajenos siguen vivos")
        r = _pregunta("_se_cuelga", e, 6)
        di(not r[0] and "pasó de" in r[1], "la que no contesta se corta: %s" % r[1])
        di(vivos(), "y los ajenos siguen vivos")
        de_verdad = Abiertos.__init__

        def sin_job(self):
            de_verdad(self)
            self.job = None
        Abiertos.__init__ = sin_job
        try:
            r = _pregunta("_deja_encendida", e, 60, 2.0) if WIN else [True, "abrió 0 · no cierro nada", 0]
        finally:
            Abiertos.__init__ = de_verdad
        suelto = int(re.search(r"abrió (\d+)", r[1]).group(1)) if "abrió" in r[1] else 0
        di("no cierro nada" in r[1] and (not WIN or _vive(suelto)) and vivos(), "si no sabe cuáles son suyos, no cierra ninguno: %s" % r[1])
    finally:
        for x in ajenos:
            x.kill()
        if suelto:                                    # (el de la última: es nuestro, por su pid)
            os.kill(suelto, 9)
        time.sleep(0.5)
        shutil.rmtree(d, ignore_errors=True)
    print("%s" % ("todo bien" if not mal else "%d mal" % mal))
    return 1 if mal else 0


def _vive(pid):
    if not WIN:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype, k.WaitForSingleObject.argtypes, k.CloseHandle.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32], [ctypes.c_void_p]
    h = k.OpenProcess(0x00100000, False, pid)
    if not h:
        return False
    vivo = k.WaitForSingleObject(h, 0) == 0x102
    k.CloseHandle(h)
    return vivo


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--nivel", default="w12,w6,w0" if WIN else "m24")
    ap.add_argument("--piezas", default="D:/TRAILER PAQUETE IA/IA")
    ap.add_argument("--en", default="D:/prueba_ias")
    ap.add_argument("--datos")
    ap.add_argument("--solo", default="")
    ap.add_argument("--dejar", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--sigue", action="store_true")
    ap.add_argument("--prisa", action="store_true")
    ap.add_argument("--dentro")
    ap.add_argument("--probar-cierre", action="store_true")
    ap.add_argument("--tope", type=float, default=420.0, help="segundos como mucho por IA")
    a = ap.parse_args()
    if a.probar_cierre:
        return probar_cierre()
    if WIN and not a.prisa:                           # sin ahogar a quien esté usando el equipo (lo heredan los motores)
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    sys.path.insert(0, os.path.join(PROGRAMA, "nucleo"))
    __import__("rutas")                               # pone las carpetas del código
    if a.dentro:                                      # dentro del equipo limpio: una pregunta
        t0 = time.time()
        try:
            ok, dicho = globals()["p_" + a.dentro]()
        except Exception as ex:
            import traceback
            ok, dicho = False, "%s: %s · %s" % (type(ex).__name__, ex, traceback.format_exc().strip().splitlines()[-3].strip())
        print("@@" + json.dumps([bool(ok), str(dicho), round(time.time() - t0, 1)]), flush=True)
        os._exit(0)
    import paquete_ia
    ind = paquete_ia.indice()
    trampa, mal, todo, vistas = Trampa(), 0, [], set()
    if a.sigue and a.json and os.path.exists(a.json):
        with open(a.json, encoding="utf-8") as f:
            todo = [x for x in json.load(f) if x["bien"]]
    hechas = {(x["nivel"], x["id"]) for x in todo}
    for nivel in a.nivel.split(","):
        datos = os.path.abspath(a.datos) if a.datos else os.path.join(os.path.abspath(a.en), nivel)
        e = _limpio(datos, nivel, trampa)
        ias = [ia for ia in ind["ias"] if nivel in ia["en"] and (not a.solo or ia["id"] in a.solo.split(","))]
        print("\n%s · %d IA" % (nivel, len(ias)), flush=True)
        if not a.datos:
            t0 = time.time()
            r = subprocess.run([sys.executable, os.path.join(PROGRAMA, "nucleo", "tareas.py"), "poner_ias", os.path.join(datos, "estado.txt"), os.path.abspath(a.piezas)],
                               env=dict(e, TRAILER_IA_SOLO_AQUI="1", TRAILER_IA_DESCARGA="0"), creationflags=SIN_VENTANA)
            with open(os.path.join(datos, "estado.txt"), encoding="utf-8") as f:
                fin = f.read().strip().splitlines()[-1]
            print("puestas en %.0f s: %s" % (time.time() - t0, fin), flush=True)
            mal += r.returncode != 0
        for ia in ias:
            if ia["id"] in vistas or (nivel, ia["id"]) in hechas:      # la misma IA y el mismo motor ya se probaron
                continue
            if "p_" + ia["id"] not in globals():
                r = [False, "FALTA PREGUNTA (una función p_%s)" % ia["id"], 0]
            else:
                salio = len(trampa.visto)
                r = _pregunta(ia["id"], e, a.tope)
                if len(trampa.visto) > salio:
                    r[0], r[1] = False, r[1] + " · QUISO SALIR A INTERNET: %s" % sorted(set(trampa.visto[salio:]))[:3]
            mal += not r[0]
            if nivel != "w0":                         # en w0 el motor es otro: se vuelven a probar todas
                vistas.add(ia["id"])
            todo.append(dict(nivel=nivel, id=ia["id"], bien=r[0], dicho=r[1], s=r[2]))
            print("  %s %-22s %6.1f s  %s" % ("bien " if r[0] else "FALLA", ia["id"], r[2], r[1]), flush=True)
            if a.json:                                # tras cada una: si se corta, lo probado queda
                with open(a.json, "w", encoding="utf-8") as f:
                    json.dump(todo, f, ensure_ascii=False, indent=1)
        if not a.datos and not a.dejar:
            shutil.rmtree("\\\\?\\" + datos if WIN else datos, ignore_errors=True)
    print("\n%d preguntas, %d mal · intentos de salir a internet: %d" % (len(todo), mal, len(trampa.visto)))
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())

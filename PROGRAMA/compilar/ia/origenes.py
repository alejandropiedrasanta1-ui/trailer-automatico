# -*- coding: utf-8 -*-
"""
origenes.py - (27-dic, la persona: «que el instalador de verdad descargue las IA locales») Hace `config/ia_origen.json`: de dónde se baja CADA IA de su página
oficial, archivo por archivo (dirección con su revisión fija, tamaño y sha256), para que el instalador las traiga sin las piezas del paquete.

    python PROGRAMA/compilar/ia/origenes.py            lo escribe
    python PROGRAMA/compilar/ia/origenes.py --mirar    solo lo cuenta (cuánto ocupa cada una y cuáles piden cuenta)

La lista de IA, sus carpetas y en qué equipos van salen de RECETA (empaquetar.py): una IA nueva se apunta ALLÍ y se vuelve a correr esto. Los motores de
Python se arman en el equipo con sus piezas oficiales (python.org, PyTorch y PyPI: las mismas versiones de preparar_ia.py): los publicados en ia-1 son de
antes y les faltan piezas (sin torchvision, scipy, soxr ni einops no andan D-FINE, ViTPose++, Depth Anything ni el oído). llama.cpp, de su propia página.
"""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(os.path.dirname(AQUI))
sys.path[:0] = [AQUI, os.path.join(PROG, "nucleo")]
SALE = os.path.join(PROG, "config", "ia_origen.json")
HF = "https://huggingface.co/"
# de un repositorio de Hugging Face no hace falta: los mismos pesos en otros formatos, fotos y muestras
SOBRA = re.compile(r"(^|/)(\.git|onnx/|openvino|flax_|tf_model|model\.onnx|rust_model|coreml|original/|assets/|samples?/|examples?/|images?/)|"
                   r"\.(msgpack|h5|ot|onnx|onnx_data|tflite|png|jpe?g|gif|mp4|webp|pdf|ipynb|npz|safetensors\.fp32)$", re.I)
# lo que se cambia de la receta al bajarlas de su página: solo la versión que usa el programa, y con el nombre que él espera
AJUSTE = {"d3_flash": dict(solo=["vllm-d3-flash-Q4_K_M.gguf", "mmproj-vllm-d3-flash-Q8_0.gguf"]), "d3_mini": dict(solo=["vllm-d3-mini-Q4_K_M.gguf", "mmproj-vllm-d3-mini-Q8_0.gguf"]),
          "gemma_12b_qat": dict(solo=["gemma-4-12B-it-qat-UD-Q4_K_XL.gguf", "mmproj-BF16.gguf", "mtp-gemma-4-12B-it.gguf", "MTP/mtp-gemma-4-12B-it.gguf"],
                                nombres={"mtp-gemma-4-12B-it.gguf": "acelerador/mtp-gemma-4-12B-it.gguf", "MTP/mtp-gemma-4-12B-it.gguf": "acelerador/mtp-gemma-4-12B-it.gguf"}),
          # sus pesos van tres veces en el repositorio (open_clip y .bin): solo los que lee transformers
          "clip_bigg": dict(solo=["README.md", "config.json", "merges.txt", "preprocessor_config.json", "pytorch_model-00001-of-00002.safetensors",
                                  "pytorch_model-00002-of-00002.safetensors", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.json"]),
          }
# lo que un repositorio no trae y el programa necesita: {id: {archivo: el de esta carpeta}}
PONE = {"clip_bigg": {"model.safetensors.index.json": "clip_bigg_index.json"}}
LLAMA = "https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/%s"


SITIO = "python/Lib/site-packages"
# de un motor no se bajan: cuSPARSELt (PyTorch solo la usa para redes a la mitad) y PyAV (trae x264 y x265; el sonido ya le llega leído: preparar_ia.sin_pyav)
SIN_RUEDA = {"nvidia-cusparselt-cu13", "av"}
# ni se abren: lo de programar con PyTorch (miles de archivos), el ffmpeg de OpenCV y lo de varias tarjetas
FUERA_MOTOR = [SITIO + "/torch/include/", SITIO + "/torch/test/", SITIO + "/cv2/opencv_videoio_ffmpeg", SITIO + "/nvidia/cu13/bin/x86_64/cusolverMg"]
EARSHOT = ("Leonxlnx/earshot", "7a7f7c5c70d4a763a1eca4b3666af7c77e313f97")       # (el «earshot» de PyPI es OTRA cosa, de otra gente: nunca ese)
LR_ASD = ("Junhua-Liao/LR-ASD", "1b6dcd2d8fc2")
PSF = ("jameslyons/python_speech_features", "40c590269b57")                      # la 0.6, la misma de PyPI (allí solo está sin armar)


def pide(url, metodo="GET", **mas):
    r = urllib.request.Request(url, method=metodo, headers=dict({"User-Agent": "TrailerAutomatico"}, **mas))
    return urllib.request.urlopen(r, timeout=30)


class _Remoto(io.RawIOBase):
    """Un archivo de internet que se lee a trozos: el índice de una pieza (cuánto ocupa abierta) sin bajarla entera."""

    def __init__(self, url, tam):
        self.url, self.tam, self.p = url, tam, 0

    def readable(self):
        return True

    seekable = readable

    def seek(self, n, de=0):
        self.p = n if de == 0 else self.p + n if de == 1 else self.tam + n
        return self.p

    def tell(self):
        return self.p

    def readinto(self, b):
        if self.p >= self.tam or not len(b):
            return 0
        d = pide(self.url, Range="bytes=%d-%d" % (self.p, min(self.tam, self.p + len(b)) - 1)).read()
        b[:len(d)] = d
        self.p += len(d)
        return len(d)


def rueda(url, sha, en, fuera=()):
    tam = int(pide(url, "HEAD").headers["Content-Length"])
    with zipfile.ZipFile(io.BufferedReader(_Remoto(url, tam), 1 << 18)) as z:
        abierto = sum(i.file_size for i in z.infolist() if not (en + "/" + i.filename).startswith(tuple(fuera) or ("\0",)))
    return {"archivo": urllib.parse.unquote(url.rsplit("/", 1)[1]), "tam": tam, "sha256": sha, "abierto": abierto, "en": en, "fuentes": [{"url": url}]}


def ruedas(pedido, en, indice=None, fuera=(), deps=True):
    """Las piezas oficiales de ese pedido (y de lo que piden ellas), como las elegiría pip para el Python 3.14 de Windows."""
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([sys.executable, "-m", "pip", "install", "--dry-run", "--ignore-installed", "--quiet", "--no-cache-dir", "--disable-pip-version-check", "--only-binary=:all:",
                        "--python-version", "3.14", "--implementation", "cp", "--platform", "win_amd64", "--target", os.path.join(t, "nada"), "--report", os.path.join(t, "r.json")] +
                       ([] if deps else ["--no-deps", "--ignore-requires-python"]) + (["--index-url", indice, "--extra-index-url", "https://pypi.org/simple"] if indice else []) + pedido, check=True)
        with open(os.path.join(t, "r.json"), encoding="utf-8") as f:
            d = json.load(f)["install"]
    q = [(i["download_info"]["url"], i["download_info"]["archive_info"]["hashes"]["sha256"]) for i in d if i["metadata"]["name"].lower().replace("_", "-") not in SIN_RUEDA]
    malas = [u for u, _s in q if u.split("/")[2] not in ("files.pythonhosted.org", "download-r2.pytorch.org", "download.pytorch.org")]
    if malas:
        raise SystemExit("una pieza no sale de PyPI ni de PyTorch: %s" % malas)
    with ThreadPoolExecutor(12) as ex:
        return list(ex.map(lambda x: rueda(x[0], x[1], en, fuera), q))


def de_github(repo, commit, en, vale=lambda p: True, pre=""):
    """Archivos sueltos de un repositorio, en su commit."""
    sha = json.load(pide("https://api.github.com/repos/%s/commits/%s" % (repo, commit)))["sha"]
    arbol = json.load(pide("https://api.github.com/repos/%s/git/trees/%s?recursive=1" % (repo, sha)))["tree"]
    ps = [x["path"] for x in arbol if x["type"] == "blob" and x["path"].startswith(pre) and vale(x["path"][len(pre):])]
    if not ps:
        raise SystemExit("%s: ahí no hay nada de lo que se pide (%s)" % (repo, pre))

    def uno(p):
        url = "https://raw.githubusercontent.com/%s/%s/%s" % (repo, sha, urllib.parse.quote(p))
        b = pide(url).read()
        return {"nombre": en + "/" + p[len(pre):], "tam": len(b), "sha256": hashlib.sha256(b).hexdigest(), "fuentes": [{"url": url}]}
    with ThreadPoolExecutor(12) as ex:
        return list(ex.map(uno, ps))


def de_motor(r):
    """Un motor: el Python oficial, sus piezas y, en el de PyTorch, el oído (sin sus muestras ni lo de hacer sonidos, que aquí no se usan)."""
    import preparar_ia as pi
    b = pide(pi.PYTHON_WIN).read()
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        py = {"archivo": pi.PYTHON_WIN.rsplit("/", 1)[1], "tam": len(b), "sha256": hashlib.sha256(b).hexdigest(), "abierto": sum(i.file_size for i in z.infolist()), "en": "python",
              "python": True, "fuentes": [{"url": pi.PYTHON_WIN}]}
    if r["id"] == "motor_voz":
        return {"ruedas": [py] + ruedas(["-r", os.path.join(AQUI, "motor_voz.txt")], SITIO), "escribe": {SITIO + "/av.py": pi.PYAV_VACIO}}
    var = "win-cpu" if r["id"] == "motor_cpu" else "win-cuda"
    indice, eti = pi.INDICE_TORCH[var]
    oido = de_github(*EARSHOT, en=SITIO + "/earshot", pre="earshot/",
                     vale=lambda p: p.endswith(".py") or p.endswith(".json") and not re.match(r"data/(drums|notes|resyn|textures)/|forge/", p)) + \
        de_github(*EARSHOT, en=SITIO + "/earshot", vale=lambda p: p == "LICENSE")
    return {"ruedas": [py] + ruedas(["torch==" + pi.TORCH + eti, "torchvision==" + pi.TORCHVISION + eti, "-r", os.path.join(AQUI, "motor.txt")] + pi.EXTRA_VARIANTE.get(var, []),
                                    SITIO, indice, FUERA_MOTOR), "archivos": oido, "fuera": FUERA_MOTOR}


def de_hf(r):
    """{archivos, cerrado} de una IA de Hugging Face."""
    r = dict(r, **AJUSTE.get(r["id"], {}))
    repo = r["origen"][len(HF):]
    try:
        info = json.load(pide("%sapi/models/%s/revision/%s" % (HF, repo, r["rev"])))
        rev = info.get("sha") or r["rev"]
        arbol = json.load(pide("%sapi/models/%s/tree/%s?recursive=true" % (HF, repo, rev)))
    except Exception as ex:
        return {"cerrado": "no se pudo leer (%s)" % getattr(ex, "code", str(ex)[:50])}
    fs = [f for f in arbol if f.get("type") == "file"]
    try:                                             # las que piden cuenta ni se miran por dentro
        pide("%s%s/resolve/%s/%s" % (HF, repo, rev, urllib.request.quote(max(fs, key=lambda f: f["size"])["path"])), "HEAD").close()
    except Exception as ex:
        return {"cerrado": "pide cuenta (%s)" % getattr(ex, "code", str(ex)[:50])}
    nombres = {f["path"] for f in fs}
    out = []
    for f in fs:
        p = f["path"]
        if r.get("solo") and p not in r["solo"] or p in (r.get("fuera") or []) or not r.get("solo") and SOBRA.search(p):
            continue
        if not r.get("solo") and p.endswith((".bin", ".pt", ".pth")) and any(n.endswith(".safetensors") for n in nombres) and "model" in p.lower():
            continue                                 # los mismos pesos, en el formato viejo
        lfs = f.get("lfs") or {}
        if not lfs.get("oid"):                       # los chicos no traen su sha256: se bajan aquí y se saca (al ponerlos se comprueba igual que los grandes)
            lfs = {"size": f["size"], "oid": hashlib.sha256(pide("%s%s/resolve/%s/%s" % (HF, repo, rev, urllib.request.quote(p))).read()).hexdigest()}
        out.append({"nombre": (r.get("nombres") or {}).get(p, p), "tam": lfs.get("size") or f["size"], "sha256": lfs.get("oid") or "",
                    "fuentes": [{"url": "%s%s/resolve/%s/%s" % (HF, repo, rev, urllib.request.quote(p))}]})
    if not out:
        return {"cerrado": "sin archivos"}
    if any(len(a["sha256"]) != 64 for a in out):
        raise SystemExit("%s: hay archivos sin su sha256" % r["id"])
    try:                                             # ¿se baja sin cuenta?
        pide(max(out, key=lambda a: a["tam"])["fuentes"][0]["url"], "HEAD").close()
    except Exception as ex:
        return {"cerrado": "pide cuenta (%s)" % getattr(ex, "code", str(ex)[:50]), "archivos": out}
    return {"archivos": out}


def de_llama(r):
    """llama.cpp con CUDA, de su página: el motor y las bibliotecas de NVIDIA que necesita."""
    try:
        d = json.load(pide(LLAMA % r["rev"]))
    except Exception as ex:
        return {"cerrado": "no se pudo leer (%s)" % getattr(ex, "code", str(ex)[:50])}
    z = [a for a in d.get("assets") or [] if re.search(r"win-cuda.*x64\.zip$", a["name"])]
    cu = sorted({m.group(1) for a in z for m in [re.search(r"cuda-?(\d+(?:\.\d+)?)", a["name"])] if m}, key=float)
    z = [a for a in z if cu and cu[-1] in a["name"]]
    return {"zips": [{"archivo": a["name"], "tam": a["size"], "sha256": (a.get("digest") or "").replace("sha256:", ""), "fuentes": [{"url": a["browser_download_url"]}]}
                     for a in z]} if z else {"cerrado": "sin ese motor: " + ", ".join(a["name"] for a in (d.get("assets") or [])[:6])}


def hacer():
    import empaquetar
    recetas = [r for r in empaquetar.RECETA if any(n.startswith("w") for n in r["en"])]

    def una(r):
        if r["id"] in ("motor_cuda", "motor_cpu", "motor_voz"):
            q = de_motor(r)
        elif r["id"].startswith("llama_cpp"):
            q = de_llama(r)
        elif r["origen"].startswith(HF):
            q = de_hf(r)
        elif r["id"] == "lr_asd":                    # el código y su modelo, de GitHub, en el commit que se probó
            q = {"archivos": de_github(*LR_ASD, en="LR-ASD-main", vale=lambda p: p.rsplit("/", 1)[-1] not in r["fuera"]) +
                 de_github(*PSF, en="libs/python_speech_features", pre="python_speech_features/"), "escribe": {"LR-ASD-main/model/__init__.py": ""}}
        else:
            q = {"cerrado": "sale de " + r["origen"]}
        if r["id"] == "da3_mono_large" and not q.get("cerrado"):      # su código, sin lo pesado que pide y no usa
            q["ruedas"] = ruedas(["depth-anything-3==0.1.1", "addict==2.4.0", "omegaconf==2.4.0", "PyYAML==6.0.5"], "libs", deps=False)
        if r["carpeta"].startswith("earshot/hf/") and q.get("archivos"):      # el oído los busca como los guarda la caché de Hugging Face
            rev = q["archivos"][0]["fuentes"][0]["url"].split("/resolve/")[1].split("/")[0]
            for x in q["archivos"]:
                x["nombre"] = "snapshots/%s/%s" % (rev, x["nombre"])
            q["escribe"] = {"refs/main": rev}
        if not q.get("cerrado"):
            for n, de in PONE.get(r["id"], {}).items():
                with open(os.path.join(AQUI, de), encoding="utf-8") as f:
                    q.setdefault("escribe", {})[n] = f.read()
        arranca = empaquetar.ARRANCA.get(r["carpeta"])
        if arranca:
            q["arranca"] = ["python/python.exe" if r["carpeta"].startswith("motor") else "llama-server.exe"] + arranca
        return dict({"id": r["id"], "nombre": r["nombre"], "para": r["para"], "licencia": r["licencia"], "de_quien": r["de_quien"], "origen": r["origen"], "carpeta": r["carpeta"],
                     "en": [n for n in r["en"] if n.startswith("w")]}, **q)
    with ThreadPoolExecutor(8) as ex:
        return list(ex.map(una, recetas))


def al_instalador(ias):
    """Al instalador: así su primera pantalla dice cuántas faltan en ese equipo y cuánto se baja, antes de copiar nada."""
    import ia_origen
    dice = ";".join("%s|%s|%d|%d|%s" % (i["id"], i["carpeta"], ia_origen._pesa(i), ia_origen.ocupa(i), ",".join(i["en"])) for i in ias if not i.get("cerrado"))
    cs = os.path.join(PROG, "compilar", "windows", "Instalador.cs")
    with open(cs, encoding="utf-8-sig", newline="") as f:
        t = f.read()
    t2 = re.sub(r'(IAS_DE_INTERNET = ")[^"]*(")', lambda m: m.group(1) + dice + m.group(2), t)
    if t2 != t:
        with open(cs, "w", encoding="utf-8-sig" if open(cs, "rb").read(3) == b"\xef\xbb\xbf" else "utf-8", newline="") as f:
            f.write(t2)
    print("al instalador:", len(dice.split(";")), "IA")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ias = hacer()
    import ia_origen
    for i in ias:
        print("%-22s %6.2f GB  %-28s %d piezas%s" % (i["id"], ia_origen._pesa(i) / 1e9, ",".join(i["en"]), len(ia_origen._piezas(i)), "  ** " + i["cerrado"] if i.get("cerrado") else ""))
    for n in ("w0", "w4", "w6", "w10", "w12", "w16"):
        v = [i for i in ias if (n in i["en"] or n == "w16" and "w12" in i["en"]) and not i.get("cerrado")]
        print(n, "%d IA · se bajan %.1f GB · ocupan %.1f GB" % (len(v), sum(ia_origen._pesa(i) for i in v) / 1e9, sum(ia_origen.ocupa(i) for i in v) / 1e9))
    if "--mirar" not in sys.argv:
        with open(SALE, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"formato": 1, "ias": ias}, f, ensure_ascii=False, indent=1)
        print("escrito", SALE)
        al_instalador(ias)

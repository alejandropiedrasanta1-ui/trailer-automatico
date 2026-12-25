# -*- coding: utf-8 -*-
"""
preparar_ia.py - Arma lo que se publica de las IA grandes y escribe el manifiesto (PROGRAMA/config/ia.json) que lee
nucleo/ia_propia.py. Solo para quien compila; NO publica nada por su cuenta.

    python preparar_ia.py modelos [--piezas <carpeta>]
        Lee los modelos de la cache de Hugging Face de este equipo (los que bajo CineCaptions), saca el tamano y el
        sha256 de cada archivo y los anota con su URL de Hugging Face en la revision FIJA de esa carpeta. Con --piezas
        ademas los parte (< 2 GB) en esa carpeta para el respaldo en GitHub y los anota como segunda fuente.
    python preparar_ia.py motor <win-cuda|win-cpu|mac-arm64> [--voz] --piezas <carpeta> [--desde <carpeta python>]
        Arma el Python 3.14 con torch + transformers (o, con --voz, con faster-whisper), lo empaca (.zip en Windows,
        .tar.gz en Mac), lo parte en piezas < 2 GB con su sha256 y lo anota. --desde empaca uno ya armado.
    python preparar_ia.py juntar <ia-win-cuda.json> <ia-mac-arm64.json> ...
        Pasa al manifiesto los motores armados en GitHub Actions (.github/workflows/ia_motores.yml, a pedido).
    python preparar_ia.py publicar --piezas <carpeta> [--tag ia-1]
        Muestra el comando de gh para subir las piezas (no lo corre): van a trailer-automatico-releases como
        PRE-release (asi no pasa a ser la «latest» que leen las actualizaciones del programa).

Los releases de GitHub aceptan hasta 2 GB por archivo: las piezas son de PIEZA_MB (1900 MiB). El repositorio del codigo
es PUBLICO: aqui solo van modelos con licencia abierta (ver docs/mapa.json, tema ia-descarga) y nunca musica, SFX ni
fuentes con licencia.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(os.path.dirname(AQUI))
MANIFIESTO = os.path.join(PROGRAMA, "config", "ia.json")
REPO = "alejandropiedrasanta1-ui/trailer-automatico-releases"
TAG = "ia-1"
PIEZA_MB = 1900
TORCH = "2.16.0"
TORCHVISION = "0.29.2"          # (25-dic) las que miran personas (D-FINE, ViTPose++, SAM 2.1) lo piden; vale para torch 2.14 o más nuevo
INDICE_TORCH = {"win-cuda": ("https://download.pytorch.org/whl/cu132", "+cu132"),
                "win-cpu": ("https://download.pytorch.org/whl/cpu", "+cpu"),
                "mac-arm64": (None, "")}
PYTHON_WIN = "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip"
GET_PIP = "https://bootstrap.pypa.io/get-pip.py"
PYTHON_MAC = ("https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
              "cpython-3.14.11%2B20261215-aarch64-apple-darwin-install_only_stripped.tar.gz",
              "31560ea435133f1f81691492e56a84471e618ce242a835eb87e24c79c57c993c")

# id -> (repo de Hugging Face, que es, motor que lo usa, licencia)
MODELOS = [
    ("clip", "openai/clip-vit-large-patch14", "CLIP L/14 (belleza y momentos)", "motor", "MIT"),
    ("siglip", "google/siglip2-base-patch16-224", "SigLIP 2 (momentos)", "motor", "Apache-2.0"),
    ("wavlm", "microsoft/wavlm-base-plus-sv", "WavLM (huella de voz)", "motor", "MIT"),
    ("whisper", "mobiuslabsgmbh/faster-whisper-large-v3-turbo", "Whisper large-v3-turbo (la voz)", "motor_voz", "MIT"),
    ("florence", "florence-community/Florence-2-base", "Florence-2 (qué se ve en cada foto)", "motor", "MIT"),
    ("gemma", "google/gemma-4-E4B-it", "Gemma 4 E4B (la IA que ve las tomas)", "motor", "Apache-2.0"),
    # (6-dic) la chica: la mitad de memoria de video; la bajan las tarjetas de menos de 20 GB EN LUGAR de la E4B
    # (ia_propia.plan, rendimiento.gemma_chica). Si no esta en la cache de Hugging Face, su entrada del manifiesto se deja como esta
    ("gemma_chica", "google/gemma-4-E2B-it", "Gemma 4 E2B (la IA que ve las tomas, la chica)", "motor", "Apache-2.0"),
]
SOBRAN = {"README.md", ".gitattributes"}
# (3-dic, la persona: «optimizaciones para computadoras de bajos recursos») lo que lleva de mas cada variante: sin NVIDIA,
# CLIP y SigLIP van por ONNX Runtime con DirectML (la tarjeta Intel/AMD que haya; MEDIDO 17x mas rapido que torch en el
# procesador, misma huella) y onnx para exportarlos la primera vez (motor_clip._onnx)
EXTRA_VARIANTE = {"win-cpu": ["onnxruntime-directml==1.24.4", "onnx==1.24.0"]}
# lo que trae el motor_qwen de CineCaptions para SU voz (Qwen3-ASR, japones, coreano...) y este programa no usa
SOBRAN_PAQUETES = ["nagisa", "dyNET38", "soynlp", "librosa", "numba", "llvmlite", "scikit-learn", "scipy", "Cython",
                   "soundfile", "soxr", "pooch", "lazy-loader", "msgpack", "threadpoolctl", "joblib", "rich", "typer",
                   "Pygments", "markdown-it-py", "mdurl", "shellingham", "decorator", "narwhals"]


def _sha(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(16 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _leer():
    try:
        with open(MANIFIESTO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"version": 1, "base": "https://github.com/%s/releases/download/%s/" % (REPO, TAG), "paquetes": []}


def _guardar(m):
    orden = ["motor", "motor_voz"] + [x[0] for x in MODELOS]
    m["paquetes"].sort(key=lambda p: orden.index(p["id"]) if p["id"] in orden else 99)
    with open(MANIFIESTO, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("Manifiesto:", MANIFIESTO)


def _paquete(m, pid):
    p = next((x for x in m["paquetes"] if x["id"] == pid), None)
    if p is None:
        p = {"id": pid}
        m["paquetes"].append(p)
    return p


def _partir(ruta, carpeta, nombre):
    """Parte ruta en piezas de PIEZA_MB en carpeta: [{url, tam, sha256}] (url relativa a la base del release)."""
    os.makedirs(carpeta, exist_ok=True)
    piezas, n, i = [], PIEZA_MB << 20, 0
    with open(ruta, "rb") as f:
        while True:
            dest = os.path.join(carpeta, "%s.p%02d" % (nombre, i))
            h, tam = hashlib.sha256(), 0
            with open(dest, "wb") as d:
                while tam < n:
                    b = f.read(min(16 << 20, n - tam))
                    if not b:
                        break
                    d.write(b)
                    h.update(b)
                    tam += len(b)
            if not tam:
                os.remove(dest)
                break
            piezas.append({"url": os.path.basename(dest), "tam": tam, "sha256": h.hexdigest()})
            i += 1
    return piezas


def _hub():
    return os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")


def modelos(piezas=None, solo=None):
    m = _leer()
    for pid, repo, que, motor, lic in MODELOS:
        if solo and pid not in solo:
            continue
        snaps = os.path.join(_hub(), "models--" + repo.replace("/", "--"), "snapshots")
        try:
            rev = sorted(os.listdir(snaps), key=lambda d: os.path.getmtime(os.path.join(snaps, d)))[-1]
        except (OSError, IndexError):
            print("FALTA en la cache de Hugging Face:", repo)
            continue
        carpeta = os.path.join(snaps, rev)
        archivos = []
        for nombre in sorted(os.listdir(carpeta)):
            ruta = os.path.join(carpeta, nombre)
            if nombre in SOBRAN or not os.path.isfile(ruta):
                continue
            print("  %s/%s ..." % (pid, nombre), flush=True)
            a = {"nombre": nombre, "tam": os.path.getsize(ruta), "sha256": _sha(ruta),
                 "fuentes": [{"url": "https://huggingface.co/%s/resolve/%s/%s" % (repo, rev, nombre)}]}
            if piezas:
                a["fuentes"].append({"partes": _partir(ruta, piezas, "%s__%s" % (pid, nombre))})
            archivos.append(a)
        p = _paquete(m, pid)
        p.update(que=que, requiere=motor, licencia=lic, origen="https://huggingface.co/%s (revision %s)" % (repo, rev),
                 archivos=archivos)
        print("%-8s %6.2f GB  %s" % (pid, sum(a["tam"] for a in archivos) / 1024.0 ** 3, repo))
    _guardar(m)


def _bajar(url, dest, sha=None):
    print("  bajando", url, flush=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "TrailerAutomatico"})) as r, \
            open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 16 << 20)
    if sha and _sha(dest) != sha:
        raise SystemExit("sha256 distinto: %s" % url)


def _armar(variante, voz, raiz):
    """Arma raiz/python con lo de motor.txt (o motor_voz.txt). Devuelve la ruta del Python."""
    os.makedirs(raiz, exist_ok=True)
    base = os.path.join(raiz, "python")
    if variante.startswith("win"):
        z = os.path.join(raiz, "python.zip")
        _bajar(PYTHON_WIN, z)
        with zipfile.ZipFile(z) as zz:
            zz.extractall(base)
        os.remove(z)
        pth = next(f for f in os.listdir(base) if f.endswith("._pth"))
        with open(os.path.join(base, pth), "w", encoding="ascii") as f:      # como CineCaptions: con site-packages
            f.write(pth[:-5] + ".zip\n.\nLib\\site-packages\nimport site\n")
        py = os.path.join(base, "python.exe")
        gp = os.path.join(raiz, "get-pip.py")
        _bajar(GET_PIP, gp)
        subprocess.run([py, "-s", gp, "--no-warn-script-location", "-q"], check=True)
        os.remove(gp)
    else:
        t = os.path.join(raiz, "python.tar.gz")
        _bajar(PYTHON_MAC[0], t, PYTHON_MAC[1])
        with tarfile.open(t) as tt:
            tt.extractall(raiz, filter="data")                                 # deja raiz/python
        os.remove(t)
        py = os.path.join(base, "bin", "python3.14")
    pip = [py, "-m", "pip", "install", "--no-cache-dir", "--no-warn-script-location", "--disable-pip-version-check"]
    if voz:
        subprocess.run(pip + ["-r", os.path.join(AQUI, "motor_voz.txt")], check=True)
        sin_pyav(py)
    else:
        indice, etiqueta = INDICE_TORCH[variante]
        subprocess.run(pip + ["torch==" + TORCH + etiqueta, "torchvision==" + TORCHVISION + etiqueta]
                       + (["--index-url", indice] if indice else []), check=True)
        subprocess.run(pip + ["-r", os.path.join(AQUI, "motor.txt")] + EXTRA_VARIANTE.get(variante, []), check=True)
    # lo que no hace falta en el equipo de la persona (menos que bajar)
    for r, ds, fs in os.walk(base):
        for d in list(ds):
            if d == "__pycache__":
                shutil.rmtree(os.path.join(r, d), ignore_errors=True)
                ds.remove(d)
    return py


def sin_pyav(py):
    """(25-dic) faster-whisper pide PyAV, que solo sirve para abrir archivos (motor_whisper.py ya le pasa el sonido leído) y trae x264 y
    x265, que son GPL: se cambia por un módulo vacío. PROBADO: transcribe igual, de una en una y por lotes."""
    subprocess.run([py, "-m", "pip", "uninstall", "-y", "--disable-pip-version-check", "av"], check=True)
    sitio = subprocess.run([py, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"], capture_output=True, text=True,
                           check=True).stdout.strip()
    with open(os.path.join(sitio, "av.py"), "w", encoding="utf-8") as f:
        f.write(PYAV_VACIO)


PYAV_VACIO = "# Vacío a propósito: faster_whisper importa PyAV, pero aquí el sonido le llega ya leído (Tráiler automático).\n"


def _empacar(carpeta, archivo, mac):
    """Empaca carpeta/python en archivo (zip en Windows; tar.gz en Mac, que guarda permisos y enlaces)."""
    print("  empacando", archivo, flush=True)
    if mac:
        with tarfile.open(archivo, "w:gz", compresslevel=6) as t:
            t.add(os.path.join(carpeta, "python"), arcname="python")
        return
    with zipfile.ZipFile(archivo, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for r, _, fs in os.walk(os.path.join(carpeta, "python")):
            for f in fs:
                ruta = os.path.join(r, f)
                z.write(ruta, os.path.relpath(ruta, carpeta))


def motor(variante, voz, piezas, desde=None):
    mac = variante.startswith("mac")
    pid = "motor_voz" if voz else "motor"
    trabajo = tempfile.mkdtemp(prefix="ia_" + pid + "_")
    try:
        if desde:
            # uno ya armado (p. ej. el motor_qwen de CineCaptions, con el mismo torch): se copia, se le pone lo que
            # falta de los requisitos y se le quita lo que no usa este programa (con una red lenta, torch son horas)
            base = os.path.join(trabajo, "python")
            shutil.copytree(desde, base, symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            py = os.path.join(base, "bin", "python3.14") if mac else os.path.join(base, "python.exe")
            pip = [py, "-m", "pip", "--disable-pip-version-check"]
            subprocess.run(pip + ["install", "--no-cache-dir", "--no-warn-script-location", "-r",
                                  os.path.join(AQUI, "motor_voz.txt" if voz else "motor.txt")]
                           + ([] if voz else EXTRA_VARIANTE.get(variante, [])), check=True)
            if SOBRAN_PAQUETES and not voz:
                subprocess.run(pip + ["uninstall", "-y"] + SOBRAN_PAQUETES, check=False)
        else:
            _armar(variante, voz, trabajo)
        nombre = "%s-%s.%s" % (pid, variante, "tar.gz" if mac else "zip")
        os.makedirs(piezas, exist_ok=True)
        arch = os.path.join(trabajo, nombre)
        _empacar(trabajo, arch, mac)
        entrada = {"archivo": nombre, "formato": "tar.gz" if mac else "zip", "tam": os.path.getsize(arch),
                   "sha256": _sha(arch), "fuentes": [{"partes": _partir(arch, piezas, nombre)}]}
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    m = _leer()
    p = _paquete(m, pid)
    p.update(que="Motor de la voz (Python + faster-whisper)" if voz else "Motor de IA (Python + PyTorch)",
             carpeta=pid, licencia="PSF, BSD (PyTorch), Apache-2.0 (transformers), MIT (faster-whisper); NVIDIA CUDA "
                                   "runtime redistribuible (ruedas de PyTorch)")
    p.setdefault("variantes", {})[variante] = entrada
    if voz and variante == "win-cuda":                      # la voz es la misma con o sin NVIDIA
        p["variantes"]["win-cpu"] = entrada
    _guardar(m)
    print("%s %s: %.2f GB en %d pieza(s)" % (pid, variante, entrada["tam"] / 1024.0 ** 3,
                                               len(entrada["fuentes"][0]["partes"])))


def juntar(otros):
    """Pasa al manifiesto las variantes de los motores armados en otro lado (los ia-<variante>.json de GitHub Actions)."""
    m = _leer()
    for ruta in otros:
        with open(ruta, encoding="utf-8") as f:
            o = json.load(f)
        for p in o.get("paquetes") or []:
            if not p.get("variantes"):
                continue
            mio = _paquete(m, p["id"])
            for k in ("que", "carpeta", "licencia"):
                mio.setdefault(k, p.get(k))
            for var, e in p["variantes"].items():
                if e and e.get("sha256"):
                    mio.setdefault("variantes", {})[var] = e
                    print("%s %s <- %s" % (p["id"], var, os.path.basename(ruta)))
    _guardar(m)


def publicar(piezas, tag):
    archivos = sorted(os.path.join(piezas, f) for f in os.listdir(piezas))
    print("Revisa y corre (sube %d archivo(s), %.1f GB; PRE-release para no ser la «latest»):" % (
        len(archivos), sum(os.path.getsize(f) for f in archivos) / 1024.0 ** 3))
    print('gh release create %s --repo %s --prerelease --latest=false --title "IA del programa (%s)" '
          '--notes "Modelos y motores de IA de Tráiler automático. Ver PROGRAMA/config/ia.json."' % (tag, REPO, tag))
    print('gh release upload %s --repo %s "%s"' % (tag, REPO, os.path.join(piezas, "*")))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=("modelos", "motor", "juntar", "publicar"))
    ap.add_argument("variante", nargs="?", help="win-cuda | win-cpu | mac-arm64")
    ap.add_argument("otros", nargs="*", help="juntar: los ia-<variante>.json")
    ap.add_argument("--voz", action="store_true")
    ap.add_argument("--piezas")
    ap.add_argument("--desde")
    ap.add_argument("--solo", help="modelos: solo estos ids (coma)")
    ap.add_argument("--tag", default=TAG)
    a = ap.parse_args()
    if a.que == "modelos":
        modelos(a.piezas, set(a.solo.split(",")) if a.solo else None)
    elif a.que == "motor":
        if not a.variante or not a.piezas:
            sys.exit("motor pide la variante y --piezas")
        motor(a.variante, a.voz, a.piezas, a.desde)
    elif a.que == "juntar":
        juntar(([a.variante] if a.variante else []) + a.otros)
    else:
        publicar(a.piezas, a.tag)

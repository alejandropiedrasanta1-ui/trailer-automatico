# -*- coding: utf-8 -*-
"""
origenes.py - (27-dic, la persona: «que el instalador de verdad descargue las IA locales») Hace `config/ia_origen.json`: de dónde se baja CADA IA de su página
oficial, archivo por archivo (dirección con su revisión fija, tamaño y sha256), para que el instalador las traiga sin las piezas del paquete.

    python PROGRAMA/compilar/ia/origenes.py            lo escribe
    python PROGRAMA/compilar/ia/origenes.py --mirar    solo lo cuenta (cuánto ocupa cada una y cuáles piden cuenta)

La lista de IA, sus carpetas y en qué equipos van salen de RECETA (empaquetar.py): una IA nueva se apunta ALLÍ y se vuelve a correr esto. Los motores de
Python salen de los que ya están publicados (config/ia.json) y llama.cpp, de su propia página.
"""
import json
import os
import re
import sys
import urllib.request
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
          "videoprism_lvt": dict(con_npz=True)}
LLAMA = "https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/%s"


def pide(url, metodo="GET"):
    r = urllib.request.Request(url, method=metodo, headers={"User-Agent": "TrailerAutomatico"})
    return urllib.request.urlopen(r, timeout=30)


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
        if r.get("solo") and p not in r["solo"] or p in (r.get("fuera") or []) or not r.get("solo") and SOBRA.search(p) and not (
                r.get("con_npz") and p.endswith(".npz")):
            continue
        if not r.get("solo") and p.endswith((".bin", ".pt", ".pth")) and any(n.endswith(".safetensors") for n in nombres) and "model" in p.lower():
            continue                                 # los mismos pesos, en el formato viejo
        lfs = f.get("lfs") or {}
        if not lfs.get("oid"):                       # los chicos no traen su sha256: se bajan aquí y se saca (al ponerlos se comprueba igual que los grandes)
            import hashlib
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
    propias = {p["id"]: p for p in json.load(open(os.path.join(PROG, "config", "ia.json"), encoding="utf-8"))["paquetes"]}

    def una(r):
        if r["id"] in ("motor_cuda", "motor_cpu", "motor_voz"):
            p = propias["motor_voz" if r["id"] == "motor_voz" else "motor"]
            q = {"zips": [p["variantes"]["win-cpu" if r["id"] == "motor_cpu" else "win-cuda"]]}
        elif r["id"].startswith("llama_cpp"):
            q = de_llama(r)
        elif r["origen"].startswith(HF):
            q = de_hf(r)
        elif r["id"] == "lr_asd":                    # (el código y su modelo, de GitHub, en el commit que se probó)
            q = {"cerrado": "sale de " + r["origen"]}
        else:
            q = {"cerrado": "sale de " + r["origen"]}
        return dict({"id": r["id"], "nombre": r["nombre"], "para": r["para"], "licencia": r["licencia"], "de_quien": r["de_quien"], "origen": r["origen"], "carpeta": r["carpeta"],
                     "en": [n for n in r["en"] if n.startswith("w")]}, **q)
    with ThreadPoolExecutor(8) as ex:
        return list(ex.map(una, recetas))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ias = hacer()
    for i in ias:
        n = sum(a["tam"] for a in i.get("archivos") or i.get("zips") or [])
        print("%-22s %6.2f GB  %-28s %s%s" % (i["id"], n / 1e9, ",".join(i["en"]), "%d archivos" % len(i.get("archivos") or i.get("zips") or []),
                                               "  ** " + i["cerrado"] if i.get("cerrado") else ""))
    for n in ("w0", "w4", "w6", "w10", "w12"):
        print(n, "%.1f GB" % (sum(a["tam"] for i in ias if n in i["en"] and not i.get("cerrado") for a in i.get("archivos") or i.get("zips") or []) / 1e9))
    if "--mirar" not in sys.argv:
        with open(SALE, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"formato": 1, "base": json.load(open(os.path.join(PROG, "config", "ia.json"), encoding="utf-8"))["base"], "ias": ias}, f, ensure_ascii=False, indent=1)
        print("escrito", SALE)
        # y al instalador, cuántas son y cuánto ocupan en cada equipo: lo dice en su primera pantalla, antes de copiar nada
        import ia_origen
        dice = ";".join("%s=%d,%d" % (n, len(v), sum(ia_origen.ocupa(i) for i in v)) for n in ("w0", "w4", "w6", "w10", "w12") for v in [[i for i in ias if n in i["en"] and not i.get("cerrado")]])
        cs = os.path.join(PROG, "compilar", "windows", "Instalador.cs")
        with open(cs, encoding="utf-8-sig", newline="") as f:
            t = f.read()
        t2 = re.sub(r'(IAS_DE_INTERNET = ")[^"]*(")', lambda m: m.group(1) + dice + m.group(2), t)
        if t2 != t:
            with open(cs, "w", encoding="utf-8-sig" if open(cs, "rb").read(3) == b"\xef\xbb\xbf" else "utf-8", newline="") as f:
                f.write(t2)
        print("al instalador:", dice)

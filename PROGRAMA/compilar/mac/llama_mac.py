# -*- coding: utf-8 -*-
"""
llama_mac.py - (25-dic) El motor de la IA grande (Gemma 4 12B en GGUF) para Mac: llama.cpp con Metal, el que publica ggml-org y de la MISMA
version que el de Windows (DATOS/ia/llama_cpp/<version>). Comprueba su sha256, le quita la carpeta de dentro y lo anota en el manifiesto
(PROGRAMA/config/ia.json) como un motor mas, igual que compilar/ia/preparar_ia.py con los otros. NO publica nada: lo corre el flujo «Motores
de IA» en su copia del repositorio.

    python3 PROGRAMA/compilar/mac/llama_mac.py <carpeta de las piezas>

Al subir la version en Windows (mapa id=ia-descarga), cambiar aqui VERSION y SHA256 (el «digest» que da GitHub en esa publicacion).
"""
import hashlib
import json
import os
import sys
import tarfile
import tempfile
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
MANIFIESTO = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "config", "ia.json")
VERSION = "b13435"
SHA256 = "b8fc9481304339d3cc5f65765c15a586ac23685a889e7f1c0d72a2e3218240b4"
URL = "https://github.com/ggml-org/llama.cpp/releases/download/%s/llama-%s-bin-macos-arm64.tar.gz" % (VERSION, VERSION)
NOMBRE = "llama_cpp-mac-arm64.tar.gz"


def sha(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    piezas = os.path.abspath(sys.argv[1])
    os.makedirs(piezas, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="llama_") as tmp:
        bajado, suelto = os.path.join(tmp, "bajado.tar.gz"), os.path.join(tmp, "suelto")
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "TrailerAutomatico"}), timeout=120) as r, \
                open(bajado, "wb") as f:
            for b in iter(lambda: r.read(1 << 20), b""):
                f.write(b)
        if sha(bajado) != SHA256:
            sys.exit("llama.cpp %s: no coincide su sha256" % VERSION)
        with tarfile.open(bajado) as t:
            t.extractall(suelto, filter="data")
        raiz = next((c for c, _, fs in os.walk(suelto) if "llama-server" in fs), None)
        if not raiz:
            sys.exit("llama.cpp %s: no trae llama-server" % VERSION)
        dest = os.path.join(piezas, NOMBRE)
        with tarfile.open(dest, "w:gz", compresslevel=6) as t:
            for n in sorted(os.listdir(raiz)):                      # sin la carpeta de dentro: llama_cpp/<version>/llama-server
                t.add(os.path.join(raiz, n), arcname=n)
        print("llama.cpp %s: %d archivos" % (VERSION, len(os.listdir(raiz))))
    with open(MANIFIESTO, encoding="utf-8") as f:
        m = json.load(f)
    p = next((x for x in m["paquetes"] if x["id"] == "llama_cpp"), None)
    if p is None:
        p = {"id": "llama_cpp"}
        m["paquetes"].append(p)
    p.update(que="Motor de la IA grande (llama.cpp)", carpeta="llama_cpp/" + VERSION, licencia="MIT")
    tam, huella = os.path.getsize(dest), sha(dest)
    p.setdefault("variantes", {})["mac-arm64"] = {
        "archivo": NOMBRE, "formato": "tar.gz", "tam": tam, "sha256": huella,
        "fuentes": [{"partes": [{"url": NOMBRE, "tam": tam, "sha256": huella}]}]}
    with open(MANIFIESTO, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("%s · %.1f MB · anotado en el manifiesto" % (NOMBRE, tam / 1e6))


if __name__ == "__main__":
    main()

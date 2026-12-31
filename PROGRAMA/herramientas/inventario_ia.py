# -*- coding: utf-8 -*-
"""
inventario_ia.py - Qué IA tiene el programa DE VERDAD: lo que hay en el disco, lo que nombra el código, lo que baja a
los clientes y para qué sirve cada una. Solo lee; no carga ningún modelo ni toca la tarjeta.

(21-dic, la persona: «prepárame un plan para mejorar todas las IA y agregar más… aplica todo») El listado hecho a mano
se quedó corto: las IA están repartidas entre `ia_propia.HF`, `config/ia.json`, las carpetas de DATOS/ia y los modelos
ONNX de `recursos/modelos`, y varias estaban bajadas sin que nada las usara. Esto lo saca todo de su sitio, sin tabla
que mantener.

    python PROGRAMA/herramientas/inventario_ia.py              la tabla (una línea por IA)
    python PROGRAMA/herramientas/inventario_ia.py <nombre>     una IA: dónde la nombra el código (archivo:línea)
    python PROGRAMA/herramientas/inventario_ia.py --json       lo mismo en JSON

Estados:  EN USO (el código la nombra y está en el disco) · SIN CONECTAR (está en el disco y el código no la nombra)
          · FALTA AQUÍ (el código o las descargas la nombran y no está). «clientes» = va en las descargas del programa.
"""
import ast
import json
import os
import re
import sys
from pathlib import Path

PROG = Path(__file__).resolve().parents[1]
CODIGO = ("analisis", "armado", "entrega", "nucleo", "interfaz", "compilar")
# cómo llama el mapa a lo que en el disco tiene otro nombre (solo para dar con su «para qué»)
ALIAS = {"da3_mono_large": "Depth Anything 3", "lr_asd": "LR-ASD", "pe_core": "PE-Core", "melbandroformer": "RoFormer",
         "matanyone2": "MatAnyone", "sam3": "SAM 3", "xclip_grande": "X-CLIP", "xclip_grande_16": "X-CLIP",
         "xclip_k600": "X-CLIP", "videoprism_lvt": "VideoPrism", "deepfilternet": "DeepFilterNet",
         "siglip_grande": "SigLIP 2 grande", "siglip_gigante": "SigLIP 2 gigante", "clip_bigg": "CLIP bigG", "sam21_grande": "SAM 2.1", "siglip": "SigLIP 2", "dinov3_grande": "DINOv3 grande", "dinov3": "DINOv3",
         "florence_grande": "Florence-2 grande", "florence": "Florence-2", "whisper_grande": "Whisper large-v3",
         "gemma_12b": "12B", "gemma_12b_qat": "12B", "gemma": "E4B", "gemma_chica": "E2B", "transnetv2": "TransNetV2",
         "wavlm": "WavLM", "clip": "CLIP",
         "voz_isolator_v15": "Voice Isolator", "voz_isolator_v1": "Voice Isolator", "cohere_transcribe_2": "Cohere Transcribe",
         "nemotron3_diarization": "Nemotron 3", "voz_reuse": "RE-USE", "voz_reuse_risa": "RE-USE",
         "pe_a_frame_large": "PE-A-Frame"}


def raices():
    """Las carpetas de datos donde puede haber IA: la del código y la del programa instalado."""
    sys.path.insert(0, str(PROG / "nucleo"))
    import rutas
    return [("código", PROG / "datos"), ("instalado", Path(rutas.datos_instalado()))]


def _gb(carpeta):
    total = 0
    for raiz, _, archivos in os.walk(carpeta):
        for f in archivos:
            try:
                total += os.path.getsize(os.path.join(raiz, f))
            except OSError:
                pass
    return total / 2 ** 30


def en_disco():
    """{nombre: {"código": GB, "instalado": GB, "clase": modelos|gguf|motor|onnx}}"""
    out = {}
    for donde, raiz in raices():
        for clase, sub in (("modelos", "ia/modelos"), ("gguf", "ia/gguf"), ("motor", "ia/llama_cpp")):
            carpeta = raiz / sub
            if carpeta.is_dir():
                for d in sorted(carpeta.iterdir()):
                    if d.is_dir():
                        out.setdefault(d.name, {"clase": clase})[donde] = _gb(d)
    onnx = PROG / "recursos" / "modelos"
    if onnx.is_dir():
        for d in sorted(onnx.iterdir()):
            out.setdefault(d.stem if d.is_file() else d.name, {"clase": "onnx"})["código"] = (
                _gb(d) if d.is_dir() else d.stat().st_size / 2 ** 30)
    return out


def de_hugging_face():
    """{clave: repo} de `ia_propia.HF`, leído sin importar el módulo."""
    arbol = ast.parse((PROG / "nucleo" / "ia_propia.py").read_text(encoding="utf-8"))
    for n in arbol.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "HF" for t in n.targets):
            return {k: v[0].replace("models--", "").replace("--", "/") for k, v in ast.literal_eval(n.value).items()}
    return {}


def de_descargas():
    """{carpeta o id: paquete} de config/ia.json: lo que el programa baja solo en cualquier equipo."""
    try:
        paquetes = json.loads((PROG / "config" / "ia.json").read_text(encoding="utf-8")).get("paquetes", [])
    except (OSError, ValueError):
        return {}
    return {str(p.get("carpeta") or p.get("id")).split("/")[-1]: p for p in paquetes}


def _fuentes():
    out = {}
    for carpeta in CODIGO:
        for p in (PROG / carpeta).rglob("*.py"):
            try:
                out[p.relative_to(PROG).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
    return out


def usos(nombre, fuentes):
    """[(archivo, línea, texto)] donde el código nombra esa IA: entre comillas o tras «modelos/»."""
    n = re.escape(nombre)
    # un nombre largo (el de un .onnx, «florence_grande») vale dentro de cualquier texto («x/enet_b0_8_best_vgaf.onnx»);
    # uno corto («clip», «motor») solo entero, o saldría en medio mundo
    patron = re.compile((r"[\"'][^\"'\n]*%s[^\"'\n]*[\"']" % n) if len(nombre) >= 9 else
                        (r"[\"']%s[\"']|modelos[\\/]+%s\b" % (n, n)))
    out = []
    for archivo, texto in fuentes.items():
        if archivo.endswith("ia_propia.py") and nombre in texto and not patron.search(texto.split("class Cancelado")[-1]):
            continue                                   # solo su fila en la lista HF: eso no es usarla
        for i, linea in enumerate(texto.splitlines(), 1):
            if patron.search(linea) and not linea.lstrip().startswith("#"):
                out.append((archivo, i, linea.strip()[:110]))
    return out


def para_que(nombre, temas):
    """«tema: título» de la regla vigente (o la nota más nueva) del mapa que habla de esa IA."""
    patron = re.compile(re.escape(ALIAS.get(nombre, nombre)).replace(r"\ ", r"[\s-]*"), re.I)
    for campo in ("vigente", "notas"):
        for t in temas:
            for texto in reversed(t.get(campo, [])):
                if patron.search(texto):
                    m = re.match(r"\*\*(.+?)\*\*", texto)
                    return "%s: %s" % (t["id"], (m.group(1) if m else " ".join(texto.split()))[:70])
    return ""


def inventario():
    disco, hf, bajan, fuentes = en_disco(), de_hugging_face(), de_descargas(), _fuentes()
    try:
        temas = json.loads((PROG / "docs" / "mapa.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        temas = []
    filas = []
    motores = sorted(n for n, d in disco.items() if d["clase"] == "motor" and re.match(r"b\d+$", n))
    for nombre in sorted(set(disco) | set(hf) | set(bajan)):
        d = disco.get(nombre, {})
        u = usos(nombre, fuentes)
        if motores and nombre == motores[-1]:          # el llama.cpp más nuevo: el código lo elige por la carpeta
            u = [("analisis/vision_ia.py", 0, "el motor llama.cpp más nuevo se elige solo")]
        hay = "código" in d or "instalado" in d
        archivos = sorted({a for a, _, _ in u}, key=lambda a: -sum(1 for x in u if x[0] == a))
        filas.append({
            "nombre": nombre, "clase": d.get("clase", "modelos"),
            "gb_codigo": round(d.get("código", 0), 1), "gb_instalado": round(d.get("instalado", 0), 1),
            "estado": "EN USO" if (u and hay) else "SIN CONECTAR" if hay else "FALTA AQUÍ",
            "clientes": nombre in bajan, "licencia": (bajan.get(nombre) or {}).get("licencia", ""),
            "repo": hf.get(nombre, ""), "usada_por": [a.split("/")[-1] for a in archivos[:3]], "usos": u,
            "para_que": (bajan.get(nombre) or {}).get("que") or para_que(nombre, temas)})
    return filas


def tabla(filas):
    out = ["%-17s %-12s %5s %5s %-3s %-34s %s" % ("IA", "estado", "inst", "cód", "cli", "la usa", "para qué")]
    for f in sorted(filas, key=lambda f: (f["estado"] != "EN USO", f["estado"], f["nombre"])):
        out.append("%-17s %-12s %5s %5s %-3s %-34s %s" % (
            f["nombre"][:17], f["estado"], f["gb_instalado"] or "-", f["gb_codigo"] or "-", "sí" if f["clientes"] else "no",
            ", ".join(f["usada_por"])[:34] or "-", f["para_que"][:78]))
    n = {e: sum(1 for f in filas if f["estado"] == e) for e in ("EN USO", "SIN CONECTAR", "FALTA AQUÍ")}
    gb = sum(f["gb_instalado"] for f in filas), sum(f["gb_instalado"] for f in filas if f["estado"] == "SIN CONECTAR")
    out.append("%d IA: %d en uso, %d sin conectar (%.1f GB), %d faltan aquí · %.1f GB en el instalado · a los clientes: %d"
               % (len(filas), n["EN USO"], n["SIN CONECTAR"], gb[1], n["FALTA AQUÍ"], gb[0],
                  sum(1 for f in filas if f["clientes"])))
    return "\n".join(out)


def main(args):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    filas = inventario()
    if "--json" in args:
        print(json.dumps([{k: v for k, v in f.items() if k != "usos"} for f in filas], ensure_ascii=False, indent=1))
    elif args:
        f = next((f for f in filas if f["nombre"] == args[0]), None)
        if f is None:
            print("No hay IA «%s». Hay: %s" % (args[0], ", ".join(x["nombre"] for x in filas)))
            return
        print("%s · %s · instalado %s GB · código %s GB · clientes: %s · %s\n%s" % (
            f["nombre"], f["estado"], f["gb_instalado"], f["gb_codigo"], "sí" if f["clientes"] else "no", f["repo"],
            f["para_que"]))
        print("\n".join("  %s:%d  %s" % x for x in f["usos"][:30]) or "  (el código no la nombra)")
    else:
        print(tabla(filas))


if __name__ == "__main__":
    main(sys.argv[1:])

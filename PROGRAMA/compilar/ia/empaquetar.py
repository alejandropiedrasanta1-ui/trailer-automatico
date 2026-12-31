# -*- coding: utf-8 -*-
"""
empaquetar.py - Hace la carpeta IA que va junto a los instaladores: TODAS las IA en piezas de menos de 1,9 GB, su índice firmado, el
resumen que leen las ventanas y los avisos de licencia. Quien las pone en cada equipo es nucleo/paquete_ia.py; el trato entre los dos y
las ventanas, en compilar/CONTRATO_IAS.md. No sube nada a ningún sitio.

    python PROGRAMA/compilar/ia/empaquetar.py lista                     qué lleva la receta y qué está hecho
    python PROGRAMA/compilar/ia/empaquetar.py hacer [id id ...]         las piezas que falten (o solo esas IA) y el índice
    python PROGRAMA/compilar/ia/empaquetar.py hacer --otra-vez id       esa IA de nuevo, aunque ya esté hecha
    python PROGRAMA/compilar/ia/empaquetar.py comprobar [id ...]        relee cada pieza: su sha256 y el de cada archivo que forman
    python PROGRAMA/compilar/ia/empaquetar.py limpiar                   borra de la carpeta IA las piezas que ya no nombra el índice
    python PROGRAMA/compilar/ia/empaquetar.py publicar                  qué falta subir a internet y con qué orden; NO sube nada
    python PROGRAMA/compilar/ia/empaquetar.py publicar --subir          lo sube (solo cuando la persona lo diga en el momento)
    python PROGRAMA/compilar/ia/empaquetar.py mini <carpeta>            un paquete de mentira de 14 MB en <carpeta>/IA, para probar la
                                                                        instalación donde no caben 48 GB (las Mac de GitHub)
    --en <carpeta>   dónde se arma (D:/TRAILER PAQUETE IA; ahí, la carpeta IA lista para poner junto al .exe o al .dmg)

Sumar una IA: una entrada en RECETA y `hacer <id>`; las demás no se tocan. Cada IA sale tal cual de su repositorio oficial salvo que diga
fp16 (los pesos de 32 bits pasan a 16: es la misma cuenta que ya hace el programa al cargarlas en la tarjeta) o venga de una copia
aligerada (herramientas/aligerar_ia.py). Las licencias van en AVISOS_IA.txt; una que no deje repartirse en un programa de pago no entra.
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(os.path.dirname(AQUI))
sys.path.insert(0, os.path.join(PROGRAMA, "nucleo"))
sys.path.insert(1, os.path.join(PROGRAMA, "herramientas"))
sys.path.insert(2, AQUI)
INDICE = os.path.join(PROGRAMA, "recursos", "ia", "paquete.json")
BASE = "https://github.com/alejandropiedrasanta1-ui/trailer-automatico-releases/releases/download/ia-2/"
EN = "D:/TRAILER PAQUETE IA"
PIEZA = 1_880_000_000
BLOQUE = 8 << 20
LOCAL = os.environ.get("LOCALAPPDATA") or ""
RAICES = [os.path.join(PROGRAMA, "datos", "ia"), os.path.join(LOCAL, "TrailerAutomatico", "ia")]

HF = "https://huggingface.co/"
# En qué equipos se pone cada una (los niveles, en nucleo/paquete_ia.nivel): las piezas van todas en la carpeta IA; se copian solo las que
# ese equipo puede mover
WIN, MAC = ["w0", "w4", "w6", "w10", "w12"], ["m8", "m16", "m24"]
TODOS, TARJETA = WIN + MAC, ["w6", "w10", "w12", "m16", "m24"]
NORMAL, GRANDE = ["w10", "w12", "m16", "m24"], ["w12", "m24"]
# (31-dic) «w16» no es un equipo aparte: es w12 con 15 GB de video o más (paquete_ia.niveles), donde caben las dos gigantes juntas
MUY_GRANDE = ["w16"]
# el oído (earshot, MIT) va dentro del motor, sin sus muestras de batería ni lo de hacer sonidos, que aquí no se usan
OIDO_WIN = {"python/Lib/site-packages/earshot": "trabajo/oido/earshot",
            "python/Lib/site-packages/earshot-1.0.0.dist-info": "trabajo/oido/earshot-1.0.0.dist-info"}
SIN_FFMPEG = "python/Lib/site-packages/cv2/opencv_videoio_ffmpeg"          # los videos los abre el ffmpeg del programa; este no se usa
SITIO_MAC = "python/lib/python3.14/site-packages"
PYAV_VACIO = __import__("preparar_ia").PYAV_VACIO
# con qué se abre cada motor la primera vez, al ponerlo (paquete_ia._estrenar)
ARRANCA = {"motor": ["-I", "-c", "import torch, transformers, torchvision, scipy; from transformers import CLIPModel, CLIPProcessor"],
           "motor_voz": ["-I", "-c", "import faster_whisper"], "llama_cpp/b13435": ["--version"]}
# id · nombre y para qué (los lee la persona en la ventana) · licencia · de_quien · origen (repositorio) · rev (su revisión) · en ·
# carpeta (dentro de DATOS/ia) · de (de dónde sale en esta PC: dentro de datos/ia del código o del programa instalado, «hf:<repo>» de la caché
# de Hugging Face, o una ruta; si no, = carpeta) · fp16 = sus pesos a 16 bits · solo = estos archivos y ya · fuera = estos no · mas = otras
# carpetas que van dentro {subcarpeta: de} · nombres = cambia de nombre {antes: ahora} · tambien = si el equipo ya la tiene así, no se pone
RECETA = [
    # los motores: hacen andar a las demás (se arman con preparar_ia.py; los de Mac, en GitHub: .github/workflows/ia_motores.yml)
    dict(id="motor_cuda", nombre="PyTorch", para="hace andar a las demás", licencia="BSD-3-Clause", de_quien="PyTorch, NVIDIA, Hugging Face y otros",
         origen="https://pytorch.org", en=["w4", "w6", "w10", "w12"], carpeta="motor", motor="trabajo/win/cuda", mas=OIDO_WIN,
         # cuSPARSELt no dice en ningún sitio que se pueda repartir (las demás de NVIDIA, sí: su contrato las nombra una a una) y PyTorch solo
         # la usa para redes a la mitad; cusolverMg es para varias tarjetas. 310 MB menos
         fuera=["python/Lib/site-packages/nvidia/cusparselt/", "python/Lib/site-packages/nvidia_cusparselt",
                "python/Lib/site-packages/nvidia/cu13/bin/x86_64/cusolverMg", SIN_FFMPEG]),
    dict(id="motor_cpu", nombre="PyTorch", para="hace andar a las demás", licencia="BSD-3-Clause", de_quien="PyTorch, Hugging Face y otros",
         origen="https://pytorch.org", en=["w0"], carpeta="motor", motor="trabajo/win/cpu", mas=OIDO_WIN, fuera=[SIN_FFMPEG]),
    dict(id="motor_mac", nombre="PyTorch", para="hace andar a las demás", licencia="BSD-3-Clause", de_quien="PyTorch, Hugging Face y otros",
         origen="https://pytorch.org", en=MAC, carpeta="motor", motor="trabajo/mac/motor-mac-arm64.tar.gz.p00",
         mas={SITIO_MAC: "trabajo/mac/sitio", SITIO_MAC + "/earshot": "trabajo/oido/earshot",
              SITIO_MAC + "/earshot-1.0.0.dist-info": "trabajo/oido/earshot-1.0.0.dist-info"},
         # el OpenCV de PyPI para Mac trae dentro x264 y x265 (GPL): el suyo lo arma compilar/mac/opencv_mac.sh. Sin él, en Mac falta LR-ASD
         fuera=[SITIO_MAC + "/cv2/", SITIO_MAC + "/opencv_"]),
    dict(id="motor_voz", nombre="faster-whisper", para="hace andar a las que oyen", licencia="MIT", de_quien="SYSTRAN y OpenNMT",
         origen="https://github.com/SYSTRAN/faster-whisper", en=WIN, carpeta="motor_voz", motor="trabajo/win/voz"),
    # (el de Mac se armó en GitHub con PyAV, que trae x264 y x265, GPL: aquí se le quita, como a los de Windows)
    dict(id="motor_voz_mac", nombre="faster-whisper", para="hace andar a las que oyen", licencia="MIT", de_quien="SYSTRAN y OpenNMT",
         origen="https://github.com/SYSTRAN/faster-whisper", en=MAC, carpeta="motor_voz", motor="trabajo/mac/motor_voz-mac-arm64.tar.gz.p00",
         fuera=[SITIO_MAC + "/av/", SITIO_MAC + "/av-", SITIO_MAC + "/av."], escribe={SITIO_MAC + "/av.py": PYAV_VACIO}),
    dict(id="llama_cpp", nombre="llama.cpp", para="hace andar a las que miran", licencia="MIT", de_quien="ggml-org",
         origen="https://github.com/ggml-org/llama.cpp", rev="b13435", en=["w6", "w10", "w12"], carpeta="llama_cpp/b13435", motor="de:llama_cpp/b13435"),
    dict(id="llama_cpp_mac", nombre="llama.cpp", para="hace andar a las que miran", licencia="MIT", de_quien="ggml-org",
         origen="https://github.com/ggml-org/llama.cpp", rev="b13435", en=["m16", "m24"], carpeta="llama_cpp/b13435", motor="trabajo/mac/llama_cpp-mac-arm64.tar.gz"),
    # las que miran
    dict(id="gemma_12b_qat", nombre="Gemma 4 12B", para="mira y describe cada toma", licencia="Apache-2.0", de_quien="Google (GGUF de Unsloth)",
         origen=HF + "unsloth/gemma-4-12B-it-qat-GGUF", rev="980b060c40a8", en=GRANDE, carpeta="gguf/gemma_12b_qat",
         solo=["gemma-4-12B-it-qat-UD-Q4_K_XL.gguf", "mmproj-BF16.gguf", "acelerador/mtp-gemma-4-12B-it.gguf"]),
    dict(id="siglip_grande", nombre="SigLIP 2 grande", para="busca cada momento por su nombre", licencia="Apache-2.0", de_quien="Google",
         origen=HF + "google/siglip2-so400m-patch14-384", rev="e8e487298228", en=NORMAL, carpeta="modelos/siglip_grande", fp16=True),
    # (31-dic, mejora 3306) miran juntas; con menos tarjeta sigue SigLIP 2 grande, que además queda para las acciones
    dict(id="siglip_gigante", nombre="SigLIP 2 gigante", para="reconoce cada momento con más acierto", licencia="Apache-2.0", de_quien="Google",
         origen=HF + "google/siglip2-giant-opt-patch16-384", rev="a713301b", en=MUY_GRANDE, carpeta="modelos/siglip_gigante", fp16=True),
    # su repositorio no trae el índice de los dos pedazos de sus pesos: sale de clip_bigg_index.json (hecho con sus cabeceras)
    dict(id="clip_bigg", nombre="CLIP bigG", para="reconoce cada momento y lo bonito", licencia="MIT", de_quien="LAION",
         origen=HF + "laion/CLIP-ViT-bigG-14-laion2B-39B-b160k", rev="743c27bd", en=MUY_GRANDE, carpeta="modelos/clip_bigg", fp16=True),
    dict(id="siglip", nombre="SigLIP 2", para="busca los momentos", licencia="Apache-2.0", de_quien="Google",
         origen=HF + "google/siglip2-base-patch16-224", rev="75de2d55ec2d", en=TODOS, carpeta="modelos/siglip", fp16=True),
    dict(id="clip", nombre="CLIP", para="puntúa lo bonito de cada cuadro", licencia="MIT", de_quien="OpenAI",
         origen=HF + "openai/clip-vit-large-patch14", rev="32bd64288804", en=TODOS, carpeta="modelos/clip", fp16=True),
    dict(id="videoprism_lvt", nombre="VideoPrism", para="entiende lo que hacen", licencia="Apache-2.0", de_quien="Google DeepMind",
         origen=HF + "google/videoprism-lvt-large-f8r288", rev="03900b4ecc0b278b30abdc5953c575bb5f083865", en=GRANDE, carpeta="modelos/videoprism_lvt", fp16=True),
    dict(id="xclip_grande", nombre="X-CLIP grande", para="reconoce cada acción", licencia="MIT", de_quien="Microsoft",
         origen=HF + "microsoft/xclip-large-patch14", rev="a9dd1429a16c", en=NORMAL, carpeta="modelos/xclip_grande", fp16=True),
    dict(id="dinov3_grande", nombre="DINOv3", para="ve si es el mismo sitio y ángulo", licencia="DINOv3 License", de_quien="Meta",
         origen=HF + "facebook/dinov3-vitl16-pretrain-lvd1689m", rev="ea8dc2863c51", en=NORMAL, carpeta="modelos/dinov3_grande", fp16=True),
    dict(id="florence_grande", nombre="Florence-2 grande", para="describe las fotos con detalle", licencia="MIT", de_quien="Microsoft",
         origen=HF + "florence-community/Florence-2-large", rev="4271c66b88cd", en=GRANDE, carpeta="modelos/florence_grande"),
    dict(id="florence", nombre="Florence-2", para="describe las fotos", licencia="MIT", de_quien="Microsoft",
         origen=HF + "florence-community/Florence-2-base", rev="00921df66db7", en=TODOS, carpeta="modelos/florence"),
    dict(id="da3_mono_large", nombre="Depth Anything 3", para="da profundidad a las fotos", licencia="Apache-2.0", de_quien="ByteDance",
         origen=HF + "depth-anything/DA3MONO-LARGE", rev="f465978e618d", en=TODOS, carpeta="modelos/da3_mono_large", fp16=True, mas={"libs": "libs_da3"}),
    dict(id="dfine_x", nombre="D-FINE X", para="encuentra a cada persona entera", licencia="Apache-2.0", de_quien="Peterande y USTC",
         origen=HF + "ustc-community/dfine-xlarge-obj2coco", rev="15f18d917ead", en=TARJETA, carpeta="modelos/dfine_x", de="prueba_ligera/dfine_x",
         cambio="Pesos pasados de 32 a 16 bits por Tráiler automático (herramientas/aligerar_ia.py)."),
    dict(id="vitpose_large", nombre="ViTPose++", para="ve cabezas, hombros y manos", licencia="Apache-2.0", de_quien="USYD",
         origen=HF + "usyd-community/vitpose-plus-large", rev="e211df377e49", en=TARJETA, carpeta="modelos/vitpose_large", de="prueba_ligera/vitpose_large",
         cambio="Solo su experto de personas, y los pesos de 32 a 16 bits, por Tráiler automático (herramientas/aligerar_ia.py)."),
    dict(id="sam21_tiny", nombre="SAM 2.1", para="sigue a la festejada", licencia="Apache-2.0", de_quien="Meta",
         origen=HF + "facebook/sam2.1-hiera-tiny", rev="de431c404385", en=TARJETA, carpeta="modelos/sam21_tiny", de="hf:facebook/sam2.1-hiera-tiny"),
    dict(id="sam21_grande", nombre="SAM 2.1 grande", para="sigue a la festejada sin perderla", licencia="Apache-2.0", de_quien="Meta",
         origen=HF + "facebook/sam2.1-hiera-large", rev="665f8e2a", en=["w10", "w12"], carpeta="modelos/sam21_grande"),
    dict(id="lr_asd", nombre="LR-ASD", para="ve quién está hablando", licencia="MIT", de_quien="Junhua Liao",
         origen="https://github.com/Junhua-Liao/LR-ASD", en=TODOS, carpeta="modelos/lr_asd", fuera=["lr_asd.zip", "finetuning_TalkSet.model"],
         mas={"libs": "libs_asd"}, tambien=[[["modelos/lr_asd/LR-ASD-main/weight/pretrain_AVA.model", 3426337], ["libs_asd/python_speech_features/base.py", 10904]]]),
    # las que oyen
    dict(id="cohere_transcribe_2", nombre="Cohere Transcribe 2", para="escribe lo que se dice", licencia="Apache-2.0", de_quien="Cohere Labs",
         origen=HF + "CohereLabs/cohere-transcribe-2.0", rev="e7a14c47621a", en=NORMAL, carpeta="modelos/cohere_transcribe_2"),
    dict(id="whisper_grande", nombre="Whisper large-v3", para="da la segunda opinión de lo dicho", licencia="MIT", de_quien="OpenAI (convertido por Systran)",
         origen=HF + "Systran/faster-whisper-large-v3", rev="edaa852ec7e1", en=NORMAL, carpeta="modelos/whisper_grande"),
    dict(id="whisper", nombre="Whisper turbo", para="escucha rápido lo que se dice", licencia="MIT", de_quien="OpenAI (convertido por Mobius Labs)",
         origen=HF + "mobiuslabsgmbh/faster-whisper-large-v3-turbo", rev="0a363e9161cb", en=TODOS, carpeta="modelos/whisper"),
    dict(id="nemotron3_diarization", nombre="Nemotron 3", para="sabe quién habla y cuándo", licencia="OpenMDW-1.1", de_quien="NVIDIA",
         origen=HF + "nvidia/Nemotron-3-Diarization", rev="52a432672732", en=TODOS, carpeta="modelos/nemotron3_diarization"),
    dict(id="wavlm", nombre="WavLM", para="reconoce cada voz", licencia="CC-BY-SA-3.0", de_quien="Microsoft",
         origen=HF + "microsoft/wavlm-base-plus-sv", rev="feb593a6c23c", en=TODOS, carpeta="modelos/wavlm"),
    dict(id="voz_isolator_v15", nombre="Voice Isolator 1.5", para="limpia la voz de música y gente", licencia="Apache-2.0", de_quien="Inworld AI",
         origen=HF + "inworld/voice-isolator-v1.5", rev="14391577db79", en=TARJETA, carpeta="modelos/voz_isolator_v15"),
    dict(id="voz_reuse", nombre="RE-USE", para="quita el eco de la iglesia", licencia="OpenMDW-1.1", de_quien="NVIDIA",
         origen=HF + "nvidia/NVIDIA-NemotronLabs-RE-USE", rev="31f82f2efad1", en=["w6", "w10", "w12"], carpeta="modelos/voz_reuse",
         solo=["model.safetensors", "LICENSE", "README.md", "config.json"]),
    dict(id="melbandroformer", nombre="Mel-Band RoFormer", para="separa la voz de la música", licencia="MIT", de_quien="Kimberley Jensen",
         origen=HF + "KimberleyJSN/melbandroformer", rev="ac9b0614ab3c", en=NORMAL, carpeta="modelos/melbandroformer", fp16=True),
    dict(id="oido_ast", nombre="AST", para="oye aplausos, risas y vítores", licencia="BSD-3-Clause", de_quien="MIT (Yuan Gong)",
         origen=HF + "MIT/ast-finetuned-audioset-10-10-0.4593", rev="f826b80d2822", en=TODOS, carpeta="earshot/hf/models--MIT--ast-finetuned-audioset-10-10-0.4593",
         de="~/.cache/earshot/hf/models--MIT--ast-finetuned-audioset-10-10-0.4593", fuera=["f826b80d28226b62986cc218e5cec390b1096902.json"]),
    dict(id="oido_clap", nombre="CLAP", para="los oye aunque suene la música", licencia="Apache-2.0", de_quien="LAION",
         origen=HF + "laion/larger_clap_general", rev="16c8cc3159a3", en=NORMAL, carpeta="earshot/hf/models--laion--larger_clap_general",
         de="~/.cache/earshot/hf/models--laion--larger_clap_general", fuera=["16c8cc3159a3c8a31e8ff5ef1f66b0d9ab3667db.json"]),
    # las que deciden y escriben
    dict(id="d3_flash", nombre="d3 flash", para="decide viendo el movimiento", licencia="Apache-2.0", de_quien="vLLM Semantic Router (GGUF de ggml-org)",
         origen=HF + "ggml-org/vllm-d3-flash-GGUF", rev="1307737011b7", en=GRANDE, carpeta="gguf/d3_flash"),
    dict(id="d3_mini", nombre="d3 mini", para="decide viendo el movimiento", licencia="Apache-2.0", de_quien="vLLM Semantic Router (GGUF de ggml-org)",
         origen=HF + "ggml-org/vllm-d3-mini-GGUF", rev="8b29fd3b8737", en=["w6", "w10", "m16"], carpeta="gguf/d3_mini"),
    dict(id="qwen3_17b", nombre="Qwen3", para="traduce lo que ven las otras", licencia="Apache-2.0", de_quien="Alibaba (Qwen)",
         origen=HF + "Qwen/Qwen3-1.7B", rev="70d244cc86cc", en=["w6", "w10"], carpeta="modelos/qwen3_17b", de="hf:Qwen/Qwen3-1.7B",
         fuera=["model-00002-of-00002.safetensors", "model.safetensors.index.json"], nombres={"model-00001-of-00002.safetensors": "model.safetensors"},
         cambio="Sin su segundo archivo, que solo repite una matriz del primero (tie_word_embeddings)."),
]


def _gb(n):
    return ("%.2f" % (n / 1e9)).replace(".", ",")


def _sha(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(BLOQUE), b""):
            h.update(b)
    return h.hexdigest()


def _busca(de):
    """La carpeta de esta PC con eso, o None."""
    de = os.path.expanduser(de)
    if de.startswith("hf:"):
        hub = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub", "models--" + de[3:].replace("/", "--"), "snapshots")
        return next((os.path.join(hub, d) for d in sorted(os.listdir(hub))), None) if os.path.isdir(hub) else None
    for c in ([de] if os.path.isabs(de) else [os.path.join(x, *de.split("/")) for x in RAICES]):
        if os.path.isdir(c) and any(fs for _, _, fs in os.walk(c)):
            return c
    return None


def origen(r):
    return _busca(r.get("de") or r["carpeta"])


def archivos(r, carpeta=None):
    """[(ruta en la IA, archivo de aquí, bytes)]: los grandes primero, para que cambiar una ficha solo rehaga la última pieza."""
    out, fuera, solo = [], set(r.get("fuera") or []), r.get("solo")
    partes = [("", carpeta or origen(r))] + ([] if carpeta else [(k + "/", _busca(v)) for k, v in (r.get("mas") or {}).items()])
    for pre, c in partes:
        if not c:
            raise SystemExit("%s: falta en esta PC %s" % (r["id"], r.get("de") or r["carpeta"] if not pre else r["mas"][pre[:-1]]))
        for raiz, ds, fs in os.walk(c):
            ds[:] = [d for d in ds if d not in ("__pycache__", ".git", ".cache", "tests", "blobs")]
            for f in fs:
                rel = os.path.relpath(os.path.join(raiz, f), c).replace("\\", "/")
                if solo and rel not in solo or f in fuera or f.endswith((".log", ".parte", ".lock", ".metadata", ".pyc")) or f == ".gitattributes":
                    continue
                out.append((pre + (r.get("nombres") or {}).get(rel, rel), os.path.join(raiz, f), os.path.getsize(os.path.join(raiz, f))))
    faltan = [x for x in solo or [] if x not in [a[0] for a in out]]
    if faltan:
        raise SystemExit("%s: faltan %s" % (r["id"], ", ".join(faltan)))
    return sorted(out, key=lambda x: (-x[2], x[0]))


# ---------------------------------------------------------------------------------------------------- los pesos, a 16 bits
def safetensors_fp16(de, a):
    """El mismo .safetensors con lo de 32 bits en 16, de tensor en tensor (no lo carga entero). Lo que no cabe en 16 bits (más de
    65.504) se deja como estaba. Devuelve cuántos cambió y cuántos dejó."""
    import numpy as np
    with open(de, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        cab = json.loads(f.read(n))
        ini = 8 + n
        meta = cab.pop("__metadata__", None)
        orden = sorted(cab.items(), key=lambda x: x[1]["data_offsets"][0])
        nueva, pos, cambian, dejados = {}, 0, set(), 0
        for k, v in orden:
            x, z = v["data_offsets"]
            tam, tipo = z - x, v["dtype"]
            if tipo in ("F32", "F64"):
                f.seek(ini + x)
                d = np.frombuffer(f.read(tam), np.float32 if tipo == "F32" else np.float64)
                if not d.size or float(np.abs(d).max()) <= 65504.0:
                    cambian.add(k)
                    tipo, tam = "F16", d.size * 2
                else:
                    dejados += 1
            nueva[k] = {"dtype": tipo, "shape": v["shape"], "data_offsets": [pos, pos + tam]}
            pos += tam
        if meta:
            nueva["__metadata__"] = meta
        crudo = json.dumps(nueva, separators=(",", ":")).encode()
        crudo += b" " * (-len(crudo) % 8)
        with open(a, "wb") as o:
            o.write(struct.pack("<Q", len(crudo)) + crudo)
            for k, v in orden:
                x, z = v["data_offsets"]
                f.seek(ini + x)
                b = f.read(z - x)
                o.write(np.frombuffer(b, np.float32 if v["dtype"] == "F32" else np.float64).astype(np.float16).tobytes() if k in cambian else b)
    return len(cambian), dejados


def ckpt_fp16(de, a):
    """Lo mismo con un .ckpt de PyTorch: hace falta torch, y se usa el del motor recién armado."""
    import subprocess
    py = os.path.join(EN, "trabajo", "win", "cpu", "python", "python.exe")
    r = subprocess.run([py, "-I", "-c", "import sys, torch\nd = torch.load(sys.argv[1], map_location='cpu', weights_only=True)\n"
                        "d = d.get('state_dict', d)\nn = 0\nfor k, v in d.items():\n"
                        "    if v.dtype == torch.float32 and float(v.abs().max() if v.numel() else 0) <= 65504:\n        d[k] = v.half().clone(); n += 1\n"
                        "torch.save(d, sys.argv[2])\nprint(n)", de, a], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("no se pudo aligerar %s: %s" % (de, r.stderr[-300:]))
    return "%s matrices de 32 a 16 bits" % r.stdout.strip()


def aligerar(r, trabajo):
    """Una copia con los pesos a 16 bits en trabajo. Los demás archivos, igual."""
    dicho = []
    for rel, o, _ in archivos(r):
        d = os.path.join(trabajo, *rel.split("/"))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if rel.endswith(".safetensors"):
            n, no = safetensors_fp16(o, d)
            dicho.append("%s: %d matrices de 32 a 16 bits%s" % (rel, n, ", %d sin cambiar" % no if no else ""))
        elif rel.endswith(".ckpt"):
            dicho.append("%s: %s" % (rel, ckpt_fp16(o, d)))
        elif rel == "config.json":
            with open(o, encoding="utf-8") as f:
                c = json.load(f)
            for k in ("dtype", "torch_dtype"):
                if k in c:
                    c[k] = "float16"
            with open(d, "w", encoding="utf-8", newline="\n") as f:
                json.dump(c, f, ensure_ascii=False, indent=2)
        else:
            shutil.copy2(o, d)
    if not dicho:
        raise SystemExit("%s: no hay ningún .safetensors que pasar a 16 bits" % r["id"])
    return trabajo, "Pesos pasados de 32 a 16 bits por Tráiler automático (%s)." % "; ".join(dicho)


# ---------------------------------------------------------------------------------------------------------- las piezas
class _Cortador:
    """Escribe seguido y va cerrando piezas de PIEZA bytes, cada una con su sha256."""

    def __init__(self, carpeta, pid):
        self.carpeta, self.pid, self.piezas, self.f = carpeta, pid, [], None

    def escribir(self, b):
        b = memoryview(b)
        while b:
            if self.f is None:
                self.f, self.h, self.n = open(self._tmp(), "wb"), hashlib.sha256(), 0
            x = b[:PIEZA - self.n]
            self.f.write(x)
            self.h.update(x)
            self.n += len(x)
            b = b[len(x):]
            if self.n == PIEZA:
                self.cerrar()

    def _tmp(self):
        return os.path.join(self.carpeta, "%s.%d.haciendo" % (self.pid, len(self.piezas) + 1))

    def cerrar(self, **mas):
        if self.f:
            self.f.close()
            self.f = None
            self.piezas.append(dict({"tmp": self._tmp(), "tam": self.n, "sha256": self.h.hexdigest()}, **mas))

    def nombrar(self):
        self.cerrar()
        out = []
        for k, p in enumerate(self.piezas):
            tmp = p.pop("tmp")
            n = "%s.%dde%d.%s.ia" % (self.pid, k + 1, len(self.piezas), p["sha256"][:6])
            os.replace(tmp, os.path.join(self.carpeta, n))
            out.append(dict({"n": n}, **p))
        return out


def _crudo(r, lista_, destino):
    c, lista = _Cortador(destino, r["id"]), []
    for rel, ruta, tam in lista_:
        h, leidos = hashlib.sha256(), 0
        with open(ruta, "rb") as f:
            for b in iter(lambda: f.read(BLOQUE), b""):
                h.update(b)
                leidos += len(b)
                c.escribir(b)
        if leidos != tam:
            raise SystemExit("%s: %s cambió mientras se leía" % (r["id"], rel))
        lista.append([rel, tam, h.hexdigest()])
    return {"clase": "crudo", "archivos": lista, "puesto": sum(x[1] for x in lista), "piezas": c.nombrar()}


# ---------------------------------------------------------------------------------------------------------- los motores
SIN_COMPRIMIR = 2_300_000_000            # por pieza, antes de comprimir: comprimida queda por debajo de PIEZA


def _sobra(n):
    """Lo de un motor que no hace falta para usarlo: lo de compilar, las pruebas, pip."""
    p = n.lower().split("/")
    return ("__pycache__" in p or n.endswith((".pyc", ".pdb", ".pyi", ".lib", ".haciendo")) or "tests" in p or n.startswith("python/Scripts/")
            or any(x in ("pip", "pkgconfig", "man", "idlelib", "ensurepip", "tkinter", "lib2to3", "turtledemo") or x.startswith("pip-") for x in p)
            or "/torch/include/" in "/" + n or "/torch/test/" in "/" + n)


def _miembros(r, en):
    """[(nombre, modo, enlace o None, función que da sus bytes, tamaño)] de un motor: de una carpeta (Windows) o del .tar.gz de Mac."""
    de = r["motor"]
    out = []
    if de.endswith((".tar.gz", ".p00")):
        import tarfile
        with tarfile.open(os.path.join(en, *de.split("/")), "r|gz") as t:      # de una pasada: volver atrás en un .gz es leerlo entero otra vez
            for m in t:
                if m.isreg() or m.issym():
                    b = t.extractfile(m).read() if m.isreg() else b""
                    out.append((m.name[2:] if m.name.startswith("./") else m.name, m.mode, m.linkname if m.issym() else None, (lambda b=b: b), m.size))
    else:
        c = _busca(de[3:]) if de.startswith("de:") else os.path.join(en, *de.split("/"))
        if not c or not os.path.isdir(c):
            raise SystemExit("%s: no está armado (%s)" % (r["id"], de))
        for raiz, _, fs in os.walk(c):
            for f in fs:
                ruta = os.path.join(raiz, f)
                out.append((os.path.relpath(ruta, c).replace("\\", "/"), 0o644, None, (lambda ruta=ruta: open(ruta, "rb").read()),
                            os.path.getsize(ruta)))
    for pre, de in (r.get("mas") or {}).items():             # lo que se le suma: ruedas abiertas, el código del oído…
        c = _busca(de) or os.path.join(en, *de.split("/"))
        if not os.path.isdir(c):
            raise SystemExit("%s: falta %s" % (r["id"], de))
        for raiz, _, fs in os.walk(c):
            for f in fs:
                ruta = os.path.join(raiz, f)
                rel = os.path.relpath(ruta, c).replace("\\", "/")
                if not any(rel.startswith(x) for x in r.get("mas_fuera") or []):
                    out.append((pre + "/" + rel, 0o644, None, (lambda ruta=ruta: open(ruta, "rb").read()), os.path.getsize(ruta)))
    for n, texto in (r.get("escribe") or {}).items():
        out = [x for x in out if x[0] != n] + [(n, 0o644, None, (lambda b=texto.encode(): b), len(texto.encode()))]
    out = [x for x in out if not _sobra(x[0]) and (x[0] in (r.get("escribe") or {}) or not any(x[0].startswith(q) for q in r.get("fuera") or []))]
    if len({x[0].lower() for x in out}) != len(out):
        vistos = set()
        raise SystemExit("%s: repetidos: %s" % (r["id"], [x[0] for x in out if x[0].lower() in vistos or vistos.add(x[0].lower())][:5]))
    return sorted(out, key=lambda x: x[0])


def _con_compilado(ms):
    """Cada .py de un motor, con su .pyc detrás: la primera vez que se abría, compilarlos (y que el antivirus los mirara) eran 100 s, y el
    programa espera 120. «Sin comprobar»: valen sin mirar la fecha del .py. (Los de Windows valen en Mac: el mismo Python 3.14.)"""
    import importlib._bootstrap_external as b
    import importlib.util
    if sys.version_info[:2] != (3, 14):
        raise SystemExit("los .pyc de los motores piden hacerlos con Python 3.14")
    for nombre, modo, enlace, lee, tam in ms:
        yield nombre, modo, enlace, lee, tam
        if enlace or not nombre.endswith(".py"):
            continue
        fuente = lee()
        try:
            codigo = compile(fuente, nombre, "exec", dont_inherit=True)
        except (SyntaxError, ValueError):                    # plantillas y ejemplos que no son Python de verdad
            continue
        d, f = os.path.split(nombre)
        x = bytes(b._code_to_hash_pyc(codigo, importlib.util.source_hash(fuente), False))
        yield "%s/__pycache__/%s.cpython-314.pyc" % (d, f[:-3]), 0o644, None, (lambda x=x: x), len(x)


class _Sale:
    """A donde escribe zstd: el cortador, sin dejarle partir (cada pieza de un motor se abre sola)."""

    def __init__(self, c):
        self.c = c

    def write(self, b):
        self.c.escribir(b)
        if len(b) and self.c.f is None:
            raise SystemExit("una pieza de motor pasó de %d bytes: baja SIN_COMPRIMIR" % PIEZA)
        return len(b)

    def flush(self):
        pass


def _motor(r, en, destino):
    import io
    import tarfile
    from compression import zstd
    from compression.zstd import CompressionParameter as P
    c, puestos, van, total = _Cortador(destino, r["id"]), [], 0, 0
    z = t = None

    def cierra():
        t.close()
        z.close()
        c.cerrar()
    import warnings
    warnings.simplefilter("ignore")                          # (avisos de código ajeno al compilarlo)
    for nombre, modo, enlace, lee, tam in _con_compilado(_miembros(r, en)):
        if t is not None and van + tam > SIN_COMPRIMIR:
            cierra()
            t, van = None, 0
        if t is None:
            z = zstd.ZstdFile(_Sale(c), "wb", options={P.compression_level: 17, P.nb_workers: 8, P.enable_long_distance_matching: 1,
                                                       P.window_log: 27, P.checksum_flag: 1})
            t = tarfile.open(fileobj=z, mode="w|", format=tarfile.PAX_FORMAT)
        m = tarfile.TarInfo(nombre)
        m.mode, m.mtime = 0o755 if modo & 0o100 else 0o644, 1766620800
        if enlace:
            m.type, m.linkname = tarfile.SYMTYPE, enlace
            t.addfile(m)
        else:
            b = lee()
            m.size = len(b)
            t.addfile(m, io.BytesIO(b))
            puestos.append((nombre, len(b)))
        van += tam
        total += tam + 2048                                  # lo que se pierde por archivo en el disco
    cierra()
    grandes = sorted(puestos, key=lambda x: -x[1])[:6] + [x for x in puestos if x[0] in ("python/python.exe", "llama-server.exe")]
    return {"clase": "tar.zst", "testigos": [list(x) for x in dict(grandes).items()], "cuantos": len(puestos), "puesto": total,
            "piezas": c.nombrar()}


def huella(ia):
    """Qué IA es: por sus archivos (cortarla de otra manera no la cambia) o, un motor, por sus piezas."""
    x = [a[0] + a[2] for a in sorted(ia["archivos"])] if ia["clase"] == "crudo" else [p["sha256"] for p in ia["piezas"]]
    return hashlib.sha256("|".join([ia["carpeta"]] + x).encode()).hexdigest()


def hacer_una(r, en):
    destino, trabajo = os.path.join(en, "IA"), os.path.join(en, "trabajo", r["id"])
    os.makedirs(destino, exist_ok=True)
    t0, cambio = time.time(), r.get("cambio") or "Sin cambios."
    try:
        if r.get("motor"):
            hecho = _motor(r, en, destino)
        elif r.get("fp16"):
            shutil.rmtree(trabajo, ignore_errors=True)
            c, cambio = aligerar(r, trabajo)
            hecho = _crudo(r, archivos(dict(r, solo=None, fuera=None, nombres=None), c), destino)
        else:
            hecho = _crudo(r, archivos(r), destino)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    ia = {"id": r["id"], "nombre": r["nombre"], "para": r["para"], "licencia": r["licencia"], "de_quien": r["de_quien"], "origen": r["origen"],
          "cambio": cambio, "en": r["en"], "carpeta": r["carpeta"]}
    if r.get("rev"):
        ia["rev"] = r["rev"]
    ia.update(hecho)
    if r.get("fp16"):                          # quien ya la tiene sin aligerar se queda con la suya: contesta lo mismo
        a = max((x for x in archivos(r) if x[0].endswith((".safetensors", ".ckpt"))), key=lambda x: x[2])
        ia["tambien"] = [[["%s/%s" % (r["carpeta"], a[0]), a[2]]]]
    if r.get("tambien"):
        ia["tambien"] = (ia.get("tambien") or []) + r["tambien"]
    ia["huella"] = huella(ia)
    print("%-24s %7s GB en %d pieza(s) de %s GB · %.0f s" % (r["id"], _gb(ia["puesto"]), len(ia["piezas"]), _gb(sum(p["tam"] for p in ia["piezas"])),
                                                              time.time() - t0), flush=True)
    return ia


# ------------------------------------------------------------------------------------------------- el índice y lo que lo acompaña
def leer():
    try:
        with open(INDICE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"formato": 1, "base": BASE, "ias": []}


# los textos: los comunes ya los lleva el programa (recursos/licencias/textos); los de una sola IA, en compilar/ia/licencias
TEXTOS = {"Apache-2.0": "Apache-2.0.txt", "CC-BY-SA-3.0": "CC-BY-SA-3.0.txt", "OpenMDW-1.1": "OpenMDW-1.1.txt", "DINOv3 License": "dinov3.txt"}
SUYO = {"motor_cuda": "pytorch.txt", "motor_voz": "voz_mit.txt", "llama_cpp": "llama_cpp.txt", "clip": "clip.txt", "xclip_grande": "xclip.txt",
        "florence": "florence.txt", "lr_asd": "lr_asd.txt", "whisper": "whisper.txt", "oido_ast": "ast.txt", "earshot": "earshot.txt"}
CITA = {
    "motor_cuda": "Dentro: Python (PSF-2.0); PyTorch y torchvision (BSD-3-Clause); transformers, accelerate, tokenizers, safetensors y huggingface_hub\n"
                  "(Apache-2.0); OpenCV (Apache-2.0, sin su FFmpeg); SciPy y NumPy (BSD-3-Clause);\n"
                  "soxr (LGPL-2.1-or-later, suelto); earshot, de Leon Lin (MIT). Las demás, con su texto en su carpeta «.dist-info». Con NVIDIA, sus\n"
                  "bibliotecas CUDA y cuDNN: su contrato deja repartirlas dentro de un programa que haga algo más que ellas y que sea el único que las\n"
                  "use (CUDA EULA, 1.1.2 y Attachment A: https://docs.nvidia.com/cuda/eula/index.html; cuDNN, 1.2 y 2). Su texto va con cada una.",
    "motor_voz": "faster-whisper y CTranslate2. Sin PyAV (que trae x264 y x265, GPL): el programa le pasa el sonido ya leído.",
    "llama_cpp": "Con NVIDIA, sus bibliotecas CUDA (mismo contrato). Lleva OpenMP, de LLVM (Apache-2.0 WITH LLVM-exception).",
    "dinov3_grande": "Se reparte bajo la DINOv3 License de Meta, cuyo texto completo va abajo: quien la reciba queda sujeto a ella.",
    "wavlm": "S. Chen y otros, «WavLM: Large-Scale Self-Supervised Pre-Training for Full Stack Speech Processing», Microsoft, 2021. Licencia:\n"
             "https://github.com/microsoft/UniSpeech/blob/main/LICENSE (Creative Commons Atribución-CompartirIgual 3.0).",
    "voz_isolator_v15": "Su aviso (NOTICE) va en su carpeta y abajo.",
    "nemotron3_diarization": "Licensed by NVIDIA Corporation under the OpenMDW License Agreement, version 1.1. El texto va en su carpeta y abajo.",
    "voz_reuse": "Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. OpenMDW License Agreement, version 1.1; el texto va en su carpeta y abajo.",
    "melbandroformer": "MIT, según su ficha en Hugging Face.",
    "vitpose_large": "Y. Xu y otros, «ViTPose++: Vision Transformer for Generic Body Pose Estimation», 2022.",
    "lr_asd": "J. Liao y otros, «LR-ASD: Lightweight and Robust Network for Active Speaker Detection», IJCV 2025.",
    "oido_ast": "Y. Gong y otros, «AST: Audio Spectrogram Transformer», Interspeech 2021.",
}


def avisos():
    """AVISOS_IA.txt: de quién es cada IA, su licencia, de dónde sale y qué se le cambió; y los textos completos."""
    def lee(n):
        for d in (os.path.join(PROGRAMA, "recursos", "licencias", "textos"), os.path.join(AQUI, "licencias")):
            if os.path.isfile(os.path.join(d, n)):
                with open(os.path.join(d, n), encoding="utf-8", errors="replace") as f:
                    return f.read().replace("\r\n", "\n").strip()
        raise SystemExit("falta el texto de licencia " + n)
    raya, out = "=" * 118, ["LAS IA DE TRÁILER AUTOMÁTICO", "", "Son de sus autores. Todas dejan usarse y repartirse dentro de un programa que se vende.",
                            "Al final, el texto completo de cada licencia.", ""]
    hechas = {x["id"]: x for x in leer()["ias"]}
    for r in RECETA:
        if r["id"] in ("motor_cpu", "motor_mac", "motor_voz_mac", "llama_cpp_mac"):
            continue
        cambio = (hechas.get(r["id"]) or {}).get("cambio") or r.get("cambio") or "Sin cambios."
        out += [raya, "%s · %s" % (r["nombre"], r["para"]), "De: %s · Licencia: %s" % (r["de_quien"], r["licencia"]),
                "Origen: %s%s" % (r["origen"], " (revisión %s)" % r["rev"] if r.get("rev") else "")]
        out += [] if r.get("motor") else ["Cambios: %s" % cambio.replace("model.safetensors: ", "")]
        out += [CITA[r["id"]]] if r["id"] in CITA else []
    out += ["", raya, "TEXTOS DE LAS LICENCIAS", ""]
    for nombre, n in TEXTOS.items():
        out += [raya, nombre, raya, lee(n), ""]
    for i, n in SUYO.items():
        out += [raya, "%s" % next((r["nombre"] for r in RECETA if r["id"] == i), i), raya, lee(n), ""]
    with open(os.path.join(origen(next(r for r in RECETA if r["id"] == "voz_isolator_v15")), "NOTICE"), encoding="utf-8") as f:
        out += [raya, "Voice Isolator 1.5: NOTICE", raya, f.read().strip(), ""]
    ruta = os.path.join(os.path.dirname(INDICE), "AVISOS_IA.txt")
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    return ruta


def guardar(ind, en):
    import firmar_manifiesto
    orden = [r["id"] for r in RECETA]
    ind["ias"] = sorted((x for x in ind["ias"] if x["id"] in orden), key=lambda x: orden.index(x["id"]))
    ind.pop("firma", None)
    ind.update(formato=1, base=BASE, fecha=time.strftime("%Y-%m-%d"))
    os.makedirs(os.path.dirname(INDICE), exist_ok=True)
    with open(INDICE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(ind, f, ensure_ascii=False, indent=1)
    firmar_manifiesto.firmar(INDICE)
    ia = os.path.join(en, "IA")
    os.makedirs(ia, exist_ok=True)
    shutil.copyfile(INDICE, os.path.join(ia, "indice.json"))
    shutil.copyfile(avisos(), os.path.join(ia, "AVISOS_IA.txt"))
    van = {n: [x for x in ind["ias"] if n in x["en"]] for n in TODOS + MUY_GRANDE}
    van["w16"] = van["w12"] + van["w16"]            # todo lo de w12, y las gigantes
    lineas = ["formato=1", "ias=%d" % max(len(v) for v in van.values())]
    lineas += ["windows=%d" % sum(x["puesto"] for x in van["w16"]), "mac=%d" % sum(x["puesto"] for x in van["m24"])]
    lineas += ["%s_%s=%d" % ("windows" if n[0] == "w" else "mac", n, sum(x["puesto"] for x in v)) for n, v in van.items()]
    lineas += ["ias_%s=%d" % (n, len(v)) for n, v in van.items()]
    with open(os.path.join(ia, "resumen.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lineas) + "\n")
    print("Índice firmado:", INDICE, "·", " ".join(lineas[1:]))


def _completa(ia, en):
    return all(os.path.isfile(os.path.join(en, "IA", p["n"])) and os.path.getsize(os.path.join(en, "IA", p["n"])) == p["tam"] for p in ia["piezas"])


def hacer(ids, en, otra_vez):
    ind = leer()
    recetas = {r["id"]: r for r in RECETA}
    for x in ind["ias"]:                              # lo que no cambia las piezas se pone al día sin rehacerlas
        x["huella"] = huella(x)
        if x["id"] in recetas:
            if recetas[x["id"]].get("tambien") and not recetas[x["id"]].get("fp16"):
                x["tambien"] = recetas[x["id"]]["tambien"]
            if x["clase"] != "crudo":
                x["arranca"] = [{"motor": "python/%s", "motor_voz": "python/%s"}.get(x["carpeta"], "llama-server%s") % (
                    ("python.exe" if "w0" in x["en"] or "w6" in x["en"] else "bin/python3.14") if "motor" in x["carpeta"] else
                    ".exe" if "w6" in x["en"] else "")] + ARRANCA[x["carpeta"]]
            x.update({k: recetas[x["id"]][k] for k in ("nombre", "para", "licencia", "de_quien", "origen", "en", "rev") if k in recetas[x["id"]]})
    sobran = [x for x in ids if x not in [r["id"] for r in RECETA]]
    if sobran:
        raise SystemExit("No están en la RECETA: %s" % ", ".join(sobran))
    for r in RECETA:
        ya = next((x for x in ind["ias"] if x["id"] == r["id"]), None)
        if (ids and r["id"] not in ids) or (ya and _completa(ya, en) and not otra_vez):
            continue
        nueva = hacer_una(r, en)
        ind = leer()                                  # otra ventana pudo sumar las suyas mientras tanto
        ind["ias"] = [x for x in ind["ias"] if x["id"] != r["id"]] + [nueva]
        guardar(ind, en)                              # tras cada una: si se corta, lo hecho queda hecho
        for p in (ya or {}).get("piezas") or []:      # las de antes de esa IA ya no valen
            if p["n"] not in [q["n"] for q in nueva["piezas"]] and os.path.exists(os.path.join(en, "IA", p["n"])):
                os.remove(os.path.join(en, "IA", p["n"]))
    guardar(leer(), en)


def comprobar(ids, en):
    mal = 0
    for ia in leer()["ias"]:
        if ids and ia["id"] not in ids:
            continue
        esperan = [list(x) for x in ia.get("archivos") or []]
        h, queda, malos = hashlib.sha256(), esperan[0][1] if esperan else 0, []
        for p in ia["piezas"]:
            hp = hashlib.sha256()
            try:
                with open(os.path.join(en, "IA", p["n"]), "rb") as f:
                    for b in iter(lambda: f.read(BLOQUE), b""):
                        hp.update(b)
                        b = memoryview(b)
                        while ia["clase"] == "crudo" and b:
                            x = b[:queda]
                            h.update(x)
                            queda, b = queda - len(x), b[len(x):]
                            while not queda and esperan:
                                if h.hexdigest() != esperan[0][2]:
                                    malos.append(esperan[0][0])
                                esperan.pop(0)
                                h, queda = hashlib.sha256(), esperan[0][1] if esperan else 0
            except OSError as ex:
                malos.append(str(ex))
            if hp.hexdigest() != p["sha256"]:
                malos.append(p["n"])
        if ia["clase"] == "crudo" and esperan:
            malos.append("faltan bytes de %s" % esperan[0][0])
        mal += bool(malos)
        print("%-24s %s" % (ia["id"], "MAL: " + "; ".join(malos) if malos else "bien (%d pieza(s), %s GB)" % (len(ia["piezas"]), _gb(ia["puesto"]))), flush=True)
    return mal


def publicar(en, subir):
    """Las piezas del índice al release ia-2 de las descargas (PRE-release: así no pasa a ser la «latest» que leen las actualizaciones). Sin
    --subir solo lo cuenta. Se puede cortar y repetir: lo que ya esté, con el sha256 que dice GitHub, no se vuelve a subir."""
    import subprocess
    repo, tag = BASE.split("github.com/")[1].split("/releases/")[0], BASE.rstrip("/").split("/")[-1]

    def gh(*op):
        return subprocess.run(["gh"] + list(op), capture_output=True, text=True, encoding="utf-8", errors="replace")

    def arriba():
        r = gh("api", "--paginate", "repos/%s/releases/tags/%s" % (repo, tag), "--jq", ".assets[] | [.name, .size, .digest, .state] | @tsv")
        return {x.split("\t")[0]: x.split("\t")[1:] for x in r.stdout.splitlines()} if r.returncode == 0 else None
    piezas = [p for x in leer()["ias"] for p in x["piezas"]]
    ya = arriba()
    bien = {p["n"] for p in piezas if ya and ya.get(p["n"], ["", "", ""])[:2] == [str(p["tam"]), "sha256:" + p["sha256"]]}
    faltan = [p for p in piezas if p["n"] not in bien]
    print("%s · release %s: %s · %d piezas de %s GB; arriba y bien, %d; por subir, %d (%s GB)" % (
        repo, tag, "no existe todavía" if ya is None else "existe", len(piezas), _gb(sum(p["tam"] for p in piezas)), len(bien), len(faltan), _gb(sum(p["tam"] for p in faltan))))
    if not subir:
        print("No se ha subido nada. Para subirlo, cuando la persona lo diga: python PROGRAMA/compilar/ia/empaquetar.py publicar --subir")
        return 0
    if comprobar([], en):
        raise SystemExit("hay piezas mal: no se sube nada")
    if ya is None:
        r = gh("release", "create", tag, "--repo", repo, "--prerelease", "--latest=false", "--title", "IA del programa (%s)" % tag, "--notes",
               "Las IA de Tráiler automático, en piezas. Las pone el instalador. Licencias: AVISOS_IA.txt.")
        if r.returncode:
            raise SystemExit("no se pudo crear el release: " + r.stderr[-300:])
    for k, p in enumerate(faltan):
        for vez in range(4):
            print("%d de %d · %s (%s GB)" % (k + 1, len(faltan), p["n"], _gb(p["tam"])), flush=True)
            r = gh("release", "upload", tag, os.path.join(en, "IA", p["n"]), "--repo", repo, "--clobber")
            if r.returncode == 0:
                break
            print("   otra vez: " + r.stderr.strip()[-200:], flush=True)
            time.sleep(20 * (vez + 1))
    gh("release", "upload", tag, os.path.join(en, "IA", "indice.json"), os.path.join(en, "IA", "AVISOS_IA.txt"), "--repo", repo, "--clobber")
    ya = arriba() or {}
    mal = [p["n"] for p in piezas if ya.get(p["n"], ["", "", ""])[:2] != [str(p["tam"]), "sha256:" + p["sha256"]]]
    print("MAL O SIN SUBIR: %s" % ", ".join(mal) if mal else "Todas arriba y comprobadas. Falta poner paquete_ia.PUBLICADAS = True y compilar.")
    return 1 if mal else 0


# ---------------------------------------------------------------------------------------------------- el paquete de mentira
MINI = os.path.join(AQUI, "mini")              # su índice firmado y su motor: lo que en otro equipo no se puede volver a hacer igual


def _relleno(semilla, n):
    return hashlib.shake_256(semilla.encode()).digest(n)


def mini(donde, firmar=False):
    """Tres IA de mentira con todo lo raro de las de verdad: una en varias piezas, un motor con enlaces, permisos y rutas largas, un archivo
    vacío y nombres con tilde. En <donde>/IA; se usa con TRAILER_IA_PAQUETE=<donde>/IA/indice.json. Los bytes salen siempre iguales, así que
    el índice, firmado aquí una vez (firmar=True), vale en cualquier equipo."""
    import io
    import tarfile
    from compression import zstd
    global PIEZA
    ia = os.path.join(donde, "IA")
    os.makedirs(ia, exist_ok=True)
    antes, PIEZA = PIEZA, 4_000_000
    ias = []
    try:
        for i, nombre, carpeta, fs in (("prueba_grande", "IA grande de prueba", "modelos/prueba_grande", (("pesos.bin", 13_500_001), ("config.json", 900))),
                                       ("prueba_chica", "IA chica de prueba", "modelos/prueba chica/con tílde", (("datos/únicos.bin", 300_000), ("vacío.txt", 0)))):
            c, lista_ = _Cortador(ia, i), []
            for n, tam in fs:
                b = _relleno(i + n, tam) if tam else b""
                c.escribir(b)
                lista_.append([n, tam, hashlib.sha256(b).hexdigest()])
            ias.append({"id": i, "nombre": nombre, "para": "prueba la instalación", "carpeta": carpeta, "clase": "crudo", "archivos": lista_,
                        "puesto": sum(x[1] for x in lista_), "piezas": c.nombrar()})
    finally:
        PIEZA = antes
    motor = next((n for n in os.listdir(MINI) if n.endswith(".ia")), None) if os.path.isdir(MINI) else None
    if firmar:
        os.makedirs(MINI, exist_ok=True)
        b = io.BytesIO()
        largo = "python/lib/python3.14/site-packages/" + "/".join("una_carpeta_con_un_nombre_largo_%d" % k for k in range(7)) + "/modulo.py"
        puestos = []
        with zstd.ZstdFile(b, "wb") as z, tarfile.open(fileobj=z, mode="w|") as t:
            for n, modo, que in (("python/bin/python3.14", 0o755, b"#!/bin/sh\necho hola\n"), ("python/bin/python3", 0, "python3.14"),
                                 (largo, 0o644, _relleno("largo", 4000)), ("python/python.exe", 0o644, _relleno("exe", 2000))):
                m = tarfile.TarInfo(n)
                m.mtime = 1766620800
                if isinstance(que, str):
                    m.type, m.linkname = tarfile.SYMTYPE, que
                    t.addfile(m)
                else:
                    m.mode, m.size = modo, len(que)
                    t.addfile(m, io.BytesIO(que))
                    puestos.append([n, len(que)])
        sha = hashlib.sha256(b.getvalue()).hexdigest()
        for n in os.listdir(MINI):
            os.remove(os.path.join(MINI, n))
        motor = "prueba_motor.1de1.%s.ia" % sha[:6]
        with open(os.path.join(MINI, motor), "wb") as f:
            f.write(b.getvalue())
        ias.insert(0, {"id": "prueba_motor", "nombre": "Motor de prueba", "para": "hace andar a las demás", "carpeta": "prueba_motor", "clase": "tar.zst",
                       "testigos": puestos, "puesto": sum(x[1] for x in puestos), "piezas": [{"n": motor, "tam": len(b.getvalue()), "sha256": sha}]})
        for x in ias:
            x.update(licencia="-", de_quien="-", origen="-", cambio="-", en=TODOS, huella=huella(x))
        with open(os.path.join(MINI, "indice.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"formato": 1, "base": "http://127.0.0.1:9/", "ias": ias}, f, ensure_ascii=False, indent=1)
        import firmar_manifiesto
        firmar_manifiesto.firmar(os.path.join(MINI, "indice.json"))
    with open(os.path.join(MINI, "indice.json"), encoding="utf-8") as f:
        ind = json.load(f)
    if [p for x in ind["ias"][1:] for p in x["piezas"]] != [p for x in ias if x["id"] != "prueba_motor" for p in x["piezas"]]:
        raise SystemExit("las piezas de mentira no salen iguales a las del índice: hay que firmarlo otra vez (mini --firmar)")
    for n in (motor, "indice.json"):
        shutil.copyfile(os.path.join(MINI, n), os.path.join(ia, n))
    puesto = sum(x["puesto"] for x in ind["ias"])
    with open(os.path.join(ia, "resumen.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(["formato=1", "ias=3", "windows=%d" % puesto, "mac=%d" % puesto] + ["%s_%s=%d" % ("windows" if n[0] == "w" else "mac", n, puesto) for n in TODOS]
                          + ["ias_%s=3" % n for n in TODOS]) + "\n")
    print("Paquete de mentira en %s: %s MB en %d piezas" % (ia, round(puesto / 1e6, 1), sum(len(x["piezas"]) for x in ind["ias"])))


def lista(en):
    hechas = {x["id"]: x for x in leer()["ias"]}
    for r in RECETA:
        ia, esta = hechas.get(r["id"]), r.get("motor") or origen(r)
        tam = ia["puesto"] if ia else sum(x[2] for x in archivos(r)) if esta and not r.get("motor") else 0
        print("%-22s %6s GB  %-7s %-15s %-29s %s" % (r["id"], _gb(tam), "hecha" if ia and _completa(ia, en) else "falta" if esta else "NO ESTÁ",
                                                 r["licencia"], " ".join(r["en"]), r["nombre"] + ": " + r["para"]))
    for n in TODOS:
        v = [x for x in hechas.values() if n in x["en"]]
        print("%-4s %2d IA · %6s GB puestas · %6s GB de piezas" % (n, len(v), _gb(sum(x["puesto"] for x in v)), _gb(sum(p["tam"] for x in v for p in x["piezas"]))))
    print("La carpeta IA entera: %s GB" % _gb(sum(p["tam"] for x in hechas.values() for p in x["piezas"])))


def limpiar(en):
    vale = {p["n"] for x in leer()["ias"] for p in x["piezas"]}
    for n in sorted(os.listdir(os.path.join(en, "IA"))):
        if n.endswith((".ia", ".haciendo")) and n not in vale:
            os.remove(os.path.join(en, "IA", n))
            print("Fuera:", n)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if os.name == "nt":                                   # comprimir los motores ocupa ocho núcleos: sin ahogar a nadie
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=("lista", "hacer", "comprobar", "limpiar", "mini", "publicar"))
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--en", default=EN)
    ap.add_argument("--otra-vez", action="store_true")
    ap.add_argument("--subir", action="store_true", help="publicar: subirlo de verdad")
    ap.add_argument("--firmar", action="store_true", help="mini: volver a hacer su motor y firmar su índice (pide la llave privada)")
    a = ap.parse_args()
    if a.que == "hacer":
        hacer(a.ids, a.en, a.otra_vez)
    elif a.que == "comprobar":
        sys.exit(1 if comprobar(a.ids, a.en) else 0)
    elif a.que == "publicar":
        sys.exit(publicar(a.en, a.subir))
    elif a.que == "mini":
        mini(os.path.abspath(a.ids[0]), a.firmar)
    elif a.que == "limpiar":
        limpiar(a.en)
    else:
        lista(a.en)

# -*- coding: utf-8 -*-
"""licencias.py - (25-dic) Todo lo que el programa lleva de otros, con su licencia completa, en UN archivo:
recursos/licencias/LICENCIAS.txt (el que abre la ventana). Y avisa si entra algo sin licencia o que no se puede vender dentro.

  python PROGRAMA/herramientas/licencias.py            lo escribe de nuevo, con las librerías de ESTE Python (el que compila)
  python PROGRAMA/herramientas/licencias.py revisar    no escribe: un modelo, una letra, una IA o una librería sin licencia, un
        modelo que ya no es el que se miró, o el archivo viejo. Sale con 1 si algo no puede ir
  python PROGRAMA/herramientas/licencias.py compilado <carpeta>     lo mismo mirando el programa YA compilado (la carpeta de
        Windows o la .app de Mac): cada librería que entró, los módulos de Qt que son solo GPL y con qué se compiló su ffmpeg
  python PROGRAMA/herramientas/licencias.py qt 6.12.1  al cambiar de Qt: los avisos de lo que Qt lleva de otros, de sus
        repositorios oficiales, a textos/qt_terceros.txt

De dónde sale cada texto: el de una librería, de ella misma (su .dist-info); el de un modelo, de su LICENCIA*.txt, al lado; los
demás, de recursos/licencias/textos (origen.json dice de qué repositorio y revisión). Una pieza nueva: LIBRERIAS, LETRAS o IAS.
`sobra` lo usan las recetas de PyInstaller para no llevar lo que Qt trae y el programa no usa.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(PROG, "recursos")
AQUI = os.path.join(REC, "licencias")
TEXTOS = os.path.join(AQUI, "textos")
SALIDA = os.path.join(AQUI, "LICENCIAS.txt")
GRUPOS = ("nucleo", "analisis", "armado", "entrega", "interfaz")
ANCHO = 118

# ------------------------------------------------------------------------------------------------------------------------ Qt
# Lo que usa el programa: QtCore, Gui, Widgets, Network, OpenGL, Qml, Quick y QuickWidgets desde Python; QtQuick, Effects,
# Shapes y Window desde el QML. Con lo que piden sus DLL (MEDIDO con sus tablas de importación) son estos y nada más.
# PyInstaller se lleva además TODO el qml de PySide6: 300 MB que nadie usa y, dentro, módulos que son solo GPL.
QT_USA = {"Core", "Gui", "Widgets", "Network", "OpenGL", "Qml", "QmlMeta", "QmlModels", "QmlWorkerScript", "Quick", "QuickWidgets",
          "QuickEffects", "QuickShapes", "Svg", "DBus"}                          # DBus: en Mac lo pide QtGui
QT_QML = ("QtQuick/Effects", "QtQuick/Shapes", "QtQuick/Window", "QtQml/Base", "QtQml/Models", "QtQml/WorkerScript")
QT_ENCHUFES_FUERA = ("qtvirtualkeyboard", "qpdf", "qmldbg_", "qtuiotouch")       # el teclado en pantalla es solo GPL
# «LicenseRef-Qt-Commercial OR GPL-3.0-only» en el licenseRule.json de sus repositorios, etiqueta v6.12.1 (leído el 25-dic-2026)
QT_GPL = ("Charts", "DataVisualization", "Graphs", "Quick3D", "QuickTimeline", "VirtualKeyboard")


def _qt_modulo(ruta):
    """El módulo de Qt de un archivo («Qt6Quick3DUtils.dll», «QtCharts.framework/…», «libQt6Core.6.dylib», «QtSvg»), o None."""
    n = ruta.replace("\\", "/")
    m = re.search(r"(?:^|/)(?:lib)?Qt6?([A-Z0-9][A-Za-z0-9]*?)(?:\.abi3)?(?:\.framework(?:/|$)|(?:\.\d+)*\.dylib$|\.dll$|\.pyd$|\.so$)", n) or \
        re.fullmatch(r"Qt([A-Z0-9][A-Za-z0-9]*)", n)              # en Mac, el enlace suelto de Contents/Frameworks
    return m.group(1) if m else None


def sobra(destino):
    """¿Fuera del programa? Lo que Qt trae y no se usa, y el PortAudio con ASIO. Lo usan las recetas de PyInstaller con cada nombre de
    a.binaries y a.datas (el de dentro del programa)."""
    n = destino.replace("\\", "/")
    if re.search(r"(?i)portaudio[^/]*asio", n):                    # el ASIO de Steinberg pide contrato firmado o GPL
        return True
    if not re.match(r"(?i)(.*/)?pyside6/", n):
        return bool(re.fullmatch(r"(?:lib)?Qt6?[A-Z0-9]\w*(\.framework|[\d.]*\.dylib)?", n)) and _qt_modulo(n) not in QT_USA
    if re.search(r"(?i)pyside6/(qt/)?(translations|resources|metatypes)/", n) or any(x in os.path.basename(n).lower() for x in QT_ENCHUFES_FUERA):
        return True
    m = re.search(r"(?i)pyside6/(?:qt/)?qml/(.+)$", n)
    if m:
        d = os.path.dirname(m.group(1))
        return not (d in ("QtQuick", "QtQml") or any(d == x or (x != "QtQuick/Shapes" and d.startswith(x + "/")) for x in QT_QML))
    q = _qt_modulo(n)
    return bool(q) and q not in QT_USA


# --------------------------------------------------------------------------------------------------- lo que va en el programa
# (librería de pip, para qué, qué más hay que saber, textos aparte). En orden de importancia. Las que PyInstaller mete sin que
# nadie las pida (las arrastra otra) también van dentro: también se nombran.
ORT = ("onnxruntime-directml", "onnxruntime-windowsml", "onnxruntime")
LIBRERIAS = (
    (("numpy",), "cuentas con imágenes y sonido", "", ()),
    (("pillow",), "abrir y guardar fotos", "", ()),
    (("opencv-python-headless",), "mirar los cuadros de los videos",
     "Lleva dentro un FFmpeg propio. En Windows es LGPL-2.1-or-later: el archivo suelto opencv_videoio_ffmpeg*.dll, que se puede cambiar por\n"
     "otro. En Mac lleva además x264, x265, Rubber Band y vid.stab, que son GPL-2.0-or-later, y ese FFmpeg entero va con la GPL. Los textos\n"
     "completos, en el apartado 5. Código: https://github.com/opencv/opencv-python, https://github.com/FFmpeg/FFmpeg,\n"
     "https://code.videolan.org/videolan/x264, https://bitbucket.org/multicoreware/x265_git, https://github.com/breakfastquay/rubberband y\n"
     "https://github.com/georgmartius/vid.stab", ()),
    (ORT, "hacer funcionar las redes", "En Windows va con DirectML.dll, de Microsoft, con sus condiciones, que dejan repartirlo dentro de un programa\n"
     "para Windows: https://www.nuget.org/packages/Microsoft.AI.DirectML", ()),
    (("QtAwesome",), "iconos de la ventana", "Sus letras de iconos: Font Awesome y Elusive Icons, SIL OFL 1.1; Material Design Icons y Remix Icon 2.5,\n"
     "Apache-2.0; Phosphor, MIT; Codicons, de Microsoft, CC BY 4.0. Los logotipos de marcas son de sus dueños.",
     ("phosphor.txt", "font_awesome.txt")),
    (("QtPy",), "la pide QtAwesome", "", ()),
    (("psutil",), "ver la memoria y el procesador", "", ()),
    (("certifi",), "los certificados para conectarse con seguridad", "Su lista de certificados es de Mozilla. Código: https://github.com/certifi/python-certifi", ()),
    (("charset-normalizer",), "la arrastra otra librería", "", ()),
    (("packaging",), "la arrastra otra librería", "", ()),
    (("setuptools",), "la arrastra otra librería", "", ()),
    (("threadpoolctl",), "la arrastra otra librería", "", ()),
    (("typing_extensions",), "la arrastra otra librería", "", ()),
    # (30-dic) sin pywin32: nadie lo usaba, lo metía el Python de la PC (compilar/windows/python_limpio.ps1). Si vuelve, «compilado» lo para
)
SOLO_ESTOS_TEXTOS = {}                                                            # {librería: qué textos}, si solo va dentro una parte de ella
# (25-dic) lo que NO puede volver al programa aunque su licencia deje: {librería: por qué}, y las direcciones que no puede llevar escritas
# ningún archivo compilado. MediaPipe mandaba a Google, cada minuto, que en esa IP se leían caras; con caras de bodas, nada sale de la PC
PROHIBIDAS = {"mediapipe": "manda métricas de uso a Google y no se puede apagar: sus redes las corre analisis/malla_cara.py",
              "sounddevice": "solo la pedía MediaPipe"}
DIRECCIONES_NO = (b"play.googleapis.com/log", b"google-analytics.com", b"app-measurement.com", b"sentry.io/api", b"api.segment.io", b"api.mixpanel.com",
                  b"browser.events.data.msn.com")
# (25-dic) un FFmpeg GPL cargado DENTRO del programa (el de la carpeta ffmpeg es un programa aparte, y ese sí puede). Lo trae el OpenCV de Mac;
# en Windows es LGPL. Por ahora solo avisa: la Mac cambia de OpenCV en la 1.9.149, y entonces pasa a grave (True)
GPL_DENTRO = (r"(?i)(x26[45]|rubberband|vidstab|postproc)[^/\\]*\.(dll|dylib|so)$", (b"--enable-gpl", b"--enable-nonfree"), False)
SIN_TEXTO = ("pyinstaller", "pyinstaller-hooks-contrib")                          # la excepción de PyInstaller no lo pide
# módulos que pip no sabe de quién son, y archivos sueltos del compilado
MODULO_DE = {"_pyi_rth_utils": "pyinstaller", "win32con": "pywin32", "win32evtlogutil": "pywin32", "winerror": "pywin32", "pywintypes": "pywin32",
             "win32api": "pywin32", "pywin32_system32": "pywin32", "win32": "pywin32", "PySide6": "PySide6", "shiboken6": "PySide6",
             "cv2": "opencv-python-headless", "PIL": "pillow", "onnxruntime": "onnxruntime"}
DE_PYTHON = r"(?i)^(python3\w*|libcrypto|libssl|libffi|vcruntime\w*|msvcp\w*|ucrtbase|api-ms-|base_library|_[a-z0-9_]+|unicodedata|select|" \
            r"pyexpat|winsound|sqlite3|libzstd|liblzma|libmpdec|zlib1)\b.*\.(pyd|dll|zip|so|dylib)$|^(Python|python3__dot__14|lib-dynload|Python\.framework)$"

# ------------------------------------------------------------------------------------------------------------ letras e iconos
OFL = "OFL-1.1"
LETRAS = {
    "CaveatBrush-": ("Caveat Brush", OFL, "Copyright 2015 Google Inc. All Rights Reserved."),
    "FogtwoNo5": ("FogtwoNo5", OFL, "Copyright (c) 2011-2016, gluk (www.glukfonts.pl | gluksza@wp.pl), with Reserved Font Name FogtwoNo5."),
    "GreatVibes-": ("Great Vibes", OFL, 'Copyright (c) 2012 TypeSETit, LLC (typesetit@att.net), with Reserved Font Name "Great Vibes"'),
    "KaushanScript-": ("Kaushan Script", OFL, "Copyright (c) 2011, Pablo Impallari (www.impallari.com|impallari@gmail.com), Copyright (c) 2011, Igino\n"
                       "Marini. (www.ikern.com|mail@iginomarini.com), with Reserved Font Name Kaushan Script."),
    "Montserrat-": ("Montserrat", OFL, "Copyright 2011 The Montserrat Project Authors (https://github.com/JulietaUla/Montserrat)"),
    "OpenSans-": ("Open Sans", OFL, "Copyright 2020 The Open Sans Project Authors (https://github.com/googlefonts/opensans)"),
    "Pacifico-": ("Pacifico", OFL, "Copyright 2018 The Pacifico Project Authors (https://github.com/googlefonts/Pacifico)"),
    "Outfit-": ("Outfit", OFL, "Copyright 2021 The Outfit Project Authors (https://github.com/Outfitio/Outfit-Fonts)"),
}
# (25-dic) letras que no pueden ir en el programa: {cómo empieza su archivo: por qué}. LEMON MILK iba hasta la 1.9.147; ahora solo se usa donde ya
# esté instalada, y si no, su pareja (rutas.EN_LUGAR_DE)
LETRAS_NO = {"LEMONMILK": "«© MARSNEV. All rights reserved»: no deja repartirla en un programa que se vende (su pareja es Outfit)"}

# -------------------------------------------------------------------------------------- las IA que se instalan aparte (ia.json)
# id: (nombre, licencia que se LEYÓ en su sitio, aviso de autoría, texto propio o None si es uno de los comunes)
IAS = {
    "motor": ("Motor de las IA grandes", "PSF-2.0, BSD-3-Clause, Apache-2.0, MIT",
              "Python; PyTorch (BSD-3-Clause, https://github.com/pytorch/pytorch); transformers, accelerate, safetensors, tokenizers y huggingface_hub, de\n"
              "Hugging Face (Apache-2.0); sentencepiece (Apache-2.0) y protobuf (BSD-3-Clause), de Google; NumPy y Pillow. Cada una lleva su texto\n"
              "completo en su carpeta «.dist-info». Con tarjeta NVIDIA, sus bibliotecas CUDA, con el contrato de NVIDIA, que deja repartirlas dentro\n"
              "de un programa: https://docs.nvidia.com/cuda/eula/index.html", None),
    "motor_voz": ("Motor de la voz", "PSF-2.0, MIT, Apache-2.0, BSD-3-Clause; x264 y x265, GPL-2.0-or-later",
                  "Python; faster-whisper, de SYSTRAN (MIT); CTranslate2, de OpenNMT (MIT); tokenizers y huggingface_hub (Apache-2.0); PyAV\n"
                  "(BSD-3-Clause), que trae FFmpeg (LGPL-3.0-or-later) con x264 y x265 (GPL-2.0-or-later). Es un programa aparte. El código de\n"
                  "PyAV y la receta de su FFmpeg: https://github.com/PyAV-Org/PyAV y https://github.com/PyAV-Org/pyav-ffmpeg",
                  "voz_mit.txt"),
    "llama_cpp": ("llama.cpp", "MIT", "https://github.com/ggml-org/llama.cpp. Lleva OpenMP, de LLVM (Apache-2.0 WITH LLVM-exception).", "llama_cpp.txt"),
    "clip": ("CLIP ViT-L/14", "MIT", "OpenAI. https://github.com/openai/CLIP", "clip.txt"),
    "siglip": ("SigLIP 2", "Apache-2.0", "Google.", None),
    "wavlm": ("WavLM", "CC-BY-SA-3.0", "«WavLM: Large-Scale Self-Supervised Pre-Training for Full Stack Speech Processing», de Microsoft. Su ficha remite a\n"
              "https://github.com/microsoft/UniSpeech/blob/main/LICENSE. Van los pesos tal cual, sin cambios.", None),
    "whisper": ("Whisper large-v3-turbo", "MIT", "OpenAI (https://github.com/openai/whisper); convertido por Mobius Labs.", "whisper.txt"),
    "florence": ("Florence-2", "MIT", "Microsoft. https://huggingface.co/microsoft/Florence-2-base", "florence.txt"),
    "voz_isolator_v15": ("Voice Isolator 1.5", "Apache-2.0", "Inworld AI. Con su LICENSE y su NOTICE, que van en su carpeta.", None),
    "nemotron3_diarization": ("Nemotron 3 Diarization", "OpenMDW-1.1", "NVIDIA.", None),
    "voz_reuse": ("NVIDIA NemotronLabs RE-USE", "OpenMDW-1.1", "Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.", None),
    "cohere_transcribe_2": ("Cohere Transcribe 2.0", "Apache-2.0", "Cohere Labs.", None),
    "gaze_lle": ("Gaze-LLE ViT-L", "MIT", "Fiona Ryan y otros (https://github.com/fkryan/gazelle). Su base, DINOv2 ViT-L/14, es de Meta (Apache-2.0,\n"
                 "https://github.com/facebookresearch/dinov2). Van los pesos tal cual; el código, reducido, en analisis/motor_miradas.py.", "gaze_lle.txt"),
    "gemma": ("Gemma 4 E4B", "Apache-2.0", "Google DeepMind. https://ai.google.dev/gemma/docs/gemma_4_license", None),
    "gemma_chica": ("Gemma 4 E2B", "Apache-2.0", "Google DeepMind. https://ai.google.dev/gemma/docs/gemma_4_license", None),
}
COMUNES = (("Apache-2.0", "Apache License 2.0", "Apache-2.0.txt"), ("GPL-3.0", "GNU General Public License, versión 3", "GPL-3.0.txt"),
           ("LGPL-3.0", "GNU Lesser General Public License, versión 3", "LGPL-3.0.txt"),
           ("LGPL-2.1", "GNU Lesser General Public License, versión 2.1", "LGPL-2.1.txt"), ("MPL-2.0", "Mozilla Public License 2.0", "MPL-2.0.txt"),
           (OFL, "SIL Open Font License 1.1", "OFL-1.1.txt"), ("CC-BY-4.0", "Creative Commons Attribution 4.0", "CC-BY-4.0.txt"),
           ("CC-BY-SA-3.0", "Creative Commons Attribution-ShareAlike 3.0", "CC-BY-SA-3.0.txt"),
           ("OpenMDW-1.1", "OpenMDW License Agreement 1.1", "OpenMDW-1.1.txt"))
# lo que no puede ir dentro de un programa que se vende (la LGPL sí: por eso el «no L» de delante)
PROHIBE = re.compile(r"(?i)\bAGPL|(?<![A-Za-z])GPL|\bNC\b|non-?commercial|no comercial|research[- ]only|solo investigaci|\bSSPL|\bBUSL|\bCC-BY-NC|proprietary")
PERMITE = re.compile(r"(?i)\bL?GPL-[\d.]+(-only|-or-later)?\s+WITH\s+(Bootloader|GCC|Classpath)[- ]exception[\w.-]*")


def _vale(expresion):
    """¿Se puede vender dentro algo con esta licencia SPDX? Con «OR» basta una; sin licencia, no."""
    e = PERMITE.sub("libre", expresion or "")
    return bool(e.strip()) and any(not PROHIBE.search(x) for x in re.split(r"\s+OR\s+", e))


# ------------------------------------------------------------------------------------------------------------------- utilidades
def _lee(ruta):
    with open(ruta, "rb") as f:
        b = f.read()
    for c in ("utf-8-sig", "cp1252"):
        try:
            return b.decode(c).replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def _texto(nombre):
    return _lee(os.path.join(TEXTOS, nombre))


def _llano(t):
    return re.sub(r"\W+", " ", t).lower().strip()


_cuerpos = {}


def _comun(texto):
    """(clave, renglones de más) si `texto` es una de las licencias COMUNES con, como mucho, unos avisos añadidos (autoría, la
    licencia de un trozo): esos renglones se escriben siempre. Si no lo es, (None, [])."""
    if not _cuerpos:
        for clave, _n, f in COMUNES:
            t = _texto(f)
            _cuerpos[clave] = (_llano(t[:t.index("END OF TERMS AND CONDITIONS")] if clave == "Apache-2.0" else t), {_llano(x) for x in t.split("\n")})
    ll = _llano(texto)
    for clave, (cuerpo, renglones) in _cuerpos.items():
        if cuerpo in ll:
            mas = [x.rstrip() for x in texto.split("\n") if x.strip() and _llano(x) not in renglones]
            return (clave, mas) if len(mas) <= 40 else (None, [])
    return None, []


def _dist(nombres):
    from importlib import metadata
    for n in nombres:
        try:
            return metadata.distribution(n)
        except metadata.PackageNotFoundError:
            continue
    return None


def _licencia_de(d):
    """La licencia que declara la librería, corta."""
    m = d.metadata
    e = m.get("License-Expression") or (m.get("License") or "").strip().split("\n")[0]
    if not e or len(e) > 90:
        e = " / ".join(c.split("::")[-1].strip() for c in (m.get_all("Classifier") or []) if c.startswith("License")) or e[:90]
    return {"Apache 2.0": "Apache-2.0", "MIT License": "MIT", "PSF": "PSF-2.0", "BSD": "BSD-3-Clause"}.get(e, e)


def _textos_dist(d):
    """[(nombre, texto)] de las licencias que trae la librería: las de su .dist-info o, si no hay, las de al lado de su código."""
    n = d.metadata["Name"]
    fs = [f for f in (d.files or []) if re.search(r"(?i)licen[cs]e|copying|notice|authors", os.path.basename(str(f)))
          and not str(f).lower().endswith((".py", ".pyc", ".pyi", ".json", ".xml", ".spdx"))]
    fs = [f for f in fs if ".dist-info" in str(f)] or fs
    if n in SOLO_ESTOS_TEXTOS:
        fs = [f for f in fs if re.search(SOLO_ESTOS_TEXTOS[n], str(f))]
    r, vistos = [], set()
    for f in fs:
        ruta = str(d.locate_file(f))
        if not os.path.isfile(ruta):
            continue
        t = _lee(ruta)
        if t.strip() and _llano(t) not in vistos:
            vistos.add(_llano(t))
            r.append((re.sub(r"^.*?\.dist-info[/\\](licenses[/\\])?", "", str(f)).replace("\\", "/"), t))
    return r


# ------------------------------------------------------------------------------------------------------------------- los modelos
PESOS = (".onnx", ".bin", ".pth", ".pt", ".task", ".tflite", ".safetensors", ".gguf", ".ckpt", ".npz", ".npy", ".json")


def modelos():
    """([(licencia.txt, [archivos], licencia, título)], [problemas]) de recursos/modelos: cada archivo, en la LICENCIA*.txt de su
    carpeta, con sus bytes y su sha256."""
    base, fichas, mal = os.path.join(REC, "modelos"), [], []
    for r, ds, fs in os.walk(base):
        ds.sort()
        dichos = {}
        for f in sorted(x for x in fs if re.match(r"(?i)licencia.*\.txt$", x)):
            t = _lee(os.path.join(r, f))
            m = re.search(r"(?m)^Licencia: +(.+)$", t)
            suyos = re.findall(r"(?m)^ +(\S+)  (\d+)  ([0-9a-f]{64})$", t.split("Este texto tiene que viajar")[0])
            for n, tam, h in suyos:
                dichos[n] = (int(tam), h)
            rel = os.path.relpath(os.path.join(r, f), base).replace("\\", "/")
            lic = re.split(r"[,.:](?=\s|$)", m.group(1))[0].strip() if m else ""
            fichas.append((rel, [n for n, _t, _h in suyos], lic, t.split("\n")[0]))
            if not m or not suyos:
                mal.append((True, "modelos/%s: no dice la licencia o de qué archivos es" % rel))
            elif not _vale(lic):
                mal.append((True, "modelos/%s: «%s» no deja venderlo dentro del programa" % (rel, lic)))
        for f in sorted(fs):
            if not f.lower().endswith(PESOS):
                continue
            ruta, rel = os.path.join(r, f), os.path.relpath(os.path.join(r, f), base).replace("\\", "/")
            if f not in dichos:
                mal.append((True, "modelo SIN LICENCIA: recursos/modelos/%s (falta en una LICENCIA*.txt de su carpeta)" % rel))
                continue
            with open(ruta, "rb") as a:
                if f.lower().endswith(".json"):          # git cambia los saltos de línea de los de texto según el equipo
                    b = a.read().replace(b"\r\n", b"\n")
                    igual = (len(b), hashlib.sha256(b).hexdigest()) == dichos[f]
                else:
                    igual = (os.path.getsize(ruta), hashlib.file_digest(a, "sha256").hexdigest()) == dichos[f]
            if not igual:
                mal.append((True, "el modelo %s cambió: ya no es el de su licencia; mira la del nuevo y apunta sus bytes y sha256" % rel))
        for n in dichos:
            if n not in fs:
                mal.append((False, "la licencia de modelos/%s nombra %s, que ya no está" % (os.path.relpath(r, base), n)))
    return fichas, mal


def letras():
    """({nombre: (licencia, aviso, [archivos])}, [problemas]) de recursos/fuentes."""
    r, mal = {}, []
    for f in sorted(os.listdir(os.path.join(REC, "fuentes"))):
        if not f.lower().endswith((".ttf", ".otf", ".ttc", ".woff2")):
            continue
        no = next((v for n, v in LETRAS_NO.items() if f.upper().startswith(n)), None)
        k = next((k for k in LETRAS if f.startswith(k)), None)
        if no:
            mal.append((True, "la letra recursos/fuentes/%s no puede ir: %s" % (f, no)))
            continue
        if not k:
            mal.append((True, "letra SIN LICENCIA: recursos/fuentes/%s (LETRAS, en licencias.py)" % f))
            continue
        n, lic, aviso = LETRAS[k]
        r.setdefault(n, (lic, aviso, []))[2].append(f)
    return r, mal


def ias():
    """([(id, qué es, nombre, licencia, aviso, texto, origen)], [problemas]) de config/ia.json."""
    with open(os.path.join(PROG, "config", "ia.json"), encoding="utf-8") as f:
        ps = json.load(f)["paquetes"]
    r, mal = [], []
    for p in ps:
        if p["id"] not in IAS:
            mal.append((True, "IA SIN MIRAR: «%s» está en config/ia.json y no en IAS (licencias.py): lee su licencia en su sitio" % p["id"]))
            continue
        n, lic, aviso, t = IAS[p["id"]]
        r.append((p["id"], p.get("que", ""), n, lic, aviso, t, p.get("origen", "")))
        dice = p.get("licencia") or ""
        if p["id"] not in ("motor", "motor_voz") and _llano(lic) not in _llano(dice):
            mal.append((False, "config/ia.json dice que «%s» es %s; en su sitio es %s" % (p["id"], dice or "(nada)", lic)))
        if not _vale(re.sub(r"; x264 y x265, GPL-2.0-or-later", "", lic)):
            mal.append((True, "la IA «%s» es %s: no puede ir en un programa que se vende" % (p["id"], lic)))
        if "GPL" in lic:
            # es un programa aparte y va con su texto y la dirección de su código, que es lo que pide la GPL: se puede, pero sobra
            mal.append((False, "el motor «%s» trae x264 y x265 (GPL) por PyAV, que no le hace falta: mejor quitarlo" % p["id"]))
    r.append(("llama_cpp", "Motor de la IA grande en GGUF") + IAS["llama_cpp"] + ("",))
    return r, mal


def ffmpeg(exe):
    """{"version", "conf", "gpl", "nofree"} de un ffmpeg, o None."""
    try:
        s = subprocess.run([exe, "-hide_banner", "-version"], capture_output=True, text=True, errors="replace", timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    v, c = re.search(r"ffmpeg version (\S+)", s), re.search(r"configuration: (.*)", s)
    return {"version": v.group(1) if v else "?", "conf": c.group(1).strip() if c else "", "gpl": "--enable-gpl" in s, "nofree": "--enable-nonfree" in s}


# ------------------------------------------------------------------------------------------------------------------- el archivo
def _titulo(t, c="="):
    return [c * ANCHO, t, c * ANCHO]


def _pieza(nombre, que, lic, lineas, textos):
    """Una pieza: su nombre, su licencia y su texto (o el nombre del texto común, si es ese palabra por palabra)."""
    r = ["", "■ " + nombre + ("  —  " + que if que else "")] + (["  Licencia: " + lic] if lic else [])
    r += [("  " + x).rstrip() for y in lineas if y for x in y.split("\n")]
    for n, t in textos:
        clave, mas = _comun(t)
        if clave:
            r += ["  Texto completo (%s): «%s», en el apartado 5%s" % (n, next(x[1] for x in COMUNES if x[0] == clave), ", y además:" if mas else ".")]
            r += ["      " + x.strip() for x in mas]
        else:
            r += ["", "  --- %s" % n, ""] + [("  " + x).rstrip() for x in t.split("\n")]
    return r


def _ffmpeg_windows():
    """La ficha del ffmpeg de Windows (textos/ffmpeg_windows.txt), al día con el de esta PC: el que construir.ps1 mete."""
    ruta = os.path.join(TEXTOS, "ffmpeg_windows.txt")
    import shutil
    exe = shutil.which("ffmpeg") if os.name == "nt" else None
    f = ffmpeg(exe) if exe else None
    leeme = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(exe))), "README.txt") if exe else ""
    if f and os.path.isfile(leeme):
        t = _lee(leeme)
        fuente = re.search(r"Source Code: *(\S+)", t)
        libs = t[t.index("external libraries' versions"):].split("\n")[1:] if "external libraries' versions" in t else []
        pares = [x.split() for x in libs if len(x.split()) == 2]
        l = ["Versión: " + f["version"], "Código de FFmpeg: " + (fuente.group(1) if fuente else "?"), "Compilado con: " + f["conf"], "",
             "Bibliotecas que lleva dentro y su versión:"]
        l += ["  " + " · ".join("%s %s" % tuple(p) for p in pares[i:i + 4]) for i in range(0, len(pares), 4)]
        nuevo = "\n".join(l) + "\n"
        if not os.path.exists(ruta) or _lee(ruta) != nuevo.strip("\n"):
            with open(ruta, "w", encoding="utf-8", newline="\n") as s:
                s.write(nuevo)
    return _lee(ruta) if os.path.exists(ruta) else ""


def hacer():
    """(texto de LICENCIAS.txt, [problemas])"""
    fm, mal = modelos()
    lt, m2 = letras()
    ia, m3 = ias()
    mal = mal + m2 + m3
    partes, indice = [[], [], [], []], [[], [], [], []]

    # 1. el programa
    qt = _dist(("PySide6_Essentials", "PySide6-Essentials"))
    vqt = qt.version if qt else "?"
    t3 = _texto("qt_terceros.txt")
    if ("Qt " + vqt) not in t3.split("\n")[0]:
        mal.append((True, "PySide6 es %s y textos/qt_terceros.txt es de otra: corre «licencias.py qt %s»" % (vqt, vqt)))
    partes[0] += _pieza("Qt %s y PySide6 %s" % (vqt, vqt), "la ventana", "LGPL-3.0-only", [
        "Copyright (C) The Qt Company Ltd. and other contributors.",
        "Módulos: %s." % ", ".join("Qt" + x for x in sorted(QT_USA)),
        "Son archivos sueltos (en Windows, _internal\\PySide6; en Mac, dentro de la app, Contents/Frameworks/PySide6). Puedes cambiarlos por otra\n"
        "compilación compatible de esa misma versión, y el programa usará la tuya; y puedes estudiar el programa por dentro en lo que haga falta\n"
        "para depurar ese cambio. En Mac, después se vuelve a firmar la app: codesign --force --deep --sign - TrailerAutomatico.app",
        "Código: https://download.qt.io/official_releases/qt/%s/%s/ y https://download.qt.io/official_releases/QtForPython/pyside6/" % (vqt.rsplit(".", 1)[0], vqt),
        "Texto completo: «GNU Lesser General Public License, versión 3» y «GNU General Public License, versión 3», en el apartado 5.",
        "Lo que Qt lleva de otros, con sus avisos: en el apartado 6."], [])
    indice[0].append(("Qt %s y PySide6 %s" % (vqt, vqt), "LGPL-3.0-only"))
    fw = _ffmpeg_windows()
    partes[0] += _pieza("FFmpeg", "leer y escribir video y sonido", "GPL-3.0-or-later", [
        "Copyright (c) 2000-2026 the FFmpeg developers. https://ffmpeg.org",
        "Es un programa aparte (ffmpeg y ffprobe, en la carpeta «ffmpeg»): este programa lo abre y le da órdenes, no lo lleva mezclado. Es de otros, es\n"
        "libre, y lo puedes copiar, cambiar y repartir con su licencia. Va con la GPL porque lleva x264, x265 y otras bibliotecas que son GPL.",
        "En Windows, la compilación «full» de gyan.dev (https://www.gyan.dev/ffmpeg/builds/); en Mac, la de Martin Riedl\n"
        "(https://ffmpeg.martin-riedl.de, receta en https://git.martin-riedl.de/ffmpeg/build-script).",
        "Código: https://github.com/FFmpeg/FFmpeg · https://code.videolan.org/videolan/x264 · https://bitbucket.org/multicoreware/x265_git",
        "Texto completo: «GNU General Public License, versión 3», en el apartado 5."] + (["La de Windows:\n" + fw] if fw else []) + [" ", "La de Mac:\n" + _texto("ffmpeg_mac.txt")], [])
    indice[0].append(("FFmpeg (programa aparte)", "GPL-3.0-or-later"))
    py = os.path.join(sys.base_prefix, "LICENSE.txt")
    partes[0] += _pieza("Python %d.%d.%d" % sys.version_info[:3], "el lenguaje en que está hecho", "PSF-2.0", ["https://www.python.org. Con lo que trae: OpenSSL 3 (Apache-2.0), "
                        "libffi (MIT), bzip2, Expat, zlib y Zstandard, y las bibliotecas de Visual C++ de Microsoft."],
                        [("LICENSE.txt", _lee(py))] if os.path.exists(py) else [])
    indice[0].append(("Python %d.%d.%d" % sys.version_info[:3], "PSF-2.0"))
    anexos = []
    for nombres, que, nota, extra in LIBRERIAS:
        d = _dist(nombres)
        if not d:
            mal.append((os.name == "nt", "falta «%s» en este Python: su licencia no entra en LICENCIAS.txt" % nombres[0]))
            continue
        n, lic, ts = d.metadata["Name"], _licencia_de(d), _textos_dist(d)
        if not lic:
            mal.append((True, "la librería «%s» no dice su licencia" % n))
        elif not _vale(lic):
            mal.append((True, "la librería «%s» es %s: no puede ir en un programa que se vende" % (n, lic)))
        largos = [x for x in ts if len(x[1]) > 60000]
        ts = [x for x in ts if len(x[1]) <= 60000] + [(x, _texto(x)) for x in extra]
        if not ts and not largos:
            mal.append((True, "la librería «%s» no trae el texto de su licencia" % n))
        anexos += [("%s %s: %s" % (n, d.version, a), b) for a, b in largos]
        partes[0] += _pieza("%s %s" % (n, d.version), que, lic, [nota] + (["Los avisos de lo que lleva de otros: en el apartado 6." if ts else "Su licencia y las de lo que lleva dentro: en el apartado 6."]
                                                                        if largos else []), ts)
        indice[0].append(("%s %s" % (n, d.version), lic))
    partes[0] += _pieza("PyInstaller", "el arranque del programa", "GPL-2.0-or-later WITH Bootloader-exception", [
        "https://pyinstaller.org. Su excepción deja repartir el arranque dentro de cualquier programa, con la licencia que sea."], [])
    indice[0].append(("PyInstaller (el arranque)", "GPL-2.0-or-later WITH Bootloader-exception"))

    # 2. las redes de recursos/modelos
    for rel, _arch, lic, titulo in fm:
        if lic.startswith("la del programa"):                   # propio: aquí solo va lo de otros
            continue
        t = _lee(os.path.join(REC, "modelos", rel))
        cab, _x, resto = t.partition("Este texto tiene que viajar con el programa")
        campos = re.sub(r"(?s)Archivos: .*$", "", "\n".join(cab.split("\n")[2:])).strip("\n")
        bloques = [(b.split("\n")[0].strip("- "), b.split("\n", 1)[1]) for b in re.split(r"(?m)^-{60,}(?= \w)", resto)[1:]] if rel.startswith("recorte_gente") else \
            [(a, b) for a, b in re.findall(r"(?ms)^-{60,}\n([^\n]+)\n-{60,}\n(.*?)(?=^-{60,}\n[^\n]+\n-{60,}\n|\Z)", resto)]
        partes[1] += _pieza(titulo.split(": ", 1)[-1], titulo.split(": ", 1)[0].split(" (")[0].capitalize(), "", [campos], [(a, b.strip("\n")) for a, b in bloques])
        indice[1].append((titulo.split(": ", 1)[-1], lic))

    # 3. letras, iconos y fotos
    for n, (lic, aviso, archivos) in sorted(lt.items()):
        partes[2] += _pieza("Letra " + n, ", ".join(archivos), lic, [aviso] + (["Texto completo: «SIL Open Font License 1.1», en el apartado 5."] if lic == OFL else []), [])
        indice[2].append(("Letra " + n, lic))
    luc = os.path.join(REC, "iconos", "lucide", "LICENSE.txt")
    if os.path.exists(luc):
        partes[2] += _pieza("Lucide", "iconos de la ventana", "ISC (y MIT, los de Feather)", ["https://lucide.dev"], [("LICENSE.txt", _lee(luc))])
        indice[2].append(("Iconos Lucide", "ISC"))
    for c in ("inicio_fotos", "isla_fotos"):
        f = os.path.join(REC, c, "CREDITOS.txt")
        if os.path.exists(f):
            partes[2] += _pieza("Fotos de la ventana (%s)" % c, "", "Unsplash License", [], [("CREDITOS.txt", _lee(f))])
            indice[2].append(("Fotos de la ventana (%s)" % c, "Unsplash License"))

    # 4. las IA que se instalan aparte
    for _id, que, n, lic, aviso, t, origen in ia:
        comun = [x[1] for x in COMUNES if lic == x[0]]
        entre = re.search(r"\((.*)\)\s*$", que)
        partes[3] += _pieza(n, entre.group(1) if entre else que, lic,
                            [aviso, origen and "Origen: " + origen, comun and "Texto completo: «%s», en el apartado 5." % comun[0] or ""], [(t, _texto(t))] if t else [])
        indice[3].append((n, lic))

    nombres = ("EL PROGRAMA", "LAS REDES QUE VAN DENTRO", "LETRAS, ICONOS Y FOTOS", "LAS IA QUE SE INSTALAN APARTE")
    s = _titulo("TRÁILER AUTOMÁTICO · LICENCIAS DE LO QUE LLEVA DE OTROS")
    s += ["", "Tráiler automático es de CINEMA PRODUCTIONS. Para funcionar lleva piezas hechas por otras personas, y a cada una la manda su propia licencia.",
          "Aquí están todas, con su autor, de dónde salen y su texto completo. Si las condiciones del programa dicen otra cosa, para esa pieza vale su licencia.", ""]
    for i, (n, l) in enumerate(zip(nombres, indice), 1):
        s += ["%d. %s" % (i, n)] + ["     %s %s" % ((a + " ").ljust(66, "."), b) for a, b in l] + [""]
    s += ["5. TEXTOS COMPLETOS", "     " + " · ".join(n for _k, n, _f in COMUNES), "", "6. AVISOS QUE TRAEN DENTRO",
          "     Qt · " + " · ".join(a.split(":")[0] for a, _b in anexos), ""]
    for i, (n, l) in enumerate(zip(nombres, partes), 1):
        s += ["", ""] + _titulo("%d. %s" % (i, n)) + l
    s += ["", ""] + _titulo("5. TEXTOS COMPLETOS")
    for _k, n, f in COMUNES:
        s += ["", "-" * ANCHO, n, "-" * ANCHO, "", _texto(f)]
    s += ["", ""] + _titulo("6. AVISOS QUE TRAEN DENTRO") + ["", t3]
    for a, b in anexos:
        s += ["", "-" * ANCHO, a, "-" * ANCHO, "", b]
    return "\n".join(x.rstrip() for x in "\n".join(s).split("\n")) + "\n", mal


# ------------------------------------------------------------------------------------------------------- revisar y el compilado
def _requisitos():
    """[(librería, versión)] que las listas de compilar dicen que van dentro, para ver si una es nueva."""
    r = []
    for f in (os.path.join(PROG, "compilar", "requisitos.txt"), os.path.join(PROG, "compilar", "mac", "requisitos_mac.txt")):
        if os.path.exists(f):
            r += re.findall(r"(?m)^([A-Za-z0-9_.-]+)==([^\s#]+)", _lee(f).split("# --- para probar y compilar")[0])
    return r


def _norma(n):
    return re.sub(r"[-_.]+", "-", n).lower()


def _conocidas():
    return {_norma(x) for l in LIBRERIAS for x in l[0]} | {_norma(x) for x in SIN_TEXTO} | {"pyside6", "pyside6-essentials", "pyside6-addons", "shiboken6"}


def revisar():
    texto, mal = hacer()
    solo_mac = {"dmgbuild", "cryptography"}                                    # no van en la app: preparan la compilación
    for n, _v in _requisitos():
        if _norma(n) in PROHIBIDAS:
            mal.append((True, "«%s» está en los requisitos: %s" % (n, PROHIBIDAS[_norma(n)])))
        elif _norma(n) not in _conocidas() | solo_mac:
            mal.append((True, "librería nueva SIN MIRAR: «%s» está en los requisitos y no en LIBRERIAS (licencias.py)" % n))
    if not os.path.exists(SALIDA):
        mal.append((True, "no existe recursos/licencias/LICENCIAS.txt: corre licencias.py"))
    elif _lee(SALIDA) != texto.strip("\n"):
        mal.append((True, "LICENCIAS.txt está viejo (cambió una versión, un modelo o un texto): corre licencias.py"))
    return mal


def compilado(carpeta):
    """[(grave, qué)] de un programa ya compilado: la carpeta de Windows (la del .exe) o la .app."""
    mal, mios = [], {os.path.splitext(f)[0] for g in GRUPOS for f in os.listdir(os.path.join(PROG, g)) if f.endswith(".py")}
    dentro = next((x for x in (os.path.join(carpeta, "_internal"), os.path.join(carpeta, "Contents", "Frameworks")) if os.path.isdir(x)), carpeta)
    raices = [dentro] + [x for x in (os.path.join(carpeta, "Contents", "Resources"),) if os.path.isdir(x)]
    if not any(os.path.exists(os.path.join(r, "recursos", "licencias", "LICENCIAS.txt")) for r in raices):
        mal.append((True, "el compilado no lleva recursos/licencias/LICENCIAS.txt"))
    # las librerías: lo que hay compilado dentro (.pkg) y las carpetas y archivos sueltos
    nombres = set()
    try:
        from PyInstaller.archive.readers import CArchiveReader
        for r, _ds, fs in os.walk(carpeta):
            for f in (x for x in fs if x.lower().endswith(".pkg") or (x == "TrailerAutomatico" and r.endswith("MacOS"))):
                a = CArchiveReader(os.path.join(r, f))
                for n in (n for n in a.toc if n.lower().endswith(".pyz")):
                    nombres |= {m.split(".")[0] for m in a.open_embedded_archive(n).toc}
    except Exception as e:
        mal.append((False, "no pude mirar los módulos compilados (%s)" % e))
    from importlib.metadata import packages_distributions
    de = packages_distributions()
    conocidas = _conocidas()
    for m in sorted(x for x in nombres - set(sys.stdlib_module_names) - mios - {"pyi_splash", "__main__"} if not x.startswith("_sysconfigdata")):
        d = [MODULO_DE[m]] if m in MODULO_DE else de.get(m) or []
        if not d or not any(_norma(x) in conocidas for x in d):
            mal.append((True, "módulo SIN LICENCIA: «%s»%s entró en el programa y no está en LIBRERIAS" % (m, " (%s)" % ", ".join(d) if d else "")))
    for n in sorted(os.listdir(dentro)):
        if os.path.islink(os.path.join(dentro, n)):
            # en Mac, PyInstaller deja aquí un enlace a cada librería («QtCore», «libpng16.16.dylib»…): es de la carpeta donde está la de
            # verdad (PySide6, cv2, PIL), que se mira por su nombre
            va = [x for x in os.readlink(os.path.join(dentro, n)).split("/") if x not in ("..", "Resources", "Frameworks")]
            if len(va) > 1:
                continue
            n = va[-1]
        base = re.sub(r"(\.libs|\.dist-info|-[\d.]+\.dist-info|\.cp\d+.*|\.abi3.*)$", "", n)
        if n.endswith((".py", ".json", ".txt", ".pyc")) or n in ("recursos", "dctl", "qml", "ffmpeg", "cv2.libs", "Desinstalar.command") or re.search(DE_PYTHON, n) or base in mios:
            continue
        d = [MODULO_DE[base]] if base in MODULO_DE else de.get(base) or [base]
        if not any(_norma(x) in conocidas for x in d):
            mal.append((True, "archivo SIN LICENCIA en el compilado: %s" % n))
    # Qt: lo que es solo GPL no puede ir; lo que sobra, pesa
    gpl, demas, peso = {}, 0, 0
    for r, _ds, fs in os.walk(os.path.join(dentro, "PySide6")):
        for f in fs:
            rel = os.path.relpath(os.path.join(r, f), dentro)
            q = _qt_modulo(rel) or ("VirtualKeyboard" if "virtualkeyboard" in f.lower() else None)
            if q and q.startswith(QT_GPL):
                gpl.setdefault(next(x for x in QT_GPL if q.startswith(x)), []).append(f)
            if sobra(rel):
                demas, peso = demas + 1, peso + os.path.getsize(os.path.join(r, f))
    if gpl:
        mal.append((True, "Qt: %s son SOLO GPL (o de pago) y van en el programa (%d archivos): fuera, con licencias.sobra en la receta"
                    % (", ".join("Qt" + x for x in gpl), sum(map(len, gpl.values())))))
    if demas:
        mal.append((False, "Qt: %d archivos (%.0f MB) que el programa no usa" % (demas, peso / 1e6)))
    for n, por in PROHIBIDAS.items():
        if n in nombres or any(os.path.exists(os.path.join(r, n)) for r in raices):
            mal.append((True, "%s ha vuelto a entrar: %s" % (n, por)))
    gpl = set()
    for r, _ds, fs in os.walk(carpeta):
        for f in fs:
            no = next((v for n, v in LETRAS_NO.items() if f.upper().startswith(n)), None)
            if no:
                mal.append((True, "la letra %s no puede ir: %s" % (f, no)))
        for f in (f for f in fs if re.search(r"(?i)\.(dll|pyd|so|dylib|exe)$", f) or (os.sep + "MacOS") in r or ".framework" in r):
            try:
                with open(os.path.join(r, f), "rb") as a:
                    b = a.read()
            except OSError:
                continue
            if os.path.basename(r).lower() != "ffmpeg" and (re.search(GPL_DENTRO[0], f) or any(x in b for x in GPL_DENTRO[1])):
                gpl.add(f)                                # (por su nombre: en Mac cada librería tiene además sus enlaces)
            for d in DIRECCIONES_NO:
                if d in b:
                    mal.append((True, "%s lleva escrita la dirección «%s»: eso manda datos de uso a otros" % (os.path.relpath(os.path.join(r, f), carpeta), d.decode())))
    if gpl:
        mal.append((GPL_DENTRO[2], "%d archivos de un FFmpeg GPL cargados dentro del programa (%s): eso pide que el programa entero sea GPL" % (
            len(gpl), ", ".join(sorted(gpl)))))
    for r, _ds, fs in os.walk(dentro):
        asio = [f for f in fs if re.search(r"(?i)portaudio.*asio", f)]
        if asio:
            mal.append((True, "%s: PortAudio con el ASIO de Steinberg, que pide contrato firmado o GPL; no se usa: fuera" % ", ".join(asio)))
    # ffmpeg
    exe = next((x for r in raices for x in (os.path.join(r, "ffmpeg", "ffmpeg.exe"), os.path.join(r, "ffmpeg", "ffmpeg")) if os.path.isfile(x)), None)
    f = ffmpeg(exe) if exe else None
    if not f:
        mal.append((False, "no pude preguntarle al ffmpeg del compilado con qué licencia va"))
    elif f["nofree"]:
        mal.append((True, "el ffmpeg %s se compiló con --enable-nonfree: NO se puede repartir" % f["version"]))
    elif exe.endswith(".exe") and f["version"] not in (_texto("ffmpeg_windows.txt") if os.path.exists(os.path.join(TEXTOS, "ffmpeg_windows.txt")) else ""):
        mal.append((True, "el ffmpeg del compilado es %s y LICENCIAS.txt habla de otro: corre licencias.py antes de compilar" % f["version"]))
    return mal


# ----------------------------------------------------------------------------------------------------------- lo que Qt trae de otros
def qt(version):
    """textos/qt_terceros.txt: las fichas oficiales (qt_attribution.json) de los módulos que usa el programa, con sus textos."""
    import urllib.request

    def baja(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "licencias"}), timeout=60) as r:
            return r.read().decode("utf-8", "replace")
    fuera = re.compile(r"(?i)wayland|qtsql|qttest|android|gradle|cmake|xcb|evdev|libinput|linux perf")
    fichas, ids = [], set()
    for repo in ("qtbase", "qtdeclarative", "qtsvg", "qtimageformats"):
        arbol = json.loads(baja("https://api.github.com/repos/qt/%s/git/trees/v%s?recursive=1" % (repo, version)))
        for x in arbol["tree"]:
            if not x["path"].endswith("qt_attribution.json") or re.search(r"(^|/)(tests|examples|doc|util)/", x["path"]):
                continue
            j = json.loads(baja("https://raw.githubusercontent.com/qt/%s/v%s/%s" % (repo, version, x["path"])), strict=False)
            for a in (j if isinstance(j, list) else [j]):
                if not fuera.search(" ".join(str(a.get(k)) for k in ("Name", "QDocModule")) + x["path"]):
                    fichas.append(a)
                    ids |= {i for i in re.findall(r"[A-Za-z][\w.+-]+", re.sub(r"\b(AND|OR|WITH)\b", " ", str(a.get("LicenseId") or "")))
                            if not i.startswith(("GPL", "LGPL"))}        # con «OR GPL» se toma la otra
    s = ["Qt %s: lo que lleva de otros" % version, "(las fichas qt_attribution.json de sus repositorios oficiales, https://github.com/qt)", ""]
    for a in sorted(fichas, key=lambda a: a["Name"].lower()):
        c = a.get("Copyright") or ""
        c = "\n".join(c) if isinstance(c, list) else c
        s += ["· %s%s  —  %s" % (a["Name"], " " + a["Version"] if a.get("Version") else "", a.get("LicenseId") or a.get("License"))]
        s += ["    " + x.strip() for x in c.strip().split("\n") if x.strip()] + ([ "    " + a["Homepage"]] if a.get("Homepage") else [])
    for i in sorted(ids):
        for repo in ("qtbase", "qtdeclarative", "qtimageformats"):
            try:
                t = baja("https://raw.githubusercontent.com/qt/%s/v%s/LICENSES/%s.txt" % (repo, version, i))
            except Exception:
                continue
            s += ["", "--- Texto de %s" % i, "", t.replace("\r\n", "\n").strip("\n")]
            break
        else:
            print("  sin texto de", i)
    with open(os.path.join(TEXTOS, "qt_terceros.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(x.rstrip() for x in "\n".join(s).split("\n")) + "\n")
    print("qt_terceros.txt: %d piezas, %d textos" % (len(fichas), len(ids)))


def _contar(mal):
    graves = [x for g, x in mal if g]
    for t, l in (("NO PUEDE IR ASÍ:", graves), ("AVISO:", [x for g, x in mal if not g])):
        if l:
            print(t)
            for x in l:
                print("  · " + x)
    if not mal:
        print("licencias: todo lo que lleva el programa tiene la suya y se puede vender dentro.")
    return 1 if graves else 0


def main(a):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if a[:1] == ["qt"] and len(a) == 2:
        return qt(a[1])
    if a[:1] == ["compilado"] and len(a) == 2:
        return _contar(compilado(a[1]))
    if a == ["revisar"]:
        return _contar(revisar())
    if a:
        print(__doc__)
        return 2
    texto, mal = hacer()
    with open(SALIDA, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    print("recursos/licencias/LICENCIAS.txt: %d KB" % (len(texto.encode("utf-8")) // 1000))
    _contar(mal)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

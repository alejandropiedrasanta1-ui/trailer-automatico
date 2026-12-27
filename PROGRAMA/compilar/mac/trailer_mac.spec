# -*- mode: python ; coding: utf-8 -*-
# Receta de PyInstaller para la Mac: TrailerAutomatico.app (la usa construir_mac.sh).
import os
import glob

PROG = os.environ["TRAILER_PROGRAMA"]
FFMPEG = os.environ.get("TRAILER_FFMPEG", "")
ICNS = os.environ.get("TRAILER_ICNS") or None
VERSION = os.environ.get("TRAILER_VERSION", "1.0.0")

# el codigo va en carpetas (nucleo, analisis, armado, entrega, interfaz); en el .exe / .app queda todo junto
GRUPOS = ("nucleo", "analisis", "armado", "entrega", "interfaz")
# (25-dic) ia_local.py y motor_local.py SI van (se quedaban fuera por YOLO, AGPL, que ya no esta): sin ellos, las IA del paquete que
# corren ahi (personas enteras, quien habla, fotos en 3D) le llegarian al cliente y nadie las usaria
propios = [f for g in GRUPOS for f in glob.glob(os.path.join(PROG, g, "*.py"))]
# (1.9.19) la licencia NO va como .py suelto (solo compilada dentro del programa): nadie la edita al lado del .exe
datas = [(f, ".") for f in propios if os.path.basename(f) not in ("licencia.py", "prueba_gratis.py")]     # (24-dic) ni la prueba gratis
for x in ("perfiles_evento.json", "version.txt", "LEEME.txt", "ia.json", "ia_origen.json"):     # las IA que se bajan solas (ia_propia) y las del instalador (ia_origen)
    datas.append((os.path.join(PROG, "config", x), "."))
# el desinstalador va DENTRO de la app (el disco solo trae la app y el enlace a Aplicaciones)
datas.append((os.path.join(PROG, "compilar", "mac", "Desinstalar.command"), "."))
# (1.7) las piezas en QML (interfaz/qml) van junto a todo, en qml/
datas.append((os.path.join(PROG, "interfaz", "qml"), "qml"))
for carpeta in ("recursos", "dctl"):
    ruta = os.path.join(PROG, carpeta)
    if not os.path.isdir(ruta):
        raise SystemExit("Falta la carpeta %s" % ruta)
    datas.append((ruta, carpeta))
if FFMPEG:
    for exe in ("ffmpeg", "ffprobe"):
        if os.path.exists(os.path.join(FFMPEG, exe)):
            datas.append((os.path.join(FFMPEG, exe), "ffmpeg"))
modulos = [os.path.splitext(os.path.basename(f))[0] for f in propios if not f.endswith("trailer_xv.py")]


a = Analysis(
    [os.path.join(PROG, "interfaz", "trailer_xv.py")],
    pathex=[os.path.join(PROG, g) for g in GRUPOS],
    datas=datas,
    # (4-dic) como Windows: cv2 (OpenCV), compression.zstd (grado de 2 nodos, Python 3.14), certifi (HTTPS)
    hiddenimports=modulos + ["PIL.Image", "PIL.ImageOps", "numpy", "logging.handlers", "faulthandler", "onnxruntime",
                             "tempfile", "cv2", "compression.zstd", "certifi"],
    # (25-dic) mediapipe, nunca: manda metricas a Google (analisis/malla_cara.py corre sus redes sin el; licencias.py lo vigila)
    excludes=["mediapipe", "sounddevice", "torch", "torchvision", "torchaudio", "transformers", "sympy", "onnx", "tensorboard", "tensorflow",
              "onnxruntime.transformers", "onnxruntime.quantization", "onnxruntime.training", "onnxruntime.tools",
              "librosa", "numba", "llvmlite", "scipy", "sklearn", "matplotlib", "pandas", "tkinter", "IPython",
              # (1.7) QtQml, QtQuick, QtQuickWidgets, QtNetwork y QtOpenGL SI van: la barra del Inicio es QML (barra_qml.py)
              "PySide6.QtOpenGLWidgets", "PySide6.QtPdf", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.QtMultimedia", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
              "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSvg"],
)
a.datas = [d for d in a.datas if not d[0].replace("\\", "/").lower().startswith("pyside6/translations")]
a.datas = [d for d in a.datas if "/.cf/" not in d[0].replace("\\", "/") and not d[0].lower().endswith("desktop.ini")]
a.datas = [d for d in a.datas if "/musica/xv/" not in d[0].replace("\\", "/").lower()
           and "/musica/_descartadas/" not in d[0].replace("\\", "/").lower()]
# (25-dic) PyInstaller mete TODO lo de Qt: 307 MB que el programa no usa (un navegador entero, el 3D...) y, dentro, módulos que son
# SOLO GPL (Charts, Graphs, Quick3D, VirtualKeyboard...), que no pueden ir en un programa que se vende. Lo que usa, medido: los 125
# QML abren con lo que queda, y de lo que carga el programa abierto solo cae el lector de PDF. Si uno vuelve a colarse,
# revisar_compilado.py despues para la compilación
import sys
sys.path.insert(0, os.path.join(PROG, "herramientas"))
import licencias
a.binaries = [b for b in a.binaries if not licencias.sobra(b[0])]
a.datas = [d for d in a.datas if not licencias.sobra(d[0])]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="TrailerAutomatico", console=False, upx=False,
          argv_emulation=False)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="TrailerAutomatico")
app = BUNDLE(coll, name="TrailerAutomatico.app", icon=ICNS, bundle_identifier="com.cinemaproductions.trailerautomatico",
             info_plist={"CFBundleName": "Tráiler automático", "CFBundleDisplayName": "Tráiler automático",
                         "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION,
                         # (el mínimo de verdad lo pone construir_mac.sh con minimo_macos.py, el que piden sus librerías)
                         "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "14.4",
                         "NSRequiresAquaSystemAppearance": False,
                         # (25-dic) lo que dice macOS cuando pregunta. Al abrir no pregunta nada (nucleo/permisos.py)
                         "NSAppleEventsUsageDescription": "Para apagar la Mac al terminar, si tú lo eliges.",
                         "NSDesktopFolderUsageDescription": "Aquí quedan tus videos terminados.",
                         "NSDocumentsFolderUsageDescription": "Para leer las fotos y videos de tu evento.",
                         "NSDownloadsFolderUsageDescription": "Para leer las fotos y videos de tu evento.",
                         "NSRemovableVolumesUsageDescription": "Para leer las fotos y videos de tu evento.",
                         "NSNetworkVolumesUsageDescription": "Para leer las fotos y videos de tu evento."})

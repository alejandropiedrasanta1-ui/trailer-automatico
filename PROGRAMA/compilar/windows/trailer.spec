# -*- mode: python ; coding: utf-8 -*-
# Receta de PyInstaller del "Trailer automatico" (modo carpeta, sin consola). La usa construir.ps1.
import os
import glob

PROG = os.environ["TRAILER_PROGRAMA"]
FFMPEG = os.environ.get("TRAILER_FFMPEG", "")
ICONO = os.path.join(PROG, "compilar", "icono", "icono.ico")

# el codigo va en carpetas (nucleo, analisis, armado, entrega, interfaz); en el .exe / .app queda todo junto
GRUPOS = ("nucleo", "analisis", "armado", "entrega", "interfaz")
# (25-dic) ia_local.py y motor_local.py SI van (se quedaban fuera por YOLO, AGPL, que ya no esta): sin ellos, las IA del paquete que
# corren ahi (personas enteras, quien habla, fotos en 3D) le llegarian al cliente y nadie las usaria
propios = [f for g in GRUPOS for f in glob.glob(os.path.join(PROG, g, "*.py"))]
# los modulos tambien van como .py: build_trailers.py se ejecuta desde su archivo y carga los demas por ruta
# (1.9.19) la licencia NO va como .py suelto (solo compilada dentro del programa): nadie la edita al lado del .exe
datas = [(f, ".") for f in propios if os.path.basename(f) not in ("licencia.py", "prueba_gratis.py")]     # (24-dic) ni la prueba gratis
for x in ("perfiles_evento.json", "version.txt", "LEEME.txt", "ia.json", "ia_origen.json"):     # las IA que se bajan solas (ia_propia) y las del instalador (ia_origen)
    datas.append((os.path.join(PROG, "config", x), "."))
# (1.7) las piezas en QML (interfaz/qml) van junto a todo, en qml/
datas.append((os.path.join(PROG, "interfaz", "qml"), "qml"))
for carpeta in ("recursos", "dctl"):
    ruta = os.path.join(PROG, carpeta)
    if not os.path.isdir(ruta):
        raise SystemExit("Falta la carpeta %s" % ruta)
    datas.append((ruta, carpeta))
if FFMPEG:
    for exe in ("ffmpeg.exe", "ffprobe.exe"):
        datas.append((os.path.join(FFMPEG, exe), "ffmpeg"))

modulos = [os.path.splitext(os.path.basename(f))[0] for f in propios if not f.endswith("trailer_xv.py")]

def _directml():
    try:
        import onnxruntime
        dll = os.path.join(os.path.dirname(onnxruntime.__file__), "capi", "DirectML.dll")
        return [(dll, os.path.join("onnxruntime", "capi"))] if os.path.isfile(dll) else []
    except Exception:
        return []


a = Analysis(
    [os.path.join(PROG, "interfaz", "trailer_xv.py")],
    pathex=[os.path.join(PROG, g) for g in GRUPOS],
    # (4-dic) onnxruntime-directml: los modelos ONNX van en la tarjeta (rendimiento.sesion_onnx); su DirectML.dll
    binaries=_directml(),
    datas=datas,
    # onnxruntime: el recorte de persona (armado/recorte.py, BiRefNet_lite en recursos/modelos/recorte_gente)
    hiddenimports=modulos + ["PIL.Image", "PIL.ImageOps", "numpy", "winreg", "logging.handlers", "faulthandler",
                             "onnxruntime", "winsound", "tempfile", "cv2", "compression.zstd"],      # winsound: oir canciones e intros (Ajustes)
    # (1.6.2) onnxruntime arrastraba torch entero (el instalador paso de 560 MB a 1,1 GB): el recorte solo usa la sesion
    # (25-dic) mediapipe, nunca: manda metricas a Google (analisis/malla_cara.py corre sus redes sin el; licencias.py lo vigila)
    excludes=["mediapipe", "sounddevice", "torch", "torchvision", "torchaudio", "transformers", "sympy", "onnx", "tensorboard", "tensorflow",
              "onnxruntime.transformers", "onnxruntime.quantization", "onnxruntime.training", "onnxruntime.tools",
              "librosa", "numba", "llvmlite", "scipy", "sklearn", "matplotlib", "pandas", "tkinter", "IPython",
              # (1.7) QtQml, QtQuick, QtQuickWidgets, QtNetwork y QtOpenGL SI van: la barra del Inicio es QML (barra_qml.py)
              "PySide6.QtOpenGLWidgets", "PySide6.QtPdf", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.QtMultimedia", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
              "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSvg"],
    noarchive=False,
)
# lo que no hace falta y pesa (lecciones de CineCaptions): OpenGL por software y traducciones de Qt
a.binaries = [b for b in a.binaries if "opengl32sw" not in b[0].lower()]
a.datas = [d for d in a.datas if not d[0].replace("\\", "/").lower().startswith("pyside6/translations")]
# el icono de las carpetas del proyecto (desktop.ini y .cf, iconos_carpetas.py) no va en el programa
a.datas = [d for d in a.datas if "/.cf/" not in d[0].replace("\\", "/") and not d[0].lower().endswith("desktop.ini")]
# recursos/musica/xv es la primera prueba de la musica propia (ya copiada a las carpetas de estilo): no va en el programa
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

# (1.6.0) datos del .exe (Propiedades > Detalles, Administrador de tareas, avisos de Windows): sin ellos Windows lo
# mostraba como «TrailerAutomatico.exe», sin nombre ni empresa
from PyInstaller.utils.win32.versioninfo import (VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable,
                                                  StringStruct, VarFileInfo, VarStruct)
VER = open(os.path.join(PROG, "config", "version.txt"), encoding="utf-8").read().strip()
NUMS = tuple(int(x) for x in (VER.split(".") + ["0", "0", "0"])[:4])
VERSION_EXE = os.path.join(os.environ.get("TEMP", PROG), "trailer_version_exe.txt")
with open(VERSION_EXE, "w", encoding="utf-8") as f:
    f.write(str(VSVersionInfo(
        ffi=FixedFileInfo(filevers=NUMS, prodvers=NUMS, mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1,
                          subtype=0x0, date=(0, 0)),
        kids=[StringFileInfo([StringTable("0C0A04B0", [
                  StringStruct("CompanyName", "CINEMA PRODUCTIONS"),
                  StringStruct("FileDescription", "Tráiler automático"),
                  StringStruct("FileVersion", VER),
                  StringStruct("InternalName", "TrailerAutomatico"),
                  StringStruct("LegalCopyright", "© CINEMA PRODUCTIONS"),
                  StringStruct("OriginalFilename", "TrailerAutomatico.exe"),
                  StringStruct("ProductName", "Tráiler automático"),
                  StringStruct("ProductVersion", VER)])]),
              VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])])])))

# (30-nov, un usuario con Kaspersky: «Permission denied: TrailerAutomatico.exe» al importar licencia, que solo va
# compilada DENTRO del archivo de modulos) con el archivo pegado al .exe, cada import tardio LEE el propio .exe y el
# antivirus que lo marco se lo niega. append_pkg=False: los modulos van al lado (TrailerAutomatico.pkg) y el .exe es
# solo el lanzador (mas chico: tambien menos sospechoso para los antivirus)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="TrailerAutomatico", console=False, upx=False,
          icon=ICONO if os.path.exists(ICONO) else None, version=VERSION_EXE, append_pkg=False)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="TrailerAutomatico")

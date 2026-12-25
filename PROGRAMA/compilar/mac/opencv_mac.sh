#!/bin/bash
# opencv_mac.sh - (25-dic) OpenCV para la Mac SIN el FFmpeg que trae la rueda de PyPI. Esa rueda carga dentro del programa libx264, libx265,
# librubberband, libvidstab y libpostproc, que son GPL (su FFmpeg lleva escrito --enable-gpl): no pueden ir en un programa que se vende. En
# Windows no pasa: alli su FFmpeg es LGPL. Es el mismo codigo y la misma version (requisitos_mac.txt), compilado aqui: sin FFmpeg, sin nada de
# Homebrew y para macOS 14, con lo que ademas se van unas 90 librerias. El video lo abre con AVFoundation, lo que trae macOS.
#   bash opencv_mac.sh <carpeta donde dejar la rueda>        (unos 20 min; si ya esta ahi, no la rehace)
# Que da lo mismo que la de PyPI: comparar_opencv.py. El trabajo de GitHub: «Motores de IA», solo = opencv.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
SALIDA="$(mkdir -p "$1" && cd "$1" && pwd)"
V="$(sed -n 's/^opencv-python-headless==\([0-9.]*\).*/\1/p' "$AQUI/requisitos_mac.txt")"
[ -n "$V" ] || { echo "no encuentro la version de OpenCV en requisitos_mac.txt"; exit 1; }
PY="${TRAILER_PYTHON:-python3}"
if ! ls "$SALIDA"/opencv_python_headless-"$V"-*.whl >/dev/null 2>&1; then
    export MACOSX_DEPLOYMENT_TARGET=14.0 ENABLE_HEADLESS=1 ENABLE_CONTRIB=0
    CMAKE_BUILD_PARALLEL_LEVEL="$(sysctl -n hw.ncpu)"; export CMAKE_BUILD_PARALLEL_LEVEL
    # lo que abre imagenes, el que trae OpenCV (sus propios jpeg, png, tiff y webp); fuera lo que buscaria en Homebrew o el programa no usa
    export CMAKE_ARGS="-DWITH_FFMPEG=OFF -DWITH_GSTREAMER=OFF -DWITH_OPENEXR=OFF -DBUILD_OPENEXR=OFF -DWITH_AVIF=OFF -DWITH_JPEGXL=OFF \
-DWITH_GDAL=OFF -DWITH_GDCM=OFF -DWITH_TESSERACT=OFF -DWITH_VTK=OFF -DWITH_QT=OFF -DWITH_EIGEN=OFF -DWITH_OPENVINO=OFF -DWITH_TBB=OFF \
-DBUILD_ZLIB=ON -DBUILD_JPEG=ON -DBUILD_PNG=ON -DBUILD_TIFF=ON -DBUILD_WEBP=ON -DBUILD_OPENJPEG=ON -DBUILD_PROTOBUF=ON \
-DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_IGNORE_PREFIX_PATH=/opt/homebrew;/usr/local"
    "$PY" -m pip wheel --progress-bar off --no-deps --no-binary opencv-python-headless "opencv-python-headless==$V" -w "$SALIDA" -v 2>&1 \
        | grep -vE '^\s*\[[0-9]+/[0-9]+\]|^\s*(copying|adding|creating|running) ' | tail -n 400
fi
RUEDA="$(ls "$SALIDA"/opencv_python_headless-"$V"-*.whl | head -1)"
echo "rueda: $(basename "$RUEDA") · $(($(stat -f%z "$RUEDA") / 1000000)) MB"
# dentro no puede ir ninguna libreria de fuera de macOS, ni nada compilado como GPL
OBRA="$(mktemp -d)"
ditto -x -k "$RUEDA" "$OBRA"
"$PY" - "$AQUI" "$OBRA" <<'FIN'
import os
import re
import sys
sys.path.insert(0, sys.argv[1])
import piezas_mac
mal = []
for c, _d, fs in os.walk(sys.argv[2]):
    for f in fs:
        r = os.path.join(c, f)
        d = piezas_mac.lee(r) if os.path.getsize(r) > 4096 else None
        if d is None:
            continue
        fuera = [x for x, _floja in d[0] if not x.startswith(("/usr/lib/", "/System/"))]
        with open(r, "rb") as a:
            gpl = sorted(set(re.findall(rb"--enable-(?:gpl|nonfree)|libx26[45]|librubberband|libvidstab", a.read())))
        print("  %s: %d librerias, todas de macOS: %s · GPL: %s" % (os.path.relpath(r, sys.argv[2]), len(d[0]), not fuera, gpl or "nada"))
        mal += fuera + gpl
sys.exit("OpenCV sigue llevando algo de fuera: %s" % mal if mal else 0)
FIN

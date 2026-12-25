# -*- coding: utf-8 -*-
"""
comparar_opencv.py - (25-dic) ¿El OpenCV que compilamos (opencv_mac.sh) da lo mismo que el de PyPI? Corre lo que usa el programa (leer y escribir
fotos, reducir, girar, desenfocar, flujo optico, encajar, caras) sobre las fotos de boda del repositorio y compara los numeros.

    python3 comparar_opencv.py calcula <salida.npz>          con el cv2 de ESE Python
    python3 comparar_opencv.py compara <a.npz> <b.npz>       sale con 1 si algo cambia mas de lo que se nota
"""
import glob
import os
import sys
import time

import numpy as np

PROG = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def calcula(salida):
    import cv2
    cv2.setNumThreads(3)
    r, t = {}, {}

    def da(nombre, f):
        t0 = time.time()
        v = f()
        t[nombre] = time.time() - t0
        if v is not None:
            r[nombre] = np.asarray(v, dtype=np.float32)
        return v
    crudas = [open(f, "rb").read() for f in sorted(glob.glob(os.path.join(PROG, "recursos", "inicio_fotos", "boda_*.jpg")))]
    fotos = [cv2.imdecode(np.frombuffer(c, np.uint8), cv2.IMREAD_COLOR) for c in crudas]
    a, b = fotos[9], fotos[10]
    b = cv2.resize(b, (a.shape[1], a.shape[0]))
    ga, gb = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (a, b))
    for i in (0, 8, 9):
        da("leer_%d" % i, lambda i=i: fotos[i])
    da("leer_a_la_mitad", lambda: cv2.imdecode(np.frombuffer(crudas[9], np.uint8), cv2.IMREAD_REDUCED_COLOR_2))
    da("escribir_jpg", lambda: cv2.imdecode(cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 90])[1], cv2.IMREAD_COLOR))
    grande = cv2.resize(a, (2400, 1600), interpolation=cv2.INTER_CUBIC)
    for n in ("LINEAR", "AREA", "CUBIC", "LANCZOS4"):
        da("cambiar_tamano_" + n, lambda n=n: cv2.resize(grande, (853, 569), interpolation=getattr(cv2, "INTER_" + n)))
    m = cv2.getRotationMatrix2D((400, 300), 7.3, 1.17)
    da("girar", lambda: cv2.warpAffine(grande, m, (1280, 720), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT))
    da("girar_cubico", lambda: cv2.warpAffine(grande, m, (1280, 720), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE))
    da("desenfocar", lambda: cv2.GaussianBlur(grande.astype(np.float32) / 255, (0, 0), 22))
    da("bordes", lambda: cv2.Sobel(ga, cv2.CV_32F, 1, 0))
    da("abrir", lambda: cv2.morphologyEx(ga, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))))
    da("distancia", lambda: cv2.distanceTransform((ga > 90).astype(np.uint8), cv2.DIST_L2, 5))
    da("trozos", lambda: cv2.connectedComponentsWithStats((ga > 120).astype(np.uint8))[2])
    movida = cv2.warpAffine(ga, np.float32([[1, 0, 3.4], [0, 1, -2.1]]), (ga.shape[1], ga.shape[0]), borderMode=cv2.BORDER_REPLICATE)
    for n in ("MEDIUM", "ULTRAFAST"):
        da("flujo_" + n, lambda n=n: cv2.DISOpticalFlow_create(getattr(cv2, "DISOPTICAL_FLOW_PRESET_" + n)).calc(ga, movida, None))
    p = cv2.goodFeaturesToTrack(ga, 200, 0.01, 7)
    q, ok, _e = cv2.calcOpticalFlowPyrLK(ga, movida, p, None)
    da("encajar", lambda: cv2.estimateAffinePartial2D(p[ok == 1], q[ok == 1], method=cv2.RANSAC)[0])
    da("encajar_ecc", lambda: cv2.findTransformECC(ga, movida, np.eye(2, 3, dtype=np.float32), cv2.MOTION_AFFINE,
                                                   (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-5))[1])
    modelo = glob.glob(os.path.join(PROG, "recursos", "modelos", "face_detection_yunet*.onnx"))[0]
    for i in (8, 9, 10, 17):
        f = cv2.resize(fotos[i], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        d = cv2.FaceDetectorYN.create(modelo, "", (f.shape[1], f.shape[0]), 0.6, 0.3, 5000)
        da("caras_%d" % i, lambda d=d, f=f: (lambda c: np.zeros((0, 15)) if c is None else c[np.argsort(c[:, 0])])(d.detect(f)[1]))
    luz = os.path.join(PROG, "recursos", "overlays", "LUZ_CALIDA_H.mp4")
    if os.path.isfile(luz):
        cap, fr = cv2.VideoCapture(luz), []
        while len(fr) < 240:
            si, im = cap.read()
            if not si:
                break
            fr.append(cv2.resize(im, (48, 27), interpolation=cv2.INTER_AREA))
        r["video_cuadros"] = np.float32([len(fr)])
        if fr:
            r["video"] = np.float32(fr[:200])
    np.savez(salida, **r)
    info = cv2.getBuildInformation()
    print("OpenCV %s · %d cosas · %.2f s · FFMPEG: %s · AVFoundation: %s" % (
        cv2.__version__, len(r), sum(t.values()), *(next((x.split(":")[1].strip() for x in info.splitlines() if x.strip().startswith(k)), "no")
                                                    for k in ("FFMPEG", "AVFoundation"))))
    for k, s in sorted(t.items(), key=lambda x: -x[1])[:5]:
        print("   %-22s %.0f ms" % (k, 1000 * s))


def compara(ra, rb):
    a, b, mal = np.load(ra), np.load(rb), 0
    for k in sorted(set(a.files) | set(b.files)):
        if k not in a.files or k not in b.files or a[k].shape != b[k].shape:
            print("FALLA  %-22s %s / %s" % (k, a[k].shape if k in a.files else "no esta", b[k].shape if k in b.files else "no esta"))
            mal += 1
            continue
        d = np.abs(a[k] - b[k])
        media, peor = float(d.mean()) if d.size else 0.0, float(d.max()) if d.size else 0.0
        # imagenes de 0 a 255: una media de 0,5 no se ve. Medidas (caras, encajes, flujo): en pixeles. El video lo abre otro: solo su color
        bien = media <= (6.0 if k == "video" else 0.5)
        mal += not bien
        print("%s %-22s media %.4f · lo que mas %.3f%s" % ("OK    " if bien else "FALLA ", k, media, peor, " · identico" if peor == 0 else ""))
    print("\n%s" % ("DA LO MISMO" if not mal else "%d COSAS CAMBIAN" % mal))
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(calcula(sys.argv[2]) if sys.argv[1] == "calcula" else compara(sys.argv[2], sys.argv[3]))

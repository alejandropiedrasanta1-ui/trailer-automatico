# -*- coding: utf-8 -*-
"""probar_tarjeta_cae.py - (31-dic) La tarjeta se cae a la mitad de una toma firme, de un proxy o del vuelo del dron: nada se queda esperando, el proxy sale
igual y no queda basura. En Mac, con la tarjeta de Apple (ahí el ffmpeg caído puede quedarse «saliendo» para siempre: nucleo/ffmpeg_vivo.py); en Windows, con
el procesador haciéndose pasar por ella.

    python PROGRAMA/herramientas/probar_tarjeta_cae.py [--veces 6] [--ffmpeg <carpeta>]
"""
import argparse
import faulthandler
import os
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(AQUI)
TMP = tempfile.mkdtemp(prefix="cae_")
MAC = sys.platform == "darwin"
os.environ.update(TRAILER_DATOS=TMP, TRAILER_CASA=TMP, TRAILER_NO_ESCRIBIR_MATERIAL="1")
if not MAC:
    os.environ["TRAILER_CODIFICADOR"] = "libx265"
sys.path[:0] = [os.path.join(P, d) for d in ("nucleo", "armado", "analisis", "entrega")]
TOPE_S, FALLOS = 150.0, []


class Cae:
    """subprocess en el que el primero que codifica con `codec` se cae a los `cuando` segundos."""

    def __init__(self, codec, cuando):
        self.codec, self.cuando, self.van = codec, cuando, 0

    def __getattr__(self, n):
        return getattr(subprocess, n)

    def Popen(self, orden, **k):
        p = subprocess.Popen(orden, **k)
        if self.codec in orden:
            self.van += 1
            if self.van == 1:
                threading.Timer(self.cuando, p.kill).start()
        return p

    def run(self, orden, capture_output=False, timeout=None, **k):
        if self.codec not in orden:
            return subprocess.run(orden, capture_output=capture_output, timeout=timeout, **k)
        p = self.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **k)
        a, b = p.communicate(timeout=timeout)
        return subprocess.CompletedProcess(orden, p.returncode, a, b)


def di(bien, que, dato=""):
    print("%s  %s%s" % ("bien" if bien else "MAL ", que, "  (%s)" % dato if dato else ""), flush=True)
    if not bien:
        FALLOS.append(que)


def en_plazo(hace, que):
    """Lo que devuelve, o None y en rojo si no vuelve a tiempo (y entonces dice dónde se quedó cada hilo, y se acaba)."""
    r, h = [], None
    h = threading.Thread(target=lambda: r.append(hace()), daemon=True)
    t = time.time()
    h.start()
    h.join(TOPE_S)
    if h.is_alive():
        di(False, "%s: %d s y no vuelve" % (que, TOPE_S))
        faulthandler.dump_traceback(all_threads=True)
        sys.stdout.flush()
        os._exit(3)
    return (r or [None])[0], time.time() - t


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--veces", type=int, default=6)
    a.add_argument("--ffmpeg", default="")
    a = a.parse_args()
    if a.ffmpeg:
        os.environ["PATH"] = a.ffmpeg + os.pathsep + os.environ["PATH"]
    import numpy as np
    import editable
    import ffmpeg_vivo
    import firme as F
    import firme_archivo as A
    import vuelo_fluido as V
    toma = os.path.join(TMP, "toma.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=12", "-f", "lavfi", "-i", "sine=440:d=12", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", toma], check=True)
    r = ffmpeg_vivo.correr(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", toma], 30, text=True)
    di(r.returncode == 0 and abs(float(r.stdout) - 12) < 0.2, "correr: devuelve lo que dice", r.stdout.strip())
    di(ffmpeg_vivo.correr(["ffmpeg", "-v", "error", "-i", os.path.join(TMP, "no_hay.mp4"), "-f", "null", "-"], 30).returncode != 0, "correr: y si falla, lo dice")
    s = F.sonda(toma)
    G, t = F.leer(toma, 0.5, 11.0)
    ks = np.arange(10, 280)
    q, S = F.Curva(t[0] - 0.05, 1 / 60.0, np.zeros((int(60 * 12), 6))), np.zeros((len(ks), 6))
    S[:, 0] = 0.5

    def firme(sal):
        return A.hacer(toma, sal, t[ks], q, 0.0, S, 1.0, G.shape[1], ritmo=s["r_txt"], desde=int(round(t[ks[0]] * s["r"])))
    cod = A.codificador()
    print("tomas firmes con %s · proxies con %s" % (cod[0], editable._codificador()[0]), flush=True)
    if MAC:
        di("videotoolbox" in cod[0], "en Mac, la de Apple")
    # (en las Mac de GitHub la de Apple solo hace HEVC: los proxies van allí con el procesador, que es el recambio y no tiene otro)
    tarjeta = editable._codificador() if MAC else ("libx265", ["-preset", "ultrafast", "-crf", "30", "-x265-params", "log-level=error"])
    if MAC and "videotoolbox" not in tarjeta[0]:
        tarjeta = (cod[0], ["-b:v", "6M", "-allow_sw", "1"])
    sana, tarda = en_plazo(lambda: firme(os.path.join(TMP, "sana.mov")), "una toma firme")
    di(sana, "sin caídas, la toma firme sale", "%.1f s" % tarda)
    modulos = (ffmpeg_vivo, A, V, editable)
    for k in range(a.veces):
        cuando = 0.15 + 0.85 * k / max(1, a.veces - 1)
        A._COD.update(n=cod[0], a=cod[1])
        for que, codec, hace in (
                ("toma firme", cod[0], lambda: firme(os.path.join(TMP, "f%d.mov" % k))),
                ("proxy", tarjeta[0], lambda: editable.hacer_proxy(copia, print, tarjeta)),
                ("vuelo del dron", cod[0], lambda: V.hacer(toma, 6.0, 3.0, 5.0, 3.5, os.path.join(TMP, "v%d.mov" % k), ()))):
            copia = os.path.join(TMP, "p%d_%s.mp4" % (k, que[:2]))
            with open(toma, "rb") as x, open(copia, "wb") as y:
                y.write(x.read())
            falso = Cae(codec, cuando)
            for m in modulos:
                m.subprocess = falso

            def seguro():
                try:
                    return hace()
                except Exception as ex:              # (el que lo pide lo atrapa: aquí importa que vuelva)
                    return "error: %s" % str(ex)[:80]
            sale, tarda = en_plazo(seguro, que)
            for m in modulos:
                m.subprocess = subprocess
            basura = [f for f in os.listdir(TMP) if ".haciendo." in f]
            bien = not basura and falso.van and (que != "proxy" or isinstance(sale, str) and os.path.isfile(sale) and F.sonda(sale)["n"] > 300)
            di(bien, "%d/%d %s: se cae a los %.2f s" % (k + 1, a.veces, que, cuando), "%.1f s · %s%s" % (tarda, os.path.basename(str(sale)), " · queda " + basura[0] if basura else ""))
    A._COD.update(n=cod[0], a=cod[1])
    otra, tarda = en_plazo(lambda: firme(os.path.join(TMP, "despues.mov")), "la de después")
    di(otra, "y la toma de después sale", "%.1f s" % tarda)
    print("TODO BIEN" if not FALLOS else "FALLAN %d: %s" % (len(FALLOS), " · ".join(FALLOS[:6])), flush=True)
    os._exit(1 if FALLOS else 0)


if __name__ == "__main__":
    main()

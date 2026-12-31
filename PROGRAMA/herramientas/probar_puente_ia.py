# -*- coding: utf-8 -*-
"""
probar_puente_ia.py - (31-dic) El puente de la IA grande (servidor_llama.py) con dos programas que lo comparten y uno que se va: sin
tarjeta y sin modelo, con un llama-server de mentira. Antes, quien llegaba segundo perdía sus preguntas con un «error 500». Dice «bien»
o «MAL» de cada caso y sale con 1 si alguno falla.

    python PROGRAMA/herramientas/probar_puente_ia.py
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
PUENTE = os.path.join(os.path.dirname(AQUI), "analisis", "servidor_llama.py")
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
os.environ.setdefault("TRAILER_DATOS", tempfile.mkdtemp(prefix="puente_"))
os.environ.update(TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1", CUDA_VISIBLE_DEVICES="-1")
import rutas                                                          # noqa: E402,F401
import vision_ia                                                      # noqa: E402

MOTOR = '''
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def r(s, d):
        b = json.dumps(d).encode(); s.send_response(200); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s): s.r({"status": "ok"})
    def do_POST(s):
        s.rfile.read(int(s.headers.get("Content-Length") or 0)); time.sleep(TARDA)
        s.r({"choices": [{"message": {"content": "hola"}}], "timings": {}})
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
'''
MAL = []


def ver(que, bien, dio=""):
    print("  %s  %s%s" % ("bien" if bien else "MAL ", que, "" if bien else "   -> %s" % (dio,)))
    if not bien:
        MAL.append(que)


def pide(url, camino, cuerpo=None, plazo=40.0):
    r = urllib.request.Request(url + camino, data=json.dumps(cuerpo).encode() if cuerpo is not None else None)
    with urllib.request.urlopen(r, timeout=plazo) as x:
        return json.load(x)


CHAT = {"messages": [{"role": "user", "content": "hola"}]}


class Puente:
    """El puente de verdad con el motor de mentira y un «programa» que lo encendió (un Python dormido)."""

    def __init__(self, puerto, tarda):
        d = tempfile.mkdtemp(prefix="motor_")
        with open(os.path.join(d, "motor.py"), "w") as f:
            f.write(MOTOR.replace("TARDA", str(tarda)))
        # el motor se llama con las opciones de llama-server: un .exe no hay, así que un lanzador pone delante el Python
        lanza = os.path.join(d, "puente.py")
        with open(lanza, "w", encoding="utf-8") as f:
            f.write("import runpy, subprocess, sys\nP = subprocess.Popen\n"
                    "def popen(o, *a, **k):\n    return P([sys.executable, %r] + o[1:] if o[0] == %r else o, *a, **k)\n"
                    "subprocess.Popen = popen\nsys.argv = [%r] + sys.argv[1:]\nrunpy.run_path(%r, run_name='__main__')\n" % (
                        os.path.join(d, "motor.py"), os.path.join(d, "motor.py"), PUENTE, PUENTE))
        modelo = os.path.join(d, "m.gguf")
        open(modelo, "wb").close()
        self.dueno = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        self.url = "http://127.0.0.1:%d" % puerto
        self.p = subprocess.Popen([sys.executable, lanza, "--puerto", str(puerto), "--motor", os.path.join(d, "motor.py"),
                                   "--modelo", modelo, "--padre", str(self.dueno.pid)], stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                pide(self.url, "/api/version", plazo=1.0)
                return
            except OSError:
                time.sleep(0.25)
        raise SystemExit("el puente no arrancó")

    def cerrar(self):
        for p in (self.dueno, self.p):
            if p.poll() is None:
                p.kill()


print("Otro programa lo usa y el que lo encendió se va:")
a = Puente(11871, 1)
try:
    vision_ia._gemma["proc"] = None
    vision_ia._adoptar_gemma(a.url)                                   # lo mismo que hace _arrancar_gemma al encontrarlo encendido
    ver("contesta antes", pide(a.url, "/api/chat", CHAT)["message"]["content"] == "hola")
    a.dueno.kill()
    time.sleep(12)
    ver("sigue encendido para el otro", a.p.poll() is None)
    try:
        ver("y le contesta", pide(a.url, "/api/chat", CHAT)["message"]["content"] == "hola")
    except OSError as ex:
        ver("y le contesta", False, ex)
finally:
    a.cerrar()

print("Nadie más lo usa: se cierra con quien lo encendió")
b = Puente(11873, 1)
try:
    b.dueno.kill()
    for _ in range(24):
        if b.p.poll() is not None:
            break
        time.sleep(0.5)
    ver("cerrado", b.p.poll() is not None)
finally:
    b.cerrar()

print("Se va con una pregunta a medias de alguien que no avisó:")
c = Puente(11875, 30)
try:
    dio = []

    def pregunta():
        try:
            dio.append(pide(c.url, "/api/chat", CHAT))
        except Exception as ex:
            dio.append(ex)
    h = threading.Thread(target=pregunta)
    h.start()
    time.sleep(2.5)
    c.dueno.kill()
    h.join(25)
    ver("se nota como caída (y se vuelve a preguntar)", bool(dio) and isinstance(dio[0], Exception) and vision_ia._se_corto(dio[0]),
        repr(dio))
finally:
    c.cerrar()

print("TODO BIEN" if not MAL else "FALLAN %d: %s" % (len(MAL), ", ".join(MAL)))
sys.exit(1 if MAL else 0)

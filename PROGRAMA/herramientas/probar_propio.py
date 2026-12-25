# -*- coding: utf-8 -*-
"""
probar_propio.py - (25-dic) Armar y entregar SIN ningún editor (TRAILER_EDITOR=propio: davinci_virtual + motor_propio) con una copia
de datos ya analizada, sin abrir DaVinci ni escribir en el material.

    python probar_propio.py armar v1min|1min|3min|15min|30min|plantilla:<NOMBRE> [--render]   arma (y entrega) ese video
    python probar_propio.py comparar "VERTICAL 1min" <vistas_previas de DaVinci>.json         la línea de aquí contra la de DaVinci
    python probar_propio.py hoja <linea.json> <hoja.jpg> [--cada 1] [--de s] [--a s] [--col 10]   mirar la línea sin hacer el video
    python probar_propio.py sintetico [carpeta]        el motor entero con material inventado: ni datos, ni tomas de nadie (Windows y Mac)
    python probar_propio.py render <linea.json> <salida.mov> [--de s] [--a s]                 solo el motor, de una línea guardada
TRAILER_DATOS (obligatorio) = la copia; TRAILER_SALIDA = dónde salen los videos.
"""
import json
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for _k, _v in (("TRAILER_EDITOR", "propio"), ("TRAILER_NO_ESCRIBIR_MATERIAL", "1"), ("TRAILER_LIBERAR", "0"), ("TRAILER_AVISOS", "0"),
               ("TRAILER_IA_DESCARGA", "0"), ("TRAILER_PACKS", "0"), ("TRAILER_GEMMA_PUERTO", "11479")):
    os.environ.setdefault(_k, _v)

T0 = time.time()
_REEMPLAZAR = os.replace


def _con_paciencia(a, b):
    """(en esta PC, con varias pruebas a la vez, el antivirus tiene material.json abierto un instante al guardarlo)"""
    for vez in range(40):
        try:
            return _REEMPLAZAR(a, b)
        except PermissionError:
            if vez == 39:
                raise
            time.sleep(0.25)


os.replace = _con_paciencia
if os.environ.get("PILAS"):                          # dónde está cada hilo cada PILAS segundos (si algo se queda parado)
    import faulthandler
    faulthandler.dump_traceback_later(float(os.environ["PILAS"]), repeat=True, file=open(os.environ.get("PILAS_EN", "pilas.txt"), "w"))


def con_pocos_nucleos(n):
    """NUCLEOS=8: este proceso y todo lo que abra, en 8 hilos del procesador (como en una laptop, para medir)."""
    import ctypes
    k = ctypes.windll.kernel32
    k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k.SetProcessAffinityMask(ctypes.c_void_p(-1), (1 << n) - 1)
    os.cpu_count = lambda: n


def log(m):
    print("%s %5.0f s  %s" % (time.strftime("%H:%M:%S"), time.time() - T0, m), flush=True)


def _motor():
    if not os.environ.get("TRAILER_DATOS"):
        sys.exit("Falta TRAILER_DATOS (una copia de los datos).")
    import rutas  # noqa: F401
    import motor
    import davinci_virtual
    davinci_virtual.instalar(motor)
    return motor


def armar(que, render):
    import licencia
    licencia.exigir = lambda *_a, **_k: None         # (desde el código no se pide; aquí tampoco)
    motor = _motor()
    est = motor.leer_estado()
    op = dict(evento=est.get("evento_manual", ""), nombre_xv=est.get("nombre_xv", ""), fecha_lugar=est.get("fecha_lugar", ""),
              frase=est.get("frase", ""), tipo_evento=est.get("tipo_evento", "xv"), ruido=est.get("ruido"),
              igualar=est.get("igualar", True), voz=est.get("voz"), verticales=est.get("usar_verticales", True))
    est.update(plantillas_trailer=[], plantillas_largas=[], plantillas_ref=[], plantilla_base=True)
    vertical, solo = [], []
    for q in que.split(","):                         # «1min,v1min,plantilla:TRAILER PLANTILLA 5»
        if q.startswith("plantilla:"):
            n = q.split(":", 1)[1]
            est["plantillas_trailer" if n.startswith(("TRAILER", "HORIZONTAL")) else "plantillas_ref"] += [n]
        elif q.startswith("v"):
            vertical.append(q[1:])
        else:
            solo.append(q)
    est["plantilla_base"] = bool(solo)
    for k in ("igualar", "nitidez", "rescatar_movidas", "flujo_optico", "super_escala"):       # AJUSTES=igualar,nitidez
        if os.environ.get("AJUSTES"):
            est[k] = k in os.environ["AJUSTES"].split(",")
    op["igualar"] = est.get("igualar", True)
    if est["plantillas_ref"] or est["plantillas_trailer"]:       # también las escondidas y las de cualquier categoría
        import plantilla_ref
        plantilla_ref.escondida = lambda *_a, **_k: False
        motor._de_otra_categoria = lambda *_a, **_k: []
    if solo:                                         # (hoy la ventana los pide como plantillas: Horizontal 0 = 1 min…)
        motor.solo_plantillas_h = lambda: False
    motor.guardar_estado(est)
    if not any("plantilla:" in q for q in que.split(",")):       # solo lo pedido: ni las automáticas ni el dron
        motor.armar_plantillas_ref = lambda *_a, **_k: []
        motor.armar_video_dron = lambda *_a, **_k: []
    try:
        res = motor.armar_todo(log, avance=None, render=render, vertical=vertical or None, horizontal=bool(solo), solo=solo or None, **op)
        log(json.dumps(res, ensure_ascii=False, default=str)[:900])
    finally:
        import davinci_virtual
        if davinci_virtual.FALTAN:
            log("Pidió a DaVinci y aquí no está: %s" % json.dumps(davinci_virtual.FALTAN, ensure_ascii=False))


def _corto(r):
    m = re.search(r"(VERTICAL|HORIZONTAL|DRON|FOTO)\s+(\d+)", os.path.basename(r))
    return (m.group(1)[0] + m.group(2)) if m else os.path.basename(r)[:28]


def comparar(etq, ref):
    """Clip a clip (tomas y sonido): los que están en las dos, los que cambian y los que sobran."""
    import glob
    datos = os.environ["TRAILER_DATOS"]
    hechas = glob.glob(os.path.join(datos, "lineas", "*", "*.json"))
    ruta = etq if os.path.isfile(etq) else max((h for h in hechas if etq.lower() in os.path.basename(h).lower()), key=os.path.getmtime)
    with open(ruta, encoding="utf-8") as f:
        l = json.load(f)
    with open(ref, encoding="utf-8") as f:
        d = json.load(f)
    fps = l["fps"]
    suyos = [(c["pista"], c["desde"], c["dura"], _corto(c["ruta"]), c.get("en_s", 0.0), c.get("velocidad", 1.0),
              (c.get("zoom", 1.0), c.get("x", 0.0), c.get("y", 0.0))) for c in l["clips"] if c.get("ruta")]
    dv = [(v["pista"], int(round(v["t0"] * fps)), int(round((v["t1"] - v["t0"]) * fps)), _corto(v["ruta"]), v["src"],
           v["src_dur"] / max(0.04, v["t1"] - v["t0"]), v.get("enc")) for v in d["video"]]
    ig = casi = 0
    for c in dv:
        m = next((s for s in suyos if s[0] == c[0] and s[3] == c[3] and abs(s[1] - c[1]) <= 1), None)
        if m and m[2] == c[2] and (abs(m[4] - c[4]) < 0.06 or c[3].startswith("F")):
            ig += 1
        else:
            casi += bool(m)
            print("  DaVinci V%d %5d +%4d %-28s seg %7.2f vel %.2f | aquí %s" % (c[:6] + (
                "V%d %5d +%4d %s seg %7.2f vel %.2f" % m[:6] if m else "NO ESTÁ",)))
    for s in suyos:
        if not any(c[0] == s[0] and c[3] == s[3] and abs(s[1] - c[1]) <= 1 for c in dv):
            print("  solo aquí  V%d %5d +%4d %-28s seg %7.2f vel %.2f" % s[:6])
    print("VIDEO: %d clips de DaVinci, %d idénticos, %d con otra medida, %d aquí." % (len(dv), ig, casi, len(suyos)))
    sa = [(c["pista"], c["desde"], c["dura"], os.path.basename(c["ruta"])[:40], c.get("en_s", 0.0)) for c in l["audio"]]
    da = [(v["pista"], int(round(v["t0"] * fps)), int(round((v["t1"] - v["t0"]) * fps)), os.path.basename(v["ruta"])[:40], v["src"])
          for v in d["audio"]]
    ig = 0
    for c in da:
        m = next((s for s in sa if s[3] == c[3] and abs(s[1] - c[1]) <= 1 and abs(s[2] - c[2]) <= 1), None)
        ig += bool(m)
        if not m:
            print("  sonido de DaVinci que aquí no va igual: A%d %5d +%4d %s seg %.2f" % c)
    for s in sa:
        if not any(c[3] == s[3] and abs(s[1] - c[1]) <= 1 for c in da):
            print("  sonido solo aquí: A%d %5d +%4d %s seg %.2f" % s)
    print("SONIDO: %d de DaVinci, %d iguales, %d aquí." % (len(da), ig, len(sa)))


def hoja(linea, salida, cada=1.0, columnas=10, de=0.0, a=None):
    """Una hoja con un cuadro cada `cada` segundos, pintados sueltos (sin hacer el video): para mirar una línea en segundos."""
    import rutas  # noqa: F401
    import cv2
    import numpy as np
    import motor_propio
    from concurrent.futures import ThreadPoolExecutor
    with open(linea, encoding="utf-8") as f:
        l = json.load(f)
    fin = int((l.get("entrega") or {}).get("hasta") or l["cuadros"])
    fs = [int(round((de + k * cada) * l["fps"])) for k in range(100000) if (de + k * cada) * l["fps"] < min(fin, (a or 1e9) * l["fps"])]
    m = motor_propio.Montaje(l)
    alto = 384 if l["alto"] > l["ancho"] else 216

    def uno(f):
        fu = motor_propio._Fuentes(m, motor_propio._lo_que_quiere(m, f, f + 1))
        try:
            im = m.pintar(f, fu)
        except Exception as ex:
            print("cuadro %d: %s" % (f, ex))
            im = np.full((m.H, m.W, 3), (0, 0, 160), np.uint8)
        finally:
            fu.cerrar()
        im = cv2.resize(im, (int(alto * m.W / m.H), alto), interpolation=cv2.INTER_AREA)
        cv2.putText(im, "%.1f" % (f / l["fps"]), (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
        cv2.putText(im, "%.1f" % (f / l["fps"]), (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        return im
    with ThreadPoolExecutor(6) as ex:
        ims = list(ex.map(uno, fs))
    while len(ims) % columnas:
        ims.append(np.zeros_like(ims[0]))
    cv2.imencode(".jpg", np.vstack([np.hstack(ims[i:i + columnas]) for i in range(0, len(ims), columnas)]),
                 [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(salida)
    log("%s: %d cuadros" % (salida, len(fs)))


def render(linea, salida, de=None, a=None):
    import rutas  # noqa: F401
    import motor_propio
    with open(linea, encoding="utf-8") as f:
        l = json.load(f)
    if de is not None or a is not None:
        l["entrega"] = dict(l.get("entrega") or {}, desde=int((de or 0) * l["fps"]), hasta=int(a * l["fps"]) if a else l["cuadros"])
    t = time.time()
    ult = [-10]

    def paso(p):
        if p >= ult[0] + 10:
            ult[0] = p
            log("render %d %%" % p)
    motor_propio.hacer(l, salida, paso, log=log)
    log("%s en %.1f s" % (salida, time.time() - t))


def sintetico(carpeta):
    """El motor entero con material inventado (ni una toma de nadie): sirve en cualquier equipo, también en el Mac de GitHub. Hace las
    tomas con ffmpeg, arma una línea con de todo (toma sola, girada por el celular, foto, fundido, zoom, título, cámara lenta, luz,
    música y voz con su bajada), saca el video y lo mira: cuadros, negros, colores, sonido y que lo de un tirón y lo compuesto se
    unan. Sale con 1 si algo está mal."""
    import subprocess
    import numpy as np
    os.makedirs(carpeta, exist_ok=True)
    os.environ.setdefault("TRAILER_DATOS", os.path.join(carpeta, "datos"))
    import rutas  # noqa: F401
    import motor_propio as mp

    def r(n):
        return os.path.join(carpeta, n).replace("\\", "/")

    def ff(*a):
        q = subprocess.run(["ffmpeg", "-v", "error", "-y", *a], capture_output=True, text=True)
        if q.returncode:
            sys.exit("ffmpeg: " + q.stderr[-400:])
    x264 = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_range", "tv"]
    a709 = "format=gbrp,scale=out_color_matrix=bt709:out_range=tv"
    ff("-f", "lavfi", "-i", "testsrc2=s=3840x2160:r=30:d=8", "-vf", a709, *x264, r("toma 4k.mp4"))
    ff("-f", "lavfi", "-i", "color=c=0x2060C0:s=1920x1080:r=60:d=6", "-vf", a709, *x264, r("azul.mp4"))
    ff("-f", "lavfi", "-i", "color=c=0xC04020:s=1920x1080:r=30:d=6", "-vf", "drawbox=0:0:400:1080:c=white:t=fill," + a709, *x264, r("sin girar.mp4"))
    ff("-display_rotation", "90", "-i", r("sin girar.mp4"), "-c", "copy", r("celular.mp4"))
    ff("-f", "lavfi", "-i", "gradients=s=4000x3000:c0=0x204020:c1=0xE0E0A0:d=1", "-frames:v", "1", "-q:v", "2", r("foto.jpg"))
    ff("-f", "lavfi", "-i", "sine=f=220:r=48000:d=20", "-ac", "2", "-c:a", "pcm_s16le", r("musica.wav"))
    ff("-f", "lavfi", "-i", "sine=f=880:r=44100:d=6", "-c:a", "pcm_s16le", r("voz.wav"))
    V = lambda n, i, d, **k: dict({"id": n, "pista": 1, "desde": i, "dura": d, "tipo": "video", "ajuste": "llenar"}, **k)      # noqa: E731
    l = {"v": 1, "nombre": "PRUEBA - SINTETICA 1min", "evento": "PRUEBA", "fps": 24.0, "ancho": 1920, "alto": 1080, "cuadros": 384, "clips": [
        V("a", 0, 96, ruta=r("toma 4k.mp4"), en_s=1.0, fps_fuente=30.0, ruido=4),
        V("b", 96, 72, ruta=r("azul.mp4"), en_s=1.0, fps_fuente=60.0, claves=[{"prop": "zoom", "cuadro": 0, "valor": 1.0, "curva": "suave"},
                                                                              {"prop": "zoom", "cuadro": 71, "valor": 1.2, "curva": "suave"}]),
        V("c", 168, 48, ruta=r("celular.mp4"), en_s=0.5, fps_fuente=30.0, giro_archivo=90, ajuste="entera", efectos=[{"tipo": "relleno_lados"}]),
        V("d", 216, 48, ruta=r("foto.jpg"), tipo="foto", efectos=[{"tipo": "zoom_lento"}]),
        V("e", 264, 48, ruta=r("toma 4k.mp4"), en_s=0.0, fps_fuente=30.0, velocidad=0.4, entre_cuadros="inventa"),
        V("f", 312, 72, ruta=r("azul.mp4"), en_s=0.0, fps_fuente=60.0, tono=[{"pendiente": [1.1] * 3, "desplazo": [0.0] * 3, "potencia": [1.0] * 3,
                                                                              "satura": 0.0}], sale=12),
        {"id": "t", "pista": 2, "desde": 110, "dura": 48, "tipo": "titulo", "ruta": ""}],
        "transiciones": [{"pista": 1, "en": 90, "dura": 12, "corte": 96, "tipo": "disolver", "sale": "a", "entra": "b"}],
        "textos": [{"id": "x", "clip": "t", "desde": 110, "dura": 48, "texto": "Prueba", "fuente": "Montserrat", "peso": "Bold", "tam": 160.0,
                    "color": "#FFFFFF", "x": 0.5, "y": 0.5, "estilo": "frase", "entra": 6, "sale": 6}],
        "audio": [{"id": "m", "pista": 1, "desde": 0, "dura": 384, "ruta": r("musica.wav"), "en_s": 0.0, "de": "musica", "sale": 24,
                   "claves_db": [[0, -6.0], [96, -6.0], [108, -18.0], [160, -18.0], [172, -6.0], [384, -6.0]]},
                  {"id": "v", "pista": 2, "desde": 108, "dura": 52, "ruta": r("voz.wav"), "en_s": 1.0, "de": "voz", "db": -3.0, "entra": 6, "sale": 6}],
        "marcas": []}
    salida, t0, malos = r("sale.mov"), time.time(), []
    mp.hacer(l, salida, log=log)
    seg = time.time() - t0

    def ver(bien, que):
        log("%s  %s" % ("bien " if bien else "MAL  ", que))
        if not bien:
            malos.append(que)
    q = subprocess.run(["ffmpeg", "-v", "error", "-i", salida, "-vf", "scale=192:108:flags=area+accurate_rnd+full_chroma_int:in_color_matrix=bt709:out_range=pc,format=rgb24",
                        "-f", "rawvideo", "-"], capture_output=True).stdout
    im = np.frombuffer(q, np.uint8).reshape(-1, 108, 192, 3).astype(float)
    ver(len(im) == 384, "%d cuadros de 384" % len(im))
    ver(min(x.mean() for x in im[:370]) > 12, "sin cuadros negros")
    ver(im[-1].mean() < 12, "se funde a negro al final (%.0f)" % im[-1].mean())

    def color(f, x, y, quiero, que):
        z = im[f, y - 3:y + 3, x - 3:x + 3].mean((0, 1))
        ver(np.abs(z - quiero).max() < 4, "%s: %s, tenía que ser %s" % (que, np.round(z).astype(int).tolist(), list(quiero)))
    color(104, 20, 20, (0x20, 0x60, 0xC0), "azul")
    color(190, 96, 6, (0xC0, 0x40, 0x20), "la del celular, girada como dice su archivo")
    color(190, 96, 98, (255, 255, 255), "y su lado izquierdo, abajo")
    color(340, 96, 54, (98, 98, 98), "sin color y con más luz (tono)")
    ver(im[130, 40:68, 60:132].max() > 225, "el título se lee")
    ver(np.abs(im[266:310:1] - im[265:309:1]).mean((1, 2, 3)).min() > 0.02, "la cámara lenta no repite cuadros")
    a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", salida, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    ver(abs(len(a) / 48000.0 - 16.0) < 0.06, "%.2f s de sonido de 16" % (len(a) / 48000.0))

    def nivel(s, hz):
        y = a[int(s * 48000):int(s * 48000) + 24000] * np.hanning(24000)
        return 20 * np.log10(np.abs(np.fft.rfft(y))[int(hz / 2.0) - 2:int(hz / 2.0) + 3].max() + 1e-9)
    ver(abs(nivel(2, 220) - nivel(5.5, 220) - 12.0) < 1.5, "la música baja 12 dB bajo la voz (%.1f)" % (nivel(2, 220) - nivel(5.5, 220)))
    ver(nivel(5.5, 880) - nivel(2, 880) > 40, "la voz entra en su sitio y no antes")
    log("%s con %s, leyendo con %s, en %.1f s: %s" % (os.path.basename(salida), mp.codificador(), mp._lector(mp.codificador()) or "el procesador", seg,
                                                      "todo bien" if not malos else "MAL: " + " · ".join(malos)))
    sys.exit(1 if malos else 0)


if __name__ == "__main__":
    if os.environ.get("NUCLEOS", "").isdigit() and os.name == "nt":
        con_pocos_nucleos(int(os.environ["NUCLEOS"]))
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "armar":
        armar(a[1], "--render" in a)
    elif len(a) >= 3 and a[0] == "comparar":
        comparar(a[1], a[2])
    elif len(a) >= 3 and a[0] == "hoja":
        v = [float(a[a.index(k) + 1]) if k in a else d for k, d in (("--cada", 1.0), ("--col", 10), ("--de", 0.0), ("--a", None))]
        hoja(a[1], a[2], v[0], int(v[1]), v[2], v[3])
    elif a and a[0] == "sintetico":
        import tempfile
        sintetico(os.path.abspath(a[1] if len(a) > 1 else os.path.join(tempfile.gettempdir(), "motor_propio_prueba")))
    elif len(a) >= 3 and a[0] == "render":
        render(a[1], a[2], *[float(a[a.index(k) + 1]) if k in a else None for k in ("--de", "--a")])
    else:
        print(__doc__)

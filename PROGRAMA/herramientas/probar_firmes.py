# -*- coding: utf-8 -*-
"""probar_firmes.py - (27-dic) Prueba fija de las TOMAS FIRMES (armado/firme.py, firme_archivo.py y tomas_firmes.py), sin material de nadie:
una escena inventada «grabada» con una cámara que tiembla y lee línea a línea, donde la verdad se conoce. ~40 s, con el procesador.

    python PROGRAMA/herramientas/probar_firmes.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(AQUI)
TMP = tempfile.mkdtemp(prefix="firmes_")
os.environ.update(TRAILER_DATOS=TMP, TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_CODIFICADOR="libx265")
sys.path[:0] = [os.path.join(P, d) for d in ("nucleo", "armado", "analisis")]
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import rutas  # noqa: E402
import firme as F  # noqa: E402
import firme_archivo as A  # noqa: E402
import tomas_firmes as TF  # noqa: E402

FALLOS = []


def di(bien, que, dato=""):
    print("%s  %s%s" % ("bien" if bien else "MAL ", que, "  (%s)" % dato if dato else ""), flush=True)
    if not bien:
        FALLOS.append(que)


def escena(rng, w=1440, h=810):
    """Una pared con dibujo a varias escalas: manchas suaves, cajas y lineas rectas."""
    im = np.full((h, w), 90, np.float32)
    for s, a in ((60, 50), (18, 40), (6, 26)):
        q = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), s)
        im += a * q / q.std() * 0.6
    for _ in range(60):
        x, y = rng.integers(0, w - 80), rng.integers(0, h - 80)
        cv2.rectangle(im, (int(x), int(y)), (int(x + rng.integers(20, 90)), int(y + rng.integers(20, 90))), float(rng.integers(20, 235)),
                      -1 if rng.random() < 0.5 else 2)
    return np.clip(im, 0, 255)


def camara(rng, amp, lento=0.0):
    f = np.array([0.5, 0.9, 1.4, 2.1, 3.0, 4.2, 5.8, 7.4])
    fa, W = rng.uniform(0, 2 * np.pi, (6, 8)), rng.normal(size=(6, 8)) / f ** 1.2
    W /= np.sqrt((W ** 2).sum(1, keepdims=True) / 2)
    esc = np.array([amp, 0.8 * amp, 0.25 * amp, 0.12 * amp, 0, 0])

    def c(t):
        t = np.asarray(t, float)
        v = np.stack([(W[i] * np.sin(2 * np.pi * f * t[..., None] + fa[i])).sum(-1) * esc[i] for i in range(6)], -1)
        v[..., 0] += lento * t
        v[..., 4], v[..., 5] = 0.25 * v[..., 0], 0.25 * v[..., 1]
        return v
    return c


def graba(im, c, T, lect, rng, h=540):
    hh = h / 2.0 / F.L
    X, Y = np.meshgrid((np.arange(F.ANCHO) + 0.5) / F.L - 1, (np.arange(h) + 0.5 - h / 2.0) / F.L)
    G = []
    for t in T:
        d = c(t + lect * (Y[:, 0] + hh) / (2 * hh))
        a, b, r, s, e, g = [d[:, i:i + 1] / F.L for i in range(6)]
        x, y = X, Y
        for _ in range(4):
            x, y = X - (a - r * y + s * x + e * x * x + g * x * y), Y - (b + r * x + s * y + e * x * y + g * y * y)
        q = cv2.remap(im.astype(np.float32), (x * F.L + im.shape[1] / 2.0 - 0.5).astype(np.float32),
                      (y * F.L + im.shape[0] / 2.0 - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        G.append(np.clip(q + rng.normal(0, 2, q.shape), 0, 255).astype(np.uint8))
    return np.array(G)


def medida(G, T, r="30000/1001"):
    fps = 1 / float(np.median(np.diff(T)))
    med = {"T": T, "G": G, "alto": G.shape[1], "k0": 12, "k1": len(T) - 12, "per": None, "pares": F.seguir(G), "idt": "x%d" % id(G),
           "s": {"codec": "x%d" % id(G), "w": 960, "h": 540, "r_txt": r, "r": fps, "fps": fps, "pix": "", "curva": "", "giro": 0}}
    TF.recorrer(med, None)
    return med


def visto(f, t):
    """Ese cuadro como lo enseña un reproductor (y DaVinci): con el giro que dice el archivo."""
    q = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.4f" % t, "-i", f, "-frames:v", "1", "-vf", "scale=128:128", "-f", "rawvideo", "-pix_fmt", "gray",
                        "-"], capture_output=True).stdout
    return np.frombuffer(q, np.uint8).reshape(128, 128).astype(float)


def larga(rng, im, seg=27.0, r=24):
    """Una toma de más de 24 s: se lee por trozos y sale de una pieza, sin tirones donde se juntan las ventanas."""
    f = os.path.join(TMP, "larga.mp4")
    T, c = np.arange(int(seg * r)) / float(r), camara(rng, 5)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "960x540", "-r", str(r), "-i", "-", "-c:v", "libx264",
                          "-preset", "ultrafast", "-crf", "12", "-g", "24", "-pix_fmt", "yuv420p", f], stdin=subprocess.PIPE)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        for G in ex.map(lambda k: graba(im, c, T[k:k + 48], 0.012, np.random.default_rng(k)), range(0, len(T), 48)):
            p.stdin.write(G.tobytes())
    p.stdin.close()
    p.wait()
    med = TF.medir_larga({"T": np.zeros(0), "M": {}, "larga": True}, f, 0.8, seg - 1.8, 6)
    d = TF.decidir_larga(med, f, hilos=6) if med else {"modo": "NADA", "por": "no se leyó"}
    if d["modo"] == "NADA":
        di(False, "una toma larga queda firme", d.get("por"))
        return
    a, b = d["numeros"]["antes"]["tiembla"], d["numeros"]["despues"]["tiembla"]
    di(b < 0.3 * a, "una toma larga (%.0f s) queda firme" % seg, "%.2f -> %.2f px" % (a, b))
    x = np.abs(np.diff(d["S"][:, :2], 3, axis=0)).max()
    di(x < 0.4, "de una pieza, sin tirones entre ventanas", "el mayor, %.3f px" % x)
    di(F.se_sale(med["curva"], med["T"][med["k0"]:med["k1"]], med["lectura"], med["alto"], d["S"][med["k0"]:med["k1"]], d["zoom"]) <= TF.SALE_LARGA,
       "y sin que se vea el borde")


def media(f, t):
    """Y, U y V medios (10 bits) del centro de ese cuadro."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-noautorotate", "-ss", "%.4f" % t, "-i", f, "-frames:v", "1", "-vf",
                        "crop=iw/2:ih/2", "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-"], capture_output=True).stdout
    a = np.frombuffer(r, np.uint16)
    n = len(a) * 2 // 3
    return [round(float(x.mean()), 1) for x in (a[:n], a[n:n * 5 // 4], a[n * 5 // 4:])]


class _Clip:
    def __init__(self, ruta, n):
        self.d = {"File Path": ruta, "Frames": str(n)}

    def GetClipProperty(self, q):
        return self.d.get(q, "")


class _Pool:
    """Un media pool de mentira: una carpeta y lo que se importa."""
    def GetRootFolder(self):
        return self

    def GetSubFolderList(self):
        return []

    def GetClipList(self):
        return []

    def AddSubFolder(self, c, _n):
        return c

    def SetCurrentFolder(self, _c):
        return True

    def ImportMedia(self, rutas_):
        return [_Clip(r, 90) for r in rutas_]


def cabeza_fuera(TF):
    """(28-dic, VISTO en la boda 62: 68 tomas firmes hechas en 10 min y 12 en 32 min, y ninguna entro) una que le quita la cabeza a alguien va como
    se grabo, y las demas entran. Devuelve (lo que queda de esa, cuantas entraron)."""
    import cabezas
    import orientacion
    A_ = [os.path.join(TMP, "cabeza %d.mov" % k) for k in range(3)]
    for a in A_:
        open(a, "wb").close()
    planos = [{"ruta": a.replace(".mov", " toma.mov"), "ini": 1.0, "dur": 2.0, "tipo": "video"} for a in A_]
    out = [{"modo": "FONDO", "archivo": a, "ini": 1.0, "dur": 2.0, "a": 0.5, "n": 90, "ruta": p["ruta"]} for a, p in zip(A_, planos)]
    antes = cabezas.disponible, cabezas.cuadros, orientacion._cuadro
    cabezas.disponible, orientacion._cuadro = (lambda *_a: True), (lambda r, *_a: r)
    cabezas.cuadros = lambda ims, *_a: [(1.0 if r == A_[1] else 0.0,) for r in ims]                # (a la segunda se le va; en su toma, no)
    try:
        quita = TF.con_su_cabeza(planos, out, lambda *_a: None)
    finally:
        cabezas.disponible, cabezas.cuadros, orientacion._cuadro = antes
    TF.importar(_Pool(), "PRUEBA", out, {}, lambda *_a: None)
    return quita, out[1], sum(1 for g in out if g and g.get("clip") is not None)


def reparto(TF):
    """(28-dic, VISTO en el de 30 min: 8 tomas largas se llevaron todo el tiempo y las 98 cortas fueron como se grabaron) con el tiempo justo se
    hacen de las dos clases, y sin prisa, todas una vez. Con cuentas de mentira: una larga tarda diez veces una corta."""
    class Ob:
        def __init__(self, _h):
            pass

        def pide(self, t):
            time.sleep(0.5 if t["p"]["dur"] > TF.LARGO_MAX_S else 0.05)
            return {"modo": "NADA", "por": "hecha", "ini": t["p"]["ini"], "dur": t["p"]["dur"], "pasajero": True}

        def cierra(self, ya=False):
            pass

    def mira(r, ini, dur, *_a):
        time.sleep(0.3 if dur > TF.LARGO_MAX_S else 0.02)
        return {"G": np.zeros(1), "T": np.zeros(1), "M": {}, "larga": dur > TF.LARGO_MAX_S}
    planos = [{"ruta": "toma %d.mov" % k, "ini": 0.0, "dur": 60.0 + k if k < 20 else 2.0 + k / 100.0, "tipo": "video"} for k in range(118)]
    antes = {q: getattr(TF, q) for q in ("_Obrero", "mirar", "mirar_larga", "_toma_id", "guardado", "con_su_cabeza")}
    TF._Obrero, TF.mirar, TF.mirar_larga, TF._toma_id = Ob, mira, mira, lambda r: r
    TF.guardado, TF.con_su_cabeza = (lambda *_a: None), (lambda *_a: 0)
    import vision_ia
    suelta, vision_ia.soltar_gpu = vision_ia.soltar_gpu, lambda *_a: 0        # (preguntar si Gemma esta abierta son 2 s, que aqui son todo el tiempo)
    res = []
    try:
        for tope in (2.0, 600.0):
            dice = []
            TF.preparar(planos, dice.append, paralelo=4, tope_s=tope)
            x = " ".join(dice)
            res.append(int((x.split(" hecha")[0].split() or ["0"])[-1]) if " hecha" in x else 0)
    finally:
        for q, v in antes.items():
            setattr(TF, q, v)
        vision_ia.soltar_gpu = suelta
    return res


def vuelo():
    """(28-dic, mejora 3210) La entrada del dron, de una pieza: frena sin escalones, llega justo a su cuadro y desde ahí la toma va tal cual."""
    import vuelo_fluido as V
    p, v = V.ritmo(66, 120, 180.0)
    di(abs(p[0] + 180) < 1e-6 and p[66] == 0 and np.all(np.diff(p) > 0.99) and np.abs(np.diff(v)).max() < 0.12 and v[66] == 1.0,
       "el dron entra volando sin escalones", "de x%.1f a x1, el mayor cambio %.2f" % (v[0], np.abs(np.diff(v)).max()))
    r, sal = os.path.join(TMP, "dron.mp4"), os.path.join(TMP, "dron VUELO.mov")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=9", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
                    "yuv420p", r], check=True)
    n = V.hacer(r, 6.0, 1.5, 4.0, 2.5, sal)
    igual = float(np.abs(visto(r, 6.5 - 0.004).astype(float) - visto(sal, 2.0 - 0.004)).mean()) if n else 99.0
    di(n == 75 and F.sonda(sal)["n"] == 75 and igual < 3.0, "   y desde que llega, los cuadros de la toma", "%s cuadros, se aparta %.1f" % (n, igual))


def main():
    t0, rng = time.time(), np.random.default_rng(5)
    vuelo()
    quita, queda, entran = cabeza_fuera(TF)
    di(quita == 1 and queda is None and entran == 2, "la que le quita la cabeza a alguien va como se grabó, y las demás entran", "%d entran" % entran)
    justo, todo = reparto(TF)
    di(justo >= 40 and todo == 118, "con el tiempo justo, las largas no dejan sin turno a las cortas", "%d de 118; sin prisa, %d" % (justo, todo))
    im, T = escena(rng), np.arange(84) / 29.97
    # 1) una cámara que tiembla y lee en 16 ms
    med = medida(graba(im, camara(rng, 9), T, 0.016, rng), T)
    di(abs(med["lectura"] - 0.016) < 0.002, "encuentra lo que tarda la cámara en leer el cuadro", "16 ms; mide %.1f" % (1e3 * med["lectura"]))
    d = TF.decidir(med)
    n = d.get("numeros") or {}
    a, b = n.get("antes") or {}, n.get("despues") or {}
    di(d["modo"] == "FONDO" and b and b["tiembla"] < 0.12 * a["tiembla"], "quita el temblor", "%.2f -> %.2f px" % (a.get("tiembla", 0), b.get(
        "tiembla", 9)))
    di(b and abs(n["gel"][1]) < 0.15 * abs(n["gel"][0]), "quita la gelatina", "%s px" % n.get("gel"))
    di(d.get("zoom", 9) <= F.ZOOM_MAX, "no acerca más de 1,12", "%.2f" % d.get("zoom", 0))
    # 2) muy movida: el recorte no alcanza y rellena sin que se note
    med = medida(graba(im, camara(rng, 30), T, 0.016, rng), T)
    justo, (tj, bj) = TF.planes(med)
    d2 = TF.decidir(med)
    n2 = d2.get("numeros") or {}
    di(d2["modo"] != "NADA" and n2.get("rellena", 0) > 0 and n2["costura"] < 8 and n2["hueco"] <= TF.HUECO_MAX,
       "muy movida: rellena el borde con los cuadros vecinos", "%s cuadros, costura %s" % (n2.get("rellena"), n2.get("costura")))
    di(n2.get("despues", {}).get("balancea", 99) < 0.75 * bj, "y queda más quieta que solo recortando", "%.1f -> %.1f px" % (
        bj, n2.get("despues", {}).get("balancea", 99)))
    k = next(iter(d2["plan"]))
    q = F.cuadro(lambda j: med["G"][j], k, T, med["curva"], med["lectura"], 540, d2["S"][k], d2["zoom"], d2["plan"][k])
    di(q.shape == (540, 960) and q.min() >= 0 and (q[0] > 0).mean() > 0.95, "sin borde negro")
    # 3) firme: no se toca · 4) paneo parejo: se queda como paneo
    med = medida(graba(im, camara(rng, 0.05), T, 0.016, rng), T)
    di(TF.decidir(med)["modo"] == "NADA", "una toma ya firme no se toca")
    med = medida(graba(im, camara(rng, 4, lento=60.0), T, 0.016, rng), T)
    d = TF.decidir(med)
    if d["modo"] != "NADA":
        v = np.diff(d["S"][12:-12, 0])             # puede ir mas despacio (el margen lo absorbe), pero parejo y para el mismo lado
        di(v.min() > 0 and v.max() < 1.6 * v.min(), "el paneo sigue siendo un paneo, y parejo", "%.2f a %.2f px por cuadro" % (v.min(), v.max()))
    else:
        di(False, "el paneo que tiembla se arregla", d["por"])
    # 5) el archivo: mismos cuadros, ritmo, código de tiempo y giro
    tomas = {"cámara": ([], "30000/1001", "07:42:51:07"), "de pie": (["-display_rotation:v:0", "90"], "30/1", ""),
             "de lado": (["-display_rotation:v:0", "270"], "30/1", ""), "de cabeza": (["-display_rotation:v:0", "180"], "30/1", "")}
    for nom, (giro, ritmo, tc) in tomas.items():
        base, r1 = os.path.join(TMP, "a.mp4"), os.path.join(TMP, "%s.mov" % nom)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=%s:d=3" % ritmo, "-f", "lavfi", "-i",
                        "sine=440:d=3", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-vf",
                        "scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
                        "-c:a", "aac", base], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y"] + giro + ["-i", base, "-c", "copy"] + (["-timecode", tc] if tc else []) + [r1], check=True)
        s = F.sonda(r1)
        G, t = F.leer(r1, 0.5, 2.0)
        ks = np.arange(10, 40)
        q, S = F.Curva(t[0] - 0.05, 1 / 60.0, np.zeros((200, 6))), np.zeros((len(ks), 6))
        S[:, 0] = 0.5
        sal = os.path.join(TMP, nom + " FIRME.mov")
        ok = A.hacer(r1, sal, t[ks], q, 0.0, S, 1.0, G.shape[1], ritmo=s["r_txt"], desde=int(round(t[ks[0]] * s["r"])))
        z = F.sonda(sal) if ok else {}
        di(ok and z["n"] == 30 and z["r_txt"] == s["r_txt"] and (z["w"], z["h"]) == ((360, 640) if s["giro"] in (90, 270) else (640, 360)),
           "archivo de una toma (%s): cuadros, ritmo y tamaño" % nom, "%s cuadros a %s, %sx%s" % (z.get("n"), z.get("r_txt"), z.get("w"), z.get("h")))
        if ok:                                     # se ve igual que la toma (con el giro que dice su archivo, como la enseña DaVinci)
            x, y = visto(r1, t[ks[4]] - 0.004), visto(sal, (ks[4] - ks[0]) / s["r"] - 0.004)
            n1 = lambda v: float(((x - x.mean()) * (v - v.mean())).mean() / (x.std() * v.std() + 1e-6))      # noqa: E731
            di(n1(y) > 0.9 and n1(y) > n1(y[::-1, ::-1]) + 0.3, "   derecha o girada, igual que se ve la toma", "%.2f; al revés, %.2f" % (n1(y), n1(y[::-1, ::-1])))
        if ok:                                     # el mismo color: los valores y las etiquetas (27-dic: ffmpeg los convertía por su cuenta)
            v = [media(r1, t[ks[4]] - 0.004), media(sal, (ks[4] - ks[0]) / s["r"] - 0.004)]
            di(max(abs(a - b) for a, b in zip(*v)) < 1.5 and (z["matriz"], z["curva"], z["primarios"], z["rango"]) == (
                "bt709", "bt709", "bt709", "tv"), "   con su mismo color", "%s y %s" % tuple(v))
        if ok:                                     # la del teléfono no lo lleva: se cuenta desde cero, y así vuelve a su sitio si falta el archivo
            di((z.get("tc") or "").replace(";", ":") == A._tc_mas(tc or "00:00:00:00", int(round(t[ks[0]] * s["r"])), s["r"]).replace(";", ":"),
               "con el código de tiempo de su sitio", z.get("tc"))
    di(A._tc_mas("00:00:59:29", 1, 30000 / 1001.0) == "00:01:00;02" and A._tc_mas("00:09:59:29", 1, 30000 / 1001.0) == "00:10:00;00",
       "los saltos del código de tiempo a 29,97")
    # 6) las del teléfono, que no van parejas
    t = np.cumsum([0] + [1 / 30.0] * 20 + [1 / 24.0] * 20)
    i0, txt, fps, ks, v = TF.rejilla_de({"fps": 26.7, "r": 24000 / 1001.0, "r_txt": "24000/1001"}, t, 0.1, 1.2)
    di(txt == "30/1" and int(v.sum()) == int(1.2 * 30) - 3 + 1 and i0 == 3, "una toma de ritmo desparejo, a su ritmo más rápido", "%s, %d cuadros" % (
        txt, v.sum()))
    # 7) lo que se pide a la línea cae en el mismo sitio del archivo
    f = {"clip": "C", "fps": 30000 / 1001.0, "desde": 290, "n": 170}
    di(TF.usar(f, "O", 300, 420, 29.97) == ("C", 10, 130) and TF.usar(f, "O", 250, 400, 29.97) == ("O", 250, 400) and
       TF.usar(None, "O", 1, 2, 30.0) == ("O", 1, 2), "la línea usa el archivo solo si lo cubre entero")
    # 10) dos a la vez en el mismo archivo, y uno roto (27-dic, VISTO: DaVinci no pudo leer uno así y el video vertical no salió)
    from concurrent.futures import ThreadPoolExecutor
    r1, sal = os.path.join(TMP, "cámara.mov"), os.path.join(TMP, "los dos.mov")
    s = F.sonda(r1)
    G, t = F.leer(r1, 0.5, 2.0)
    ks, q = np.arange(10, 40), F.Curva(t[0] - 0.05, 1 / 60.0, np.zeros((200, 6)))
    with ThreadPoolExecutor(2) as ex:
        ok = list(ex.map(lambda _k: A.hacer(r1, sal, t[ks], q, 0.0, np.zeros((30, 6)), 1.0, G.shape[1], ritmo=s["r_txt"], desde=30), range(2)))
    di(all(ok) and A.entero(sal, 30) and not A.entero(sal, 29), "dos a la vez en el mismo archivo no lo rompen")
    with open(sal, "r+b") as f_:
        f_.seek(os.path.getsize(sal) // 2)
        f_.write(os.urandom(40000))
    di(not A.entero(sal, 30), "y uno roto por dentro se nota, y no se usa")
    larga(rng, im)
    # 9) el proceso de las cuentas, como en el programa instalado: sin consola y con Python sin entrada ni salida propias
    pide = (json.dumps({"vista": "no existe.npz", "p": {}, "idt": "x"}) + "\n").encode()
    prog = os.path.join(rutas.PROGRAMA, "interfaz", "trailer_xv.py")
    como = {"con Python normal": [sys.executable, prog, "--firmes"],
            "sin entrada ni salida de Python": [sys.executable, "-c", "import sys, runpy; sys.stdin = sys.stdout = None; sys.argv = [%r, '--firmes']; "
                                                "runpy.run_path(%r, run_name='__main__')" % (prog, prog)]}
    sin = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.isfile(sin):
        como["sin consola (pythonw)"] = [sin, prog, "--firmes"]
    for nom_, orden in como.items():
        r = subprocess.run(orden, input=pide * 2, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60, creationflags=rutas.SIN_VENTANA)
        di(r.stdout.decode("utf-8", "replace").count(TF._SENIA) == 2, "el proceso de las cuentas contesta, %s" % nom_)
    # (27-dic, VISTO: medio segundo en negro) dos trozos que empiezan igual y duran distinto: cada uno, su archivo
    di(TF._nombre("a.mov", 0.5, "ac8443", 14, 177) != TF._nombre("a.mov", 0.5, "ac8443", 14, 212), "dos trozos que empiezan igual no comparten archivo")
    # 8) si falta el archivo, su toma; y «Borrar caché» solo ve las de otros eventos
    toma, otra = os.path.join(TMP, "evento", "VIDEO 1.mov"), os.path.join(TMP, "viejo", "VIDEO 2.mov")
    for q in (toma, otra):
        os.makedirs(os.path.dirname(q), exist_ok=True)
        open(q, "wb").close()
    nom = [os.path.join(TF.carpeta_archivos(), "VIDEO %d - FIRME 4,9 S abc12%d.mov" % (k, k)) for k in (1, 2, 3)]
    os.makedirs(TF.carpeta_archivos(), exist_ok=True)
    for n_, q in zip(nom, (toma, otra, None)):
        open(n_, "wb").close()
        if q:
            TF._indice({"archivo": n_, "a": 4.9}, q)
    di(TF.original_de(nom[0]) == toma and TF.original_de("VIDEO 2 - FIRME 1,0 S abcdef.mov", {"video 2.mov": os.path.dirname(otra)}) and
       TF.original_de(nom[2]) is None, "si falta el archivo corregido, se sabe de qué toma era")
    di(TF.de_otros_eventos([os.path.dirname(toma)]) == [nom[1]] and TF.de_otros_eventos([]) == [],
       "«Borrar caché» solo ve las de eventos anteriores (ni las de ahora ni las que no se sabe)")
    di(TF._cabe() in (True, False) and TF.segundos({"1min": 60}, {}) == 0.0, "el sitio en el disco y el tiempo que falta")
    print("%s en %.0f s" % ("TODO BIEN" if not FALLOS else "FALLAN %d: %s" % (len(FALLOS), "; ".join(FALLOS)), time.time() - t0))
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""
probar_tarjetas_viejas.py - ¿Qué decide el programa con cada generación de NVIDIA? (rendimiento.cuda_sirve, 25-dic)

PyTorch y llama.cpp van con CUDA 13, que ya no conoce las tarjetas de antes de las GTX 16 y RTX 20. Con equipos de mentira (sin tocar la
tarjeta, ni internet, ni los datos de la persona) comprueba dos cosas:
  - las de hoy (sm_75, sm_86, sm_120) y NVML mudo deciden EXACTAMENTE lo mismo que con la regla de antes («hay una NVIDIA»);
  - las viejas (sm_52, sm_61, sm_70) van sin CUDA y no pierden nada más: ni el perfil del equipo, ni Whisper, ni leer video con la tarjeta.

    python PROGRAMA/herramientas/probar_tarjetas_viejas.py
    python PROGRAMA/herramientas/probar_tarjetas_viejas.py --contra 33fe032      y dice qué más cambió desde ESA versión (o esa carpeta PROGRAMA)
"""
import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile

PROGRAMA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EQUIPOS = [(0, 8), (0, 32), (2, 16), (4, 16), (6, 32), (8, 16), (8, 32), (10, 32), (11, 16), (11, 32), (12, 32), (16, 64), (24, 64)]     # GB de tarjeta, de memoria
VIEJAS, DE_HOY = ["5.2", "6.1", "7.0"], ["7.5", "8.6", "12.0", "muda"]
# quién puede preguntar por la memoria a secas: lo que NO corre con PyTorch ni llama.cpp (o decide las dos cosas, como ia_grande)
SIN_CUDA = {("rendimiento.py", f) for f in ("cuda_sirve", "cuda_vieja", "vram_cuda_gb", "ia_grande", "perfil", "aplicar", "_decision_clave", "_cuda_sirve")}
_n = {"bien": 0, "mal": 0}


def di(ok, que, detalle=""):
    _n["bien" if ok else "mal"] += 1
    print("  %s %s%s" % ("bien" if ok else "MAL ", que, "" if ok else "\n        " + str(detalle)[:900]), flush=True)
    return ok


# ------------------------------------------------------------------------------------------------- dentro: lo que decide cada equipo
def _uno(programa, vram, ram, regla):
    for m in [k for k, v in sys.modules.items() if str(getattr(v, "__file__", "") or "").startswith(programa)]:
        del sys.modules[m]
    import equipo
    d = {"gpus": [("NVIDIA GeForce de mentira", float(vram), "1")] if vram else [], "ram_gb": float(ram), "nucleos": 16}
    equipo.datos = lambda *a, **k: dict(d)
    import rendimiento as r
    r.con_bateria = lambda: False
    r._hijos_abajo = r._hilos_abajo = lambda *a, **k: None       # (esto cambia el proceso entero, y aquí pasan muchos equipos)
    if regla == "antes" and hasattr(r, "cuda_sirve"):
        r.cuda_sirve = lambda: r.vram_gb() > 0
    os.environ["TRAILER_VRAM_LIBRE_GB"] = str(max(0.0, vram - 0.5))
    import analizar_material
    import cabezas
    import decide
    import ia_local
    import ia_propia
    import ia_tomas
    import oido
    import vision_ia
    import voz_local
    s = {"perfil": r.perfil(), "motor de IA": ia_propia.variante(), "la grande": r.ia_grande(), "la mediana": r.ia_mediana(),
         "tarjeta de grande": r.tarjeta_de_grande(), "Gemma cabe": ia_propia._gemma_cabe(), "qué Gemma hay": vision_ia.gemma_instalada(),
         "solo la grande": vision_ia.solo_grande(), "el juez": [decide.disponible(), (decide._elegida() or [None])[0]], "CLAP": oido.clap_activo(),
         "baja": [[p["id"], b, ia_propia._huella(e)] for p, e, b in ia_propia.plan()]}
    try:
        import paquete_ia
        s["nivel"] = paquete_ia.nivel()
    except ImportError:                                          # una versión sin paquete
        s["nivel"] = None
    ia_local.disponible, ia_local._las_de_personas, ia_local.encendido = (lambda: True), (lambda: True), (lambda: False)
    s["medir cabezas"] = cabezas.disponible()
    r._video_dificil = lambda ruta: True
    s["lee video difícil con la tarjeta"] = r._cuda_sirve("a.mp4")
    r.aplicar(None)
    s.update({"CLIP": [ia_tomas.CLIP_CPU, ia_tomas.PASO, ia_tomas.MAX_CUADROS], "CLIP, hilos": [ia_tomas.HILOS, ia_tomas.LOTE],
              "las grandes de las tomas": [ia_tomas._grandes_caben(), ia_tomas.tarjeta_para_grandes()],
              "Whisper": [voz_local.SOLO_CPU, voz_local.GPU_TIPO], "videos a la vez": analizar_material.VIDEOS_A_LA_VEZ,
              "ahorro": os.environ.get("TRAILER_VRAM_AHORRO")})
    return s


def dentro(programa, regla):
    sys.path.insert(0, os.path.join(programa, "nucleo"))
    import rutas                                                 # pone lo demás en sys.path
    limpio, camino, out = dict(os.environ), list(sys.path), {}
    for vram, ram in EQUIPOS:
        os.environ.clear()
        os.environ.update(limpio)
        sys.path[:] = camino
        out["%s+%s" % (vram, ram)] = _uno(programa, vram, ram, regla)
    print("@@" + json.dumps(out, ensure_ascii=False))


# -------------------------------------------------------------------------------------------------------------------- fuera
def _corre(programa, regla, en):
    casa, datos = os.path.join(en, "casa"), os.path.join(en, "datos")
    for x in ("gguf/gemma_12b_qat/m.gguf", "gguf/gemma_12b_qat/mmproj-m.gguf", "gguf/gemma_e4b_qat/m.gguf", "gguf/gemma_e4b_qat/mmproj-m.gguf", "gguf/d3_flash/m.gguf",
              "gguf/d3_flash/mmproj-m.gguf", "gguf/d3_mini/m.gguf", "gguf/d3_mini/mmproj-m.gguf", "llama_cpp/b13435/llama-server.exe"):
        r = os.path.join(datos, "ia", *x.split("/"))
        os.makedirs(os.path.dirname(r), exist_ok=True)
        open(r, "ab").close()
    os.makedirs(casa, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("TRAILER_", "HF_", "CUDA_"))}
    env.update(TRAILER_DATOS=datos, TRAILER_SIN_CINECAPTIONS="1", TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_IA_SOLO_AQUI="1", PYTHONIOENCODING="utf-8",
               USERPROFILE=casa, HOME=casa, LOCALAPPDATA=casa, APPDATA=casa, **{"TRAILER_MEJORA_%d" % m: "1" for m in (6, 3062, 3063, 3065, 3066)})
    if regla != "antes":
        env["TRAILER_CUDA_GEN"] = regla
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--dentro", os.path.abspath(programa), "--regla", regla], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, cwd=en, creationflags=0x4000 if os.name == "nt" else 0)
    x = next((y for y in p.stdout.splitlines() if y.startswith("@@")), None)
    if not x:
        raise SystemExit("no contestó (%s, %s): %s" % (programa, regla, p.stderr[-1200:]))
    return json.loads(x[2:])


def _distinto(a, b):
    return ["%s GB: %s = %s, antes %s" % (e, k, json.dumps(a[e].get(k), ensure_ascii=False)[:150], json.dumps(b[e][k], ensure_ascii=False)[:150])
            for e in b for k in b[e] if a[e].get(k) != b[e][k]]


def _nvml():
    """Lo que lee de NVML, con una de mentira que contesta de todas las maneras."""
    import ctypes
    sys.path.insert(0, os.path.join(PROGRAMA, "nucleo"))
    import rendimiento as r

    class Dll:
        def __init__(self, gens, ini=0, falta=False):
            self.g, self.ini = gens, ini
            if not falta:
                self.nvmlDeviceGetCudaComputeCapability = self._gen

        def nvmlInit_v2(self):
            return self.ini

        def nvmlShutdown(self):
            return 0

        def nvmlDeviceGetCount_v2(self, n):
            n._obj.value = len(self.g)
            return 0

        def nvmlDeviceGetHandleByIndex_v2(self, i, h):
            self.i = i
            return 0

        def _gen(self, h, a, b):
            a._obj.value, b._obj.value = self.g[self.i]
            return 0
    suya, suyo = getattr(ctypes, "WinDLL", None), os.environ.pop("TRAILER_CUDA_GEN", None)
    try:
        for que, dll, espera in (("una GTX 1080 Ti", Dll([(6, 1)]), 6.1), ("una RTX 5070", Dll([(12, 0)]), 12.0), ("una vieja y una nueva: manda la nueva", Dll([(6, 1), (8, 6)]), 8.6),
                                 ("no arranca", Dll([(6, 1)], ini=9), None), ("ninguna", Dll([]), None), ("controlador muy viejo, sin esa pregunta", Dll([(6, 1)], falta=True), None),
                                 ("no está", None, None)):
            def abre(*_, dll=dll):
                if dll is None:
                    raise OSError("no está nvml.dll")
                return dll
            ctypes.WinDLL, r._generacion["leida"] = abre, False
            di(r.generacion() == espera if os.name == "nt" else r.generacion() is None, "NVML, %s: %s" % (que, espera), r.generacion())
    finally:
        ctypes.WinDLL, r._generacion["leida"] = suya, False
        if suyo:
            os.environ["TRAILER_CUDA_GEN"] = suyo
    print("  la de este equipo, preguntada de verdad: %s" % r.generacion())


def _quien_pregunta():
    """Quién llama a vram_gb() a secas: cada sitio nuevo tiene que decir si lo suyo corre con CUDA."""
    fuera = []
    for c in ("nucleo", "analisis", "armado", "entrega", "interfaz"):
        for f in sorted(os.listdir(os.path.join(PROGRAMA, c))):
            if f.endswith(".py"):
                with open(os.path.join(PROGRAMA, c, f), encoding="utf-8") as x:
                    arbol = ast.parse(x.read())
                for fn in ast.walk(arbol):
                    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        for n in ast.walk(fn):
                            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) == "vram_gb" and (f, fn.name) not in SIN_CUDA:
                                fuera.append("%s, %s (línea %d)" % (f, fn.name, n.lineno))
    di(not fuera, "nadie más decide por la memoria a secas", "¿corre con PyTorch o llama.cpp? Entonces vram_cuda_gb(); si no, apúntalo en SIN_CUDA: " + "; ".join(sorted(set(fuera))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contra")
    ap.add_argument("--dentro")
    ap.add_argument("--regla", default="antes")
    a = ap.parse_args()
    if a.dentro:
        return dentro(a.dentro, a.regla)
    en = tempfile.mkdtemp(prefix="tarjetas_viejas_")
    try:
        _nvml()
        _quien_pregunta()
        hoy = _corre(PROGRAMA, "antes", en)
        if a.contra:
            otra = a.contra
            if not os.path.isdir(otra):
                otra = os.path.join(en, "publicada")
                os.makedirs(otra)
                r = subprocess.run(["git", "-C", os.path.dirname(PROGRAMA), "archive", "--format=zip", "-o", os.path.join(otra, "p.zip"), a.contra] +
                                   ["PROGRAMA/" + x for x in ("nucleo", "analisis", "armado", "entrega", "config")], capture_output=True, text=True)
                if r.returncode:
                    raise SystemExit("no se pudo sacar %s: %s" % (a.contra, r.stderr[-300:]))
                shutil.unpack_archive(os.path.join(otra, "p.zip"), otra)
                otra = os.path.join(otra, "PROGRAMA")
            v = _corre(otra, "antes", en)                        # (la generación no tiene que ver: las dos con la regla de antes)
            otras = sorted({k for e in v for k in v[e] if hoy[e].get(k) != v[e][k] and not (k == "nivel" and v[e][k] is None)})
            print("  ojo  desde %s cambió además, por otra cosa: %s" % (a.contra, ", ".join(otras)) if otras else "  bien nada más cambió desde %s" % a.contra)
        for g in DE_HOY:
            mal = _distinto(_corre(PROGRAMA, g, en), hoy)
            di(not mal, "%s: los %d equipos deciden lo mismo que antes" % ("NVML muda" if g == "muda" else "sm_" + g.replace(".", ""), len(hoy)), "; ".join(mal[:6]))
        for g in VIEJAS:
            x, mal = _corre(PROGRAMA, g, en), []
            for e, d in x.items():
                h = hoy[e]
                if e.startswith("0+"):                           # sin NVIDIA no hay generación que valga
                    mal += _distinto({e: d}, {e: h})
                    continue
                baja, bh = {i: (b, z) for i, b, z in d["baja"]}, {i: (b, z) for i, b, z in h["baja"]}
                sin = {i: (b, z) for i, b, z in hoy["0+32"]["baja"]}
                for que, ok in (("motor de IA sin CUDA", d["motor de IA"] == "win-cpu" and baja.get("motor") == sin.get("motor") != bh.get("motor")),
                                ("la voz, la de siempre", baja.get("motor_voz") == bh.get("motor_voz")), ("ni Gemma", not {"gemma", "gemma_chica"} & set(baja)),
                                ("nivel w0", d["nivel"] == "w0"), ("sin la grande ni la mediana", not d["la grande"][0] and not d["la mediana"] and not d["Gemma cabe"]),
                                ("no se espera a una IA que no va a llegar", d["qué Gemma hay"] is None and not d["solo la grande"]), ("sin juez", not d["el juez"][0]),
                                ("sin CLAP ni medir cabezas", not d["CLAP"] and not d["medir cabezas"]), ("sin las grandes de las tomas", d["las grandes de las tomas"] == [False, False]),
                                ("CLIP fuera de CUDA y con menos cuadros", d["CLIP"][0] is True and d["CLIP"][1] >= 8 and d["CLIP"][2] <= 60)):
                    if not ok:
                        mal.append("%s GB: %s" % (e, que))
                igual = ("perfil", "Whisper", "lee video difícil con la tarjeta", "videos a la vez", "CLIP, hilos", "ahorro")
                mal += _distinto({e: d}, {e: {k: h[k] for k in igual}})
            di(not mal, "sm_%s: sin CUDA, y lo demás como siempre (perfil, Whisper, leer video con la tarjeta)" % g.replace(".", ""), "; ".join(mal[:8]))
    finally:
        shutil.rmtree(en, ignore_errors=True)
    print("%d bien, %d mal" % (_n["bien"], _n["mal"]))
    sys.exit(1 if _n["mal"] else 0)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
probar_quien_mira.py - (25-dic, mejoras 3065 y 3066) QUIÉN mira las tomas en cada equipo, sin tarjeta, sin modelos y sin material: que
en ninguno se quede sin nadie. En uno de 10 u 11 GB con los archivos de la IA grande en el disco no miraba nadie: se la esperaba a
ella, que ahí no cabe nunca, y la vista ligera no decidía «porque está la grande». Sale con 1 si algo falla.

    python PROGRAMA/herramientas/probar_quien_mira.py
"""
import json
import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
NUCLEO = os.path.join(os.path.dirname(AQUI), "nucleo")
MAL = []

# en su proceso (lo que decide se guarda una vez por proceso): qué dice vision_ia y a quién manda a mirar _ver_con_ia de verdad
UNO = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import rutas, rendimiento, vision_ia, analizar_material as am, vista_ligera, ia_propia
ia_propia.python_torch = lambda: sys.executable
ia_propia._completar_cambios = lambda: None
vision_ia._arrancar_ollama = lambda: False                          # aquí no se enciende nada de verdad
vision_ia._pedir = vision_ia._pedir_uno = lambda *a, **k: (_ for _ in ()).throw(OSError("nadie"))
vision_ia._popen_ajeno = lambda *a, **k: (_ for _ in ()).throw(OSError("no se abre nada"))
vista_ligera.disponible = lambda: True
am._clave = lambda r: r
quien = []
am._instantes_con_ia = lambda cache, largos, log, v, repaso=False, ligera_sola=False: quien.append("ligera" if ligera_sola else "grande")
cabe = rendimiento.ia_grande()[0]
if cabe:                                                            # la que toque contesta (de mentira)
    vision_ia.modelo = lambda log=None: vision_ia.MODELO_GEMMA
    vision_ia.en_gpu = lambda minimo=0.8: True
    vision_ia.describir = lambda *a, **k: False
cache = {"a.mp4": {"tipo": "video", "ruta": "a.mp4", "nombre": "a.mp4", "dur": 20.0}}
am._ver_con_ia(cache, [("video", "a.mp4")], lambda *a: None)
g = vision_ia.gemma_gguf()
print(json.dumps({"cabe": cabe, "mira": quien[0] if quien else "nadie", "solo": vision_ia.solo_grande(), "modo": vision_ia.modo_vista(),
                  "con": vision_ia.gemma_instalada(), "gguf": g and g[2].replace("\\", "/").split("/")[-2]}))
"""


def equipo(vram, libre, con_12b=True, con_e4b=False, **mejoras):
    d = tempfile.mkdtemp(prefix="quien_mira_")
    for si, c in ((con_12b, "gemma_12b_qat"), (con_e4b, "gemma_e4b_qat")):
        if si:
            os.makedirs(os.path.join(d, "ia", "gguf", c))
            for f in ("modelo.gguf", "mmproj-BF16.gguf"):
                open(os.path.join(d, "ia", "gguf", c, f), "wb").close()
    os.makedirs(os.path.join(d, "ia", "llama_cpp", "b1"))
    open(os.path.join(d, "ia", "llama_cpp", "b1", "llama-server.exe"), "wb").close()
    env = {k: v for k, v in os.environ.items() if not k.startswith("TRAILER_")}
    env.update(TRAILER_DATOS=d, TRAILER_VRAM_GB=str(vram), TRAILER_VRAM_LIBRE_GB=str(libre), TRAILER_LIBERAR="0", TRAILER_PERFIL="normal",
               TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_IA_DESCARGA="0", TRAILER_SIN_CINECAPTIONS="1", PYTHONIOENCODING="utf-8")
    if vram < 10:
        env["TRAILER_PERFIL"] = "liviano"
    env.update({"TRAILER_MEJORA_" + k[1:]: str(v) for k, v in mejoras.items()})
    r = subprocess.run([sys.executable, "-c", UNO, NUCLEO], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, timeout=120)
    try:
        return json.loads([x for x in r.stdout.splitlines() if x.startswith("{")][-1])
    except (IndexError, ValueError):
        return {"mira": "error", "error": r.stderr[-500:]}


def ver(que, bien, dio=""):
    print("  %s  %s%s" % ("bien" if bien else "MAL ", que, "" if bien else "   -> %s" % (dio,)), flush=True)
    if not bien:
        MAL.append(que)


if __name__ == "__main__":
    if os.name != "nt":
        print("Solo Windows: en Mac la memoria es la del equipo.")
        sys.exit(0)
    print("La tarjeta y quién mira:")
    r = equipo(16, 14)
    ver("16 GB: la 12B, y solo ella", r["mira"] == "grande" and r.get("solo") and r.get("gguf") == "gemma_12b_qat", r)
    r = equipo(16, 5)
    ver("16 GB con la tarjeta ocupada ahora: lo suyo la espera, no lo mira la ligera", r["mira"] == "nadie" and r.get("solo"), r)
    for gb in (11, 10):
        r = equipo(gb, gb - 1)
        ver("%d GB con la 12B en el disco: la vista ligera" % gb, r["mira"] == "ligera", r)
    r = equipo(11, 10, con_12b=False)
    ver("11 GB sin la 12B en el disco: la vista ligera, como siempre", r["mira"] == "ligera", r)
    r = equipo(8, 7)
    ver("8 GB: la vista ligera, como siempre", r["mira"] == "ligera", r)
    r = equipo(11, 10, m3066=0)
    ver("(con la 3066 apagada se ve el fallo de antes: no miraba nadie)", r["mira"] == "nadie", r)
    print("Donde la 12B no cabe, la E4B (3065, apagada de fábrica):")
    r = equipo(11, 10, con_e4b=True)
    ver("apagada, aunque esté bajada no mira ella", r["mira"] == "ligera" and r.get("con") != "E4B", r)
    r = equipo(11, 10, con_e4b=True, m3065=1)
    ver("encendida, mira la E4B y no la 12B", r["mira"] == "grande" and r.get("con") == "E4B" and r.get("gguf") == "gemma_e4b_qat", r)
    r = equipo(16, 14, con_e4b=True, m3065=1)
    ver("donde cabe la 12B sigue mandando la 12B", r["mira"] == "grande" and r.get("con") == "12B" and r.get("gguf") == "gemma_12b_qat", r)
    r = equipo(11, 10, m3065=1)
    ver("encendida y sin bajar: la vista ligera", r["mira"] == "ligera", r)
    print("Todo bien." if not MAL else "%d MAL" % len(MAL))
    sys.exit(1 if MAL else 0)

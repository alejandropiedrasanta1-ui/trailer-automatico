# -*- coding: utf-8 -*-
"""
ia_propia.py - Las IA grandes del programa, PROPIAS: se bajan solas (1-dic, la persona: «que todas las IA y plantillas
vengan por default en los instaladores»; eligio que las grandes se bajen al instalar o al abrir por primera vez, con su
avance, en Windows y Mac, y que valga tambien con las actualizaciones).

Que hay (config/ia.json, el manifiesto; lo arma compilar/ia/preparar_ia.py):
- motor      Python 3.14 + PyTorch + transformers (Gemma 4, CLIP, SigLIP 2, WavLM). Variantes win-cuda / win-cpu /
             mac-arm64 (Mac Intel: nada). Un .zip / .tar.gz partido en piezas de < 2 GB (releases de GitHub).
- motor_voz  Python 3.14 + faster-whisper (Whisper large-v3-turbo).
- clip, siglip, wavlm, whisper, gemma: las carpetas de los modelos, archivo por archivo, de Hugging Face en una
             revision FIJA (no cambia) y, de respaldo, partidas en los releases.
Todo llega a DATOS/ia (motor/, motor_voz/, modelos/<id>/) y cada archivo se comprueba con su sha256 (el manifiesto va
dentro del programa: lo firma la propia actualizacion). Reanuda lo cortado (.parte + Range). Nada de PowerShell: urllib
en un hilo (o `python ia_propia.py bajar` en la consola).

Quien usa la IA pregunta aqui (primero lo propio, despues CineCaptions y la cache de Hugging Face):
    python_torch(), python_voz(), modelo("gemma"|"clip"|"siglip"|"wavlm"|"whisper"), es_propio(py)
Y la ventana: plan() -> lo que falta; bajar(progreso, parar, log) lo baja; resumen(plan) en palabras.

Variables: TRAILER_IA_DESCARGA=0 (no baja nada), TRAILER_URL_IA=<base> (las piezas de otro sitio, p. ej. file:///...),
TRAILER_IA_MANIFIESTO=<ruta> (otro manifiesto), TRAILER_SIN_CINECAPTIONS=1 (hace como si no estuviera CineCaptions),
TRAILER_IA_GEMMA=1|0 (fuerza bajar o no la grande). USE_HUB_KERNELS (la lee transformers) queda en 0: ver abajo.
"""
import hashlib
import json
import os
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rutas

# (24-dic, VISTO: el motor de CineCaptions pasó a transformers 5.27.1 sin el paquete «kernels», que esa versión usa de
# fábrica en cada from_pretrained, y NINGÚN modelo cargaba: «Kernels are not available») Son funciones compiladas que
# transformers baja del hub por su cuenta; el programa no usa ninguna. Aquí, porque quien abre python_torch() o
# python_voz() pasa por este archivo y su ayudante hereda el entorno. Si la persona la puso a mano, manda la suya.
os.environ.setdefault("USE_HUB_KERNELS", "0")

CARPETA = os.path.join(rutas.DATOS, "ia")
BAJANDO = os.path.join(CARPETA, "bajando")
INSTALADO = os.path.join(CARPETA, "instalado.json")
PIEZA = 1 << 20                     # 1 MB por lectura
MARGEN_DISCO = 2 * 1024 ** 3        # lo que se deja libre en el disco despues de bajar
GEMMA_RAM_MAC_GB = 32.0             # Mac: Gemma 4 entera va a la memoria unificada (16 GB de pesos)
_candado = threading.Lock()

# lo que busca cada IA en la cache de Hugging Face (la de CineCaptions) y los archivos sin los que no sirve
HF = {"gemma": ("models--google--gemma-4-E4B-it", ("model.safetensors", "config.json", "tokenizer.json")),
      # (6-dic) Gemma 4 E2B, la chica: la mitad de memoria de video (vision_ia.gemma_cinecaptions la elige)
      "gemma_chica": ("models--google--gemma-4-E2B-it", ("model.safetensors", "config.json", "tokenizer.json")),
      # (6-dic) Gemma 4 12B: la SEGUNDA MIRADA de lo dudoso (vision_ia.segunda_mirada); NO está en el manifiesto (24 GB):
      # solo se usa si está en DATOS/ia/modelos/gemma_12b o en la caché de Hugging Face
      "gemma_12b": ("models--google--gemma-4-12B-it", ("model.safetensors", "config.json", "tokenizer.json")),
      "clip": ("models--openai--clip-vit-large-patch14", ("model.safetensors", "config.json", "tokenizer.json")),
      "siglip": ("models--google--siglip2-base-patch16-224", ("model.safetensors", "config.json")),
      # (16-dic, mejoras 2302 y 2303; la persona: «dame más IAs para que analicen el video en local») las grandes, solo
      # si están en DATOS/ia/modelos (no se bajan solas: plan() va por el manifiesto, no por esta lista)
      "siglip_grande": ("models--google--siglip2-so400m-patch14-384", ("model.safetensors", "config.json",
                                                                        "tokenizer.json")),
      # (31-dic, mejora 3306) las dos gigantes juntas (ia_tomas._juntas_carpetas): solo si están en DATOS/ia/modelos
      "siglip_gigante": ("models--google--siglip2-giant-opt-patch16-384", ("model.safetensors.index.json", "config.json",
                                                                              "preprocessor_config.json")),
      "clip_bigg": ("models--laion--CLIP-ViT-bigG-14-laion2B-39B-b160k", ("model.safetensors.index.json", "config.json",
                                                                            "preprocessor_config.json")),
      "xclip_grande": ("models--microsoft--xclip-large-patch14", ("model.safetensors", "config.json", "tokenizer.json")),
      # (17-dic, mejora 2355) DINOv3 grande: el repo pide la aprobación de Meta; solo si está en DATOS/ia/modelos
      # (17-dic, mejora 2356) VideoPrism LvT grande (Apache 2.0): el formato de transformers está en refs/pr/2 del repo
      "videoprism_lvt": ("models--google--videoprism-lvt-large-f8r288", ("model.safetensors", "config.json",
                                                                         "tokenizer.json")),
      "dinov3_grande": ("models--facebook--dinov3-vitl16-pretrain-lvd1689m", ("model.safetensors", "config.json")),
      "wavlm": ("models--microsoft--wavlm-base-plus-sv", ("pytorch_model.bin", "config.json")),
      "whisper": ("models--mobiuslabsgmbh--faster-whisper-large-v3-turbo", ("model.bin", "config.json", "tokenizer.json")),
      "whisper_grande": ("models--Systran--faster-whisper-large-v3", ("model.bin", "config.json", "tokenizer.json")),
      # (25-dic, mejoras 3053 y 3054; la persona: «agrega más IAs locales») las que oyen: quién escribe lo que se dice
      # (Apache-2.0) y quién habla (OpenMDW-1.1). Se abren con transformers 5.27 o más nuevo: conoce()
      "cohere_transcribe_2": ("models--CohereLabs--cohere-transcribe-2.0", ("model.safetensors", "config.json",
                                                                             "tokenizer.json")),
      "nemotron3_diarization": ("models--nvidia--Nemotron-3-Diarization", ("model.safetensors", "config.json")),
      # (25-dic, mejora 3061) las personas enteras —de espaldas, de noche, en grupo— para el vertical: D-FINE X las encuentra y
      # ViTPose++ les pone la cabeza y los hombros. Apache-2.0 las dos: van en el instalador (YOLO26 no podía)
      "dfine_x": ("models--ustc-community--dfine-xlarge-obj2coco", ("model.safetensors", "config.json",
                                                                       "preprocessor_config.json")),
      "vitpose_large": ("models--usyd-community--vitpose-plus-large", ("model.safetensors", "config.json",
                                                                          "preprocessor_config.json")),
      "florence_grande": ("models--florence-community--Florence-2-large", ("model.safetensors", "config.json",
                                                                             "tokenizer.json")),     # (mejora 2357)
      "florence": ("models--florence-community--Florence-2-base", ("model.safetensors", "config.json", "tokenizer.json"))}


class Cancelado(Exception):
    pass


# ------------------------------------------------------------------------------------------------ donde esta cada cosa
def _sin_cc():
    return os.environ.get("TRAILER_SIN_CINECAPTIONS") == "1"


def variante():
    """win-cuda / win-cpu / mac-arm64, o None (Mac Intel u otro: sin IA grande propia)."""
    if rutas.ES_WIN:
        try:
            import rendimiento
            return "win-cuda" if rendimiento.cuda_sirve() else "win-cpu"
        except Exception:
            return "win-cpu"
    if rutas.ES_MAC:
        import platform
        return "mac-arm64" if platform.machine() == "arm64" else None
    return None


def _python_en(carpeta):
    if rutas.ES_MAC or not rutas.ES_WIN:
        py = os.path.join(carpeta, "python", "bin", "python3.14")
    else:
        py = os.path.join(carpeta, "python", "python.exe")
    return py if os.path.exists(py) else None


def _cinecaptions(motor):
    if _sin_cc():
        return None
    if rutas.ES_MAC:
        base = os.path.expanduser("~/Library/Application Support/CineCaptions")
    else:
        base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CineCaptions")
    py = _python_en(os.path.join(base, motor))
    if py and rutas.CASA:                # (24-dic) con carpeta elegida, el motor de otro programa se usa pero no se le deja nada
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    return py


def _instalado():
    try:
        with open(INSTALADO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar_instalado(d):
    os.makedirs(CARPETA, exist_ok=True)
    tmp = INSTALADO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, INSTALADO)


def python_torch():
    """El Python con PyTorch: el propio (DATOS/ia/motor) o el de CineCaptions (motor_qwen); None si no hay."""
    _completar_cambios()
    return _python_en(os.path.join(CARPETA, "motor")) or _cinecaptions("motor_qwen")


def python_voz():
    """El Python con faster-whisper: el propio (DATOS/ia/motor_voz) o el de CineCaptions (motor_compat)."""
    _completar_cambios()
    return _python_en(os.path.join(CARPETA, "motor_voz")) or _cinecaptions("motor_compat")


def conoce(py, familia):
    """¿El transformers de ese Python trae esa familia de modelos («cohere_asr_v2», «nemotron3_diarization»…)? Un equipo con
    el motor de una versión anterior todavía no: entonces se sigue con la IA de antes."""
    base = os.path.dirname(os.path.abspath(py))
    sitios = [os.path.join(base, "Lib", "site-packages")] if rutas.ES_WIN else \
        [os.path.join(os.path.dirname(base), "lib", "python3.14", "site-packages")]
    return any(os.path.isdir(os.path.join(s, "transformers", "models", familia)) for s in sitios)


def es_propio(py):
    """True si ese Python es uno de los bajados por el programa (ya trae Pillow: no hace falta la carpeta --libs)."""
    try:
        return bool(py) and os.path.normcase(os.path.abspath(py)).startswith(os.path.normcase(os.path.abspath(CARPETA)))
    except (TypeError, ValueError):
        return False


def _snapshot_hf(repo, archivos):
    if _sin_cc():
        return None
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = os.path.join(hub, repo, "snapshots")
    try:
        carpetas = sorted((os.path.join(snaps, d) for d in os.listdir(snaps)), key=os.path.getmtime, reverse=True)
    except OSError:
        return None
    return next((c for c in carpetas if all(os.path.exists(os.path.join(c, f)) for f in archivos)), None)


def modelo(nombre):
    """La carpeta del modelo (la propia, DATOS/ia/modelos/<nombre>, o la de la cache de Hugging Face) o None."""
    _completar_cambios()
    repo, archivos = HF[nombre]
    propia = os.path.join(CARPETA, "modelos", nombre)
    if all(os.path.exists(os.path.join(propia, f)) for f in archivos):
        return propia
    return _snapshot_hf(repo, archivos)


def gemma_elegida():
    """(id, carpeta) de la Gemma que usa este equipo: la chica (E2B, «gemma_chica») en las tarjetas de menos de 20 GB
    si ya está bajada —o si es la única que hay—; si no, la E4B («gemma»). (None, None) si no hay ninguna.
    TRAILER_GEMMA_CHICA=1|0 lo fuerza (rendimiento.gemma_chica)."""
    # (8-dic, la persona: «elimina las IA pequeñas para garantizar que no las use») la chica (E2B) ya NO se elige nunca,
    # aunque esté en el disco o sea la única: la que mira todo es la 12B (vision_ia.solo_grande) y, donde no está, la E4B
    grande = modelo("gemma")
    return ("gemma", grande) if grande else (None, None)


def _gemma_que_baja():
    """El paquete de Gemma que le toca a este equipo: las tarjetas de menos de 20 GB bajan la chica (9,6 GB) EN LUGAR
    de la E4B (15 GB), aunque la E4B ya esté (la de CineCaptions): con la chica la tarjeta no queda llena."""
    return "gemma"                   # (8-dic) la chica no se baja nunca: «solo usa los modelos grandes»


def origen(ruta):
    return "propia" if es_propio(ruta) else "de CineCaptions"


# ------------------------------------------------------------------------------------------------- el manifiesto y el plan
def manifiesto():
    ruta = os.environ.get("TRAILER_IA_MANIFIESTO") or os.path.join(rutas.CONFIG_PROG, "ia.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return {"paquetes": []}
    m["_base"] = os.environ.get("TRAILER_URL_IA") or m.get("base") or ""
    return m


def _gemma_cabe():
    f = os.environ.get("TRAILER_IA_GEMMA", "").strip()
    if f in ("0", "1"):
        return f == "1"
    try:
        import rendimiento
        if rendimiento.liviano():
            return False
        if rutas.ES_MAC:
            import equipo
            return float(equipo.datos().get("ram_gb") or 0) >= GEMMA_RAM_MAC_GB
        return rendimiento.vram_cuda_gb() >= rendimiento.GRANDE_MIN_GB
    except Exception:
        return False


def _su_variante(pid, var):
    """El motor de la voz (ctranslate2) sí conoce las NVIDIA que PyTorch ya no: con una GTX 10xx se queda el de siempre."""
    import rendimiento
    return "win-cuda" if pid == "motor_voz" and var == "win-cpu" and rendimiento.cuda_vieja() else var


def _entrada(p, var):
    """Lo que se baja de un paquete en este equipo: la variante (motores) o la lista de archivos (modelos)."""
    if p.get("variantes") is not None:
        v = (p["variantes"] or {}).get(var)
        return v if v and v.get("sha256") else None
    arch = p.get("archivos") or []
    return {"archivos": arch} if arch and all(a.get("sha256") for a in arch) else None


def _huella(entrada):
    if "archivos" in entrada:
        return hashlib.sha256("|".join(a["sha256"] for a in entrada["archivos"]).encode()).hexdigest()
    return entrada["sha256"]


def _tam(entrada):
    if "archivos" in entrada:
        return sum(int(a.get("tam") or 0) for a in entrada["archivos"])
    return int(entrada.get("tam") or 0)


def _ya_completo(pid, entrada):
    """(6-dic) El modelo ya está entero en su carpeta propia (cada archivo del manifiesto con su tamaño) aunque no lo
    haya bajado el programa: copiado a mano o devuelto por restaurar_pc. Sin esto se bajaba otra vez (10 GB)."""
    carpeta = os.path.join(CARPETA, "modelos", pid)
    try:
        return all(os.path.getsize(os.path.join(carpeta, a["nombre"])) == int(a["tam"]) for a in entrada["archivos"])
    except (OSError, KeyError, TypeError, ValueError):
        return False


def _liviano():
    try:
        import rendimiento
        return rendimiento.liviano()
    except Exception:
        return False


def _del_paquete():
    """Los nombres de config/ia.json que ya puso el instalador (alguno, aligerado: su huella es otra): no se vuelven a bajar."""
    try:
        import paquete_ia
        import ia_origen
        ya = set(paquete_ia._registro()) | set(ia_origen._registro())
    except Exception:
        return set()
    return ya | {n for n, x in (("motor", "motor_cuda"), ("motor", "motor_cpu"), ("motor", "motor_mac"), ("motor_voz", "motor_voz_mac"),
                                ("gemma", "gemma_12b_qat"), ("gemma", "gemma_e4b_qat")) if x in ya}


def _plan_paquete():
    """(25-dic) Las IA vienen con el instalador (paquete_ia.py). Lo que le falte a este equipo —se dejó para después, cambió de tarjeta, o la
    versión nueva trae una más— en la forma de plan(), si sus piezas están a mano (un USB con la carpeta IA) o ya se publicaron.
    None: aún no están publicadas (paquete_ia.PUBLICADAS), o no hay de dónde sacarlas: como siempre, por config/ia.json."""
    try:
        import paquete_ia
        if not paquete_ia.PUBLICADAS:
            import ia_origen                          # (27-dic) el instalador las trae de la página de cada una: si quedó a medias, se sigue por ahí
            if not (ia_origen.empezado() and paquete_ia.de_su_pagina()):
                return None
            return [(dict(ia, que=ia["nombre"]), {"paquete": True}, ia_origen._pesa(ia)) for ia in ia_origen.falta()]
        ind = paquete_ia.indice()
        if ind is None or not paquete_ia.nivel():
            return None
        ias = paquete_ia.falta(ind)
        if ias and not paquete_ia._base(ind):
            donde = paquete_ia.buscar([p for ia in ias for p in ia["piezas"]])
            ias = [ia for ia in ias if all(p["n"] in donde for p in ia["piezas"])]
            if not ias:
                return None
        return [(dict(ia, que=ia["nombre"]), {"paquete": True}, sum(p["tam"] for p in ia["piezas"])) for ia in ias]
    except Exception:
        return None


def _poner_paquete(pl, progreso, parar, log):
    """bajar() con las del paquete: lo mismo que hace el instalador, contándoselo a la ventana."""
    import paquete_ia

    class Aviso:
        nombre = ""

        def linea(self, que, *x):
            if que == "IA":
                self.nombre = str(x[3])
                if log:
                    log("IA: poniendo %s" % self.nombre)
            elif que == "BYTES" and progreso:
                progreso(int(x[0]), int(x[1]), self.nombre)
            elif que == "AVISO" and log:
                log("IA: %s" % x[0])

        def progreso(self, *_):
            pass

        def parar(self):
            return parar is not None and parar.is_set()
    try:
        paquete_ia.poner(Aviso())
    except paquete_ia.Fallo as ex:
        if ex.codigo == "cancelado":
            raise Cancelado()
        if ex.codigo != "faltan_piezas":
            raise IOError(str(ex))
    quedan = {ia["id"] for ia in paquete_ia.falta(paquete_ia.indice())}
    return {"hechos": [p["id"] for p, _, _ in pl if p["id"] not in quedan],
            "fallos": [(p["id"], "faltan sus piezas") for p, _, _ in pl if p["id"] in quedan], "bytes": sum(x[2] for x in pl)}


def plan(forzar=False):
    """Lo que falta bajar en este equipo: [(paquete, entrada, bytes)] en orden (motores primero, Gemma al final).
    No baja lo que CineCaptions ya trae (salvo forzar o TRAILER_SIN_CINECAPTIONS=1), ni Gemma donde no se usaria
    (modo liviano, tarjeta de < 12 GB, Mac con < 32 GB), ni lo que aun no esta publicado (sin sha256)."""
    if os.environ.get("TRAILER_IA_DESCARGA") == "0":
        return []
    var = variante()
    if not var:
        return []
    pk = None if forzar else _plan_paquete()
    if pk is not None:
        return pk
    m, hechos, puestas = manifiesto(), _instalado(), _del_paquete()
    falta, motores = [], {"motor": python_torch(), "motor_voz": python_voz()}
    for p in m.get("paquetes") or []:
        pid = p["id"]
        if pid in ("gemma", "gemma_chica") and (not _gemma_cabe() or pid != _gemma_que_baja()):
            continue
        if p.get("espera") and not forzar:
            continue                                           # (25-dic) aún no toca bajarla sola: solo si viene en el instalador
        if var not in (p.get("solo") or [var]) or pid in ("cohere_transcribe_2", "gaze_lle") and _liviano():
            continue                                           # (25-dic) 4,3 GB que ese equipo no usaría: escribe Whisper
        e = _entrada(p, _su_variante(pid, var))
        if not e:
            continue
        if (hechos.get(pid) or {}).get("huella") == _huella(e) or pid in puestas:
            continue
        if "archivos" in e and not forzar and _ya_completo(pid, e):
            continue
        if not forzar:
            if pid in motores and motores[pid] and not es_propio(motores[pid]):
                continue                                       # el de CineCaptions sirve igual
            if pid in HF and _snapshot_hf(*HF[pid]):
                continue                                       # ya esta en la cache de Hugging Face
        req = p.get("requiere")
        if req and not motores.get(req) and not any(x[0]["id"] == req for x in falta):
            continue                                           # sin su motor no sirve (aun no publicado)
        falta.append((p, e, _tam(e)))
    return falta


def _gb(n):
    return ("%.1f GB" % (n / 1024.0 ** 3)).replace(".", ",")


def resumen(pl):
    if not pl:
        return "Las IA ya están."
    return "%s en %d parte(s): %s" % (_gb(sum(x[2] for x in pl)), len(pl), ", ".join(x[0].get("que") or x[0]["id"]
                                                                                   for x in pl))


# ------------------------------------------------------------------------------------------------------------ la descarga
class _Avance:
    def __init__(self, total, progreso, parar):
        self.total, self.hechos, self.texto = total, 0, ""
        self.progreso, self.parar, self.ultimo = progreso, parar, 0.0
        self.t0, self.h0 = time.time(), 0

    def sumar(self, n, forzar=False):
        self.hechos += n
        if self.parar is not None and self.parar.is_set():
            raise Cancelado()
        ahora = time.time()
        if self.progreso and (forzar or ahora - self.ultimo >= 0.25):
            self.ultimo = ahora
            try:
                self.progreso(self.hechos, self.total, self.texto)
            except Exception:
                pass

    def restante(self):
        """Segundos que faltan, por la velocidad de lo bajado en esta sesion (None al principio)."""
        dt, hb = time.time() - self.t0, self.hechos - self.h0
        if dt < 5 or hb <= 0:
            return None
        return (self.total - self.hechos) / (hb / dt)


def _url(base, u):
    return u if "://" in u else urllib.parse.urljoin(base if base.endswith("/") else base + "/", u)


def _bajar_url(url, ruta, tam, av):
    """Baja url a ruta, siguiendo desde donde quedo (Range). Cuenta en av lo que va llegando."""
    for intento in range(6):
        hay = os.path.getsize(ruta) if os.path.exists(ruta) else 0
        if hay > tam:
            os.remove(ruta)
            hay = 0
        if intento == 0:
            av.sumar(hay, True)                      # lo de una vez anterior ya cuenta
        if hay == tam:
            return
        try:
            if url.startswith("file:"):
                origen_f = open(urllib.request.url2pathname(urllib.parse.urlparse(url).path), "rb")
                origen_f.seek(hay)
                desde = hay
            else:
                cab = {"User-Agent": "TrailerAutomatico"}
                if hay:
                    cab["Range"] = "bytes=%d-" % hay
                origen_f = urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=60,
                                                  context=rutas.contexto_ssl() if url.startswith("https:") else None)
                desde = hay if getattr(origen_f, "status", 200) == 206 else 0
            with origen_f, open(ruta, "r+b" if desde and os.path.exists(ruta) else "wb") as dest:
                if desde != hay:                     # el servidor no siguio: de cero
                    av.sumar(-hay)
                dest.seek(desde)
                dest.truncate()
                while True:
                    b = origen_f.read(PIEZA)
                    if not b:
                        break
                    dest.write(b)
                    av.sumar(len(b))
            if os.path.getsize(ruta) == tam:
                return
            raise IOError("llegó incompleto (%d de %d)" % (os.path.getsize(ruta), tam))
        except Cancelado:
            raise
        except Exception:
            if intento == 5:
                raise
            for _ in range(min(60, 3 * 2 ** intento)):       # espera, pero se puede cortar
                if av.parar is not None and av.parar.is_set():
                    raise Cancelado()
                time.sleep(1)


def _sha256(ruta, parar=None):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while True:
            b = f.read(8 * PIEZA)
            if not b:
                break
            h.update(b)
            if parar is not None and parar.is_set():
                raise Cancelado()
    return h.hexdigest()


def _bajar_archivo(a, destino, base, av, log):
    """Un archivo del manifiesto ({tam, sha256, fuentes:[{url}|{partes:[{url,tam,sha256}]}]}) a destino, comprobado.
    Prueba las fuentes en orden; si una falla, la siguiente."""
    if os.path.exists(destino) and os.path.getsize(destino) == a["tam"] and _sha256(destino, av.parar) == a["sha256"]:
        av.sumar(a["tam"], True)
        return
    parte = destino + ".parte"
    errores = []
    for fuente in a.get("fuentes") or []:
        antes = av.hechos
        try:
            if fuente.get("partes"):
                trozos = []
                for i, pz in enumerate(fuente["partes"]):
                    r = "%s.p%02d" % (destino, i)
                    _bajar_url(_url(base, pz["url"]), r, pz["tam"], av)
                    if _sha256(r, av.parar) != pz["sha256"]:
                        os.remove(r)
                        raise IOError("la pieza %d no coincide (sha256)" % (i + 1))
                    trozos.append(r)
                with open(parte, "wb") as dest:            # se juntan (y se borran las piezas)
                    for r in trozos:
                        with open(r, "rb") as f:
                            shutil.copyfileobj(f, dest, 8 * PIEZA)
                for r in trozos:
                    os.remove(r)
            else:
                _bajar_url(_url(base, fuente["url"]), parte, a["tam"], av)
            if _sha256(parte, av.parar) != a["sha256"]:
                os.remove(parte)
                raise IOError("no coincide su sha256")
            os.replace(parte, destino)
            return
        except Cancelado:
            raise
        except Exception as ex:
            errores.append("%s: %s" % (fuente.get("url") or "piezas", ex))
            av.sumar(-(av.hechos - antes))
            if log:
                log("IA: %s no se pudo bajar de una fuente (%s); se prueba la siguiente" % (
                    os.path.basename(destino), ex))
    raise IOError("; ".join(errores) or "sin fuentes publicadas")


def _cambiar(nuevo, final):
    """Pone la carpeta nueva en su lugar. Si la vieja esta en uso (un Python abierto), queda para el proximo arranque."""
    viejo = final + ".viejo"
    if os.path.exists(viejo):
        shutil.rmtree(viejo, ignore_errors=True)
    try:
        if os.path.exists(final):
            os.replace(final, viejo)
        os.replace(nuevo, final)
    except OSError:
        if not os.path.exists(final) and os.path.exists(viejo):
            os.replace(viejo, final)
        return False
    shutil.rmtree(viejo, ignore_errors=True)
    return True


def _completar_cambios():
    """Lo que quedo a medio cambiar (carpeta en uso la otra vez) se termina antes de usarla."""
    try:
        for n in os.listdir(CARPETA):
            if n.endswith(".nuevo"):
                _cambiar(os.path.join(CARPETA, n), os.path.join(CARPETA, n[:-6]))
        for mods in (os.path.join(CARPETA, *x) for x in (("modelos",), ("gguf",), ("llama_cpp",), ("earshot", "hf"))):
            for n in (os.listdir(mods) if os.path.isdir(mods) else []):
                if n.endswith(".nuevo"):
                    _cambiar(os.path.join(mods, n), os.path.join(mods, n[:-6]))
    except OSError:
        pass


def _desempacar(archivo, formato, destino, parar):
    if os.path.exists(destino):
        shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino, exist_ok=True)
    if formato == "zip":
        import zipfile
        with zipfile.ZipFile(archivo) as z:
            for info in z.infolist():
                if parar is not None and parar.is_set():
                    raise Cancelado()
                z.extract(info, destino)
    else:
        import tarfile
        with tarfile.open(archivo, "r:*") as t:
            t.extractall(destino, filter="data")


def _paquete(p, e, base, av, log):
    pid = p["id"]
    os.makedirs(BAJANDO, exist_ok=True)
    if "archivos" in e:                                   # un modelo: archivo por archivo a su carpeta
        tmp = os.path.join(BAJANDO, pid)
        os.makedirs(tmp, exist_ok=True)
        final = os.path.join(CARPETA, "modelos", pid)
        for a in e["archivos"]:
            av.texto = "%s · %s" % (p.get("que") or pid, a["nombre"])
            dest, ya = os.path.join(tmp, a["nombre"]), os.path.join(final, a["nombre"])
            os.makedirs(os.path.dirname(dest), exist_ok=True)      # (25-dic) un modelo con carpetas dentro (Cohere)
            if not os.path.exists(dest) and os.path.exists(ya) and os.path.getsize(ya) == a["tam"]:
                try:                    # una actualizacion que cambia otro archivo: este no se vuelve a bajar
                    os.link(ya, dest)   # (enlace duro: si no coincide, se baja a .parte y se reemplaza, sin tocarlo)
                except OSError:
                    pass
            _bajar_archivo(a, dest, base, av, log)
        os.makedirs(os.path.dirname(final), exist_ok=True)
        nuevo = final + ".nuevo"
        if os.path.exists(nuevo):
            shutil.rmtree(nuevo, ignore_errors=True)
        os.replace(tmp, nuevo)
        _cambiar(nuevo, final)
    else:                                                 # un motor: el archivo empacado, y se desempaca
        av.texto = p.get("que") or pid
        arch = os.path.join(BAJANDO, e["archivo"])
        _bajar_archivo(e, arch, base, av, log)
        av.texto = "%s · preparando" % (p.get("que") or pid)
        av.sumar(0, True)
        final = os.path.join(CARPETA, p.get("carpeta") or pid)
        _desempacar(arch, e.get("formato") or "zip", final + ".nuevo", av.parar)
        _cambiar(final + ".nuevo", final)
        try:
            os.remove(arch)
        except OSError:
            pass
    hechos = _instalado()
    hechos[pid] = {"huella": _huella(e), "fecha": time.strftime("%Y-%m-%d %H:%M"), "bytes": _tam(e)}
    if "archivo" in e:
        hechos[pid]["archivo"] = e["archivo"]
    _guardar_instalado(hechos)


def bajar(progreso=None, parar=None, log=None, forzar=False, pl=None):
    """Baja lo que falta (plan()). progreso(hechos, total, texto) cada 1/4 s; parar = threading.Event para cortar
    (lo bajado queda y la otra vez sigue). -> {"hechos": [...], "fallos": [...], "bytes": n}. Lanza Cancelado."""
    if not _candado.acquire(blocking=False):
        raise RuntimeError("ya se están bajando")
    try:
        pl = plan(forzar) if pl is None else pl
        if not pl:
            return {"hechos": [], "fallos": [], "bytes": 0}
        if pl[0][1].get("paquete"):
            return _poner_paquete(pl, progreso, parar, log)
        total = sum(x[2] for x in pl)
        os.makedirs(CARPETA, exist_ok=True)
        libre = shutil.disk_usage(CARPETA).free
        motores = sum(x[2] for x in pl if "archivo" in x[1])     # el empacado y lo desempacado a la vez
        if libre < total + motores * 1.5 + MARGEN_DISCO:
            raise IOError("no hay espacio: hacen falta %s libres en el disco de %s y hay %s" % (
                _gb(total + motores * 1.5 + MARGEN_DISCO), CARPETA, _gb(libre)))
        base = manifiesto()["_base"]
        av = _Avance(total, progreso, parar)
        hechos, fallos = [], []
        for p, e, n in pl:
            antes = av.hechos
            try:
                if log:
                    log("IA: bajando %s (%s)" % (p.get("que") or p["id"], _gb(n)))
                _paquete(p, e, base, av, log)
                hechos.append(p["id"])
                if log:
                    log("IA: %s lista" % (p.get("que") or p["id"]))
            except Cancelado:
                raise
            except Exception as ex:
                fallos.append((p["id"], str(ex)))
                av.sumar(n - (av.hechos - antes))                  # lo que no se bajo cuenta como pasado
                if log:
                    log("IA: no se pudo bajar %s: %s" % (p.get("que") or p["id"], ex))
        av.sumar(0, True)
        return {"hechos": hechos, "fallos": fallos, "bytes": total}
    finally:
        _candado.release()


def bajando():
    return _candado.locked()


# ------------------------------------------------------------------------------------------------------------- consola
def _consola():
    import argparse
    ap = argparse.ArgumentParser(description="Las IA grandes del programa (DATOS/ia)")
    ap.add_argument("que", choices=("estado", "plan", "bajar"))
    ap.add_argument("--forzar", action="store_true", help="aunque CineCaptions ya las tenga")
    a = ap.parse_args()
    if a.que == "estado":
        print("Carpeta:", CARPETA, "| variante:", variante())
        print("Python con torch:", python_torch())
        print("Python de la voz:", python_voz())
        for n in HF:
            print("  %-8s %s" % (n, modelo(n)))
        print("Instalado:", json.dumps(_instalado(), ensure_ascii=False))
        return
    pl = plan(a.forzar)
    print(resumen(pl))
    if a.que == "bajar" and pl:
        def prog(h, t, txt):
            sys.stdout.write("\r%5.1f %%  %s de %s  %-60s" % (100.0 * h / max(1, t), _gb(h), _gb(t), txt[:60]))
            sys.stdout.flush()
        r = bajar(prog, log=lambda s: print("\n" + s), forzar=a.forzar, pl=pl)
        print("\n", json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    _consola()

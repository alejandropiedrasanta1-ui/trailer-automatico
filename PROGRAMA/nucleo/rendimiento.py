# -*- coding: utf-8 -*-
"""
rendimiento.py - El MODO LIVIANO para equipos chicos (30-nov). Un usuario (laptop i7-13650HX, RTX 4050 Laptop de 6 GB,
Kaspersky) reporto: «va muy lento», «laguea toda su PC y ni el mouse ni el teclado puede usar». La persona: «para ese
tipo de PC utiliza modelos de IA más livianos».

Dos causas: (1) el programa subia SU prioridad y la de sus procesos (ffmpeg, la IA) a ALTA y analizaba con todos los
nucleos: Windows dejaba sin turno al mouse y al teclado; (2) Gemma 4 E4B ocupa ~9 GB de video: en 6 GB se desborda a la
RAM y todo va lentisimo.

    perfil()      -> "liviano" | "normal" (TRAILER_PERFIL=liviano|normal lo fuerza; estado «perfil_rendimiento»)
    aplicar(log)  -> en liviano baja una vez los ajustes de los modulos de analisis (llamar al empezar a analizar)
Liviano = tarjeta de video con menos de VRAM_MIN_GB, o sin NVIDIA, o menos de RAM_MIN_GB de RAM.
"""
import os

VRAM_MIN_GB = 10.0     # Gemma 4 E4B entero pide ~9 GB de video
RAM_MIN_GB = 24.0
RAM_MIN_MAC_GB = 16.0      # Mac: memoria unificada (la IA y el video comparten la RAM)
WHISPER_GPU_MIN_GB = 3.5   # menos: la voz en el procesador (int8)
CLIP_GPU_MIN_GB = 2.5      # menos: CLIP tambien en el procesador
_hecho = {"aplicado": False, "perfil": None}


def vram_gb():
    """La memoria de video mas grande de una tarjeta NVIDIA (GB) o 0. TRAILER_VRAM_GB la finge (probar tarjetas chicas)."""
    if os.environ.get("TRAILER_VRAM_GB"):
        try:
            return float(os.environ["TRAILER_VRAM_GB"])
        except ValueError:
            pass
    try:
        import equipo
        return max([m or 0 for n, m, _ in equipo.datos().get("gpus") or [] if "nvidia" in str(n).lower()] or [0])
    except Exception:
        return 0.0


# (1.9.28, la persona: «que aprovechen la máquina al máximo con IAs pequeñas, no una grande que solo ocupe espacio y
# rendimiento») las IAs chicas (vista ligera = CLIP + YuNet, caras, emocion, Whisper) van siempre; la grande (Gemma 4,
# ~9 GB de video) SOLO con tarjeta de GRANDE_MIN_GB o mas y GRANDE_LIBRE_GB libres al empezar (con DaVinci abierto la
# tarjeta suele estar llena y Gemma se desbordaba a la RAM: 5-10 veces mas lenta y la PC trabada).
GRANDE_MIN_GB = 12.0
GRANDE_LIBRE_GB = 10.0


def vram_libre_gb():
    """Memoria de video LIBRE ahora (GB) de la NVIDIA con mas libre, por NVML (sin abrir procesos); None si no se sabe."""
    if os.environ.get("TRAILER_VRAM_LIBRE_GB"):
        try:
            return float(os.environ["TRAILER_VRAM_LIBRE_GB"])
        except ValueError:
            pass
    if os.name != "nt":
        return None
    try:
        import ctypes

        class _Mem(ctypes.Structure):
            _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]
        nv = ctypes.WinDLL(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"))
        if nv.nvmlInit_v2() != 0:
            return None
        try:
            n = ctypes.c_uint(0)
            if nv.nvmlDeviceGetCount_v2(ctypes.byref(n)) != 0:
                return None
            libre = []
            for i in range(n.value):
                h, m = ctypes.c_void_p(), _Mem()
                if nv.nvmlDeviceGetHandleByIndex_v2(i, ctypes.byref(h)) == 0 and \
                        nv.nvmlDeviceGetMemoryInfo(h, ctypes.byref(m)) == 0:
                    libre.append(m.free / 1024.0 ** 3)
            return max(libre) if libre else None
        finally:
            nv.nvmlShutdown()
    except Exception:
        return None


def ia_grande():
    """(1.9.28) ¿Se puede cargar la IA grande (Gemma 4)? -> (bool, motivo). TRAILER_IA_GRANDE=1|0 lo fuerza."""
    f = os.environ.get("TRAILER_IA_GRANDE", "").strip()
    if f in ("0", "1"):
        return f == "1", "forzado"
    if liviano():
        return False, "equipo liviano"
    if os.name != "nt":
        return True, "Mac"
    v = vram_gb()
    if v < GRANDE_MIN_GB:
        return False, "tarjeta de %.0f GB (pide %.0f)" % (v, GRANDE_MIN_GB)
    libre = vram_libre_gb()
    if libre is not None and libre < GRANDE_LIBRE_GB:
        return False, "solo %.1f GB de video libres (DaVinci u otro programa la usa)" % libre
    return True, "%.0f GB de video" % v


def perfil():
    if _hecho["perfil"]:
        return _hecho["perfil"]
    p = os.environ.get("TRAILER_PERFIL", "").strip().lower()
    if p not in ("liviano", "normal"):
        try:
            import motor
            p = str(motor.leer_estado().get("perfil_rendimiento") or "").lower()
        except Exception:
            p = ""
    if p not in ("liviano", "normal"):
        try:
            import equipo
            ram = float(equipo.datos().get("ram_gb") or 0)
        except Exception:
            ram = 0.0
        if os.name != "nt":
            # (30-nov, revision) en Mac equipo.py no ve tarjetas (vram 0) y todo Mac salia «liviano». Apple Silicon
            # comparte la memoria con el video: manda la RAM
            p = "liviano" if (ram and ram < RAM_MIN_MAC_GB) else "normal"
        else:
            v = vram_gb()
            p = "liviano" if (v < VRAM_MIN_GB or (ram and ram < RAM_MIN_GB)) else "normal"
    _hecho["perfil"] = p
    return p


def liviano():
    return perfil() == "liviano"


def liviano_ya():
    """Para el hilo de la ventana: True/False solo si el perfil YA se calculo (no lee el equipo ni el disco)."""
    return _hecho["perfil"] == "liviano"


ANIM_FPS_LIVIANO = 12      # (30-nov, MEDIDO con 4 nucleos: el astrolabio a 24 c/s + el cielo a 30 = 39-49 % en reposo)
CIELO_FPS_LIVIANO = 15


def aplicar(log=None):
    """En el modo liviano: sin Gemma (no cabe), la mitad de cuadros por toma, menos
    preguntas y archivos a la vez, y nucleos libres para que la PC se pueda seguir usando. Una vez por proceso."""
    if _hecho["aplicado"] or not liviano():
        return False
    _hecho["aplicado"] = True
    nucleos = nucleos_usables()
    hilos = max(1, nucleos // 4)
    v = vram_gb()
    cambios = []
    try:
        import vision_ia
        # Gemma 4 entera (~9 GB) no cabe y en 4 bits pide bitsandbytes (bajarlo por internet en segundo plano tambien
        # alarma a los antivirus): en el liviano NO se carga; mira un modelo chico de Ollama si lo hay, y si no, el
        # analisis sigue con las IA chicas (caras, CLIP, emocion) y las medidas
        vision_ia._gemma["no"] = True
        cambios.append("sin Gemma (pide ~9 GB de video)")
        vision_ia.INSTANTES_CADA_S = max(vision_ia.INSTANTES_CADA_S, 6.0)
        vision_ia.PARALELO = min(vision_ia.PARALELO, 2)
        vision_ia.TOMAS_A_LA_VEZ = vision_ia.PARALELO * 2
        cambios.append("un cuadro cada 6 s")
    except Exception:
        pass
    try:
        import caras
        caras.HILOS = min(caras.HILOS, hilos)
    except Exception:
        pass
    try:
        import ia_tomas
        ia_tomas.HILOS = 1
        ia_tomas.PASO = max(ia_tomas.PASO, 4.0)
        ia_tomas.MAX_CUADROS = min(ia_tomas.MAX_CUADROS, 120)
        ia_tomas.LOTE = 8                         # menos memoria de video por pedido
        ia_tomas.CLIP_CPU = v < CLIP_GPU_MIN_GB
        if ia_tomas.CLIP_CPU:                     # (30-nov, MEDIDO sin NVIDIA y 4 nucleos: 280 s vs 98 s con tarjeta)
            ia_tomas.PASO = max(ia_tomas.PASO, 8.0)          # CLIP en el procesador: menos cuadros por toma
            ia_tomas.MAX_CUADROS = min(ia_tomas.MAX_CUADROS, 60)
            cambios.append("IA de las tomas en el procesador (un cuadro cada 8 s)")
    except Exception:
        pass
    # (30-nov, la persona: «modelos más optimizados para tarjetas gráficas de menos de 5 GB») lo que queda en la tarjeta
    # en el liviano: CLIP ViT-L/14 en float16 (~1,3 GB; no se cambia por uno chico: las huellas de las plantillas son de
    # ese modelo) y Whisper turbo en int8_float16 (~1 GB en vez de ~2). Con menos de 3,5 GB, Whisper en el procesador;
    # con menos de 2,5 GB, tambien CLIP. Sin NVIDIA todo va al procesador solo
    try:
        import voz_local
        voz_local.GPU_TIPO = "int8_float16"
        voz_local.SOLO_CPU = v < WHISPER_GPU_MIN_GB
        cambios.append("voz %s" % ("en el procesador" if voz_local.SOLO_CPU else "en 8 bits (la mitad de memoria)"))
    except Exception:
        pass
    try:
        import analizar_material
        analizar_material.VIDEOS_A_LA_VEZ = 2
        analizar_material.MIRADAS_MP_MAX = 150      # (1-dic) ojos cerrados: solo las candidatas, como antes
    except Exception:
        pass
    # (30-nov, MEDIDO en esta PC con 6 GB de video libres) el liviano analizaba en 2 min 17 s pero con el procesador al
    # 100 % durante 85 s (6 videos a la vez, cada ffmpeg con todos los nucleos, todo en prioridad NORMAL) y un congelon
    # de 1,5 s del escritorio. Ahora: 2 videos a la vez, las librerias con pocos hilos, y los procesos hijos y los hilos
    # de trabajo POR DEBAJO de lo normal: el mouse, el teclado y la ventana siempre pasan primero
    os.environ["OMP_NUM_THREADS"] = str(hilos)
    # (3-dic, la persona: «mejora el rendimiento de los modelos… para computadoras de bajos recursos») la IA que corre
    # en el PROCESADOR (CLIP sin tarjeta, Whisper en int8) con la MITAD de los nucleos, no ¼: MEDIDO CLIP L/14 en esta
    # PC 2 hilos 2,16 s por cuadro, 4 hilos 1,03 (8: 0,96). Esos procesos van por debajo de lo normal (_hijos_abajo):
    # el mouse y el teclado siguen primero. motor_clip.py y motor_whisper.py leen TRAILER_HILOS_IA
    os.environ["TRAILER_HILOS_IA"] = str(hilos_ia(nucleos))
    os.environ.setdefault("OPENBLAS_NUM_THREADS", str(hilos))
    os.environ.setdefault("MKL_NUM_THREADS", str(hilos))
    try:
        import cv2
        cv2.setNumThreads(hilos)
    except Exception:
        pass
    _hijos_abajo()
    _hilos_abajo()
    cambios.append("%d núcleo%s para el análisis (%d para la IA en el procesador), 2 videos a la vez y todo por debajo "
                   "de lo normal" % (hilos, "" if hilos == 1 else "s", hilos_ia(nucleos)))
    if log:
        log("Equipo liviano (video %.0f GB, %d núcleos): modo liviano para no trabar la PC: %s." % (v, nucleos, ", ".join(cambios)))
    return True


def hilos_ia(nucleos=None):
    """Hilos para la IA que corre en el procesador en el modo liviano: la mitad de los nucleos (minimo 2, tope 8: con
    mas no gana, MEDIDO 4 -> 8 hilos solo 7 %)."""
    return max(2, min(8, (nucleos or nucleos_usables()) // 2))


def nucleos_usables():
    """Los nucleos que este proceso puede usar (en Windows, segun su afinidad; os.cpu_count los cuenta todos)."""
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32")
            k.GetCurrentProcess.restype = ctypes.c_void_p
            proc, sis = ctypes.c_size_t(), ctypes.c_size_t()
            if k.GetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(proc), ctypes.byref(sis)):
                n = bin(proc.value).count("1")
                if n:
                    return n
        except Exception:
            pass
    return getattr(os, "process_cpu_count", os.cpu_count)() or 4


BAJO_NORMAL = 0x4000
_CLASES = 0x40 | 0x4000 | 0x20 | 0x8000 | 0x80 | 0x100       # IDLE, BELOW, NORMAL, ABOVE, HIGH, REALTIME


# Lo que SI se baja: los procesos pesados del programa (por el nombre del ejecutable) y el proceso aparte del armado o
# del analisis (--trabajo). NUNCA DaVinci, el instalador de una actualizacion ni el programa reabierto (30-nov, revision:
# el instalador nacia por debajo de lo normal y el programa que reabre lo heredaba toda la sesion, con su DaVinci).
PESADOS = ("ffmpeg", "ffprobe", "python", "pythonw", "python3", "ollama", "llama-server", "earshot")


def _es_pesado(args):
    if isinstance(args, (str, bytes)):
        texto = args.decode("utf-8", "replace") if isinstance(args, bytes) else args
        lista = texto.strip().split('"')[1:2] if texto.strip().startswith('"') else texto.split()[:1]
        lista = lista + texto.split()
    else:
        lista = [str(x) for x in (args or [])]
    if not lista:
        return False
    prog = os.path.splitext(os.path.basename(lista[0].strip().strip('"')))[0].lower()
    return prog in PESADOS or "--trabajo" in lista


def _hijos_abajo():
    """Los procesos pesados que lance el programa (ffmpeg, la IA, el armado aparte) nacen POR DEBAJO de lo normal, aunque
    pidan otra prioridad: rutas.SIN_VENTANA trae «por encima de lo normal» (23-nov) y antes este parche lo respetaba, asi
    que casi nada bajaba (30-nov, revision). Un solo lugar: subprocess.Popen (run y check_output pasan por el)."""
    if os.name != "nt":
        return
    import subprocess
    if getattr(subprocess.Popen, "_liviano", False):
        return
    original = subprocess.Popen.__init__

    def init(self, args, *a, **k):
        try:
            if len(a) < 13 and _es_pesado(args):
                fl = k.get("creationflags") or 0
                k["creationflags"] = (fl & ~_CLASES) | BAJO_NORMAL
        except Exception:
            pass
        original(self, args, *a, **k)

    subprocess.Popen.__init__ = init
    subprocess.Popen._liviano = True


def bajar_hilo():
    """El hilo que llama, por debajo de lo normal (Windows). Los hilos nuevos nacen normales: por eso los grupos de
    hilos se bajan al nacer (_hilos_abajo)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentThread.restype = ctypes.c_void_p
        k.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
        k.SetThreadPriority(k.GetCurrentThread(), -1)        # THREAD_PRIORITY_BELOW_NORMAL
    except Exception:
        pass


def _hilos_abajo():
    """Los hilos de los ThreadPoolExecutor (analisis, IA, caras) nacen por debajo de lo normal: el hilo de la ventana
    (normal) les gana siempre y la ventana no se traba aunque el analisis corra en el mismo proceso."""
    import concurrent.futures.thread as cft
    if getattr(cft.ThreadPoolExecutor, "_liviano", False):
        return
    original = cft.ThreadPoolExecutor.__init__

    def init(self, max_workers=None, thread_name_prefix="", initializer=None, initargs=()):
        def ini(*args):
            bajar_hilo()
            if initializer:
                initializer(*args)
        original(self, max_workers, thread_name_prefix, ini, initargs)

    cft.ThreadPoolExecutor.__init__ = init
    cft.ThreadPoolExecutor._liviano = True


# ------------------------------------------------------------------------------- ONNX CON LA TARJETA (DirectML)
# (4-dic, la persona: «sigue puliendo», tras «optimizaciones para computadoras de bajo recursos») los modelos ONNX del
# programa (caras YuNet/SFace/ArcFace, emocion, recorte RVM, cortes TransNetV2...) iban SOLO en el procesador. Con
# onnxruntime-directml usan la tarjeta que haya (NVIDIA, AMD o Intel). MEDIDO en la PC de la persona (i5-12400, RTX
# 5070 Ti): YuNet 408 -> 1232 por s, SFace 241 -> 1682, emocion 281 -> 408, RVM 47 -> 140 cuadros por s; y el
# procesador queda libre para ffmpeg. DirectML NO admite dos run() a la vez en el proceso, ni en la misma sesion ni en
# dos distintas (MEDIDO: access violation): van todas en una fila (_FILA_DML). TRAILER_DML=0 lo apaga.
_onnx = {"provs": None}


def proveedores_onnx():
    """["DmlExecutionProvider", "CPUExecutionProvider"] si hay DirectML (Windows), si no solo el procesador."""
    if _onnx["provs"] is None:
        p = ["CPUExecutionProvider"]
        if os.name == "nt" and os.environ.get("TRAILER_DML") != "0":
            try:
                import onnxruntime as ort
                if "DmlExecutionProvider" in ort.get_available_providers():
                    p.insert(0, "DmlExecutionProvider")
            except Exception:
                pass
        _onnx["provs"] = p
    return _onnx["provs"]


import threading
_FILA_DML = threading.Lock()


class _EnFila:
    """Una sesion de DirectML que corre de a un run() por vez EN TODO EL PROCESO (lo demas pasa tal cual a la sesion).
    (4-dic, MEDIDO) no basta un candado por sesion: YuNet y SFace a la vez en dos hilos tambien dan access violation."""

    def __init__(self, s):
        self._s = s

    def run(self, *a, **k):
        with _FILA_DML:
            return self._s.run(*a, **k)

    def __getattr__(self, nombre):
        return getattr(self._s, nombre)


def _tiempo_run(s, n=4):
    """Segundos por run() con una entrada de ceros (None si las formas no son fijas o no es float)."""
    import time
    import numpy as np
    ent = {}
    for i in s.get_inputs():
        if i.type != "tensor(float)" or not all(isinstance(d, int) and d > 0 for d in i.shape):
            return None
        ent[i.name] = np.zeros(i.shape, np.float32)
    s.run(None, ent)
    t = time.perf_counter()
    for _ in range(n):
        s.run(None, ent)
    return (time.perf_counter() - t) / n


def sesion_onnx(ruta, hilos=1, paralelo=1):
    """Una sesion de onnxruntime con DirectML si la hay y rinde (si no, en el procesador). paralelo: cuantos hilos la
    usarian a la vez en el procesador (las caras, 8): con formas fijas se mide una vez y DirectML se queda solo si da al
    menos 0,8 veces lo que darian esos hilos (una tarjeta integrada muy chica puede ir peor)."""
    import onnxruntime as ort

    def nueva(provs):
        op = ort.SessionOptions()
        op.log_severity_level = 3
        if hilos:
            op.intra_op_num_threads = hilos
        if provs[0] == "DmlExecutionProvider":
            op.enable_mem_pattern = False                  # DirectML lo pide
            op.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        return ort.InferenceSession(ruta, op, providers=provs)
    provs = proveedores_onnx()
    if provs[0] != "DmlExecutionProvider":
        return nueva(["CPUExecutionProvider"])
    try:
        with _FILA_DML:                                    # crearla y medirla tambien de a una
            s = nueva(provs)
            t_dml = _tiempo_run(s)
    except Exception:
        return nueva(["CPUExecutionProvider"])
    if t_dml is not None:
        try:
            c = nueva(["CPUExecutionProvider"])
            t_cpu = _tiempo_run(c)
            if t_cpu and 1.0 / t_dml < 0.8 * max(1, paralelo) / t_cpu:
                return c
        except Exception:
            pass
    return _EnFila(s)


def proveedor(s):
    """«DirectML» o «procesador» (para el registro)."""
    try:
        return "DirectML" if s.get_providers()[0] == "DmlExecutionProvider" else "procesador"
    except Exception:
        return "procesador"

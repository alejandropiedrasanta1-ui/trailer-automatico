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
VRAM_AHORRO_GB = 8.0       # (6-dic) menos: el motor de CLIP suelta lo que no usa entre pedidos
VRAM_LOTE_CHICO_GB = 5.0   # (6-dic) menos (tarjetas de 4 GB): además Florence-2 de a 4 fotos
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


# (25-dic) El motor de PyTorch (cu132, desde el 4-dic) y el de llama.cpp van con CUDA 13, que ya no trae núcleos para las NVIDIA de antes
# de las GTX 16 y RTX 20: comprobado en sus .dll, el más viejo es sm_75. A las GTX 9xx y 10xx (y las MX150-MX350) el programa las mandaba a la
# tarjeta y la primera cuenta fallaba. Todo lo demás de esas tarjetas vale: NVENC, leer video, DirectML, DaVinci y Whisper (ctranslate2 sí
# trae los suyos, desde sm_53). Por eso son dos preguntas: cuánta memoria hay (vram_gb) y si ESE CUDA la conoce (cuda_sirve)
CUDA_DESDE = 7.5
_generacion = {"leida": False, "es": None}


def _generaciones_nvml():
    """[6.1, 8.6…] de las NVIDIA que hay, por NVML (la trae el controlador; no abre procesos); [] si no contesta."""
    try:
        import ctypes
        nv = ctypes.WinDLL(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"))
        if nv.nvmlInit_v2() != 0:
            return []
        try:
            n, out = ctypes.c_uint(0), []
            if nv.nvmlDeviceGetCount_v2(ctypes.byref(n)) != 0:
                return []
            for i in range(n.value):
                h, a, b = ctypes.c_void_p(), ctypes.c_int(0), ctypes.c_int(0)
                if nv.nvmlDeviceGetHandleByIndex_v2(i, ctypes.byref(h)) == 0 and \
                        nv.nvmlDeviceGetCudaComputeCapability(h, ctypes.byref(a), ctypes.byref(b)) == 0 and a.value > 0:
                    out.append(a.value + b.value / 10.0)
            return out
        finally:
            nv.nvmlShutdown()
    except Exception:
        return []


def generacion():
    """La de la NVIDIA más nueva del equipo (GTX 1080 = 6.1, RTX 2060 = 7.5, RTX 5070 = 12.0) o None si NVML no contesta. Se pregunta una vez
    por proceso. TRAILER_CUDA_GEN la finge («6.1»; «muda» = NVML no contesta: todo como antes de mirarla)."""
    f = os.environ.get("TRAILER_CUDA_GEN", "").strip()
    if f:
        try:
            return float(f)
        except ValueError:
            return None
    if not _generacion["leida"]:
        _generacion["es"] = max(_generaciones_nvml(), default=None) if os.name == "nt" else None
        _generacion["leida"] = True
    return _generacion["es"]


def cuda_sirve():
    """¿Hay una NVIDIA y la conoce el CUDA de PyTorch y de llama.cpp? Solo para lo que corre con ellos. Si NVML no contesta, basta con que la
    haya, como siempre."""
    g = generacion() if vram_gb() > 0 else 0.0
    return g is None or g >= CUDA_DESDE


def cuda_vieja():
    """¿Hay una NVIDIA, pero de las que ese CUDA ya no conoce? (sin NVIDIA o en Mac, False: ahí ya decide lo de siempre)"""
    return vram_gb() > 0 and not cuda_sirve()


def vram_cuda_gb():
    """vram_gb() para decidir algo que corre con PyTorch o llama.cpp en la tarjeta: 0 si no la conocen."""
    return vram_gb() if cuda_sirve() else 0.0


# (1.9.28, la persona: «que aprovechen la máquina al máximo con IAs pequeñas, no una grande que solo ocupe espacio y
# rendimiento») las IAs chicas (vista ligera = CLIP + YuNet, caras, emocion, Whisper) van siempre; la grande (Gemma 4,
# ~9 GB de video) SOLO con tarjeta de GRANDE_MIN_GB o mas y GRANDE_LIBRE_GB libres al empezar (con DaVinci abierto la
# tarjeta suele estar llena y Gemma se desbordaba a la RAM: 5-10 veces mas lenta y la PC trabada).
GRANDE_MIN_GB = 12.0
GRANDE_LIBRE_GB = 10.0
GRANDE_LIBRE_8BITS_GB = 9.2     # (22-dic, 2557) por llama.cpp con su memoria de trabajo en 8 bits: el motor ocupa 8,4
# (6-dic, la persona: «optimiza los modelos para que sean más pequeños y no gasten tanto») Gemma 4 E2B, la CHICA, en
# las tarjetas de menos de GEMMA_CHICA_HASTA_GB: MEDIDO en la RTX 5070 Ti de 16 GB (boda 14-nov, 482 archivos desde
# cero) el análisis baja de 900 a 644 s y Gemma de ~10,7 a 7,8 GB de video: la tarjeta pasaba el 88 % del rato sobre
# 12 GB (pico 15,8: la PC trabada) y con la chica el 2 % (pico 13,0, mediana 9,8). Lo que pierde: ve menos sonrisas y
# momentos clave cuadro a cuadro (CLIP los busca igual) y nunca dice «estorbo»; el plan de 1 y 3 min, mirado en hoja de
# contacto, sale igual de bien. Con la chica alcanza con GRANDE_LIBRE_CHICA_GB libres.
# (6-dic, tarde, la persona tras ver el armado de prueba: «quédate con la grande, pero dame resultados buenos») de
# fábrica NINGÚN equipo usa la chica (0 = apagada): sigue la E4B. La chica queda para probar (TRAILER_GEMMA_CHICA=1) o
# si es la única Gemma que hay en el equipo.
GEMMA_CHICA_HASTA_GB = 0.0
GRANDE_LIBRE_CHICA_GB = 8.0
# (25-dic, mejora 3065) LA MEDIANA: Gemma 4 E4B en GGUF (QAT de 4 bits, 5,2 GB en disco), con el mismo motor y las mismas preguntas que
# la grande, SOLO en las tarjetas donde la grande no cabe nunca; donde cabe, manda la grande
MEDIANA = "gemma_e4b_qat"                        # DATOS/ia/gguf/<esta>
MEDIANA_MIN_GB, MEDIANA_LIBRE_GB = 9.5, 7.0      # la tarjeta más chica en la que entra y lo que pide libre al empezar
MEDIANA_RAM_GB = 15.0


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


def gemma_chica():
    """¿La IA que ve las tomas de este equipo es la CHICA (Gemma 4 E2B)? Windows con NVIDIA de menos de
    GEMMA_CHICA_HASTA_GB. TRAILER_GEMMA_CHICA=1|0 lo fuerza. (La que se usa de verdad: ia_propia.gemma_elegida.)"""
    # (8-dic, la persona: «elimina las IA pequeñas para garantizar que no las use», «solo usa los modelos grandes»)
    # NUNCA: ni forzada con TRAILER_GEMMA_CHICA=1, ni por ser la única; tampoco se baja (ia_propia.plan)
    return False


def tarjeta_de_grande():
    """(25-dic, mejora 3066) ¿La tarjeta de este equipo puede con la IA grande, esté libre AHORA o no? Con 10 u 11 GB, nunca: aunque sus
    archivos estén en el disco, ahí no va a mirar ella."""
    f = os.environ.get("TRAILER_IA_GRANDE", "").strip()
    if f in ("0", "1"):
        return f == "1"
    try:
        import mejoras
        return os.name != "nt" or not mejoras.activa(3066) or vram_cuda_gb() >= GRANDE_MIN_GB
    except Exception:
        return True


def ia_mediana():
    """(mejora 3065) ¿A este equipo le toca la mediana? Windows con NVIDIA de MEDIANA_MIN_GB o más y menos de GRANDE_MIN_GB, y
    bajada. Es del equipo, no del momento (lo libre lo mira ia_grande)."""
    if os.name != "nt" or os.environ.get("TRAILER_GGUF_CARPETA"):
        return False
    try:
        import mejoras
        import rutas
        if not mejoras.activa(3065) or not MEDIANA_MIN_GB <= vram_cuda_gb() < GRANDE_MIN_GB:
            return False
        import equipo
        ram = float(equipo.datos().get("ram_gb") or 0)
        return not 0 < ram < MEDIANA_RAM_GB and any(
            x.lower().endswith(".gguf") for x in os.listdir(os.path.join(rutas.DATOS, "ia", "gguf", MEDIANA)))
    except Exception:
        return False


def _grande_en_8bits():
    """(2557) ¿La IA grande irá por llama.cpp (GGUF) con la memoria de trabajo en 8 bits? (servidor_llama.MEMORIA)"""
    import sys
    vi = sys.modules.get("vision_ia")
    if vi is None or not vi.gemma_gguf():
        return False
    import mejoras
    return mejoras.activa(2557) and os.environ.get("TRAILER_LLAMA_MEMORIA", "q8_0") == "q8_0"


def ia_grande():
    """(1.9.28) ¿Se puede cargar la IA grande (Gemma 4)? -> (bool, motivo). TRAILER_IA_GRANDE=1|0 lo fuerza."""
    f = os.environ.get("TRAILER_IA_GRANDE", "").strip()
    if f in ("0", "1"):
        return f == "1", "forzado"
    mediana = ia_mediana()
    if liviano() and not mediana:
        return False, "equipo liviano"
    if os.name != "nt":
        return True, "Mac"
    if cuda_vieja():
        return False, "la tarjeta es anterior a las GTX 16 y RTX 20"
    v = vram_gb()
    if v < GRANDE_MIN_GB and not mediana:
        return False, "tarjeta de %.0f GB (pide %.0f)" % (v, GRANDE_MIN_GB)
    libre, pide = vram_libre_gb(), GRANDE_LIBRE_GB
    try:
        import ia_propia
        if mediana:
            pide = MEDIANA_LIBRE_GB
        elif ia_propia.gemma_elegida()[0] == "gemma_chica":
            pide = GRANDE_LIBRE_CHICA_GB
        elif _grande_en_8bits():
            pide = GRANDE_LIBRE_8BITS_GB
    except Exception:
        pass
    if libre is not None and libre < pide:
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
        # (5-dic, mejora 15) laptop desenchufada: liviano en este trabajo (cada armado/análisis es un proceso nuevo, así
        # que al enchufarla el siguiente vuelve a normal). Solo si nadie eligió el perfil a mano
        if p == "normal" and con_bateria():
            p = "liviano"
            _hecho["bateria"] = True
    _hecho["perfil"] = p
    return p


def liviano():
    return perfil() == "liviano"


def liviano_ya():
    """Para el hilo de la ventana: True/False solo si el perfil YA se calculo (no lee el equipo ni el disco)."""
    return _hecho["perfil"] == "liviano"


ANIM_FPS_LIVIANO = 12      # (30-nov, MEDIDO con 4 nucleos: el astrolabio a 24 c/s + el cielo a 30 = 39-49 % en reposo)
CIELO_FPS_LIVIANO = 15


def _clip_sin_cuda():
    """CLIP sin CUDA: por DirectML o en el procesador (motor_clip, con ONNX Runtime), y por eso con menos cuadros por toma."""
    import ia_tomas
    ia_tomas.CLIP_CPU = True
    ia_tomas.PASO = max(ia_tomas.PASO, 8.0)
    ia_tomas.MAX_CUADROS = min(ia_tomas.MAX_CUADROS, 60)


def aplicar(log=None):
    """En el modo liviano: sin Gemma (no cabe), la mitad de cuadros por toma, menos
    preguntas y archivos a la vez, y nucleos libres para que la PC se pueda seguir usando. Una vez por proceso."""
    if not _hecho["aplicado"] and not liviano() and cuda_vieja():
        _hecho["aplicado"] = True                    # (25-dic) equipo grande con una GTX 10xx: solo la IA de las tomas cambia de sitio
        try:
            _clip_sin_cuda()
        except Exception:
            pass
        if log:
            log("La tarjeta es anterior a las GTX 16 y RTX 20: la IA de las tomas va sin CUDA; lo demás, como siempre.")
        return False
    if _hecho["aplicado"] or not liviano():
        return False
    _hecho["aplicado"] = True
    nucleos = nucleos_usables()
    hilos = max(1, nucleos // 4)
    v = vram_gb()
    cambios = ["la tarjeta es anterior a las GTX 16 y RTX 20, así que la IA va sin CUDA"] if cuda_vieja() else []
    try:
        import vision_ia
        # Gemma 4 entera (~9 GB) no cabe y en 4 bits pide bitsandbytes (bajarlo por internet en segundo plano tambien
        # alarma a los antivirus): en el liviano NO se carga; mira un modelo chico de Ollama si lo hay, y si no, el
        # analisis sigue con las IA chicas (caras, CLIP, emocion) y las medidas
        if not ia_mediana():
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
        ia_tomas.CLIP_CPU = vram_cuda_gb() < CLIP_GPU_MIN_GB
        if ia_tomas.CLIP_CPU:                     # (30-nov, MEDIDO sin NVIDIA y 4 nucleos: 280 s vs 98 s con tarjeta)
            _clip_sin_cuda()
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
    # (6-dic, MEDIDO simulando una laptop de 8 hilos y 6 GB: el motor de CLIP llegaba a 4,1 GB de video en el «detalle»)
    # con menos de 8 GB de video el motor suelta lo que no usa (motor_clip, TRAILER_VRAM_AHORRO); con menos de 5 GB
    # Florence-2 mira además 4 fotos por pedido en vez de 8. MEDIDO las dos cosas juntas: 4,1 -> 3,2 GB de pico en el
    # motor (la tarjeta entera 5,1 -> 4,2) y 43 s más en un análisis de 6 min (Florence 49 -> 85 s con el lote de 4)
    if 0 < v < VRAM_AHORRO_GB:
        os.environ["TRAILER_VRAM_AHORRO"] = "1"
        cambios.append("la IA chica suelta la memoria de video que no usa")
        if v < VRAM_LOTE_CHICO_GB:
            try:
                import florence
                florence.LOTE = min(florence.LOTE, 4)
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
        if _hecho.get("bateria"):
            log("La laptop va con batería: modo liviano en este trabajo (al enchufarla, el siguiente va con todo).")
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
                n = proc.value.bit_count()
                if n:
                    return n
        except Exception:
            pass
    return getattr(os, "process_cpu_count", os.cpu_count)() or 4


_NUCLEOS = {}


def nucleos():
    """(4-dic, la persona cambio el i5-12400 —6 nucleos iguales, 12 hilos— por un i7-14700F —8 de RENDIMIENTO con 2
    hilos y 12 de EFICIENCIA de 1, 28 hilos—: «deberia ser mas rapido todo») -> (rapidos, eficientes, hilos usables).
    Los topes de lo que corre a la vez estaban medidos en el i5 y no crecian. Sin procesador hibrido (o sin poder
    leerlo) todos cuentan como rapidos; sin dato, la mitad de los hilos (como contaba antes)."""
    if "v" in _NUCLEOS:
        return _NUCLEOS["v"]
    hilos = nucleos_usables()
    r = e = 0
    try:
        if os.name == "nt":
            r, e = _nucleos_windows()
        elif __import__("sys").platform == "darwin":
            r, e = _nucleos_mac()
    except Exception:
        r = e = 0
    if r <= 0:
        r, e = max(1, hilos // 2), 0
    _NUCLEOS["v"] = (r, e, hilos)
    return _NUCLEOS["v"]


def fuerza():
    """Nucleos de rendimiento EQUIVALENTES: los rapidos + la mitad de los eficientes (un nucleo E rinde ~la mitad de
    uno P con sus 2 hilos), nunca mas que los hilos usables. i5-12400 = 6, i7-13650HX = 10, i7-14700F = 14."""
    r, e, hilos = nucleos()
    return max(1.0, min(float(hilos), r + e / 2.0))


def a_la_vez(minimo, tope, parte=1.0):
    """Cuantos trabajos de procesador a la vez: fuerza() x parte, entre minimo y tope. Con los minimos de cada sitio el
    i5-12400 sigue como estaba medido; un procesador grande usa sus nucleos (MEDIDO en el i7-14700F, boda 14-nov: 240
    fotos 3,8 s con 4 a la vez y 1,4 con 14-16; caras 3,1-3,7 s con 8 y 2,4 con 14; ruido de 12 videos 4,5 s con 4 y 3,5
    con 8). En el modo liviano (si ya se sabe), el minimo: lo de siempre, para no trabar la PC."""
    if _hecho.get("perfil") == "liviano":
        return int(minimo)
    # (5-dic, mejora 16) con poca RAM libre, el mínimo: más a la vez solo haría que Windows use el disco como memoria
    libre = ram_libre_gb()
    if libre is not None and libre < RAM_APRETADA_GB:
        return int(minimo)
    return int(max(minimo, min(tope, fuerza() * parte)))


def _nucleos_windows():
    """(rapidos, eficientes) por la clase de eficiencia de cada nucleo (GetLogicalProcessorInformationEx; en un Intel
    hibrido los P tienen la clase mas alta). Una sola clase = procesador no hibrido: todos rapidos."""
    import ctypes
    import struct
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetLogicalProcessorInformationEx.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    k.GetLogicalProcessorInformationEx.restype = wintypes.BOOL
    largo = wintypes.DWORD(0)
    k.GetLogicalProcessorInformationEx(0, None, ctypes.byref(largo))     # RelationProcessorCore: cuanto ocupa
    if not largo.value:
        return 0, 0
    buf = ctypes.create_string_buffer(largo.value)
    if not k.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(largo)):
        return 0, 0
    datos, i, clases = buf.raw[:largo.value], 0, {}
    while i + 10 <= len(datos):
        rel, tam = struct.unpack_from("<II", datos, i)
        if tam <= 0:
            break
        if rel == 0:                                    # PROCESSOR_RELATIONSHIP: Flags (byte 8), EfficiencyClass (9)
            clases[datos[i + 9]] = clases.get(datos[i + 9], 0) + 1
        i += tam
    if not clases:
        return 0, 0
    alta = max(clases)
    return clases[alta], sum(n for c, n in clases.items() if c != alta)


def _nucleos_mac():
    """(rapidos, eficientes) de un Apple Silicon (hw.perflevel0 = rendimiento, hw.perflevel1 = eficiencia)."""
    import equipo
    r = equipo._sysctl("hw.perflevel0.physicalcpu", "int") or equipo._sysctl("hw.physicalcpu", "int") or 0
    e = equipo._sysctl("hw.perflevel1.physicalcpu", "int") or 0
    return int(r), int(e)


BAJO_NORMAL = 0x4000
_CLASES = 0x40 | 0x4000 | 0x20 | 0x8000 | 0x80 | 0x100       # IDLE, BELOW, NORMAL, ABOVE, HIGH, REALTIME

# (1.9.96, la persona: «va muy trabado… optimiza los modelos y el rendimiento»; MEDIDO en el preanálisis de 143 tomas:
# la ventana 0,4 % de procesador, pero la TARJETA DE VIDEO al 97 % y 14,6 de 16 GB con Gemma E4B revisando cuadros) la
# ventana se dibuja con la misma tarjeta (QML) y esperaba su turno detrás de la IA. Prioridad en la tarjeta (la de
# Windows, por proceso; cada uno solo puede fijar la SUYA: probado, la de otro da «acceso denegado»): la ventana ALTA,
# servidor_gemma y motor_clip BAJA (lo hacen ellos al arrancar). TRAILER_GPU_PRIORIDAD=0 lo apaga.
GPU_BAJA, GPU_NORMAL, GPU_ALTA = 1, 2, 4                     # D3DKMT_SCHEDULINGPRIORITYCLASS (5 = tiempo real: nunca)


def gpu_prioridad(clase, log=None):
    """La prioridad de ESTE proceso en la tarjeta de video. True si quedó."""
    if os.name != "nt" or os.environ.get("TRAILER_GPU_PRIORIDAD") == "0":
        return False
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        f = ctypes.WinDLL("gdi32").D3DKMTSetProcessSchedulingPriorityClass
        f.argtypes = [ctypes.c_void_p, ctypes.c_int]
        f.restype = ctypes.c_long
        ok = f(k.GetCurrentProcess(), int(clase)) == 0
    except Exception:
        ok = False
    if log and ok:
        log("Prioridad en la tarjeta de video: %s." % {GPU_BAJA: "baja", GPU_NORMAL: "normal", GPU_ALTA: "alta"}.get(
            clase, clase))
    return ok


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


# ------------------------------------------------------------------------------- TOPE DE PROCESADOR
# (7-dic, la persona: «no me gusta que ponga al 100 el cpu y que consuma demasiados recursos… que vaya al 85 o 90 pero
# que no vaya tan al tope y se siente trabado el programa») El trabajo aparte (armado, análisis, plantillas al día, «Qué
# entra») entra en un «job» de Windows con TOPE DURO de procesador: él y todo lo que lance (ffmpeg, la IA: lo heredan)
# no pasan de TOPE_CPU % del procesador entero ENTRE TODOS; Windows deja el resto libre siempre. La ventana NO entra (va
# aparte, en alta: un tope duro también la pararía a ella). DaVinci se abre fuera del job (rutas.abrir_resolve).
TOPE_CPU = 85
_tope = {"job": None, "pc": 0}


def tope_por_ciento():
    """El % del tope (TRAILER_CPU_TOPE: 0 lo apaga; si no, TOPE_CPU)."""
    try:
        pc = int(os.environ.get("TRAILER_CPU_TOPE", TOPE_CPU))
    except ValueError:
        pc = TOPE_CPU
    return pc if 0 < pc < 100 else 0


def tope_cpu(log=None):
    """Este proceso (y lo que lance desde ahora) con tope duro de procesador. Devuelve el % puesto o 0 (Mac, apagado o
    Windows sin cómo)."""
    if os.name != "nt" or _tope["job"] is not None:
        return _tope["pc"]
    pc = tope_por_ciento()
    if not pc:
        return 0
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        k.SetInformationJobObject.restype = wintypes.BOOL
        k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.restype = wintypes.BOOL
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]

        class Basica(ctypes.Structure):          # JOBOBJECT_BASIC_LIMIT_INFORMATION
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class Extendida(ctypes.Structure):       # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
            _fields_ = [("Basic", Basica), ("Io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        class Tasa(ctypes.Structure):            # JOBOBJECT_CPU_RATE_CONTROL_INFORMATION
            _fields_ = [("ControlFlags", wintypes.DWORD), ("CpuRate", wintypes.DWORD)]

        job = k.CreateJobObjectW(None, None)
        if not job:
            return 0
        ext = Extendida()
        ext.Basic.LimitFlags = 0x00000800        # JOB_OBJECT_LIMIT_BREAKAWAY_OK: DaVinci puede abrirse fuera
        k.SetInformationJobObject(job, 9, ctypes.byref(ext), ctypes.sizeof(ext))
        tasa = Tasa(0x1 | 0x4, pc * 100)          # ENABLE | HARD_CAP; CpuRate en centésimas de %
        if not (k.SetInformationJobObject(job, 15, ctypes.byref(tasa), ctypes.sizeof(tasa))
                and k.AssignProcessToJobObject(job, k.GetCurrentProcess())):
            err = ctypes.get_last_error()
            k.CloseHandle(job)
            if log:
                log("Tope de procesador: Windows no lo dejó poner (error %d)." % err)
            return 0
        _tope["job"], _tope["pc"] = job, pc      # abierto mientras viva el proceso
        if log:
            log("Tope de procesador: este trabajo y lo que abre (ffmpeg, la IA) hasta el %d %% del procesador; la "
                "ventana y Windows siempre con lugar." % pc)
        return pc
    except Exception as ex:
        if log:
            log("Tope de procesador: no se pudo (%s)." % ex)
        return 0


# ------------------------------------------------------------------------------- ONNX CON LA TARJETA (DirectML)
# (4-dic, la persona: «sigue puliendo», tras «optimizaciones para computadoras de bajo recursos») los modelos ONNX del
# programa (caras YuNet/SFace/ArcFace, emocion, recorte de personas, cortes TransNetV2...) iban SOLO en el procesador. Con
# onnxruntime-directml usan la tarjeta que haya (NVIDIA, AMD o Intel). MEDIDO en la PC de la persona (i5-12400, RTX
# 5070 Ti): YuNet 408 -> 1232 por s, SFace 241 -> 1682, emocion 281 -> 408, el recorte de entonces 47 -> 140; y el
# procesador queda libre para ffmpeg. DirectML NO admite dos run() a la vez en el proceso, ni en la misma sesion ni en
# dos distintas (MEDIDO: access violation): van todas en una fila (_FILA_DML). TRAILER_DML=0 lo apaga.
_onnx = {"provs": None}


def proveedores_onnx():
    """["DmlExecutionProvider", "CPUExecutionProvider"] si hay DirectML (Windows), si no solo el procesador."""
    if _onnx["provs"] is None:
        p = ["CPUExecutionProvider"]
        # (22-dic, MEDIDO: 16 de 16 veces, con la tarjeta libre) con CUDA_VISIBLE_DEVICES=-1 (las pruebas en seco) el
        # controlador de NVIDIA se cae al crear una sesión de DirectML y se lleva el proceso: entonces, el procesador
        if os.name == "nt" and os.environ.get("TRAILER_DML") != "0" and \
                os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() != "-1":
            try:
                import onnxruntime as ort
                ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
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


# (22-dic, mejora 2556; VISTO: con DaVinci, la IA grande y CLIP a la vez —15,4 de 15,9 GB— abrir el buscador de caras con
# DirectML tumbó el proceso ENTERO: «access violation» dentro de onnxruntime, que ningún `except` atrapa) con menos de
# esto libre, el modelo chico abre en el procesador: más lento, pero el trabajo sigue
DML_LIBRE_GB = 1.0


def _sin_sitio_en_la_tarjeta():
    try:
        import mejoras
        if not mejoras.activa(2556):
            return False
        libre = vram_libre_gb()
        return libre is not None and libre < DML_LIBRE_GB
    except Exception:
        return False


def sesion_onnx(ruta, hilos=1, paralelo=1):
    """Una sesion de onnxruntime con DirectML si la hay y rinde (si no, en el procesador). paralelo: cuantos hilos la
    usarian a la vez en el procesador (las caras, 8): con formas fijas se mide una vez y DirectML se queda solo si da al
    menos 0,8 veces lo que darian esos hilos (una tarjeta integrada muy chica puede ir peor)."""
    import onnxruntime as ort
    ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema

    def nueva(provs):
        op = ort.SessionOptions()
        op.log_severity_level = 3
        if hilos:
            op.intra_op_num_threads = hilos
        if provs[0] == "DmlExecutionProvider":
            op.enable_mem_pattern = False                  # DirectML lo pide
            op.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        elif hilos and hilos > 1:
            # (23-dic, MEDIDO en musica_ia) girando en vacío con la cortesía y el tope del 85 %, los hilos se ahogan
            op.add_session_config_entry("session.intra_op.allow_spinning", "0")
        return ort.InferenceSession(ruta, op, providers=provs)
    provs = proveedores_onnx()
    if provs[0] != "DmlExecutionProvider" or _sin_sitio_en_la_tarjeta():
        return nueva(["CPUExecutionProvider"])
    clave = _decision_clave(ruta, hilos, paralelo)
    ya = _decision(clave)
    if ya == "cpu":
        return nueva(["CPUExecutionProvider"])
    try:
        with _FILA_DML:                                    # crearla y medirla tambien de a una
            s = nueva(provs)
            t_dml = None if ya == "dml" else _tiempo_run(s)
    except Exception:
        return nueva(["CPUExecutionProvider"])
    if t_dml is not None:
        try:
            c = nueva(["CPUExecutionProvider"])
            t_cpu = _tiempo_run(c)
            if t_cpu and 1.0 / t_dml < 0.8 * max(1, paralelo) / t_cpu:
                _decision(clave, "cpu")
                return c
            if t_cpu:
                _decision(clave, "dml")
        except Exception:
            pass
    return _EnFila(s)


# (15-dic, mejora 1271) Lo que sesion_onnx mide (¿DirectML o procesador?) se guarda por modelo y equipo en DATOS: cada
# proceso nuevo lo repetía (MEDIDO en la RTX 5070 Ti: TransNetV2 4,6 s -> 0,2 s al crear la sesión; YuNet y SFace
# 0,6 -> 0,15 s). Se vuelve a medir si cambia el modelo, onnxruntime, la tarjeta o pasan 30 días.
_DECIDIDO = {}
_DECIDIDO_CANDADO = threading.Lock()
DECISION_DIAS = 30


def _decision_ruta():
    import rutas
    return os.path.join(rutas.DATOS, "onnx_decisiones.json")


def _decision_clave(ruta, hilos, paralelo):
    try:
        import onnxruntime as ort
        ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
        st = os.stat(ruta)
        return "|".join(str(x) for x in (os.path.normcase(os.path.abspath(ruta)), st.st_size, int(st.st_mtime), hilos,
                                         paralelo, ort.__version__, round(vram_gb(), 1), os.cpu_count()))
    except Exception:
        return None


def _decision(clave, usa=None):
    """Sin `usa`: «dml», «cpu» o None (no se sabe). Con `usa`: lo guarda."""
    import json
    import time
    try:
        import mejoras
        if not mejoras.activa(1271):
            return None
    except Exception:
        pass
    if clave is None:
        return None
    with _DECIDIDO_CANDADO:
        if not _DECIDIDO:
            _DECIDIDO["_"] = 1
            try:
                with open(_decision_ruta(), encoding="utf-8") as f:
                    _DECIDIDO.update(json.load(f))
            except Exception:
                pass
        if usa is None:
            d = _DECIDIDO.get(clave)
            ok = isinstance(d, dict) and time.time() - float(d.get("t") or 0) < DECISION_DIAS * 86400
            return d.get("usa") if ok and d.get("usa") in ("dml", "cpu") else None
        _DECIDIDO[clave] = {"usa": usa, "t": time.time()}
        try:
            ruta = _decision_ruta()
            tmp = "%s.%d.tmp" % (ruta, os.getpid())
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({k: v for k, v in _DECIDIDO.items() if k != "_"}, f, ensure_ascii=False)
            os.replace(tmp, ruta)
        except Exception:
            pass
    return usa


def proveedor(s):
    """«DirectML» o «procesador» (para el registro)."""
    try:
        return "DirectML" if s.get_providers()[0] == "DmlExecutionProvider" else "procesador"
    except Exception:
        return "procesador"


# ------------------------------------------------------------------------------- CORTESIA: LA PC ES DE LA PERSONA
# (5-dic, mejoras 10-12 y 16, la persona: «aplica todo»; antes: «va todo trabado, no debe de pasar en ningún momento»)
# Mientras se analiza o se arma, un hilo mira cada CORTESIA_CADA_S si la persona usa el teclado o el mouse
# (GetLastInputInfo, sin consolas). Si los usó hace menos de USANDO_S, lo pesado del programa (este proceso y sus
# ffmpeg / IA, nunca DaVinci) deja libres los primeros NUCLEOS_LIBRES núcleos RÁPIDOS (afinidad) y baja la prioridad
# de disco y de memoria; tras QUIETA_S sin tocar nada, vuelve a todo. Con la PC sola tarda lo mismo que antes.
# TRAILER_CORTESIA=0 lo apaga.
CORTESIA_CADA_S = 2.0
USANDO_S = 5.0
QUIETA_S = 45.0
NUCLEOS_LIBRES = 2                 # núcleos físicos (con sus 2 hilos en un P de Intel) que quedan para la persona
_cortesia = {"hilo": None, "hasta": 0.0, "cediendo": False, "disco_bajo": False, "veces": 0}


def segundos_sin_usar():
    """Segundos desde la última tecla o movimiento del mouse (None si no se sabe: Mac o error)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _Ultima(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
        u = _Ultima()
        u.cbSize = ctypes.sizeof(_Ultima)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(u)):
            return None
        ahora = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        return ((ahora - u.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return None


def _mascara_libre():
    """(mascara de este grupo SIN los núcleos que quedan para la persona, mascara entera) o (0, 0) si no hay que tocar."""
    import ctypes
    import struct
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t),
                                         ctypes.POINTER(ctypes.c_size_t)]
    proc, sist = ctypes.c_size_t(0), ctypes.c_size_t(0)
    if not k.GetProcessAffinityMask(k.GetCurrentProcess(), ctypes.byref(proc), ctypes.byref(sist)) or not sist.value:
        return 0, 0
    entera = sist.value
    k.GetLogicalProcessorInformationEx.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    largo = wintypes.DWORD(0)
    k.GetLogicalProcessorInformationEx(0, None, ctypes.byref(largo))
    nucleos_ = []                                       # [(clase de eficiencia, mascara de sus hilos)]
    if largo.value:
        buf = ctypes.create_string_buffer(largo.value)
        if k.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(largo)):
            datos, i = buf.raw[:largo.value], 0
            while i + 48 <= len(datos):
                rel, tam = struct.unpack_from("<II", datos, i)
                if tam <= 0:
                    break
                if rel == 0:                            # PROCESSOR_RELATIONSHIP: Flags, EfficiencyClass, 20 reservados,
                    #                                     GroupCount (2) y GroupMask[0] alineado a 8: Mask en +24, Group +32
                    grupo = struct.unpack_from("<H", datos, i + 8 + 32)[0] if tam >= 48 else 0
                    mascara = struct.unpack_from("<Q", datos, i + 8 + 24)[0]
                    if grupo == 0:
                        nucleos_.append((datos[i + 9], mascara))
                i += tam
    if len(nucleos_) <= NUCLEOS_LIBRES + 1:
        return 0, 0                                     # 2-3 núcleos: no alcanza para repartir
    alta = max(c for c, _ in nucleos_)
    rapidos = [m for c, m in nucleos_ if c == alta][:NUCLEOS_LIBRES]
    libres = 0
    for m in rapidos:
        libres |= m
    resto = entera & ~libres
    return (resto, entera) if resto else (0, 0)


def _ajustar(pid, mascara, disco_bajo):
    """Afinidad (0 = no tocar) y prioridad de disco y de memoria de un proceso propio. True si se pudo."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    nt = ctypes.WinDLL("ntdll")
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    h = k.OpenProcess(0x0200 | 0x0400, False, pid)      # PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION
    if not h:
        return False
    try:
        if mascara:
            k.SetProcessAffinityMask(h, mascara)
        # prioridad de disco (ProcessIoPriority = 33): 1 baja, 2 normal; NtSetInformationProcess es la forma de hacerlo
        # en OTRO proceso (PROCESS_MODE_BACKGROUND solo vale para el propio y baja tambien el procesador a casi nada)
        io = ctypes.c_ulong(1 if disco_bajo else 2)
        nt.NtSetInformationProcess(wintypes.HANDLE(h), 33, ctypes.byref(io), 4)
        # prioridad de memoria (ProcessMemoryPriority = 0): 2 baja, 5 normal: sus páginas salen antes que las de Chrome
        try:
            k.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            mem = ctypes.c_ulong(2 if disco_bajo else 5)
            k.SetProcessInformation(h, 0, ctypes.byref(mem), 4)
        except Exception:
            pass
        return True
    finally:
        k.CloseHandle(h)


def _mis_pesados():
    """Este proceso y sus descendientes pesados (ffmpeg, python de la IA, ollama...), nunca DaVinci."""
    import liberar
    procs = liberar._procesos()
    mios, crece = {os.getpid()}, True
    while crece:
        antes = len(mios)
        mios |= {pid for pid, padre, _ in procs if padre in mios}
        crece = len(mios) > antes
    out = [os.getpid()]
    for pid, _, exe in procs:
        if pid in mios and pid != os.getpid() and os.path.splitext(exe)[0] in PESADOS:
            out.append(pid)
    return out


def ceder(si, disco_siempre_bajo=False):
    """Aplica (si=True) o quita la cortesía en lo pesado propio. Devuelve cuántos procesos tocó."""
    if os.name != "nt":
        return 0
    try:
        resto, entera = _mascara_libre()
        mascara = resto if si else entera
        n = 0
        for pid in _mis_pesados():
            n += bool(_ajustar(pid, mascara, si or disco_siempre_bajo))
        return n
    except Exception:
        return 0


def cortesia(segundos=8 * 3600, disco_siempre_bajo=False, log=None):
    """(5-dic) Arranca el hilo que cede la PC cuando la persona la usa (ver arriba). disco_siempre_bajo: el análisis de
    fondo (preanálisis, plantillas al día) lee el disco siempre en prioridad baja; el armado solo mientras la persona
    trabaja. Repetir la llamada solo alarga el plazo."""
    if os.name != "nt" or os.environ.get("TRAILER_CORTESIA") == "0":
        return False
    _cortesia["hasta"] = __import__("time").time() + segundos
    h = _cortesia["hilo"]
    if h is not None and h.is_alive():
        return True
    import threading
    import time

    def correr():
        bajar_hilo()
        if disco_siempre_bajo:
            ceder(False, True)
        ultima_ajuste = 0.0
        while time.time() < _cortesia["hasta"]:
            time.sleep(CORTESIA_CADA_S)
            s = segundos_sin_usar()
            if s is None:
                continue
            ahora = time.time()
            if s < USANDO_S and not _cortesia["cediendo"]:
                _cortesia["cediendo"] = True
                _cortesia["veces"] += 1
                n = ceder(True, disco_siempre_bajo)
                ultima_ajuste = ahora
                if log and _cortesia["veces"] <= 3:
                    log("La PC está en uso: %d proceso(s) del programa dejan %d núcleos rápidos libres y leen el disco "
                        "en prioridad baja." % (n, NUCLEOS_LIBRES))
            elif s >= QUIETA_S and _cortesia["cediendo"]:
                _cortesia["cediendo"] = False
                ceder(False, disco_siempre_bajo)
                ultima_ajuste = ahora
            elif _cortesia["cediendo"] and ahora - ultima_ajuste > 20:
                ceder(True, disco_siempre_bajo)         # los ffmpeg / IA que nacieron después también
                ultima_ajuste = ahora
        if _cortesia["cediendo"]:
            _cortesia["cediendo"] = False
            ceder(False, disco_siempre_bajo)

    _cortesia["hilo"] = threading.Thread(target=correr, name="cortesia", daemon=True)
    _cortesia["hilo"].start()
    return True


# ------------------------------------------------------------------------------- MEMORIA, BATERIA Y DISCO
def ram_libre_gb():
    """RAM libre ahora (GB) o None (Windows: GlobalMemoryStatusEx; Mac: no se lee aquí)."""
    if os.name != "nt":
        return None
    try:
        import ctypes

        class _Estado(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        e = _Estado()
        e.dwLength = ctypes.sizeof(_Estado)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(e)):
            return e.ullAvailPhys / 1024.0 ** 3
    except Exception:
        pass
    return None


RAM_APRETADA_GB = 4.0      # menos libre: lo que corre a la vez vuelve al mínimo (la PC empieza a usar el disco)
RAM_BAJA_GB = 2.0          # (21-dic, mejora 2519) menos libre: el registro anota QUIÉN la ocupa (registro.vigilar_memoria)


def quien_ocupa_ram(n=6):
    """(21-dic, mejora 2519; pendiente del 15-dic: la RAM llegó a 0,1 GB mientras «La IA ve de principio a fin», la
    ventana se trabó ~40 veces y no se supo quién la llenó) Los n programas que más memoria tienen pedida AHORA:
    [(exe, GB, procesos)], los del mismo nombre sumados («trailerautomatico.exe ×4»). Windows, por la API: la foto de
    procesos de `apagar._procesos` y, de cada uno, solo mirar (PROCESS_QUERY_LIMITED_INFORMATION); nunca una consola.
    Se cuenta la memoria PEDIDA (PagefileUsage) y no la que tiene en RAM: con la RAM llena Windows manda al disco la
    de todos y el que la llenó parecería pequeño. En otro sistema, o si algo falla, []."""
    if os.name != "nt":
        return []
    try:
        import ctypes
        from ctypes import wintypes
        import apagar

        class _Memoria(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.K32GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        suma = {}
        for pid, (_, exe) in apagar._procesos().items():
            h = k.OpenProcess(0x1000, False, pid)
            if not h:
                continue                                 # los del sistema no se dejan mirar: no son los que la llenan
            try:
                m = _Memoria()
                m.cb = ctypes.sizeof(_Memoria)
                if k.K32GetProcessMemoryInfo(h, ctypes.byref(m), m.cb):
                    pedida, cuantos = suma.get(exe, (0, 0))
                    suma[exe] = (pedida + m.PagefileUsage, cuantos + 1)
            finally:
                k.CloseHandle(h)
        return [(exe, b / 1024.0 ** 3, c) for exe, (b, c) in sorted(suma.items(), key=lambda x: -x[1][0])[:n]]
    except Exception:
        return []


def con_bateria():
    """True si es una laptop desenchufada (Windows: GetSystemPowerStatus; Mac: pmset). TRAILER_BATERIA=0|1 lo finge."""
    f = os.environ.get("TRAILER_BATERIA", "").strip()
    if f in ("0", "1"):
        return f == "1"
    try:
        if os.name == "nt":
            import ctypes

            class _Energia(ctypes.Structure):
                _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                            ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                            ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
            e = _Energia()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(e)):
                return e.ACLineStatus == 0 and e.BatteryFlag not in (128, 255)     # 128 = sin batería
            return False
        import subprocess
        r = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=3)
        return "Battery Power" in (r.stdout or "")
    except Exception:
        return False


def disco_lento(ruta):
    """(5-dic, mejora 17) -> (bool, motivo): la unidad de la ruta es un disco que gira (HDD) o va por USB (también un
    SSD externo «fijo», que GetDriveTypeW no distingue). Sin saber: (False, "")."""
    if os.name != "nt" or not ruta:
        return False, ""
    unidad = os.path.splitdrive(os.path.abspath(ruta))[0].upper()
    if not unidad or unidad.startswith("\\\\"):
        return (True, "unidad de red") if unidad.startswith("\\\\") else (False, "")
    if unidad in _discos:
        return _discos[unidad]
    res = (False, "")
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = wintypes.HANDLE
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                  wintypes.DWORD, wintypes.HANDLE]
        k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                      ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        if k.GetDriveTypeW(unidad + "\\") == 4:                 # DRIVE_REMOTE
            res = (True, "unidad de red")
        else:
            h = k.CreateFileW("\\\\.\\" + unidad, 0, 3, None, 3, 0, None)    # sin permisos de lectura: solo consultar
            if h and h != wintypes.HANDLE(-1).value:
                try:
                    IOCTL = 0x2D1400                            # IOCTL_STORAGE_QUERY_PROPERTY
                    devuelto = wintypes.DWORD(0)
                    # StorageDeviceProperty (0): BusType en el byte 28 del STORAGE_DEVICE_DESCRIPTOR
                    pedir = (ctypes.c_ulong * 3)(0, 0, 0)
                    sal = ctypes.create_string_buffer(1024)
                    if k.DeviceIoControl(h, IOCTL, pedir, 12, sal, 1024, ctypes.byref(devuelto), None) and \
                            devuelto.value >= 32:
                        bus = int.from_bytes(sal.raw[28:32], "little")
                        if bus == 7:
                            res = (True, "disco por USB")
                    if not res[0]:
                        # StorageDeviceSeekPenaltyProperty (7): IncursSeekPenalty en el byte 8 (True = disco que gira)
                        pedir = (ctypes.c_ulong * 3)(7, 0, 0)
                        sal = ctypes.create_string_buffer(12)
                        if k.DeviceIoControl(h, IOCTL, pedir, 12, sal, 12, ctypes.byref(devuelto), None) and \
                                devuelto.value >= 9 and sal.raw[8]:
                            res = (True, "disco duro que gira (HDD)")
                finally:
                    k.CloseHandle(h)
    except Exception:
        res = (False, "")
    _discos[unidad] = res
    return res


_discos = {}
DISCO_LENTO_A_LA_VEZ = 2   # videos medidos a la vez si el material está en un HDD, por USB o en la red


# ------------------------------------------------------------------ decodificar con la tarjeta lo que D3D11 no puede
# (7-dic, MEDIDO en la boda 27-nov con un clip de la FX30 —H.264 High 4:2:2 de 10 bits, 4K, 140 Mb/s, 11,5 s— en la
# RTX 5070 Ti) «-hwaccel auto» elige D3D11/DXVA, que NO decodifica 4:2:2 ni H.264 de 10 bits: ffmpeg seguía con el
# procesador sin avisar —25 s de procesador y 7,4 núcleos por esos 11 s; X-CLIP tardó 635 s en 134 videos así— y
# «-hwaccel cuda» (NVDEC de la RTX 50) los decodifica: 1,3 s de procesador, la imagen IGUAL byte a byte. Pero cada ffmpeg
# con cuda reserva 0,5-1 GB de memoria de video: va solo para esos videos, como mucho CUDA_A_LA_VEZ por proceso y con
# ACEL_LIBRE_GB libres (Gemma no se desborda); si no, «auto», como antes. En una NVIDIA que no pueda, ffmpeg sigue solo
# con el procesador (igual que con auto). TRAILER_ACEL_CUDA=0 lo apaga.
CUDA_A_LA_VEZ = 2
ACEL_LIBRE_GB = 4.0
_cuda = {"activos": 0, "hay": None}
_cuda_candado = threading.Lock()
_dificiles = {}


def _video_dificil(ruta):
    """¿H.264 de 10 bits o 4:2:2/4:4:4 (perfiles 110, 122, 244, 44) o HEVC 4:2:2/4:4:4? Solo lee la cabecera (moov) del
    MP4/MOV, sin abrir procesos. Lo que no se entienda: False (queda «auto»)."""
    import struct
    try:
        clave = (os.path.normcase(ruta), os.path.getsize(ruta))
    except OSError:
        return False
    if clave in _dificiles:
        return _dificiles[clave]
    res = False
    try:
        moov = b""
        with open(ruta, "rb") as f:
            tam, pos = clave[1], 0
            while pos + 8 <= tam:
                f.seek(pos)
                cab = f.read(16)
                n, tipo = struct.unpack(">I4s", cab[:8])
                h = 8
                if n == 1 and len(cab) >= 16:
                    n, h = struct.unpack(">Q", cab[8:16])[0], 16
                elif n == 0:
                    n = tam - pos
                if n < h:
                    break
                if tipo == b"moov":
                    f.seek(pos)
                    moov = f.read(min(n, 64 << 20))
                    break
                pos += n
        i = moov.find(b"avcC")
        if i >= 0 and i + 6 <= len(moov):
            res = moov[i + 5] in (110, 122, 244, 44)          # avcC: version, AVCProfileIndication
        else:
            i = moov.find(b"hvcC")
            if i >= 0 and i + 21 <= len(moov):
                res = (moov[i + 20] & 3) in (2, 3)           # hvcC: chromaFormat en el byte 16 del contenido
    except Exception:
        res = False
    _dificiles[clave] = res
    return res


def _cuda_sirve(ruta):                               # para LEER ese video (NVDEC): no es cuda_sirve(), aquí las viejas valen
    import sys
    if os.environ.get("TRAILER_ACEL_CUDA") == "0" or sys.platform == "darwin" or not ruta:
        return False
    if _cuda["hay"] is None:
        _cuda["hay"] = vram_gb() > 0
    if not _cuda["hay"] or not _video_dificil(ruta):
        return False
    libre = vram_libre_gb()
    return libre is None or libre >= ACEL_LIBRE_GB


class decodificar:
    """with rendimiento.decodificar(ruta) as acel: ffmpeg [...] + acel + ["-i", ruta, ...]
    acel = ["-hwaccel", "cuda"] para un video que D3D11 no decodifica (si hay lugar), si no ["-hwaccel", "auto"]. El
    lugar se suelta al salir del with: que cubra TODO lo que dure ese ffmpeg."""

    def __init__(self, ruta):
        self.ruta, self.cuda = ruta, False

    def __enter__(self):
        try:
            if _cuda_sirve(self.ruta):
                with _cuda_candado:
                    if _cuda["activos"] < CUDA_A_LA_VEZ:
                        _cuda["activos"] += 1
                        self.cuda = True
        except Exception:
            self.cuda = False
        return ["-hwaccel", "cuda" if self.cuda else "auto"]

    def __exit__(self, *_):
        if self.cuda:
            with _cuda_candado:
                _cuda["activos"] -= 1
            self.cuda = False
        return False

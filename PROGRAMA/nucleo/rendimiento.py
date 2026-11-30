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
_hecho = {"aplicado": False, "perfil": None}


def vram_gb():
    """La memoria de video mas grande de una tarjeta NVIDIA (GB) o 0."""
    try:
        import equipo
        return max([m or 0 for n, m, _ in equipo.datos().get("gpus") or [] if "nvidia" in str(n).lower()] or [0])
    except Exception:
        return 0.0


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
        v = vram_gb()
        p = "liviano" if (v < VRAM_MIN_GB or (ram and ram < RAM_MIN_GB)) else "normal"
    _hecho["perfil"] = p
    return p


def liviano():
    return perfil() == "liviano"


def aplicar(log=None):
    """En el modo liviano: sin Gemma (no cabe), la mitad de cuadros por toma, menos
    preguntas y archivos a la vez, y nucleos libres para que la PC se pueda seguir usando. Una vez por proceso."""
    if _hecho["aplicado"] or not liviano():
        return False
    _hecho["aplicado"] = True
    nucleos = os.cpu_count() or 4
    hilos = max(1, nucleos // 4)
    cambios = []
    try:
        import vision_ia
        # Gemma 4 entera (~9 GB) no cabe y en 4 bits pide bitsandbytes (bajarlo por internet en segundo plano tambien
        # alarma a los antivirus): en el liviano NO se carga; mira un modelo chico de Ollama si lo hay, y si no, el
        # analisis sigue con las IA chicas (caras, CLIP, emocion) y las medidas
        vision_ia._gemma["no"] = True
        cambios.append("sin Gemma (no cabe en %.0f GB de video)" % vram_gb())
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
    except Exception:
        pass
    cambios.append("%d núcleo%s para el análisis" % (hilos, "" if hilos == 1 else "s"))
    if log:
        log("Equipo liviano (video %.0f GB): modo liviano para no trabar la PC: %s; prioridad normal." % (
            vram_gb(), ", ".join(cambios)))
    return True

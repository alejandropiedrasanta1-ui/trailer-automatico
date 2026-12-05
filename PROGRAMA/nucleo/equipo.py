# -*- coding: utf-8 -*-
"""
equipo.py - Los datos del equipo para los reportes del registro (30-nov, la persona: «mejora los reportes de log con
más detalles del equipo y la versión que tiene»; un usuario reportó «Permission denied: TrailerAutomatico.exe» y que
el programa «va trabado», con Kaspersky avisando).

Sin abrir PowerShell ni consolas (eso tambien alarma a los antivirus): el registro de Windows, la lista de procesos
(Toolhelp, liberar._procesos) y llamadas de Windows. Tarda unos milisegundos y se guarda la primera vez.

    datos()      -> {programa, version, instalado, sistema, cpu, nucleos, ram_gb, ram_libre_gb, gpus, disco, davinci,
                     antivirus, ...}
    texto()      -> las lineas para pegar en un reporte («Copiar» del registro)
    antivirus()  -> nombres de los antivirus que estan corriendo («Kaspersky», «Microsoft Defender»...)
"""
import os
import sys
import time
import shutil
import platform
import threading

import rutas

_cache = {}
_candado = threading.Lock()

# proceso (en minusculas, empieza por) -> antivirus
ANTIVIRUS = (("avp.exe", "Kaspersky"), ("avpui.exe", "Kaspersky"), ("msmpeng.exe", "Microsoft Defender"),
             ("avastsvc", "Avast"), ("avastui", "Avast"), ("avgsvc", "AVG"), ("avgui", "AVG"), ("ekrn.exe", "ESET"),
             ("egui.exe", "ESET"), ("mcshield", "McAfee"), ("mfemms", "McAfee"), ("bdagent", "Bitdefender"),
             ("bdservicehost", "Bitdefender"), ("vsserv", "Bitdefender"), ("nortonsecurity", "Norton"),
             ("ns.exe", "Norton"), ("navapsvc", "Norton"), ("savservice", "Sophos"), ("sophos", "Sophos"),
             ("mbamservice", "Malwarebytes"), ("wrsa.exe", "Webroot"), ("360tray", "360 Total Security"),
             ("coreserviceshell", "Trend Micro"), ("pccntmon", "Trend Micro"), ("avguard", "Avira"),
             ("panda_url_filtering", "Panda"), ("psanhost", "Panda"), ("cylancesvc", "Cylance"),
             ("sentinelagent", "SentinelOne"), ("csfalconservice", "CrowdStrike"))


def _reg(raiz, clave, valor):
    try:
        import winreg
        with winreg.OpenKey(raiz, clave) as k:
            return winreg.QueryValueEx(k, valor)[0]
    except Exception:
        return None


def _sysctl(nombre, tipo="str"):
    """(4-dic, la persona: «mejora el log en caso de algún problema que pase en Mac») un dato del kernel de macOS
    (sysctlbyname), sin abrir procesos. None si no hay."""
    try:
        import ctypes
        import ctypes.util
        libc = ctypes.CDLL(ctypes.util.find_library("c") or "libc.dylib")
        n = ctypes.c_size_t(0)
        k = nombre.encode("ascii")
        if libc.sysctlbyname(k, None, ctypes.byref(n), None, ctypes.c_size_t(0)) != 0 or not n.value:
            return None
        buf = ctypes.create_string_buffer(n.value)
        if libc.sysctlbyname(k, buf, ctypes.byref(n), None, ctypes.c_size_t(0)) != 0:
            return None
        crudo = buf.raw[:n.value]
        if tipo == "int":
            return int.from_bytes(crudo[:8], "little")
        return crudo.split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    except Exception:
        return None


def _rosetta():
    """True si el programa corre traducido por Rosetta en un Mac con chip de Apple (va mucho más lento)."""
    return rutas.ES_MAC and _sysctl("sysctl.proc_translated", "int") == 1


def _sistema():
    if rutas.ES_MAC:
        return "macOS %s (%s%s)" % (platform.mac_ver()[0] or "?", platform.machine(),
                                    ", CON ROSETTA: el programa de Intel en un Mac con chip de Apple" if _rosetta() else "")
    if os.name != "nt":
        return platform.platform()
    import winreg
    cv = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    nombre = _reg(winreg.HKEY_LOCAL_MACHINE, cv, "ProductName") or "Windows"
    build = str(_reg(winreg.HKEY_LOCAL_MACHINE, cv, "CurrentBuild") or "")
    ubr = _reg(winreg.HKEY_LOCAL_MACHINE, cv, "UBR")
    ver = _reg(winreg.HKEY_LOCAL_MACHINE, cv, "DisplayVersion") or ""
    if build.isdigit() and int(build) >= 22000:
        nombre = nombre.replace("Windows 10", "Windows 11")    # Windows 11 se sigue llamando «10» en el registro
    return "%s %s (compilación %s%s, %s)" % (nombre, ver, build, (".%s" % ubr) if ubr is not None else "",
                                            platform.machine())


def _ram():
    """(total GB, libre GB)."""
    if os.name == "nt":
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = M()
        m.dwLength = ctypes.sizeof(M)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return round(m.ullTotalPhys / 2 ** 30, 1), round(m.ullAvailPhys / 2 ** 30, 1)
    try:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except Exception:
        return None, None
    libre = None
    if rutas.ES_MAC:
        # (4-dic) lo libre de verdad + lo que macOS suelta al momento (especulativo y purgable); lo «inactivo» también
        # se puede soltar, así que esto es lo MÍNIMO libre
        pag = _sysctl("hw.pagesize", "int") or os.sysconf("SC_PAGE_SIZE")
        cuentas = [_sysctl("vm.page_%s_count" % k, "int") for k in ("free", "speculative", "purgeable")]
        if cuentas[0] is not None:
            libre = round(sum(c or 0 for c in cuentas) * pag / 2 ** 30, 1)
    return round(total / 2 ** 30, 1), libre


def _cpu():
    if os.name == "nt":
        import winreg
        n = _reg(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
        if n:
            return " ".join(str(n).split())
    if rutas.ES_MAC:                             # (4-dic) «arm» no dice nada: «Apple M2 Pro (8 de rendimiento + 4)»
        marca = _sysctl("machdep.cpu.brand_string")
        p, e = _sysctl("hw.perflevel0.physicalcpu", "int"), _sysctl("hw.perflevel1.physicalcpu", "int")
        if marca:
            return marca + ((" (%d de rendimiento + %d de eficiencia)" % (p, e)) if p and e else "")
    return platform.processor() or platform.machine()


def _gpus():
    """[(nombre, memoria GB o None, version del driver)] de las tarjetas de video (registro de Windows)."""
    if rutas.ES_MAC:                             # (4-dic) en un chip de Apple el video es el del chip (memoria unificada)
        marca = _sysctl("machdep.cpu.brand_string") or ""
        if marca.startswith("Apple"):
            return [("GPU de %s (Metal, memoria unificada con la RAM)" % marca, None, "")]
        return []
    if os.name != "nt":
        return []
    import winreg
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                if not sub.isdigit():
                    continue
                clave = base + "\\" + sub
                nombre = _reg(winreg.HKEY_LOCAL_MACHINE, clave, "DriverDesc")
                if not nombre or "basic" in str(nombre).lower() and "microsoft" in str(nombre).lower():
                    continue
                mem = _reg(winreg.HKEY_LOCAL_MACHINE, clave, "HardwareInformation.qwMemorySize")
                if mem is None:
                    m2 = _reg(winreg.HKEY_LOCAL_MACHINE, clave, "HardwareInformation.MemorySize")
                    mem = int.from_bytes(m2[:4], "little") if isinstance(m2, (bytes, bytearray)) else m2
                gb = round(int(mem) / 2 ** 30, 1) if isinstance(mem, int) and mem > 0 else None
                out.append((str(nombre), gb, str(_reg(winreg.HKEY_LOCAL_MACHINE, clave, "DriverVersion") or "")))
    except OSError:
        pass
    return out


def _davinci():
    """La version de DaVinci Resolve instalada (lo que dice Windows en «Programas»), o None."""
    if rutas.ES_MAC:                             # (4-dic) la versión que dice su Info.plist
        import plistlib
        apps = [getattr(rutas, "RESOLVE_APP", ""), "/Applications/DaVinci Resolve/DaVinci Resolve.app",
                "/Applications/DaVinci Resolve.app", os.path.expanduser("~/Applications/DaVinci Resolve/DaVinci Resolve.app")]
        for app in dict.fromkeys(a for a in apps if a):
            try:
                with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
                    p = plistlib.load(f)
            except Exception:
                continue
            texto = " ".join(str(p.get(k) or "") for k in ("CFBundleName", "CFBundleGetInfoString", "CFBundleIdentifier"))
            return "DaVinci Resolve%s %s (%s)" % (" Studio" if "studio" in texto.lower() else "",
                                                 p.get("CFBundleShortVersionString") or p.get("CFBundleVersion") or "?", app)
        return None
    if os.name != "nt":
        return None
    import winreg
    hallados = []
    for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for base in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                     r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
            try:
                with winreg.OpenKey(raiz, base) as k:
                    i = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(k, i)
                        except OSError:
                            break
                        i += 1
                        nombre = str(_reg(raiz, base + "\\" + sub, "DisplayName") or "")
                        if "davinci resolve" in nombre.lower():
                            hallados.append("%s %s" % (nombre, _reg(raiz, base + "\\" + sub, "DisplayVersion") or ""))
            except OSError:
                continue
    # el programa (no el «Renderer», los «Panels» ni el «Project Server» que instala con el)
    hallados.sort(key=lambda n: any(x in n.lower() for x in ("renderer", "panels", "project server", "keyboard")))
    return hallados[0].strip() if hallados else None


def antivirus():
    """Los antivirus que estan corriendo ahora (por sus procesos), sin repetir."""
    if os.name != "nt":
        return []
    try:
        import liberar
        nombres = [exe for _pid, _padre, exe in liberar._procesos()]
    except Exception:
        return []
    out = []
    for exe in nombres:
        for clave, nombre in ANTIVIRUS:
            if exe.startswith(clave) and nombre not in out:
                out.append(nombre)
    return out


def _disco():
    out = []
    vistos = set()
    for etiqueta, ruta in (("datos", getattr(rutas, "DATOS", None)), ("salida", getattr(rutas, "SALIDA", None)),
                           ("material", getattr(rutas, "BASE", None))):
        if not ruta:
            continue
        unidad = os.path.splitdrive(os.path.abspath(ruta))[0] or ruta
        if unidad in vistos:
            continue
        vistos.add(unidad)
        try:
            u = shutil.disk_usage(ruta if os.path.exists(ruta) else unidad + os.sep)
            out.append("%s %s libres de %s GB (%s)" % (unidad, "%.0f GB" % (u.free / 2 ** 30), "%.0f" % (u.total / 2 ** 30),
                                                    etiqueta))
        except OSError:
            continue
    return out


def _encendido_h():
    if rutas.ES_MAC:                             # (4-dic) kern.boottime: {segundos (8 bytes), microsegundos}
        t = _sysctl("kern.boottime", "int")
        return round((time.time() - t) / 3600.0, 1) if t else None
    try:
        import ctypes
        ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
        return round(ctypes.windll.kernel32.GetTickCount64() / 3.6e6, 1)
    except Exception:
        return None


def _scripting():
    lib = getattr(rutas, "SCRIPT_LIB", "") or ""
    return "%s (%s)" % (lib or "?", "está" if lib and os.path.exists(lib) else "NO ESTÁ")


def datos(fresco=False):
    """Todo lo del equipo (se guarda la primera vez; la RAM libre y los antivirus se miran de nuevo con fresco)."""
    with _candado:
        if _cache and not fresco:
            return dict(_cache)
        d = dict(_cache)
        if not d:
            try:
                version = rutas.version()
            except Exception:
                version = "?"
            d.update(programa="Tráiler automático", version=version,
                     instalado=bool(getattr(rutas, "CONGELADO", False)), ejecutable=sys.executable,
                     python=sys.version.split()[0])
            for k, f in (("sistema", _sistema), ("cpu", _cpu), ("gpus", _gpus), ("davinci", _davinci)):
                try:
                    d[k] = f()
                except Exception:
                    d[k] = None
            d["nucleos"] = os.cpu_count()
        try:
            d["ram_gb"], d["ram_libre_gb"] = _ram()
        except Exception:
            pass
        for k, f in (("antivirus", antivirus), ("disco", _disco), ("encendido_h", _encendido_h)):
            try:
                d[k] = f()
            except Exception:
                d[k] = None
        d["hora"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _cache.clear()
        _cache.update(d)
        return dict(d)


def _tipos_nucleo(hilos):
    """«12 núcleos» como siempre; (4-dic) en un procesador hibrido (Intel 12.ª gen o mas, Apple Silicon) «28 hilos: 8
    núcleos de rendimiento + 12 de eficiencia» (os.cpu_count cuenta hilos)."""
    try:
        import rendimiento
        r, e, _h = rendimiento.nucleos()
        if e:
            return "%s hilos: %d núcleos de rendimiento + %d de eficiencia" % (hilos or "?", r, e)
    except Exception:
        pass
    return "%s núcleos" % (hilos or "?")


def texto(fresco=True):
    """Las lineas del equipo para un reporte."""
    d = datos(fresco)
    gpus = "; ".join("%s%s%s" % (n, (" %.0f GB" % m) if m else "", (" (driver %s)" % v) if v else "")
                     for n, m, v in d.get("gpus") or []) or "?"
    lineas = [
        "Programa: %s %s (%s) — %s" % (d.get("programa"), d.get("version"),
                                     "instalado" if d.get("instalado") else "desde el código", d.get("ejecutable")),
        "Sistema: %s" % (d.get("sistema") or "?"),
        "Procesador: %s (%s) · RAM: %s GB (%s GB libres)" % (
            d.get("cpu") or "?", _tipos_nucleo(d.get("nucleos")), d.get("ram_gb") or "?",
            d.get("ram_libre_gb") if d.get("ram_libre_gb") is not None else "?"),
        "Video: %s" % gpus,
        "DaVinci: %s" % (d.get("davinci") or "no se encontró instalado"),
        # (4-dic) sin esta biblioteca el programa no puede hablar con DaVinci («No pude conectar con DaVinci»)
        "Scripting de DaVinci: %s" % _scripting(),
        "Datos del programa: %s" % getattr(rutas, "DATOS", "?"),
        "Antivirus activo: %s" % (", ".join(d.get("antivirus") or []) or "ninguno reconocido"),
        "Disco: %s" % ("; ".join(d.get("disco") or []) or "?"),
    ]
    if d.get("encendido_h") is not None:
        lineas.append("Equipo encendido hace %.1f h · reporte del %s" % (d["encendido_h"], d.get("hora")))
    return "\n".join(lineas)

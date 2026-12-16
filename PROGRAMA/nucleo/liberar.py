# -*- coding: utf-8 -*-
"""
liberar.py - (18-nov) Al pulsar ▶, cierra solos los programas pesados que le quitan memoria y tarjeta al armado.

La persona (18-nov): «cuando arranca el programa cierra todos los procesos que consumen RAM o que pueden limitar el
rendimiento... automáticamente». MEDIDO ese dia: con DxO PureRAW, DaVinci y Chrome llenando la memoria de video (15,7 de
16,3 GB) la IA iba 4 veces mas lenta (3,1 s por cuadro en vez de 0,8).

Como, sin perder nada:
  - Solo una LISTA de programas pesados conocidos (PESADOS): editores de foto/video que no se usan aqui, navegadores y
    CineCaptions (abierto a mitad de un armado tumba a DaVinci). Nunca Windows, DaVinci, Ollama ni el propio programa.
  - Se cierran COMO SI SE PULSARA LA X (WM_CLOSE a sus ventanas): cada uno puede pedir guardar. Nunca a la fuerza: el que
    no se cierra en ESPERA_S se queda y se dice en el registro. (2-dic) Salvo DxO y Retouch4me (_FORZABLES): la persona
    pidió que se cierren por completo (DxO PureRAW vive en la bandeja y no hace caso a la X).
  - Estado «liberar_auto» (por defecto si). TRAILER_LIBERAR=0 lo apaga.
  - (16-dic) Mientras RawFlow procesa un evento (marca %APPDATA%\\RawFlow\\evento_en_marcha.json con su pid vivo:
    evento_rawflow) NO se cierra nada de su lista «no_cerrar» ni de las carpetas de DxO y Retouch4me: son sus pasos.
Solo Windows (en la Mac no hace nada).
"""
import os
import sys
import subprocess
import time

import rutas

# (nombre del .exe en minusculas o su comienzo, nombre para la persona)
PESADOS = (("pureraw", "DxO PureRAW"), ("photolab", "DxO PhotoLab"), ("photoshop.exe", "Photoshop"),
           ("adobe premiere pro.exe", "Premiere Pro"), ("afterfx.exe", "After Effects"),
           ("lightroom.exe", "Lightroom"), ("lightroomclassic", "Lightroom Classic"), ("topaz", "Topaz"),
           ("capture one", "Capture One"), ("cinecaptions", "CineCaptions"), ("obs64.exe", "OBS"),
           ("retouch4me", "Retouch4me"),
           # (3-dic, la persona: «esto debe cerrar todos los procesos de Google y muchos procesos pesados… que no exista
           # nada más que el programa y DaVinci») con «Cerrar lo pesado» encendido, al pulsar ▶ también los navegadores
           # y las apps que comen RAM/tarjeta en segundo plano. Con la X (cada uno guarda o recupera sus pestañas); nunca
           # a la fuerza ni nada de Windows (eso desestabiliza Windows y el antivirus lo marca como troyano)
           ("chrome.exe", "Google Chrome"), ("msedge.exe", "Microsoft Edge"), ("firefox.exe", "Firefox"),
           ("brave.exe", "Brave"), ("opera.exe", "Opera"), ("spotify.exe", "Spotify"), ("discord.exe", "Discord"),
           ("ms-teams.exe", "Teams"), ("teams.exe", "Teams"), ("slack.exe", "Slack"), ("steam.exe", "Steam"),
           ("steamwebhelper.exe", "Steam"), ("epicgameslauncher.exe", "Epic Games"), ("whatsapp", "WhatsApp"),
           ("telegram.exe", "Telegram"), ("zoom.exe", "Zoom"), ("capcut.exe", "CapCut"),
           ("figma.exe", "Figma"), ("illustrator.exe", "Illustrator"), ("adobe media encoder.exe", "Media Encoder"))
# (26-nov, la persona: «necesito que me deje abrir Google y poder trabajar... solo cierre cosas como Claude o DxO o
# Retouch4me») Los NAVEGADORES ya no se cierran, ni al abrir ni al armar: se trabaja en Chrome mientras el programa arma.
NUNCA = ("resolve.exe", "explorer.exe", "ollama", "llama-server", "trailerautomatico", "python", "msedgewebview2",
         "claude", "googledrive")
ESPERA_S = 10.0


# ---- (16-dic) RAWFLOW: no cortarle un evento ------------------------------------------------------------------------
# VISTO el 16-dic a las 02:37: el Tráiler 1.9.117 se abrió y a los 5 s «Cerrados del todo para ir más rápido: DxO, DxO
# PureRAW (2 procesos)»: cortó a DxO a mitad del paso 2 de un evento real de RawFlow (272 de 423 fotos). RawFlow (5.25)
# deja, mientras procesa, %APPDATA%\RawFlow\evento_en_marcha.json: {"pid", "evento", "carpeta", "desde", "no_cerrar":
# [exe, ..., "Retouch4me*" (el * es comienzo)], "que_es"}; solo vale si ese pid (el de RawFlow) sigue vivo y la borra al
# terminar. Con evento, nada de esa lista ni de las carpetas de DxO/Retouch4me (CARPETAS_FUERA) se cierra.
NO_CERRAR_RAWFLOW = ("PureRAWv6.exe", "PureRAWv6_saver.exe", "ImagenAI.exe", "Adobe Bridge.exe", "Luminar Neo.exe",
                     "CineSlide.exe", "JPEGmini Pro.exe", "Retouch4me*")     # por si la marca no trae la lista
_avisado_rawflow = set()


def marca_rawflow():
    """Ruta de la marca de RawFlow (%APPDATA%\\RawFlow\\evento_en_marcha.json)."""
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return os.path.join(base, "RawFlow", "evento_en_marcha.json")


def _pid_vivo(pid):
    """¿Sigue vivo ese proceso? (psutil si está; si no, OpenProcess + GetExitCodeProcess.)"""
    pid = int(pid)
    if pid <= 0:
        return False
    try:
        import psutil
        return bool(psutil.pid_exists(pid))
    except ImportError:
        pass
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except PermissionError:
            return True
        except OSError:
            return False
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5              # sin permiso (RawFlow como administrador): existe
    try:
        codigo = wintypes.DWORD()
        return bool(k32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259   # STILL_ACTIVE
    finally:
        k32.CloseHandle(h)


def evento_rawflow(ruta=None):
    """El evento que RawFlow está procesando ahora ({"evento", "pid", "no_cerrar": [en minúsculas], ...}) o None: sin
    marca, con el pid de RawFlow muerto (se cayó) o con cualquier error."""
    try:
        import json
        with open(ruta or marca_rawflow(), encoding="utf-8-sig") as f:
            d = json.load(f)
        if not isinstance(d, dict) or not _pid_vivo(d.get("pid")):
            return None
        lista = d.get("no_cerrar")
        if not isinstance(lista, list) or not lista:
            lista = list(NO_CERRAR_RAWFLOW)
        d["no_cerrar"] = [str(x).strip().lower() for x in lista if str(x).strip()]
        d["evento"] = str(d.get("evento") or "un evento")
        return d
    except Exception:
        return None


def _de_rawflow(ev, exe, pid=None, ruta=None):
    """¿Ese proceso es de RawFlow (no se cierra)? Por el nombre del .exe (no_cerrar; «x*» = empieza por x) o por estar
    en la carpeta de DxO o Retouch4me."""
    if not ev:
        return False
    exe = (exe or "").lower()
    for n in ev.get("no_cerrar") or ():
        if (exe.startswith(n[:-1]) if n.endswith("*") else exe == n):
            return True
    if ruta is None and pid:
        try:
            ruta = _ruta_exe(pid)
        except Exception:
            ruta = ""
    return any(clave in (ruta or "") for clave, _ in CARPETAS_FUERA)


def _avisar_rawflow(ev, log):
    """Lo dice una vez por evento en el registro."""
    if ev and log and ev["evento"] not in _avisado_rawflow:
        _avisado_rawflow.add(ev["evento"])
        log("RawFlow está procesando «%s»: no cierro DxO ni Retouch4me." % ev["evento"])


def activo(clave="liberar_auto"):
    """Ajustes > Rendimiento: liberar_auto (pesados al armar). (DxO y Retouch4me, _dxo_activo, y la prioridad alta:
    siempre, sin interruptor desde el 2-dic.)"""
    if os.name != "nt" or os.environ.get("TRAILER_LIBERAR") == "0":
        return False
    try:
        import motor
        return motor.leer_estado().get(clave, True) is not False
    except Exception:
        return True


def pesados(ev=False):
    """{nombre para la persona: {"pids": [...], "mb": RAM total}} de los programas de PESADOS abiertos. (16-dic) Sin
    los de RawFlow mientras procesa un evento (ev: el de evento_rawflow; False = leerlo ahora)."""
    if os.name != "nt":
        return {}
    if ev is False:
        ev = evento_rawflow()
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", timeout=15,
                           creationflags=rutas.SIN_VENTANA)
    except Exception:
        return {}
    out = {}
    for l in r.stdout.splitlines():
        p = [x.strip('"') for x in l.split('","')]
        if len(p) < 5 or not p[1].isdigit():
            continue
        exe = p[0].lower()
        if any(exe.startswith(n) for n in NUNCA) or int(p[1]) == os.getpid():
            continue
        nombre = next((amigable for clave, amigable in PESADOS if exe.startswith(clave)), None)
        if not nombre or _de_rawflow(ev, exe, int(p[1])):
            continue
        try:
            mb = int("".join(ch for ch in p[4] if ch.isdigit()) or 0) / 1024.0
        except ValueError:
            mb = 0.0
        d = out.setdefault(nombre, {"pids": [], "mb": 0.0})
        d["pids"].append(int(p[1]))
        d["mb"] += mb
    return out


def _ventanas(pids):
    """Ventanas principales visibles de esos procesos."""
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    pids, hallada = set(pids), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(hwnd, _):
        p = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value in pids and u32.IsWindowVisible(hwnd) and not u32.GetWindow(hwnd, 4):
            hallada.append(hwnd)
        return True
    try:
        u32.EnumWindows(cada, 0)
    except Exception:
        pass
    return hallada


def cerrar(log=print, espera_s=ESPERA_S):
    """Cierra con la X los programas pesados abiertos; DxO y Retouch4me, si siguen vivos, del todo (2-dic). Devuelve
    (cerrados, siguen)."""
    if not activo():
        return [], []
    ev = evento_rawflow()                            # (16-dic) RawFlow procesando: lo suyo no se toca
    _avisar_rawflow(ev, log)
    abiertos = pesados(ev)
    if not abiertos:
        return [], []
    import ctypes
    u32 = ctypes.windll.user32
    total_mb = sum(d["mb"] for d in abiertos.values())
    log("Liberando memoria para armar: cierro %s (%.1f GB de RAM)..." % (
        ", ".join(sorted(abiertos)), total_mb / 1024.0))
    # (2-dic, «mejora la rapidez»; MEDIDO: cada ▶ esperaba 10-12 s a DxO PureRAW, que vive en la bandeja SIN ventana:
    # la X no le llega y nunca se cerraba) solo se espera a los que tenian ventana a la que pulsarle la X
    sin_ventana = []
    for n, d in abiertos.items():
        ventanas = _ventanas(d["pids"])
        for h in ventanas:
            u32.PostMessageW(h, 0x0010, 0, 0)            # WM_CLOSE: como pulsar la X (puede pedir guardar)
        if not ventanas:
            sin_ventana.append(n)
    t0 = time.time()
    siguen = {n: d for n, d in abiertos.items() if n not in sin_ventana}
    while siguen and time.time() - t0 < espera_s:
        time.sleep(0.5)
        ahora = pesados(ev)
        siguen = {n: d for n, d in siguen.items() if n in ahora}
    # (2-dic, la persona: «que cierre por completo») DxO y Retouch4me que sigan vivos (en la bandeja o sin hacer caso a
    # la X) se terminan; los demás (Photoshop, Premiere...) pueden tener trabajo sin guardar: solo se avisa
    forzados = []
    if _dxo_activo() and any(n in _FORZABLES for n in list(siguen) + sin_ventana):
        cerrar_google_y_claude(lambda m: None, espera_s=0.0)     # todos sus procesos (también los hijos)
        quedan = pesados(ev)
        forzados = [n for n in list(siguen) + sin_ventana if n in _FORZABLES and n not in quedan]
        siguen = {n: d for n, d in siguen.items() if n not in forzados}
        sin_ventana = [n for n in sin_ventana if n not in forzados]
    cerrados = sorted(n for n in abiertos if (n not in siguen and n not in sin_ventana) or n in forzados)
    if cerrados:
        log("Cerrados para ir más rápido: %s." % ", ".join(cerrados))
    if siguen:
        log("AVISO: siguen abiertos %s (quizá piden guardar algo): ciérralos tú para que la IA vaya más rápida."
            % ", ".join(sorted(siguen)))
    if sin_ventana:
        log("AVISO: %s sigue abierto en segundo plano (en la bandeja, junto al reloj): ciérralo desde ahí para que la "
            "IA vaya más rápida." % ", ".join(sorted(sin_ventana)))
    return cerrados, sorted(siguen) + sorted(sin_ventana)


# ---- (23-nov) AL ABRIR: Google y Claude fuera del todo, y prioridad alta -------------------------------------------
# La persona (23-nov): «que cuando arranque cierre absolutamente todos los procesos Google - Claude... mejor que los
# cierre, y se dé la prioridad». Aqui SI a la fuerza: Chrome deja procesos de fondo y Claude se va a la bandeja con la X.
# Primero la X (Chrome guarda su sesion) y a los 2 s se termina lo que quede. Mismo interruptor: liberar_auto.
# (26-nov) Google YA NO: «cuando abra el programa necesito que me deje abrir Google y poder trabajar... solo cierre cosas
# como Claude o DxO o Retouch4me, aplicaciones que no son útiles, que solo quitan procesos». Chrome y Google Drive se
# quedan; fuera del todo van Claude, DxO (PureRAW, PhotoLab) y Retouch4me. (El estado sigue llamandose
# cerrar_google_claude y las funciones tambien, para no perder el ajuste guardado.)
# (26-nov, más tarde) Claude TAMPOCO: «que no se cierre Claude cuando lo abra y que me deje usar Google». Al abrir solo
# salen DxO y Retouch4me; Claude y los navegadores no se tocan nunca (NUNCA).
FUERA_AL_ABRIR = (("pureraw", "DxO PureRAW"), ("photolab", "DxO PhotoLab"), ("dxo", "DxO"),
                  ("retouch4me", "Retouch4me"))
# (2-dic, la persona, viendo «DxO PureRAW sigue abierto en segundo plano»: «que cierre por completo») DxO PureRAW 6 vive
# en la bandeja: su ventana principal está oculta y ni la X ni el aviso de cierre de Windows (WM_QUERYENDSESSION /
# WM_ENDSESSION con ENDSESSION_CLOSEAPP) lo cierran (PROBADO). Solo ESTOS (lo que la persona pidió cerrar; Ajustes
# «Cerrar DxO y Retouch») se terminan si siguen vivos tras la X. Ella eligió esto sabiendo que un antivirus por
# comportamiento puede volver a quejarse (30-nov, Kaspersky); nada más se termina a la fuerza.
_FORZABLES = {n for _, n in FUERA_AL_ABRIR}


def _terminar(pids):
    """Termina esos procesos (solo DxO y Retouch4me: _FORZABLES). Devuelve cuántos se fueron."""
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    n = 0
    for pid in pids:
        h = k32.OpenProcess(0x0001, False, int(pid))         # PROCESS_TERMINATE, solo ese
        if h:
            n += bool(k32.TerminateProcess(h, 0))
            k32.CloseHandle(h)
    return n
MOTORES = ("resolve.exe", "fuscript", "ollama", "llama-server", "ffmpeg")      # reciben prioridad alta
ALTA = 0x00000080                                # HIGH_PRIORITY_CLASS (nunca REALTIME: congela el equipo)
BAJA = 0x00004000                                # BELOW_NORMAL_PRIORITY_CLASS: el modo liviano (rendimiento.py)
NORMAL = 0x00000020                              # NORMAL_PRIORITY_CLASS
SOBRE = 0x00008000                               # ABOVE_NORMAL_PRIORITY_CLASS: la ventana del programa


def _procesos():
    """[(pid, padre, exe en minusculas)] de todo lo abierto (Toolhelp: 2 ms, sin lanzar tasklist)."""
    import ctypes
    from ctypes import wintypes

    class Entrada(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entrada)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    foto = k32.CreateToolhelp32Snapshot(0x2, 0)
    if not foto or foto == wintypes.HANDLE(-1).value:
        return []
    out, e = [], Entrada()
    e.dwSize = ctypes.sizeof(Entrada)
    try:
        sigue = k32.Process32FirstW(foto, ctypes.byref(e))
        while sigue:
            out.append((int(e.th32ProcessID), int(e.th32ParentProcessID), e.szExeFile.lower()))
            sigue = k32.Process32NextW(foto, ctypes.byref(e))
    finally:
        k32.CloseHandle(foto)
    return out


def _abrir(pid, permiso):
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    return k32, k32.OpenProcess(permiso, False, pid)


def _mis_padres(procs):
    """El programa y quien lo abrio (si se abrio desde Claude o Chrome, matarlos lo cerraria a el)."""
    padre = {p: pp for p, pp, _ in procs}
    yo, vistos = os.getpid(), set()
    while yo and yo not in vistos:
        vistos.add(yo)
        yo = padre.get(yo)
    return vistos


# (2-dic, la persona: «que de verdad cierre todos sus procesos») DxO PureRAW 6 deja vivos PureRAWv6.exe (en la bandeja,
# arranca con Windows: «--run-in-tray»), PureRAWv6_saver.exe, QtWebEngineProcess.exe y crashpad_handler.exe; Retouch4me,
# sus «Retouch4me *.exe» y elevate.exe. Dos de esos nombres los usan también Chrome y otros: por eso se reconocen por
# la CARPETA donde están instalados (y por ser hijos de uno de ellos), nunca solo por el nombre.
CARPETAS_FUERA = (("\\dxo\\", "DxO"), ("\\retouch4me", "Retouch4me"))


def _ruta_exe(pid):
    """La ruta del .exe de un proceso (en minúsculas), o "" (solo consulta: PROCESS_QUERY_LIMITED_INFORMATION)."""
    import ctypes
    from ctypes import wintypes
    k32, h = _abrir(pid, 0x1000)
    if not h:
        return ""
    try:
        k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                   ctypes.POINTER(wintypes.DWORD)]
        buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return buf.value.lower() if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k32.CloseHandle(h)


def de_google_y_claude(ev=False):
    """{nombre: [pids]} de TODOS los procesos de DxO y Retouch4me (por nombre, por su carpeta y sus hijos), sin los
    que abrieron este programa. (Se sigue llamando así para no perder el nombre de siempre.) (16-dic) Sin los de
    RawFlow mientras procesa un evento (ev: el de evento_rawflow; False = leerlo ahora)."""
    if os.name != "nt":
        return {}
    if ev is False:
        ev = evento_rawflow()
    procs = _procesos()
    mios, out = _mis_padres(procs), {}
    de, rawflow = {}, set()
    for pid, _, exe in procs:
        if pid in mios or not pid:
            continue
        nombre, ruta = next((n for clave, n in FUERA_AL_ABRIR if exe.startswith(clave)), None), None
        if not nombre and any(exe.startswith(x) for x in ("qtwebengine", "crashpad", "elevate")):
            ruta = _ruta_exe(pid)
            nombre = next((n for clave, n in CARPETAS_FUERA if clave in ruta), None)
        if nombre and _de_rawflow(ev, exe, pid, ruta):
            rawflow.add(pid)
        elif nombre:
            de[pid] = nombre
    crece = True
    while crece:                                     # los hijos (y nietos) de uno de ellos, también
        crece = False
        for pid, padre, exe in procs:
            if pid not in de and padre in de and pid not in mios and not any(exe.startswith(x) for x in NUNCA):
                if pid in rawflow or _de_rawflow(ev, exe, pid):
                    continue
                de[pid] = de[padre]
                crece = True
    for pid, nombre in de.items():
        out.setdefault(nombre, []).append(pid)
    return out


def _dxo_activo():
    """(2-dic, la persona: «dejarlo activo siempre y elimínalo») sin interruptor: siempre en Windows. Solo
    TRAILER_LIBERAR=0 (para probar sin cerrar nada) lo apaga."""
    return os.name == "nt" and os.environ.get("TRAILER_LIBERAR") != "0"


def cerrar_google_y_claude(log=print, espera_s=2.0):
    """Cierra TODOS los procesos de DxO y Retouch4me: la X primero y, lo que quede, terminado. Devuelve cuantos."""
    if not _dxo_activo():
        return 0
    ev = evento_rawflow()                            # (16-dic) RawFlow procesando: lo suyo no se toca
    _avisar_rawflow(ev, log)
    abiertos = de_google_y_claude(ev)
    if not abiertos:
        return 0
    import ctypes
    u32 = ctypes.windll.user32
    todos = [p for l in abiertos.values() for p in l]
    ventanas = _ventanas(todos)
    for h in ventanas:
        u32.PostMessageW(h, 0x0010, 0, 0)
    t0 = time.time()
    while ventanas and time.time() - t0 < espera_s and de_google_y_claude(ev):   # (2-dic) sin ventana, la X no llega:
        time.sleep(0.25)                                                       # no se espera
    # (30-nov, un usuario con Kaspersky: «Trojan.Win32.Generic» por COMPORTAMIENTO; la persona: «previene que los
    # antivirus salten alarmas») terminar a la fuerza procesos de OTROS programas es lo que hace un troyano: solo se
    # les pide cerrar con la X. (2-dic, la persona: «que cierre por completo») EXCEPTO DxO y Retouch4me (esta lista,
    # _FORZABLES): lo que de ellos siga vivo tras la X (DxO PureRAW en la bandeja no le hace caso) se termina.
    quedan = de_google_y_claude(ev)
    if quedan:
        _terminar([p for l in quedan.values() for p in l])
        t1 = time.time()
        while time.time() - t1 < 2.0 and de_google_y_claude(ev):
            time.sleep(0.1)
    quedan = de_google_y_claude(ev)
    no = sum(len(l) for l in quedan.values())
    log("Cerrados del todo para ir más rápido: %s (%d procesos%s)." % (
        ", ".join(sorted(abiertos)), len(todos) - no,
        "; no se dejaron cerrar %s (¿abiertos como administrador?)" % ", ".join(sorted(quedan)) if no else ""))
    return len(todos) - no


DAVINCI = ("resolve.exe", "fuscript")            # (2-dic) DaVinci, aunque no lo haya abierto el programa
PROPIOS = MOTORES + ("python", "trailerautomatico", "motor_", "servidor_")   # lo que abre el programa: sus IAs y ffmpeg
_seguir = {"hilo": None, "hasta": 0.0}


ARMANDO = {"si": False}                          # (3-dic) lo pone motor.armar_todo mientras arma o renderiza


def prioridad(log=None, trabajando=True):
    """Prioridad ALTA para el programa, DaVinci y todo lo que el programa abre (ffmpeg, sus IA). Devuelve lo subido.
    (2-dic, la persona: «dejalo activo siempre y que de verdad funcione y elimina ese botón») Sin interruptor: siempre.
    Antes solo subía al programa («Prioridad alta: el programa.»): DaVinci quedaba en Normal (30-nov, por el antivirus)
    y ffmpeg y las IA que se abrían DESPUÉS de empezar se quedaban en «por encima de lo normal». Ahora DaVinci también y,
    mientras dura el armado, se repasa cada 20 s (seguir_prioridad). Un equipo liviano (rendimiento.liviano: el usuario
    con la RTX 4050 que no podía ni mover el mouse) sigue con todo por DEBAJO de lo normal.
    (3-dic, la persona: «va muy trabado todo mi Windows cuando abro el programa… no puedo abrir Google»; MEDIDO: la
    ventana y DaVinci en ALTA desde que se abría el programa, sin armar nada, por delante de Chrome y el Explorador)
    trabajando=False (al abrir): la ventana va «por encima de lo normal» (nunca ALTA: anima a 60 c/s todo el tiempo) y
    DaVinci queda en Normal; ALTA solo para el proceso del armado, DaVinci y lo pesado MIENTRAS se arma o renderiza
    (seguir_prioridad); al terminar, normal_otra_vez()."""
    try:                                    # (30-nov, revision) el modo liviano se aplica SIEMPRE al empezar (tambien en
        import rendimiento                  # Mac, que sale aqui abajo)
        if rendimiento.liviano():
            rendimiento.aplicar(log)
    except Exception:
        pass
    if os.name != "nt" or os.environ.get("TRAILER_PRIORIDAD") == "0":
        return []
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    clase = ALTA
    try:
        import rendimiento
        if rendimiento.liviano():
            clase = BAJA
    except Exception:
        pass
    # (3-dic, la persona: «debe tener prioridad alta el programa para que vaya siempre fluido sin limitaciones») la
    # VENTANA va en ALTA siempre (gasta poco: así nunca espera detrás de otro programa); lo pesado (DaVinci, ffmpeg,
    # las IA) solo en ALTA mientras se ARMA. MEDIDO en el registro: el preanálisis (al soltar material, sin armar) subía
    # a ALTA a DaVinci y a sus ffmpeg cuando la IA arrancaba (vision_ia llamaba prioridad()): eso trababa Windows.
    ventana = "--trabajo" not in sys.argv and "--mcp" not in sys.argv     # el proceso de la ventana
    if trabajando and not ventana and not ARMANDO["si"]:
        trabajando = False                               # el preanálisis u otro trabajo suelto: nada en ALTA
        log = None
    # (7-dic, la persona: «no me gusta que ponga al 100 el cpu… se siente trabado el programa») el armado ya NO sube a
    # ALTA a sí mismo, a DaVinci ni a sus ffmpeg / IA: con todo el procesador en ALTA, Windows y la ventana se quedaban
    # sin turno. Ahora el armado va en Normal, lo que lanza por debajo de lo normal y todo con tope de procesador
    # (rendimiento.tope_cpu, trabajo_aparte); DaVinci, en Normal. TRAILER_ARMADO_ALTA=1 vuelve a lo de antes.
    if trabajando and not ventana and clase == ALTA and os.environ.get("TRAILER_ARMADO_ALTA") != "1":
        k32.SetPriorityClass(k32.GetCurrentProcess(), NORMAL)
        normal_otra_vez()
        if log:
            pc = 0
            try:
                import rendimiento
                pc = rendimiento._tope["pc"]
            except Exception:
                pass
            log("Prioridad: el armado en normal%s; DaVinci en normal; la ventana en alta."
                % (" con tope de procesador del %d %%" % pc if pc else ""))
        return []
    if not trabajando or ventana:
        if clase == ALTA:
            k32.SetPriorityClass(k32.GetCurrentProcess(), ALTA if ventana else NORMAL)
        if not trabajando and clase == ALTA and not ARMANDO["si"]:
            normal_otra_vez()                            # DaVinci, si quedó en ALTA de un armado de antes
        if log and not trabajando:
            log("Prioridad: la ventana en alta; DaVinci y lo pesado en alta solo al armar.")
        return []                                        # (la ventana no sube a nadie: lo hace el proceso del armado)
    hechos = ["el programa"] if clase == ALTA and not ventana and k32.SetPriorityClass(k32.GetCurrentProcess(), ALTA)         else []
    procs = _procesos()
    mios, crece = {os.getpid()}, True
    while crece:                                         # hijos, nietos... (ffmpeg pasa a veces por un lanzador)
        antes = len(mios)
        mios |= {pid for pid, padre, _ in procs if padre in mios}
        crece = len(mios) > antes
    for pid, padre, exe in procs:
        if pid == os.getpid():
            continue
        es_davinci = exe.startswith(DAVINCI)
        if not (es_davinci or (pid in mios and exe.startswith(PROPIOS))):
            continue
        if clase == BAJA and es_davinci:
            continue                                     # (30-nov) en el liviano DaVinci no se baja: la persona
        #                                                  trabaja en el (solo lo pesado del programa)
        k, h = _abrir(pid, 0x0200 | 0x1000)              # PROCESS_SET_INFORMATION + consultar
        if h:
            try:
                # el registro dice todo lo que queda en esa prioridad (también lo que ya lo estaba)
                if (k.GetPriorityClass(h) == clase or k.SetPriorityClass(h, clase)) and exe not in hechos:
                    hechos.append(exe)
            finally:
                k.CloseHandle(h)
    if log and hechos:
        log("%s: %s." % ("Prioridad alta" if clase == ALTA else "Por debajo de lo normal (modo liviano)",
                         ", ".join(hechos)))
    return hechos


def seguir_prioridad(segundos=6 * 3600):
    """(2-dic) Mientras dura el armado, cada 20 s: lo que se abrió después (ffmpeg, las IA, DaVinci reabierto) también
    va en prioridad alta. Un hilo por proceso; parar_prioridad() lo apaga."""
    _seguir["hasta"] = time.time() + segundos
    h = _seguir["hilo"]
    if h is not None and h.is_alive():
        return
    import threading

    def correr():
        while time.time() < _seguir["hasta"]:
            time.sleep(20)
            if time.time() >= _seguir["hasta"]:
                break
            try:
                prioridad(None)
            except Exception:
                pass
    _seguir["hilo"] = threading.Thread(target=correr, name="prioridad", daemon=True)
    _seguir["hilo"].start()


def parar_prioridad():
    _seguir["hasta"] = 0.0
    try:
        normal_otra_vez()
    except Exception:
        pass


def normal_otra_vez():
    """(3-dic) Al terminar (o al abrir): DaVinci vuelve a prioridad Normal si estaba en ALTA (la persona sigue trabajando
    en él y en el resto de Windows). Lo que no está en ALTA no se toca."""
    if os.name != "nt" or os.environ.get("TRAILER_PRIORIDAD") == "0":
        return 0
    n = 0
    for pid, _, exe in _procesos():
        if not exe.startswith(DAVINCI):
            continue
        k, h = _abrir(pid, 0x0200 | 0x1000)
        if h:
            try:
                if k.GetPriorityClass(h) == ALTA and k.SetPriorityClass(h, NORMAL):
                    n += 1
            finally:
                k.CloseHandle(h)
    return n


def al_abrir(log=print, trabajando=True):
    """Al abrir el programa (trabajando=False) y al empezar a armar (en un hilo, nunca en el de la ventana)."""
    n = 0
    try:
        n = cerrar_google_y_claude(log)
    except Exception as ex:
        log("Aviso: no se pudo cerrar Google/Claude (%s)" % ex)
    try:
        prioridad(log, trabajando)
    except Exception as ex:
        log("Aviso: no se pudo subir la prioridad (%s)" % ex)
    if not trabajando:                           # (1.9.96) la ventana, primero en la tarjeta de video (la IA, abajo)
        try:
            import rendimiento
            rendimiento.gpu_prioridad(rendimiento.GPU_ALTA, log)
        except Exception:
            pass
    return n


if __name__ == "__main__":                       # python liberar.py: que cerraria (sin cerrar nada)
    for n, d in sorted(pesados().items()):
        print("%-20s %d procesos  %.0f MB" % (n, len(d["pids"]), d["mb"]))
    for n, l in sorted(de_google_y_claude().items()):
        print("%-20s %d procesos  (al abrir, a la fuerza)" % (n, len(l)))

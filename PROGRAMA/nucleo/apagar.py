# -*- coding: utf-8 -*-
"""
apagar.py - Al cerrar el programa se cierra TODO lo suyo: la IA local (Gemma / Ollama propio y sus procesos), el
armado aparte, el vigía de DaVinci, el oído (earshot) y los ffmpeg. Y lo que quedó de una vez anterior (un cierre a la
fuerza, una caída) se recoge al abrir.

La persona (29-nov): «sigue teniendo problemas al cerrar; debería cerrar todo, incluso las IA locales, todo lo que es
relacionado al programa». VISTO: los apagados de la IA iban en atexit (no corren si se sale con os._exit o si el
programa se cae) y matar «ollama serve» dejaba vivo a su hijo, el que tiene el modelo en la memoria de video.

- anotar(pid, que): cada proceso largo que arranca el programa (o su armado aparte) queda en DATOS/apagar/procesos.json
  con su hora de creación (un pid reusado por otro programa no se confunde) y el programa al que pertenece (dueño).
- todo(): al cerrar. Descarga los modelos de la IA de la memoria de video (también del Ollama de la persona: ese no se
  cierra, solo suelta) y termina lo anotado y todos los descendientes del programa cuyo ejecutable es nuestro
  (NUESTROS). Nunca DaVinci, ni Explorer, ni el instalador de una actualización, ni Google ni Claude.
- restos(): al abrir. Lo anotado por un programa que ya no existe y sigue vivo, fuera.
"""
import os
import sys
import json
import time
import threading

import rutas

NUESTROS = ("trailerautomatico", "python", "pythonw", "ffmpeg", "ffprobe", "ollama", "llama", "earshot")
NUNCA = ("resolve", "explorer", "instalar", "actualizar", "powershell", "pwsh", "chrome", "claude", "cmd", "conhost")
CARPETA = os.path.join(rutas.DATOS, "apagar")
ARCHIVO = os.path.join(CARPETA, "procesos.json")
_candado = threading.Lock()


def dueno():
    """El programa al que pertenece este proceso (el armado aparte hereda el de la ventana)."""
    try:
        return int(os.environ.get("TRAILER_DUENO") or os.getpid())
    except ValueError:
        return os.getpid()


# --------------------------------------------------------------------------------------------- procesos (Windows)
def _procesos():
    """{pid: (padre, exe en minúsculas)} de todos los procesos."""
    out = {}
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD),
                        ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        h = k.CreateToolhelp32Snapshot(0x2, 0)
        if not h or h == wintypes.HANDLE(-1).value:
            return out
        try:
            e = PE()
            e.dwSize = ctypes.sizeof(PE)
            ok = k.Process32FirstW(h, ctypes.byref(e))
            while ok:
                out[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile.lower())
                ok = k.Process32NextW(h, ctypes.byref(e))
        finally:
            k.CloseHandle(h)
        return out
    try:
        import subprocess
        r = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,comm="], capture_output=True, text=True, errors="replace", timeout=5)
        for linea in r.stdout.splitlines():
            partes = linea.split(None, 2)
            if len(partes) == 3 and partes[0].isdigit() and partes[1].isdigit():
                out[int(partes[0])] = (int(partes[1]), os.path.basename(partes[2]).lower())
    except Exception:
        pass
    return out


def _creado(pid):
    """Hora de creación del proceso (para no confundirlo con otro que reusó el pid), o None si no existe."""
    if os.name != "nt":
        # (17-dic, auditoría) en Mac devolvía 0,0 para CUALQUIER proceso vivo: tras un reinicio, el número anotado de un
        # proceso nuestro que ya no existe podía ser el de otro programa y «restos» lo terminaba. La hora de arranque
        # que da ps (al segundo, siempre igual para el mismo proceso) los distingue
        try:
            os.kill(pid, 0)
        except OSError:
            return None
        try:
            import subprocess
            r = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True, text=True,
                               errors="replace", timeout=5)
            return r.stdout.strip() or None
        except Exception:
            return None
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)                 # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        c, e, kk, u = (wintypes.FILETIME() for _ in range(4))
        codigo = wintypes.DWORD()
        if k.GetExitCodeProcess(h, ctypes.byref(codigo)) and codigo.value != 259:     # ya terminó
            return None
        if not k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kk), ctypes.byref(u)):
            return None
        return float(c.dwHighDateTime << 32 | c.dwLowDateTime)
    finally:
        k.CloseHandle(h)


def _terminar(pid):
    if pid == os.getpid():
        return False
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x0001, False, pid)             # PROCESS_TERMINATE
        if not h:
            return False
        try:
            return bool(k.TerminateProcess(h, 1))
        finally:
            k.CloseHandle(h)
    try:
        import signal
        os.kill(pid, signal.SIGKILL)
        return True
    except OSError:
        return False


def _nuestro(exe):
    return exe.startswith(NUESTROS) and not exe.startswith(NUNCA)


# --------------------------------------------------------------------------------------------- lo anotado
def _leer():
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _escribir(lista):
    try:
        os.makedirs(CARPETA, exist_ok=True)
        tmp = ARCHIVO + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(lista, f)
        os.replace(tmp, ARCHIVO)
    except OSError:
        pass


def anotar(pid, que=""):
    """Un proceso que el programa arrancó y que debe irse con él."""
    try:
        pid = int(pid)
        c = _creado(pid)
        if c is None:
            return
        due = dueno()
        with _candado:
            lista = [x for x in _leer() if _creado(x.get("pid", 0)) == x.get("creado")]     # los muertos, fuera
            lista.append({"pid": pid, "creado": c, "que": str(que)[:60], "dueno": due, "dueno_creado": _creado(due)})
            _escribir(lista)
    except Exception:
        pass


def _vivos_de(lista, pids_dueno):
    """De lo anotado: lo que sigue vivo (mismo proceso) y es de alguno de esos programas."""
    return [x["pid"] for x in lista if x.get("dueno") in pids_dueno and _creado(x.get("pid", 0)) == x.get("creado")]


def _arbol(raices, procs):
    """Las raíces y sus descendientes NUESTROS (por el padre de cada proceso). No se entra en lo ajeno: si el programa
    abrió DaVinci, ni DaVinci ni lo que DaVinci abra son de aquí."""
    hijos = {}
    for pid, (padre, _exe) in procs.items():
        hijos.setdefault(padre, []).append(pid)
    vistos, pila = set(), list(raices)
    while pila:
        p = pila.pop()
        if p in vistos:
            continue
        vistos.add(p)
        pila += [h for h in hijos.get(p, []) if _nuestro(procs.get(h, (0, ""))[1])]
    return vistos


def matar_arbol(pid):
    """Termina ese proceso y sus descendientes nuestros (p. ej. «ollama serve» y el que tiene el modelo cargado)."""
    procs = _procesos()
    n = 0
    for p in sorted(_arbol([pid], procs) - {os.getpid()}, reverse=True):
        exe = procs.get(p, (0, ""))[1]
        if p == pid or _nuestro(exe):
            n += _terminar(p)
    return n


# --------------------------------------------------------------------------------------------- la IA
def soltar_ia(espera=3.0):
    """Que la IA local suelte la memoria de video: keep_alive 0 a cada modelo cargado en cada servidor que conoce el
    programa (también el Ollama de la persona, que NO se cierra). Como mucho `espera` segundos."""
    try:
        import vision_ia
    except Exception:
        return 0
    import urllib.request
    bases = {vision_ia.URL, "http://127.0.0.1:%d" % vision_ia.PUERTO_PROPIO,
             vision_ia.url_gemma()}
    hechos = []

    def uno(base):
        try:
            with urllib.request.urlopen(base + "/api/ps", timeout=1.5) as r:
                modelos = json.loads(r.read().decode("utf-8")).get("models") or []
            for m in modelos:
                nombre = m.get("name") or m.get("model")
                if not nombre:
                    continue
                q = urllib.request.Request(base + "/api/generate", data=json.dumps(
                    {"model": nombre, "prompt": "", "keep_alive": 0}).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(q, timeout=espera):
                    hechos.append(nombre)
        except Exception:
            pass
    hilos = [threading.Thread(target=uno, args=(b,), daemon=True) for b in bases]
    for h in hilos:
        h.start()
    fin = time.time() + espera
    for h in hilos:
        h.join(max(0.0, fin - time.time()))
    return len(hechos)


def cerrar_ia(log=None):
    """(4-dic, la persona: «cuando esté renderizando quita todas las IA locales... que solo trabaje el renderizado»)
    Antes del render: la IA suelta la memoria de video y se CIERRAN los servidores de IA que arrancó el programa (Gemma,
    nuestro Ollama, el motor CLIP...), los de la ventana y los del armado (anotados «IA: ...»). El Ollama de la persona
    solo suelta su modelo. Si después hace falta (la revisión con IA del video final), cada uno se vuelve a abrir solo.
    Devuelve cuántos procesos cerró. (4-dic) Primero se cierran (cerrar suelta su memoria al instante; pedirles que
    descarguen el modelo tardaba hasta 5,7 s) y después solo queda pedírselo al Ollama de la persona."""
    with _candado:
        lista = _leer()
    n = 0
    for x in lista:
        if str(x.get("que", "")).startswith("IA:") and _creado(x.get("pid", 0)) == x.get("creado"):
            n += matar_arbol(x["pid"])
    soltar_ia(espera=2.0)
    if n and log:
        log("Para el render: %d proceso(s) de la IA local cerrados; DaVinci tiene la tarjeta y el procesador para él solo." % n)
    return n


# --------------------------------------------------------------------------------------------- al cerrar / al abrir
_hecho = {"todo": False}


def todo(log=None):
    """Al cerrar: la IA suelta la memoria de video y se termina todo lo del programa (lo anotado y los descendientes
    nuestros). Se puede llamar varias veces (solo hace algo la primera)."""
    if _hecho["todo"]:
        return 0
    _hecho["todo"] = True
    t0 = time.time()
    modelos = soltar_ia()
    procs = _procesos()
    with _candado:
        lista = _leer()
        anotados = _vivos_de(lista, {os.getpid(), dueno()})
        _escribir([x for x in lista if x.get("dueno") not in (os.getpid(), dueno())])
    fuera = set()
    for p in _arbol([os.getpid()] + anotados, procs) - {os.getpid()}:
        exe = procs.get(p, (0, ""))[1]
        if p in anotados or _nuestro(exe):
            fuera.add(p)
    n = sum(_terminar(p) for p in sorted(fuera, reverse=True))
    if log:
        log("Cierre: %d proceso(s) del programa cerrados y %d modelo(s) de la IA descargados en %.1f s."
            % (n, modelos, time.time() - t0))
    return n


def restos(log=None):
    """Al abrir: lo que dejó un programa que ya no existe (se cerró a la fuerza o se cayó) y sigue vivo."""
    try:
        with _candado:
            lista = _leer()
            if not lista:
                return 0
            muertos = {x.get("dueno") for x in lista if _creado(x.get("dueno", 0)) != x.get("dueno_creado")}
            vivos = _vivos_de(lista, muertos)
            _escribir([x for x in lista if x.get("dueno") not in muertos])
        n = sum(matar_arbol(p) for p in vivos)
        if n and log:
            log("Al abrir: %d proceso(s) que quedaron de la vez anterior (IA, armado, oído) cerrados." % n)
        return n
    except Exception:
        return 0


if __name__ == "__main__":                       # python apagar.py: qué está anotado y si sigue vivo
    for x in _leer():
        print(x, "VIVO" if _creado(x.get("pid", 0)) == x.get("creado") else "muerto")

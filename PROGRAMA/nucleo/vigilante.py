"""vigilante.py - (2-dic) Lo que se traba se reinicia solo y sigue.

La persona (2-dic): «si se traba y no responde en 10 o 20 segundos reinicia, y hazlo 0 procesos de espera, datos más
reales». DaVinci ya tiene su vigía aparte (vigia_davinci.py: 20 s sin contestar). Aquí lo nuestro: un ffmpeg (masterizar,
revisar) se mira por su AVANCE REAL —segundos de procesador y bytes leídos/escritos del proceso (Windows: GetProcessTimes /
GetProcessIoCounters, sin PowerShell)— y no por el reloj: un proceso largo que trabaja nunca se corta; uno que en
QUIETO_S no usa procesador ni disco está trabado, se termina (es NUESTRO, nunca otro programa) y se lanza otra vez.
Cada reinicio queda en el registro con «VIGILANTE:». TRAILER_QUIETO_S cambia los 20 s.
"""
import os
import subprocess
import threading
import time

QUIETO_S = float(os.environ.get("TRAILER_QUIETO_S", 20))
MIRAR_S = 0.5
CPU_MIN_S = 0.05            # menos de esto de procesador en QUIETO_S (y nada de disco) = parado
DISCO_MIN = 64 * 1024       # bytes

REINICIOS = []              # (hora, qué, motivo): para las pruebas y para avance.py


def anotar(msg):
    """Al registro del programa (también desde un hilo o con la ventana ocupada)."""
    try:
        import registro
        if registro._log.handlers:             # en un proceso sin registro.preparar() iría a ninguna parte
            registro.info(msg)
            return
    except Exception:
        pass
    try:
        import rutas
        with open(os.path.join(rutas.DATOS, "registro", "registro.log"), "a", encoding="utf-8") as f:
            f.write("%s  INFO    %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def actividad(pid):
    """(segundos de procesador, bytes de disco) del proceso, o (None, None) si no se puede saber (Mac)."""
    try:
        import vigia_davinci as vd
        cpu, _vida = vd._tiempos(pid)
        return cpu, vd._disco(pid)
    except Exception:
        return None, None


class Mirada:
    """Lleva la cuenta de si un proceso avanza. quieto() = segundos seguidos sin procesador ni disco. cpu_por_s: para
    un programa que nunca está del todo quieto (DaVinci con su ventana gasta algo siempre), cuánto procesador por segundo
    cuenta como trabajar (0,25 = un cuarto de núcleo: el cuelgue de DaVinci del 18-nov gastaba 0,16); disco_por_s igual, en bytes."""

    def __init__(self, pid, cpu_por_s=0.0, disco_por_s=0.0):
        self.pid, self.cpu_por_s, self.disco_por_s = pid, cpu_por_s, disco_por_s
        self.cpu, self.io = actividad(pid)
        self.desde = time.time()

    def quieto(self):
        cpu, io = actividad(self.pid)
        if cpu is None and io is None:
            return 0.0                             # no se puede medir: nunca se da por trabado
        dt = max(1e-3, time.time() - self.desde)
        mueve = (cpu is not None and self.cpu is not None and
                 cpu - self.cpu >= max(CPU_MIN_S, self.cpu_por_s * dt)) or                 (io is not None and self.io is not None and io - self.io >= max(DISCO_MIN, self.disco_por_s * dt))
        if mueve or self.cpu is None:
            self.cpu, self.io, self.desde = cpu, io, time.time()
            return 0.0
        return dt


def _matar(proc):
    try:
        __import__("apagar").matar_arbol(proc.pid)
    except Exception:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(5)
    except Exception:
        pass


def correr(cmd, que="ffmpeg", quieto_s=None, intentos=3, timeout=3600, **kw):
    """Como subprocess.run(cmd, capture_output=True, text=True, ...), vigilado: si el proceso pasa quieto_s sin usar
    procesador ni disco, se termina y se corre otra vez (hasta `intentos`). Devuelve el CompletedProcess del último
    intento; si todos se trabaron, lanza TimeoutError."""
    quieto_s = QUIETO_S if quieto_s is None else quieto_s
    kw.setdefault("stdin", subprocess.DEVNULL)
    kw.setdefault("stdout", subprocess.PIPE)
    kw.setdefault("stderr", subprocess.PIPE)
    try:
        import rutas
        kw.setdefault("creationflags", rutas.SIN_VENTANA)
    except Exception:
        pass
    for k in range(1, intentos + 1):
        t0 = time.time()
        proc = subprocess.Popen(cmd, **kw)
        salida = {}

        def leer():
            salida["o"], salida["e"] = proc.communicate()
        hilo = threading.Thread(target=leer, daemon=True, name="vigilante_" + que)
        hilo.start()
        mirada, trabado = Mirada(proc.pid), ""
        while hilo.is_alive():
            hilo.join(MIRAR_S)
            if not hilo.is_alive():
                break
            q = mirada.quieto()
            if q >= quieto_s:
                trabado = "%.0f s sin procesador ni disco" % q
            elif time.time() - t0 > timeout:
                trabado = "pasó su tope de %.0f s" % timeout
            if trabado:
                _matar(proc)
                hilo.join(10)
                break
        if not trabado:
            return subprocess.CompletedProcess(cmd, proc.returncode, salida.get("o"), salida.get("e"))
        REINICIOS.append((time.time(), que, trabado))
        anotar("VIGILANTE: %s se trabó (%s): %s (intento %d de %d)." % (
            que, trabado, "lo reinicio y sigue donde iba" if k < intentos else "me rindo", k, intentos))
    raise TimeoutError("%s se trabó %d veces seguidas" % (que, intentos))


class Varias:
    """(22-dic, mejora 2631) Una Mirada por cada Resolve.exe: DaVinci 21 renderiza en OTRO proceso (Resolve.exe -bgr) que
    nace después de la orden, y el de la ventana se queda quieto. quieto() = segundos seguidos sin que trabaje NINGUNO."""
    MIRA_S = 10.0             # cada cuánto se busca, con todos quietos, si nació otro

    def __init__(self, pids, listar, vive):
        self.listar, self.vive, self.visto = listar, vive, time.time()
        self.miradas = {p: self._mirada(p) for p in pids}

    @staticmethod
    def _mirada(pid):
        return Mirada(pid, cpu_por_s=0.25, disco_por_s=1e6)

    def quieto(self):
        q = {p: m.quieto() for p, m in self.miradas.items()}
        for p in [p for p, s in q.items() if s == 0.0 and not self.vive(p)]:     # el que ya se cerró no cuenta
            del self.miradas[p], q[p]
        menos = min(q.values()) if q else 0.0
        if (menos > 0.0 or not q) and time.time() - self.visto > self.MIRA_S:
            self.visto = time.time()
            nuevos = [p for p in self.listar() if p not in self.miradas]
            self.miradas.update((p, self._mirada(p)) for p in nuevos)
            if nuevos:
                return 0.0
        return menos


def quieto_davinci(mirada=None):
    """Para el render: una Mirada sobre Resolve.exe (o None si no está o no se puede medir)."""
    if mirada is not None:
        return mirada
    try:
        import vigia_davinci as vd
        pids = vd._pids()
        try:
            import mejoras
            if pids and mejoras.activa(2631):
                return Varias(pids, vd._pids, vd._vive)
        except ImportError:
            pass
        return Mirada(pids[0], cpu_por_s=0.25, disco_por_s=1e6) if pids else None
    except Exception:
        return None

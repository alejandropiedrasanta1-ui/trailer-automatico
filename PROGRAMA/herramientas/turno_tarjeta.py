# -*- coding: utf-8 -*-
"""turno_tarjeta.py - El TURNO de la tarjeta de video y de DaVinci entre varias sesiones que prueban a la vez (22-dic).

En esta PC hay UNA tarjeta de 16 GB: dos pruebas con la IA grande a la vez no caben, y ninguna puede correr mientras el
programa de la persona analiza, arma o renderiza (ni con RawFlow o Retouch4me trabajando). Antes de usarla se pide el
turno; al terminar, se suelta.

    python PROGRAMA/herramientas/turno_tarjeta.py estado
    python PROGRAMA/herramientas/turno_tarjeta.py esperar <quién> [minutos que la usará=15] [--plazo 60] [--libre 11]
                                    espera a que esté libre (a lo sumo `plazo` min) y la aparta; sale con 0 si la tiene
    python PROGRAMA/herramientas/turno_tarjeta.py soltar <quién>
    python PROGRAMA/herramientas/turno_tarjeta.py correr <quién> <minutos> [--plazo 60] [--libre 11] -- <orden …>
                                    espera el turno, corre la orden y lo suelta. Si la persona empieza a trabajar o se
                                    acaban los minutos, corta la orden (con todo lo que abrió) y sale con 4

Desde un script: turno_tarjeta.persona_trabaja() dice, sin esperar, si el programa de la persona empezó (entonces la
prueba para y suelta el turno). Un turno vencido (pasaron sus minutos) lo puede tomar otro. El turno vive en
DATOS del código (PROGRAMA/datos/turno_tarjeta.json, fuera de git). Los que esperan hacen fila (turno_tarjeta_fila/, un
archivo por sesión con su hora de llegada, que se renueva mientras espera): pasa primero el que llegó primero. Lo que la
persona acaba de pedir y está esperando va delante de las pruebas de fondo: `delante <quién>`, estando ya en la fila (una
vez y para un turno corto; no quita el turno a quien lo tiene). `aviso <texto>`: lo que todos deben saber antes de medir
(sale al pedir turno y en `estado`, un día); `aviso` solo, lo quita.
"""
import json
import os
import subprocess
import sys
import time

RUTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos", "turno_tarjeta.json")
FILA = os.path.join(os.path.dirname(RUTA), "turno_tarjeta_fila")
MINUTOS, PLAZO_MIN, LIBRE_GB, USO_MAX = 15, 60, 11.0, 35
AVISO = os.path.join(os.path.dirname(RUTA), "turno_tarjeta_aviso.txt")
LATIDO_S = 45                 # un sitio en la fila sin renovar en este tiempo ya no cuenta (su sesión dejó de esperar)
# programa -> % de un núcleo desde el que está TRABAJANDO (22-dic, MEDIDO: la ventana de RawFlow abierta y quieta gasta
# 24-42 % de un núcleo en su animación y nada de tarjeta; trabajando ocupa varios núcleos y abre Retouch4me)
PESADOS = {"retouch4me": 25, "rawflow": 130, "dxo.photolab": 60, "dxo photolab": 60}
SIN_VENTANA = 0x08000000 if os.name == "nt" else 0


def _leer():
    try:
        with open(RUTA, encoding="utf-8") as f:
            t = json.load(f)
        return t if float(t.get("hasta") or 0) > time.time() else None
    except (OSError, ValueError):
        return None


def _tarjeta():
    """(GB libres, uso en %) de la NVIDIA, o (None, None)."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total,memory.used,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20,
                           creationflags=SIN_VENTANA).stdout.splitlines()[0].split(",")
        return (float(r[0]) - float(r[1])) / 1024.0, float(r[2])
    except Exception:
        return None, None


def _acabo(pid):
    """True si ese proceso YA terminó aunque Windows lo siga listando. (25-dic: con 62 procesos que un controlador no soltaba hasta
    reiniciar, uno del programa tuvo parada la fila 25 min; psutil los da por vivos)"""
    if sys.platform != "win32":
        return False
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k.OpenProcess(0x1000, False, int(pid))               # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 87                 # 87: ya no hay tal proceso; 5: hay, pero no deja mirar
    try:
        cod = ctypes.c_ulong()
        return bool(k.GetExitCodeProcess(h, ctypes.byref(cod))) and cod.value != 259      # STILL_ACTIVE
    finally:
        k.CloseHandle(h)


def _de_prueba(p):
    """(29-dic, PASÓ: un armado de prueba con el programa instalado se cortó a sí mismo) El instalado, con los datos en otra carpeta: no es la persona."""
    try:
        return bool(p.environ().get("TRAILER_DATOS"))
    except Exception:
        return False


def persona_trabaja():
    """'' si el programa de la persona está quieto; si no, qué hace (analiza, arma, renderiza u otro programa pesado)."""
    try:
        import psutil
    except ImportError:
        return ""
    for p in psutil.process_iter(["name", "cmdline", "cpu_times"]):
        n = str(p.info.get("name") or "").lower()
        c = " ".join(p.info.get("cmdline") or [])
        if n == "trailerautomatico.exe" and "--trabajo" in c and not _de_prueba(p) and not _acabo(p.pid):
            return "el programa de la persona está trabajando (pid %d)" % p.pid
        tope = next((t for x, t in PESADOS.items() if n.startswith(x)), None)
        if tope is not None:
            try:
                if p.cpu_percent(0.6) > tope:
                    return "%s está trabajando (pid %d)" % (p.info["name"], p.pid)
            except Exception:
                pass
    return ""


def _fila():
    """[(hora de llegada, quién, GB libres que pide)] de los que esperan ahora, del primero al último."""
    r = []
    try:
        for n in os.listdir(FILA):
            ruta = os.path.join(FILA, n)
            try:
                if time.time() - os.path.getmtime(ruta) <= LATIDO_S:
                    with open(ruta, encoding="utf-8") as f:
                        d = json.load(f)
                    r.append((float(d["llego"]), str(d["quien"]), float(d.get("libre") or LIBRE_GB)))
            except (OSError, ValueError, KeyError):
                continue
    except OSError:
        pass
    return sorted(r)


def _mi_sitio(quien):
    return os.path.join(FILA, "".join(c if c.isalnum() or c in "-_" else "_" for c in str(quien)) + ".json")


def _en_fila(quien, libre_gb=LIBRE_GB):
    """Se pone en la fila, o renueva su sitio (con la hora de llegada que tenía)."""
    ruta = _mi_sitio(quien)
    try:
        if any(x[1] == quien for x in _fila()):
            os.utime(ruta, None)
            return
        os.makedirs(FILA, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump({"quien": quien, "llego": time.time(), "libre": libre_gb}, f, ensure_ascii=False)
    except OSError:
        pass


def delante(quien):
    """Lo que la persona acaba de pedir pasa al primer sitio de la fila (quien ya tiene el turno, lo termina)."""
    ruta = _mi_sitio(quien)
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        d["llego"] = min([x[0] for x in _fila()] + [time.time()]) - 1.0
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
        return True
    except (OSError, ValueError):
        return False


def _salir_fila(quien):
    try:
        os.remove(_mi_sitio(quien))
    except OSError:
        pass


def _porque_no(quien, libre_gb):
    t = _leer()
    if t and t.get("quien") != quien:
        return "la tiene «%s» hasta las %s" % (t.get("quien"), time.strftime("%H:%M", time.localtime(t["hasta"])))
    if not t:
        fila = _fila()
        yo = next((k for k, x in enumerate(fila) if x[1] == quien), len(fila))
        if yo:                                   # quien pide más memoria de la que hay ahora no tapa a los de atrás
            hay = _tarjeta()[0]
            antes = [x[1] for x in fila[:yo] if hay is None or x[2] <= hay]
            if antes:
                return "van antes: %s" % ", ".join(antes)
    x = persona_trabaja()
    if x:
        return x
    if t:                                        # ya es mía: renovar no pide sitio libre (lo que ocupa es mío)
        return ""
    libre, uso = _tarjeta()
    if libre is not None and libre < libre_gb:
        return "solo %.1f GB de video libres (pide %.0f)" % (libre, libre_gb)
    if uso is not None and uso > USO_MAX:
        return "la tarjeta va al %.0f %%" % uso
    return ""


def tomar(quien, minutos=MINUTOS, libre_gb=LIBRE_GB):
    """True si el turno queda a nombre de `quien`."""
    if _porque_no(quien, libre_gb):
        return False
    os.makedirs(os.path.dirname(RUTA), exist_ok=True)
    if _leer() is None:                          # vencido o suelto: se quita y lo crea UNO solo (O_EXCL)
        try:
            os.remove(RUTA)
        except OSError:
            pass
        try:
            fd = os.open(RUTA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except OSError:
            return False
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"quien": quien, "desde": time.time(), "hasta": time.time() + 60.0 * minutos}, f, ensure_ascii=False)
        return True
    t = _leer() or {}
    if t.get("quien") != quien:
        return False
    with open(RUTA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dict(t, hasta=time.time() + 60.0 * minutos), f, ensure_ascii=False)
    os.replace(RUTA + ".tmp", RUTA)
    return True


def _avisar():
    """Lo que todos los chats deben saber antes de medir (`aviso <texto>`): se dice al pedir turno y en `estado`, un día.
    (22-dic, VISTO: la persona movió los videos del evento y dos pruebas midieron cuadros vacíos sin un solo error.)"""
    try:
        if time.time() - os.path.getmtime(AVISO) < 24 * 3600:
            with open(AVISO, encoding="utf-8") as f:
                print("AVISO para todos: %s" % f.read().strip(), flush=True)
    except OSError:
        pass


def esperar(quien, minutos=MINUTOS, plazo_min=PLAZO_MIN, libre_gb=LIBRE_GB):
    _avisar()
    t0, dicho = time.time(), ""
    try:
        return _esperar(quien, minutos, plazo_min, libre_gb, t0, dicho)
    finally:
        _salir_fila(quien)


def _esperar(quien, minutos, plazo_min, libre_gb, t0, dicho):
    while True:
        _en_fila(quien, libre_gb)
        if tomar(quien, minutos, libre_gb):
            print("Turno de «%s» por %g min." % (quien, minutos))
            return True
        x = _porque_no(quien, libre_gb) or "otro la tomó antes"
        if x != dicho:
            print("%s  espero: %s" % (time.strftime("%H:%M:%S"), x), flush=True)
            dicho = x
        if time.time() - t0 > 60.0 * plazo_min:
            print("Sigue ocupada tras %g min: %s" % (plazo_min, x))
            return False
        time.sleep(8)


def correr(quien, minutos, orden, plazo_min=PLAZO_MIN, libre_gb=LIBRE_GB):
    """La orden, con el turno: 0 si acabó bien, 3 si no tocó turno, 4 si hubo que cortarla, o el código de la orden."""
    if not esperar(quien, minutos, plazo_min, libre_gb):
        return 3
    p, motivo, hasta = None, "", time.time() + 60.0 * minutos
    try:
        p = subprocess.Popen(orden)
        while p.poll() is None and not motivo:
            time.sleep(3)
            motivo = persona_trabaja() or ("se acabaron sus %g min" % minutos if time.time() > hasta else "")
        if motivo and p.poll() is None:
            print("Corto la prueba: %s" % motivo, flush=True)
            import psutil
            for x in psutil.Process(p.pid).children(recursive=True) + [psutil.Process(p.pid)]:   # solo lo que abrió ella
                try:
                    x.kill()
                except psutil.Error:
                    pass
            p.wait(20)
            return 4
        return p.returncode
    finally:
        soltar(quien)


def soltar(quien):
    t = _leer()
    if t and t.get("quien") != quien:
        print("No es tuyo: lo tiene «%s»." % t.get("quien"))
        return False
    try:
        os.remove(RUTA)
    except OSError:
        pass
    print("Turno suelto.")
    return True


def estado():
    _avisar()
    t, (libre, uso) = _leer(), _tarjeta()
    print("Turno: %s" % ("de «%s» hasta las %s" % (t["quien"], time.strftime("%H:%M:%S", time.localtime(t["hasta"]))) if t
                         else "libre"))
    if _fila():
        print("En fila: %s" % ", ".join(x[1] for x in _fila()))
    print("Tarjeta: %s" % ("%.1f GB libres, uso %.0f %%" % (libre, uso) if libre is not None else "no se sabe"))
    print("La persona: %s" % (persona_trabaja() or "su programa está quieto"))


def _opcion(args, nombre, defecto):
    return float(args[args.index(nombre) + 1]) if nombre in args else defecto


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "estado":
        estado()
    elif a[0] == "esperar" and len(a) > 1:
        m = float(a[2]) if len(a) > 2 and not a[2].startswith("--") else MINUTOS
        sys.exit(0 if esperar(a[1], m, _opcion(a, "--plazo", PLAZO_MIN), _opcion(a, "--libre", LIBRE_GB)) else 1)
    elif a[0] == "correr" and "--" in a and len(a) > a.index("--") + 1 and a.index("--") >= 3:
        k = a.index("--")
        sys.exit(correr(a[1], float(a[2]), a[k + 1:], _opcion(a[:k], "--plazo", PLAZO_MIN), _opcion(a[:k], "--libre", LIBRE_GB)))
    elif a[0] == "soltar" and len(a) > 1:
        sys.exit(0 if soltar(a[1]) else 1)
    elif a[0] == "delante" and len(a) > 1:
        sys.exit(0 if delante(a[1]) else 1)
    elif a[0] == "aviso":                        # con texto, lo pone; sin él, lo quita
        with open(AVISO, "w", encoding="utf-8") as f:
            f.write(" ".join(a[1:]))
        if not a[1:]:
            os.remove(AVISO)
    else:
        print(__doc__)
        sys.exit(2)

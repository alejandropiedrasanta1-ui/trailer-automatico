# Tráiler automático · CINEMA PRODUCTIONS
# nucleo/prueba_gratis.py — los 3 días de prueba gratis: empezarlos, cuánto queda y que no se puedan reiniciar.
"""
prueba_gratis.py  (24-dic, la persona: «necesito que des 3 dias de prueba y luego le pidas la licencia o que lo compren»)
----------------
Sin licencia, el programa funciona COMPLETO durante DIAS días en esta computadora; después, licencia.exigir pide la clave o
comprar. Empieza cuando la persona lo pulsa (no al instalar) y hay una por computadora.

    estado()       {"codigo": nunca | prueba | terminada | reloj, "queda": segundos}
    disponible()   ¿se puede ofrecer? (ni usada, ni con una licencia guardada aquí)
    empezar()      arranca la cuenta (sin internet también)
    vigente()      ¿se puede trabajar ahora con la prueba?
    comparar()     con internet, ajusta la cuenta a la hora FIRMADA del servidor de licencias (siempre en un hilo)
    gastar()       quien tiene (o tuvo) una licencia aquí ya no tiene prueba: tampoco tras un reembolso
    para_ver()     lo que dibuja la ventana: cuántos días u horas quedan y qué parte del anillo va encendida

  - Se cuenta el TIEMPO USADO, no las fechas: a lo ya usado se le suma lo que se movió el reloj desde la última vez, también si
    fue un poco hacia atrás. Atrasado más de una hora, la prueba se PARA hasta que se corrija o haya internet: ni da días ni los
    congela (comparando solo fechas, atrasarlo cada día la hacía eterna).
  - Va firmada con el ID de esta computadora (como licencia.dat, con otra clave) en dos sitios; manda la más nueva y la que
    falte se repone. Reinstalar, cambiar de carpeta o borrar un archivo no da otra: el desinstalador deja la marca a propósito.
  - Una copia editada cuenta como gastada; la de OTRA computadora (la carpeta del programa va en un disco externo), como si no
    estuviera: esa otra tiene la suya.
  - El servidor puede llevar también la cuenta (accion=prueba: un token firmado con «inicio», igual que CineSlide). Mientras no
    tenga esa acción contesta un error y se usa solo su hora (accion=ping). Va el ID de la computadora, nada de la persona.
"""
import hashlib
import hmac
import json
import os
import sys
import time

DIAS = 3
DURA = DIAS * 86400.0
_ATRASO = 3600.0             # lo que se acepta que el reloj vaya hacia atrás (ajustes de hora del sistema)
_CADA = 600.0                # cada cuánto se vuelve a anotar (vigente() se pregunta mucho)
_GASTADA = 1.0               # «real» de quien ya no tiene prueba: empezó en 1970, ninguna comparación la revive
_REGISTRO, _VALOR = r"Software\TrailerAutomatico", "estado"
_CACHE = {"t": None, "d": None}


# ---------------------------------------------------------------- las dos copias
def _archivos():
    import licencia
    rutas_ = [os.path.join(licencia._carpeta(), "prueba.dat")]
    if not sys.platform.startswith("win"):
        rutas_.append(os.path.join(os.path.expanduser("~"), *(("Library", "Preferences") if sys.platform == "darwin"
                                                              else (".config",)), "shop.cinemaproductions.trailer"))
    return rutas_


def _textos():
    """El texto de cada copia ('' = no está). Siempre dos."""
    salida = []
    for ruta in _archivos():
        try:
            with open(ruta, encoding="utf-8") as f:
                salida.append(f.read(20000))
        except (OSError, ValueError):
            salida.append("")
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REGISTRO) as k:
                salida.append(str(winreg.QueryValueEx(k, _VALOR)[0]))
        except OSError:
            salida.append("")
    return salida


def _escribir(texto):
    """Escribe las dos. True si quedó al menos una."""
    bien = False
    for ruta in _archivos():
        tmp = "%s.%d.tmp" % (ruta, os.getpid())
        try:
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(texto)
                f.flush()
                os.fsync(f.fileno())
            for i in range(6):                       # el antivirus puede tenerla abierta un instante
                try:
                    os.replace(tmp, ruta)
                    bien = True
                    break
                except OSError:
                    time.sleep(0.03 * (i + 1))
        except OSError:
            pass
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _REGISTRO, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, _VALOR, 0, winreg.REG_SZ, texto)
            bien = True
        except OSError:
            pass
    return bien


# ---------------------------------------------------------------- lo guardado
def _firma(d):
    import licencia
    clave = hashlib.sha256(b"prueba|" + licencia._SAL + str(d["equipo"]).encode("utf-8")).digest()
    return hmac.new(clave, json.dumps(d, sort_keys=True).encode("utf-8"), "sha256").hexdigest()


def _valida(texto):
    """Los datos de una copia, o None si está rota o editada."""
    try:
        c = json.loads(texto)
        d = c["datos"]
        if hmac.compare_digest(str(c["firma"]), _firma(d)):
            return {"equipo": str(d["equipo"]), "usado": float(d["usado"]), "reloj": float(d["reloj"]),
                    "real": float(d["real"]), "n": int(d["n"])}
    except Exception:
        pass
    return None


def _datos():
    """La prueba de ESTA computadora, o None si nunca empezó."""
    import licencia
    yo, mias, rotas = licencia.id_equipo(), [], 0
    for texto in _textos():
        if texto.strip():
            d = _valida(texto)
            if d is None:
                rotas += 1
            elif d["equipo"] == yo:
                mias.append(d)
    if not mias:
        return {"equipo": yo, "usado": DURA, "reloj": 0.0, "real": _GASTADA, "n": 0, "copias": 2} if rotas else None
    d = max(mias, key=lambda x: x["n"])
    d["copias"] = sum(1 for x in mias if x["n"] == d["n"])
    return d


def _guardar(usado, reloj, real, n):
    import licencia
    d = {"equipo": licencia.id_equipo(), "usado": float(usado), "reloj": float(reloj), "real": float(real), "n": int(n) + 1}
    _CACHE["t"] = None
    return _escribir(json.dumps({"datos": d, "firma": _firma(d)}))


def equipo_guardado():
    """El ID de esta computadora según la copia que no viaja con la carpeta (licencia.id_equipo, si el sistema no lo da)."""
    d = _valida(_textos()[-1])
    return d["equipo"] if d else ""


# ---------------------------------------------------------------- lo que se pregunta
def estado(ahora=None):
    """{"codigo", "queda"}. nunca: sin empezar · prueba: en sus días · terminada · reloj: la fecha del equipo se atrasó."""
    ahora = time.time() if ahora is None else float(ahora)
    if _CACHE["t"] is None or abs(ahora - _CACHE["t"]) > 5:
        _CACHE.update(d=_datos(), t=ahora)
    d = _CACHE["d"]
    if d is None:
        return {"codigo": "nunca", "queda": DURA}
    paso = ahora - d["reloj"]
    atrasado = paso < -_ATRASO
    usado = d["usado"] + (0.0 if atrasado else abs(paso))
    if d["copias"] < 2 or d["usado"] < DURA and not atrasado and (abs(paso) > _CADA or usado >= DURA):
        _guardar(usado, d["reloj"] if atrasado else ahora, d["real"], d["n"])
    if usado >= DURA:
        return {"codigo": "terminada", "queda": 0.0}
    return {"codigo": "reloj" if atrasado else "prueba", "queda": DURA - usado}


def vigente():
    try:
        return estado()["codigo"] == "prueba"
    except Exception:
        return False


def disponible():
    try:
        import licencia
        return DIAS > 0 and not licencia.saltar() and licencia.local() is None and estado()["codigo"] == "nunca"
    except Exception:
        return False


def empezar():
    """True si quedó guardada y vigente (si no se puede guardar en ningún sitio no se da: al reabrir empezaría de cero)."""
    if disponible():
        _guardar(0.0, time.time(), 0.0, 0)
    return vigente()


def gastar():
    try:
        d = _datos()
        if d is None or d["real"] != _GASTADA:
            _guardar(DURA, time.time(), _GASTADA, d["n"] if d else 0)
    except Exception:
        pass


def _servidor():
    """(hora, inicio): la hora firmada del servidor y, si lleva la cuenta, cuándo empezó esta computadora (0 = no lo dice).
    Lanza licencia.SinConexion."""
    import licencia
    for accion in ("prueba", "ping"):
        t = licencia.pedir_firmado(accion)
        if t:
            return float(t["ts"]), float(t.get("inicio") or 0.0)
    raise licencia.SinConexion("El servidor de licencias no dio la hora.")


def comparar():
    """Cuenta lo usado con la hora del servidor: corrige un reloj mal puesto (también a favor de la persona) y, si el servidor
    recuerda el comienzo, manda ese. Sin internet lanza licencia.SinConexion y vale lo guardado."""
    d = _datos()
    if d is None or d["real"] == _GASTADA:
        return
    ts, inicio = _servidor()
    d, ahora = _datos(), time.time()                  # pudo cambiar mientras contestaba
    if d is None or d["real"] == _GASTADA:
        return
    real = d["real"] or ts - d["usado"] - max(0.0, ahora - d["reloj"])
    if inicio:
        real = min(real, inicio)
    _guardar(max(0.0, ts - real), ahora, real, d["n"])


# ---------------------------------------------------------------- para la ventana
def para_ver():
    """{"codigo", "n": 2, "que": "días", "parte": 0-1}: el número del anillo, su palabra y cuánto queda encendido."""
    e = estado()
    dias = e["queda"] > 86400.0
    n = int(-(-e["queda"] // (86400.0 if dias else 3600.0)))
    que = ("día" if n == 1 else "días") if dias else ("hora" if n == 1 else "horas")
    return {"codigo": e["codigo"], "n": n, "que": que, "parte": e["queda"] / DURA, "dias": DIAS}

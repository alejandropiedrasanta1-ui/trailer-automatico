# Tráiler automático · CINEMA PRODUCTIONS
# nucleo/licencia.py — la licencia (claves TA- de cinemaproductions.shop): activar, verificar, desactivar, 7 días sin internet.
"""
licencia.py  (1.9.19, la persona: «pule más la seguridad para que no puedan copiar o piratear el programa» → «con licencias»)
-----------
Copia adaptada de CineCaptions (1_codigo/licencia.py). Las claves TA-XXXX-XXXX-XXXX-XXXX las da cinemaproductions.shop al
pagar (pagos/ de la web, con Recurrente).

  - Habla con LIC_API (POST de formulario, sin ninguna clave secreta): accion = activar (ocupa uno de los equipos de la
    clave), verificar (al abrir y cada LIC_REVALIDAR_HORAS) y desactivar (libera este equipo para usar la clave en otro).
  - Cada respuesta «activa» va FIRMADA por el servidor (Ed25519, firma_ed25519) sobre {codigo, clave, equipo, nonce, ts}:
    el nonce lo pone esta computadora, así que no sirve ni un servidor falso ni repetir una respuesta vieja. La clave
    privada vive solo en el servidor (pagos/config.php); la copia está en ~/TrailerAutomatico_claves/licencias_servidor.key.
  - Estado local firmado (HMAC) con el ID de ESTA computadora: copiado a otra no vale; si se edita, deja de valer.
    Sin internet funciona LIC_DIAS_SIN_INTERNET días desde la última verificación (si el reloj se atrasa, pide verificar).
  - Desde el código (no instalado) no se pide (arneses, pruebas, otras sesiones); TRAILER_CON_LICENCIA=1 la pide para
    probarla. Instalado (rutas.CONGELADO), siempre.
"""
import base64
import hashlib
import hmac
import json
import os
import platform
import re
import secrets
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import rutas

# Direcciones y clave pública AQUÍ (no en un archivo que se pueda editar: si no, cualquiera pondría su propio servidor).
LIC_API = "https://cinemaproductions.shop/pagos/licencia.php"
LIC_URL_COMPRA = "https://cinemaproductions.shop/#precio"
LIC_WHATSAPP = "https://wa.me/50236573658"
LIC_PUBLICA = "272c958698d48f8a7dcc519b57c9a5a617648cde67c0d41c7b1cc738011eb89e"   # firma del servidor de licencias
LIC_DIAS_SIN_INTERNET = 7
LIC_REVALIDAR_HORAS = 12
LIC_TOKEN_MAX_S = 600                      # una respuesta firmada más vieja que esto (o del futuro) no vale
_SAL = b"trailer-automatico-licencia-v1"
_RX = re.compile(r"^(TA(-[A-Z2-9]{4}){4}|CINEMAPRODUCTIONS)$")   # TA- (alfabeto sin 0/O/1/I) o la de administrador
TIMEOUT_S = 12
_CACHE = {"equipo": None}


class ErrorLicencia(RuntimeError):
    """El programa no tiene una licencia activa en esta computadora (la lanza el motor)."""


class SinConexion(Exception):
    """El servidor de licencias no respondió (sin internet, caído o demasiadas peticiones)."""


class Resultado:
    """ok, codigo (activa, sin_licencia, invalida, en_uso, bloqueada, desactivada, sin_conexion, sin_conexion_ok,
    error), mensaje para la persona y los datos guardados."""
    __slots__ = ("ok", "codigo", "mensaje", "datos")

    def __init__(self, ok, codigo, mensaje, datos=None):
        self.ok, self.codigo, self.mensaje, self.datos = bool(ok), codigo, mensaje, dict(datos or {})

    def __repr__(self):
        return "Resultado(%r, %r, %r)" % (self.ok, self.codigo, self.mensaje)


def saltar():
    """Desde el código (no instalado) no se pide licencia: arneses, pruebas, otras sesiones y «ARMAR TRAILERS.bat».
    TRAILER_CON_LICENCIA=1 la pide igual (para probarla). Instalado, siempre se pide."""
    return not rutas.CONGELADO and os.environ.get("TRAILER_CON_LICENCIA") != "1"


# ---------------------------------------------------------------- equipo
def _carpeta():
    return os.path.join(os.path.expanduser("~"), ".trailer_automatico")


def _archivo():
    return os.path.join(_carpeta(), "licencia.dat")


def _id_bruto():
    """El identificador que da el sistema (Windows: MachineGuid; Mac: IOPlatformUUID)."""
    if sys.platform.startswith("win"):
        import winreg
        for vista in (winreg.KEY_WOW64_64KEY, 0):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                    winreg.KEY_READ | vista) as k:
                    valor = str(winreg.QueryValueEx(k, "MachineGuid")[0])
                    if valor:
                        return valor
            except OSError:
                continue
    elif sys.platform == "darwin":
        for orden in ("/usr/sbin/ioreg", "ioreg"):           # por su ruta entera: un PATH corto daba «no existe»
            try:
                salida = subprocess.run([orden, "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True,
                                        text=True, errors="replace", timeout=15).stdout
            except (OSError, subprocess.SubprocessError):
                continue
            m = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', salida or "")
            if m:
                return m.group(1)
    for ruta in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(ruta) as f:
                valor = f.read().strip()
            if valor:
                return valor
        except OSError:
            continue
    raise RuntimeError("No se pudo leer el identificador de esta computadora.")


def id_equipo():
    """ID corto y estable de esta computadora (p. ej. 3F2A-91BC-04DE-77A1): se da al pedir soporte."""
    if not _CACHE["equipo"]:
        try:
            bruto = _id_bruto()
        except Exception:
            guardado = _equipo_guardado()           # el sistema no lo dio esta vez: vale el de la licencia guardada
            if guardado:
                _CACHE["equipo"] = guardado
                return guardado
            import uuid
            bruto = "red:%012x" % uuid.getnode()
        h = hashlib.sha256(("TrailerAutomatico:%s" % bruto).encode("utf-8")).hexdigest()[:16].upper()
        _CACHE["equipo"] = "-".join(h[i:i + 4] for i in range(0, 16, 4))
    return _CACHE["equipo"]


def _equipo_guardado():
    try:
        ident = str((_leer() or {}).get("datos", {}).get("equipo") or "")
        return ident if re.fullmatch(r"[0-9A-F]{4}(-[0-9A-F]{4}){3}", ident) else ""
    except Exception:
        return ""


def nombre_equipo():
    return ("%s · %s" % (platform.node() or "Equipo", id_equipo()))[:100]


def _sistema():
    try:
        if sys.platform.startswith("win"):
            v = sys.getwindowsversion()
            nombre = "Windows 11" if v.major == 10 and v.build >= 22000 else "Windows %s" % (platform.release() or v.major)
            return "%s (%d.%d.%d)" % (nombre, v.major, v.minor, v.build)
        if sys.platform == "darwin":
            return "macOS %s (%s)" % (platform.mac_ver()[0] or "?", platform.machine() or "?")
        return ("%s %s" % (platform.system(), platform.release())).strip()
    except Exception:
        return ""


# ---------------------------------------------------------------- servidor
def _ssl():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    ctx = ssl.create_default_context()
    if sys.platform == "darwin":                    # el Python propio de Mac no trae certificados
        for ca in ("/etc/ssl/cert.pem", "/private/etc/ssl/cert.pem"):
            if os.path.isfile(ca):
                try:
                    ctx.load_verify_locations(ca)
                    break
                except Exception:
                    pass
    return ctx


def _llamar(datos):
    """POST a LIC_API. Devuelve el JSON también cuando el servidor contesta un error de la licencia (400-422, con
    «_http»); lanza SinConexion si no hay respuesta útil."""
    req = urllib.request.Request(LIC_API, data=urllib.parse.urlencode(datos).encode("utf-8"), method="POST",
                                 headers={"Accept": "application/json",
                                          "Content-Type": "application/x-www-form-urlencoded",
                                          "User-Agent": "TrailerAutomatico/%s" % rutas.version()})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=_ssl()) as r:
            d = json.loads(r.read() or b"{}")
            return d if isinstance(d, dict) else {}
    except urllib.error.HTTPError as e:
        if 400 <= e.code < 500 and e.code != 429:
            try:
                d = json.loads(e.read() or b"{}")
                if isinstance(d, dict):
                    d["_http"] = e.code
                    return d
            except ValueError:
                pass
        if e.code >= 500:
            raise SinConexion("El servidor de licencias no está disponible ahora; intenta en unos minutos.")
        raise SinConexion("El servidor de licencias no respondió bien (%s)." % e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise SinConexion("No hay conexión a internet (%s)." % (getattr(e, "reason", None) or e))


def _firma_valida(r, clave, nonce):
    """¿La respuesta «activa» la firmó el servidor de verdad, para ESTA clave, ESTE equipo y ESTE pedido (nonce)?"""
    try:
        import firma_ed25519
        token, firma = str(r.get("token") or ""), base64.b64decode(str(r.get("firma") or ""), validate=True)
        if not token or len(firma) != 64:
            return False
        if not firma_ed25519.verificar(bytes.fromhex(LIC_PUBLICA), token.encode("utf-8"), firma):
            return False
        t = json.loads(token)
        return (t.get("codigo") == "activa" and str(t.get("clave") or "").upper() == clave.upper()
                and t.get("equipo") == id_equipo() and t.get("nonce") == nonce
                and abs(time.time() - float(t.get("ts") or 0)) <= LIC_TOKEN_MAX_S)
    except Exception:
        return False


def _pedir(accion, clave):
    nonce = secrets.token_hex(16)
    r = _llamar({"accion": accion, "clave": clave, "equipo": id_equipo(), "nombre_equipo": nombre_equipo(),
                 "version": rutas.version(), "so": _sistema(), "nonce": nonce})
    if accion != "desactivar" and r.get("codigo") == "activa" and not _firma_valida(r, clave, nonce):
        return {"valida": False, "codigo": "error", "error": "La respuesta del servidor de licencias no es auténtica."}
    return r


def _motivo(r):
    """None si la clave está activa en esta computadora; si no, (codigo, mensaje para la persona)."""
    codigo = str(r.get("codigo") or "")
    if r.get("valida") and codigo == "activa":
        return None
    if codigo == "invalida":
        return "invalida", "La clave no es válida. Revísala: te llegó por correo al comprar."
    if codigo == "bloqueada":
        return "bloqueada", "Esta licencia está bloqueada (reembolso o contracargo). Escríbenos por WhatsApp."
    if codigo == "en_uso":
        return "en_uso", ("Esta licencia ya está activada en el máximo de computadoras. Desactívala en la otra "
                          "(Ajustes › Programa › Desactivar este equipo) o escríbenos por WhatsApp.")
    if codigo == "desactivada":
        return "desactivada", "Esta computadora fue desactivada de la licencia. Vuelve a activarla con tu clave."
    return "error", str(r.get("error") or "No se pudo verificar la licencia.")


def _datos(r):
    lic = r.get("licencia") or {}
    return {"cliente": str(lic.get("cliente") or ""), "correo": str(lic.get("correo") or ""),
            "limite": int(lic.get("limite") or 2), "usados": lic.get("usados")}


# ---------------------------------------------------------------- estado local (firmado con el ID de esta computadora)
def _firma(datos):
    clave = hashlib.sha256(_SAL + id_equipo().encode("utf-8")).digest()
    return hmac.new(clave, json.dumps(datos, sort_keys=True).encode("utf-8"), "sha256").hexdigest()


def _leer():
    for _ in range(3):                              # el antivirus puede tenerlo abierto un instante
        try:
            with open(_archivo(), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except Exception:
            time.sleep(0.2)
    return None


def local():
    """Los datos de la licencia activada en ESTA computadora, o None (no hay, se editó o viene de otra)."""
    try:
        contenido = _leer() or {}
        datos, firma = contenido["datos"], str(contenido["firma"])
        if (isinstance(datos, dict) and hmac.compare_digest(firma, _firma(datos))
                and datos.get("equipo") == id_equipo() and _RX.match(str(datos.get("clave") or ""))):
            return datos
    except Exception:
        pass
    return None


def _guardar(datos):
    datos = dict(datos)
    datos["visto"] = max(float(datos.get("visto") or 0.0), time.time())     # la hora más nueva vista
    os.makedirs(_carpeta(), exist_ok=True)
    tmp = _archivo() + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"datos": datos, "firma": _firma(datos)}, f, ensure_ascii=True)
        f.flush()
        os.fsync(f.fileno())
    for _ in range(5):
        try:
            os.replace(tmp, _archivo())
            break
        except OSError:
            time.sleep(0.2)
    return datos


def _borrar():
    try:
        os.remove(_archivo())
    except OSError:
        pass


def _vigente(datos, ahora=None):
    if not datos or not datos.get("ultima_ok"):
        return False
    ahora = time.time() if ahora is None else float(ahora)
    if ahora + 3600 < float(datos.get("visto") or 0.0):            # el reloj se atrasó
        return False
    return 0 <= ahora - float(datos["ultima_ok"]) < LIC_DIAS_SIN_INTERNET * 86400


def _anotar_visto(datos):
    """(17-dic, auditoría) La hora más nueva vista se guardaba SOLO al verificar con internet: sin red, atrasando el
    reloj a justo después de la última verificación, la licencia valía para siempre. Ahora cada uso la anota (como mucho
    cada 10 min): atrasar el reloj por debajo de la última vez que se usó deja de valer (_vigente)."""
    try:
        if datos and time.time() - float(datos.get("visto") or 0.0) > 600:
            _guardar(datos)
    except Exception:
        pass


def vigente():
    """True si el programa puede trabajar ahora en esta computadora (sin red: lo guardado)."""
    if saltar():
        return True
    datos = local()
    if not _vigente(datos):
        return False
    _anotar_visto(datos)
    return True


def toca_revalidar(horas=None):
    datos = local()
    return bool(datos) and time.time() - float(datos.get("ultima_ok") or 0) >= (horas or LIC_REVALIDAR_HORAS) * 3600


MENSAJE_SIN_LICENCIA = ("Para armar tráilers, Tráiler automático necesita una licencia activa en esta computadora. "
                        "Activa tu clave (o conéctate a internet para verificarla).")


def exigir():
    """La llama el motor: sin licencia vigente no se arma nada."""
    if not vigente():
        raise ErrorLicencia(MENSAJE_SIN_LICENCIA)


# ---------------------------------------------------------------- activar / comprobar / desactivar
def _sin_conexion(datos, exc):
    if _vigente(datos):
        _anotar_visto(datos)
        return Resultado(True, "sin_conexion_ok", "Sin conexión: la licencia se verificará al conectarte.", datos)
    return Resultado(False, "sin_conexion", "%s Conéctate a internet para verificar tu licencia." % exc, datos)


def comprobar():
    """Verifica en línea la licencia guardada (al abrir, en un hilo). Sin internet vale lo guardado."""
    if saltar():
        return Resultado(True, "activa", "Licencia omitida (desde el código).")
    datos = local()
    if not datos:
        return Resultado(False, "sin_licencia", "Tráiler automático todavía no está activado en esta computadora.")
    try:
        r = _pedir("verificar", datos["clave"])
    except SinConexion as exc:
        return _sin_conexion(datos, exc)
    fallo = _motivo(r)
    if fallo is None:
        nuevos = dict(_datos(r), ultima_ok=time.time(), fallo="")
        return Resultado(True, "activa", "Licencia activa.", _guardar(dict(datos, **nuevos)))
    if fallo[0] == "error":                         # el servidor falló sin decir nada de la licencia
        return _sin_conexion(datos, fallo[1])
    _guardar(dict(datos, ultima_ok=0, fallo=fallo[0]))   # bloqueada, desactivada…: ya no vale sin conexión
    return Resultado(False, fallo[0], fallo[1], datos)


def normalizar(clave):
    return re.sub(r"\s+", "", str(clave or "")).upper()


def activar(clave):
    """Activa la clave en esta computadora (ocupa uno de sus equipos; si ya lo estaba, solo se verifica)."""
    clave = normalizar(clave)
    if not clave:
        return Resultado(False, "invalida", "Escribe tu clave de licencia.")
    if not _RX.match(clave):
        otro = {"CC-": "CineCaptions", "CS-": "CineSlide", "CR-": "Cinema Reservas"}.get(clave[:3])
        if otro:   # (2026-12-04: la clave de otro programa decía solo «formato incorrecto»)
            return Resultado(False, "invalida", "Esta clave es de %s, no de Tráiler automático: pégala en %s. Las de "
                                                "Tráiler automático empiezan con TA-." % (otro, otro))
        return Resultado(False, "invalida", "La clave no tiene el formato correcto (TA-XXXX-XXXX-XXXX-XXXX). "
                                            "Cópiala tal cual del correo de tu compra.")
    guardada = local()
    if guardada and str(guardada.get("clave") or "") == clave:
        r = comprobar()
        if r.ok or r.codigo not in ("desactivada", "sin_licencia"):
            return r
    try:
        r = _pedir("activar", clave)
    except SinConexion as exc:
        return Resultado(False, "sin_conexion", "%s Para activar hace falta internet." % exc)
    fallo = _motivo(r)
    if fallo:
        return Resultado(False, *fallo)
    datos = _guardar(dict({"clave": clave, "equipo": id_equipo(), "activada": time.time()}, **_datos(r),
                          ultima_ok=time.time()))
    return Resultado(True, "activa", "Licencia activada. ¡Gracias por tu compra!", datos)


def desactivar():
    """Libera esta computadora en el servidor para usar la clave en otra (hace falta internet)."""
    datos = local()
    if not datos:
        _borrar()
        return Resultado(True, "sin_licencia", "Esta computadora no tenía una licencia activada.")
    try:
        r = _pedir("desactivar", datos["clave"])
    except SinConexion as exc:
        return Resultado(False, "sin_conexion", "%s Para liberar esta computadora hace falta internet." % exc, datos)
    if str(r.get("codigo") or "") in ("desactivada", "invalida", "bloqueada"):
        _borrar()
        return Resultado(True, "desactivada", "Esta computadora quedó libre: ya puedes activar tu clave en otra.")
    return Resultado(False, "error", str(r.get("error") or "No se pudo desactivar."), datos)


def seguro(funcion, *args):
    """Una operación de licencia sin dejar escapar excepciones (para los hilos)."""
    try:
        return funcion(*args)
    except Exception as exc:
        return Resultado(False, "error", "No se pudo verificar la licencia: %s" % exc)


def clave_enmascarada(clave):
    clave = str(clave or "")
    return clave[:7] + "-····-····-" + clave[-4:] if len(clave) >= 20 else clave


def resumen():
    """Una línea para Ajustes: «Licencia TA-ABCD-····-····-WXYZ · activa en 1 de 2 equipos»."""
    if saltar():
        return "Licencia omitida (desde el código)"
    datos = local()
    if not datos:
        return "Sin licencia en esta computadora"
    estado = "activa" if _vigente(datos) else "por verificar"
    usados = datos.get("usados")
    return "Licencia %s · %s%s" % (clave_enmascarada(datos.get("clave")), estado,
                                   " en %s de %s equipos" % (usados, datos.get("limite")) if usados else "")

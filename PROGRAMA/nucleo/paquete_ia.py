# -*- coding: utf-8 -*-
"""
paquete_ia.py - Las IA que vienen CON el instalador (25-dic, la persona: «el instalador debe traer todas las IAs sin excepción», «para ya
no bajarlas»). Junto al .exe (o al .dmg) va la carpeta IA, con piezas de menos de 1,9 GB; aquí se buscan, se comprueban (sha256) y se
escriben directo en DATOS/ia, sin pedir el doble de disco. Lo que falte se trae de internet en ese momento, siguiendo si se corta.

Lo que hablan las ventanas del instalador con esto está en compilar/CONTRATO_IAS.md; las piezas y el índice los hace
compilar/ia/empaquetar.py. A mano:
    python PROGRAMA/nucleo/paquete_ia.py estado              qué IA van y cuáles están puestas
    python PROGRAMA/nucleo/paquete_ia.py cuanto [carpeta]    cuánto falta y si cabe
    python PROGRAMA/nucleo/paquete_ia.py poner  [carpeta]    ponerlas (repetirlo sigue donde iba)
    python PROGRAMA/nucleo/paquete_ia.py comprobar           relee lo puesto y compara cada archivo con su sha256

El índice (recursos/ia/paquete.json, firmado con las claves de las actualizaciones) dice qué IA van, sus archivos y sus piezas:
- «crudo» (los pesos): las piezas son trozos seguidos de sus archivos, uno detrás de otro, sin comprimir;
- «tar.zst» (los motores, miles de archivos chicos): cada pieza se abre sola.
Mientras se pone, una IA vive en <carpeta>.poniendo con lo que ya está hecho (.va.json); entera, cambia de sitio de una vez. Lo puesto se
apunta en DATOS/ia/paquete.json. Una IA que el equipo ya tenía (aunque sea su versión sin aligerar: «tambien») ni se repite ni se toca.

Variables: TRAILER_IA_NIVEL=<w0|w6|w10|w12|m8|m16|m24> (como si fuera ese equipo: nivel()) · TRAILER_IA_PAQUETE=<otro índice> · TRAILER_URL_IA=<otra dirección para las piezas> · TRAILER_IA_DESCARGA=0 (nada de internet) ·
TRAILER_IA_SOLO_AQUI=1 (solo la carpeta que se le da) · TRAILER_IA_SIMULA=<segundos> y TRAILER_IA_SIMULA_FALLO=<código> (las ventanas, sin
piezas).
"""
import errno
import hashlib
import http.client
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rutas

# EL SEGURO: ¿están ya las piezas en internet? Mientras no, y sin una carpeta IA junto al instalador, nada de esto existe para nadie: no se
# ofrecen, no se cuentan, no se baja nada (cuanto_ias: «no falta nada»; poner_ias: sale al momento) y el programa sigue bajando las suyas por
# config/ia.json, como siempre. Se pone en True el día que se publiquen, no antes. (probar_paquete_ia.py, «apagado», lo comprueba)
PUBLICADAS = False

CARPETA = os.path.join(rutas.DATOS, "ia")
REGISTRO = os.path.join(CARPETA, "paquete.json")          # lo que ya está puesto (las ventanas miran si existe)
BAJANDO = os.path.join(CARPETA, "bajando")
BLOQUE = 4 << 20
CADA = 256 << 20                                          # cada cuánto se manda al disco de verdad: la barra dice lo que hay, no lo que espera
MARGEN = 1 << 30                                          # lo que se deja libre además de lo que ocupan
SIN_RED_S = 600.0                                         # sin que llegue nada de internet en este rato: se deja
MACOS_MINIMO = 14                                         # torch y PyAV no arrancan en uno anterior
SALIDAS = {"sin_sitio": 3, "faltan_piezas": 4, "cancelado": 5}


class Cancelado(Exception):
    pass


class Danada(Exception):
    """La pieza no trae lo que dice el índice (se copió mal, o no se dejó leer)."""


class Fallo(Exception):
    def __init__(self, codigo, numero, dato, texto):
        super().__init__(texto)
        self.codigo, self.numero, self.dato = codigo, int(numero), str(dato)


# ------------------------------------------------------------------------------------------------ el índice y lo que ya hay
def sistema():
    """win / mac, o None donde estos motores no arrancan (Mac Intel, macOS 13): ahí no se copia nada."""
    if rutas.ES_WIN:
        return "win"
    if rutas.ES_MAC:
        import platform
        try:
            if platform.machine() == "arm64" and int((platform.mac_ver()[0] or "0").split(".")[0]) >= MACOS_MINIMO:
                return "mac"
        except ValueError:
            pass
    return None


def nivel():
    """Qué IA puede mover este equipo, con los mismos topes que mira el programa al usarlas (rendimiento.py): se ponen esas; las demás se
    quedan en la carpeta IA para cuando cambie de equipo.
      w0   Windows sin NVIDIA (o de menos de 2,5 GB, o vieja)      m8   Mac de menos de 16 GB
      w4   NVIDIA de menos de 6 GB: las de w0, pero en la tarjeta  m16  Mac de 16 GB o más
      w6   NVIDIA de 6 GB o más, o con menos de 24 GB de memoria   m24  Mac de 24 GB o más
      w10  NVIDIA de 10 GB o más                                   None: aquí no arrancan
      w12  NVIDIA de 12 GB o más (con 15 o más, también las de w16: niveles())
    TRAILER_IA_NIVEL lo fuerza (las pruebas)."""
    if os.environ.get("TRAILER_IA_NIVEL"):
        return os.environ["TRAILER_IA_NIVEL"]
    s = sistema()
    if not s:
        return None
    import equipo
    import rendimiento as r
    try:
        ram = float(equipo.datos().get("ram_gb") or 0)
    except Exception:
        ram = 0.0
    if s == "mac":
        # (una de 16 o de 24 GB dice un poco menos)
        return "m8" if ram and ram < r.RAM_MIN_MAC_GB - 0.5 else "m24" if ram >= 23.5 else "m16"
    v = r.vram_cuda_gb()                                   # (una GTX 10xx = w0: PyTorch y llama.cpp ya no la conocen)
    if v < 6 - 0.3:                                        # (con menos de 2,5, rendimiento.aplicar lleva CLIP al procesador: el motor de CUDA sobra)
        return "w0" if v < r.CLIP_GPU_MIN_GB else "w4"
    if v < r.VRAM_MIN_GB or ram and ram < r.RAM_MIN_GB:
        return "w6"
    return "w12" if v >= r.GRANDE_MIN_GB else "w10"


def ruta_indice():
    return os.environ.get("TRAILER_IA_PAQUETE") or os.path.join(rutas.RECURSOS, "ia", "paquete.json")


def indice():
    """El índice firmado, o None (este programa se hizo sin paquete, o alguien lo tocó)."""
    try:
        with open(ruta_indice(), encoding="utf-8") as f:
            ind = json.load(f)
    except (OSError, ValueError):
        return None
    import actualizaciones
    return ind if ind.get("formato") == 1 and actualizaciones.firma_valida(ind) else None


def _ruta(rel):
    return os.path.join(CARPETA, *rel.split("/"))


def _largo(ruta):
    """Con el prefijo de Windows: dentro de los motores hay rutas que pasan de 260 letras."""
    if not rutas.ES_WIN or ruta.startswith("\\\\"):
        return ruta
    return "\\\\?\\" + os.path.abspath(ruta)


def _mide(rel, tam):
    try:
        return os.path.getsize(_largo(_ruta(rel))) == int(tam)
    except OSError:
        return False


def _registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            return json.load(f).get("puestas") or {}
    except (OSError, ValueError, AttributeError):
        return {}


def _escribir_json(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    rutas.reemplazar(ruta + ".tmp", ruta)


def puesta(ia, reg=None):
    """¿Está ya en este equipo? Por el paquete, copiada a mano o en la versión sin aligerar que hubiera."""
    base, ella = ia["carpeta"] + "/", ia["archivos"] if ia["clase"] == "crudo" else ia["testigos"]
    # apuntada con otra huella = la de una versión anterior, aunque mida lo mismo; sin apuntar = la misma, copiada a mano
    if ((_registro() if reg is None else reg).get(ia["id"]) or ia).get("huella") == ia["huella"] and all(_mide(base + a[0], a[1]) for a in ella):
        return True
    return any(all(_mide(*a) for a in grupo) for grupo in ia.get("tambien") or [])


def niveles():
    """{nivel()} y, con 15 GB de video o más, también «w16» (31-dic, mejora 3306): SigLIP 2 gigante y CLIP bigG, que en una de 12 no caben.
    Como Instalador.cs, IAsDeAqui."""
    n = nivel()
    if n == "w16" or n == "w12" and not os.environ.get("TRAILER_IA_NIVEL") and (__import__("rendimiento").vram_cuda_gb() or 0) >= 15:
        return {"w12", "w16"}
    return {n} if n else set()


def de_aqui(ind):
    n = niveles()
    return [ia for ia in ind["ias"] if n & set(ia["en"])]


def falta(ind):
    import ia_propia
    ia_propia._completar_cambios()                         # lo que quedó esperando a que se cerrara la de antes
    reg = _registro()
    return [ia for ia in de_aqui(ind) if not puesta(ia, reg)]


# ------------------------------------------------------------------------------------------------- dónde están las piezas
def _descargas():
    if rutas.ES_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0])
        except OSError:
            pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


def _discos():
    """La raíz de cada disco de este equipo, también los USB (los de red no: uno caído deja esperando)."""
    if rutas.ES_WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.SetErrorMode(1)                            # un lector de tarjetas vacío no saca «Inserte un disco»
            mapa = k.GetLogicalDrives()
            return ["%s:\\" % chr(65 + i) for i in range(26) if mapa >> i & 1 and
                    k.GetDriveTypeW("%s:\\" % chr(65 + i)) in (2, 3, 5)]
        except Exception:
            return ["%s:\\" % x for x in rutas._discos()]
    try:
        return [os.path.join("/Volumes", x) for x in sorted(os.listdir("/Volumes"))]
    except OSError:
        return []


def _junto_al_dmg():
    """Mac: el instalador corre desde un disco montado; las piezas están junto a su .dmg."""
    if not rutas.ES_MAC:
        return []
    try:
        import plistlib
        r = subprocess.run(["hdiutil", "info", "-plist"], capture_output=True, timeout=20)
        return [os.path.dirname(x["image-path"]) for x in plistlib.loads(r.stdout).get("images", []) if x.get("image-path")]
    except Exception:
        return []


def _sitios(extra=None):
    for c in ([extra] if extra else []) + (_junto_al_dmg() if PUBLICADAS else []):
        c = os.path.abspath(c)
        yield from (c, os.path.join(c, "IA"), os.path.join(os.path.dirname(c), "IA"))
    if os.environ.get("TRAILER_IA_SOLO_AQUI") == "1" or not PUBLICADAS:      # (las pruebas: en la PC donde se hacen, están en otro disco)
        return
    d, casa = _descargas(), os.path.expanduser("~")
    if rutas.CASA:
        yield os.path.join(rutas.CASA, "IA")
    yield from (d, os.path.join(d, "IA"), os.path.join(casa, "Desktop"), os.path.join(casa, "Desktop", "IA"))
    for c in _discos():
        yield from (c, os.path.join(c, "IA"), os.path.join(c, "INSTALADORES", "IA"))


def buscar(piezas, extra=None, a_fondo=False):
    """{nombre: [rutas]} de las piezas que hay en este equipo, por nombre y tamaño (el sha256 se mira al copiarlas). Para en cuanto están
    todas (en Mac, cada carpeta de más es una pregunta de permisos); a_fondo, no: así sale otra copia de una que esté dañada."""
    tams, donde, vistos = {p["n"]: p["tam"] for p in piezas}, {}, set()
    for c in _sitios(extra):
        if len(donde) == len(tams) and not a_fondo:
            break
        clave = os.path.normcase(os.path.abspath(c))
        if clave in vistos:
            continue
        vistos.add(clave)
        try:
            with os.scandir(c) as it:
                for e in it:
                    try:
                        if e.name in tams and e.stat().st_size == tams[e.name]:
                            donde.setdefault(e.name, []).append(e.path)
                    except OSError:
                        pass
        except OSError:
            pass
    return donde


def _base(ind):
    """De dónde se bajan las piezas que falten, o None (sin internet a propósito, o aún sin publicar)."""
    if os.environ.get("TRAILER_IA_DESCARGA") == "0":
        return None
    b = os.environ.get("TRAILER_URL_IA") or (ind.get("base") if PUBLICADAS else None)
    return b if not b or b.endswith("/") else b + "/"


def de_su_pagina():
    """¿Se pueden bajar de su página oficial (ia_origen.py)? Solo Windows por ahora, y no si se pidió no salir a internet."""
    return not rutas.ES_MAC and os.environ.get("TRAILER_IA_DESCARGA") != "0" and os.path.isfile(os.path.join(rutas.CONFIG_PROG, "ia_origen.json"))


def apagadas(extra=None):
    """¿No hay que hacer nada con ellas? Aún sin publicar y sin carpeta IA a mano (la del instalador, con su índice). En Mac ni se mira: leer
    Descargas haría que macOS preguntara. Las pruebas mandan con sus variables."""
    if PUBLICADAS or os.environ.get("TRAILER_URL_IA") or os.environ.get("TRAILER_IA_SOLO_AQUI") == "1":
        return False
    return rutas.ES_MAC or not any(os.path.isfile(os.path.join(c, "indice.json")) for c in _sitios(extra))


# ---------------------------------------------------------------------------------------------------------- el avance
def _gb(n):
    return ("%.1f" % (n / 1e9)).replace(".", ",")


class _Cuenta:
    """Lo puesto y lo que falta, dicho a la ventana cada segundo; y el sitio donde se mira si pidieron parar."""

    def __init__(self, est, total, hechos=0):
        self.est, self.total, self.hechos, self.nombre = est, max(1, total), hechos, ""
        self.muestras, self.dicho, self.mirado, self.pct = [(time.monotonic(), hechos)], 0.0, 0.0, -1

    def sumar(self, n=0, ya=False):
        self.hechos += n
        ahora = time.monotonic()
        if ahora - self.mirado >= 0.25:
            self.mirado = ahora
            if self.est.parar():
                raise Cancelado()
        if ya or ahora - self.dicho >= 1.0:
            self.decir(ahora)

    def decir(self, ahora):
        self.dicho = ahora
        self.muestras = [m for m in self.muestras if ahora - m[0] <= 12.0] or self.muestras[-1:]
        t, h = self.muestras[0]
        self.muestras.append((ahora, self.hechos))
        por_s = max(0.0, (self.hechos - h) / (ahora - t)) if ahora - t >= 1.0 else 0.0
        queda = int((self.total - self.hechos) / por_s) if por_s > 0 else -1
        self.est.linea("BYTES", self.hechos, self.total, int(por_s), queda)
        pct = min(99, int(100 * self.hechos / self.total))
        if pct != self.pct:
            self.pct = pct
            self.est.progreso(pct, "%s · %s de %s GB" % (self.nombre, _gb(self.hechos), _gb(self.total)))


class _Leyendo:
    """La pieza mientras se lee: va sacando su sha256 y contando lo que pasa (contar=False: ya se contó al bajarla)."""

    def __init__(self, f, cuenta, contar=True):
        self.f, self.cuenta, self.contar, self.h, self.n = f, cuenta, contar, hashlib.sha256(), 0

    def read(self, n=-1):
        try:
            b = self.f.read(BLOQUE if n is None or n < 0 else n)
        except OSError as ex:                              # un USB que falla o que quitaron
            raise Danada("no se pudo leer: %s" % ex)
        self.h.update(b)
        self.n += len(b)
        self.cuenta.sumar(len(b) if self.contar else 0)
        return b

    def readable(self):
        return True

    def seekable(self):
        return False


# ---------------------------------------------------------------------------------------------------------- una pieza
def _crudo(origen, tmp, archivos, desde):
    """Los bytes de la pieza, a sus archivos: desde = por dónde va, con todos los archivos puestos uno detrás de otro."""
    ini, abierto, cual, van = 0, None, -1, 0
    lindes = []
    for nombre, tam, _ in archivos:
        lindes.append((ini, ini + tam, nombre))
        ini += tam
    try:
        while True:
            b = memoryview(origen.read(BLOQUE))
            if not b:
                break
            while b:
                k = next(i for i, x in enumerate(lindes) if x[0] <= desde < x[1])
                a, z, nombre = lindes[k]
                if k != cual:
                    if abierto:
                        abierto.flush()
                        os.fsync(abierto.fileno())
                        abierto.close()
                    ruta = _largo(os.path.join(tmp, *nombre.split("/")))
                    os.makedirs(os.path.dirname(ruta), exist_ok=True)
                    abierto, cual = open(ruta, "r+b" if os.path.exists(ruta) else "wb"), k
                    abierto.seek(desde - a)
                n = min(len(b), z - desde)
                abierto.write(b[:n])
                b, desde, van = b[n:], desde + n, van + n
                if van >= CADA:
                    abierto.flush()
                    os.fsync(abierto.fileno())
                    van = 0
        if abierto:                                        # en el disco de verdad antes de darla por puesta
            abierto.flush()
            os.fsync(abierto.fileno())
    finally:
        if abierto:
            abierto.close()
    for a, z, nombre in lindes:                            # los vacíos no tienen bytes que los creen
        if a == z:
            ruta = _largo(os.path.join(tmp, *nombre.split("/")))
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            open(ruta, "ab").close()


def _tar(origen, tmp):
    """Un .tar.zst a tmp. A mano y no con extractall: rutas largas de Windows, y nada sale de la carpeta."""
    try:
        from compression import zstd
    except ImportError:
        from backports import zstd
    hechas = set()
    with zstd.ZstdFile(origen, "rb") as z, tarfile.open(fileobj=z, mode="r|", bufsize=1 << 20) as t:
        for m in t:
            partes = m.name.replace("\\", "/").split("/")
            if m.name.startswith(("/", "\\")) or ".." in partes or ":" in m.name:
                raise Danada("trae una ruta que no es suya: %s" % m.name)
            ruta = _largo(os.path.join(tmp, *partes))
            if m.isdir():
                os.makedirs(ruta, exist_ok=True)
                continue
            d = os.path.dirname(ruta)
            if d not in hechas:
                os.makedirs(d, exist_ok=True)
                hechas.add(d)
            if m.issym():                                  # (Mac) enlaces de dentro del propio motor
                if m.linkname.startswith("/") or os.path.normpath(os.path.join(os.path.dirname(m.name), m.linkname)).startswith(".."):
                    raise Danada("trae un enlace que sale de su carpeta: %s" % m.name)
                if os.path.lexists(ruta):
                    os.remove(ruta)
                try:
                    os.symlink(m.linkname, ruta)
                except OSError:                            # Windows sin permiso para enlaces (sus motores no traen ninguno)
                    shutil.copyfile(_largo(os.path.join(tmp, *os.path.normpath(os.path.join(os.path.dirname(m.name), m.linkname)).split(os.sep))), ruta)
            elif m.isreg():
                with t.extractfile(m) as o, open(ruta, "wb") as f:
                    shutil.copyfileobj(o, f, 1 << 20)
                    if m.size >= 8 << 20:
                        f.flush()
                        os.fsync(f.fileno())
                if not rutas.ES_WIN and m.mode & 0o100:
                    os.chmod(ruta, 0o755)


def _de(ruta, ia, k, tmp, cuenta, contar=True):
    """La pieza k de esa IA, desde ese archivo. Danada si no trae lo suyo (y lo contado se descuenta)."""
    pz, antes = ia["piezas"][k], cuenta.hechos
    try:
        with open(ruta, "rb", buffering=0) as f:
            o = _Leyendo(f, cuenta, contar)
            if ia["clase"] == "crudo":
                _crudo(o, tmp, ia["archivos"], sum(p["tam"] for p in ia["piezas"][:k]))
            else:
                try:
                    _tar(o, tmp)
                except (Cancelado, Danada, OSError):
                    raise
                except Exception as ex:                    # zstd o tar que no entienden lo que leen: está dañada
                    raise Danada("no se deja abrir: %s" % ex)
                while o.read(BLOQUE):                      # lo que quede tras el final del tar, para el sha256
                    pass
        if o.n != pz["tam"] or o.h.hexdigest() != pz["sha256"]:
            raise Danada("no coincide su sha256")
    except Exception as ex:
        cuenta.hechos = antes
        if isinstance(ex, OSError) and not os.path.exists(ruta):
            raise Danada("ya no está: %s" % ex)
        raise


def _bajar(url, parte, pz, cuenta):
    """Trae la pieza a parte, siguiendo desde lo que hubiera. Insiste mientras llegue algo; SIN_RED_S sin nada = se deja."""
    vez, algo, base = 0, time.monotonic(), cuenta.hechos
    while True:
        hay = os.path.getsize(parte) if os.path.exists(parte) else 0
        if hay > pz["tam"]:
            os.remove(parte)
            hay = 0
        cuenta.hechos = base + hay
        if hay == pz["tam"]:
            return
        try:
            cab = {"User-Agent": "TrailerAutomatico"}
            if hay:
                cab["Range"] = "bytes=%d-" % hay
            if url.startswith("file:"):
                o = open(urllib.request.url2pathname(urllib.request.urlparse(url).path), "rb")
                o.seek(hay)
                sigue = True
            else:
                o = urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=60,
                                           context=rutas.contexto_ssl() if url.startswith("https:") else None)
                sigue = getattr(o, "status", 200) == 206
            with o, open(parte, "ab" if sigue else "wb") as f:
                if not sigue:
                    cuenta.hechos = base
                while True:
                    b = o.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    vez, algo = 0, time.monotonic()
                    cuenta.sumar(len(b))
        except Cancelado:
            raise
        except urllib.error.HTTPError as ex:
            if ex.code in (400, 401, 403, 404, 410):       # no está publicada: insistir no la hace aparecer
                raise
            motivo = ex
        except http.client.HTTPException as ex:            # cortada a media lectura
            motivo = ConnectionError(str(ex))
        except OSError as ex:
            if ex.errno == errno.ENOSPC or isinstance(ex, FileNotFoundError):
                raise
            motivo = ex
        else:
            continue
        if time.monotonic() - algo > SIN_RED_S or (vez >= 4 and not os.path.exists(parte)):
            raise motivo
        vez += 1
        for _ in range(4 * min(30, 2 ** vez)):             # se espera cada vez un poco más, sin dejar de atender el «parar»
            cuenta.sumar()
            time.sleep(0.25)


# -------------------------------------------------------------------------------------------------------- poner las IA
def _va(tmp):
    try:
        with open(os.path.join(tmp, ".va.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _hechas(ia):
    """Los nombres de las piezas de esa IA que ya se pusieron la vez anterior."""
    v = _va(_ruta(ia["carpeta"]) + ".poniendo")
    return set(v.get("hechas") or []) if v.get("huella") == ia["huella"] else set()


def _cambiar(tmp, final):
    """La carpeta entera a su sitio, de una vez; la de antes se quita después."""
    viejo = final + ".viejo"
    shutil.rmtree(_largo(viejo), ignore_errors=True)
    for vez in range(8):                                   # el antivirus mira un instante lo recién escrito
        try:
            if os.path.exists(final):
                os.replace(_largo(final), _largo(viejo))
            os.replace(_largo(tmp), _largo(final))
            break
        except OSError:
            if not os.path.exists(final) and os.path.exists(viejo):
                os.replace(_largo(viejo), _largo(final))
            if vez == 7:
                if not os.path.exists(final):
                    raise
                # la de antes está abierta (el programa la está usando): la nueva espera al lado y ia_propia la cambia en cuanto pueda
                shutil.rmtree(_largo(final + ".nuevo"), ignore_errors=True)
                os.replace(_largo(tmp), _largo(final + ".nuevo"))
                return
            time.sleep(0.25 * (vez + 1))
    shutil.rmtree(_largo(viejo), ignore_errors=True)


def _apuntar(ia):
    reg = _registro()
    reg[ia["id"]] = {"huella": ia["huella"], "fecha": time.strftime("%Y-%m-%d %H:%M"), "version": rutas.version()}
    _escribir_json(REGISTRO, {"formato": 1, "puestas": reg})


def _disco(ruta):
    if rutas.ES_WIN:
        return os.path.splitdrive(os.path.abspath(ruta))[0] or "este disco"
    p = os.path.abspath(ruta).split("/")
    return p[2] if len(p) > 2 and p[1] == "Volumes" else "la Mac"


def _libres():
    d = CARPETA
    while not os.path.isdir(d) and os.path.dirname(d) != d:
        d = os.path.dirname(d)
    return shutil.disk_usage(d).free


def _cuentas(ias, donde, base):
    """(bytes por poner, de las piezas de aquí, de internet, los que no hay de dónde sacar, cuántas piezas de esas, bytes que faltan de
    sitio)"""
    ocupan = aqui = red = nada = sin = mayor = 0
    for ia in ias:
        hechas, total = _hechas(ia), sum(p["tam"] for p in ia["piezas"])
        for p in ia["piezas"]:
            if p["n"] in hechas:
                continue
            ocupan += ia["puesto"] * p["tam"] // max(1, total)
            if donde.get(p["n"]):
                aqui += p["tam"]
            elif base:
                red += p["tam"]
                mayor = max(mayor, p["tam"])
            else:
                nada += p["tam"]
                sin += 1
    return ocupan, aqui, red, nada, sin, max(0, ocupan + mayor + MARGEN - _libres()) if ocupan else 0


def cuanto(extra=None):
    """Lo que contesta «cuanto_ias» (compilar/CONTRATO_IAS.md, 3)."""
    if apagadas(extra) and de_su_pagina():               # (27-dic) sin piezas al lado: de la página oficial de cada una
        import ia_origen
        return ia_origen.cuanto()
    ind = None if apagadas(extra) else indice()
    if ind is None or not nivel():
        return (0, _libres(), 0, 0, 0, 0, 0)
    ias = falta(ind)
    donde = buscar([p for ia in ias for p in ia["piezas"]], extra) if ias else {}
    ocupan, aqui, red, nada, _, mal = _cuentas(ias, donde, _base(ind))
    return (ocupan, _libres(), aqui, red + nada, len(ias), len(de_aqui(ind)), mal)


class _Turno:
    """Dos a la vez se pisarían las piezas (el instalador abierto otra vez mientras el de antes acaba)."""

    def __enter__(self):
        os.makedirs(CARPETA, exist_ok=True)
        self.f = open(os.path.join(CARPETA, "poniendo.lock"), "a+b")
        try:
            if rutas.ES_WIN:
                import msvcrt
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.f.close()
            raise Fallo("otro", 0, "ya se están poniendo", "Las IA ya se están poniendo en otra ventana.")
        return self

    def __exit__(self, *_):
        self.f.close()


class _Despierto:
    """Que el equipo no se duerma mientras (con la tapa abierta y sin tocarlo, son minutos u horas)."""

    def __enter__(self):
        self.p = None
        try:
            if rutas.ES_WIN:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
            elif rutas.ES_MAC:
                self.p = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        except Exception:
            pass
        return self

    def __exit__(self, *_):
        try:
            if rutas.ES_WIN:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            elif self.p:
                self.p.terminate()
        except Exception:
            pass


class _Sitios:
    """De dónde sale cada pieza: las que hay en el equipo y, si no, de internet."""

    def __init__(self, est, cuenta, piezas, donde, base, extra):
        self.est, self.cuenta, self.piezas, self.donde, self.base = est, cuenta, piezas, donde, base
        self.extra, self.a_fondo, self.ultimo = extra, False, None

    def decir(self, que, cual=""):
        if self.ultimo != (que, cual):
            self.ultimo = (que, cual)
            self.est.linea("FUENTE", que, cual)

    def del_disco(self, ia, k, tmp):
        n = ia["piezas"][k]["n"]
        while self.donde.get(n):
            ruta = self.donde[n].pop(0)
            self.decir("disco", os.path.dirname(ruta))
            try:
                _de(ruta, ia, k, tmp, self.cuenta)
                return True
            except Danada as ex:
                self.est.linea("AVISO", "Una pieza de %s está dañada en %s (%s): se busca en otro sitio" % (
                    ia["nombre"], os.path.dirname(ruta), ex))
                if not self.a_fondo:                       # ¿hay otra copia en otro disco? Se mira una sola vez
                    self.a_fondo = True
                    for otra, rs in buscar(self.piezas, self.extra, True).items():
                        ya = self.donde.setdefault(otra, [])
                        ya += [r for r in rs if r not in ya and r != ruta]
        return False

    def de_internet(self, ia, k, tmp):
        pz, antes = ia["piezas"][k], self.cuenta.hechos
        if not self.base:
            return False
        self.decir("internet")
        os.makedirs(BAJANDO, exist_ok=True)
        parte = os.path.join(BAJANDO, pz["n"] + ".parte")
        for _ in range(2):
            try:
                _bajar(self.base + pz["n"], parte, pz, self.cuenta)
                _de(parte, ia, k, tmp, self.cuenta, contar=False)
                os.remove(parte)
                return True
            except Danada as ex:                           # llegó mal: otra vez de cero, una sola
                self.cuenta.hechos = antes
                os.remove(parte)
                self.est.linea("AVISO", "Una pieza de %s llegó mal de internet (%s)" % (ia["nombre"], ex))
            except OSError as ex:
                self.cuenta.hechos = antes
                if not isinstance(ex, urllib.error.URLError) and not isinstance(ex, (ConnectionError, TimeoutError)):
                    raise                                  # el disco de aquí, no la red
                self.base = None                           # sin internet (o sin publicar): no se insiste con cada una
                self.est.linea("AVISO", "No se pudo traer de internet lo que falta: %s" % str(ex)[:120])
                return False
        return False


def _estrenar(ia, sitios):
    """Abre el motor recién puesto una vez. La primera, el antivirus (o macOS) mira sus archivos uno a uno: 45 s MEDIDOS aquí, más en un equipo
    lento, y el programa solo espera 120. Que sea ahora; y si en este equipo no arranca, que quede dicho."""
    if not ia.get("arranca"):
        return
    final, t0, p = _ruta(ia["carpeta"]), time.monotonic(), None
    try:
        p = subprocess.Popen([os.path.join(final, *ia["arranca"][0].split("/"))] + ia["arranca"][1:], cwd=final, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=rutas.SIN_VENTANA)
        while p.poll() is None and time.monotonic() - t0 < 300:
            sitios.cuenta.sumar()                          # sigue dando señales de vida, y atiende el «parar»
            time.sleep(0.25)
        mal = "no contestó en 5 minutos" if p.poll() is None else "código %d" % p.returncode if p.returncode else ""
    except OSError as ex:
        mal = str(ex)[:120]
    finally:
        if p and p.poll() is None:
            p.kill()
    if mal:
        sitios.est.linea("AVISO", "%s no arranca en este equipo (%s): las IA que lo usan se quedarán sin contestar" % (ia["nombre"], mal))


def _una(ia, sitios):
    """Pone una IA entera. False si alguna de sus piezas no está en ningún sitio (lo ya puesto de ella se queda para la próxima)."""
    final = _ruta(ia["carpeta"])
    tmp, hechas = final + ".poniendo", _hechas(ia)
    if not hechas:
        shutil.rmtree(_largo(tmp), ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    for k, pz in enumerate(ia["piezas"]):
        if pz["n"] in hechas:
            continue
        if not sitios.del_disco(ia, k, tmp) and not sitios.de_internet(ia, k, tmp):
            return False
        hechas.add(pz["n"])
        _escribir_json(os.path.join(tmp, ".va.json"), {"huella": ia["huella"], "hechas": sorted(hechas)})
    for nombre, tam in [a[:2] for a in (ia["archivos"] if ia["clase"] == "crudo" else ia["testigos"])]:
        r = _largo(os.path.join(tmp, *nombre.split("/")))
        if not os.path.exists(r) or os.path.getsize(r) != tam:
            shutil.rmtree(_largo(tmp), ignore_errors=True)
            raise Fallo("otro", 0, nombre, "%s no quedó entera (%s): vuelve a intentarlo." % (ia["nombre"], nombre))
    os.remove(os.path.join(tmp, ".va.json"))
    _cambiar(tmp, final)
    _apuntar(ia)
    _estrenar(ia, sitios)
    return True


def poner(est, extra=None):
    """Pone todas las que falten. Devuelve el texto final; Cancelado o Fallo si no se pudo."""
    if apagadas(extra) and de_su_pagina():
        import ia_origen
        return ia_origen.poner(est)
    if apagadas(extra):
        return "Las IA, como estaban."
    if not nivel():
        texto = "Las IA grandes piden una Mac con chip M y macOS %d o más nuevo. El programa funciona sin ellas." % MACOS_MINIMO
        est.linea("AVISO", texto)
        return texto
    ind = indice()
    if ind is None:
        raise Fallo("otro", 0, "sin índice", "Esta versión del programa no trae el índice de las IA.")
    with _Turno(), _Despierto():
        ias, van = falta(ind), len(de_aqui(ind))
        if not ias:
            return "%d IA listas" % van
        donde, base = buscar([p for ia in ias for p in ia["piezas"]], extra), _base(ind)
        ocupan, aqui, red, nada, sin, mal = _cuentas(ias, donde, base)
        if mal:
            raise Fallo("sin_sitio", mal, _disco(CARPETA), "Faltan %s GB libres en %s para las IA." % (_gb(mal), _disco(CARPETA)))
        if nada and not aqui:
            raise Fallo("faltan_piezas", nada, sin, "Falta la carpeta IA que viene con el instalador.")
        total = sum(p["tam"] for ia in ias for p in ia["piezas"])
        cuenta = _Cuenta(est, total, sum(p["tam"] for ia in ias for p in ia["piezas"] if p["n"] in _hechas(ia)))
        sitios, pendientes = _Sitios(est, cuenta, [p for ia in ias for p in ia["piezas"]], donde, base, extra), []
        try:
            for k, ia in enumerate(ias):
                est.linea("IA", k + 1 + van - len(ias), van, ia["id"], ia["nombre"], ia["para"])
                cuenta.nombre = ia["nombre"]
                cuenta.sumar(0, True)
                if not _una(ia, sitios):
                    pendientes.append(ia)
        except Cancelado:
            raise Fallo("cancelado", cuenta.hechos, total, "Las IA se quedaron a medias. Al abrir otra vez el instalador, siguen donde iban.")
        except OSError as ex:
            if ex.errno == errno.ENOSPC:
                raise Fallo("sin_sitio", _cuentas(falta(ind), donde, base)[5] or MARGEN, _disco(CARPETA),
                            "Se llenó %s mientras se ponían las IA." % _disco(CARPETA))
            raise Fallo("disco", 0, str(ex)[:160], "No se pudo escribir en %s." % _disco(CARPETA))
        if not pendientes:                                 # (si se cayó la red, lo bajado a medias sirve para la próxima)
            shutil.rmtree(BAJANDO, ignore_errors=True)
        else:
            piezas = [p for ia in pendientes for p in ia["piezas"] if p["n"] not in _hechas(ia) and not donde.get(p["n"])]
            raise Fallo("faltan_piezas", sum(p["tam"] for p in piezas), len(piezas), "Falta%s %d IA por poner: %s." % (
                "n" if len(pendientes) > 1 else "", len(pendientes), ", ".join(ia["nombre"] for ia in pendientes[:4])))
        return "%d IA listas" % van


# --------------------------------------------------------------------------------------------- las tareas del instalador
def _simular(est, extra):
    """Las líneas de verdad sin piezas ni disco, para hacer y probar las ventanas."""
    dura, falla = float(os.environ["TRAILER_IA_SIMULA"] or 5), os.environ.get("TRAILER_IA_SIMULA_FALLO") or ""
    ind = indice()
    ias = [(ia["id"], ia["nombre"], ia["para"]) for ia in de_aqui(ind)] if ind else [
        ("motor", "PyTorch", "hace andar a las demás"), ("gemma_12b", "Gemma 4", "ve y describe cada toma"),
        ("whisper_grande", "Whisper", "escribe lo que se dice"), ("clip", "CLIP", "encuentra los momentos")] * 8
    total, t0, va = 25100000000, time.monotonic(), -1
    est.linea(*(("FUENTE", "disco", extra) if extra else ("FUENTE", "internet", "")))
    cuenta = _Cuenta(est, total)
    while True:
        k = min(1.0, (time.monotonic() - t0) / max(0.1, dura))
        if k >= 1.0:
            return "%d IA listas" % len(ias)
        if int(k * len(ias)) != va:
            va = int(k * len(ias))
            est.linea("IA", va + 1, len(ias), *ias[va])
            cuenta.nombre = ias[va][1]
        try:
            cuenta.sumar(int(total * k) - cuenta.hechos)
        except Cancelado:
            raise Fallo("cancelado", cuenta.hechos, total, "Las IA se quedaron a medias. Al abrir otra vez el instalador, siguen donde iban.")
        if falla and k > 0.35:
            raise Fallo(falla, 0 if falla in ("disco", "otro") else 12000000000,
                        "4" if falla == "faltan_piezas" else str(total) if falla == "cancelado" else _disco(CARPETA),
                        "No se pudieron poner todas las IA (simulado: %s)." % falla)
        time.sleep(0.1)


def tarea(nombre, est, extra=None):
    """Lo que corre `--tarea cuanto_ias|poner_ias`. Devuelve el código de salida del proceso."""
    extra = (extra or "").strip().strip('"') or None
    simula = os.environ.get("TRAILER_IA_SIMULA")
    try:
        if nombre == "cuanto_ias":
            c = (25100000000, _libres(), 25100000000 if extra else 0, 0 if extra else 25100000000, 31, 31, 0) if simula else cuanto(extra)
            est.fin(True, "|".join(str(int(x)) for x in c))
            return 0
        texto = _simular(est, extra) if simula else poner(est, extra)
        if not simula:
            _al_registro("Las IA del instalador: " + texto)
        est.fin(True, texto)
        return 0
    except Fallo as ex:
        if not simula:
            _al_registro("Las IA del instalador no se terminaron (%s, %d, %s): %s" % (ex.codigo, ex.numero, ex.dato, ex))
        est.linea("FALLO", ex.codigo, ex.numero, ex.dato)
        est.fin(False, str(ex))
        return SALIDAS.get(ex.codigo, 1)


def _al_registro(texto):
    try:
        import registro
        registro.info(texto)
    except Exception:
        pass


# ------------------------------------------------------------------------------------------------------------ a mano
def comprobar(ind=None, decir=print):
    """Relee lo puesto por el paquete y lo compara con su sha256. Devuelve los nombres de las IA que no están bien."""
    ind, mal = ind or indice(), []
    for ia in de_aqui(ind) if ind else []:
        base = ia["carpeta"] + "/"
        if not puesta(ia):
            decir("%-24s FALTA" % ia["id"])
            mal.append(ia["id"])
            continue
        if ia["clase"] != "crudo" or not all(_mide(base + a[0], a[1]) for a in ia["archivos"]):
            decir("%-24s está (%s)" % (ia["id"], "motor" if ia["clase"] != "crudo" else "la que ya tenía"))
            continue
        for nombre, _, sha in ia["archivos"]:
            h = hashlib.sha256()
            with open(_largo(_ruta(base + nombre)), "rb") as f:
                for b in iter(lambda: f.read(BLOQUE), b""):
                    h.update(b)
            if h.hexdigest() != sha:
                decir("%-24s MAL: %s" % (ia["id"], nombre))
                mal.append(ia["id"])
                break
        else:
            decir("%-24s bien" % ia["id"])
    return mal


def _consola(args):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    que, extra = (args + ["estado"])[0], args[1] if len(args) > 1 else None
    if que in ("cuanto", "poner"):
        import tareas
        return tarea(que + "_ias", tareas.Estado(None), extra)
    if que == "comprobar":
        return 1 if comprobar() else 0
    ind = indice()
    if ind is None:
        print("Sin índice (o con la firma mal):", ruta_indice())
        return 1
    reg = _registro()
    for ia in ind["ias"]:
        print("%-24s %7s GB  %-8s %-10s %s · %s" % (ia["id"], _gb(ia["puesto"]), "+".join(ia["en"]),
                                                  "puesta" if puesta(ia, reg) else "falta", ia["nombre"], ia["licencia"]))
    print("Este equipo: %s · carpeta: %s" % (nivel(), CARPETA))
    return 0


if __name__ == "__main__":
    sys.exit(_consola(sys.argv[1:]))

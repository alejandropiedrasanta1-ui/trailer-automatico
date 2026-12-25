# -*- coding: utf-8 -*-
"""
mudanza.py - (24-dic, la persona: «que el instalador seleccione dónde se va a instalar todo, sin excepción, que no salga nada de
esa carpeta que escoja o disco diferente») Pasa a la CASA nueva (rutas.CASA) lo que guardó una instalación anterior: los
datos (ajustes, análisis, IA, trabajo), la licencia, los proxies, lo copiado de memorias USB y los eventos terminados. Lo llama
el instalador con `TrailerAutomatico.exe --tarea mudar <estado.txt>`, ya desde el programa nuevo y con el viejo cerrado.

LA MUDANZA NO BORRA NADA. (La primera versión quitaba lo de antes ella sola: una revisión demostró diez maneras de perder
archivos así —un corte, un archivo nuevo, volver a una carpeta de antes, un disco que se desconecta—.)
  · En OTRO disco copia a <casa>/.mudanza, comprueba y vuelve a mirar hasta que no cambie nada; con todo ahí, pasa a su sitio. Lo de
    antes se queda donde estaba, entero. Cuando el programa ya trabaja en la casa pregunta «¿Libero 112 GB de C:?» (pendiente) y
    solo entonces se quita (liberar): cada carpeta se aparta primero, lo que no se vio llegar pasa a la casa y en su lugar queda
    un enlace de carpeta (0 bytes): los proyectos de DaVinci que ya existen buscan ahí sus fotos derechas, intros y proxies.
  · En el MISMO disco cada carpeta cambia de sitio ENTERA, al instante, o no se mueve ninguna; el enlace queda ya.
  · Si en la casa hay un archivo distinto con ese nombre, se quedan los dos: «x (de antes).ext».
Un corte no pierde nada: la próxima vez sigue donde iba. Lo que quede por terminar va en Datos/mudanza.json. Las carpetas del
material de la persona no se tocan nunca. Y .mudanza TAMPOCO se vacía sin mirar (25-dic, DEMOSTRADO: quien cancelaba, borraba de C: lo que creía ya
pasado y volvía a instalar perdía lo único que quedaba): de ahí solo se va lo que se comprueba byte a byte que está en la casa; lo demás pasa a ella
(_lo_de_otros_intentos). Lo que se quedó en OTRA carpeta que se canceló, igual (recoger_cortadas).
Se prueba con herramientas/probar_mudanza.py (con --discos, entre dos discos de verdad) y probar_instalador.py.
"""
import gzip
import json
import os
import re
import shutil
import stat
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import rutas

EN_CAMINO = ".mudanza"                               # <casa>/.mudanza: lo copiado que aún no está en su sitio
VIEJO = ".viejo"                                     # lo de antes, ya en la casa, mientras se borra (liberar)
A_MEDIAS = ".~trailer"                               # un archivo que aún se está copiando
LLEVO = "llevo.txt"                                  # <casa>/.mudanza/llevo.txt: los bytes que ya llegaron (el instalador lo descuenta de lo que hace falta)
CORTADA = "mudanza_cortada.txt"                      # en el Datos de donde sale: las carpetas a las que se empezó a pasar y no se terminó, una por línea (Instalador.cs propone la última)
APARTE = "aparte"                                    # <casa>/.mudanza/aparte: lo copiado en otro intento que ya no está así en su sitio (_recoger mira qué es)
NO_VIAJA = {"actualizacion", "temporal", "cache", CORTADA}      # de Datos: se bajan o se rehacen solos
SE_REHACE = ("proxies\\", "datos\\analisis\\cuadros\\", "datos\\miniaturas\\", "datos\\respaldos\\")    # lo que quita «Borrar caché» (limpieza)
DEL_PROGRAMA = ("proxies\\", "datos\\")              # si llegó y ya no está, lo quitó el programa: no vuelve (un armado_en_curso.json viejo ofrecería seguirlo)
SUYOS = ("mudanza.json", "casa.txt")                 # los apuntes de cada casa, en su Datos: los de antes no valen en la nueva (_es_apunte)
VITALES = ("config.json", "config.json.bak", "analisis\\estado_programa.json")     # en el mismo disco no hay otra copia: al disco antes de seguir
SOBRA = "Lo de antes"                                # <casa>/Lo de antes: al volver a una casa sin liberar, lo que en la otra se renombró o se borró
MARGEN_GB = 2.0
CUESTA = 1 << 19                                     # abrir y cerrar un archivo cuenta como copiar 0,5 MB más, para saber cuánto queda (medido entre dos SSD: 0,2; en uno de platos, más de 1)
COPIADO = "Material copiado"                         # con casa, las copias de memorias USB (motor._destino_usb)
_FUENTES = r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"
_FICHA = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + rutas.NOMBRE_APP      # Configuración > Aplicaciones (Instalador.cs, Registrar)


class NoCabe(Exception):
    """No se puede (sin sitio, algo abierto, carpeta equivocada) y no se tocó nada: el texto lo lee la persona."""


# ---------------------------------------------------------------- carpetas y archivos
def es_enlace(ruta):
    """¿Es un enlace de carpeta (junction) o simbólico? Esos no se recorren ni se borran por dentro. (Una carpeta de OneDrive
    también es un punto de reanálisis, pero no es un enlace: por eso no se mira el atributo.)"""
    try:
        return os.path.islink(ruta) or os.path.isjunction(ruta)
    except (OSError, ValueError):
        return False


def _nc(ruta):
    return os.path.normcase(os.path.abspath(ruta)).rstrip("\\/")


def _dentro(a, de):
    """¿`a` es la carpeta `de` o está dentro de ella? (tal como están escritas)"""
    return (_nc(a) + os.sep).startswith(_nc(de) + os.sep)


def _mismo_sitio(a, b):
    """¿Son la misma carpeta, o una está dentro de la otra, SIGUIENDO los enlaces? Es lo que hay que mirar antes de quitar nada:
    al volver a una carpeta de antes, su «Datos» es un enlace a la de ahora, y quitar «lo de antes» era borrar lo único que había."""
    a, b = os.path.realpath(a), os.path.realpath(b)
    return _dentro(a, b) or _dentro(b, a)


def _largo(ruta):
    """La ruta con el prefijo de Windows, siempre: pasa de 260 letras (los cuadros del análisis llevan nombres largos) y admite
    nombres que acaban en espacio o punto (abspath se los quitaría: por eso se une antes con la ruta ya con prefijo)."""
    if not rutas.ES_WIN or ruta.startswith("\\\\?\\"):
        return ruta
    r = ruta.replace("/", "\\") if os.path.isabs(ruta) and ".." not in ruta else os.path.abspath(ruta)
    return "\\\\?\\UNC\\" + r[2:] if r.startswith("\\\\") else "\\\\?\\" + r


def _mover(de, a):
    """os.rename que insiste un poco: el antivirus o el indexador miran un instante lo recién copiado y Windows no deja moverlo."""
    for vez in range(7):
        try:
            return os.rename(_largo(de), _largo(a))
        except PermissionError:
            if vez == 6:
                raise
            time.sleep(0.15 * (vez + 1))


def _borrar(ruta):
    """Una carpeta entera, también lo de solo lectura (rmtree se lo saltaba callado). Un enlace de dentro se quita sin tocar a dónde
    lleva. True si no quedó nada."""
    def otra(fn, p, _ex):
        try:
            os.chmod(p, stat.S_IWRITE)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(_largo(ruta), onexc=otra)
    return not os.path.lexists(_largo(ruta))


def _libre(ruta):
    """Un nombre que no exista: «x (de antes).mp4», «x (de antes 2).mp4»…"""
    base, ext = os.path.splitext(ruta)
    k, d = 1, "%s (de antes)%s" % (base, ext)
    while os.path.lexists(d):
        k += 1
        d = "%s (de antes %d)%s" % (base, k, ext)
    return d


def _el_mismo(o, d):
    """¿Es el MISMO archivo o carpeta por dos caminos (un enlace)?"""
    try:
        return os.path.samefile(o, d)
    except OSError:
        return False


def _es_apunte(d):
    """¿Es el mudanza.json o el casa.txt de ESTA casa? Solo los de su Datos: un «casa.txt» que la persona guardó en un evento es suyo."""
    return os.path.basename(d) in SUYOS and _nc(os.path.dirname(d).replace("\\\\?\\", "")) == _nc(rutas.DATOS)


def _abrir(p):
    """Para leer sin estorbar: mientras tanto otro programa puede renombrar o quitar ese archivo (con open() Windows no le deja)."""
    try:
        import msvcrt
        import _winapi
    except ImportError:
        return open(p, "rb", buffering=0)
    return os.fdopen(msvcrt.open_osfhandle(_winapi.CreateFile(p, 0x80000000, 7, 0, 3, 0x08000000, 0), os.O_RDONLY | os.O_BINARY), "rb", 0)


def _iguales(o, d):
    """¿El mismo contenido, byte a byte? (filecmp los lee de 8 en 8 KB: con 112 GB eran minutos de más. Los grandes, los dos discos a la vez.)"""
    n = os.path.getsize(o)
    if n != os.path.getsize(d):
        return False
    with _abrir(o) as f, _abrir(d) as g:
        if n <= 16 << 20:
            return f.read(n + 1) == g.read(n + 1)
        with ThreadPoolExecutor(1) as otro:
            while True:
                b = otro.submit(g.read, 8 << 20)
                a = f.read(8 << 20)
                if a != b.result():
                    return False
                if not a:
                    return True


def _identico(o, d, es_copia=True):
    """El mismo archivo: igual tamaño y fecha (un .json con las rutas ya corregidas conserva la fecha), o igual byte a byte.
    es_copia=False: `o` es lo único que hay (mismo disco) y se va a borrar: solo vale byte a byte."""
    a, b = os.stat(o), os.stat(d)
    if es_copia and abs(a.st_mtime - b.st_mtime) < 2.5 and (a.st_size == b.st_size or o.lower().endswith((".json", ".json.bak"))):
        return True
    return _iguales(o, d)


_XMP = b"http://ns.adobe.com/xap/1.0/\x00"


def _partes(ruta):
    """[(dónde, cuánto)] de lo que lleva una toma quitando las etiquetas: lo que metadatos.py deja byte a byte como estaba cuando escribe
    dentro al armar (de un JPG, todo menos el paquete XMP; de un MP4/MOV, todo menos «udta», que va en el índice del final). [] si no es
    una toma o no se entiende entera: esa solo vale si es igual byte a byte."""
    ext, fin, out = os.path.splitext(ruta)[1].lower(), os.path.getsize(ruta), []
    if ext not in (".jpg", ".jpeg", ".mp4", ".mov", ".m4v"):
        return []
    with _abrir(ruta) as f:
        def lee(donde, n):
            f.seek(donde)
            return f.read(n)

        def atomos(ini, hasta):
            hay = []                                     # [(tipo, dónde, cuánto, cabecera)], o [] si no cuadran hasta el último byte
            while ini < hasta:
                h = lee(ini, 16)
                n, cab = int.from_bytes(h[:4], "big"), 8
                if n == 1:
                    n, cab = int.from_bytes(h[8:16], "big"), 16
                n = n or hasta - ini
                if len(h) < cab or n < cab or ini + n > hasta:
                    return []
                hay.append((h[4:8], ini, n, cab))
                ini += n
            return hay
        if ext in (".jpg", ".jpeg"):
            pos = 2 if lee(0, 2) == b"\xff\xd8" else fin
            while True:
                h = lee(pos, 4 + len(_XMP))
                if len(h) < 4 or h[0] != 0xFF:
                    return []
                if h[1] == 0xDA:                         # la imagen, hasta el final
                    return out + [(pos, fin - pos)]
                n = 2 if h[1] == 0x01 or 0xD0 <= h[1] <= 0xD8 else 2 + int.from_bytes(h[2:4], "big")
                if h[1] != 0xE1 or h[4:] != _XMP:
                    out.append((pos, n))
                pos += n
        arriba = atomos(0, fin)
        tipos = [x[0] for x in arriba]
        k = tipos.index(b"moov") if b"moov" in tipos else 0
        if b"mdat" not in tipos[:k] or b"mdat" in tipos[k:]:       # (con el índice delante, metadatos.py no escribe dentro)
            return []
        dentro = atomos(arriba[k][1] + arriba[k][3], arriba[k][1] + arriba[k][2])
        if not any(x[0] == b"trak" for x in dentro):
            return []
        return [(p, n) for tipo, p, n, _c in arriba[:k] + dentro + arriba[k + 1:] if tipo != b"udta"]


def _misma_toma(o, x):
    """¿Son la misma, byte a byte, etiquetas aparte? Al armar cambian el nombre y el tamaño de una toma; la imagen y el sonido, no."""
    if _iguales(o, x):
        return True
    a, b = _partes(o), _partes(x)
    if not a or [n for _p, n in a] != [n for _p, n in b]:
        return False
    with _abrir(o) as f, _abrir(x) as g:
        for (p, n), (q, _n) in zip(a, b):
            f.seek(p)
            g.seek(q)
            while n > 0:
                u, v = f.read(min(n, 4 << 20)), g.read(min(n, 4 << 20))
                if not u or u != v:
                    return False
                n -= len(u)
    return True


def enlazar(desde, hacia):
    """Un enlace de carpeta en `desde` que lleva a `hacia` (Windows, sin administrador). True si quedó."""
    try:
        import _winapi
        os.makedirs(os.path.dirname(desde), exist_ok=True)
        _winapi.CreateJunction(hacia, desde)
        return os.path.isdir(desde)
    except (ImportError, OSError):
        return False


def recorrer(raiz, saltar=(), fallos=None, enlaces=None, carpetas=None, avisar=None):
    """[(ruta relativa, tamaño, fecha)] de todos los archivos; saltar: carpetas del primer nivel. Los enlaces no se siguen (van a
    `enlaces`) y las carpetas, vacías o no, a `carpetas`. Lo que no se deja leer va a `fallos`; sin esa lista, es un error:
    saltárselo callado era perderlo (VISTO en probar_mudanza con una carpeta de nombre largo)."""
    out, pila, base = [], [""], _largo(raiz)
    while pila:
        rel = pila.pop()
        try:
            with os.scandir(os.path.join(base, rel) if rel else base) as it:
                for e in it:
                    r = os.path.join(rel, e.name) if rel else e.name
                    if not rel and e.name in saltar:
                        continue
                    if e.is_symlink() or e.is_junction():        # (ya viene en la lista: es_enlace abría cada archivo dos veces)
                        if enlaces is not None:
                            enlaces.append(r)
                    elif e.is_dir(follow_symlinks=False):
                        pila.append(r)
                        if carpetas is not None:
                            carpetas.append(r)
                    elif e.is_file(follow_symlinks=False):
                        s = e.stat(follow_symlinks=False)
                        out.append((r, s.st_size, s.st_mtime))
                        if avisar and not len(out) % 1000:
                            avisar(len(out))
        except OSError as ex:
            if fallos is None:
                raise
            fallos.append("%s (%s)" % (os.path.join(raiz, rel), ex))
    return out


def _saltar(a):
    return NO_VIAJA if a == "Datos" else ()


def _igual(ruta, tam, fecha):
    try:
        s = os.stat(ruta)
        return s.st_size == tam and abs(s.st_mtime - fecha) < 2.5
    except OSError:
        return False


def _copiar(o, d, tam, fecha, avisar=lambda _n: None):
    """Un archivo, con su fecha y sus atributos, comprobando que llegó entero (primero con otro nombre: nunca uno a medias)."""
    os.makedirs(os.path.dirname(d), exist_ok=True)
    tmp = d + A_MEDIAS
    with open(o, "rb", buffering=0) as a, open(tmp, "wb", buffering=0) as b:
        buf, sin = memoryview(bytearray(8 << 20 if tam > (4 << 20) else 1 << 18)), 0
        while True:
            n = a.readinto(buf)
            if not n:
                break
            b.write(buf[:n])
            sin += n
            if sin >= 256 << 20:                     # que vaya llegando al disco: si no, llena la memoria del equipo y el avance va a tirones
                os.fsync(b.fileno())
                sin = 0
            avisar(n)
        if tam >= 8 << 20:                           # (con un corte de luz justo después, un video se quedaba con su tamaño y su fecha, y dentro ceros)
            os.fsync(b.fileno())
    if os.path.getsize(tmp) != tam:
        raise OSError("«%s» no llegó entero" % os.path.basename(o))
    try:                                             # «video.mp4:trailer», el análisis que viaja con cada toma (flujo NTFS)
        with open(o + ":trailer", "rb") as a, open(tmp + ":trailer", "wb") as b:
            shutil.copyfileobj(a, b)
    except OSError:
        pass
    os.utime(tmp, (fecha, fecha))
    os.replace(tmp, d)
    try:                                             # oculto o de solo lectura, como estaba
        import ctypes
        atr = os.stat(o).st_file_attributes & 0x3
        if atr:
            ctypes.windll.kernel32.SetFileAttributesW(d, atr)
    except (AttributeError, OSError):
        pass


def _juntar(de, a, manda_la_casa=False, relevo=False, tercos=None, es_copia=False):
    """Pasa `de` a `a` en el mismo disco sin perder nada: lo que no está, cambia de sitio; las carpetas se juntan; con dos archivos
    distintos del mismo nombre queda el más nuevo (o el de la casa) y el otro, al lado, como «x (de antes).ext».
    relevo: lo de `a` es una copia anterior de lo mismo (se sigue tras un corte): el más nuevo la releva, sin «(de antes)».
    tercos: aquí va lo que no se deja mover (se queda en `de`); sin esa lista, es un error."""
    de, a = _largo(de), _largo(a)
    if os.path.isfile(a):                                # un archivo de la persona que se llama como una de nuestras carpetas
        _mover(a, _libre(a))
    if not os.path.lexists(a):
        os.makedirs(os.path.dirname(a), exist_ok=True)
        try:
            return _mover(de, a)
        except OSError:
            if tercos is None:
                raise
            os.makedirs(a, exist_ok=True)                # la carpeta entera no se deja: lo que lleva dentro, uno a uno
    for nombre in os.listdir(de):
        o, d = os.path.join(de, nombre), os.path.join(a, nombre)
        dos = os.path.isfile(o) and os.path.isfile(d)
        try:
            if not os.path.lexists(d):
                _mover(o, d)
            elif os.path.isdir(o) and os.path.isdir(d) and not es_enlace(o):
                _juntar(o, d, manda_la_casa, relevo, tercos, es_copia)
            elif _el_mismo(o, d):
                continue                             # es él mismo por otro camino (un enlace): no se toca
            elif dos and (_es_apunte(d) or _identico(o, d, es_copia)):
                os.chmod(o, stat.S_IWRITE)
                os.remove(o)
            elif dos and not manda_la_casa and os.path.getmtime(o) >= os.path.getmtime(d):
                try:
                    if relevo:
                        os.chmod(d, stat.S_IWRITE)
                        os.replace(o, d)
                    else:
                        _mover(d, _libre(d))
                        _mover(o, d)
                except PermissionError:              # el de la casa está abierto (el registro de esta misma mudanza): el de antes, al lado
                    _mover(o, _libre(d))
            else:
                _mover(o, _libre(d))
        except OSError:
            if tercos is None:
                raise
            tercos.append(o)
    try:
        os.rmdir(de)
    except OSError:
        pass


# ---------------------------------------------------------------- de dónde sale
def origenes(vieja=None):
    """[(de dónde, a dónde dentro de la casa, ¿dejar un enlace?)]. Si una de esas carpetas es un enlace a otro disco (la persona la
    llevó ahí para no llenar C:, o la dejó otra mudanza), lo que hay que pasar es lo del otro lado."""
    out, vistas = [], set()
    for suya, a, enlace in _origenes(vieja):
        for de in _de_verdad(suya, a):
            if any(_dentro(de, x) for x in vistas):
                continue                                 # viaja dentro de otra: Datos\licencia
            if rutas.CASA and _nc(os.path.realpath(de)) == _nc(os.path.realpath(os.path.join(rutas.CASA, a))):
                continue                                 # ya es lo de la casa
            vistas.add(_nc(de))
            out.append((de, a, enlace, suya))
    return out


def _de_verdad(suya, a):
    """[carpetas] donde está de verdad lo de `suya`: ella misma o, si es un enlace, a donde lleva. Si una mudanza a OTRA carpeta se cortó
    justo al moverlo, está repartido entre el .mudanza de aquella y su sitio en ella: las dos."""
    if not es_enlace(suya):
        return [suya] if os.path.isdir(suya) else []
    base, corte, _resto_ = os.readlink(suya).replace("\\\\?\\", "").partition(os.sep + EN_CAMINO + os.sep)
    return [x for x in ([os.path.join(base, a)] if corte else []) + [os.path.realpath(suya)] if os.path.isdir(x) and not es_enlace(x)]


def _origenes(vieja=None):
    """vieja: la casa anterior, si también la tenía."""
    if vieja:
        return [(os.path.join(vieja, x), x, True) for x in ("Datos", "Proxies", COPIADO, "EVENTOS TERMINADOS")]
    casa = os.path.expanduser("~")
    videos = rutas.carpeta_videos()
    datos = os.path.join(os.environ.get("LOCALAPPDATA") or casa, rutas.NOMBRE_APP)
    out = [(datos, "Datos", True),
           (os.path.join(casa, ".trailer_automatico"), os.path.join("Datos", "licencia"), True),
           (os.path.join(videos, rutas.NOMBRE_PROXIES), "Proxies", True),
           (os.path.join(videos, "MATERIAL TRAILER AUTOMATICO"), COPIADO, True)]
    # los eventos terminados del Escritorio («todo, sin excepción»): también pasan, y en el Escritorio queda su enlace para
    # seguir abriéndolos desde ahí. Si la persona eligió otra carpeta en Ajustes, esa se respeta
    try:
        with open(os.path.join(datos, "config.json"), encoding="utf-8") as f:
            elegida = json.load(f).get("carpeta_terminados")
    except (OSError, ValueError, AttributeError):
        elegida = None
    if not elegida:
        escritorio, nuestros = rutas._escritorio(), _apuntado().get("restos") or {}
        try:
            for d in sorted(os.listdir(escritorio)):
                p = os.path.join(escritorio, d)
                if d.startswith(rutas.PREFIJO_TERMINADO) and (os.path.isdir(p) or es_enlace(p)) and p not in nuestros:
                    out.append((p, os.path.join("EVENTOS TERMINADOS", d), "onedrive" not in escritorio.lower()))
        except OSError:
            pass
    return out


def _disco(ruta):
    """Algo que es igual en dos rutas del mismo disco (el número de volumen; si no se sabe, la letra)."""
    r = os.path.abspath(ruta)
    while not os.path.exists(r) and os.path.dirname(r) != r:
        r = os.path.dirname(r)
    try:
        return os.stat(r).st_dev
    except OSError:
        return os.path.splitdrive(r)[0].lower()


def cuanto(vieja=None):
    """(bytes, archivos) de lo que pasaría a la casa: lo dice el instalador antes de empezar."""
    b = n = 0
    for de, a, _e, _suya in origenes(vieja):
        for _r, tam, _f in recorrer(de, _saltar(a), []):
            b, n = b + tam, n + 1
    return b, n


# ---------------------------------------------------------------- las rutas guardadas
def _formas(ruta):
    """Cómo puede estar escrita una carpeta dentro de un .json: tal cual o en minúsculas (claves con normcase), con las barras dobles
    o al revés, con o sin acentos escapados. (Sin quitar las repetidas: van emparejadas con las de la carpeta nueva.)"""
    r = os.path.abspath(ruta)
    return [json.dumps(z, ensure_ascii=a)[1:-1] for x in (r, r.lower()) for z in (x, x.replace("\\", "/")) for a in (True, False)]


def corregir_rutas(datos, cambios, tope_mb=80):
    """En los .json de `datos` (menos los de los modelos), las carpetas de antes pasan a ser las de ahora, de una sola pasada (la nueva
    puede llevar dentro el nombre de la vieja). cambios = [(antes, ahora)]. Devuelve cuántos archivos cambió."""
    formas = {}
    for antes, ahora in cambios:
        for a, b in zip(_formas(antes), _formas(ahora)):
            formas.setdefault(a.lower(), b)
    if not formas:
        return 0
    rx = re.compile("(?:%s)(?=[\\\\/\"]|$)" % "|".join(re.escape(a) for a in sorted(formas, key=len, reverse=True)), re.I)

    def ahora_es(m):
        b = formas[m.group(0).lower()]
        return b.lower() if m.group(0) == m.group(0).lower() else b
    def uno(x):
        rel, tam, fecha = x
        if not rel.lower().endswith((".json", ".json.bak")) or tam > tope_mb << 20 or rel.lower() == "mudanza.json":
            return 0                                 # (mudanza.json se pone al día aparte: _al_dia)
        p = os.path.join(_largo(datos), rel)
        try:
            with open(p, encoding="utf-8", newline="") as f:
                t = f.read()
        except (OSError, UnicodeDecodeError):
            return 0
        nuevo = rx.sub(ahora_es, t)
        if nuevo != t:
            tmp = p + A_MEDIAS
            try:
                with open(tmp, "w", encoding="utf-8", newline="") as f:
                    f.write(nuevo)
                    if rel.lower() in VITALES:           # (un corte de luz justo después los dejaba vacíos, y al .bak con ellos)
                        f.flush()
                        os.fsync(f.fileno())
                os.utime(tmp, (fecha, fecha))            # (con su fecha: lo que se compara por fecha sigue al día)
                os.replace(tmp, p)
                return 1
            except OSError:
                pass
        return 0
    with ThreadPoolExecutor(8) as ex:                # (de uno en uno, 8.000 .json eran 18-45 s con todo a medio poner)
        return sum(ex.map(uno, recorrer(datos, {"ia"} | NO_VIAJA, [])))


def _al_dia(ruta, cambios):
    """Una carpeta apuntada antes, donde está ahora (de una casa a otra)."""
    for antes, ahora in cambios:
        if _dentro(ruta, antes):
            return ahora + ruta[len(antes):]
    return ruta


# ---------------------------------------------------------------- lo que queda apuntado
def _apuntado():
    try:
        with open(os.path.join(rutas.DATOS, "mudanza.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _apuntar(**cambios):
    """Datos/mudanza.json:
      en_curso    una mudanza sin acabar: {"propia": ¿la casa ya tenía vida propia?, "cambios": [[de, hacia]] de todo lo que pasa}
      quitar      [[de, hacia, enlace, lista, bytes]] lo de antes en otro disco, ya copiado: lo quita liberar() cuando la persona diga
      enlaces     [[de, hacia]] los que hay puestos (si la casa vuelve a cambiar, se apuntan a la nueva)
      por_enlazar [[de, hacia]] los que un corte dejó sin poner
      restos      {carpeta apartada: a dónde iba, o "" si ya se miró y solo falta borrarla}
      programa    la carpeta del programa de antes que estaba abierta
      cortadas    {otra carpeta donde se empezó y se canceló: [lo que después sí pasó aquí]} (recoger_cortadas)"""
    ruta = os.path.join(rutas.DATOS, "mudanza.json")
    d = dict(_apuntado(), cuando=time.strftime("%Y-%m-%d %H:%M:%S"), **cambios)
    os.makedirs(rutas.DATOS, exist_ok=True)
    with open(ruta + A_MEDIAS, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(ruta + A_MEDIAS, ruta)


def _resto(aparte, hacia):
    r = dict(_apuntado().get("restos") or {})
    r.pop(aparte, None)
    if hacia is not None:
        r[aparte] = hacia
    _apuntar(restos=r)


def _guardar_lista(nombre, vistos):
    with gzip.open(os.path.join(rutas.DATOS, nombre), "wt", encoding="utf-8") as f:
        json.dump(vistos, f)


def _leer_lista(nombre):
    try:
        with gzip.open(os.path.join(rutas.DATOS, nombre or ""), "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, EOFError):
        return None                                      # sin lista se mira todo: nada se da por llegado


# ---------------------------------------------------------------- las fuentes de los títulos (motor.instalar_fuentes)
def _fuentes(de):
    """[(nombre en el registro, archivo)] de las que Windows carga desde la carpeta `de`."""
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _FUENTES) as k:
            for i in range(winreg.QueryInfoKey(k)[1]):
                n, v, _t = winreg.EnumValue(k, i)
                if isinstance(v, str) and ":" in v and _dentro(v, de):
                    out.append((n, v))
    except (ImportError, OSError):
        pass
    return out


def _soltar_fuentes(de):
    """Cargadas, Windows no deja mover ni quitar su carpeta. (También las que el registro ya apunta a la casa nueva: siguen cargadas
    desde aquí hasta reiniciar.)"""
    suyas = {v for _n, v in _fuentes(de)}
    d = os.path.join(de, "fuentes_windows")
    if rutas.ES_WIN and os.path.isdir(d):
        suyas |= {os.path.join(d, x) for x in os.listdir(d) if x.lower().endswith((".ttf", ".otf"))}
    for v in suyas:
        import ctypes
        for _vez in range(20):
            if not ctypes.windll.gdi32.RemoveFontResourceW(v):
                break


def _en_uso(ruta):
    """¿Algún programa tiene abierto ese archivo?"""
    try:
        import _winapi
        _winapi.CloseHandle(_winapi.CreateFile(_largo(ruta), 0x80000000, 0, 0, 3, 0, 0))
        return False
    except ImportError:
        return False
    except OSError as ex:
        return getattr(ex, "winerror", 0) == 32


def _mover_datos(de, a, espera=90):
    """_mover para una carpeta que puede llevar las letras de los títulos. El servicio de fuentes de Windows las sigue mirando un rato después de
    descargarlas (medido: hasta 2,5 s, y más con el equipo cargado) y mientras tanto no deja mover su carpeta: si es eso, se espera."""
    hasta = time.monotonic() + espera
    while True:
        _soltar_fuentes(de)
        try:
            return _mover(de, a)
        except PermissionError:
            d = os.path.join(de, "fuentes_windows")
            if time.monotonic() > hasta or not os.path.isdir(d) or not any(_en_uso(os.path.join(d, x)) for x in os.listdir(d)):
                raise


def _poner_fuentes(de, a):
    """Las que vivían en `de`, cargadas y apuntadas desde `a` (la misma carpeta: solo se vuelven a cargar)."""
    suyas = _fuentes(de)
    if not suyas:
        return
    import ctypes
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _FUENTES) as k:
        for n, v in suyas:
            nueva = a + v[len(de):]
            if os.path.isfile(nueva):
                winreg.SetValueEx(k, n, 0, winreg.REG_SZ, nueva)
                ctypes.windll.gdi32.AddFontResourceW(nueva)
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)       # WM_FONTCHANGE


# ---------------------------------------------------------------- la mudanza
def _gb(b):
    return ("%.1f" % (b / 1e9)).replace(".", ",")


def _miles(n):
    return "{:,}".format(n).replace(",", ".")


def _sin_vacias(raiz):
    """Quita las carpetas vacías de `raiz`, y ella si se queda sin nada. Un archivo, o un enlace, se queda."""
    for d, _ds, _fs in os.walk(_largo(raiz), topdown=False):
        try:
            os.rmdir(d)
        except OSError:
            pass


def _con_algo_unico(camino):
    """¿Hay en ese .mudanza algo del MISMO disco a medio cambiar de sitio? Eso no es una copia: es lo único que hay (se cortó, y el disco volvió
    con otra letra)."""
    cerca, fallos = os.path.join(camino, "cerca"), []
    return os.path.isdir(cerca) and bool(recorrer(cerca, (), fallos) or fallos)


def _vaciar(camino):
    """Quita <casa>/.mudanza si ya no guarda nada: nuestros papeles, las cachés apartadas y las carpetas vacías. (25-dic, DEMOSTRADO: antes la borraba
    entera. Quien cancelaba, borraba de C: lo que creía ya pasado y volvía a instalar ahí, perdía la única copia.)"""
    if not os.path.isdir(camino) or _con_algo_unico(camino):
        return False
    for x in os.listdir(camino):
        p = os.path.join(camino, x)
        if x in (LLEVO, "cerca.json"):
            try:
                os.remove(p)
            except OSError:                              # (el antivirus lo mira un instante: se queda, no es motivo para fallar)
                pass
        elif any(x.startswith(y + " (de antes") for y in NO_VIAJA) and os.path.isdir(p):
            _borrar(p)                                   # cachés, temporales y actualizaciones que _mover_cerca apartó: se rehacen solas
        elif os.path.isdir(p):
            _sin_vacias(p)
    _sin_vacias(camino)
    return not os.path.isdir(camino)


def _aparte(camino, a, r):
    """Lo de otro intento que ya no está así en su sitio, a <casa>/.mudanza/aparte: ni se pisa ni se borra (_recoger)."""
    d = os.path.join(_largo(camino), APARTE, a, r)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    _mover(os.path.join(_largo(camino), a, r), _libre(d) if os.path.lexists(d) else d)


def _recoger(raiz, a, estan):
    """`raiz`: copias que dejó un intento sin terminar de lo que va en `<casa>/<a>`. Quita SOLO lo que se comprueba, archivo por archivo y byte a byte,
    que está en la casa (con ese nombre o con otro). Devuelve {relativa: (tamaño, fecha)} de lo demás, que se queda donde está."""
    def copia(x):
        r, t, f = x
        o, d = os.path.join(_largo(raiz), r), os.path.join(_largo(rutas.CASA), a, r)
        try:
            if os.path.lexists(d) and _el_mismo(o, d):   # él mismo por otro camino (un enlace): no es una copia
                return False
            if r.endswith(A_MEDIAS):                     # se cortó copiándolo: sobra si el entero está
                entero = d[:-len(A_MEDIAS)]
                esta = os.path.isfile(entero) and os.path.getsize(entero) >= t
            else:
                esta = os.path.isfile(d) and _iguales(o, d)
                if not esta and os.path.isfile(d) and abs(os.stat(d).st_mtime - f) < 2.5 and r.lower().endswith((".json", ".json.bak")):
                    esta = _sigue_bien(o, d, t, f)       # el mismo, con las rutas ya corregidas
                esta = esta or estan().sigue(o, t, f) is True
            if not esta:
                return False
            os.chmod(o, stat.S_IWRITE)
            os.remove(o)
            return True
        except OSError:
            return False                                 # no se deja leer o quitar: se queda
    todos = recorrer(raiz, (), [])
    quedan = {x[0]: (x[1], x[2]) for x in todos if x[1] >= 64 << 20 and not copia(x)}       # los grandes, de uno en uno; los chicos, de a varios
    chicos = [x for x in todos if x[1] < 64 << 20]
    with ThreadPoolExecutor(8) as ex:
        quedan.update({x[0]: (x[1], x[2]) for x, si in zip(chicos, ex.map(copia, chicos)) if not si})
    _sin_vacias(raiz)
    return quedan


def _partes_de(raiz):
    """[Datos, Proxies, Material copiado, EVENTOS TERMINADOS\\EVENTO…] lo que hay dentro de un .mudanza (o de su «aparte»)."""
    out = [x for x in ("Datos", "Proxies", COPIADO) if os.path.isdir(os.path.join(raiz, x))]
    ev = os.path.join(raiz, "EVENTOS TERMINADOS")
    return out + [os.path.join("EVENTOS TERMINADOS", x) for x in (sorted(os.listdir(ev)) if os.path.isdir(ev) else ())]


def _paso(a, pasaron):
    """¿La mudanza que terminó pasó esa parte? (de casa a casa, los eventos van en una sola pieza)"""
    return a in pasaron or os.path.dirname(a) in pasaron


def _una_vez(crear):
    """Lo que tarda en hacerse y casi nunca hace falta: se hace la primera vez que se pide."""
    hecho, turno = [], threading.Lock()

    def dame():
        with turno:
            if not hecho:
                hecho.append(crear())
            return hecho[0]
    return dame


def _lo_de_otros_intentos(camino, pasaron):
    """Con todo ya en la casa: lo que sigue en su .mudanza es de otro intento y ya no estaba así en su sitio. Lo que es copia de algo de la casa se va; del
    resto, lo que se quitó ENTERO de su sitio (la persona lo borró creyéndolo ya pasado) pasa a la casa; y lo suelto, a <casa>/Lo de antes, y se
    pregunta por ello como por lo demás (pendiente). Devuelve lo que se apunta en «quitar»."""
    casa, out = rutas.CASA, []
    if not os.path.isdir(camino) or _con_algo_unico(camino):
        return out
    estan = _una_vez(_EnLaCasa)
    for a in _partes_de(camino):
        if not _paso(a, pasaron) and _recoger(os.path.join(camino, a), a, estan):
            _juntar(os.path.join(camino, a), os.path.join(casa, a), True)
    aparte = os.path.join(camino, APARTE)
    for i, a in enumerate(_partes_de(aparte)):
        quedan = _recoger(os.path.join(aparte, a), a, estan)
        if quedan:
            d = os.path.join(casa, SOBRA, a)
            d = _libre(d) if os.path.lexists(d) else d
            _juntar(os.path.join(aparte, a), d)
            lista = "mudanza_lista_%d_s%d.gz" % (time.time_ns() // 1_000_000, i)
            _guardar_lista(lista, quedan)
            out.append([d, os.path.join(casa, a), False, lista, sum(t for t, _f in quedan.values())])
    return out


# ---- lo que quedó a medias en OTRA carpeta
def _leer_cortadas(datos):
    try:
        with open(os.path.join(datos, CORTADA), encoding="utf-8") as f:
            return [x.strip() for x in f if x.strip()]
    except (OSError, UnicodeDecodeError):
        return []


def _apuntar_cortada(piezas):
    """Antes de copiar el primer byte: si esto no se termina (se cierra, se va la luz) y otro día se elige otra carpeta, se sabe que aquí quedó una
    copia. Va donde está lo de antes, que es lo que tienen en común los dos intentos."""
    for d in {p.de for p in piezas if p.a == "Datos"}:
        otras = [x for x in _leer_cortadas(d) if _nc(x) != _nc(rutas.CASA)]
        try:
            with open(os.path.join(d, CORTADA), "w", encoding="utf-8") as f:
                f.write("\n".join(otras + [rutas.CASA]) + "\n")
        except OSError:
            pass


def _juntar_cortadas(datos, pasaron, suyo):
    """Ya terminó aquí: las OTRAS carpetas a medias pasan a mudanza.json con lo que esta mudanza sí pasó ({carpeta: [Datos, Proxies…]}); las recoge
    recoger_cortadas al abrir el programa. datos: los Datos de donde salió lo de antes."""
    d = _apuntado()
    sitios = {rutas.DATOS, *datos, *(x[0] for x in d.get("quitar") or [] if _nc(x[1]) == _nc(rutas.DATOS))}
    c = dict(suyo.get("cortadas") or {}, **(d.get("cortadas") or {}))
    c.update((x, sorted(pasaron)) for s in sitios for x in _leer_cortadas(s))
    c = {k: v for k, v in c.items() if _nc(k) != _nc(rutas.CASA)}
    if c or d.get("cortadas"):
        _apuntar(cortadas=c)
    for s in sitios:
        try:
            os.remove(os.path.join(s, CORTADA))
        except OSError:
            pass


# lo que deja en su Datos una instalación que no se terminó: el registro, los temporales y los apuntes
_PAPELES = tuple("datos\\" + x for x in ("temporal\\", "registro\\", "cache\\", "mudanza.json", "mudanza_lista_", "casa.txt", "instalado.txt"))


def _sin_papeles(otra):
    """Una carpeta que se canceló y ya no guarda nada más que nuestros papeles: se quitan, y las carpetas vacías."""
    if not os.path.isdir(otra) or any(os.path.lexists(os.path.join(otra, x)) for x in (rutas.MARCA_CASA, "Programa", EN_CAMINO)):
        return
    fallos, enlaces = [], []
    hay = [r for r, _t, _f in recorrer(otra, (), fallos, enlaces)]
    if fallos or enlaces or not all(r.lower().startswith(_PAPELES) for r in hay):
        return
    for r in hay:
        try:
            os.remove(os.path.join(_largo(otra), r))
        except OSError:
            pass
    _sin_vacias(otra)


def _a_medio_poner(otra):
    """¿Se cortó cuando ya se estaba poniendo cada cosa en su sitio? Entonces lo que hay en esa carpeta también son copias nuestras (si no tenía
    vida propia: esa es de otra instalación y no se mira)."""
    try:
        with open(os.path.join(otra, "Datos", "mudanza.json"), encoding="utf-8") as f:
            en_curso = json.load(f).get("en_curso")
    except (OSError, ValueError, AttributeError):
        return False
    return bool(en_curso) and not en_curso.get("propia") and not os.path.lexists(os.path.join(otra, rutas.MARCA_CASA))


def recoger_cortadas(log=print):
    """(25-dic) Cancelar hacia D: y luego instalar en E: dejaba en D: todo lo ya copiado, y nadie lo decía. Se quita lo que es copia comprobada de algo de
    la casa; lo que no, se queda donde está y se le pregunta a la persona como lo de antes (pendiente, liberar: lo que falte pasa primero a la casa)."""
    for otra, pasaron in dict(_apuntado().get("cortadas") or {}).items():
        camino = os.path.join(otra, EN_CAMINO)
        if not os.path.isdir(os.path.splitdrive(otra)[0] + os.sep):
            continue                                     # ese disco no está conectado: otro día
        poniendo = _a_medio_poner(otra)
        if (os.path.isdir(camino) or poniendo) and not es_enlace(camino) and not es_enlace(otra) and not _mismo_sitio(otra, rutas.CASA):
            if os.path.lexists(os.path.join(camino, "cerca")) or os.path.lexists(os.path.join(camino, "cerca.json")):
                log("En %s quedó una mudanza a medias que puede tener lo único que hay: no se toca. No la borres sin mirarla." % camino)
            else:
                quitados, estan, quedan = 0, _una_vez(_EnLaCasa), []
                partes = [(os.path.join(raiz, a), a) for raiz in [camino, os.path.join(camino, APARTE)] + [otra] * poniendo for a in _partes_de(raiz)]
                for i, (de, a) in enumerate(partes):
                    habia = sum(x[1] for x in recorrer(de, (), []))
                    resto = {r: x for r, x in _recoger(de, a, estan).items() if not os.path.join(a, r).lower().startswith(_PAPELES)}
                    quitados += habia - sum(t for t, _f in resto.values())
                    if resto:                            # (lo que esta mudanza no pasó pudo borrarse creyéndolo aquí: sin lista, vuelve todo)
                        lista = "mudanza_lista_%d_c%d.gz" % (time.time_ns() // 1_000_000, i) if _paso(a, pasaron) else None
                        if lista:
                            _guardar_lista(lista, resto)
                        quedan.append([de, os.path.join(rutas.CASA, a), False, lista, sum(t for t, _f in resto.values())])
                if quedan:
                    _apuntar(quitar=[x for x in _apuntado().get("quitar") or [] if x[0] not in [y[0] for y in quedan]] + quedan)
                else:
                    _vaciar(camino)
                log("Lo que quedó a medias en %s: %s GB quitados, comprobados con lo de aquí%s." % (
                    otra, _gb(quitados), "; %s GB no están igual y siguen ahí" % _gb(sum(x[4] for x in quedan)) if quedan else ""))
        _sin_papeles(otra)
        _apuntar(cortadas={k: v for k, v in (_apuntado().get("cortadas") or {}).items() if k != otra})


def _deshacer(camino):
    """El cambio de sitio en el mismo disco no terminó (algo abierto, un corte): cada carpeta vuelve a donde estaba."""
    diario = os.path.join(camino, "cerca.json")
    try:
        with open(diario, encoding="utf-8") as f:
            pares = json.load(f)
    except (OSError, ValueError):
        return
    for de, en in reversed(pares):
        en = os.path.join(camino, "cerca", os.path.basename(en))         # donde está AHORA: el disco pudo cambiar de letra
        if os.path.isdir(en) and not os.path.isdir(os.path.dirname(de)):
            raise NoCabe("La vez anterior se cortó a mitad y ese disco ahora tiene otra letra. Lo tuyo está entero en %s: no lo borres y "
                         "escríbenos." % os.path.dirname(en))
        if es_enlace(de) and not os.path.isdir(de):      # su enlace llevaba a .mudanza y eso ya está en la casa: _poner_enlaces lo pone bien
            os.rmdir(de)
        if os.path.isdir(en):
            if es_enlace(de):
                os.rmdir(de)
            _juntar(en, de)                              # (si el programa de antes estrenó otra mientras, se juntan sin perder ninguna)
            _poner_fuentes(de, de)
    os.remove(diario)


class _Pieza:
    """Una carpeta que pasa a la casa: de dónde, a dónde, si deja enlace y lo que lleva dentro."""

    def __init__(self, de, a, enlace, suya, avisar=None):
        self.de, self.a, self.enlace, self.suya = de, a, enlace, suya  # suya: su sitio de siempre, si ahí hay un enlace a `de`
        self.enlaces, self.carpetas = [], []
        self.archivos = recorrer(de, _saltar(a), None, self.enlaces, self.carpetas, avisar)
        self.vistos = {r: (t, f) for r, t, f in self.archivos}         # {relativa: (tamaño, fecha)} lo que se vio llegar

    @property
    def en_casa(self):
        return os.path.join(rutas.CASA, self.a)


def mudar(est, vieja=None, programa=None):
    """La mudanza entera. est: el de tareas.py (progreso(n, texto)). vieja: la casa anterior; programa: la carpeta del programa de
    antes. Devuelve el texto de lo que pasó."""
    casa = rutas.CASA
    if not casa:
        return "sin carpeta elegida: nada que pasar"
    est.progreso(1, "Mirando lo que ya tenías")
    camino = os.path.join(casa, EN_CAMINO)
    _deshacer(camino)                                    # (lo primero: si no puede, para aquí sin haber cambiado ninguna ruta)
    antes = None if vieja else rutas.casa_antes()
    if antes and not os.path.isfile(os.path.join(antes, rutas.MARCA_CASA)):
        casa_movida(antes, lambda _t: None)              # el disco cambió de letra y se instala antes de abrirlo: abajo se apunta la casa de ahora
    _terminar_cortes()
    suyo = {}                                            # lo que otra mudanza dejó apuntado en la casa de antes
    if vieja:
        try:
            with open(os.path.join(vieja, "Datos", "mudanza.json"), encoding="utf-8") as f:
                suyo = json.load(f)
        except (OSError, ValueError):
            pass
    # una casa con vida propia (de otra PC, de antes de formatear): si hay dos archivos con el mismo nombre, manda el suyo. Volver a
    # la que se dejó sin liberar NO es eso: lo que hay es la copia vieja de lo mismo, y manda lo de ahora
    sigue, dejada = _apuntado().get("en_curso") or {}, {_nc(x[0]) for x in suyo.get("quitar") or []}
    propia = sigue["propia"] if sigue else _nc(os.path.join(casa, "Datos")) not in dejada and any(os.path.isfile(
        os.path.join(casa, "Datos", x)) for x in ("config.json", os.path.join("analisis", "estado_programa.json")))
    piezas, ya = [], {_nc(x[0]) for x in _apuntado().get("quitar") or [] if _dentro(x[1], casa)}
    for de, a, enlace, suya in origenes(vieja):
        if _nc(de) in ya:                                # ya pasó y está esperando a que la persona diga que se quite
            continue
        if _dentro(casa, de):                            # (el instalador ya no deja elegirla; aquí, por si acaso)
            raise NoCabe("Esa carpeta es donde ya está lo que tienes: elige otra. No se tocó nada.")
        van = sum(len(p.archivos) for p in piezas)
        piezas.append(_Pieza(de, a, enlace, suya, lambda n: est.progreso(1, "Mirando lo que ya tenías · %s archivos" % _miles(van + n))))
        if est.parar():
            raise NoCabe("Cancelado: no se tocó nada.")
    # (de lo que se borró de su sitio, y aquí se había copiado ya, también se corrigen las rutas)
    ya_no = [(de, os.path.join(casa, a)) for de, a, _e in _origenes(vieja)] + ([] if vieja else [
        (os.path.join(rutas._escritorio(), os.path.basename(a)), os.path.join(casa, a)) for a in _partes_de(camino) if os.path.dirname(a)])
    if not piezas and not sigue:                         # (y si aquí quedó una mudanza a medias, puede ser lo único que hay)
        habia = bool(_partes_de(camino) or _partes_de(os.path.join(camino, APARTE)))
        if habia:
            sobra = _lo_de_otros_intentos(camino, set())
            corregir_rutas(rutas.DATOS, ya_no)
            _apuntar(quitar=(_apuntado().get("quitar") or []) + sobra)
        _vaciar(camino)
        _juntar_cortadas([], set(), suyo)
        rutas.apuntar_casa()
        return "lo que se había copiado la otra vez ya está en su sitio" if habia else "no había nada de antes"
    aqui = _disco(casa)
    lejos, cerca = [p for p in piezas if _disco(p.de) != aqui], [p for p in piezas if _disco(p.de) == aqui]
    if lejos:
        _apuntar_cortada(piezas)
        _copiar_lejos(est, lejos, casa, camino)
    est.progreso(93, "Todo copiado y comprobado: poniéndolo en su sitio" if lejos else "Poniéndolo en su sitio")
    d = _apuntado()
    if suyo:                                             # sigue valiendo (salvo lo que ahora es la casa: _dentro)
        for k in ("quitar", "enlaces", "por_enlazar"):
            d[k] = [x for x in (d.get(k) or []) + [x for x in suyo.get(k) or [] if x[0] not in [y[0] for y in d.get(k) or []]]
                    if not _dentro(x[0], casa)]
        d["restos"] = dict(suyo.get("restos") or {}, **(d.get("restos") or {}))
        d["programa"] = d.get("programa") or suyo.get("programa") or ""
    d.pop("cuando", None)
    # lo que pasa, con lo de un intento cortado: esas carpetas ya no están en su sitio de antes, y sus rutas y enlaces faltan
    cambios = [(p.de, p.en_casa) for p in piezas]        # (y lo guardado con la ruta de su enlace)
    cambios += [(p.suya, p.en_casa) for p in piezas if _nc(p.suya) != _nc(p.de)]
    cambios += [(de, a) for de, a in sigue.get("cambios") or [] if _nc(de) not in {_nc(x[0]) for x in cambios}]
    antes_cerca = [x for x in d.get("por_enlazar") or [] if x[0] not in [p.de for p in piezas]]
    _apuntar(**dict(d, en_curso={"propia": bool(propia), "cambios": cambios},
                    por_enlazar=antes_cerca + [[p.de, p.en_casa] for p in cerca if p.enlace]))
    if cerca:
        _mover_cerca(cerca, casa, camino, propia, bool(lejos), sigue)
    sobra = _apartar_sobra(vieja, suyo.get("quitar") or [], piezas) if dejada else []
    for p in lejos:
        for r in p.carpetas:
            os.makedirs(os.path.join(_largo(camino), p.a, r), exist_ok=True)        # (también las vacías)
        if os.path.isdir(os.path.join(camino, p.a)):
            _juntar(os.path.join(camino, p.a), p.en_casa, propia, relevo=p.a == "Datos" and (bool(sigue) or _nc(p.en_casa) in dejada),
                    es_copia=bool(sigue) or _nc(p.en_casa) in dejada)
        for r in p.enlaces:                              # algo que la persona llevó a otro disco con un enlace (la IA): igual en la casa
            aqui_, lleva = os.path.join(p.en_casa, r), os.readlink(os.path.join(_largo(p.de), r)).replace("\\\\?\\", "")
            if not os.path.lexists(aqui_):
                enlazar(aqui_, _al_dia(lleva, cambios))
        if p.a == "Datos":
            _poner_fuentes(p.de, p.en_casa)
    ahora = {p.a for p in piezas}                        # (lo que un corte dejó a medio poner y ya no está en su sitio de antes, también pasa)
    if _partes_de(camino) or _partes_de(os.path.join(camino, APARTE)):
        sobra += _lo_de_otros_intentos(camino, ahora)
    est.progreso(96, "Corrigiendo las rutas guardadas")
    por_corregir = cambios + ([(programa, os.path.join(casa, "Programa"))] if programa else []) + [
        x for x in ya_no if _nc(x[0]) not in {_nc(y[0]) for y in cambios}]
    n_r = corregir_rutas(rutas.DATOS, por_corregir)
    d = _apuntado()
    quitar = [[x[0], _al_dia(x[1], cambios)] + list(x[2:]) for x in d.get("quitar") or [] if x[0] not in [p.de for p in lejos]]
    for i, p in enumerate(lejos):
        lista = "mudanza_lista_%d_%d.gz" % (time.time_ns() // 1_000_000, i)
        _guardar_lista(lista, p.vistos)
        quitar.append([p.de, p.en_casa, bool(p.enlace), lista, sum(t for t, _f in p.vistos.values())])
    quitar += [x for x in sobra if x[0] not in [y[0] for y in quitar]]
    enlaces = [[x[0], _al_dia(x[1], cambios)] for x in d.get("enlaces") or []]
    _apuntar(quitar=quitar, enlaces=enlaces, restos={k: _al_dia(v, cambios) if v else "" for k, v in (d.get("restos") or {}).items()})
    _terminar_cortes()                                   # (pone los enlaces de lo del mismo disco)
    _reapuntar(enlaces)
    for p in piezas:                                     # su enlace de siempre llevaba a donde ya no hay nada: a la casa
        if p.enlace and _nc(p.suya) != _nc(p.de) and es_enlace(p.suya) and (p in cerca or not os.path.isdir(p.suya)):
            os.rmdir(p.suya)
            if enlazar(p.suya, p.en_casa):
                _apuntar(enlaces=[x for x in _apuntado().get("enlaces") or [] if x[0] != p.suya] + [[p.suya, p.en_casa]])
    if not any(_dentro(x, camino) for x in _apuntado().get("restos") or {}):
        if _partes_de(camino) or _partes_de(os.path.join(camino, APARTE)):      # (esperaba a que se resolviera algo que no se dejó mover)
            sobra = _lo_de_otros_intentos(camino, ahora)
            corregir_rutas(rutas.DATOS, por_corregir)
            _apuntar(quitar=(_apuntado().get("quitar") or []) + sobra)
        _vaciar(camino)
    _juntar_cortadas([p.de for p in piezas if p.a == "Datos"], {os.path.relpath(x[1], casa) for x in cambios}, suyo)
    rutas.apuntar_casa()
    _apuntar(en_curso=False)
    b, n = sum(t for p in piezas for t, _f in p.vistos.values()), sum(len(p.vistos) for p in piezas)
    return "%s GB y %d archivos de antes ya están en %s · %d archivos con las rutas al día%s" % (
        _gb(b), n, casa, n_r, " · lo de antes sigue en %s y el programa pregunta si lo borra" % ", ".join(
            sorted({os.path.splitdrive(p.de)[0] or p.de for p in lejos})) if lejos else "")


def _apartar_sobra(vieja, quitar, piezas):
    """Volver a una casa que se dejó sin liberar: lo que quedó aquí con el nombre de entonces y en la otra ya no está así (al armar, las
    tomas se renombran; un evento, se borró) no se mezcla con lo de ahora: a <casa>/Lo de antes, y se pregunta como lo demás (pendiente)."""
    out = []
    for x in quitar:
        if not _dentro(x[0], rutas.CASA) or len(x) < 4 or not x[3]:
            continue
        lista = _leer_lista(os.path.join(vieja, "Datos", x[3])) or {}
        ahora = next((p.vistos for p in piezas if _nc(p.en_casa) == _nc(x[0])), {})
        a, b = os.path.join(rutas.CASA, SOBRA, os.path.relpath(x[0], rutas.CASA)), 0
        for r, (t, f) in lista.items():
            o, d = os.path.join(_largo(x[0]), r), os.path.join(_largo(a), r)
            if r in ahora or not _igual(o, t, f):
                continue
            try:
                os.makedirs(os.path.dirname(d), exist_ok=True)
                _mover(o, d)
                b += t
                os.removedirs(os.path.dirname(o))        # (las carpetas que se quedan vacías)
            except OSError:
                continue
        if os.path.isdir(a):
            out.append([a, x[0], False, x[3], b])
    return out


def _desde_el_corte(camino):
    """Si el equipo se apagó después de lo último que se copió, lo de los minutos de antes pudo no llegar al disco: queda con su nombre, su tamaño y su
    fecha, y dentro ceros. La hora desde la que hay que mirarlo por dentro, o 0 si no se apagó."""
    try:
        import ctypes
        ultimo = os.path.getmtime(os.path.join(camino, LLEVO))
        lleva = ctypes.windll.kernel32.GetTickCount64
        lleva.restype = ctypes.c_ulonglong
        return ultimo - 180 if ultimo < time.time() - lleva() / 1000 else 0
    except (ImportError, AttributeError, OSError):
        return 0


class _Avance:
    """Cuánto va y cuánto falta, para la ventana. Cada archivo cuenta como CUESTA bytes más: abrirlo y cerrarlo también tarda, y si no, los 129.000 chicos
    del final dejaban «112 de 112 GB» quieto varios minutos. Lo que queda sale del ritmo del último rato, no de la media."""

    def __init__(self, est, total, archivos, b, n):
        self.est, self.total, self.archivos, self.b, self.n = est, total, archivos, b, n
        self.dicho, self.queda, self.chicos = 0.0, None, False
        self.marcas = [(time.monotonic(), self.hecho())]

    def hecho(self):
        return self.b + self.n * CUESTA

    def texto(self):
        ahora = time.monotonic()
        self.marcas = [x for x in self.marcas if ahora - x[0] < 40] + [(ahora, self.hecho())]
        (t0, h0), falta = self.marcas[0], self.total + self.archivos * CUESTA - self.hecho()
        if ahora - t0 > 5 and self.hecho() > h0:
            s = falta * (ahora - t0) / (self.hecho() - h0)
            self.queda = s if self.queda is None else 0.9 * self.queda + 0.1 * s
        out = "%s de %s GB" % (_gb(min(self.b, self.total)), _gb(self.total))
        if self.chicos and self.archivos - self.n > 50:
            out += " · faltan %s archivos" % _miles(self.archivos - self.n)
        if self.queda is not None and self.queda > 50:
            m = max(1, round(self.queda / 60))
            out += " · quedan %d h %02d min" % (m // 60, m % 60) if m >= 60 else " · queda%s %d min" % ("" if m == 1 else "n", m)
        return out

    def parte(self):
        return min(1.0, self.hecho() / max(1, self.total + self.archivos * CUESTA))


def _copiar_lejos(est, lejos, casa, camino):
    """Lo que está en otro disco, a <casa>/.mudanza. Lo ya copiado en un intento anterior no se repite, ni se pisa ni se borra lo que ya no sea igual."""
    total, archivos = sum(t for p in lejos for t, _f in p.vistos.values()), sum(len(p.vistos) for p in lejos)
    dudoso, mirados = _desde_el_corte(camino), [0]
    habia = any(os.path.isdir(os.path.join(x, p.a)) for p in lejos for x in (camino, casa))

    def mira(que):
        mirados[0] += 1
        if not mirados[0] % 1000:
            est.progreso(92 if que else 1, "%s · %s de %s" % (que or "Viendo por dónde iba", _miles(min(mirados[0], archivos)), _miles(archivos)))
            if est.parar():
                raise NoCabe("Cancelado: lo que ya tenías sigue en su sitio, sin tocar. La próxima vez sigue donde iba.")

    def lista(p):                                        # de una pasada por carpeta: preguntar archivo por archivo, con 129.000, eran minutos
        return [(raiz, {r: (t, f) for r, t, f in recorrer(raiz, (), [])}) for raiz in (os.path.join(_largo(x), p.a) for x in (camino, casa)) if os.path.isdir(raiz)]

    def llego(p, hay, r, t, f, que=""):                  # ya copiado, o ya en su sitio de un intento anterior
        mira(que)
        for raiz, dentro in hay:
            esta, x = dentro.get(r), os.path.join(raiz, r)
            if esta and (esta[0] == t and abs(esta[1] - f) < 2.5 or _igual(x, t, f)):
                return not (dudoso and not que and os.stat(x).st_birthtime > dudoso and not _iguales(os.path.join(_largo(p.de), r), x))
        return False
    faltan = []
    for p in lejos:
        hay = lista(p) if habia else []
        faltan += [(p, r, t, f) for r, t, f in p.archivos if not hay or not llego(p, hay, r, t, f)]
    por_copiar = sum(x[2] for x in faltan)
    libre = shutil.disk_usage(casa).free
    if por_copiar + MARGEN_GB * 1e9 > libre:
        raise NoCabe("No cabe: hacen falta %s GB y en %s hay %s GB libres. Lo que ya tenías sigue en su sitio, sin tocar." % (
            _gb(por_copiar + MARGEN_GB * 1e9), os.path.splitdrive(casa)[0] or casa, _gb(libre)))
    va = _Avance(est, total, archivos, total - por_copiar, archivos - len(faltan))
    candado, basta, parado, fallos = threading.Lock(), threading.Event(), threading.Event(), []
    os.makedirs(camino, exist_ok=True)

    def avisar(n):
        if basta.is_set():
            raise OSError("parado")
        with candado:
            va.b += n
            ya = time.monotonic()
            if ya - va.dicho < 0.7:
                return
            va.dicho = ya
            if est.parar():
                parado.set()
                basta.set()
            try:
                with open(os.path.join(camino, LLEVO), "w") as f:
                    f.write(str(va.b))
            except OSError:
                pass
            texto, parte = va.texto(), va.parte()
        est.progreso(2 + int(90 * parte), texto)

    def uno(x, primera):
        p, r, t, f = x
        o, d = os.path.join(_largo(p.de), r), os.path.join(_largo(camino), p.a, r)
        for vez in range(3):
            if basta.is_set():
                return
            try:
                if primera and habia and os.path.lexists(d) and not _igual(d, t, f):
                    _aparte(camino, p.a, r)              # otro contenido de un intento anterior: por si allí ya no está (_recoger lo mira al final)
                s = os.stat(o)                           # como está AHORA: un registro que crece no tumba la mudanza
                _copiar(o, d, s.st_size, s.st_mtime, avisar)
                with candado:
                    va.n = min(va.archivos, va.n + 1)
                return
            except FileNotFoundError as ex:
                if os.path.isdir(_largo(p.de)) and not os.path.lexists(o):
                    return                               # lo borró su dueño mientras tanto (un temporal)
                error = ex                               # no está el disco: nada se da por bueno
            except OSError as ex:
                error = ex
                if ex.errno == 28 or getattr(ex, "winerror", 0) == 112:      # lleno: no se insiste con los 129.000 que faltan
                    if not basta.is_set():
                        basta.set()
                        fallos.append("se llenó el disco %s" % (os.path.splitdrive(casa)[0] or casa))
                    return
            time.sleep(0.4 * (vez + 1))
        fallos.append("%s (%s)" % (os.path.join(p.de, r), error))
        if len(fallos) > 20:
            basta.set()

    def copiar(xs, primera=False):
        # los grandes de uno en uno (seguidos van más rápido) y los chicos de a varios
        va.chicos = False
        for x in sorted((x for x in xs if x[2] >= 64 << 20), key=lambda x: -x[2]):
            uno(x, primera)
        va.chicos = True
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda x: uno(x, primera), [x for x in xs if x[2] < 64 << 20]))
        if parado.is_set() or est.parar():
            raise NoCabe("Cancelado: lo que ya tenías sigue en su sitio, sin tocar. La próxima vez sigue donde iba.")
        if fallos and not os.path.isdir(casa):
            raise NoCabe("%s ya no está: ¿se desconectó ese disco? Lo que ya tenías sigue en su sitio, sin tocar. Conéctalo y vuelve a instalar: sigue "
                         "donde iba." % (os.path.splitdrive(casa)[0] or casa))
        if fallos:
            raise OSError("no se pudieron copiar %d archivos (el primero: %s). Lo que ya tenías sigue en su sitio, sin tocar; "
                          "vuelve a instalar y sigue donde iba" % (len(fallos), fallos[0]))
    copiar(faltan, True)
    est.progreso(92, "Comprobando que llegó todo")
    mirados[0] = 0
    for p in lejos:                                      # lo que nació o cambió mientras se copiaba, hasta que no cambie nada
        for _vuelta in range(8):
            if not os.path.isdir(p.de):
                raise OSError("«%s» ya no está: ¿se desconectó ese disco? No se quitó nada; conéctalo y vuelve a instalar" % p.de)
            nuevos = [x for x in recorrer(p.de, _saltar(p.a)) if p.vistos.get(x[0]) != (x[1], x[2])]
            if not nuevos:
                break
            copiar([(p,) + x for x in nuevos])
            p.vistos.update((r, (t, f)) for r, t, f in nuevos)
        hay = lista(p)
        sin = [r for r, (t, f) in p.vistos.items() if not llego(p, hay, r, t, f, "Comprobando que llegó todo") and os.path.lexists(os.path.join(_largo(p.de), r))]
        if sin:
            raise OSError("no llegaron %d archivos (%s): ¿sigue abierto el programa de antes? Lo que ya tenías sigue en su sitio, "
                          "sin tocar" % (len(sin), sin[0]))
        raiz = os.path.join(_largo(camino), p.a)
        otras = tuple(q.a[len(p.a) + 1:] + os.sep for q in lejos if q.a != p.a and _dentro(q.a, p.a))      # (Datos\licencia va aparte)
        suyos = set().union(*(q.vistos for q in lejos if q.a == p.a))      # (la misma carpeta, repartida en dos sitios por un corte)
        for r, _t, _f in recorrer(raiz, (), []) if os.path.isdir(raiz) else ():
            if r in suyos or r.startswith(otras):
                continue
            if r.endswith(A_MEDIAS) and r[:-len(A_MEDIAS)] in suyos:      # se cortó copiándolo, y ya está entero
                os.chmod(os.path.join(raiz, r), stat.S_IWRITE)
                os.remove(os.path.join(raiz, r))
            else:                                        # de otro intento, y en su sitio ya no está: puede ser lo único que queda
                _aparte(camino, p.a, r)


def _mover_cerca(cerca, casa, camino, propia, hay_copias, sigue):
    """Mismo disco: cada carpeta de antes cambia de sitio ENTERA (al instante) o no se mueve ninguna. Con un archivo abierto dentro
    (un video en DaVinci) Windows no deja, y todo vuelve a donde estaba."""
    pares = [(p.de, os.path.join(camino, "cerca", str(i))) for i, p in enumerate(cerca)]
    os.makedirs(os.path.join(camino, "cerca"), exist_ok=True)
    with open(os.path.join(camino, "cerca.json"), "w", encoding="utf-8") as f:
        json.dump(pares, f)
        f.flush()
        os.fsync(f.fileno())
    try:
        for de, en in pares:
            _mover_datos(de, en)
            enlazar(de, en)                              # si se corta aquí, el programa de antes (u otra carpeta que se elija) lo encuentra
    except OSError:
        _deshacer(camino)
        _poner_fuentes(de, de)
        _vaciar(camino) if not hay_copias else None
        _apuntar(en_curso=sigue or False)
        raise NoCabe("Algo tiene abierto un archivo de «%s» (¿DaVinci?, ¿un video?). Ciérralo y pulsa REINTENTAR: no se tocó nada." % de)
    for (de, en), p in zip(pares, cerca):
        for x in _saltar(p.a):                           # lo que no viaja se aparta (al instante) y se borra al final, con .mudanza
            if os.path.isdir(os.path.join(en, x)):
                _mover(os.path.join(en, x), _libre(os.path.join(camino, x)))
        tercos = []
        _juntar(en, p.en_casa, propia, tercos=tercos)
        if tercos:                                       # algo no se dejó mover: _terminar_cortes lo copia, y si no, al abrir el programa
            _resto(en, p.en_casa)
        if es_enlace(de):
            os.rmdir(de)
        if p.enlace and enlazar(de, p.en_casa):
            _apuntar(por_enlazar=[x for x in _apuntado().get("por_enlazar") or [] if x[0] != de],
                     enlaces=[x for x in _apuntado().get("enlaces") or [] if x[0] != de] + [[de, p.en_casa]])
        if p.a == "Datos":
            _poner_fuentes(de, p.en_casa)
    os.remove(os.path.join(camino, "cerca.json"))


def _reapuntar(enlaces):
    """Los enlaces que dejó otra mudanza (Escritorio, Videos, AppData) llevan ya a la casa nueva: si no, al retirar el disco de la de en
    medio se rompían todos."""
    for de, hacia in enlaces:
        try:
            if es_enlace(de) and os.path.isdir(hacia) and _nc(os.path.realpath(de)) != _nc(os.path.realpath(hacia)):
                os.rmdir(de)
                enlazar(de, hacia)
        except OSError:
            continue


def _poner_enlaces():
    """Los apuntados en por_enlazar cuya carpeta ya no está en su sitio de antes."""
    d = _apuntado()
    if d.get("por_enlazar"):
        puestos = [x for x in d["por_enlazar"] if not os.path.lexists(x[0]) and os.path.isdir(x[1]) and enlazar(x[0], x[1])]
        _apuntar(por_enlazar=[], enlaces=[x for x in d.get("enlaces") or [] if x[0] not in [y[0] for y in puestos]] + puestos)


def _terminar_cortes():
    """Lo que un corte dejó a medias: enlaces sin poner y carpetas apartadas (solo las nuestras) sin mirar o sin borrar."""
    _poner_enlaces()
    for x, hacia in dict(_apuntado().get("restos") or {}).items():
        try:
            if not os.path.isdir(x):
                if os.path.isdir(os.path.dirname(x)):    # (si no está ni su carpeta, es un disco sin conectar: otro día)
                    _resto(x, None)
                continue
            if hacia:
                lista = next((q[3] for q in _apuntado().get("quitar") or [] if len(q) > 3 and q[1] == hacia), None)
                _rescatar(x, hacia, _leer_lista(lista) if lista else None, _apuntado().get("traer", True))
                _resto(x, "")
            if _borrar(x):
                _resto(x, None)
        except OSError:
            continue


# ---------------------------------------------------------------- lo de antes, cuando la persona dice que sí
def pendiente():
    """(bytes, [carpetas]) de lo de antes que sigue en otro disco, ya copiado y comprobado. (0, []) si no hay nada que liberar."""
    if not rutas.CASA:
        return 0, []
    hay = [x for x in _apuntado().get("quitar") or [] if os.path.isdir(x[0]) and not es_enlace(x[0]) and not _mismo_sitio(x[0], x[1])]
    return sum(x[4] if len(x) > 4 else 0 for x in hay), [x[0] for x in hay]


def liberar(log=print, avance=lambda _hechas, _de: None, traer=True):
    """Quita lo de antes. SOLO cuando la persona contesta que sí en la ventana. traer: lo que ella ya borró en la casa (faltan), ¿vuelve?
    Devuelve (bytes liberados, [lo que sigue ahí porque otro programa lo tiene abierto])."""
    hechos, quedan = 0, []
    _terminar_cortes()
    _apuntar(traer=bool(traer))                          # (si se corta a la mitad, _terminar_cortes sigue con la misma respuesta)
    todas = _apuntado().get("quitar") or []
    for i, x in enumerate(todas):
        de, hacia, enlace, lista, b = (list(x) + [None, 0])[:5]
        avance(i, len(todas))
        if not os.path.isdir(os.path.dirname(de)):
            quedan.append(x)                             # el disco no está conectado: otro día
            continue
        if not os.path.isdir(de) or es_enlace(de) or _mismo_sitio(de, hacia):
            continue                                     # ya no está, o es lo que se usa ahora: eso no se quita nunca
        os.makedirs(hacia, exist_ok=True)                # (vacía o borrada en la casa —«Borrar caché»— no es «abierto»: _rescatar mira archivo por archivo)
        if _quitar(de, hacia, enlace, _leer_lista(lista) if lista else None):
            hechos += b or 0
            log("Lo de la instalación anterior ya se quitó de %s." % de)
            if lista:
                try:
                    os.remove(os.path.join(rutas.DATOS, lista))
                except OSError:
                    pass
        else:
            quedan.append(x)
        _apuntar(quitar=quedan + todas[i + 1:])
    _apuntar(quitar=quedan, traer=True)
    _sin_vacias(os.path.join(rutas.CASA, SOBRA))
    for otra in {x[0].partition(os.sep + EN_CAMINO + os.sep)[0] for x in todas if os.sep + EN_CAMINO + os.sep in x[0]}:
        if not os.path.lexists(os.path.join(otra, EN_CAMINO, "cerca.json")):
            _vaciar(os.path.join(otra, EN_CAMINO))       # (lo que se canceló en otra carpeta y ya se resolvió)
        _sin_papeles(otra)
    avance(len(todas), len(todas))
    return hechos, [x[0] for x in quedan]


def _sigue_bien(o, d, t, f):
    """Justo antes de borrar el original: ¿lo de la casa es de verdad lo que llegó? Más nuevo = lo cambió la persona o el programa.
    Con la misma fecha, igual byte a byte (o un .json que se lee: sus rutas se corrigieron)."""
    try:
        s = os.stat(d)
        if s.st_mtime > f + 2.5:
            return s.st_size > 0 or t == 0
        if _misma_toma(o, d):                            # (también con las etiquetas que le escribió el armado)
            return True
        if not d.lower().endswith((".json", ".json.bak")):
            return False
        with open(d, encoding="utf-8") as x:             # (de D: a E: las rutas miden lo mismo: mismo tamaño, otro contenido, y está bien)
            json.load(x)
        return True
    except (OSError, ValueError):
        return False


def _en_la_casa(hacia, r):
    """«datos\\analisis\\x.json»: dónde queda dentro de la casa, para SE_REHACE y DEL_PROGRAMA."""
    return os.path.join(_nc(hacia)[len(_nc(rutas.CASA)) + 1:], r).lower()


class _EnLaCasa:
    """Lo que hay ahora en la casa, por fecha: para saber si una toma sigue en ella con OTRO nombre. Al armar, el programa la renombra y le
    escribe sus etiquetas dentro (metadatos.py): cambian el nombre y el tamaño; la fecha, no."""

    def __init__(self):
        self.fechas, self.medidas = {}, {}
        for r, t, f in recorrer(rutas.CASA, (EN_CAMINO, SOBRA, "Programa"), []):
            self.fechas.setdefault(int(f // 3), []).append((os.path.join(_largo(rutas.CASA), r), t, f))

    def _por_dentro(self, p):
        if p not in self.medidas:
            self.medidas[p] = [n for _d, n in _partes(p)]
        return self.medidas[p]

    def parecidas(self, o, t, f):
        """Las que pueden ser `o`: de su misma hora y su mismo tamaño o, etiquetas aparte, con las mismas medidas por dentro. (Una que no se
        entiende por dentro también puede serlo, estropeada.)"""
        cerca = [x for k in (-1, 0, 1) for x in self.fechas.get(int(f // 3) + k, ()) if abs(x[2] - f) < 2.5]
        yield from (p for p, tam, _f in cerca if tam == t)
        ext = os.path.splitext(o)[1].lower()
        otras = [p for p, tam, _f in cerca if tam != t and os.path.splitext(p)[1].lower() == ext]
        mias = [n for _d, n in _partes(o)] if otras else []
        yield from (p for p in otras if mias and self._por_dentro(p) in (mias, []))

    def sigue(self, o, t, f):
        """True: está, comprobado byte a byte. False: no está. None: hay una que lo parece y no es igual: ante la duda no se tira nada."""
        duda = False
        for p in self.parecidas(o, t, f):
            if _misma_toma(o, p):
                return True
            duda = None
        return duda


def faltan():
    """(cuántos, bytes, [cuáles]) de los eventos y las grabaciones que llegaron a la casa y ya no están en ella con ningún nombre: los
    borró la persona. Antes de liberar se le pregunta si se quitan también de donde estaban (liberar(traer=False)) o vuelven."""
    estan, b, cuales = None, 0, []
    for x in _apuntado().get("quitar") or []:
        de, hacia, _enlace, lista = (list(x) + [None])[:4]
        lista = _leer_lista(lista) if lista else None
        if not lista or not os.path.isdir(de) or es_enlace(de) or _en_la_casa(hacia, "").startswith(DEL_PROGRAMA):
            continue
        fuera = [(r, t, f) for r, t, f in recorrer(de, (), [])
                 if tuple(lista.get(r) or ()) == (t, f) and not os.path.lexists(os.path.join(_largo(hacia), r))]
        if not fuera:
            continue
        estan = _EnLaCasa() if estan is None else estan

        def falta(x):
            try:                                         # (si sigue en la casa con otro nombre, no se pregunta)
                return not any(True for _p in estan.parecidas(os.path.join(_largo(de), x[0]), x[1], x[2]))
            except OSError:
                return False                             # no se deja leer: tampoco se quitará (_rescatar vuelve a mirarlo)
        with ThreadPoolExecutor(8) as ex:                # (abrir cada toma cuesta 10-50 ms con el antivirus: de una en una, un minuto por boda)
            for (r, t, _f), si in zip(fuera, ex.map(falta, fuera)):
                if si:
                    b += t
                    cuales.append(os.path.join(os.path.basename(hacia), r))
    return len(cuales), b, cuales


def _rescatar(aparte, hacia, lista, traer=True):
    """Lo de `aparte` que no se vio llegar tal cual a la casa (nuevo, o cambiado después), o que ya no está en ella, pasa ahora, sin
    pisar nada. Lo que llegó y ya no está: si es del programa, lo quitó él y no vuelve; si es de la persona, lo que ella diga (traer)."""
    enlaces, estan = [], None
    todos = recorrer(aparte, _saltar(os.path.basename(hacia)), None, enlaces)

    def igual(x):                                        # casi todo es esto: llegó y sigue bien. De a varios: de uno en uno, 129.000 eran 10 minutos
        r, t, f = x
        d = os.path.join(_largo(hacia), r)
        return lista is not None and tuple(lista.get(r) or ()) == (t, f) and os.path.isfile(d) and (
            _en_la_casa(hacia, r).startswith(SE_REHACE) or _sigue_bien(os.path.join(_largo(aparte), r), d, t, f))
    chicos = [x for x in todos if x[1] < 64 << 20]
    with ThreadPoolExecutor(8) as ex:
        ya = {x[0] for x, si in zip(chicos, ex.map(igual, chicos)) if si}
    for r, t, f in todos:
        if r in ya:
            continue
        o, d = os.path.join(_largo(aparte), r), os.path.join(_largo(hacia), r)
        if _es_apunte(d) and os.path.lexists(d):
            continue
        llego = lista is not None and tuple(lista.get(r) or ()) == (t, f)
        rehace = _en_la_casa(hacia, r).startswith(SE_REHACE)
        if not os.path.lexists(d):
            if llego:
                if _en_la_casa(hacia, r).startswith(DEL_PROGRAMA):
                    continue
                estan = _EnLaCasa() if estan is None else estan
                esta = estan.sigue(o, t, f)              # con otro nombre (al armar, las tomas se renombran)
                if esta or esta is False and not traer:  # (de lo dudoso no se le preguntó —faltan—: vuelve)
                    continue
            _copiar(o, d, t, f)
        elif llego and (rehace or _sigue_bien(o, d, t, f)):
            continue
        elif llego and os.path.isfile(d) and abs(os.stat(d).st_mtime - f) < 2.5:
            _mover(d, _libre(d))                         # estropeado (un corte de luz lo dejó vacío o lleno de ceros): manda el original
            _copiar(o, d, t, f)
        elif not (os.path.isfile(d) and _identico(o, d, False)):
            _copiar(o, _libre(d), t, f)
    for r in enlaces:
        d = os.path.join(hacia, r)
        if not os.path.lexists(_largo(d)):
            enlazar(d, os.readlink(os.path.join(_largo(aparte), r)).replace("\\\\?\\", ""))


def _quitar(de, hacia, enlace, lista=None):
    """Lo de antes, ya en la casa, se va; en su lugar, el enlace. False si algo lo tiene abierto (sigue entero, donde estaba).
    lista: {relativa: (tamaño, fecha)} de lo que se VIO llegar: solo eso se da por pasado (una hora no sirve: lo que se copia con el
    Explorador conserva su fecha). Primero se aparta (todo o nada: desde ahí nadie escribe dentro) y DESPUÉS se mira."""
    if _mismo_sitio(de, hacia):
        return False                                     # NUNCA: es lo único que hay
    aparte = de + VIEJO if not os.path.lexists(de + VIEJO) else _libre(de + VIEJO)     # (ese nombre puede ser de la persona)
    _resto(aparte, hacia)                                # antes de tocar nada: si se corta, se sabe qué es y a dónde iba
    otros = [x for x in _apuntado().get("por_enlazar") or [] if x[0] != de]
    if enlace:
        _apuntar(por_enlazar=otros + [[de, hacia]])
    try:
        _mover_datos(de, aparte)
        _poner_enlaces()                                 # ya: comparar puede tardar minutos, y quien busque ahí encuentra la casa
        try:
            _rescatar(aparte, hacia, lista, _apuntado().get("traer", True))
        except OSError:
            if es_enlace(de):
                os.rmdir(de)
            _mover(aparte, de)
            _apuntar(enlaces=[x for x in _apuntado().get("enlaces") or [] if x[0] != de])
            raise
    except OSError:
        _resto(aparte, None)
        _apuntar(por_enlazar=otros)
        return False
    _resto(aparte, "")
    if _borrar(aparte):
        _resto(aparte, None)
    return True


# ---------------------------------------------------------------- el programa de antes
def _es_programa(d):
    """¿Esa carpeta es una instalación del programa (y no un enlace ni otra cosa)? Solo eso se quita."""
    return bool(d) and os.path.isdir(d) and not es_enlace(d) and os.path.isfile(os.path.join(d, rutas.NOMBRE_APP + ".exe")) \
        and os.path.isdir(os.path.join(d, "_internal"))


def traer_recursos(viejo, nuevo):
    """La música, los efectos, las fuentes y las plantillas con dueño que tenía el programa de antes y el nuevo no trae (la
    actualización pública no las lleva): se COPIAN; las de antes siguen por si algo falla. Devuelve cuántas."""
    de, a = os.path.join(viejo or "", "_internal", "recursos"), os.path.join(nuevo, "_internal", "recursos")
    if not viejo or not os.path.isdir(de) or es_enlace(viejo) or _mismo_sitio(viejo, nuevo):
        return 0
    n = 0
    for r, t, f in recorrer(de, (), []):
        d = os.path.join(_largo(a), r)
        if not os.path.exists(d):
            _copiar(os.path.join(_largo(de), r), d, t, f)
            n += 1
    return n


def quitar_programa(viejo, nuevo):
    """Lo último de todo, con los accesos ya en el sitio nuevo: el programa de antes (sus archivos, no los datos de nadie) se va y
    queda un enlace al de ahora: un acceso anclado o la conexión con Claude que apunten allí siguen abriendo el bueno (rutas._casa
    sigue el enlace)."""
    if not _es_programa(viejo) or not _es_programa(nuevo) or _mismo_sitio(viejo, nuevo):
        return False
    aparte = viejo.rstrip("\\/") + VIEJO
    aparte = aparte if not os.path.lexists(aparte) else _libre(aparte)
    _resto(aparte, "")
    try:
        _mover(viejo, aparte)
    except OSError:                                      # abierto (la conexión con Claude lo tiene): otro día
        _resto(aparte, None)
        _apuntar(programa=viejo)
        return False
    enlazar(viejo.rstrip("\\/"), nuevo)
    marca = os.path.join(os.path.dirname(viejo.rstrip("\\/")), rutas.MARCA_CASA)       # su carpeta ya no es la del programa
    if os.path.isfile(marca) and _nc(os.path.dirname(marca)) != _nc(rutas.CASA or ""):
        os.remove(marca)
    if _borrar(aparte):
        _resto(aparte, None)
    return True


def terminar_pendiente(log=print):
    """Al abrir el programa (en un hilo): lo que un corte dejó a medias, el programa de antes, si seguía abierto, y las copias que quedaron en otra
    carpeta que se canceló. Los datos de antes NO se quitan aquí: eso se le pregunta a la persona (pendiente, liberar)."""
    if not rutas.CASA:
        return 0
    _terminar_cortes()
    viejo, hecho = _apuntado().get("programa"), False
    if viejo:
        hecho = quitar_programa(viejo, os.path.join(rutas.CASA, "Programa"))
        if hecho:
            log("El programa de antes ya se quitó de %s." % viejo)
        if not _es_programa(viejo):
            _apuntar(programa="")
    recoger_cortadas(log)
    return int(hecho)


def _poner_ficha(antes):
    """La ficha de Configuración > Aplicaciones (del usuario: sin administrador) dice dónde está el programa, y de ella se fían el instalador
    y Desinstalar: si decía la carpeta de antes, la de ahora. Si no la hay, o es de otra instalación, no se toca."""
    if not rutas.CASA or not rutas.ES_WIN:
        return
    aqui = os.path.join(rutas.CASA, "Programa")
    quitar = '"%s" /desinstalar' % os.path.join(aqui, "Desinstalar.exe")
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _FICHA, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as k:
            if _nc(str(winreg.QueryValueEx(k, "InstallLocation")[0])) != _nc(os.path.join(antes, "Programa")):
                return
            for nombre, v in (("DisplayIcon", os.path.join(aqui, rutas.NOMBRE_APP + ".exe") + ",0"), ("UninstallString", quitar),
                              ("QuietUninstallString", quitar + " /silencioso"), ("InstallLocation", aqui)):      # (la que dice que falta, al final)
                winreg.SetValueEx(k, nombre, 0, winreg.REG_SZ, v)
    except (ImportError, OSError):
        pass


def casa_movida(antes, log=print):
    """El disco de la casa cambió de letra o la persona movió la carpeta (rutas.CASA_ANTES): el programa abre igual, pero lo guardado
    apuntaba a la de antes. Se llama ANTES de leer nada."""
    n = corregir_rutas(rutas.DATOS, [(antes, rutas.CASA)])
    d = _apuntado()
    if d:
        c = [(antes, rutas.CASA)]
        _apuntar(quitar=[[_al_dia(x[0], c), _al_dia(x[1], c)] + list(x[2:]) for x in d.get("quitar") or []],      # (x[0]: «Lo de antes» va en la casa)
                 enlaces=[[x[0], _al_dia(x[1], c)] for x in d.get("enlaces") or []],
                 restos={_al_dia(k, c): _al_dia(v, c) if v else "" for k, v in (d.get("restos") or {}).items()})
    if not os.path.isfile(os.path.join(antes, rutas.MARCA_CASA)):       # (si la de antes sigue ahí, esta es una copia: lo del equipo es de la otra)
        _reapuntar(_apuntado().get("enlaces") or [])
        _poner_fuentes(os.path.join(antes, "Datos"), rutas.DATOS)
        _poner_ficha(antes)
    rutas.apuntar_casa()
    log("La carpeta del programa pasó de %s a %s: %d archivos con las rutas al día." % (antes, rutas.CASA, n))
    return n

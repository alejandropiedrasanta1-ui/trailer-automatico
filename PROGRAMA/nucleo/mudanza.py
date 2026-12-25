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
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import rutas

EN_CAMINO = ".mudanza"                               # <casa>/.mudanza: lo copiado que aún no está en su sitio
VIEJO = ".viejo"                                     # lo de antes, ya en la casa, mientras se borra (liberar)
A_MEDIAS = ".~trailer"                               # un archivo que aún se está copiando
LLEVO = "llevo.txt"                                  # <casa>/.mudanza/llevo.txt: los bytes que ya llegaron (el instalador lo descuenta de lo que hace falta)
LLEGO = "llego.txt"                                  # <casa>/Datos/llego.txt: los bytes que pasaron, ya con todo en su sitio (si no llegó a registrarse, o se vuelve a ella sin liberar, el instalador no pide otra vez ese sitio)
CORTADA = "mudanza_cortada.txt"                      # en el Datos de donde sale: las carpetas a las que se empezó a pasar y no se terminó, una por línea (Instalador.cs propone la última)
DE_QUIEN = "de_quien.json"                           # <casa>/.mudanza/de_quien.json: de qué equipo y usuario es lo que hay ahí a medias (un disco externo va de uno a otro)
APARTE = "aparte"                                    # <casa>/.mudanza/aparte: lo copiado en otro intento que ya no está así en su sitio (_recoger mira qué es)
NO_VIAJA = {"actualizacion", "temporal", "cache", CORTADA, LLEGO, "mudanza.json", "casa.txt"}      # de Datos: se bajan o se rehacen solos, o son los apuntes de ESA casa
SE_REHACE = ("proxies\\", "datos\\analisis\\cuadros\\", "datos\\miniaturas\\", "datos\\respaldos\\")    # lo que quita «Borrar caché» (limpieza)
APARTADOS = "_apartados.txt"                         # <programa>/_apartados.txt: de la versión anterior, lo que estaba en uso al actualizar (Instalador.cs, CopiarEncima)
PASAJERO = ("datos\\analisis\\armado_en_curso.json",)  # lo de un trabajo a medias de entonces: aunque no llegara, no vuelve (ofrecería seguirlo)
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


class SinPapelera(NoCabe):
    """Lo que dijo que se quitara no puede ir a la Papelera de su disco (no tiene, o no cabe): se queda donde está."""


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


def _parte(ruta):
    """«D:\\TrailerAutomatico\\EVENTOS TERMINADOS\\X» -> «EVENTOS TERMINADOS\\X»: qué parte de una casa es, sea de la que sea y con la letra que tuviera el
    disco. "" si no es de ninguna. (Se mira por el final: la casa puede estar en «D:\\Datos».)"""
    arriba, n = os.path.split(ruta.rstrip("\\/"))
    padre = os.path.normcase(os.path.basename(arriba))
    if padre == os.path.normcase("EVENTOS TERMINADOS"):
        return os.path.join("EVENTOS TERMINADOS", n)
    if padre == "datos" and n.lower() == "licencia":
        return os.path.join("Datos", "licencia")
    return next((x for x in ("Datos", "Proxies", COPIADO, "EVENTOS TERMINADOS") if os.path.normcase(x) == os.path.normcase(n)), "")


def _de_esta_casa(ruta):
    """¿Es una de las carpetas de ESTA casa (Datos, un evento…)? Lo de su .mudanza y su «Lo de antes» está dentro, pero no lo es."""
    p = _parte(ruta)
    return p != "" and _nc(ruta) == _nc(os.path.join(rutas.CASA, p))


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
    lleva. True si no quedó nada (con el disco desconectado tampoco se ve nada, y no es eso)."""
    def otra(fn, p, _ex):
        try:
            os.chmod(p, stat.S_IWRITE)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(_largo(ruta), onexc=otra)
    return not os.path.lexists(_largo(ruta)) and os.path.isdir(os.path.dirname(_largo(ruta).rstrip("\\")))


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


def _es_trozo(o, d):
    """¿`o` (una copia que se cortó) es el principio de `d`? Que el entero exista con ese nombre no basta: puede ser otra versión."""
    try:
        n = os.path.getsize(o)
        if os.path.getsize(d) < n:
            return False
        with _abrir(o) as f, _abrir(d) as g:
            while n > 0:
                u = f.read(min(n, 4 << 20))
                if not u or u != g.read(len(u)):
                    return False
                n -= len(u)
        return True
    except OSError:
        return False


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


def _reenlazar(desde, hacia):
    """El enlace de `desde` pasa a llevar a `hacia`, sin un instante en que no haya ninguno: si se corta, el de antes está al lado como «x.~trailer»
    (_enlaces_a_medias). Sin camino, un evento entero dejaba de verse. True si quedó; False: algo lo tiene abierto, y sigue como estaba."""
    aparte = desde + A_MEDIAS
    try:
        if es_enlace(aparte):
            os.rmdir(aparte)
        os.rename(desde, aparte)
    except OSError:
        return False
    if enlazar(desde, hacia):
        try:
            os.rmdir(aparte)
        except OSError:                                  # (lo quita _enlaces_a_medias al abrir)
            pass
        return True
    os.rename(aparte, desde)
    return False


def _enlaces_a_medias():
    """Lo que un corte dejó en _reenlazar: si el nuevo no llegó a ponerse, vuelve el de antes. Si en ese instante el programa de antes estrenó una carpeta ahí,
    se juntan en la de verdad y manda la estrenada: quitar el enlace era dejar atrás todo lo demás."""
    escritorio = rutas._escritorio()
    try:
        eventos = [os.path.join(escritorio, x[:-len(A_MEDIAS)]) for x in os.listdir(escritorio) if x.startswith(rutas.PREFIJO_TERMINADO) and x.endswith(A_MEDIAS)]
    except OSError:
        eventos = []
    for x in [x[0] for x in _origenes()] + [x[0] for x in _apuntado().get("enlaces") or []] + eventos:
        if es_enlace(x + A_MEDIAS):
            try:
                lleva = os.path.realpath(x + A_MEDIAS)
                if os.path.isdir(x) and not es_enlace(x) and os.path.isdir(lleva) and _disco(x) == _disco(lleva):
                    _mover_datos(x, lleva, hacer=lambda de, a: _juntar(de, a, relevo=lambda _d: "al lado"))
                os.rmdir(x + A_MEDIAS) if os.path.lexists(x) else os.rename(x + A_MEDIAS, x)
            except OSError:
                pass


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
    a = os.path.basename(a)
    return NO_VIAJA if a == "Datos" else {CORTADA} if a == "licencia" else ()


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


def _juntar(de, a, manda_la_casa=False, relevo=None, tercos=None, es_copia=False):
    """Pasa `de` a `a` en el mismo disco sin perder nada: lo que no está, cambia de sitio; las carpetas se juntan; con dos archivos
    distintos del mismo nombre queda el más nuevo (o el de la casa) y el otro, al lado, como «x (de antes).ext».
    relevo: lo de `a` es una copia anterior de lo mismo (_Relevo): manda siempre lo de `de`, y relevo(ruta) dice qué se hace con lo que ya había.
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
            elif os.path.isdir(o) and os.path.isdir(d) and not es_enlace(o) and not es_enlace(d):
                _juntar(o, d, manda_la_casa, relevo, tercos, es_copia)
            elif _el_mismo(o, d):
                continue                             # es él mismo por otro camino (un enlace): no se toca
            elif dos and (_es_apunte(d) or _identico(o, d, es_copia)):
                os.chmod(o, stat.S_IWRITE)
                os.remove(o)
            elif dos and not manda_la_casa and (relevo or os.path.getmtime(o) >= os.path.getmtime(d)):
                try:
                    que = relevo(d) if relevo else "al lado"
                    if que == "pisar":
                        os.chmod(d, stat.S_IWRITE)
                        os.replace(o, d)
                    elif que == "dejar":
                        _mover(o, _libre(d))
                    else:
                        if que == "al lado":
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
    out, vistas, de_siempre = [], set(), _origenes(vieja)
    # (lo suelto, solo si no se llega a ello desde su sitio de siempre: tras dos cortes, los datos pueden estar en una y los eventos en otra)
    cubiertas = set() if vieja else {os.path.normcase(a) for suya, a, _e in de_siempre if _de_verdad(suya, a)}
    for suya, a, enlace in de_siempre + ([] if vieja else [x for x in _sueltas() if os.path.normcase(x[1]) not in cubiertas]):
        for de in _de_verdad(suya, a):
            if any(_dentro(de, x) for x in vistas):
                continue                                 # viaja dentro de otra: Datos\licencia
            if rutas.CASA and _nc(os.path.realpath(de)) == _nc(os.path.realpath(os.path.join(rutas.CASA, a))):
                continue                                 # ya es lo de la casa
            vistas.add(_nc(de))
            out.append((de, a, enlace, suya))
    return out


def _sueltas():
    """Lo de C: ya se pasó a una carpeta que no llegó a registrarse (los enlaces de siempre llevan a ella), y ahora se elige otra: lo demás que haya en esa, aunque
    ningún enlace lo diga, también es de aquí. (Si tenía vida propia —otra computadora—, no.)"""
    otra = os.path.dirname(os.path.realpath(_origenes()[0][0]))
    if not es_enlace(_origenes()[0][0]) or _nc(otra) == _nc(rutas.CASA) or not _a_medio_poner(otra):
        return []
    eventos = os.path.join(otra, "EVENTOS TERMINADOS")
    return [(os.path.join(otra, x), x, False) for x in ("Proxies", COPIADO)] + [
        (os.path.join(eventos, x), os.path.join("EVENTOS TERMINADOS", x), False) for x in (os.listdir(eventos) if os.path.isdir(eventos) else ())]


def _ya_en_casa(vieja=None):
    """[carpetas de esta casa] que ya son lo que se usa hoy (la de antes llega a ellas por un enlace): no hay que pasarlas, y nada de ahí sobra."""
    return [os.path.join(rutas.CASA, a) for suya, a, _e in _origenes(vieja) for de in _de_verdad(suya, a)
            if _nc(os.path.realpath(de)) == _nc(os.path.realpath(os.path.join(rutas.CASA, a)))]


def _de_verdad(suya, a):
    """[carpetas] donde está de verdad lo de `suya`: ella misma o, si es un enlace, a donde lleva. Si una mudanza a OTRA carpeta se cortó
    justo al moverlo, está repartido entre el .mudanza de aquella y su sitio en ella: las dos."""
    if not es_enlace(suya):
        return [suya] if os.path.isdir(suya) else []
    base, corte, _resto_ = _adonde(suya).partition(os.sep + EN_CAMINO + os.sep)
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
                try:
                    os.remove(tmp)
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
def _apuntado(datos=None):
    """Lo apuntado en esta casa, o en la de esos `datos`."""
    try:
        with open(os.path.join(datos or rutas.DATOS, "mudanza.json"), encoding="utf-8") as f:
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
      restos      {carpeta apartada: a dónde iba o, si ya se miró y solo falta borrarla, «#disco-carpeta» (_cual)}
      programa    la carpeta del programa de antes que estaba abierta
      sin_estrenar  la mudanza terminó, pero el programa aún no se ha abierto aquí (se fue la luz antes de registrarlo): todo lo que hay son copias
                  («propia»: ya tenía cosas suyas, de otra computadora: ahí no se quita nada)
      pasaron     lo que le llegó a esta casa en otra vida (con sus listas), mientras dura la mudanza que la vuelve a hacer la casa
      cortadas    {otra carpeta donde se empezó y se canceló: [lo que después sí pasó aquí]} (recoger_cortadas)"""
    _escribir_apuntes(dict(_apuntado(), **cambios))


def _escribir_apuntes(d):
    ruta = os.path.join(rutas.DATOS, "mudanza.json")
    d = dict(d, cuando=time.strftime("%Y-%m-%d %H:%M:%S"))
    os.makedirs(rutas.DATOS, exist_ok=True)
    with open(ruta + A_MEDIAS, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(ruta + A_MEDIAS, ruta)


def _con_esta_letra(d):
    """Los apuntes de esta casa hablan de ella. Si se cortó y el disco volvió con otra letra antes de que casa_movida lo supiera, la suya es la de ahora."""
    def aqui(a):
        return os.path.join(rutas.CASA, _parte(a)) if a and _parte(a) else a
    for k in ("quitar", "enlaces", "por_enlazar"):
        if d.get(k):
            d[k] = [[x[0], aqui(x[1])] + list(x[2:]) for x in d[k]]
    if d.get("en_curso"):
        d["en_curso"] = dict(d["en_curso"], cambios=[[de, aqui(a)] for de, a in d["en_curso"].get("cambios") or []])
    if d.get("restos"):
        d["restos"] = {k: aqui(v) for k, v in d["restos"].items()}
    return d


def _cual(ruta):
    """«#disco-carpeta»: esa carpeta y no otra que un día se llame igual (dos discos externos que se turnan la letra). Lo ya mirado se borra sin volver a
    mirar SOLO si es ella."""
    s = os.stat(ruta)
    return "#%d-%d" % (s.st_dev, s.st_ino)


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


def _mover_datos(de, a, espera=90, por=None, hacer=None):
    """_mover (o `hacer`) para una carpeta que puede llevar las letras de los títulos. El servicio de fuentes de Windows las sigue mirando un rato después de
    descargarlas (medido: hasta 2,5 s, y más con el equipo cargado) y mientras tanto no deja mover su carpeta: si es eso, se espera.
    por: el camino por el que Windows las cargó, si no es ese (tras un corte, al arrancar, por el enlace)."""
    hasta = time.monotonic() + espera
    while True:
        _soltar_fuentes(de)
        if por:
            _soltar_fuentes(por)
        try:
            return (hacer or _mover)(de, a)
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
        if x in (LLEVO, DE_QUIEN, "cerca.json"):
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


def _recoger(raiz, a, estan, menos=()):
    """`raiz`: copias que dejó un intento sin terminar de lo que va en `<casa>/<a>`. Quita SOLO lo que se comprueba, archivo por archivo y byte a byte,
    que está en la casa (con ese nombre o con otro). Devuelve {relativa: (tamaño, fecha)} de lo demás, que se queda donde está. menos: ni se miran."""
    def copia(x):
        r, t, f = x
        o, d = os.path.join(_largo(raiz), r), os.path.join(_largo(rutas.CASA), a, r)
        try:
            if os.path.lexists(d) and _el_mismo(o, d):   # él mismo por otro camino (un enlace): no es una copia
                return False
            if r.endswith(A_MEDIAS):                     # se cortó copiándolo: sobra si el entero está
                esta = _es_trozo(o, d[:-len(A_MEDIAS)])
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
    todos = [x for x in recorrer(raiz, (), []) if not os.path.join(a, x[0]).lower().startswith(tuple(menos))]
    quedan = {x[0]: (x[1], x[2]) for x in todos if x[1] >= 64 << 20 and not copia(x)}       # los grandes, de uno en uno; los chicos, de a varios
    chicos = [x for x in todos if x[1] < 64 << 20]
    with ThreadPoolExecutor(8) as ex:
        quedan.update({x[0]: (x[1], x[2]) for x, si in zip(chicos, ex.map(copia, chicos)) if not si})
    _sin_vacias(raiz)
    return quedan


def _partes_de(raiz):
    """[Datos, Proxies, Material copiado, EVENTOS TERMINADOS\\EVENTO…] lo que hay dentro de un .mudanza (o de su «aparte»). Los eventos, de uno en uno; si
    entre ellos hay un archivo suelto, la carpeta entera: así tampoco se queda atrás."""
    out = [x for x in ("Datos", "Proxies", COPIADO) if os.path.isdir(os.path.join(raiz, x))]
    ev = os.path.join(raiz, "EVENTOS TERMINADOS")
    hay = sorted(os.listdir(ev)) if os.path.isdir(ev) else []
    if any(os.path.isfile(os.path.join(ev, x)) for x in hay):
        return out + ["EVENTOS TERMINADOS"]
    return out + [os.path.join("EVENTOS TERMINADOS", x) for x in hay]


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
    resto, lo que se quitó ENTERO de su sitio (la persona lo borró creyéndolo ya pasado) pasa a la casa; y lo suelto, a <casa>/Lo de antes (_la_sobra)."""
    if not os.path.isdir(camino) or _con_algo_unico(camino):
        return
    estan = _una_vez(_EnLaCasa)
    for a in _partes_de(camino):
        if not _paso(a, pasaron) and _recoger(os.path.join(camino, a), a, estan):
            _juntar(os.path.join(camino, a), os.path.join(rutas.CASA, a), True)
    aparte = os.path.join(camino, APARTE)
    for a in _partes_de(aparte):
        if _recoger(os.path.join(aparte, a), a, estan):
            _juntar(os.path.join(aparte, a), os.path.join(rutas.CASA, SOBRA, a))


def _la_sobra(quitar):
    """`quitar` con lo que haya en <casa>/Lo de antes, tal como está ahora: se pregunta por ello como por lo demás (pendiente, faltan, liberar)."""
    raiz, out = os.path.join(rutas.CASA, SOBRA), []
    for i, a in enumerate(_partes_de(raiz)):
        hay = {r: (t, f) for r, t, f in recorrer(os.path.join(raiz, a), (), [])}
        if hay:
            lista = "mudanza_lista_%d_s%d.gz" % (time.time_ns() // 1_000_000, i)
            _guardar_lista(lista, hay)
            out.append([os.path.join(raiz, a), os.path.join(rutas.CASA, a), False, lista, sum(t for t, _f in hay.values())])
    return [x for x in quitar if _nc(x[0]) not in [_nc(y[0]) for y in out] and (not _dentro(x[0], raiz) or os.path.isdir(x[0]))] + out


class _Relevo:
    """Lo que hay en la casa es una copia ANTERIOR de lo que llega: esta casa se dejó sin liberar y se vuelve a ella, o ya pasó todo una vez y la instalación
    no llegó a registrarse. Manda lo que llega. De lo de aquí, en Datos: se pisa si es exactamente lo que ya pasó una vez (el programa lo cambió después), y si
    no, se aparta (camino/aparte) y se mira al final. Lo de la persona (un video rehecho), al lado: «x (de antes)»."""

    def __init__(self, camino, fuente, suyo, viejos, seguro=False):
        self.camino, self.casa, self.seguro = camino, os.path.dirname(camino), seguro
        self.sabido = _una_vez(lambda: self._leer(fuente, suyo, viejos))

    def _leer(self, fuente, suyo, viejos):
        out = {}
        for x, en, datos in [(x, x[1], rutas.DATOS) for x in viejos] + [(x, x[0], fuente) for x in suyo.get("quitar") or []]:
            if _dentro(en, self.casa) and len(x) > 3 and x[3]:
                out.update((_nc(os.path.join(en, r)), tuple(v)) for r, v in (_leer_lista(os.path.join(datos, x[3])) or {}).items())
        return out

    def __call__(self, d):
        rel = os.path.relpath(d.replace("\\\\?\\", ""), self.casa)
        if not _es_datos(rel):
            return "al lado"
        if rel.lower().startswith(_PAPELES):
            return "dejar"                                   # (el registro de aquí se queda en su sitio)
        s, k = os.stat(d), self.sabido().get(_nc(os.path.join(self.casa, rel)))
        # (seguro: es la misma vida. Si no lo es del todo, los ajustes y la licencia no se pisan: si lo que llega fuera de un Windows recién puesto, serían lo
        # único que queda de los de siempre)
        if k and abs(s.st_mtime - k[1]) < 2.5 and (s.st_size == k[0] or rel.lower().endswith((".json", ".json.bak"))) and (
                self.seguro or not ("licencia" in rel.lower() or rel.lower()[len("datos\\"):] in VITALES)):
            return "pisar"
        a = os.path.join(_largo(self.camino), APARTE, rel)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        _mover(d, _libre(a) if os.path.lexists(a) else a)
        return "apartado"


def _misma_vida(piezas, viejos):
    """Lo que ya hay en esta casa, ¿es una copia anterior de lo MISMO que llega? Por lo que se sabe que le llegó una vez: si al menos la mitad sigue igual en
    lo de ahora, sí. (Un disco que vivió en otra computadora, o Windows recién formateado: no, y ahí manda lo de la casa.)"""
    for p in [p for p in piezas if p.a == "Datos"] or piezas:
        for x in viejos:
            if _nc(x[1]) == _nc(p.en_casa) and len(x) > 3 and x[3]:
                fijos = {r: tuple(v) for r, v in (_leer_lista(x[3]) or {}).items() if not _en_la_casa(p.en_casa, r).startswith(SE_REHACE + _PAPELES)}
                # (por la fecha: al corregirles las rutas, los .json cambian de tamaño)
                if fijos and 2 * sum(r in p.vistos and abs(p.vistos[r][1] - f) < 2.5 for r, (_t, f) in fijos.items()) >= len(fijos):
                    return True
    return False


# ---- lo que quedó a medias en OTRA carpeta
def _leer_cortadas(datos):
    try:
        with open(os.path.join(datos, CORTADA), encoding="utf-8") as f:
            return [x.strip() for x in f if x.strip()]
    except (OSError, UnicodeDecodeError):
        return []


def _yo():
    return [os.environ.get("COMPUTERNAME") or "", _nc(os.path.expanduser("~"))]


def _sitios_de_apuntes(vieja):
    """Donde vive lo de antes, dos sitios que no cambian de carpeta a la vez: si se corta justo al mover uno, o la persona lo borra, queda el otro."""
    return [vieja, os.path.join(vieja, "Datos")] if vieja else [x[0] for x in _origenes()[:2]]


def _apuntar_cortada(vieja):
    """Antes de copiar el primer byte: si esto no se termina (se cierra, se va la luz) y otro día se elige otra carpeta, se sabe que aquí quedó una
    copia. Va donde está lo de antes, que es lo que tienen en común los dos intentos, y en .mudanza de quién es, por si se borra todo."""
    for d in _sitios_de_apuntes(vieja):
        otras = [x for x in _leer_cortadas(d) if _nc(x) != _nc(rutas.CASA)]
        try:
            with open(os.path.join(d, CORTADA), "w", encoding="utf-8") as f:
                f.write("\n".join(otras + [rutas.CASA]) + "\n")
        except OSError:
            pass
    camino = os.path.join(rutas.CASA, EN_CAMINO)
    os.makedirs(camino, exist_ok=True)
    try:
        with open(os.path.join(camino, DE_QUIEN), "w", encoding="utf-8") as f:
            json.dump(_yo(), f)
    except OSError:
        pass


def _en_la_raiz_de_los_discos():
    """Las carpetas TrailerAutomatico en la raíz de un disco donde quedó una mudanza a medias de ESTE equipo y usuario."""
    out = []
    for d in _discos():
        casa = os.path.join(d, rutas.NOMBRE_APP)
        try:
            with open(os.path.join(casa, EN_CAMINO, DE_QUIEN), encoding="utf-8") as f:
                if json.load(f) == _yo():
                    out.append(casa)
        except (OSError, ValueError):
            pass
    return out


def _discos():
    """Los discos fijos de este equipo."""
    try:
        import ctypes
        return [d for d in os.listdrives() if ctypes.windll.kernel32.GetDriveTypeW(d) == 3]
    except (AttributeError, ImportError, OSError):
        return []


def _otras_carpetas(sitios, mas=()):
    """Todas las carpetas a las que se empezó a pasar y no son esta: lo apuntado en `sitios`, y lo que cada una de esas tenga apuntado a su vez (la que solo
    conocía otra que tampoco terminó se quedaba olvidada, con lo único que había de un evento)."""
    out, vistas = [], {_nc(rutas.CASA)}
    cola = [x for d in sitios for x in _leer_cortadas(d) + list(_apuntado(d).get("cortadas") or {})] + list(mas) + _en_la_raiz_de_los_discos()
    while cola:
        x = cola.pop(0)
        if _nc(x) not in vistas:
            vistas.add(_nc(x))
            out.append(x)
            cola += _leer_cortadas(os.path.join(x, "Datos")) + list(_apuntado(os.path.join(x, "Datos")).get("cortadas") or {})
    return out


def _a_medias_en_otras(vieja):
    """Las OTRAS carpetas donde un cambio de sitio en el mismo disco se cortó: en su .mudanza/cerca está lo ÚNICO que hay, y puede no quedar ni el enlace. Si
    se cortó entre juntar una carpeta y poner su enlace bien, el de siempre no lleva a nada, pero dice a cuál iba: …\\.mudanza\\cerca\\0."""
    lleva = [os.path.realpath(suya).partition(os.sep + EN_CAMINO + os.sep) for suya, _a, _e in _origenes(vieja) if es_enlace(suya)]
    return [x for x in _otras_carpetas(_sitios_de_apuntes(vieja) + [rutas.DATOS], [base for base, corte, _resto_ in lleva if corte])
            if _leer_diario(os.path.join(x, EN_CAMINO))[0]]


def _juntar_cortadas(vieja, pasaron, suyo):
    """Ya terminó aquí: las OTRAS carpetas a medias pasan a mudanza.json con lo que esta mudanza sí pasó ({carpeta: [Datos, Proxies…]}); las recoge
    recoger_cortadas al abrir el programa."""
    d = _apuntado()
    sitios = {rutas.DATOS, os.path.join(rutas.DATOS, "licencia"), *_sitios_de_apuntes(vieja), *(x[0] for x in d.get("quitar") or [] if _es_datos(_parte(x[1])))}
    c = dict(suyo.get("cortadas") or {}, **(d.get("cortadas") or {}))
    c.update((x, sorted(pasaron)) for x in _otras_carpetas(sorted(sitios), list(c)) if _nc(x) not in {_nc(y) for y in c})
    c = {k: v for k, v in c.items() if _nc(k) != _nc(rutas.CASA)}
    if c or d.get("cortadas"):
        _apuntar(cortadas=c)
    esperan = [x[0] for x in d.get("quitar") or [] if os.path.isdir(x[0]) and not es_enlace(x[0])]
    for s in sitios:                                     # (donde sigue lo de antes, el apunte de ESTA se queda hasta que se abra aquí: _estrenada)
        try:
            if not any(_dentro(x, s) for x in esperan):
                os.remove(os.path.join(s, CORTADA))
            elif _leer_cortadas(s):
                with open(os.path.join(s, CORTADA), "w", encoding="utf-8") as f:
                    f.write(rutas.CASA + "\n")
        except OSError:
            pass


def _estrenada():
    """El programa se abre en esta casa: ya es la de verdad, y lo de antes deja de apuntar a ella como «a medias»."""
    d = _apuntado()
    if not d.get("sin_estrenar"):
        return
    for s in {y for x in d.get("quitar") or [] for y in (x[0], os.path.dirname(x[0]))}:      # (la de antes, y la raíz de la casa de antes)
        try:
            if [_nc(x) for x in _leer_cortadas(s)] == [_nc(rutas.CASA)]:
                os.remove(os.path.join(s, CORTADA))
        except OSError:
            pass
    _apuntar(sin_estrenar=False)


# lo que deja en su Datos una instalación que no se terminó: el registro, los temporales y los apuntes
_PAPELES = tuple("datos\\" + x for x in ("temporal\\", "registro\\", "cache\\", "mudanza.json", "mudanza_lista_", "casa.txt", "instalado.txt", LLEGO))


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
    """¿Se cortó cuando ya se estaba poniendo cada cosa en su sitio, o terminó y nunca se abrió? Entonces lo que hay en esa carpeta también son copias
    nuestras (si no tenía vida propia: esa es de otra instalación y no se mira)."""
    d = _apuntado(os.path.join(otra, "Datos"))
    if d.get("sin_estrenar"):
        return d["sin_estrenar"] is True
    en_curso = d.get("en_curso")
    return bool(en_curso) and not en_curso.get("propia") and not os.path.lexists(os.path.join(otra, rutas.MARCA_CASA))


def _esta_el_disco(ruta):
    return os.path.isdir(os.path.splitdrive(os.path.abspath(ruta))[0] + os.sep)


def _que_era(de):
    """«C:\\…\\Videos\\MATERIAL TRAILER AUTOMATICO» -> «Material copiado»: qué parte de una casa es una de las carpetas de siempre."""
    n = os.path.basename(de.rstrip("\\/"))
    siempre = {rutas.NOMBRE_APP.lower(): "Datos", ".trailer_automatico": os.path.join("Datos", "licencia"), rutas.NOMBRE_PROXIES.lower(): "Proxies",
               "material trailer automatico": COPIADO}
    return _parte(de) or siempre.get(n.lower()) or (os.path.join("EVENTOS TERMINADOS", n) if n.startswith(rutas.PREFIJO_TERMINADO) else "")


def _en_cerca(camino):
    """[(carpeta, qué parte es)] de lo que un cambio de sitio en el mismo disco dejó sin poner en .mudanza/cerca. Lo que no se sepa qué es (se estropeó su
    diario) iría a «Lo de antes»: eso no es una copia, es lo único que hay, y callarlo era perderlo de vista."""
    cerca, out = os.path.join(camino, "cerca"), []
    quien = {os.path.basename(en): a or _que_era(de) for de, en, a, _enlace in _leer_diario(camino)[0]}
    for n in os.listdir(cerca) if os.path.isdir(cerca) else ():
        d, fallos = os.path.join(cerca, n), []
        if os.path.isdir(d) and not es_enlace(d) and (recorrer(d, (), fallos) or fallos):      # (vacía: ya se puso todo)
            out.append((d, quien.get(n) or os.path.join(SOBRA, "quedo en %s" % os.path.splitdrive(os.path.abspath(camino))[0].rstrip(":"), n)))
    return out


def _de_atras(x):
    """¿Eso de «quitar» es de una carpeta que se dejó a medias (recoger_cortadas), y no de donde vivía lo de antes?"""
    return x[5:] in (["atras"], ["traer"]) or bool(re.search(r"_c\d+\.gz$", x[3] if len(x) > 3 and x[3] else ""))


def _ya_dijo(x):
    """¿Y dijo que se trajera, pero algo lo tenía abierto? Lo sigue quedo_atras al abrir otro día, sin volver a preguntar."""
    return x[5:] == ["traer"]


# en los Datos de una carpeta a medias: lo que se rehace solo y nuestros papeles, que ni se guardan ni se preguntan
_SE_TIRA = ("datos\\analisis\\cuadros\\", "datos\\miniaturas\\") + _PAPELES + PASAJERO
# lo que hay dentro de Datos y es SUYO, no del programa: sus proyectos, el material soltado (VISTO: 23 GB en la PC de la persona) y los eventos terminados que van
# por dentro. Se trata como sus tomas: si ya no está en la casa se mira si sigue con otro nombre y se pregunta, y lo que se quite va a la Papelera
_DE_SU_TRABAJO = ("datos\\plantillas_eventos\\", "datos\\trabajo\\1 material\\", "datos\\trabajo\\evento terminado")
_SUYO = _DE_SU_TRABAJO + ("datos\\musica\\", "datos\\musica_1min\\", "datos\\musica_fiesta\\", "datos\\plantillas_ref\\")      # (y las canciones y las plantillas que agregó)


def _a_respaldos(de, a, resto, hay):
    """De los DATOS que quedaron en una carpeta a medias, qué hay que preguntarle: sus proyectos (faltan, o son otra versión) y, si falta mucho o un ajuste —los
    borró creyéndolos ya pasados—, todo lo que falta y sus ajustes. Lo demás (un análisis que el programa cambió o quitó después) no le dice nada: pasa a
    Datos/respaldos, comprobado. hay: todo lo que había. Devuelve lo que queda por preguntar."""
    if not _es_datos(a):
        return resto

    def dentro(r):
        return os.path.join(a, r).lower()
    faltan_ = {r for r in resto if not dentro(r).startswith(_SE_TIRA + ("datos\\respaldos\\",)) and not os.path.lexists(os.path.join(_largo(rutas.CASA), a, r))}
    pide = {r for r in resto if dentro(r).startswith(_DE_SU_TRABAJO)} | {r for r in faltan_ if dentro(r).startswith(_SUYO)}
    suyos = sum(1 for r, _t, _f in hay if not dentro(r).startswith(_SE_TIRA))      # (sin los 129.000 cuadros: con ellos, 900 análisis eran «poco»)
    if len(faltan_) > max(3, suyos // 5) or any(dentro(r).startswith("datos\\licencia") or dentro(r)[len("datos\\"):] in VITALES for r in faltan_):
        pide |= faltan_ | {r for r in resto if dentro(r)[len("datos\\"):] in VITALES}
    raiz = os.path.join(rutas.DATOS, "respaldos", "quedo en %s %s" % (os.path.splitdrive(os.path.abspath(de))[0].rstrip(":"), time.strftime("%Y-%m-%d")))
    quedan = {r: x for r, x in resto.items() if r in pide}
    for r, (tam, f) in resto.items():
        if r in pide:
            continue
        o, d = os.path.join(_largo(de), r), os.path.join(_largo(raiz), a, r)
        try:
            if not dentro(r).startswith(_SE_TIRA):
                d = _libre(d) if os.path.lexists(d) else d
                _copiar(o, d, tam, f)
                if not _iguales(o, d):
                    raise OSError
            os.chmod(o, stat.S_IWRITE)
            os.remove(o)
        except OSError:
            quedan[r] = (tam, f)
    _sin_vacias(de)
    return quedan


def recoger_cortadas(log=print):
    """(25-dic) Cancelar hacia D: y luego instalar en E: dejaba en D: todo lo ya copiado, y nadie lo decía. Se quita lo que es copia comprobada de algo de
    la casa; lo que no, se queda donde está y se le pregunta a la persona, una vez, si lo trae (quedo_atras, traer_atras)."""
    for otra, pasaron in dict(_apuntado().get("cortadas") or {}).items():
        camino = os.path.join(otra, EN_CAMINO)
        if not _esta_el_disco(otra):
            continue                                     # ese disco no está conectado: otro día
        poniendo = _a_medio_poner(otra)
        if (os.path.isdir(camino) or poniendo) and not es_enlace(camino) and not es_enlace(otra) and not _mismo_sitio(otra, rutas.CASA):
            quitados, estan, quedan, fallos = 0, _una_vez(_EnLaCasa), [], []
            esperan = [x[0] for x in _apuntado().get("quitar") or []]      # (de ahí salió lo de ahora: es «lo de antes», y se le pregunta)
            partes = [(os.path.join(raiz, a), a) for raiz in [camino, os.path.join(camino, APARTE)] + [otra, os.path.join(otra, SOBRA)] * poniendo for a in _partes_de(raiz)]
            # (un enlace lleva a otra carpeta, que también espera a que la persona diga que se quite)
            partes = [x for x in partes + _en_cerca(camino) if not es_enlace(x[0]) and not any(_dentro(x[0], y) for y in esperan)]
            for i, (de, a) in enumerate(partes):
                hay, paso = recorrer(de, (), fallos), _paso(a, pasaron)
                # (sus papeles se van los últimos —_sin_papeles—: son los que dicen que todo ahí son copias nuestras, y si se corta hay que poder seguir)
                resto = {r: x for r, x in _recoger(de, a, estan, _PAPELES if poniendo else ()).items() if not os.path.join(a, r).lower().startswith(_PAPELES)}
                if paso:
                    resto = _a_respaldos(de, a, resto, hay)
                quitados += sum(x[1] for x in hay) - sum(t for t, _f in resto.values())
                if resto:                                # (lo que esta mudanza no pasó pudo borrarse creyéndolo aquí: sin lista, vuelve todo)
                    lista = "mudanza_lista_%d_c%d.gz" % (time.time_ns() // 1_000_000, i) if paso else None
                    if lista:
                        _guardar_lista(lista, resto)
                    quedan.append([de, os.path.join(rutas.CASA, a), False, lista, sum(t for t, _f in resto.values()), "atras"])
            if not _esta_el_disco(otra):                 # se soltó mientras se miraba: otro día se mira entero (olvidarlo dejaba allí, sin preguntar, lo único que había)
                continue
            if quedan:
                _apuntar(quitar=[x for x in _apuntado().get("quitar") or [] if x[0] not in [y[0] for y in quedan]] + quedan)
            else:
                _vaciar(camino)
            log("Lo que quedó a medias en %s: %s GB quitados, comprobados con lo de aquí%s." % (
                otra, _gb(quitados), "; %s GB no están igual y siguen ahí" % _gb(sum(x[4] for x in quedan)) if quedan else ""))
            if fallos:                                   # una carpeta no se dejó leer: no se sabe qué hay, y se vuelve a mirar otro día
                log("En %s hay algo que no se deja leer: %s" % (otra, fallos[0]))
            else:
                _programa_abandonado(otra, log)
            espera = [x[0] for x in _apuntado().get("quitar") or [] if _de_atras(x) and os.path.isdir(x[0])] + list(_apuntado().get("restos") or {})
            if fallos or any(_dentro(x, otra) for x in espera):
                continue                                 # (hasta que conteste y no quede nada: si se corta en medio, al abrir se sabe qué terminar)
        _sin_papeles(otra)
        _apuntar(cortadas={k: v for k, v in (_apuntado().get("cortadas") or {}).items() if k != otra})


def _registrado():
    """La carpeta del programa que dice la ficha de Configuración > Aplicaciones, o None."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _FICHA) as k:
            return str(winreg.QueryValueEx(k, "InstallLocation")[0]).rstrip("\\/") or None
    except (ImportError, OSError):
        return None


def _programa_abandonado(otra, log=print, era_nuestra=False):
    """El programa de una carpeta donde se instaló y no llegó a registrarse ni a abrirse (1-2 GB): nadie lo usa y nadie lo quitaba. Se va cuando de lo que se pasó
    ahí ya no queda nada por preguntar. La música y las plantillas con dueño que tenga y aquí falten, antes, pasan aquí."""
    suyo, aqui = os.path.join(otra, "Programa"), os.path.join(rutas.CASA, "Programa")
    if not (era_nuestra or _a_medio_poner(otra)) or not _es_programa(suyo) or not _es_programa(aqui) or _mismo_sitio(suyo, aqui) or _nc(_registrado() or "") == _nc(suyo):
        return
    if any(_dentro(x[0], otra) for x in _apuntado().get("quitar") or []) or any(recorrer(os.path.join(otra, a), (), []) for a in _partes_de(otra) if a != "Datos"):
        return
    try:
        traer_recursos(suyo, aqui)
        aparte = suyo + VIEJO if not os.path.lexists(suyo + VIEJO) else _libre(suyo + VIEJO)
        _mover(suyo, aparte)
    except OSError:                                      # abierto, o sin sitio: otro día
        return
    _resto(aparte, _cual(aparte))
    if _borrar(aparte):
        _resto(aparte, None)
    try:
        os.remove(os.path.join(otra, rutas.MARCA_CASA))
    except OSError:
        pass
    log("El programa que quedó sin registrar en %s ya se quitó." % otra)


def _leer_diario(camino):
    """([[de dónde, en qué carpeta de cerca, a dónde de la casa, ¿enlace?]], cómo: {} mientras se saca, y al ponerlo {propia, relevo}) de un cambio de sitio
    en el mismo disco sin terminar."""
    try:
        with open(os.path.join(camino, "cerca.json"), encoding="utf-8") as f:
            d = json.load(f)
        return (d["pares"], d.get("poniendo") or {}) if isinstance(d, dict) else ([[x[0], x[1], None, True] for x in d], {})      # (la lista: hasta la 1.9.146)
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return [], {}


def _escribir_diario(camino, pares, poniendo=None):
    os.makedirs(os.path.join(camino, "cerca"), exist_ok=True)
    ruta = os.path.join(camino, "cerca.json")
    with open(ruta + A_MEDIAS, "w", encoding="utf-8") as f:
        json.dump({"pares": pares, "poniendo": poniendo}, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(ruta + A_MEDIAS, ruta)


def _deshacer(camino):
    """El cambio de sitio en el mismo disco no terminó (algo abierto, un corte). Si aún se estaban sacando, cada carpeta vuelve a donde estaba. Si ya se
    estaban poniendo en su casa, se termina de poner: con una carpeta a medio juntar, devolverla dejaba la mitad en cada sitio."""
    pares, poniendo = _leer_diario(camino)
    casa = os.path.dirname(camino)
    for de, en, a, enlace in (pares if poniendo else reversed(pares)):
        en = os.path.join(camino, "cerca", os.path.basename(en))         # donde está AHORA: el disco pudo cambiar de letra
        if poniendo:
            hacia, propia = os.path.join(casa, a), poniendo["propia"]
            relevo = _Relevo(camino, None, {}, []) if poniendo["relevo"] else None if propia else lambda _d: "al lado"      # (lo que nació ahí después del corte manda)
            for x in SUYOS if a == "Datos" else ():      # (los de esa casa ya llevan dentro los de la de antes; _es_apunte solo conoce los de esta)
                if os.path.isfile(os.path.join(en, x)) and os.path.isfile(os.path.join(hacia, x)):
                    os.remove(os.path.join(en, x))
            if os.path.isdir(en):
                _mover_datos(en, hacia, por=de, hacer=lambda x, y, propia=propia, relevo=relevo: _juntar(x, y, propia, relevo=relevo))
                if a == "Datos":
                    _poner_fuentes(de, hacia)
            if es_enlace(de):
                os.rmdir(de)
            elif os.path.isdir(de):                      # el programa de antes estrenó otra mientras: se juntan sin perder ninguna, y manda esa
                _juntar(de, hacia, relevo=lambda _d: "al lado")
            if enlace and not os.path.lexists(de) and os.path.isdir(os.path.dirname(de)) and enlazar(de, hacia) and _nc(casa) == _nc(rutas.CASA):
                d = _apuntado()
                _apuntar(por_enlazar=[x for x in d.get("por_enlazar") or [] if x[0] != de], enlaces=[x for x in d.get("enlaces") or [] if x[0] != de] + [[de, hacia]])
            continue
        if os.path.isdir(en) and not os.path.isdir(os.path.dirname(de)):
            raise NoCabe("La vez anterior se cortó a mitad y ese disco ahora tiene otra letra. Lo tuyo está entero en %s: no lo borres y "
                         "escríbenos." % os.path.dirname(en))
        if es_enlace(de) and not os.path.isdir(de):      # su enlace llevaba a .mudanza y eso ya está en la casa: _poner_enlaces lo pone bien
            os.rmdir(de)
        if os.path.isdir(en):
            if es_enlace(de):
                os.rmdir(de)
            _mover_datos(en, de, por=de, hacer=lambda x, y: _juntar(x, y, True))      # (si el programa de antes estrenó otra mientras, se juntan sin perder ninguna, y manda esa)
            _poner_fuentes(de, de)
    if pares:
        os.remove(os.path.join(camino, "cerca.json"))
        _sin_vacias(os.path.join(camino, "cerca"))


class _Pieza:
    """Una carpeta que pasa a la casa: de dónde, a dónde, si deja enlace y lo que lleva dentro."""

    def __init__(self, de, a, enlace, suya, avisar=None):
        self.de, self.a, self.enlace, self.suya = de, a, enlace, suya  # suya: su sitio de siempre, si ahí hay un enlace a `de`
        self.enlaces, self.carpetas = [], []
        self.archivos = [x for x in recorrer(de, _saltar(a), None, self.enlaces, self.carpetas, avisar) if not x[0].endswith(A_MEDIAS)]      # (un temporal nuestro)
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
    _enlaces_a_medias()
    _deshacer(camino)                                    # (lo primero: si no puede, para aquí sin haber cambiado ninguna ruta)
    for otra in _a_medias_en_otras(vieja):               # un cambio de sitio cortado en OTRA carpeta: cada cosa vuelve a donde estaba, y de ahí sale
        _deshacer(os.path.join(otra, EN_CAMINO))
    _soltar_enlaces(vieja)
    antes = rutas.casa_antes()
    if antes and _nc(antes) != _nc(vieja or "") and not os.path.isfile(os.path.join(antes, rutas.MARCA_CASA)):
        casa_movida(antes, lambda _t: None)              # el disco cambió de letra y se instala antes de abrirlo: abajo se apunta la casa de ahora
    if _apuntado():
        _escribir_apuntes(_con_esta_letra(_apuntado()))
    # suyo: lo que tiene pendiente la casa de ahora, o la carpeta sin registrar donde está de verdad lo de C: (se instaló en ella y se fue la luz)
    fuente = os.path.realpath(_origenes(vieja)[0][0])
    suyo, mio = _apuntado(fuente) if _nc(fuente) != _nc(os.path.realpath(rutas.DATOS)) else {}, _apuntado()
    viejos = [x for x in (mio.get("quitar") or []) + (mio.get("pasaron") or []) if _dentro(x[1], casa)]      # lo que le llegó alguna vez a esta casa
    if suyo or vieja and _nc(fuente) != _nc(os.path.realpath(rutas.DATOS)):
        # esta ya fue la casa (o se intentó) y se dejó: lo que tenga apuntado es de ENTONCES, y se lo llevó la otra. Hacerle caso borraba sin mirar carpetas que
        # hoy guardan otra cosa. De aquí solo vale lo de un intento cortado, y lo apartado que nadie llegó a mirar
        otros = {k: v for k, v in (mio.get("restos") or {}).items() if v and k not in (suyo.get("restos") or {})}
        # (si la de aquí se cortó en el último momento, lo que ya pasó sigue esperando en la otra: con sus enlaces ya cambiados, solo lo dice este apunte)
        mio = {"en_curso": mio.get("en_curso") or False, "restos": otros, "pasaron": viejos, "sin_estrenar": mio.get("sin_estrenar") or False,
               "cortadas": mio.get("cortadas") or {}, "papelera": mio.get("papelera") or [], "quitar": (mio.get("quitar") or []) if mio.get("en_curso") else []}
        _escribir_apuntes(mio)
    _terminar_cortes()
    # una casa con vida propia (de otra PC, de antes de formatear): si hay dos archivos con el mismo nombre, manda el suyo. Volver a
    # la que se dejó sin liberar NO es eso: lo que hay es la copia vieja de lo mismo, y manda lo de ahora
    sigue, dejada = mio.get("en_curso") or {}, [x[0] for x in suyo.get("quitar") or [] if _de_esta_casa(x[0])]
    piezas = []
    for de, a, enlace, suya in origenes(vieja):
        if _dentro(casa, de):                            # (el instalador ya no deja elegirla; aquí, por si acaso)
            raise NoCabe("Esa carpeta es donde ya está lo que tienes: elige otra. No se tocó nada.")
        van = sum(len(p.archivos) for p in piezas)
        piezas.append(_Pieza(de, a, enlace, suya, lambda n: est.progreso(1, "Mirando lo que ya tenías · %s archivos" % _miles(van + n))))
        if est.parar():
            raise NoCabe("Cancelado: no se tocó nada.")
    datos = _origenes(vieja)[0][0]                       # su disco no está, o se soltó mientras se miraba: «no había nada de antes» dejaba el programa vacío
    lleva = _adonde(datos) if es_enlace(datos) else None
    for x in [p.de for p in piezas] + [x for x in (vieja, lleva) if x]:
        if not os.path.isdir(x) and not (x == lleva and os.path.isdir(os.path.splitdrive(x)[0] + os.sep)):
            raise NoCabe("%s no está: ¿se desconectó ese disco? Ahí está lo que ya tenías, sin tocar. Conéctalo y vuelve a instalar." % (os.path.splitdrive(x)[0] or x))
    for p in piezas:
        if any(q is not p and q.a == p.a for q in piezas) and os.sep + EN_CAMINO + os.sep not in p.de:
            p.archivos = [x for x in p.archivos if not os.path.join(p.a, x[0]).lower().startswith(_PAPELES)]
            p.vistos = {r: (t, f) for r, t, f in p.archivos}
    # ya pasó todo una vez y la instalación no llegó a registrarse: se siguió trabajando con lo de antes, y manda lo de allí (nada se salta: se mira otra vez)
    misma = _misma_vida(piezas, viejos)
    repite = misma or mio.get("sin_estrenar") is True    # (sin estrenar: nadie ha trabajado aquí, todo son copias)
    propia = sigue["propia"] if sigue else not dejada and not repite and any(os.path.isfile(
        os.path.join(casa, "Datos", x)) for x in ("config.json", os.path.join("analisis", "estado_programa.json")))
    es_copia = bool(sigue or dejada or repite)           # lo que ya haya aquí es una copia anterior de lo mismo
    relevo = _Relevo(camino, fuente, suyo, viejos, bool(dejada) or misma) if es_copia and not propia else None
    # (de lo que se borró de su sitio, y aquí se había copiado ya, también se corrigen las rutas)
    ya_no = [(de, os.path.join(casa, a)) for de, a, _e in _origenes(vieja)] + ([] if vieja else [
        (os.path.join(rutas._escritorio(), os.path.basename(a)), os.path.join(casa, a)) for a in _partes_de(camino) if os.path.dirname(a)])
    if not piezas and not sigue:                         # (y si aquí quedó una mudanza a medias, puede ser lo único que hay)
        habia = bool(_partes_de(camino) or _partes_de(os.path.join(camino, APARTE)))
        if habia:
            _lo_de_otros_intentos(camino, set())
            corregir_rutas(rutas.DATOS, ya_no)
            _apuntar(quitar=_la_sobra(_apuntado().get("quitar") or []))
        _vaciar(camino)
        _juntar_cortadas(vieja, set(), suyo)
        rutas.apuntar_casa()
        return "lo que se había copiado la otra vez ya está en su sitio" if habia else "no había nada de antes"
    aqui = _disco(casa)
    lejos, cerca = [p for p in piezas if _disco(p.de) != aqui], [p for p in piezas if _disco(p.de) == aqui]
    _apuntar_cortada(vieja)                              # (también en el mismo disco: si se corta a mitad del cambio, el instalador propone esta y aquí se termina)
    if lejos:
        _copiar_lejos(est, lejos, casa, camino)
    est.progreso(93, "Todo copiado y comprobado: poniéndolo en su sitio" if lejos else "Poniéndolo en su sitio")
    d = _apuntado()
    if suyo:                                             # sigue valiendo (salvo lo que ahora es la casa), y manda sobre lo de aquí: es lo de ahora
        for k in ("quitar", "enlaces", "por_enlazar"):
            suyos = suyo.get(k) or []
            d[k] = [x for x in suyos + [x for x in d.get(k) or [] if _nc(x[0]) not in [_nc(y[0]) for y in suyos]]
                    if not _dentro(x[0], casa) or _dentro(x[0], os.path.join(casa, SOBRA))]
        d["restos"] = dict(d.get("restos") or {}, **(suyo.get("restos") or {}))
        d["cortadas"] = dict(suyo.get("cortadas") or {}, **(d.get("cortadas") or {}))
        d["programa"] = suyo.get("programa") or d.get("programa") or ""
        d = _con_esta_letra(d)                           # (lo que iba a la de antes va ahora a esta, tenga o no algo que pasar de ahí)
    d.pop("cuando", None)
    # lo que pasa, con lo de un intento cortado: esas carpetas ya no están en su sitio de antes, y sus rutas y enlaces faltan
    cambios = [(p.de, p.en_casa) for p in piezas]        # (y lo guardado con la ruta de su enlace)
    cambios += [(p.suya, p.en_casa) for p in piezas if _nc(p.suya) != _nc(p.de)]
    cambios += [(de, a) for de, a in sigue.get("cambios") or [] if _nc(de) not in {_nc(x[0]) for x in cambios}]
    antes_cerca = [[x[0], _al_dia(x[1], cambios)] for x in d.get("por_enlazar") or [] if x[0] not in [p.de for p in piezas]]
    _apuntar(**dict(d, en_curso={"propia": bool(propia), "cambios": cambios},
                    por_enlazar=antes_cerca + [[p.de, p.en_casa] for p in cerca if p.enlace]))
    if cerca:
        _mover_cerca(cerca, casa, camino, propia, bool(lejos), sigue, relevo)
    if dejada:
        _apartar_sobra(vieja, fuente, suyo.get("quitar") or [], piezas)
    for p in lejos:
        for r in p.carpetas:
            os.makedirs(os.path.join(_largo(camino), p.a, r), exist_ok=True)        # (también las vacías)
        if os.path.isdir(os.path.join(camino, p.a)):
            _juntar(os.path.join(camino, p.a), p.en_casa, propia, relevo=relevo, es_copia=es_copia)
        for r in p.enlaces:                              # algo que la persona llevó a otro disco con un enlace (la IA): igual en la casa
            aqui_, lleva = os.path.join(p.en_casa, r), _adonde(os.path.join(_largo(p.de), r))
            if not os.path.lexists(aqui_):
                enlazar(aqui_, _al_dia(lleva, cambios))
        if p.a == "Datos":
            _poner_fuentes(p.de, p.en_casa)
    ahora = {p.a for p in piezas}                        # (lo que un corte dejó a medio poner y ya no está en su sitio de antes, también pasa)
    if _partes_de(camino) or _partes_de(os.path.join(camino, APARTE)):
        _lo_de_otros_intentos(camino, ahora)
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
    quitar = _la_sobra(quitar)
    enlaces = [[x[0], _al_dia(x[1], cambios)] for x in d.get("enlaces") or []]
    _apuntar(quitar=quitar, enlaces=enlaces, restos={k: _al_dia(v, cambios) if v else "" for k, v in (d.get("restos") or {}).items()})
    _terminar_cortes()                                   # (pone los enlaces de lo del mismo disco)
    _reapuntar(enlaces)
    for p in piezas:                                     # su enlace de siempre lleva ya a la casa. (Aunque la otra siga ahí esperando «Liberar»: quien abría el
        if p.enlace and _nc(p.suya) != _nc(p.de) and es_enlace(p.suya):      # evento desde el Escritorio trabajaba en la copia vieja, y lo que hacía quedaba al lado)
            if _reenlazar(p.suya, p.en_casa):
                _apuntar(enlaces=[x for x in _apuntado().get("enlaces") or [] if x[0] != p.suya] + [[p.suya, p.en_casa]])
    if not any(_dentro(x, camino) for x in _apuntado().get("restos") or {}):
        if _partes_de(camino) or _partes_de(os.path.join(camino, APARTE)):      # (esperaba a que se resolviera algo que no se dejó mover)
            _lo_de_otros_intentos(camino, ahora)
            corregir_rutas(rutas.DATOS, por_corregir)
            _apuntar(quitar=_la_sobra(_apuntado().get("quitar") or []))
        _vaciar(camino)
    _juntar_cortadas(vieja, {_parte(x[1]) for x in cambios}, suyo)
    rutas.apuntar_casa()
    _apuntar(en_curso=False, pasaron=[], sin_estrenar="propia" if propia else True)      # (hasta que se abra el programa en ella: terminar_pendiente)
    b, n = sum(t for p in piezas for t, _f in p.vistos.values()), sum(len(p.vistos) for p in piezas)
    try:
        with open(os.path.join(rutas.DATOS, LLEGO), "w", encoding="ascii") as f:
            f.write(str(b))
    except OSError:
        pass
    return "%s GB y %d archivos de antes ya están en %s · %d archivos con las rutas al día%s" % (
        _gb(b), n, casa, n_r, " · lo de antes sigue en %s y el programa pregunta si lo borra" % ", ".join(
            sorted({os.path.splitdrive(p.de)[0] or p.de for p in lejos})) if lejos else "")


def _es_datos(a):
    return (a + os.sep).startswith("Datos" + os.sep)


def _adonde(enlace):
    return os.readlink(enlace).replace("\\\\?\\", "")


def _soltar_enlaces(vieja):
    """Los enlaces que dejamos dentro de esta carpeta cuando lo de verdad se fue a otra (era la casa y se liberó; o se empezó aquí, se cortó, y se empezó en
    otra): lo de verdad vuelve ahora a ese sitio. Con ellos puestos parecía que ya estaba en la casa y no venía nada, o quedaba al lado como «(de antes)».
    Uno que puso la persona, a una carpeta suya, se queda."""
    nuestros, eventos = {_nc(x[0]) for x in _apuntado(os.path.join(vieja, "Datos")).get("enlaces") or []} if vieja else set(), os.path.join(rutas.CASA, "EVENTOS TERMINADOS")
    sitios = [os.path.join(rutas.CASA, x) for x in ("Datos", "Proxies", COPIADO, "EVENTOS TERMINADOS")]
    if os.path.isdir(eventos) and not es_enlace(eventos):
        sitios += [os.path.join(eventos, x) for x in os.listdir(eventos)]
    for q in sitios:
        if not es_enlace(q):
            continue
        lleva, a = _adonde(q), os.path.relpath(q, rutas.CASA)
        de_casa = os.path.normcase(lleva).endswith(os.path.normcase(os.path.join(os.sep, rutas.NOMBRE_APP, a)))      # (…\TrailerAutomatico\Datos: esa misma, de otra)
        if _nc(q) not in nuestros and not de_casa:
            continue
        for suya, _a, _enlace in _origenes(vieja):       # el de siempre (C:) pasa por aquí: directo a donde está de verdad
            if es_enlace(suya) and _dentro(_adonde(suya), q) and os.path.isdir(suya) and not _reenlazar(suya, os.path.realpath(suya)):
                raise NoCabe("Algo tiene abierta la carpeta «%s». Ciérralo y pulsa REINTENTAR: no se tocó nada." % suya)
        os.rmdir(q)
        if a == "Datos":
            os.makedirs(os.path.join(q, "temporal"), exist_ok=True)      # (aquí escribe el avance que lee el instalador: con el enlace se iba, y lo creía colgado)


def _apartar_sobra(vieja, fuente, quitar, piezas):
    """Volver a una casa que se dejó sin liberar: lo que quedó aquí con el nombre de entonces y en la otra ya no está así (al armar, las
    tomas se renombran; un evento, se borró) no se mezcla con lo de ahora: a <casa>/Lo de antes, y se pregunta como lo demás (_la_sobra)."""
    ahora = {_nc(os.path.join(p.en_casa, r)) for p in piezas for r in p.vistos}      # (por su sitio en la casa: los eventos vienen juntos o de uno en uno)
    vivas = tuple(_nc(x) + os.sep for x in _ya_en_casa(vieja))
    for x in quitar:
        # (lo de un intento cortado, en .mudanza, no: ahí está ya lo recién copiado, y se iba a «Lo de antes» en vez de a su sitio)
        if not _de_esta_casa(x[0]) or len(x) < 4 or not x[3]:
            continue
        a = os.path.join(rutas.CASA, SOBRA, os.path.relpath(x[0], rutas.CASA))
        for r, (t, f) in (_leer_lista(os.path.join(fuente, x[3])) or {}).items():
            o, d = os.path.join(_largo(x[0]), r), os.path.join(_largo(a), r)
            n = _nc(os.path.join(x[0], r))
            if n in ahora or n.startswith(vivas) or not _igual(o, t, f):
                continue
            try:
                os.makedirs(os.path.dirname(d), exist_ok=True)
                _mover(o, _libre(d) if os.path.lexists(d) else d)
                os.removedirs(os.path.dirname(o))        # (las carpetas que se quedan vacías)
            except OSError:
                continue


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
        return [(raiz, {os.path.normcase(r): (t, f) for r, t, f in recorrer(raiz, (), [])}) for raiz in (os.path.join(_largo(x), p.a) for x in (camino, casa)) if os.path.isdir(raiz)]

    def llego(p, hay, r, t, f, que=""):                  # ya copiado, o ya en su sitio de un intento anterior
        mira(que)
        for raiz, dentro in hay:
            esta, x = dentro.get(os.path.normcase(r)), os.path.join(raiz, r)
            if esta and (esta[0] == t and abs(esta[1] - f) < 2.5 or _igual(x, t, f)):
                duda = not que and (dudoso and os.stat(x).st_birthtime > dudoso or esta[0] == t and abs(esta[1] - f) > 0.02)      # (dos versiones en 2 s)
                return not duda or _iguales(os.path.join(_largo(p.de), r), x)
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
            nuevos = [x for x in recorrer(p.de, _saltar(p.a)) if p.vistos.get(x[0]) != (x[1], x[2]) and not x[0].endswith(A_MEDIAS)]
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
        otras = tuple(os.path.normcase(q.a[len(p.a) + 1:]) + os.sep for q in lejos if q.a != p.a and _dentro(q.a, p.a))      # (Datos\licencia va aparte)
        suyos = {os.path.normcase(r) for q in lejos if q.a == p.a for r in q.vistos}      # (la misma carpeta, repartida en dos sitios por un corte)
        for r, _t, _f in recorrer(raiz, (), []) if os.path.isdir(raiz) else ():
            n = os.path.normcase(r)                      # (solo cambió en mayúsculas: es el mismo. Antes, atascaba la mudanza para siempre)
            if n in suyos or n.startswith(otras):
                continue
            if n.endswith(A_MEDIAS) and n[:-len(A_MEDIAS)] in suyos:      # se cortó copiándolo, y ya está entero
                os.chmod(os.path.join(raiz, r), stat.S_IWRITE)
                os.remove(os.path.join(raiz, r))
            else:                                        # de otro intento, y en su sitio ya no está: puede ser lo único que queda
                _aparte(camino, p.a, r)


def _mover_cerca(cerca, casa, camino, propia, hay_copias, sigue, relevo=None):
    """Mismo disco: cada carpeta de antes cambia de sitio ENTERA (al instante) o no se mueve ninguna. Con un archivo abierto dentro
    (un video en DaVinci) Windows no deja, y todo vuelve a donde estaba."""
    pares = [(p.de, os.path.join(camino, "cerca", str(i))) for i, p in enumerate(cerca)]
    diario = [[de, en, p.a, bool(p.enlace)] for (de, en), p in zip(pares, cerca)]
    _escribir_diario(camino, diario)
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
    _escribir_diario(camino, diario, {"propia": bool(propia), "relevo": bool(relevo)})      # (desde aquí, un corte se termina hacia adelante: _deshacer)
    for (de, en), p in zip(pares, cerca):
        for x in _saltar(p.a):                           # lo que no viaja se aparta (al instante) y se borra al final, con .mudanza
            if os.path.isdir(os.path.join(en, x)):
                _mover(os.path.join(en, x), _libre(os.path.join(camino, x)))
        tercos = []
        _juntar(en, p.en_casa, propia, relevo=relevo, tercos=tercos)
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
                _reenlazar(de, hacia)
        except OSError:
            continue


def _poner_enlaces():
    """Los apuntados en por_enlazar cuya carpeta ya no está en su sitio de antes. (Si tampoco está la de arriba, no se crea: esa letra puede ser de otro disco.)"""
    d = _apuntado()
    if d.get("por_enlazar"):
        puestos = [x for x in d["por_enlazar"] if not os.path.lexists(x[0]) and os.path.isdir(x[1])
                   and os.path.isdir(os.path.dirname(x[0])) and enlazar(x[0], x[1])]
        _apuntar(por_enlazar=[], enlaces=[x for x in d.get("enlaces") or [] if x[0] not in [y[0] for y in puestos]] + puestos)


def _terminar_cortes():
    """Lo que un corte dejó a medias: enlaces sin poner, lo que iba a la Papelera y carpetas apartadas (solo las nuestras) sin mirar o sin borrar."""
    _poner_enlaces()
    for a in list(_apuntado().get("papelera") or []):
        if os.path.isdir(a):
            _mandar(a)
        elif _esta_el_disco(a):
            _apuntar(papelera=[x for x in _apuntado().get("papelera") or [] if x != a])
    for x, hacia in dict(_apuntado().get("restos") or {}).items():
        try:
            if not os.path.isdir(x):
                if os.path.isdir(os.path.dirname(x)):    # (si no está ni su carpeta, es un disco sin conectar: otro día)
                    _resto(x, None)
                continue
            if hacia and not hacia.startswith("#"):
                # (la suya: con la de otra carpeta que va al mismo sitio, lo único que hay podía darse por llegado)
                q = next((q for q in _apuntado().get("quitar") or [] if len(q) > 3 and q[1] == hacia and _nc(x).startswith(_nc(q[0])) and x.endswith(VIEJO)), [x, hacia, False, None])
                _rescatar(x, hacia, _leer_lista(q[3]) if q[3] else None, _apuntado().get("traer", True), _nunca_llego(q), _de_atras(q))
                hacia = _cual(x)
                _resto(x, hacia)
            if (not hacia or hacia == _cual(x)) and _borrar(x):      # ("": lo apuntó una versión anterior)
                _resto(x, None)
        except OSError:
            continue


# ---------------------------------------------------------------- lo de antes, cuando la persona dice que sí
def pendiente():
    """(bytes, [carpetas]) de lo de antes que sigue en otro disco, ya copiado y comprobado. (0, []) si no hay nada que liberar."""
    if not rutas.CASA:
        return 0, []
    hay = [x for x in _apuntado().get("quitar") or [] if not _ya_dijo(x) and os.path.isdir(x[0]) and not es_enlace(x[0]) and not _mismo_sitio(x[0], x[1])]
    return sum(x[4] if len(x) > 4 else 0 for x in hay), [x[0] for x in hay]


def _libres():
    """Los bytes que se pueden llenar en el disco de la casa."""
    return shutil.disk_usage(rutas.CASA).free - MARGEN_GB * 1e9


_PREGUNTADO = {}                                         # {carpeta: {relativa: (tamaño, fecha)}}: por lo que se preguntó (quedo_atras). «Quitarlo» no toca nada más


def quedo_atras():
    """Al abrir, una sola vez: lo que quedó en una carpeta que se dejó a medias y no está en la casa (se borró de su sitio creyéndolo ya pasado, o es otra versión
    de un video o de un proyecto). (cuántos archivos, bytes, «D:», [cuáles]), o None. Contesta traer_atras."""
    def suyas():
        return [x for x in _apuntado().get("quitar") or [] if _de_atras(x) and os.path.isdir(x[0]) and not es_enlace(x[0])] if rutas.CASA else []
    _PREGUNTADO.clear()
    por = suyas()
    if any(_ya_dijo(x) for x in por) and sum(x[4] for x in por if _ya_dijo(x)) < _libres():      # (si ya no cabe, se le vuelve a preguntar, y se le dice)
        traer_atras(True, lambda _t: None, _ya_dijo)
        por = [x for x in suyas() if not _ya_dijo(x)]
    estan, b, cuales = _una_vez(_EnLaCasa), 0, []
    for x in por:
        for r, t, f in recorrer(x[0], (), []):
            o, d = os.path.join(_largo(x[0]), r), os.path.join(_largo(x[1]), r)
            if _en_la_casa(x[1], r).startswith(SE_REHACE + _PAPELES + PASAJERO) or r.endswith(A_MEDIAS) and _es_trozo(o, d[:-len(A_MEDIAS)]):
                continue
            try:
                if os.path.isfile(d) and _iguales(o, d) or estan().sigue(o, t, f) is True:
                    continue
            except OSError:
                pass                                     # (no se deja leer: se pregunta igual)
            _PREGUNTADO.setdefault(x[0], {})[r] = (t, f)
            b += t
            cuales.append(_como_se_llama(x[1], r))
    if por and not cuales:                               # nada que preguntarle: temporales nuestros, miniaturas
        traer_atras(True, lambda _t: None)
    return (len(cuales), b, " y ".join(sorted({os.path.splitdrive(x[0])[0] or x[0] for x in por if x[0] in _PREGUNTADO})), cuales) if cuales else None


def _raiz_de(de):
    """La carpeta donde está eso: la de la casa (aunque esté en su .mudanza o en «Lo de antes») o, de las de siempre, la de arriba."""
    if os.sep + EN_CAMINO + os.sep in de:
        return de.partition(os.sep + EN_CAMINO + os.sep)[0]
    p = _parte(de)
    return re.sub(r"[\\/]" + re.escape(SOBRA) + "$", "", de[:-len(p) - 1] if p else os.path.dirname(de))


_QUITADO = []                                            # lo que fue a la Papelera, o no pudo, para el registro (liberar)


def _mandar(a):
    """Esa carpeta («Quitado…»), a la Papelera de su disco. Si no tiene, o no cabe, se queda ahí, a la vista: no se borra nunca."""
    import papelera
    hay = recorrer(a, (), [])
    fue = papelera.admite(a, sum(x[1] for x in hay), max([len(x[0]) for x in hay] or [0])) and papelera.enviar(a)
    _apuntar(papelera=[x for x in _apuntado().get("papelera") or [] if x != a])
    return fue


def _a_la_papelera(raiz, hacia, quita, junto):
    """(25-dic, la regla de la persona: un archivo suyo no se borra nunca, ni aunque diga que sí) Lo que dijo que se quitara —quita: [(relativa, tamaño, fecha)]
    de `raiz`— se junta en una carpeta con su nombre, al lado, y va a la Papelera: allí se ve qué es, y se restaura de una vez. ¿Fue?"""
    a = os.path.join(junto, "Quitado %s - %s" % (time.strftime("%Y-%m-%d"), os.path.basename(hacia).rstrip(". ") or "carpeta"))      # («… Ana J.»: con el punto, el Explorador no la encuentra)
    a = _libre(a) if os.path.lexists(a) else a
    _apuntar(papelera=(_apuntado().get("papelera") or []) + [a])      # (antes de mover nada: si se corta, al abrir se sabe a dónde iba)
    for r, _t, _f in quita:
        d = os.path.join(_largo(a), r)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        _mover(os.path.join(_largo(raiz), r), d)
    fue = _mandar(a)
    _QUITADO.append("A la Papelera: %s" % a if fue else "No podía ir a la Papelera de su disco y se queda ahí, a la vista: %s" % a)
    return fue


def traer_atras(traer=True, log=print, cuales=_de_atras):
    """Lo que contestó. True: pasa a la casa lo que quedó en esas carpetas. False: aquello por lo que se le preguntó, y nada más, va a la Papelera de su disco; la
    pregunta puede pasar horas en la pantalla, y lo que mientras tanto llegó allí, o cambió, pasa a la casa. Devuelve [lo que sigue ahí porque algo lo tiene
    abierto]. NoCabe: no se toca nada, y se vuelve a preguntar otro día. SinPapelera: se queda allí, y no se vuelve a preguntar."""
    import papelera
    pesa = sum(t for v in _PREGUNTADO.values() for t, _f in v.values())
    if traer and pesa > _libres():
        raise NoCabe("No cabe: hacen falta %s GB en %s" % (_gb(pesa + MARGEN_GB * 1e9), os.path.splitdrive(rutas.CASA)[0] or rutas.CASA))
    suyas = [x for x in _apuntado().get("quitar") or [] if cuales(x)]
    otras, sin = sorted({_raiz_de(x[0]) for x in suyas}), {}
    sin_abrir = {x for x in otras if _a_medio_poner(x)}  # (se mira antes: quien lo dice es su mudanza.json, y se va con sus datos)
    if traer:                                            # (se apunta ya: si algo está abierto, otro día se sigue sin volver a preguntar)
        _apuntar(quitar=[(list(x) + [0])[:5] + ["traer"] if cuales(x) else x for x in _apuntado().get("quitar") or []])
    for otra in otras if not traer else ():
        disco = os.path.splitdrive(otra)[0] or otra
        dichas = [(x, [(r, t, f) for r, t, f in recorrer(x[0], (), []) if _PREGUNTADO.get(x[0], {}).get(r) == (t, f)]) for x in suyas if _raiz_de(x[0]) == otra]
        dichas = [(x, ys) for x, ys in dichas if ys]
        larga = max([len(os.path.basename(x[1])) + len(r) + 30 for x, ys in dichas for r, _t, _f in ys] or [0])
        if dichas and not papelera.admite(otra, sum(t for _x, ys in dichas for _r, t, _f in ys), larga):
            sin[otra] = "No cabe en la Papelera: lo dejo en %s" % disco if papelera.admite(otra) else "En %s no hay Papelera: lo dejo donde está" % disco
            _apuntar(quitar=[x for x in _apuntado().get("quitar") or [] if not (_de_atras(x) and _raiz_de(x[0]) == otra)],
                     cortadas={k: v for k, v in (_apuntado().get("cortadas") or {}).items() if _nc(k) != _nc(otra)})
            continue
        for x, ys in dichas:
            try:
                if not _a_la_papelera(x[0], x[1], ys, otra):
                    sin[otra] = "No pude mandarlo a la Papelera: lo dejo en %s" % disco
            except OSError:                              # algo lo tiene abierto: lo que falte, otro día
                continue
    _b, siguen = liberar(log, solo=cuales)
    for otra in otras:
        if otra in sin:
            log("%s: %s" % (sin[otra], otra))
            continue
        _vaciar(os.path.join(otra, EN_CAMINO))           # (con todo ya puesto, su diario tampoco sirve)
        if otra in sin_abrir:
            _programa_abandonado(otra, log, True)
        _sin_papeles(otra)
    if sin:
        raise SinPapelera(" · ".join(sin.values()))
    return siguen


def sin_pasar():
    """¿Hay entre lo pendiente algo que aún no está en su sitio de la casa? (lo que quedó a medias en otra carpeta, «Lo de antes»): entonces no es verdad que
    «todo está ya» en ella; liberar lo pasa primero."""
    return any(_nunca_llego(x) or len(x) < 4 or not x[3] for x in _apuntado().get("quitar") or [] if not _ya_dijo(x) and os.path.isdir(x[0]) and not es_enlace(x[0]))


def _mas_nuevo(x):
    """Para liberar de lo más nuevo a lo más viejo: de un video que está en dos sitios de antes, y ya no en la casa, vuelve la última versión. Lo que quedó a
    medias por ahí y «Lo de antes», al final."""
    cuando = re.match(r"mudanza_lista_(\d+)_\d", x[3] if len(x) > 3 and x[3] else "")
    return _nunca_llego(x) or not cuando, -int(cuando.group(1)) if cuando else 0


def liberar(log=print, avance=lambda _hechas, _de: None, traer=True, solo=lambda x: not _ya_dijo(x)):
    """Quita lo de antes. SOLO cuando la persona contesta que sí en la ventana. traer: lo que ella ya borró en la casa (faltan), ¿vuelve?
    Si no, a la Papelera. solo: cuáles de lo apuntado (traer_atras). Devuelve (bytes liberados, [lo que sigue ahí porque otro programa lo tiene abierto])."""
    hechos, quedan = 0, []
    _terminar_cortes()
    _apuntar(traer=bool(traer))                          # (si se corta a la mitad, _terminar_cortes sigue con la misma respuesta)
    todas = sorted(_apuntado().get("quitar") or [], key=_mas_nuevo)
    demas = [x for x in todas if not solo(x)]
    todas = [x for x in todas if x not in demas]
    for i, x in enumerate(todas):
        de, hacia, enlace, lista, b = (list(x) + [None, 0])[:5]
        avance(i, len(todas))
        if not os.path.isdir(os.path.dirname(de)):
            quedan.append(x)                             # el disco no está conectado: otro día
            continue
        if not os.path.isdir(de) or es_enlace(de) or _mismo_sitio(de, hacia):
            continue                                     # ya no está, o es lo que se usa ahora: eso no se quita nunca
        os.makedirs(hacia, exist_ok=True)                # (vacía o borrada en la casa —«Borrar caché»— no es «abierto»: _rescatar mira archivo por archivo)
        if _quitar(de, hacia, enlace, _leer_lista(lista) if lista else None, _nunca_llego(x), _de_atras(x)):
            hechos += b or 0
            log("Lo de la instalación anterior ya se quitó de %s." % de)
            if lista:
                try:
                    os.remove(os.path.join(rutas.DATOS, lista))
                except OSError:
                    pass
        else:
            quedan.append(x)
        _apuntar(quitar=quedan + todas[i + 1:] + demas)
    _apuntar(quitar=quedan + demas, traer=True)
    for x in os.listdir(rutas.DATOS) if not quedan + demas else ():
        if x.startswith("mudanza_lista_"):               # (sin nada pendiente, ninguna sirve)
            try:
                os.remove(os.path.join(rutas.DATOS, x))
            except OSError:
                pass
    while _QUITADO:
        log(_QUITADO.pop(0))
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


def _nunca_llego(x):
    """¿Eso de «quitar» es de lo que se quedó a medias en otra carpeta (_c), o de «Lo de antes» (_s)? No llegó a esta casa: que falte en ella no quiere decir
    que el programa lo quitara, ni que sea más viejo, que ya no valga."""
    p = _parte(x[0])
    return p != "" and os.path.basename(x[0][:-len(p) - 1]) in (EN_CAMINO, APARTE, SOBRA) or bool(re.search(r"_[cs]\d+\.gz$", x[3] if len(x) > 3 and x[3] else ""))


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


def _como_se_llama(hacia, r):
    """Cómo se le dice a la persona: «EVENTO…\\V.mp4»; una copia que se cortó, sin su original (es lo único que hay, y puede no estar entero), «V.mp4 (a medias)»."""
    return os.path.join(os.path.basename(hacia), r[:-len(A_MEDIAS)] + " (a medias)" if r.endswith(A_MEDIAS) else r)


def faltan():
    """(cuántos, bytes, [cuáles]) de los eventos y las grabaciones que llegaron a la casa y ya no están en ella con ningún nombre: los
    borró la persona. Antes de liberar se le pregunta si se quitan también de donde estaban (liberar(traer=False)) o vuelven."""
    estan, b, cuales = None, 0, []
    for x in _apuntado().get("quitar") or []:
        de, hacia, _enlace, lista = (list(x) + [None])[:4]
        lista = _leer_lista(lista) if lista else None
        if not lista or _ya_dijo(x) or not os.path.isdir(de) or es_enlace(de):
            continue
        del_programa = _en_la_casa(hacia, "").startswith(DEL_PROGRAMA) and not _nunca_llego(x)      # (de ahí, solo lo suyo)
        fuera = [(r, t, f) for r, t, f in recorrer(de, (), []) if tuple(lista.get(r) or ()) == (t, f)
                 and (not del_programa or _en_la_casa(hacia, r).startswith(_SUYO))
                 and not os.path.lexists(os.path.join(_largo(hacia), r)) and not _en_la_casa(hacia, r).startswith(SE_REHACE + _PAPELES + PASAJERO)]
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
                    cuales.append(_como_se_llama(hacia, r))
    return len(cuales), b, cuales


def _rescatar(aparte, hacia, lista, traer=True, nunca=False, atras=False):
    """Lo de `aparte` que no se vio llegar tal cual a la casa (nuevo, o cambiado después), o que ya no está en ella, pasa ahora, sin
    pisar nada. Lo que llegó y ya no está: si es del programa, lo quitó él y no vuelve; si es de la persona, lo que ella diga (traer):
    que no vuelva es a la Papelera, nunca borrado. nunca: _nunca_llego. atras: de una carpeta que se dejó a medias (_de_atras); de ahí pasa todo lo que no esté
    igual en la casa: que lo de la casa sea más nuevo no lo hace la misma cosa."""
    nunca, quita = nunca or atras, []

    def se_rehace(r):                                    # (sus .drp de respaldo no se rehacen: si nunca llegaron, pasan)
        x = _en_la_casa(hacia, r)
        return x.startswith(SE_REHACE) and not (atras and x.startswith("datos\\respaldos\\"))
    enlaces, estan = [], None
    todos = recorrer(aparte, _saltar(os.path.basename(hacia)), None, enlaces)
    red, ajustes = False, set()
    if nunca and any(not os.path.lexists(os.path.join(_largo(hacia), r)) and not _en_la_casa(hacia, r).startswith(SE_REHACE + _PAPELES) for r, _t, _f in todos):
        ajustes = {"datos\\" + x for x in VITALES}       # borró sus datos creyéndolos pasados y el programa estrenó otros: los ajustes de la casa pueden ser los de fábrica
    if lista is not None and not nunca and _es_datos(_parte(hacia)):
        # lo que llegó y ya no está en Datos lo quitó el programa… si es poco. Si falta mucho, o un ajuste, algo fue mal: vuelve (24 KB o 100 GB, da igual)
        suyos = [r for r, t, f in todos if tuple(lista.get(r) or ()) == (t, f) and not _en_la_casa(hacia, r).startswith(SE_REHACE + _PAPELES + _SUYO)]
        idos = [r for r in suyos if not os.path.lexists(os.path.join(_largo(hacia), r))]
        red = len(idos) > max(10, len(suyos) // 5) or any(r.lower() in VITALES or "licencia" in r.lower() for r in idos)

    def sigue(r, t, f):                                  # (esos ajustes se guardan al lado de los de ahora, como «(de antes)»)
        o, d = os.path.join(_largo(aparte), r), os.path.join(_largo(hacia), r)
        if atras or nunca and not _en_la_casa(hacia, r).startswith(DEL_PROGRAMA):
            return _misma_toma(o, d)                     # algo de la persona que no llegó: uno más nuevo con su nombre puede ser otro (vuelto de otra carpeta). Por dentro
        return _sigue_bien(o, d, t, f) and not (_en_la_casa(hacia, r) in ajustes and abs(os.stat(d).st_mtime - f) > 2.5)

    def igual(x):                                        # casi todo es esto: llegó y sigue bien. De a varios: de uno en uno, 129.000 eran 10 minutos
        r, t, f = x
        d = os.path.join(_largo(hacia), r)
        return lista is not None and tuple(lista.get(r) or ()) == (t, f) and os.path.isfile(d) and (
            se_rehace(r) or sigue(r, t, f))
    chicos = [x for x in todos if x[1] < 64 << 20]
    with ThreadPoolExecutor(8) as ex:
        ya = {x[0] for x, si in zip(chicos, ex.map(igual, chicos)) if si}
    for r, t, f in todos:
        o, d = os.path.join(_largo(aparte), r), os.path.join(_largo(hacia), r)
        if r in ya or r.endswith(A_MEDIAS) and any(_es_trozo(o, x[:-len(A_MEDIAS)]) for x in (o, d)):      # (un temporal nuestro, y el entero está)
            continue
        if _es_apunte(d) and os.path.lexists(d):
            continue
        llego = lista is not None and tuple(lista.get(r) or ()) == (t, f)
        rehace = se_rehace(r)
        if not os.path.lexists(d):
            if atras and _en_la_casa(hacia, r).startswith(PASAJERO):
                continue
            if llego:
                suyo = _en_la_casa(hacia, r).startswith(_SUYO)
                if rehace or _en_la_casa(hacia, r).startswith(PASAJERO) or _en_la_casa(hacia, r).startswith(DEL_PROGRAMA) and not suyo and not nunca and not red:
                    continue
                estan = _EnLaCasa() if estan is None else estan
                esta = estan.sigue(o, t, f)              # con otro nombre (al armar, las tomas se renombran)
                if esta or esta is False and not traer and (suyo or not red):      # (de lo dudoso no se le preguntó —faltan—: vuelve)
                    if not esta:
                        quita.append((r, t, f))
                    continue
            _copiar(o, d, t, f)
        elif llego and (rehace or sigue(r, t, f)):
            continue
        elif llego and not atras and os.path.isfile(d) and abs(os.stat(d).st_mtime - f) < 2.5:
            buena = _libre(d)                            # estropeado (un corte de luz lo dejó vacío o lleno de ceros): manda el original. Primero él, entero y
            _copiar(o, buena, t, f)                      # al lado: si no se deja leer (un sector malo), lo de la casa se queda como estaba
            _mover(d, _libre(d))
            _mover(buena, d)
        elif not (os.path.isfile(d) and _identico(o, d, False)):
            _copiar(o, _libre(d), t, f)
    for r in enlaces:
        d = os.path.join(hacia, r)
        if not os.path.lexists(_largo(d)):
            enlazar(d, _adonde(os.path.join(_largo(aparte), r)))
    if not os.path.isdir(hacia):                         # la casa se desconectó a mitad: lo que «ya no estaba» en ella no lo borró nadie. No se quita nada
        raise OSError("«%s» no está: ¿se desconectó ese disco?" % hacia)
    if quita:
        _a_la_papelera(aparte, hacia, quita, _raiz_de(aparte))


def _quitar(de, hacia, enlace, lista=None, nunca=False, atras=False):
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
            _rescatar(aparte, hacia, lista, _apuntado().get("traer", True), nunca, atras)
        except OSError:
            if es_enlace(de):
                os.rmdir(de)
            _mover(aparte, de)
            _apuntar(enlaces=[x for x in _apuntado().get("enlaces") or [] if x[0] != de])
            raise
    except OSError:
        if not os.path.isdir(aparte) and os.path.isdir(os.path.dirname(aparte)):      # no llegó a apartarse, o ya volvió a su sitio
            _resto(aparte, None)
            _apuntar(por_enlazar=otros)
        return False                                     # (si sigue apartada, o su disco se desconectó, no se olvida: _terminar_cortes la termina otro día)
    _resto(aparte, _cual(aparte))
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
    _resto(aparte, _cual(viejo))
    try:
        traer_recursos(viejo, nuevo)                     # (otra vez: lo que haya puesto en «Tu música» desde la mudanza)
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


def limpiar_apartados(programa=None):
    """Al actualizar, un .exe o una .dll en uso no se dejan pisar: el instalador los aparta como «x.viejo» y los apunta. Al abrir el programa, los que ya nadie
    usa se van. (Si falta el que ocupó su sitio, el apartado es lo único que hay y se queda.) Y si se cortó antes de devolver «Tu música», que vive dentro del
    programa, de la carpeta de la versión anterior, se copia ahora. Devuelve cuántos quedan."""
    programa = programa or os.path.dirname(sys.executable)
    try:
        for d in sorted(x for x in os.listdir(programa) if x.startswith("_anterior")):
            traer_recursos(os.path.join(programa, d), programa)
    except OSError:                                      # (sin sitio, o no se deja leer: sigue en _anterior, y el instalador no la borra sin devolverla)
        pass
    lista, quedan = os.path.join(programa, APARTADOS), []
    try:
        with open(lista, encoding="utf-8-sig") as f:
            suyos = [x.strip() for x in f if x.strip()]
    except (OSError, UnicodeDecodeError):
        return 0
    for r in suyos:
        p = os.path.join(programa, r)
        if not re.search(r"\.viejo\d*$", r) or not _dentro(p, programa) or not os.path.isfile(p):
            continue
        try:
            if not os.path.isfile(re.sub(r"\.viejo\d*$", "", p)):
                raise OSError
            os.chmod(p, stat.S_IWRITE)
            os.remove(p)
        except OSError:
            quedan.append(r)
    try:
        if quedan:
            with open(lista, "w", encoding="utf-8") as f:
                f.write("\n".join(quedan) + "\n")
        else:
            os.remove(lista)
    except OSError:
        pass
    return len(quedan)


def terminar_pendiente(log=print):
    """Al abrir el programa (en un hilo): lo que un corte dejó a medias, el programa de antes, si seguía abierto, y las copias que quedaron en otra
    carpeta que se canceló. Los datos de antes NO se quitan aquí: eso se le pregunta a la persona (pendiente, liberar)."""
    if rutas.CONGELADO and rutas.ES_WIN:                 # (en Mac no hay instalador que aparte nada)
        limpiar_apartados()
    if not rutas.CASA:
        return 0
    _estrenada()                                         # (lo primero: desde ya, esta carpeta es la de verdad)
    _enlaces_a_medias()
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

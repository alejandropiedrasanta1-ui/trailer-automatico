# -*- coding: utf-8 -*-
"""
datos_armado.py - (22-dic, la persona: «mejorar las animaciones de los análisis y armando y de ia y oído y de todos los
pasos que sean animaciones más impactantes y con datos reales») Lo REAL de las escenas de la página de trabajo que van de
Armar al final (interfaz/qml/Armado*.qml): el juez, DaVinci preparándose, la línea, la revisión, el render, el master y el
final.

`Datos(ventana, entregar)` (el contrato de trailer_xv._escenas y barra_qml.Buzon):
  empezar(op)    un trabajo nuevo: todo a cero
  linea(s, ev)   cada línea del armado, en el hilo de la VENTANA: aquí solo se lee el texto
  terminar()     acabó, falló o se canceló (la página del final sigue a la vista: no se borra nada)

Lo del disco (el plan de la línea, la onda de la canción, el cuadro de cada toma en su segundo, los cuadros del video
terminado) va en UN hilo propio, por debajo de lo normal y de uno en uno: primero lo que se está viendo. Nada se inventa:
lo que no llega no se manda y la escena no lo dibuja. A la página le llegan solo las claves que cambian:

  fase      «juez» · «prepara» · «linea»: qué enseña Armar
  juez      {l, i, de, planos, malos, cambiados, motivos: [[motivo, cuántos]], nota}
  cuadros   [{id, a, t, n, v, q, u}] los últimos cuadros que miró el juez (n = nota 1-10, v = por qué no, q = lo que ve, u = su imagen)
  cambios   [{id, l, s, c, v, a, t, ua, b, tb, ub}] lo que cambió (sale a@t, entra b@tb; ua/ub = sus imágenes)
  prepara   {carpetas: [{n, k, u: [imagen]}], abre, oye, van, claves}
  oyendo    {id, a, n: cuál va, u: su imagen, onda: [0-1], voz: [0/1]} la toma que se escucha ahora, con el sonido que midió el
            análisis (un valor cada medio segundo) y dónde el oído oyó hablar
  frases    [{id, a, x, u}] lo que alguien dice en una toma (la IA de DaVinci o Whisper), con su imagen
  lineas    {etiqueta: {nombre, vertical, dur, clips, caps, golpes, compases, bpm, cancion, alGolpe, onda, encima}}
              clips: [{p: pista, a, b: segundos, n: archivo, c: capítulo, v: en vivo, l: lento, f: foto, g: corte al golpe}]
              i = la intro ya hecha; vista: [[desde, hasta, clip]] lo que de verdad se ve (la pista de más arriba)
              encima (al quedar lista): {sfx: [{a, b, k}], trans: [[segundo, motivo]], voces: [{a, b}]}
  fotos     {etiqueta: [imagen de cada clip en su segundo]}
  actual    la etiqueta de la línea que DaVinci llena; puestos = cuántos clips lleva
  hechos    [{id, x, a}] lo que se va poniendo encima, con su nombre (y su segundo, si lo dice)
  revisar   {videos: [{e: etiqueta, x: nombre, s: espera|mira|bien|sin, huecos, malos, avisos: [{s, x, a, k}]}], bien}
  vistos    {etiqueta: {plano: [bien, imagen]}} los cuadros que DaVinci entregó en la revisión
  render    {e: etiqueta, p: 0-1, hechos: [etiqueta]}
  master    [{id, e, f, x, antes, ahora, a: [...], b: [...]}] el volumen de cada video (LUFS por momento)
  pruebas   {archivo: {imagen, mal, audio, nota, ia, porMirar, editable}} lo que pasó cada video terminado
  final     [{e, x, f: archivo, ancho, alto, vertical, cuadros: [imagen], limpio: ninguno lleva letras, golpe}]
  rotulo    {u, w, h, b} el nombre del evento, dibujado en letra de invitación
  con       {m2825: bool, …} las mejoras de las escenas de hoy (23-dic) que están encendidas
  adelanto  true desde que el juez empieza antes de armar (el paso todavía dice «IA y oído»): la página enseña al juez
  juez      además: total, fuera = TODO lo mirado en este armado; videos [nombre] que revisa; piensa = hace el plan (no mira nada ahora)
  haciendo  {x: lo que hace DaVinci ahora mismo} ({} = nada que decir)
  guion     {l, vertical, dur, caps: [{t, n, seg, v, u: [imagen]}]} cómo se cuenta el video, mientras su línea no está puesta
(24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Lo que solo servía para escribirse en la página —el peso, los
picos, lo que lleva cada cosa, los totales, el porqué de cada cuenta— ya no se manda ni se lee.
"""
import array
import bisect
import hashlib
import itertools
import json
import math
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import zlib

import registro
import rutas

BASE = None                   # (herramientas/ver_escena.py) la carpeta del análisis grabado; None = la de siempre
LADO = 640                    # el lado de los cuadros (el mismo de las miniaturas de la página: se comparten)
LADO_FINAL = 960              # los del video terminado, en grande
CUADROS_FINAL = 9             # cuántos cuadros del video terminado se enseñan en el estreno
GOLPE_S = 0.07                # un corte a menos de esto de un golpe de la canción cae EN el golpe
ONDA_PX = (2400, 160)
# (22-dic, MEDIDO) este hilo, dibujando la onda de golpe, dejaba a la ventana sin Python hasta 12 ms seguidos: un cuadro de
# 36 ms justo al entrar la línea. Los trabajos largos se hacen a trocitos y entre uno y otro se cede este rato
CEDE_S = 0.0005
# (23-dic) las escenas de hoy: van por aquí y no por barra_qml.PULIDO_QML, que se lee una sola vez
NOTA_MALA = 4                 # vision_ia.JUEZ_NOTA_MALA (no se importa: aquí manda la ventana y ese módulo pesa)
MEJORAS = (2825, 2826, 2827, 2828, 2829, 3309)
LARGO_S = 240.0               # desde aquí un video es «largo»: su onda se dibuja también de cerca

# lo que cada archivo de sonido es, dicho corto (por su carpeta o su nombre)
SONIDOS = (("whoosh|woosh|zoom", "whoosh"), ("riser", "riser"), ("golpe|slam|hit|impact|boom", "golpe"), ("cheer|v[ií]tor", "vítores"),
           ("applause|aplauso|bravo", "aplausos"), ("chispa|brillo|sparkle", "brillo"), ("campana|bell", "campanas"),
           ("grito|scream", "ambiente"))
MOMENTOS = {"entrada": "la entrada", "beso": "el beso", "primer_baile": "el primer baile", "baile": "el baile", "votos": "los votos",
            "anillos": "los anillos", "brindis": "el brindis", "vals": "el vals", "ramo": "el ramo", "pastel": "el pastel",
            "salida": "la salida"}

# el archivo dice (CEREMONIA) y la carpeta de DaVinci, la línea del día y la lista, IGLESIA: en la página, un solo nombre
COMO_CARPETA = {"CEREMONIA": "IGLESIA", "PREPARATIVOS": "MAQUILLAJE"}

_JSON = re.compile(r"^(juez cuadro|juez cambia|cuadro revisado) \| (\{.*\})$")
_JUEZ_CUADROS = re.compile(r"^el juez de cuadros: (\d+) cuadros mirados(?: en (\d+) s)?(?: y (\d+) que ya)?")
_JUEZ_VIO = re.compile(r"^(.+?): el juez \(.*?\) vio (\d+) planos malos de (\d+) \((.*?)\): (.+)$")
_NOTA = re.compile(r"^Nota del plan (.+?): (\d+)/100")
_POOL = re.compile(r"^Media pool: (\d+) archivos en carpetas (.+?)(?: con colores.*)?$")
_ESCUCHA = re.compile(r"^Escuchando (\d+) videos con la IA de DaVinci")
_ESCUCHADOS = re.compile(r"^(\d+)/(\d+) escuchados")
_FRASE = re.compile(r"(VOTOS|DECLARACION|AMOR|XV|BRINDIS|PASTOR|DISCURSO) (\d+) s «([^»]*)»?")
_OYE = re.compile(r"^escucha (\d+)/(\d+) \| (.+)$")
_CLAVES = re.compile(r"^(\d+) frases clave marcadas")

_PLAN = re.compile(r"^plan de (.+?) \| (.+)$")
_RITMO = re.compile(r"^ritmo (.+?) \| (\{.*\})$")
_CAPITULOS = re.compile(r"^capitulos (.+?) \| (\[.*\])$")
_CAPITULO = re.compile(r"^capitulo (\d+) \| (\d+)/(\d+)$")
_INTRO = re.compile(r"^(?:plantilla: i|I)ntro «(.+?)»: clip de (\d+) cuadros hecho con las fotos del evento en (\d+) s")
_SONORO = re.compile(r"^(?:plantilla: d|D)iseño sonoro:? \(?((?:\d+ [^,.)]+(?:, )?)+)\)?\.$")
# lo demás que DaVinci pone encima: (cómo lo dice el armado, cómo se cuenta en una línea)
_PONE = ((re.compile(r"^Final: fundido a negro del ([\d.]+) al"), "El final se funde a negro"),
         (re.compile(r"^plantilla: el último plano se funde a negro"), "El final se funde a negro"),
         (re.compile(r"^plantilla: (\d+) planos? en blanco y negro"), "{0} planos en blanco y negro"),
         (re.compile(r"^plantilla: (\d+) captions"), "{0} textos"),
         (re.compile(r"^9:16: \d+ tomas horizontales en \d+ s: (\d+) corridos a lo importante"), "{0} tomas encuadradas a lo importante"),
         (re.compile(r"^Overlays del pack: (\d+) quemados de película"), "{0} quemados de película"),
         (re.compile(r"^Efectos del pack: (\d+) luces al empezar"), "{0} luces al empezar capítulos"))
_EMOCION = re.compile(r"(\w+) (\d+) s \((\w+)\)")
_LISTA = re.compile(r"^(.+ - .+?) lista: (\d+) (?:clips|planos)")
_REVISA = re.compile(r"^== Revisión antes del render: (\d+) líneas? ==")
_REV_BIEN = re.compile(r"^Antes del render: «(.+?)» bien")
_REV_HUECOS = re.compile(r"^Antes del render: «(.+?)»: (\d+) huecos? sin imagen tapados?")
_REV_MAL = re.compile(r"^REVISAR \(ANTES DEL RENDER\) «(.+?)»: (\d+) planos?:")
_REV_SIN = re.compile(r"^Aviso: no pude revisar «(.+?)» antes del render")
_REV_FIN = re.compile(r"^Revisión antes del render en (\d+) s: (.+?)\.?$")
_RENDER = re.compile(r"^(\d+) s  (.+? (?:Rendering|Complete|Ready for background render|Failed|Cancelled)(?: \d+%)?.*)$")
_RENDER_UNO = re.compile(r"^(.+?) (Rendering|Complete|Ready for background render|Failed|Cancelled) ?(\d+)?%?$")
_COMPLETO = re.compile(r"^(.+?): Complete\s+(.+?\.\w{3,4}) \((\d+) MB\)")
_VOLUMEN = re.compile(r"^volumen (.+?) \| (\{.*\})$")
_MASTER = re.compile(r"^Audio masterizado: (.+?)\s+\(antes (-?[\d.]+) LUFS / (-?[\d.]+) dBTP -> ahora (-?[\d.]+) LUFS / (-?[\d.]+) dBTP")
_IMAGEN = re.compile(r"^Imagen (.+?): sin cuadros negros ni congelados")
_AUDIO = re.compile(r"^Audio de (.+?): sin clics")
_CALIDAD = re.compile(r"^Calidad de (.+?): (\d+)/100 \((\d+) cuadros mirados")
_IA_FINAL = re.compile(r"^Revisi[oó]n con IA de (.+?): (.+?) \((\d+) cuadros?\)")
_OK = re.compile(r"^OK\s+(.+\.\w{3,4})$")
_JUEZ_REVISO = re.compile(r"^El juez revisó antes de armar (\d+) cuadros nuevos en (\d+) s")
_VOCES = re.compile(r"^Voces: Whisper escucha (\d+) tomas")
_ARROBA = re.compile(r"^@(juez videos|fase .*?|texto .+?) \| (.*)$")
_SIGUE = re.compile(r"^(.+?): sigue (.+?) \((\d+):(\d\d)\)")
_HECHO_EN = re.compile(r"^(.+?): (.+) en \d+:\d\d\.$")
_AVISO_PLANO = re.compile(r"^(?:(\d+):)?(\d+):(\d\d) (?:se ve mal: )?([^(]+?)(?: \(.*?(\w*)\)+)?$")
_EDITABLE = re.compile(r"^Plantilla de (.+?): .+\.drp\b.* en \d+ s")
_REV_IA = re.compile(r"^REVISAR \(IA\) (.+?\.\w{3,4}): (.+)$")
_IMAGEN_MAL = re.compile(r"^Imagen (.+?\.\w{3,4}): (.+?)\. Quedan marcadores")


def _mejora(n):
    try:
        import mejoras
        return bool(mejoras.activa(n))
    except Exception:
        return False


def _avisos(texto):
    """«12:09 se ve mal: algo delante (043), 13:07 …» -> [[segundo, motivo, toma]]."""
    out = []
    for x in re.split(r", (?=\d+:\d\d)", re.split(r"\. ", texto.strip())[0].rstrip(".")):
        m = _AVISO_PLANO.match(x.strip())
        if m:
            h, a, b, que, toma = m.groups()
            out.append([int(h or 0) * 3600 + int(a) * 60 + int(b), que.strip(), toma or ""])
    return out


_con = rutas.mejora


def _json(texto):
    try:
        return json.loads(texto)
    except ValueError:
        return None


def momento_de(nombre):
    """«… (CEREMONIA) - …» -> CEREMONIA; «…(FIESTA).jpg» -> FIESTA (los dos paréntesis de los nombres del programa)."""
    for m in re.findall(r"\(([A-ZÁÉÍÓÚÑ ]+)\)", str(nombre or "")):
        if m not in ("TOMA PRINCIPAL", "TOMA DE APOYO"):
            return m
    return ""




def _plural(texto):
    """«2 golpe suave» -> «2 golpes suaves»."""
    m = re.match(r"^(\d+) (.+)$", texto.strip())
    if not m or int(m.group(1)) == 1:
        return texto.strip()
    return m.group(1) + " " + " ".join(p + "s" if p[-1] in "aeior" and p != "whoosh" else p for p in m.group(2).split())


def que_sonido(ruta):
    """(clase, nombre corto) de un archivo de sonido."""
    n = str(ruta or "")
    for patron, clase in SONIDOS:
        if re.search(patron, "/".join(n.replace("\\", "/").split("/")[-2:]), re.I):
            return clase
    return ""


def _cancion(nombre):
    """El nombre de la canción; el que llega cortado a 44 letras («… Bailar Editcion 202»), hasta su última palabra entera."""
    n = str(nombre or "").strip()
    return n[:n.rindex(" ")].rstrip(" -,") if len(n) >= 44 and " " in n else n


def es_musica(ruta):
    """¿Es la canción (y no un efecto, la voz de una toma ni el sonido de la intro)?"""
    r = str(ruta or "").replace("\\", "/").lower()
    return "/musica" in r and "/sfx/" not in r and "/recursos/audio/" not in r


def _texto(v):
    """El dato en JSON (con algo que JSON no sabe decir, tal cual: la página acepta los dos)."""
    try:
        return json.dumps(v, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return v


class Datos:
    def __init__(self, ventana, entregar):
        self.v, self.entregar = ventana, entregar
        self._cola, self._n = queue.PriorityQueue(), itertools.count()
        self._hilo, self._haciendo = None, False
        self._k4 = None                                  # se sabe al llegar la primera línea
        self._serie = 0               # sube con cada trabajo: lo que quedaba en la cola del de antes se tira
        self._candado = threading.Lock()
        self._fallos = set()
        self._cero()

    def _cero(self):
        self.juez = {}
        self.cuadros, self.cambios, self.frases = [], [], []
        self.prepara, self.oyendo = {}, {}
        self.lineas, self.fotos = {}, {}
        self.actual, self.puestos = "", 0
        self.n_caps = []
        self._llena, self._cuenta = "", 0     # la línea que DaVinci llena y cuántos lleva (el plan se lee en el hilo: llega después)
        self.capitulos = {}           # nombre de la línea -> su lista
        self.ritmos = {}              # etiqueta -> lo que dijo «ritmo»
        self._ritmo_de = {}           # sus canciones -> ese ritmo (el vertical lleva la misma música y no lo repite)
        self.hechos = []
        self.revisar = {}
        self.vistos = {}
        self.render, self._propio = {}, None  # (_propio: lo último que dijo el motor propio, armando sin DaVinci)
        self.master, self.pruebas, self.final = [], {}, []
        self._id = 0
        self._ult_cambio = set()
        self._con_letras = {}         # etiqueta -> [[desde, hasta]] donde el video ya lleva letras (la intro, sus títulos)
        self._franjas = {}            # (mejora 2853) etiqueta -> {clip: [zoom, pan, tilt, ancho, alto]} de un 9:16
        self._rutas_antes = {}        # etiqueta -> [(ruta, tipo, segundo)] de los clips cuya imagen ya se tiene
        self.editado = False
        self._entregado = 0.0
        self._sin_mandar = set()      # las hojas (etiquetas) con imágenes nuevas que aún no salieron hacia la página
        self._es_toma = {}            # archivo -> si está en material.json
        self.con = {"m%d" % n: _mejora(n) for n in MEJORAS}
        self.adelanto = False
        self._total, self._fuera = 0, 0      # todo lo que miró el juez en este armado
        self._visto_juez = 0          # …contado aquí: lo que dice el registro cada 20 s puede ir por delante
        self._de = ""                 # «VERTICAL »: el ritmo y la cuenta del vertical llegan como los de «1min»
        self.al_ritmo = {}            # etiqueta -> los cortes que caen al ritmo, los que cuenta el armado
        self.haciendo, self.guion, self._que, self._con_rotulo = {}, {}, "", False
        self._letreros = {}           # {etiqueta: [los textos que DaVinci ya puso en ese video, dibujados]}
        self._pedidas = set()         # {(etiqueta, plano)} las imágenes que se adelantaron en la fila
        self._con_novios = {}         # etiqueta -> las imágenes de esa línea de las que ya se preguntó dónde están los novios

    # ---------------------------------------------------------------- el contrato
    def empezar(self, op):
        self._serie += 1
        self._cero()
        # en «Renderizar lo editado» la línea la cambió la persona a mano: lo que se armó antes ya no vale para dibujarla
        self.editado = getattr(self.v, "_funcion_trabajo", None) is not None
        self.entregar({"_nuevo": self._serie}, parte=True)        # la página suelta lo del trabajo de antes
        self._manda(con=self.con)

    def terminar(self):
        pass

    def ocupado(self):
        """(ver_escena.py) ¿Al hilo del disco le queda algo por hacer?"""
        return self._haciendo or not self._cola.empty()

    def linea(self, s, ev):
        if not s:
            return
        c = s[0]
        # lo de cada segundo, primero (el render, los capítulos que se llenan, los cuadros del juez)
        if " cortes al ritmo" in s:
            return self._cortes(s)
        if c.isdigit() and not s.startswith("9:16: "):          # (23-dic) «9:16: 28 tomas…: 26 corridos» no es una cuenta
            return self._con_numero(s)
        if c == "c" and s.startswith("capitulo"):
            return self._capitulos(s)
        if c in "jc" and self._con_json(s):
            return
        if c == "@":
            return self._arroba(s)
        if self.con["m2826"] and (": sigue " in s or self.haciendo and _HECHO_EN.match(s)):
            return self._sigue(s)
        for clave, f in self.POR_TEXTO:
            if s.startswith(clave):
                return f(self, s)
        if " lista: " in s:
            return self._lista(s)
        if ": Complete " in s:
            return self._completo(s)
        if ": el juez (" in s:
            return self._juez_vio(s)
        if " s «" in s:
            return self._frase(s)

    # ---------------------------------------------------------------- lo que se manda a la página
    def _manda(self, **k):
        """Cada dato va como texto y la página lo convierte UNA vez (Trabajo.qml, `_juntar`). (22-dic, MEDIDO) un dict de
        Python se vuelve a envolver en cada entrega: la línea entera parecía nueva y se rehacían sus 225 tomas dos veces por
        segundo (20-25 ms cada vez). «lineas/<etiqueta>» y «fotos/<etiqueta>» cambian solo esa línea; las demás siguen igual."""
        self.entregar({c: _texto(v) for c, v in k.items()}, parte=True)

    def _siguiente(self):
        self._id += 1
        return self._id

    def _url(self, ruta):
        try:
            return self.v._url_de_ruta(ruta) if ruta else ""
        except Exception:
            return ""

    def _url_nueva(self, ruta):
        """La de un JPG que se reescribe con el mismo nombre en cada armado: con su hora detrás, la página no enseña el viejo."""
        try:
            return "%s?%d" % (self._url(ruta), os.path.getmtime(ruta) * 1000) if ruta else ""
        except OSError:
            return ""

    def _nombre(self, linea):
        try:
            return self.v._nombre_version(linea)
        except Exception:
            return str(linea).split(" - ")[-1]

    def _corto(self, linea):
        """«Trailer Plantilla 4 Horizontal» -> «Plantilla 4»: en una escena cabe el nombre, no el del archivo."""
        return re.sub(r"^(?:tr[aá]iler|video) | horizontal$", "", self._nombre(linea), flags=re.I).strip()

    def _dicho(self, etq):
        """«30min» -> «30 min»; «VERTICAL 1min» -> «1 min vertical»: la etiqueta de una línea, dicha en una frase."""
        m = re.match(r"^(VERTICAL )?(\d+)min$", str(etq or ""))
        return m.group(2) + " min" + (" vertical" if m.group(1) else "") if m else self._corto(etq or "")

    def _ruta(self, archivo):
        """(ruta, tipo) del archivo por su nombre, o (None, "")."""
        par = (getattr(self.v, "_rutas_mat", {}) or {}).get(archivo)
        return (par[0], par[1]) if par else (None, "")

    # ---------------------------------------------------------------- el hilo del disco
    def _pide(self, prioridad, f, *a):
        self._cola.put((prioridad, next(self._n), self._serie, f, a))
        with self._candado:
            if self._hilo is None or not self._hilo.is_alive():
                self._hilo = threading.Thread(target=self._corre, name="datos del armado", daemon=True)
                self._hilo.start()

    def _corre(self):
        try:
            import rendimiento
            rendimiento.bajar_hilo()
        except Exception:
            pass
        while True:
            try:
                _p, _n, serie, f, a = self._cola.get(timeout=90)
            except queue.Empty:
                with self._candado:
                    if self._cola.empty():
                        self._hilo = None
                        return
                continue
            if serie != self._serie:
                continue
            self._haciendo = True
            try:
                f(serie, *a)
            except Exception as ex:
                clave = (getattr(f, "__name__", "?"), type(ex).__name__)
                if clave not in self._fallos:
                    self._fallos.add(clave)
                    registro.info("Escenas del armado: %s falló (%s: %s)" % (clave[0], clave[1], str(ex)[:160]))
            finally:
                self._haciendo = False

    def _cuadro(self, ruta, tipo, seg, lado=LADO):
        """«file:///…» del cuadro de esa toma en ese segundo (de las miniaturas; se hace si falta), o ""."""
        if not ruta or not os.path.isfile(ruta):
            return ""
        import miniaturas
        t = None if tipo == "foto" or seg is None else round(float(seg), 1)
        jpg = miniaturas.hacer(ruta, tipo or "video", t, lado)
        if not jpg and tipo != "foto" and t:
            jpg = self._cuadro_exacto(ruta, t, lado)
        return self._url(jpg)

    @staticmethod
    def _cuadro_exacto(ruta, t, lado):
        """miniaturas.hacer solo mira cuadros clave: en un clip con uno solo (la intro ya hecha) o pasado el último no
        encuentra ninguno. Aquí se lee el cuadro de ese segundo tal cual (y queda guardado como los demás), o None."""
        import miniaturas
        giro = miniaturas._girar(ruta) if hasattr(miniaturas, "_girar") else 0      # (mejora 2853) derecha, como en el video
        nombre = miniaturas._clave(ruta, "exacto %.1f%s" % (t, " g%d" % giro if giro else ""), lado)
        if not nombre:
            return None
        destino = os.path.join(miniaturas.carpeta(), nombre)
        if os.path.isfile(destino):
            return destino
        os.makedirs(miniaturas.carpeta(), exist_ok=True)     # (23-dic, VISTO: tras «Borrar caché» no está y el final salía sin cuadros)
        tmp = destino + ".tmp.jpg"
        r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-ss",
                            "%.2f" % t, "-i", ruta, "-frames:v", "1", "-vf", "scale=%d:-2" % lado + (miniaturas.GIRO_FF[giro] if giro else ""), "-q:v", "4", tmp],
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=rutas.SIN_VENTANA)
        if r.returncode or not os.path.isfile(tmp) or os.path.getsize(tmp) < 500:
            return None
        os.replace(tmp, destino)
        return destino

    # ---------------------------------------------------------------- EL JUEZ
    def _con_json(self, s):
        m = _JSON.match(s)
        if not m:
            return False
        d = _json(m.group(2))
        if d:
            {"juez cuadro": self._juez_cuadro, "juez cambia": self._juez_cambia, "cuadro revisado": self._revisado}[m.group(1)](d)
        return True

    def _juez_cuadro(self, d):
        a, t = str(d.get("a") or ""), float(d.get("t") or 0.0)
        if self.juez.get("planos") or self.juez.get("mirados") or self.juez.get("nota"):
            self.juez = {}                               # otra línea: lo de la de antes ya se enseñó
        if self.con["m2825"]:
            self._cuenta_juez([d.get("n") or 0] + [x[2] for x in d.get("o") or [] if len(x) >= 4])
        c = {"id": self._siguiente(), "a": a, "t": t, "n": int(d.get("n") or 0), "v": str(d.get("v") or ""),
             "q": str(d.get("q") or ""), "u": self._url_nueva(d.get("j"))}
        self.cuadros = (self.cuadros + [c])[-18:]
        if d.get("de"):
            self.juez = dict(self.juez, i=int(d.get("i") or 0), de=int(d["de"]))
        self.juez.pop("piensa", None)
        self._manda(fase="juez", juez=dict(self.juez, **self._marcador()), cuadros=list(self.cuadros))
        if not c["u"]:
            self._pide(1, self._cuadro_juez, c["id"], a, t)

    # (23-dic, mejora 2825; VISTO en la boda 62: el juez miró 4.788 cuadros en 68 minutos y la página no decía cuántos, ni
    # cuántos dejaba fuera) la cuenta es de TODOS: los del segundo que no se enseñan vienen en «o»
    def _cuenta_juez(self, notas):
        self._visto_juez += len(notas)
        self._total = max(self._total, self._visto_juez)
        self._fuera += sum(int(n) <= NOTA_MALA for n in notas)

    def _juez_lleva(self, s):
        """(23-dic; VISTO: arriba «831 cuadros» y aquí «875») la misma cuenta en toda la página (progreso.juez_n)."""
        n = re.match(r"el juez lleva (\d+) cuadros", s)
        if n and self.con["m2825"] and int(n.group(1)) > self._total:
            self._total = int(n.group(1))
            self._manda(juez=dict(self.juez, **self._marcador()))

    def _repasa(self, _s):
        """Al armar cada video, la IA grande mira otra vez lo que quedó en duda (VISTO en la boda 62: minuto y medio con «El juez
        terminó» en grande y «El juez repasa lo que quedó en duda» arriba)."""
        if self.con["m2825"] and self.juez.get("planos"):
            self.juez = dict(self.juez, repasa=1)
            self._manda(juez=dict(self.juez))

    def _marcador(self):
        return {"total": self._total, "fuera": self._fuera} if self.con["m2825"] and (self._total or self.juez.get("videos")) else {}

    def _juez_antes(self, _s):
        """«El juez mira las tomas elegidas mientras DaVinci abre…»: desde aquí y hasta que DaVinci se conecta."""
        if self.con["m2825"]:
            self.adelanto = True
            self.juez = {"piensa": 1}
            self._manda(adelanto=True, fase="juez", juez=dict(self.juez))

    def _juez_reviso(self, s):
        if self.con["m2825"] and _JUEZ_REVISO.match(s):
            self.juez = {k: v for k, v in self.juez.items() if k not in ("videos", "piensa")}
            self._manda(juez=dict(self.juez, **self._marcador()))

    def _voces(self, s):
        m = _VOCES.match(s)
        if not self.con["m2825"]:
            return
        if m:                                            # Whisper escucha antes que el juez mire: es lo que pasa ahora
            self.prepara = dict(self.prepara, oye=int(m.group(1)), van=0)
            import mejoras                               # (y en «Analizar» lo enseña «Lo que dicen»: 2822, AnalisisVoz.qml)
            self.adelanto = not mejoras.activa(2822)
            return self._manda(adelanto=self.adelanto, fase="prepara", prepara=dict(self.prepara))
        if " tomas escuchadas en " in s:                 # …y al acabar, el juez hace el plan
            self.prepara = dict(self.prepara, van=self.prepara.get("oye") or 0)
            self.juez, self.adelanto = dict(self.juez, piensa=1), True
            self._manda(adelanto=True, fase="juez", prepara=dict(self.prepara), juez=dict(self.juez, **self._marcador()))

    def _arroba(self, s):
        m = _ARROBA.match(s)
        if not m:
            return
        if m.group(1).startswith("texto "):              # (31-dic, 3309) un texto recién puesto, y su segundo
            d = _json(m.group(2))
            if d and d.get("t") and self.con["m3309"]:
                self._pide(1, self._hace_letrero, rutas.etiqueta_de(m.group(1)[6:]), str(d["t"]), float(d.get("s") or 0))
            return
        if m.group(1).startswith("fase "):               # lo que DaVinci empieza a hacer con ese video
            if self.con["m2826"]:
                self._hace_ahora(m.group(2))
            return
        d = _json(m.group(2))
        if d and self.con["m2825"]:
            self.juez = {"videos": [str(x) for x in d.get("todos") or []], "piensa": 1}
            self._manda(fase="juez", juez=dict(self.juez, **self._marcador()))

    # (23-dic, mejora 2826; VISTO en la boda 62, de 11:45:45 a 11:50:52: DaVinci encuadraba a quien habla y la página
    # enseñaba «Cada toma a su carpeta», quieta, cinco minutos)
    def _hace_ahora(self, que):
        import progreso
        self._que = str(que or "").strip()                # como lo dice el armado: con eso se sabe cuándo acaba
        que = progreso.fase_clara(self._que)              # (y como se lee: lo mismo que la línea de arriba)
        hace = {"x": que[:1].upper() + que[1:]} if que else {}
        if hace != self.haciendo:
            self.haciendo = hace
            self._manda(haciendo=hace)
            if re.search("encuadr", hace.get("x") or "", re.I):
                self._novios()
            if not self._con_rotulo:                     # (31-dic, mejora 3308) el nombre, dibujado antes de que le toque a «los títulos»
                self._pide_rotulo()

    def _novios(self):
        """(25-dic) Isla cierra el cuadro sobre los novios («encuadrando a quien habla…»): dónde están, en unas tomas repartidas por la línea que se
        arma (datos_analisis: se le pregunta al proceso del armado, que es quien tiene el detector de caras)."""
        fs = [u for u in self.fotos.get(self.actual) or [] if u]
        van = fs[len(fs) // 16::max(1, len(fs) // 8)][:8]
        if len(van) > 3 and van != self._con_novios.get(self.actual):
            self._con_novios[self.actual] = van
            for nombre, datos in getattr(self.v, "_esc_datos", None) or []:
                if nombre == "datos_analisis" and hasattr(datos, "novios"):
                    datos.novios(van)

    def _sigue(self, s):
        m = _SIGUE.match(s)
        if m:
            self._hace_ahora(m.group(2))
        else:                                            # acabó ESO (si ya empezó otra cosa, se queda la nueva)
            m = _HECHO_EN.match(s)
            if m and m.group(2).lower() == self._que.lower():
                self._hace_ahora("")

    def _guion(self, linea, caps):
        """Los capítulos del video que se arma, con sus tomas de verdad, mientras su línea no está puesta."""
        self.guion = {"l": linea, "vertical": self._es_vertical({}, linea), "dur": round(sum(float(c.get("seg") or 0) for c in caps), 1),
                      "caps": [{"t": str(c.get("t") or ""), "n": int(c.get("n") or 0), "seg": round(float(c.get("seg") or 0), 1),
                                "v": bool(c.get("vivo")), "u": []} for c in caps[:40]]}
        self._manda(guion=self.guion)
        ya, tomas = set(), []                              # (23-dic; VISTO: «El resumen» y «Los preparativos», con la misma foto)
        for c in caps[:16]:
            xs = [str(x) for x in (c.get("tomas") or c.get("fotos") or [])]
            xs = ([x for x in xs if x not in ya] + [x for x in xs if x in ya])[:5]
            ya.update(xs[:1])
            tomas.append(xs)
        self._pide(2, self._fotos_guion, linea, tomas)

    def _fotos_guion(self, serie, linea, tomas):
        for i, suyas in enumerate(tomas):
            u = [x for x in (self._cuadro(*self._ruta(a), None) for a in suyas) if x]
            if serie != self._serie or self.guion.get("l") != linea:
                return
            if u:
                caps = [dict(c, u=u) if k == i else c for k, c in enumerate(self.guion["caps"])]
                self.guion = dict(self.guion, caps=caps)
                self._manda(guion=self.guion)

    def _cuadro_juez(self, serie, ident, archivo, t):
        ruta, tipo = self._ruta(archivo)
        u = self._cuadro(ruta, tipo, t)
        if u and serie == self._serie:
            self.cuadros = [dict(c, u=u) if c["id"] == ident else c for c in self.cuadros]
            self._manda(cuadros=list(self.cuadros))

    def _juez_cambia(self, d):
        # la misma vuelta se repite al armar de verdad (lo que ya miró en el plan): cada cambio, una vez
        clave = (d.get("l"), round(float(d.get("s") or 0), 1), d.get("a"), round(float(d.get("t") or 0), 1), d.get("b"),
                 round(float(d.get("u") or 0), 1))
        if clave in self._ult_cambio:
            return
        self._ult_cambio.add(clave)
        c = {"id": self._siguiente(), "l": str(d.get("l") or ""), "x": self._dicho(d.get("l")), "s": float(d.get("s") or 0), "c": str(d.get("c") or ""),
             "v": str(d.get("v") or ""), "a": str(d.get("a") or ""), "t": float(d.get("t") or 0), "b": str(d.get("b") or ""),
             "tb": float(d.get("u") or 0), "ua": "", "ub": ""}
        self.cambios = (self.cambios + [c])[-40:]
        self._manda(cambios=list(self.cambios))
        self._pide(1, self._cuadros_cambio, c["id"])

    def _cuadros_cambio(self, serie, ident):
        c = next((x for x in self.cambios if x["id"] == ident), None)
        if not c:
            return
        ua, ub = self._cuadro(*self._ruta(c["a"]), c["t"]), self._cuadro(*self._ruta(c["b"]), c["tb"]) if c["b"] else ""
        if serie == self._serie:
            self.cambios = [dict(x, ua=ua, ub=ub) if x["id"] == ident else x for x in self.cambios]
            self._manda(cambios=list(self.cambios))

    def _juez_cuadros(self, s):
        m = _JUEZ_CUADROS.match(s)
        if not m:
            return
        self.juez = dict(self.juez, mirados=int(m.group(1)), repasa=0)
        self._manda(juez=dict(self.juez))

    def _juez_vio(self, s):
        m = _JUEZ_VIO.match(s)
        if not m:
            return
        motivos = [[x.group(1).strip(), int(x.group(2))] for x in re.finditer(r"([a-zñáéíóú ]+?) (\d+)(?=,|$)", m.group(4).split(";")[0])]
        cambiados = sum(int(x) for x in re.findall(r"(\d+) (?:cambiados?|a otr[oa]|tapados?)", m.group(5)))
        self.juez = dict(self.juez, l=m.group(1), planos=int(m.group(3)), malos=int(m.group(2)), cambiados=cambiados, motivos=motivos)
        # (23-dic; VISTO al volver a armar un evento ya mirado: dos minutos con el muro de antes, «VIDEO HORIZONTAL 0…OS SENTADOS
        # EN MES») sin un cuadro nuevo que enseñar, lo que el juez encontró en el plan
        solo = self.con["m2825"] and not self.lineas and not self.prepara.get("carpetas") and not self.editado
        self._manda(juez=dict(self.juez), **({"fase": "juez"} if solo else {}))

    def _nota(self, s):
        m = _NOTA.match(s)
        if m:
            self.juez = dict(self.juez, nota=int(m.group(2)))
            self._manda(juez=dict(self.juez))

    # ---------------------------------------------------------------- DAVINCI SE PREPARA Y ESCUCHA
    def _pool(self, s):
        m = _POOL.match(s)
        if not m:
            return
        carpetas = [x.strip() for x in m.group(2).split("/") if x.strip()]
        van = self._por_carpeta()
        if self.guion:                                   # empieza otro video: el de antes ya se contó
            self.guion = {}
            self._manda(guion={})
        antes = {c["n"]: c.get("u") or [] for c in self.prepara.get("carpetas") or []}      # (sus fotos, si ya estaban)
        self.prepara = dict(self.prepara, abre=0, carpetas=[{"n": c, "k": len(van.get(c) or []), "u": antes.get(c) or []} for c in carpetas])
        self._manda(fase="prepara", prepara=dict(self.prepara))
        self._pide(1, self._fotos_carpetas, [c["n"] for c in self.prepara["carpetas"] if c["k"]][:4])

    def _conecta(self, _s):
        """«== Conectando con DaVinci Resolve ==»: sin nada del juez que enseñar (ya lo había mirado todo en la espera), las tomas
        van a sus carpetas mientras DaVinci abre (23-dic; VISTO al volver a armar: en ese rato salía el muro de antes, con
        nombres de archivo cortados donde faltaba una foto)."""
        if not self.con["m2826"] or self.juez.get("planos") or self.juez.get("total") or self.lineas or self.editado:
            return
        van = self._por_carpeta()
        cs = [{"n": c, "k": len(van[c])} for c in ("MAQUILLAJE", "IGLESIA", "FIESTA") if van.get(c)]
        if cs:
            self.adelanto = False
            self.prepara = dict(self.prepara, abre=1, carpetas=cs)
            self._manda(fase="prepara", prepara=dict(self.prepara), adelanto=False)
            self._pide(1, self._fotos_carpetas, [c["n"] for c in cs])

    def _ya_abrio(self, _s):
        """«== Armando timelines ==»: DaVinci ya abrió (el rótulo deja de decir que se abre)."""
        if self.prepara.get("abre"):
            self.prepara = dict(self.prepara, abre=0)
            self._manda(prepara=dict(self.prepara))

    def _por_carpeta(self):
        """{carpeta: [(ruta, tipo)]} del material, cada archivo una vez (`_rutas_mat` lo tiene también con su nombre de antes)."""
        out = {}
        for ruta, tipo in sorted(set((getattr(self.v, "_rutas_mat", {}) or {}).values())):
            m = momento_de(os.path.basename(ruta))
            out.setdefault(COMO_CARPETA.get(m, m), []).append((ruta, tipo))
        return out

    def _fotos_carpetas(self, serie, nombres):
        """Cuatro tomas de cada carpeta, repartidas (las miniaturas de siempre: casi todas ya están hechas)."""
        fotos = {c: [x for x in xs if "NO USAR" not in os.path.basename(x[0]).upper()] for c, xs in self._por_carpeta().items()}
        urls = {}
        for c in nombres:
            suyas = fotos.get(c) or []
            elegidas = [suyas[int((i + 0.5) * len(suyas) / 4)] for i in range(4)] if len(suyas) > 4 else suyas
            urls[c] = [u for u in (self._cuadro(ruta, tipo, None) for ruta, tipo in elegidas) if u]
            if serie != self._serie:
                return
            self.prepara = dict(self.prepara, carpetas=[dict(x, u=urls.get(x["n"], x.get("u") or [])) for x in self.prepara["carpetas"]])
            self._manda(prepara=dict(self.prepara))

    def _escucha(self, s):
        m = _ESCUCHA.match(s)
        if m:
            self.prepara = dict(self.prepara, oye=int(m.group(1)), van=0)
            self._manda(fase="prepara", prepara=dict(self.prepara))

    def _oye(self, s):
        m = _OYE.match(s)
        if not m:
            return
        a, n, de = m.group(3), int(m.group(1)), int(m.group(2))
        self.prepara = dict(self.prepara, van=n - 1, oye=de)
        self.oyendo = {"id": self._siguiente(), "a": a, "n": n, "u": "", "onda": [], "voz": []}
        self._manda(fase="prepara", prepara=dict(self.prepara), oyendo=dict(self.oyendo))
        self._pide(1, self._sonido_toma, self.oyendo["id"], a)

    ONDA_TOMA = 96

    def _sonido_toma(self, serie, ident, archivo):
        """Cómo suena esa toma, de lo que ya midió el análisis (material.json: `audio`, dB cada medio segundo; `oido.habla`,
        cuánto se oye hablar cada 4 s), y su cuadro donde más se habla. Se busca en el texto: leer el JSON entero (6-60 MB)
        trababa la ventana 160 ms."""
        if ident != self.oyendo.get("id"):
            return                                       # ya va por otra: las que no hablan pasan en un parpadeo
        db, habla, dur = self._del_material(archivo)
        ruta, tipo = self._ruta(archivo)
        n = self.ONDA_TOMA
        onda, voz = [], []
        if len(db) >= 4:
            for i in range(n):
                x = db[i * len(db) // n:max(i * len(db) // n + 1, (i + 1) * len(db) // n)]
                v = (0.5 * (max(x) + sum(x) / len(x)) + 46.0) / 38.0          # de -46 dB (casi nada) a -8 (música a todo)
                onda.append(round(max(0.03, min(1.0, max(0.0, v) ** 1.5)), 2))
            voz = [int(habla[min(len(habla) - 1, i * len(habla) // n)] >= 0.5) for i in range(n)] if habla else []
        if self.con["m2825"] and serie == self._serie and ident == self.oyendo.get("id"):
            # (23-dic, mejora 2825) lo que ya se sabe, al momento, con la miniatura de siempre de esa toma: sacar el cuadro de
            # donde habla tarda segundos en un video 4K y la toma ya había pasado cuando llegaba
            self.oyendo = dict(self.oyendo, u=self._cuadro(ruta, tipo, None), onda=onda, voz=voz)
            self._manda(oyendo=dict(self.oyendo))
        u = self._cuadro(ruta, tipo, self._donde_habla(habla, dur))
        if serie == self._serie and ident == self.oyendo.get("id") and (u or not self.oyendo.get("u")):
            self.oyendo = dict(self.oyendo, u=u, onda=onda, voz=voz)
            self._manda(oyendo=dict(self.oyendo))

    @staticmethod
    def _trozo_material(archivo):
        """Lo que dice material.json de esa toma, tal cual (b"" si no está)."""
        try:
            with open(os.path.join(BASE or os.path.join(rutas.DATOS, "analisis"), "material.json"), "rb") as f:
                b = f.read()
        except OSError:
            return b""
        for letras in (json.dumps(archivo, ensure_ascii=False), json.dumps(archivo)):
            i = b.find(b'"nombre": ' + letras.encode("utf-8"))
            if i >= 0:
                fin = b.find(b'"nombre": ', i + 10)
                return b[i:fin if fin > 0 else len(b)]
        return b""

    def _en_material(self, archivo):
        """¿Es una toma del evento? (la ventana quita de `_rutas_mat` los archivos que no encuentra: sin esto, con una
        foto que ya no está en su sitio la escena contaba menos planos de los que hay)"""
        if archivo not in self._es_toma:
            self._es_toma[archivo] = bool(self._trozo_material(archivo))
        return self._es_toma[archivo]

    def _del_material(self, archivo):
        """([dB], [habla], segundos) de esa toma en material.json, o listas vacías."""
        toma = self._trozo_material(archivo)
        if not toma:
            return [], [], 0.0

        def lista(clave):
            j = toma.find(b'"%s": [' % clave)
            return (_json(toma[j + len(clave) + 4:toma.find(b"]", j) + 1].decode("ascii", "replace")) or []) if j >= 0 else []
        m = re.search(rb'"dur": ([\d.]+)', toma)
        numeros = [[float(x) for x in lista(c) if isinstance(x, (int, float))] for c in (b"audio", b"habla")]
        return numeros[0], numeros[1], float(m.group(1)) if m else 0.0

    def _frase(self, s):
        """«<archivo>.mp4: DISCURSO 40 s «Bien, buenas noches…» | BRINDIS 13 s «…»»: lo que alguien dice en esa toma."""
        m = re.match(r"^(.+?\.\w{3,4}): (?=(?:VOTOS|DECLARACION|AMOR|XV|BRINDIS|PASTOR|DISCURSO) \d+ s «)", s)
        if not m:
            return
        for _tipo, _seg, x in _FRASE.findall(s[m.end():]):
            if len(x) >= 38 and " " in x:                # el registro la corta a 40 letras: hasta su última palabra entera
                x = x[:x.rindex(" ")].rstrip(" ,;:") + "…"
            if len(x.strip()) >= 4:
                self.frases = (self.frases + [{"id": self._siguiente(), "a": m.group(1), "x": x.strip(),
                                               "u": self.oyendo.get("u") if self.oyendo.get("a") == m.group(1) else ""}])[-30:]
        self._manda(frases=list(self.frases))
        for f in self.frases:
            if f["a"] == m.group(1) and not f["u"]:
                self._pide(1, self._cuadro_frase, f["id"], f["a"])

    def _cuadro_frase(self, serie, ident, archivo):
        """La imagen de quien habla, si su toma ya no era la que se escuchaba."""
        _db, habla, dur = self._del_material(archivo)
        u = self._cuadro(*self._ruta(archivo), self._donde_habla(habla, dur))
        if u and serie == self._serie:
            self.frases = [dict(f, u=u) if f["id"] == ident else f for f in self.frases]
            self._manda(frases=list(self.frases))

    @staticmethod
    def _donde_habla(habla, dur):
        """El segundo de la toma donde más se oye hablar (o a media toma)."""
        k = max(range(len(habla)), key=lambda i: habla[i]) if habla else -1
        return min(max(0.5, (k + 1) * 4.0), max(0.5, (dur or 8.0) - 1.0)) if k >= 0 and habla[k] >= 0.5 else (dur or 6.0) * 0.4

    # ---------------------------------------------------------------- LA LÍNEA
    def _ritmo(self, s):
        m = _RITMO.match(s)
        d = _json(m.group(2)) if m else None
        if d:
            self.ritmos[self._de + m.group(1)] = d

    def _formato(self, _s):
        """«== Formato vertical (9:16) ==»: lo que sigue («ritmo 1min», «1min: … 29 cortes al ritmo») es del vertical (23-dic;
        VISTO: el de la boda 62 salía sin su canción ni sus golpes, que sí estaban)."""
        self._de = "VERTICAL "

    def _plantilla(self, _s):
        """«Plantilla «…»: »: lo que sigue ya no es del vertical."""
        if self.actual:
            self._de = ""

    def _cortes(self, s):
        m = re.match(r"^(\w+): (?:APERTURA|MAQUILLAJE|IGLESIA|FIESTA) \d+.*?\| (\d+) cortes al ritmo", s)
        if m:
            self.al_ritmo[self._de + m.group(1)] = int(m.group(2))

    def _capitulos(self, s):
        m = _CAPITULO.match(s)
        if m:
            k, i = int(m.group(1)), int(m.group(2))
            return self._van(sum(self.n_caps[:k]) + i)
        if s.startswith("capitulos puestos"):
            return self._van(10 ** 6)
        m = _CAPITULOS.match(s)
        d = _json(m.group(2)) if m else None
        if d:
            self.capitulos[m.group(1)] = d
            self.n_caps = [int(c.get("n") or 0) for c in d]
            self._llena, self._cuenta = m.group(1), 0
            if self.con["m2826"] and not self.editado:
                self._guion(m.group(1), d)
            for etq, x in list(self.lineas.items()):         # (23-dic; VISTO: el vertical sin sus capítulos) su plan se leyó antes
                if x["linea"] == m.group(1) and not x["caps"]:
                    self._pide(0, self._pone_caps, etq)

    def _pone_caps(self, serie, etq):
        """Los capítulos de una línea cuyo plan ya se leyó: llegaron después."""
        x = self.lineas.get(etq)
        if serie != self._serie or not x or x["caps"]:
            return
        clips = [dict(c) for c in x["clips"]]
        if all(c["c"] == -1 for c in clips):
            self._cap_por_tiempo(clips, x["linea"])
        caps = self._caps(clips, x["linea"])
        if caps:
            with self._candado:
                self.lineas = dict(self.lineas)
                self.lineas[etq] = dict(x, clips=clips, caps=caps)
            self._manda(**{"lineas/" + etq: self.lineas[etq]})

    def _van(self, n):
        """DaVinci lleva n clips puestos de la línea que llena."""
        self._cuenta = max(self._cuenta, n)
        x = self.lineas.get(self.actual)
        if x and x["linea"] == self._llena and min(n, len(x["clips"])) > self.puestos:
            self.puestos = min(n, len(x["clips"]))
            self._manda(puestos=self.puestos)

    def _plan(self, s):
        m = _PLAN.match(s)
        if m and not self.editado:
            self._pide(0, self._leer_plan, m.group(1), m.group(2), False)

    def _archivo_linea(self, etq, plan):
        import vista_previa
        carpeta = os.path.join(os.path.dirname(BASE) if BASE else rutas.DATOS, "vistas_previas")
        return os.path.join(carpeta, vista_previa._seguro(etq) + (".plan.json" if plan else ".json"))

    def _leer_plan(self, serie, linea, etq, final):
        """El plan de la línea (o la línea ya puesta, con lo que lleva encima) → lo que dibuja la escena."""
        ruta = self._archivo_linea(etq, not final)
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        clips, archivos = self._clips(d, etq, linea)
        if not clips or serie != self._serie:
            return
        musica = [a for a in d.get("audio") or [] if es_musica(a.get("ruta"))]
        clave = tuple(sorted((a["ruta"], round(float(a.get("t0") or 0), 1), round(float(a.get("src") or 0), 1)) for a in musica))
        r = self.ritmos.get(etq) or self._ritmo_de.get(clave) or {}
        if r and clave:
            self._ritmo_de[clave] = r
        golpes = [float(x) for x in ((d.get("ritmo") or {}).get("g") or r.get("g") or [])]
        compases = [float(x) for x in ((d.get("ritmo") or {}).get("c") or r.get("c") or [])]
        vieja = self.lineas.get(etq) or {}
        if final and not golpes and abs(float(vieja.get("dur") or 0) - float(d.get("dur") or 0)) < 1.0:
            golpes, compases = list(vieja.get("golpes") or []), list(vieja.get("compases") or [])      # (23-dic; VISTO: 7 cortes al
            #                                                       ritmo en el plan y ninguno al quedar lista: la lista no los trae)
        al_golpe, en_orden = 0, sorted(golpes)
        for c in clips:                                    # solo sus dos golpes vecinos: con todos, un video de 30 min retenía Python
            k = bisect.bisect_left(en_orden, c["a"])
            c["g"] = c["p"] == 1 and c["a"] > 0.05 and any(abs(c["a"] - x) <= GOLPE_S for x in en_orden[max(0, k - 1):k + 1])
            al_golpe += bool(c["g"])
        dur = max(float(d.get("dur") or 0), max(c["b"] for c in clips))
        esta = {"nombre": self._corto(linea), "linea": linea, "vertical": self._es_vertical(d, linea), "dur": round(dur, 3),
                "fps": float(d.get("fps") or 0), "clips": clips, "caps": self._caps(clips, linea) or vieja.get("caps") or [],
                "golpes": golpes[:420], "compases": compases[:140], "bpm": round(float(r.get("bpm") or 0)),
                "cancion": _cancion(r.get("n")), "marcas": al_golpe, "onda": vieja.get("onda") or "",
                # (23-dic; VISTO en el de 30 min: «7 cortes en el golpe» y el armado contaba 104) del ritmo llegan solo los
                # primeros golpes de una canción larga: con esos se marcan los cortes, pero la cuenta es la del armado
                "alGolpe": max(al_golpe, self.al_ritmo.get(etq) or 0),
                "tomas": sum(1 for c in clips if not c["i"]), "vista": self._vista(clips)}
        esta["k4"] = not esta["vertical"] and self._en_4k()
        if final:
            self._con_letras[etq] = self._letras(d)
            esta["encima"] = self._encima(d)
            esta["ancho"], esta["alto"] = d.get("ancho") or 0, d.get("alto") or 0
        with self._candado:
            self.lineas = dict(self.lineas)
            self.lineas[etq] = esta
        self._pedidas = {x for x in self._pedidas if x[0] != etq}        # (otra lista de planos: los lugares cambian)
        if final:
            self.puestos = len(clips)
        else:
            self.hechos = []
            self.puestos = min(len(clips), self._cuenta) if self._llena == linea else 0
        self.actual = etq
        # lo que ya se sepa de cada toma, al momento (las mismas imágenes de antes para las tomas que no cambiaron)
        with self._candado:                              # (y a la vez el otro hilo va poniendo las que saca)
            self._sin_mandar.discard(etq)
            previas = dict(zip([(a, round(t, 1)) for a, _k, t in self._rutas_antes.get(etq) or []], self.fotos.get(etq) or []))
            self.fotos = dict(self.fotos)
            self.fotos[etq] = [previas.get((a, round(t, 1)), "") for a, _k, t in archivos]
            self._rutas_antes[etq] = archivos
        self._franjas[etq] = self._sus_franjas(d, clips) if final and self._es_vertical(d, linea) and _con(2853) else {}
        self._manda(fase="linea", actual=etq, puestos=self.puestos, hechos=list(self.hechos),
                    **{"lineas/" + etq: esta, "fotos/" + etq: self.fotos[etq]})
        if musica and not esta["onda"]:
            self._pide(1, self._onda, etq, musica, dur)
        for i, (a, tipo, t) in enumerate(archivos):
            if not self.fotos[etq][i] or i in (self._franjas.get(etq) or ()):
                self._pide(3, self._foto_clip, etq, i, a, tipo, t)

    @staticmethod
    def _es_vertical(d, linea):
        if d.get("ancho") and d.get("alto"):
            return d["alto"] > d["ancho"]
        # (23-dic; VISTO: «Automático 3», en un cuadro acostado mientras se armaba y de pie al acabar) el plan no trae su
        # tamaño: una plantilla es de pie si su línea no acaba en « HORIZONTAL»
        u = str(linea).upper()
        return "VERTICAL" in u or (not u.endswith(" HORIZONTAL") and "VIDEO DRON" not in u and bool(rutas.es_plantilla(linea)))

    def _clips(self, d, etq, linea):
        """Los clips con imagen, en el orden en que se ponen, y [(ruta, tipo, segundo)] de cada uno."""
        clips, archivos = [], []
        suyas = getattr(self.v, "_rutas_mat", {}) or {}
        for v in d.get("video") or []:
            ruta = v.get("ruta") or ""
            nombre = os.path.basename(ruta)
            intro = "intros_fotos" in ruta.replace("\\", "/").split("/")
            if not ruta or nombre.upper().startswith(("TEXTO_", "DESTELLO")):      # no son tomas
                continue
            if int(v.get("pista") or 1) > 1 and not intro and suyas and nombre not in suyas and not self._en_material(nombre):
                continue                                                           # un efecto encima, no una toma
            a, b = float(v.get("t0") or 0), float(v.get("t1") or 0)
            if b - a < 0.02:
                continue
            src, src_dur = float(v.get("src") or 0), float(v.get("src_dur") or 0)
            foto = v.get("tipo") == "foto" or os.path.splitext(nombre)[1].lower() in (".jpg", ".jpeg", ".png")
            clips.append({"p": int(v.get("pista") or 1), "a": round(a, 3), "b": round(b, 3), "n": nombre,
                          "c": v.get("cap") if v.get("cap") is not None else -1, "v": bool(v.get("vivo")),
                          "l": not foto and src_dur > 0 and src_dur < 0.9 * (b - a), "f": foto, "g": False,
                          "i": intro})
            archivos.append((ruta, "foto" if foto else "video", src + (0.6 * src_dur if clips[-1]["i"] else min(0.2, 0.2 * src_dur))))
        if clips and all(c["c"] == -1 for c in clips):
            self._cap_por_tiempo(clips, linea)
        return clips, archivos

    def _en_4k(self):
        """¿Los horizontales de este armado salen en 4K? (mejora 3151). La escena de la nitidez (ArmadoMomento) lo escribe solo si es verdad."""
        if self._k4 is None:
            try:
                import preajuste
                self._k4 = bool(preajuste.en_4k()) and os.environ.get("TRAILER_EDITOR", "").strip().lower() != "propio"
            except Exception:
                self._k4 = False
        return self._k4

    @staticmethod
    def _vista(clips):
        """[[desde, hasta, clip]]: en cada momento, la toma de la pista de más arriba (lo que sale en el video)."""
        cortes = sorted({c["a"] for c in clips} | {c["b"] for c in clips})
        entran, n, suyos, out = sorted(range(len(clips)), key=lambda k: clips[k]["a"]), 0, [], []
        for a, b in zip(cortes, cortes[1:]):
            while n < len(entran) and clips[entran[n]]["a"] <= a + 0.001:
                suyos.append(entran[n])
                n += 1
            suyos = [k for k in suyos if clips[k]["b"] >= b - 0.001]           # el que acaba ya no vuelve
            if b - a < 0.02 or not suyos:
                continue
            i = max(suyos, key=lambda k: (clips[k]["p"], -k))
            if out and out[-1][2] == i and abs(out[-1][1] - a) < 0.03:
                out[-1][1] = b
            else:
                out.append([a, b, i])
        return out

    def _cap_por_tiempo(self, clips, linea):
        """Sin capítulo en cada clip (la línea ya puesta): el de los segundos que dice «capitulos»."""
        t, k = 0.0, 0
        for i, c in enumerate(self.capitulos.get(linea) or []):
            t += float(c.get("seg") or 0)
            for x in clips:
                if x["c"] == -1 and x["a"] < t - 0.04:
                    x["c"] = i
            k = i
        for x in clips:
            if x["c"] == -1:
                x["c"] = k

    def _caps(self, clips, linea):
        """[{t: título, k: cuál, a, b: segundos}] con lo que de verdad ocupa cada capítulo."""
        out = []
        for i, c in enumerate(self.capitulos.get(linea) or []):
            suyos = [x for x in clips if x["c"] == i]
            if suyos:
                out.append({"t": str(c.get("t") or ""), "k": i, "a": min(x["a"] for x in suyos), "b": max(x["b"] for x in suyos)})
        return out

    def _ya(self, etq, planos):
        """(23-dic, mejora 2828) La imagen de esos planos, antes que las demás: son los que la página enseña ahora mismo (un
        video de 30 min tiene 160 en la fila)."""
        fotos, suyos = self.fotos.get(etq) or [], self._rutas_antes.get(etq) or []
        for i in planos:
            if self.con["m2828"] and 0 <= i < min(len(fotos), len(suyos)) and not fotos[i] and (etq, i) not in self._pedidas:
                self._pedidas.add((etq, i))
                self._pide(1, self._foto_clip, etq, i, *suyos[i], True)

    def _foto_clip(self, serie, etq, i, ruta, tipo, t, tarde=False):
        try:
            self._saca_foto(serie, etq, i, ruta, tipo, t, tarde)
        finally:
            self._entrega_fotos()

    def _entrega_fotos(self):
        """Las imágenes nuevas, juntas y no de una en una: cada entrega hace que todos los clips miren si la suya cambió. (24-dic;
        VISTO: las hojas de 1 min y del dron, vacías) si la última de un video llegaba a menos de 0,45 s de la entrega anterior y
        quedaban las de otro en la fila, su hoja no salía nunca: la entrega que seguía llevaba solo la del otro. Ahora esperan aquí las
        de todos y cada entrega se las lleva; y como se mira también cuando la última no trae imagen, no se queda ninguna."""
        if self._sin_mandar and (time.monotonic() - self._entregado > 0.45
                                 or not any(x[2] == self._serie and x[3] == self._foto_clip for x in list(self._cola.queue))):
            self._entregado = time.monotonic()
            listas, self._sin_mandar = self._sin_mandar, set()
            self._manda(**{"fotos/" + e: self.fotos[e] for e in listas if e in self.fotos})
            if self.actual in listas and all(self.fotos.get(self.actual) or [""]):      # ya están todas: antes de que toque encuadrar
                self._novios()

    def _saca_foto(self, serie, etq, i, ruta, tipo, t, tarde):
        # (23-dic, mejora 2828; VISTO en la boda 62: al renderizar el minuto 11:42 salía la iglesia desde el dron y ahí va la
        # novia) lo pedido con el plan se guardaba en el lugar «i» de la línea ya lista, que tiene otros clips en ese lugar
        def suyo():
            suyos = self._rutas_antes.get(etq) or []
            return not self.con["m2828"] or (i < len(suyos) and tuple(suyos[i]) == (ruta, tipo, t))
        if not suyo():
            return
        if etq != self.actual and not tarde:              # ya se arma otra (un video largo pide 300): esa va primero
            return self._pide(5, self._foto_clip, etq, i, ruta, tipo, t, True)
        u = self._cuadro(ruta, tipo, t)
        if u and i in (self._franjas.get(etq) or ()):
            u = self._en_su_franja(ruta, tipo, t, self._franjas[etq][i]) or u
        if not u or serie != self._serie:
            return
        with self._candado:
            fotos = list(self.fotos.get(etq) or [])
            if i < len(fotos) and suyo():                 # (mientras se sacaba pudo llegar la línea ya lista, con otros lugares)
                fotos[i] = u
                self.fotos = dict(self.fotos)
                self.fotos[etq] = fotos
                self._sin_mandar.add(etq)

    @staticmethod
    def _sus_franjas(d, clips):
        """(23-dic, mejora 2853; VISTO en el vertical de la boda 62: la página enseñaba el centro de cada toma horizontal y el video,
        la franja de los novios) {clip: su encuadre} de los que DaVinci lleva corridos, por su sitio en la línea."""
        de = {(round(float(v.get("t0") or 0), 3), os.path.basename(v.get("ruta") or "")): v["enc"] for v in d.get("video") or [] if v.get("enc")}
        return {i: list(de[(c["a"], c["n"])]) + [int(d.get("ancho") or 1080), int(d.get("alto") or 1920)]
                for i, c in enumerate(clips) if (c["a"], c["n"]) in de}

    def _en_su_franja(self, ruta, tipo, t, franja):
        """Ese cuadro, recortado a lo que se ve en el video (la misma cuenta que la vista previa), o ""."""
        import miniaturas
        import vista_previa
        s = round(float(t), 1)
        chico = miniaturas.hacer(ruta, tipo or "video", s, LADO)
        nombre = miniaturas._clave(ruta, "franja %.1f %s" % (s, franja), LADO) if chico else None
        if not nombre:
            return ""
        destino = os.path.join(miniaturas.carpeta(), nombre)
        if not os.path.isfile(destino):
            tmp = destino + ".tmp.jpg"
            r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", chico, "-vf",
                                vista_previa._recorte(franja[:3], 360, 640, franja[3], franja[4]), "-q:v", "4", tmp],
                               capture_output=True, stdin=subprocess.DEVNULL, timeout=30, creationflags=rutas.SIN_VENTANA)
            if r.returncode or not os.path.isfile(tmp):
                return ""
            os.replace(tmp, destino)
        return self._url(destino)

    def _encima(self, d):
        """Lo que lleva encima la línea ya puesta: sonidos, transiciones y voces, con su segundo."""
        sfx, voces = [], []
        for a in sorted(d.get("audio") or [], key=lambda x: (x.get("pista") or 0, x.get("t0") or 0)):
            ruta, t0, t1 = a.get("ruta") or "", float(a.get("t0") or 0), float(a.get("t1") or 0)
            if es_musica(ruta) or t1 - t0 < 0.03:
                continue
            if os.path.splitext(ruta)[1].lower() in (".mp4", ".mov", ".mts", ".mxf", ".m4v", ".avi"):
                voces.append({"a": round(t0, 2), "b": round(t1, 2)})
                continue
            clase = que_sonido(ruta)
            if not clase:
                continue
            if sfx and sfx[-1]["k"] == clase and abs(sfx[-1]["b"] - t0) < 0.05 and sfx[-1]["r"] == ruta:
                sfx[-1]["b"] = round(t1, 2)               # el mismo sonido partido en trozos seguidos
            else:
                sfx.append({"a": round(t0, 2), "b": round(t1, 2), "k": clase, "r": ruta})
        for x in sfx:
            x.pop("r", None)
        return {"sfx": sorted(sfx, key=lambda x: x["a"]), "voces": voces,
                "trans": [[round(float(x[0]), 2), str(x[1] if len(x) > 1 else "")] for x in d.get("transiciones") or []]}

    # la canción de verdad: el volumen de cada momento, dibujado una vez (una imagen que la escena estira al acercarse)
    def _onda(self, serie, etq, musica, dur):
        crudos = self._niveles(musica, 0.0, dur)
        tope = sorted(crudos)[int(0.985 * (len(crudos) - 1))]
        if tope <= 0.0005 or serie != self._serie:
            return
        u = self._dibujar_onda(etq, [min(1.0, v / tope) for v in crudos])
        if u and dur > LARGO_S:
            # de cerca, la de un video largo no se lee (un píxel por segundo): sus primeros minutos, que son los que pasan
            # mientras DaVinci termina, con una imagen por minuto
            u["cerca"] = []
            for a in (0.0, 60.0):
                xs = self._niveles(musica, a, a + 60.0)
                t = max(tope, sorted(xs)[int(0.985 * (len(xs) - 1))])
                w = self._dibujar_onda("%s %d" % (etq, a), [min(1.0, v / t) for v in xs])
                if w:
                    u["cerca"].append({"a": a, "b": a + 60.0, "gris": w["gris"], "oro": w["oro"]})
        if u and serie == self._serie and etq in self.lineas:
            self.lineas = dict(self.lineas)
            self.lineas[etq] = dict(self.lineas[etq], onda=u)
            self._manda(**{"lineas/" + etq: self.lineas[etq]})

    @staticmethod
    def _niveles(musica, desde, hasta, puntos=ONDA_PX[0]):
        """El volumen de cada trocito de la línea entre dos segundos (un punto por píxel de la imagen): la más fuerte de sus
        canciones en cada momento. ffmpeg las lee a 4 kHz (más de cuatro minutos, a 1 kHz) y las entrega ya al cuadrado y
        promediadas, 16 números por punto. (22-dic, MEDIDO: sumando aquí cada muestra, este hilo ocupaba Python medio segundo
        —5 s con un video de 30 min— y la ventana lo esperaba en cada consulta al disco: 41 ms en una sola línea)"""
        out, paso = [0.0] * puntos, (hasta - desde) / puntos
        por_s = max(8, int(math.ceil(16 / paso)))
        filtro = ("aformat=sample_fmts=fltp:channel_layouts=mono,aresample=%d,asplit[x][y];[x][y]amultiply,aresample=%d:filter_size=2"
                  % (4000 if hasta - desde <= LARGO_S else 1000, por_s))
        ff = shutil.which("ffmpeg") or "ffmpeg"
        for a in musica:
            t0, t1, src = float(a.get("t0") or 0) - desde, float(a.get("t1") or 0) - desde, float(a.get("src") or 0)
            t0, t1, src = max(0.0, t0), min(hasta - desde, t1), src + max(0.0, -t0)
            if t1 - t0 < 0.3 or not os.path.isfile(a.get("ruta") or ""):
                continue
            r = subprocess.run([ff, "-v", "error", "-nostdin", "-ss", "%.3f" % src, "-t", "%.3f" % (t1 - t0), "-i", a["ruta"], "-vn",
                                "-af", filtro, "-f", "f32le", "-"], capture_output=True, stdin=subprocess.DEVNULL,
                               timeout=90, creationflags=rutas.SIN_VENTANA)
            cuad = array.array("f")
            cuad.frombytes(r.stdout[:len(r.stdout) // 4 * 4])
            for i in range(max(0, int(t0 / paso)), min(puntos, int(math.ceil(t1 / paso)))):
                if not i % 200:
                    time.sleep(CEDE_S)
                x = cuad[max(0, int((i * paso - t0) * por_s)):max(0, int(((i + 1) * paso - t0) * por_s))]
                if x:
                    out[i] = max(out[i], math.sqrt(max(0.0, sum(x) / len(x))))
        return out

    def _dibujar_onda(self, etq, niveles):
        """La onda en un PNG blanco con transparencia (la escena la tiñe), en DATOS/vistas_previas/ondas."""
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF
        carpeta = os.path.join(rutas.DATOS, "vistas_previas", "ondas")
        if os.path.isdir(carpeta) and len(os.listdir(carpeta)) > 60:         # solo las de los últimos armados
            for f in sorted(os.scandir(carpeta), key=lambda x: x.stat().st_mtime)[:-30]:
                os.remove(f.path)
        clave = hashlib.sha1(("%s|%s" % (etq, ",".join("%.3f" % v for v in niveles))).encode()).hexdigest()[:14]
        base = os.path.join(carpeta, clave)
        destinos = [base + ".png", base + "_oro.png"]
        if not all(os.path.isfile(x) for x in destinos):
            os.makedirs(carpeta, exist_ok=True)
            w, h = ONDA_PX
            # de 100 en 100 píxeles, cada tira con su trozo de la curva y un poco más a los lados (el recorte lo deja igual
            # que pintarla entera), y cediendo entre una y otra
            tiras, n, ancho = [], len(niveles), 100
            for x0 in range(0, w, ancho):
                de, a = max(0, int(x0 * (n - 1.0) / w) - 2), min(n, int((x0 + ancho) * (n - 1.0) / w) + 4)
                arriba = [QPointF(i * w / (n - 1.0), h / 2.0 - max(1.5, niveles[i] * (h / 2.0 - 3))) for i in range(de, a)]
                tiras.append((x0, QPolygonF(arriba + [QPointF(q.x(), h - q.y()) for q in reversed(arriba)])))
                time.sleep(CEDE_S)
            for destino, color in zip(destinos, ("#8D989D", "#E2B04F")):
                img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
                img.fill(Qt.transparent)
                p = QPainter(img)
                p.setRenderHint(QPainter.Antialiasing)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(color))
                for x0, tira in tiras:
                    p.setClipRect(x0, 0, ancho, h)
                    p.drawPolygon(tira)
                    time.sleep(CEDE_S)
                p.end()
                if not img.save(destino, "PNG"):
                    return None
        return {"gris": self._url(destinos[0]), "oro": self._url(destinos[1]), "n": [round(max(niveles[i:i + 20]), 2) for i in range(0, len(niveles), 20)]}

    # lo que se pone encima, con su nombre, a medida que DaVinci lo pone
    def _hecho(self, x, a=-1.0, k=""):
        if not self.actual:
            return
        self.hechos = (self.hechos + [{"id": self._siguiente(), "x": x, "a": a, "k": k}])[-24:]
        self._manda(hechos=list(self.hechos))

    def _pone(self, s):
        for patron, dicho in _PONE:
            m = patron.match(s)
            if m:
                a = float(m.group(1)) if dicho.startswith("El final") and m.groups() else -1.0
                x = dicho.format(*m.groups())
                if x.startswith("0 "):
                    return
                x = re.sub(r"^1 (\w+?)s\b", r"1 \1", x).replace("1 luce ", "1 luz ").replace("1 toma encuadradas", "1 toma encuadrada")
                return self._hecho(x, a, "")

    def _intro(self, s):
        m = _INTRO.match(s)
        if m:
            self._hecho("Intro «%s» con tus fotos" % m.group(1), -1.0, "intro")

    def _sonoro(self, s):
        m = _SONORO.match(s)
        if m and "distancia" not in s:
            self._hecho(", ".join(_plural(x) for x in m.group(1).split(", ")), -1.0, "sonido")

    def _emocion(self, s):
        for _archivo, seg, mom in _EMOCION.findall(s):
            self._hecho(MOMENTOS.get(mom, mom.replace("_", " ")), float(seg), "momento")

    def _lista(self, s):
        m = _LISTA.match(s)
        if m:
            if self.haciendo:
                self._hace_ahora("")
            linea = m.group(1)
            self._pide(0, self._leer_plan, linea, rutas.etiqueta_de(linea), True)

    # ---------------------------------------------------------------- REVISAR
    def _revisa(self, s):
        m = _REVISA.match(s)
        if m:
            lineas = list(self.capitulos)[-int(m.group(1)):]
            self.revisar = {"videos": [{"e": rutas.etiqueta_de(x), "x": self._corto(x), "s": "mira" if i == 0 else "espera",
                                        "huecos": 0} for i, x in enumerate(lineas)], "bien": ""}
            self._manda(revisar=dict(self.revisar))

    def _antes_render(self, s):
        m, h = _REV_BIEN.match(s) or _REV_MAL.match(s), _REV_HUECOS.match(s)
        if not (m or h) or not self.revisar:
            return
        etq = rutas.etiqueta_de((m or h).group(1))
        vs = [dict(v) for v in self.revisar["videos"]]
        for i, v in enumerate(vs):
            if v["e"] != etq:
                continue
            if h:
                v["huecos"] = int(h.group(2))
            else:
                v["s"] = "bien"                          # ya vista; «malos»: los planos que quedaron por mirar
                v["malos"] = int(m.group(2)) if m.re is _REV_MAL else 0
                if v["malos"] and (self.con["m2827"] or _con(2819)):       # qué es y en qué minuto
                    v["avisos"] = self._planos_mal(etq, _avisos(s[m.end():]))
                if i + 1 < len(vs) and vs[i + 1]["s"] == "espera":
                    vs[i + 1]["s"] = "mira"
        self.revisar = dict(self.revisar, videos=vs)
        self._manda(revisar=dict(self.revisar))

    def _sin_revisar(self, s):
        """(24-dic) Un video que la revisión no pudo mirar: se dice, en vez de darlo por bueno."""
        m = _REV_SIN.match(s)
        if not m or not self.revisar:
            return
        etq = rutas.etiqueta_de(m.group(1))
        vs = [dict(v) for v in self.revisar["videos"]]
        for i, v in enumerate(vs):
            if v["e"] == etq:
                v["s"] = "sin"
                if i + 1 < len(vs) and vs[i + 1]["s"] == "espera":
                    vs[i + 1]["s"] = "mira"
        self.revisar = dict(self.revisar, videos=vs)
        self._manda(revisar=dict(self.revisar))

    def _planos_mal(self, etq, avisos):
        """[{s: segundo, x: por qué, a: toma, k: su plano en la línea}] de lo que la revisión pide mirar (23-dic, mejora 2827)."""
        x = self.lineas.get(etq) or {}
        out = []
        for s, que, toma in avisos[:40]:
            vs = [v for v in x.get("vista") or [] if v[1] > s and v[0] < s + 1]        # (el registro dice el segundo entero)
            k = next((v[2] for v in vs if toma and re.search(r"\b0*%s\b" % re.escape(toma.lstrip("0") or "0"), x["clips"][v[2]]["n"])),
                     vs[0][2] if vs else -1)
            out.append({"s": s, "x": que, "a": toma, "k": k})
        self._ya(etq, [q["k"] for q in out[:5]])
        return out

    def _revision_fin(self, s):
        m = _REV_FIN.match(s)
        if m and self.revisar:
            self.revisar = dict(self.revisar, bien=m.group(2),
                                videos=[dict(v, s="sin" if v["s"] == "sin" else "bien") for v in self.revisar["videos"]])
            self._manda(revisar=dict(self.revisar))

    def _revisado(self, d):
        """El cuadro que DaVinci acaba de enseñar: vistos = {etiqueta: {plano: [bien, imagen]}}, con el plano que se ve ahí."""
        etq = str(d.get("l") or "")
        x = self.lineas.get(etq) or {}
        if not x.get("fps"):
            return
        t = float(d.get("f") or 0) / x["fps"]
        k = next((v[2] for v in x.get("vista") or [] if v[0] - 0.02 <= t < v[1]), -1)
        if k < 0:
            return
        bien, suyos = bool(d.get("ok", 1)), dict(self.vistos.get(etq) or {})
        if bien:                                         # de cada video se pide UN cuadro: sus otros planos, vistos también
            for i, c in enumerate(x["clips"]):
                if c["n"] == x["clips"][k]["n"]:
                    suyos.setdefault(str(i), [True, ""])
        suyos[str(k)] = [bien, self._url_nueva(d.get("j"))]
        self.vistos = dict(self.vistos)
        self.vistos[etq] = suyos
        self._manda(vistos=dict(self.vistos))

    # ---------------------------------------------------------------- RENDERIZAR
    def _con_numero(self, s):
        m = _RENDER.match(s)
        if m:
            return self._renderiza(m.group(2))
        m = _ESCUCHADOS.match(s)
        if m:
            self.prepara = dict(self.prepara, van=int(m.group(1)), oye=int(m.group(2)))
            return self._manda(prepara=dict(self.prepara))
        m = _CLAVES.match(s)
        if m:
            self.prepara = dict(self.prepara, claves=int(m.group(1)), van=self.prepara.get("oye") or 0)
            return self._manda(prepara=dict(self.prepara))
        if ": el juez (" in s:                          # «1min: el juez (segunda revisión…) vio 7 planos malos…»
            self._juez_vio(s)

    def _renderiza(self, texto):
        hechos, va, pct = [], "", 0
        for x in texto.split(" | "):
            m = _RENDER_UNO.match(x.strip())
            if not m:
                continue
            if m.group(2) == "Complete":
                hechos.append(rutas.etiqueta_de(m.group(1)))
            elif m.group(2) == "Rendering" and not va:
                va, pct = m.group(1), int(m.group(3) or 0)
        if not va:
            if hechos and len(hechos) > len(self.render.get("hechos") or []):
                self.render = dict(self.render, hechos=hechos, p=1.0)
                self._manda(render=dict(self.render))
            return
        va = rutas.etiqueta_de(va)
        x = self.lineas.get(va) or {}
        self.render = {"e": va, "p": pct / 100.0, "hechos": hechos}
        if os.environ.get("TRAILER_EDITOR") == "propio":
            if self._propio is None:                     # (25-dic) sin DaVinci: el cuadro que se está haciendo, de verdad
                self._propio = {}
                threading.Thread(target=self._mira_propio, args=(self._serie,), name="avance del motor propio", daemon=True).start()
            elif self._propio.get("e") == va:
                self.render.update(self._propio, p=max(self.render["p"], self._propio["p"]))
        t = pct / 100.0 * (x.get("dur") or 0)
        self._ya(va, [v[2] for v in x.get("vista") or [] if v[1] > t][:4])        # el cuadro que sale y los tres que siguen
        self._manda(render=dict(self.render))

    def _mira_propio(self, serie):
        """(25-dic) Armado sin DaVinci: el motor propio deja cada 0,7 s por dónde va y el cuadro que está haciendo (docs/LINEA.md,
        «El avance»: DATOS/editor_propio/ahora.json y ahora.jpg). En su hilo, a la página cada 2 s: ese cuadro y su % de verdad."""
        donde = os.path.join(rutas.DATOS, "editor_propio")
        visto = 0.0
        while serie == self._serie and getattr(self.v, "trabajo", None) is not None:
            time.sleep(2.0)
            try:
                with open(os.path.join(donde, "ahora.json"), encoding="utf-8") as f:
                    d = json.load(f)
                hora, etq = float(d.get("hora") or 0), rutas.etiqueta_de(str(d.get("linea") or ""))
                if hora == visto or time.time() - hora > 10 or d.get("paso") in ("cortado", "fallo") or not etq:
                    continue
                visto = hora
                self._propio = {"e": etq, "p": max(0.0, min(1.0, float(d.get("pct") or 0) / 100.0)),
                                "u": self._url_nueva(os.path.join(donde, "ahora.jpg"))}
                if serie == self._serie and etq not in (self.render.get("hechos") or []):
                    self.render = dict(self.render, **self._propio)
                    self._manda(render=dict(self.render))
            except (OSError, ValueError, TypeError):
                continue                                 # (lo estaba cambiando en ese instante)

    def _en_partes(self, s):
        """(23-dic, mejora 2853) «Render en dos partes: primero 6 corto(s) (…) y al final 1 largo(s) (30min)»: el orden en que
        de verdad van a salir; hasta aquí la lista iba en el de armarse, con el largo el primero."""
        m = re.match(r"^Render en dos partes: primero \d+ corto\(s\) \((.+?)\) y al final \d+ largo\(s\) \((.+?)\)\.?$", s)
        vs = self.revisar.get("videos") if self.revisar else None
        if m and vs and _con(2853):
            orden = [x.strip() for x in (m.group(1) + ", " + m.group(2)).split(",")]
            self.revisar = dict(self.revisar, videos=sorted(vs, key=lambda v: orden.index(v["e"]) if v["e"] in orden else -1))
            self._manda(revisar=dict(self.revisar))

    def _completo(self, s):
        m = _COMPLETO.match(s)
        if not m:
            return
        linea, ruta = m.group(1), m.group(2)
        etq = rutas.etiqueta_de(linea)
        x = self.lineas.get(etq) or {}
        self.final = self.final + [{"e": etq, "x": self._corto(linea), "f": os.path.basename(ruta), "r": ruta,
                                    "dur": x.get("dur") or 0, "ancho": x.get("ancho") or 0, "alto": x.get("alto") or 0,
                                    "vertical": bool(x.get("vertical")), "cuadros": [],
                                    "golpe": round(60.0 / x["bpm"], 3) if x.get("bpm") else 0}]
        if self.con["m2828"] and self.render:            # (23-dic; VISTO: quince segundos con «29:24 · faltan unos segundos» y
            hechos = list(self.render.get("hechos") or [])      # los siete videos ya en su carpeta)
            hechos += [] if etq in hechos else [etq]
            self.render = dict(self.render, hechos=hechos, **({"p": 1.0} if self.render.get("e") == etq else {}))
            self._manda(render=dict(self.render))
        self._manda(final=list(self.final))
        if len(self.final) == 1:
            self._pide_rotulo()

    def _pide_rotulo(self):
        """El nombre del evento, a dibujar. (Corre en el hilo de la ventana: el nombre se lee aquí y se dibuja allá.)"""
        try:
            texto = str(self.v.trabajo_qml.raiz.property("evento") or "")
            self._con_rotulo = bool(texto)
            self._pide(4, self._hace_rotulo, texto)
        except Exception:
            pass

    def _hace_rotulo(self, serie, texto):
        """El nombre del evento, para el final y para «los títulos»."""
        r = self._dibuja_rotulo(texto)
        if r and serie == self._serie:
            self._manda(rotulo={k: r[k] for k in ("u", "w", "h", "b")})

    def _hace_letrero(self, serie, etq, texto, seg):
        """(31-dic, mejora 3309; MEDIDO en armados de verdad: «poniendo los títulos y textos», de 3 a 5 minutos, y su escena salía una vez) cada texto que
        DaVinci acaba de poner («@texto», build_trailers.a_la_vista), dibujado: la página lo escribe sobre la toma de ese segundo."""
        texto = " ".join(texto.split())
        texto = texto.capitalize() if texto.isupper() else texto
        ya = self._letreros.get(etq) or []
        if not texto or len(texto) > 60 or any(x["x"].casefold() == texto.casefold() for x in ya):
            return
        largo = 13 if (self.lineas.get(etq) or {}).get("vertical") else 26
        r = self._dibuja_rotulo(texto, largo)
        if r and serie == self._serie:
            self._letreros[etq] = ya + [dict(r, s=seg)]
            self._manda(**{"letreros/" + etq: self._letreros[etq]})

    def _dibuja_rotulo(self, texto, largo=0):
        """Un texto en letra de invitación («MIS XV» -> «Mis XV»), en una imagen: cargar esa letra en la ventana la paraba 50 ms justo al
        celebrar (24-dic, MEDIDO). QRawFont la lee del archivo sin tocar las de la ventana. None = no se puede.
        largo: es una frase, que va como está escrita; si pasa de esas letras, en dos renglones."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QRawFont
        chicas = ("de", "del", "la", "las", "los", "y", "e")
        if not largo:
            texto = " ".join(w.upper() if re.fullmatch(r"[xvi]+", w) else w if i and w in chicas else w[:1].upper() + w[1:]
                             for i, w in enumerate(texto.lower().split()))
        palabras, corte = texto.split(), 0
        if largo and len(texto) > largo and len(palabras) > 1:      # (por donde quedan más parejos)
            corte = min(range(1, len(palabras)), key=lambda k: abs(len(" ".join(palabras[:k])) - len(" ".join(palabras[k:]))))
        f = QRawFont(os.path.join(rutas.FUENTES, "GreatVibes-Regular.ttf"), 124.0)
        camino, filas = QPainterPath(), []
        for fila in ([" ".join(palabras[:corte]), " ".join(palabras[corte:])] if corte else [texto]):
            gs = f.glyphIndexesForString(fila) if f.isValid() and fila else []
            if not gs or 0 in gs:                        # (una letra que esta fuente no trae: sin el rótulo)
                return None
            uno, x = QPainterPath(), 0.0
            for g, a in zip(gs, f.advancesForGlyphIndexes(gs)):
                uno.addPath(f.pathForGlyph(g).translated(x, 0.0))
                x += a.x()
            filas.append((uno, x))
        for k, (uno, x) in enumerate(filas):
            camino.addPath(uno.translated((max(a for _u, a in filas) - x) / 2.0, 122.0 * k))
        r = camino.boundingRect()
        im = QImage(int(math.ceil(r.width())) + 8, int(math.ceil(r.height())) + 8, QImage.Format_ARGB32_Premultiplied)
        im.fill(Qt.transparent)
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(4.0 - r.x(), 4.0 - r.y())
        p.fillPath(camino, QColor("#E2B04F"))
        p.end()
        import miniaturas
        os.makedirs(miniaturas.carpeta(), exist_ok=True)
        ruta = os.path.join(miniaturas.carpeta(), "rotulo_%d_%d.png" % (zlib.crc32(texto.encode("utf-8")), corte))      # (con hash(), uno nuevo cada vez que se abre)
        if not im.save(ruta, "PNG"):
            return None
        return {"u": self._url(ruta), "w": im.width() / 2.0, "h": im.height() / 2.0, "b": (4.0 - r.y()) / 2.0, "x": texto}

    def plano_en(self, etq, p):
        """(mejora 2853) (qué plano sale, de cuántos) cuando DaVinci lleva p (0-1) de ese video, por su línea de verdad: antes
        era el % por los planos, y al 20 % del de 30 min decía «32 de 161» sacando el 60. None si no se sabe su línea."""
        x = self.lineas.get(etq) or {}
        v, dur = x.get("vista") or [], float(x.get("dur") or 0)
        if not v or dur <= 0 or not _con(2853):
            return None
        t = min(dur - 0.05, max(0.0, p) * dur)
        return next((i for i, q in enumerate(v) if t < q[1]), len(v) - 1) + 1, len(v)

    # ---------------------------------------------------------------- MASTERIZAR
    def _de_archivo(self, archivo):
        """El video terminado que se llama así (con cualquier extensión), o {}."""
        base = os.path.splitext(archivo)[0]
        return next((x for x in self.final if os.path.splitext(x["f"])[0] == base), {})

    def _volumen(self, s):
        m = _VOLUMEN.match(s)
        d = _json(m.group(2)) if m else None
        if not d or not d.get("b"):
            return
        x = self._de_archivo(m.group(1))
        self.master = self.master + [{"id": self._siguiente(), "e": x.get("e") or "", "f": m.group(1), "x": x.get("x") or
                                      os.path.splitext(m.group(1))[0], "antes": d.get("ia"), "ahora": d.get("ib"),
                                      "a": d.get("a") or [], "b": d["b"]}]
        self._manda(master=list(self.master))

    def _masterizado(self, s):
        m = _MASTER.match(s)
        if not m:
            return
        if not any(x["f"] == m.group(1) for x in self.master):        # sin la curva: los números, que también son reales
            x = self._de_archivo(m.group(1))
            self.master = self.master + [{"id": self._siguiente(), "e": x.get("e") or "", "f": m.group(1), "x": x.get("x") or
                                          os.path.splitext(m.group(1))[0], "antes": float(m.group(2)), "ahora": float(m.group(4)),
                                          "a": [], "b": []}]
            self._manda(master=list(self.master))

    def _prueba(self, archivo, **k):
        base = os.path.splitext(archivo)[0] if re.search(r"\.\w{3,4}$", archivo) else archivo
        self.pruebas = dict(self.pruebas)
        self.pruebas[base] = dict(self.pruebas.get(base) or {}, **k)
        self._manda(pruebas=dict(self.pruebas))

    def _imagen(self, s):
        m = _IMAGEN.match(s)
        if m:
            return self._prueba(m.group(1), imagen=True)
        m = _IMAGEN_MAL.match(s) if self.con["m2828"] else None
        if m:
            self._prueba(m.group(1), mal=m.group(2))

    def _audio(self, s):
        m = _AUDIO.match(s)
        if m:
            self._prueba(m.group(1), audio=True)

    def _calidad(self, s):
        m = _CALIDAD.match(s)
        if m:
            self._prueba(m.group(1), nota=int(m.group(2)))

    def _ia_final(self, s):
        m = _IA_FINAL.match(s)
        if m:
            self._prueba(m.group(1), ia=m.group(2))

    def _rev_ia(self, s):
        """«REVISAR (IA) VIDEO.mov: 15:49 algo delante, …»: los planos que la última revisión pide mirar."""
        m = _REV_IA.match(s) if self.con["m2828"] else None
        if m:
            self._prueba(m.group(1), porMirar=_avisos(m.group(2))[:8])

    def _editable(self, s):
        """«Plantilla de VIDEO DRON - 2026-11-14: ….drp en 7 s»: ese video ya queda editable en DaVinci (24-dic: son los dos
        últimos minutos del armado, y la página no lo contaba)."""
        m = _EDITABLE.match(s)
        if not m:
            return
        video = re.sub(r" - \d{4}-\d{2}-\d{2}$", "", m.group(1)).strip()
        for etq, x in self.lineas.items():
            if x["linea"] == video or x["linea"].endswith(" - " + video):
                for v in self.final:
                    if v["e"] == etq:
                        self._prueba(v["f"], editable=True)
                return

    def _crea(self, _s):
        """«Orden del media pool leído…»: DaVinci empieza a hacer la plantilla editable de cada video."""
        self._manda(crea=True)

    def _abre(self, _s):
        """«DaVinci se abre con su ventana en «…»»: lo último, ya con todo en su sitio."""
        self._manda(abre=True)

    # ---------------------------------------------------------------- EL FINAL
    def _ok(self, s):
        """«OK <ruta>»: dónde quedó de verdad. Solo aquí se abre el archivo: antes (en «LISTO») el programa todavía lo pasa
        a MP4 o lo mueve a su carpeta, y Windows no deja mover ni borrar un video que otro está leyendo."""
        m = _OK.match(s)
        x = self._de_archivo(os.path.basename(m.group(1))) if m else {}
        if not x:
            return
        self.final = [dict(v, r=m.group(1)) if v["f"] == x["f"] else v for v in self.final]
        self._manda(final=list(self.final))
        if not x["cuadros"]:
            self._pide(1 if len(self.final) == 1 or not x["vertical"] else 2, self._cuadros_final, x["f"], m.group(1))

    @staticmethod
    def _letras(d):
        """[[desde, hasta]] donde el video ya lleva letras: la intro, sus textos y sus títulos (y los destellos, que lo tapan). En
        «titulos» DaVinci cuenta también las transiciones: esas no."""
        out = []
        for v in d.get("video") or []:
            ruta = str(v.get("ruta") or "").replace("\\", "/")
            if "intros_fotos" in ruta.split("/") or os.path.basename(ruta).upper().startswith(("TEXTO_", "DESTELLO")):
                out.append([float(v.get("t0") or 0), float(v.get("t1") or 0)])
        for t in d.get("titulos") or []:
            if not re.search(r"transition|fundido|disol|blur|cross|wipe", str(t.get("nombre") or ""), re.I):
                out.append([float(t.get("t0") or 0), float(t.get("t1") or 0)])
        return sorted(out)

    def _segundos_final(self, x):
        """([segundo], si se sabe que ninguno lleva letras) Dónde mirar el video terminado: el video en partes iguales y, de cada una,
        el medio de su plano más largo (lejos de cortes y fundidos). (24-dic, VISTO en unos XV: el cuadro de la intro ya traía «Mis
        XV años» y encima iba el nombre del evento) Ni la intro ni lo que tiene un título; sin su línea lista no se sabe dónde van."""
        lin, dur, letras = self.lineas.get(x["e"]) or {}, float(x.get("dur") or 0), self._con_letras.get(x["e"])
        n = CUADROS_FINAL + 3                          # tres de sobra: los que salgan borrosos o a oscuras no van
        if dur <= 3:
            return [], False
        if letras is None:
            return [dur * (i + 0.5) / n for i in range(n)], False

        def libre(a, b):                               # lo más largo de ese trozo sin letras (con lo que tardan en entrar y salir)
            sueltos = []
            for p, q in letras:
                if q + 0.4 > a and p - 0.4 < b:
                    sueltos.append((a, p - 0.4))
                    a = max(a, q + 0.4)
            return max(sueltos + [(a, b)], key=lambda z: z[1] - z[0])
        planos = [(c["a"], c["b"]) for c in lin.get("clips") or [] if c["p"] == 1 and not c["i"] and c["b"] < dur - 0.5]
        if len(planos) < CUADROS_FINAL:                # (el de dron: tres planos)
            planos = [(dur * i / (3 * n), dur * (i + 1) / (3 * n)) for i in range(3 * n - 2)]
        partes = {}
        for a, b in (libre(a, b) for a, b in planos):
            k = int(n * (a + b) / 2 / dur)
            if b - a >= 0.4 and (k not in partes or b - a > partes[k][0]):
                partes[k] = (b - a, (a + b) / 2)
        if not partes:
            return [dur * (i + 0.5) / n for i in range(n)], False
        return [partes[k][1] for k in sorted(partes)], True

    # lo que mejor abre el estreno, por este orden (el capítulo o lo que dice el nombre de la toma)
    PORTADA = (r"\bbes(?:o|an|a|ando)\b", r"\bvals\b|primer baile", r"\bvotos?\b|\banillos?\b", r"\bcorona|\btiara|\baltar\b")

    def _portada(self, etq, cuadros):
        """Cuál de esos [(imagen, segundo, peso)] va primero: el del beso, el vals o los votos si lo hay; si no, el de más detalle."""
        lin = self.lineas.get(etq) or {}
        vista, clips, caps = lin.get("vista") or [], lin.get("clips") or [], {c["k"]: c["t"] for c in lin.get("caps") or []}

        def dice(t):
            i = next((q[2] for q in vista if q[0] <= t < q[1]), -1)
            return "%s %s" % (caps.get(clips[i]["c"], ""), clips[i]["n"].replace("_", " ")) if 0 <= i < len(clips) else ""
        for patron in self.PORTADA:
            suyos = [k for k, (_j, t, _p) in enumerate(cuadros) if re.search(patron, dice(t), re.I)]
            if suyos:
                return max(suyos, key=lambda k: cuadros[k][2])
        return max(range(len(cuadros)), key=lambda k: cuadros[k][2])

    def _cuadros_final(self, serie, archivo, ruta):
        """Los cuadros del video YA terminado, leídos de tres en tres; se entregan juntos: mientras tanto la escena pasa los de sus
        tomas. `limpio` = ninguno lleva letras: encima puede ir el nombre del evento."""
        x = next((v for v in self.final if v["f"] == archivo), None)
        if not x or x["cuadros"] or not os.path.isfile(ruta):
            return
        self._ficha_final(serie, archivo, ruta)
        x = next((v for v in self.final if v["f"] == archivo), x)
        from concurrent.futures import ThreadPoolExecutor
        cuando, limpio = self._segundos_final(x)
        with ThreadPoolExecutor(3) as tres:
            sacados = [(j, t, os.path.getsize(j)) for j, t in zip(tres.map(lambda t: self._cuadro_exacto(ruta, t, LADO_FINAL), cuando), cuando) if j]
        if not sacados or serie != self._serie:
            return
        # un cuadro borroso (un título sobre el fondo desenfocado) o casi negro pesa muy poco: fuera; y de los demás, los nueve
        # con más detalle, en el orden del video desde el que abre el estreno
        medio = sorted(q[2] for q in sacados)[len(sacados) // 2]
        buenos = sorted(sorted((q for q in sacados if q[2] >= 0.45 * medio), key=lambda q: -q[2])[:CUADROS_FINAL], key=lambda q: q[1])
        k = self._portada(x["e"], buenos)
        cuadros = [self._url(j) for j, _t, _p in buenos[k:] + buenos[:k]]
        self.final = [dict(v, cuadros=cuadros, limpio=limpio) if v["f"] == archivo else v for v in self.final]
        self._manda(final=list(self.final))

    def _ficha_final(self, serie, archivo, ruta):
        """El tamaño y la duración que de verdad tiene el archivo que quedó."""
        r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height:format=duration", "-of", "json", ruta], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=30, creationflags=rutas.SIN_VENTANA)
        d = _json(r.stdout) or {}
        v, f = (d.get("streams") or [{}])[0], d.get("format") or {}
        if not v.get("width") or serie != self._serie:
            return
        ficha = {"ancho": int(v["width"]), "alto": int(v["height"]), "dur": round(float(f.get("duration") or 0), 1),
                 "vertical": int(v["height"]) > int(v["width"])}
        self.final = [dict(x, **ficha) if x["f"] == archivo else x for x in self.final]
        self._manda(final=list(self.final))

    POR_TEXTO = (("El juez mira las tomas elegidas", _juez_antes), ("El juez revisó antes de armar", _juez_reviso), ("Voces: ", _voces), ("REVISAR (IA) ", _rev_ia),
                 ("Orden del media pool leído", _crea), ("Plantilla de ", _editable), ("DaVinci se abre con su ventana", _abre),
                 ("el juez de cuadros", _juez_cuadros), ("el juez lleva ", _juez_lleva), ("el juez: lo que queda en duda", _repasa),
                 ("== Conectando con DaVinci", _conecta), ("== Armando timelines", _ya_abrio), ("== Formato vertical", _formato), ("Plantilla «", _plantilla),
                 ("plantilla: el juez (", _juez_vio), ("Nota del plan", _nota),
                 ("Media pool:", _pool), ("Escuchando ", _escucha),
                 ("escucha ", _oye),
                 ("plan de ", _plan), ("Render en dos partes", _en_partes), ("ritmo ", _ritmo), ("Intro «", _intro), ("Diseño sonoro:", _sonoro),
                 ("plantilla: intro «", _intro), ("plantilla: diseño sonoro (", _sonoro), ("plantilla: ", _pone), ("Final: fundido", _pone),
                 ("9:16: ", _pone), ("Overlays del pack", _pone), ("Efectos del pack: ", _pone),
                 ("SFX de emoción:", _emocion), ("== Revisión antes", _revisa), ("Antes del render:", _antes_render),
                 ("REVISAR (ANTES DEL RENDER)", _antes_render), ("Aviso: no pude revisar «", _sin_revisar),
                 ("Revisión antes del render en", _revision_fin), ("volumen ", _volumen), ("Audio masterizado:", _masterizado),
                 ("Imagen ", _imagen), ("Audio de ", _audio), ("Calidad de ", _calidad), ("Revision con IA de", _ia_final),
                 ("Revisión con IA de", _ia_final), ("OK ", _ok))

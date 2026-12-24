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
  juez      {l, i, de, seg, planos, malos, cambiados, motivos: [[motivo, cuántos]], nota}
  cuadros   [{id, a, t, n, v, q, u, m, d, tr}] los últimos cuadros que miró el juez (n = nota 1-10, u = su imagen; m, d y
            tr = el momento, los segundos y el mapa de su toma)
  cambios   [{id, l, s, c, v, a, t, ua, b, tb, ub}] lo que cambió (sale a@t, entra b@tb; ua/ub = sus imágenes)
  prepara   {archivos, carpetas: [{n, k, u: [imagen]}], conMeta, enFotos, enVideos, oye, van, claves}
  oyendo    {id, a, x, m, n, de, d: segundos, u: su imagen, onda: [0-1], voz: [0/1]} la toma que se escucha ahora, con el
            sonido que midió el análisis (un valor cada medio segundo) y dónde el oído oyó hablar
  frases    [{id, a, tipo, seg, x, u}] lo que alguien dice en una toma (la IA de DaVinci o Whisper), con su imagen
  lineas    {etiqueta: {nombre, vertical, dur, clips, caps, golpes, compases, bpm, cancion, alGolpe, onda, encima}}
              clips: [{p: pista, a, b: segundos, n: archivo, c: capítulo, v: en vivo, l: lento, f: foto, g: corte al golpe,
              x: lo que se ve en ella}]
              i = la intro ya hecha; vista: [[desde, hasta, clip]] lo que de verdad se ve (la pista de más arriba)
              encima (al quedar lista): {sfx: [{a, b, k, x}], trans: [[segundo, motivo]], titulos: [{a, b, x}], voces: [{a, b}],
              intro: {a, b, x}}
  fotos     {etiqueta: [imagen de cada clip en su segundo]}
  actual    la etiqueta de la línea que DaVinci llena; puestos = cuántos clips lleva
  hechos    [{id, x, a}] lo que se va poniendo encima, con su nombre (y su segundo, si lo dice)
  revisar   {videos: [{e: etiqueta, x: nombre, s: espera|mira|bien, huecos}], seg, bien, titulos}
  vistos    {etiqueta: [[segundo, bien, imagen]]} los cuadros que DaVinci entregó en la revisión
  render    {e: etiqueta, x, dur, p: 0-1, seg: lo que lleva ese video, hechos: [etiqueta]}
  master    [{id, e, x, antes, ahora, pa, pb, a: [...], b: [...]}] el volumen de cada video (LUFS por momento)
  pruebas   {archivo: {imagen, audio, nota, vistos, ia}} lo que pasó cada video terminado
  final     [{e, x, f: archivo, mb, dur, ancho, alto, fps, vertical, cuadros: [imagen], golpe}]
  totales   {juzgados, cambiados, planos, escuchados, videos}
  con       {m2825: bool, …} las mejoras de las escenas de hoy (23-dic) que están encendidas
  adelanto  true desde que el juez empieza antes de armar (el paso todavía dice «IA y oído»): la página enseña al juez
  juez      además: total, fuera, porque [[motivo, cuántos]] = TODO lo mirado en este armado; ti = el lugar de la toma en
            `dia`; videos [nombre] con vk = cuál se planea y vv = qué vuelta; piensa = hace el plan (no mira nada ahora)
  dia       {k: [letra del momento de cada video del evento, en su orden], g: [[momento, desde, cuántos]]}
  porToma   {b: [cuadros que pasan de cada toma], m: [los que no]}
  haciendo  {x: lo que hace DaVinci ahora mismo, l: el video, s: segundos que lleva} ({} = nada que decir)
  planea    el video cuyo plan se hace mientras la escena sigue con el de antes, ya armado ("" = ninguno)
  guion     {l, x, dur, caps: [{t, b, n, seg, v, u: [imagen]}]} cómo se cuenta el video, mientras su línea no está puesta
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
MEJORAS = (2825, 2826, 2827, 2828, 2829)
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
_META = re.compile(r"^Metadatos en DaVinci: (\d+) clips")
_PERSONAS = re.compile(r"^Personas \(IA de DaVinci\): la persona festejada sale en (\d+) fotos y (\d+) videos")
_ESCUCHA = re.compile(r"^Escuchando (\d+) videos con la IA de DaVinci")
_ESCUCHADOS = re.compile(r"^(\d+)/(\d+) escuchados")
_FRASE = re.compile(r"(VOTOS|DECLARACION|AMOR|XV|BRINDIS|PASTOR|DISCURSO) (\d+) s «([^»]*)»?")
_OYE = re.compile(r"^escucha (\d+)/(\d+) \| (.+)$")
_CLAVES = re.compile(r"^(\d+) frases clave marcadas")
_TOMA = re.compile(r"^toma (.+?) \| (sirve|fuera): (.*?)(?: \| (\{.*\}))?$")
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
_REV_TITULOS = re.compile(r"^Antes del render: «(.+?)»: (\d+) títulos? con su animación completa")
_REV_MAL = re.compile(r"^REVISAR \(ANTES DEL RENDER\) «(.+?)»: (\d+) planos?:")
_REV_SIN = re.compile(r"^Aviso: no pude revisar «(.+?)» antes del render")
_REV_DICE = re.compile(r"(\d+:\d\d) (.+?)(?=, \d+:\d\d |\. Quedan marcadores| …|$)")


def _dice(s, cuantos=2):
    """(23-dic, mejora 2819) «1:33 la misma toma 7 veces seguidas» de la línea REVISAR (ANTES DEL RENDER): los primeros."""
    try:
        import mejoras
        if not mejoras.activa(2819):
            return []
    except Exception:
        pass
    xs = _REV_DICE.findall(s.partition(": ")[2])
    return ["%s  %s" % (t, re.sub(r"^se ve mal: ", "", re.sub(r" \([^()]*\)$", "", q)).strip()) for t, q in xs[:cuantos]]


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
_ARROBA = re.compile(r"^@(juez videos|fase .*?) \| (.*)$")
_SIGUE = re.compile(r"^(.+?): sigue (.+?) \((\d+):(\d\d)\)")
_HECHO_EN = re.compile(r"^(.+?): (.+) en \d+:\d\d\.$")
_AVISO_PLANO = re.compile(r"^(?:(\d+):)?(\d+):(\d\d) (?:se ve mal: )?([^(]+?)(?: \(.*?(\w*)\)+)?$")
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


def _con(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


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


def dice_de(nombre):
    """Lo que se ve, tal como quedó escrito en el nombre del archivo («LA FESTEJADA … FRENTE AL ALTAR»), o ""."""
    partes = os.path.splitext(str(nombre or ""))[0].split(" - ")[1:]
    for p in partes:
        p = p.strip()
        if p and not re.match(r"(USAR|RECORTAR|BUENA|TOMA MALA|REPETIDA)\b", p):
            return p[:1].upper() + p[1:].lower()
    return ""


def _tramos(mapa):
    """«b12.M4.b24» -> [[letra, desde, ancho]] en partes de la toma (0-1), lo seguido de lo mismo junto."""
    crudo = [(x[0], int(x[1:])) for x in (mapa or "").split(".") if re.match(r"^[A-Za-z]\d+$", x)]
    total, a, out = float(sum(n for _l, n in crudo)), 0, []
    for letra, n in crudo:
        if out and out[-1][0] == letra:
            out[-1][2] += n / total
        else:
            out.append([letra, a / total, n / total])
        a += n
    return [[x[0], round(x[1], 4), round(x[2], 4)] for x in out]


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
        self._serie = 0               # sube con cada trabajo: lo que quedaba en la cola del de antes se tira
        self._candado = threading.Lock()
        self._fallos = set()
        self._cero()

    def _cero(self):
        self.juez = {}
        self.cuadros, self.cambios, self.frases, self.fichas = [], [], [], []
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
        self.render = {}
        self._desde_render = {}
        self.master, self.pruebas, self.final = [], {}, []
        self.totales = {}
        self._id = 0
        self._ult_cambio = set()
        self._ult_toma = {}
        self._franjas = {}            # (mejora 2853) etiqueta -> {clip: [zoom, pan, tilt, ancho, alto]} de un 9:16
        self._rutas_antes = {}        # etiqueta -> [(ruta, tipo, segundo)] de los clips cuya imagen ya se tiene
        self.editado = False
        self._entregado = 0.0
        self._es_toma = {}            # archivo -> si está en material.json
        self.con = {"m%d" % n: _mejora(n) for n in MEJORAS}
        self.adelanto = False
        self._porque, self._total, self._fuera = {}, 0, 0      # todo lo que miró el juez en este armado
        self._visto_juez = 0          # …contado aquí: lo que dice el registro cada 20 s puede ir por delante
        self._de = ""                 # «VERTICAL »: el ritmo y la cuenta del vertical llegan como los de «1min»
        self.al_ritmo = {}            # etiqueta -> los cortes que caen al ritmo, los que cuenta el armado
        self._lugar, self._pasan, self._no = {}, [], []        # el sitio de cada toma en el día y sus cuadros
        self._marcado = {}            # archivo -> [cuadros que pasan, los que no], antes de saber su sitio
        self.haciendo, self.guion, self._que = {}, {}, ""
        self.planea = ""              # el video cuyo plan se hace, mientras en la escena sigue el de antes, ya armado
        self._pedidas = set()         # {(etiqueta, plano)} las imágenes que se adelantaron en la fila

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
        if c == "t" and s.startswith("toma "):
            return self._toma(s)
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
        f = next((x for x in self.fichas if x["a"] == a), {})
        if self.con["m2825"]:
            self._cuenta_juez([[a, t, d.get("n") or 0, d.get("v") or ""]] + [x for x in d.get("o") or [] if len(x) >= 4])
        c = {"m": COMO_CARPETA.get(momento_de(a), momento_de(a)), "d": f.get("d") or 0, "tr": f.get("t") or [],
             "id": self._siguiente(), "a": a, "t": t, "n": int(d.get("n") or 0), "v": str(d.get("v") or ""),
             "q": str(d.get("q") or ""), "u": self._url_nueva(d.get("j"))}
        self.cuadros = (self.cuadros + [c])[-18:]
        if d.get("de"):
            self.juez = dict(self.juez, i=int(d.get("i") or 0), de=int(d["de"]))
        self.juez.pop("piensa", None)
        self._manda(fase="juez", juez=dict(self.juez, **self._marcador(a)), cuadros=list(self.cuadros),
                    **({"porToma": {"b": self._pasan, "m": self._no}} if self._lugar else {}))
        if not c["u"]:
            self._pide(1, self._cuadro_juez, c["id"], a, t)

    # (23-dic, mejora 2825; VISTO en la boda 62: el juez miró 4.788 cuadros en 68 minutos y la página no decía cuántos, ni
    # cuántos dejaba fuera, ni de qué video) la cuenta es de TODOS: los del segundo que no se enseñan vienen en «o»
    def _cuenta_juez(self, cuadros):
        for a, _t, n, v in cuadros:
            malo = int(n) <= NOTA_MALA
            self._visto_juez += 1
            self._total = max(self._total, self._visto_juez)
            if malo:
                self._fuera += 1
                v = str(v) if v and v != "ok" else "floja"
                self._porque[v] = self._porque.get(v, 0) + 1
            self._marcado.setdefault(a, [0, 0])[malo] += 1
            i = self._lugar.get(a)
            if i is not None:
                (self._no if malo else self._pasan)[i] += 1
        if not self._lugar:
            self._dia()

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

    def _marcador(self, a=""):
        if not self.con["m2825"] or not (self._total or self.juez.get("videos")):
            return {}
        return {"total": self._total, "fuera": self._fuera, "ti": self._lugar.get(a, -1),
                "porque": sorted(self._porque.items(), key=lambda x: -x[1])[:4]}

    ORDEN_DIA = ("PREPARATIVOS", "MAQUILLAJE", "CEREMONIA", "IGLESIA", "CIVIL", "SESION", "SESIÓN", "FIESTA")

    def _dia(self):
        """Las tomas del evento, por momentos y en su orden: el sitio de cada una en el mapa del juez."""
        suyos = {}
        for n, (ruta, tipo) in sorted((getattr(self.v, "_rutas_mat", {}) or {}).items()):
            if tipo != "foto":
                suyos.setdefault(ruta, []).append(n)
        filas = []
        for ruta, nombres in suyos.items():
            de = os.path.basename(ruta)
            m = momento_de(de) or next((momento_de(n) for n in nombres if momento_de(n)), "")
            m = COMO_CARPETA.get(m, m)
            num = re.search(r"\b(\d{3,4})\b", de)
            filas.append((self.ORDEN_DIA.index(m) if m in self.ORDEN_DIA else 9, int(num.group(1)) if num else 0, de, m, set(nombres) | {de}))
        if len(filas) < 6:
            return
        filas.sort(key=lambda x: x[:3])
        grupos = []
        for i, f in enumerate(filas):
            if not grupos or grupos[-1][0] != f[3]:
                grupos.append([f[3], i, 0])
            grupos[-1][2] += 1
            for n in f[4]:
                self._lugar[n] = i
        self._pasan, self._no = [0] * len(filas), [0] * len(filas)
        for a, (b, m) in self._marcado.items():
            if a in self._lugar:
                self._pasan[self._lugar[a]] += b
                self._no[self._lugar[a]] += m
        self._manda(dia={"n": len(filas), "g": grupos}, porToma={"b": self._pasan, "m": self._no})

    def _juez_antes(self, _s):
        """«El juez mira las tomas elegidas mientras DaVinci abre…»: desde aquí y hasta que DaVinci se conecta."""
        if self.con["m2825"]:
            self.adelanto = True
            self.juez = {"piensa": 1}
            self._manda(adelanto=True, fase="juez", juez=dict(self.juez))

    def _juez_reviso(self, s):
        m = _JUEZ_REVISO.match(s)
        if m and self.con["m2825"]:                      # (en la boda 62 el final decía 45 cuadros: faltaban estos 4.788)
            self._suma("juzgados", int(m.group(1)))
            self.juez = {k: v for k, v in self.juez.items() if k not in ("videos", "piensa")}
            self._manda(juez=dict(self.juez, **self._marcador()), totales=dict(self.totales))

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
        if m.group(1).startswith("fase "):               # lo que DaVinci empieza a hacer con ese video
            if self.con["m2826"]:
                self._hace_ahora(m.group(2), m.group(1)[5:], 0)
            return
        d = _json(m.group(2))
        if d and self.con["m2825"]:
            self.juez = {k: v for k, v in self.juez.items() if k in ("vk", "vv", "videos")}
            if not self._lugar:
                self._dia()
            self.juez.update(videos=[str(x) for x in d.get("todos") or []], vk=int(d.get("k") or 0), vv=int(d.get("v") or 1), piensa=1)
            self._manda(fase="juez", juez=dict(self.juez, **self._marcador()))

    # (23-dic, mejora 2826; VISTO en la boda 62, de 11:45:45 a 11:50:52: DaVinci encuadraba a quien habla y la página
    # enseñaba «Cada toma a su carpeta», quieta, cinco minutos)
    def _hace_ahora(self, que, video="", seg=0):
        import progreso
        self._que = str(que or "").strip()                # como lo dice el armado: con eso se sabe cuándo acaba
        que = progreso.fase_clara(self._que)              # (y como se lee: lo mismo que la línea de arriba)
        self.haciendo = {"id": self._siguiente(), "x": que[:1].upper() + que[1:], "l": self._corto(video) if video else "", "s": seg} if que else {}
        self._manda(haciendo=self.haciendo)

    def _sigue(self, s):
        m = _SIGUE.match(s)
        if m:
            x, seg = m.group(2).strip(), int(m.group(3)) * 60 + int(m.group(4))
            self._hace_ahora(x, m.group(1).strip(), seg)     # (aunque sea lo mismo: lo que lleva, puesto en hora)
        else:                                            # acabó ESO (si ya empezó otra cosa, se queda la nueva)
            m = _HECHO_EN.match(s)
            if m and m.group(2).lower() == self._que.lower():
                self._hace_ahora("")

    def _guion(self, linea, caps):
        """Los capítulos del video que se arma, con sus tomas de verdad, mientras su línea no está puesta."""
        self.guion = {"l": linea, "x": self._corto(linea), "dur": round(sum(float(c.get("seg") or 0) for c in caps), 1),
                      "caps": [{"t": str(c.get("t") or ""), "b": str(c.get("b") or c.get("a") or ""), "n": int(c.get("n") or 0),
                                "seg": round(float(c.get("seg") or 0), 1), "v": bool(c.get("vivo")), "u": []} for c in caps[:40]]}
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
        mirados = int(m.group(1))
        self.juez = dict(self.juez, mirados=mirados, seg=int(m.group(2) or 0), sabidos=int(m.group(3) or 0), repasa=0)
        self._suma("juzgados", mirados)
        self._manda(juez=dict(self.juez), totales=dict(self.totales))

    def _juez_vio(self, s):
        m = _JUEZ_VIO.match(s)
        if not m:
            return
        motivos = [[x.group(1).strip(), int(x.group(2))] for x in re.finditer(r"([a-zñáéíóú ]+?) (\d+)(?=,|$)", m.group(4).split(";")[0])]
        cambiados = sum(int(x) for x in re.findall(r"(\d+) (?:cambiados?|a otr[oa]|tapados?)", m.group(5)))
        de = "" if m.group(1) == "plantilla" else self._de + m.group(1)
        self.juez = dict(self.juez, l=m.group(1), planos=int(m.group(3)), malos=int(m.group(2)), cambiados=cambiados, motivos=motivos,
                         x=self._dicho(de) if de and self.con["m2825"] else "")
        clave = "cambiados|" + m.group(1)
        if self._ult_toma.get(clave) != cambiados:         # la segunda vuelta del mismo plan no se cuenta otra vez
            self._ult_toma[clave] = cambiados
            self._suma("cambiados", cambiados)
        # (23-dic; VISTO al volver a armar un evento ya mirado: dos minutos con el muro de antes, «VIDEO HORIZONTAL 0…OS SENTADOS
        # EN MES») sin un cuadro nuevo que enseñar, lo que el juez encontró en el plan
        solo = self.con["m2825"] and not self.lineas and not self.prepara.get("carpetas") and not self.editado
        self._manda(juez=dict(self.juez), totales=dict(self.totales), **({"fase": "juez"} if solo else {}))

    def _nota(self, s):
        m = _NOTA.match(s)
        if m:
            self.juez = dict(self.juez, nota=int(m.group(2)))
            self._manda(juez=dict(self.juez))

    # ---------------------------------------------------------------- DAVINCI SE PREPARA Y ESCUCHA
    def _toma(self, s):
        m = _TOMA.match(s)
        d = _json(m.group(4)) if m and m.group(4) else None
        if not d or m.group(2) != "sirve" or not d.get("m"):
            return
        a = m.group(1)
        f = {"a": a, "x": dice_de(a), "m": momento_de(a), "d": float(d.get("d") or 0), "t": _tramos(d["m"]),
             "bueno": re.sub(r" \(fuera:.*", "", m.group(3))}
        self.fichas = [x for x in self.fichas if x["a"] != a] + [f]       # se mandan juntas al preparar DaVinci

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
        self.prepara = dict(self.prepara, archivos=int(m.group(1)), abre=0,
                            carpetas=[{"n": c, "k": len(van.get(c) or []), "u": antes.get(c) or []} for c in carpetas])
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

    def _meta(self, s):
        m = _META.match(s)
        if m:
            self.prepara = dict(self.prepara, conMeta=int(m.group(1)))
            self._manda(prepara=dict(self.prepara))

    def _personas(self, s):
        m = _PERSONAS.match(s)
        if m:
            self.prepara = dict(self.prepara, enFotos=int(m.group(1)), enVideos=int(m.group(2)))
            self._manda(prepara=dict(self.prepara))

    def _escucha(self, s):
        m = _ESCUCHA.match(s)
        if m:
            self.prepara = dict(self.prepara, oye=int(m.group(1)), van=0)
            self._suma("escuchados", int(m.group(1)))
            self._manda(fase="prepara", prepara=dict(self.prepara), totales=dict(self.totales))

    def _oye(self, s):
        m = _OYE.match(s)
        if not m:
            return
        a, n, de = m.group(3), int(m.group(1)), int(m.group(2))
        self.prepara = dict(self.prepara, van=n - 1, oye=de)
        self.oyendo = {"id": self._siguiente(), "a": a, "x": dice_de(a), "m": momento_de(a), "n": n, "de": de, "d": 0, "u": "",
                       "onda": [], "voz": []}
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
            self.oyendo = dict(self.oyendo, d=round(dur, 1), u=self._cuadro(ruta, tipo, None), onda=onda, voz=voz)
            self._manda(oyendo=dict(self.oyendo))
        u = self._cuadro(ruta, tipo, self._donde_habla(habla, dur))
        if serie == self._serie and ident == self.oyendo.get("id") and (u or not self.oyendo.get("u")):
            self.oyendo = dict(self.oyendo, d=round(dur, 1), u=u, onda=onda, voz=voz)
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
        for tipo, seg, x in _FRASE.findall(s[m.end():]):
            if len(x) >= 38 and " " in x:                # el registro la corta a 40 letras: hasta su última palabra entera
                x = x[:x.rindex(" ")].rstrip(" ,;:") + "…"
            if len(x.strip()) >= 4:
                self.frases = (self.frases + [{"id": self._siguiente(), "a": m.group(1), "tipo": tipo, "seg": int(seg),
                                               "x": x.strip(), "u": self.oyendo.get("u") if self.oyendo.get("a") == m.group(1) else ""}])[-30:]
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
        self._planea(None)

    def _planea(self, nombre):
        """Se hace el plan de otro video y en la escena sigue el de antes, ya armado: se dice cuál viene."""
        if nombre is None:
            pg = getattr(self.v, "_progreso", None)
            nombre = pg._armando() if pg is not None else ""
        actual = (self.lineas.get(self.actual) or {}).get("nombre") or ""
        nombre = "" if not self.actual or nombre == actual else nombre
        if self.con["m2826"] and nombre != self.planea:
            self.planea = nombre
            self._manda(planea=nombre)

    def _plantilla(self, s):
        m = re.match(r"^Plantilla «(.+?)»: ", s)
        if m and self.actual:
            self._de = ""
            self._planea(self._corto(m.group(1)))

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
        if final:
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
        if not final:                                    # (al quedar listo no: el plan del que sigue ya pudo empezar)
            self.planea = ""
        # lo que ya se sepa de cada toma, al momento (las mismas imágenes de antes para las tomas que no cambiaron)
        previas = dict(zip([(a, round(t, 1)) for a, _k, t in self._rutas_antes.get(etq) or []], self.fotos.get(etq) or []))
        self.fotos = dict(self.fotos)
        self.fotos[etq] = [previas.get((a, round(t, 1)), "") for a, _k, t in archivos]
        self._rutas_antes[etq] = archivos
        self._franjas[etq] = self._sus_franjas(d, clips) if final and self._es_vertical(d, linea) and _con(2853) else {}
        self._manda(fase="linea", actual=etq, puestos=self.puestos, hechos=list(self.hechos), planea=self.planea,
                    **{"lineas/" + etq: esta, "fotos/" + etq: self.fotos[etq]})
        if musica and not esta["onda"]:
            self._pide(1, self._onda, etq, musica, dur)
        for i, (a, tipo, t) in enumerate(archivos):
            if not self.fotos[etq][i] or i in (self._franjas.get(etq) or ()):
                self._pide(3, self._foto_clip, etq, i, a, tipo, t)
        if final:
            self._suma("planos", len(clips))
            self._manda(totales=dict(self.totales))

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
                          "i": intro, "x": dice_de(nombre)})
            archivos.append((ruta, "foto" if foto else "video", src + (0.6 * src_dur if clips[-1]["i"] else min(0.2, 0.2 * src_dur))))
        if clips and all(c["c"] == -1 for c in clips):
            self._cap_por_tiempo(clips, linea)
        return clips, archivos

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
        """[{t: título, x: de qué, a, b: segundos, v: en vivo}] con lo que de verdad ocupa cada capítulo."""
        out = []
        for i, c in enumerate(self.capitulos.get(linea) or []):
            suyos = [x for x in clips if x["c"] == i]
            if suyos:
                out.append({"t": str(c.get("t") or ""), "x": str(c.get("b") or c.get("a") or ""), "k": i, "v": bool(c.get("vivo")),
                            "a": min(x["a"] for x in suyos), "b": max(x["b"] for x in suyos)})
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
        # (23-dic, mejora 2828; VISTO en la boda 62: al renderizar el minuto 11:42 salía la iglesia desde el dron y ahí va la
        # novia) lo pedido con el plan se guardaba en el lugar «i» de la línea ya lista, que tiene otros clips en ese lugar
        suyos = self._rutas_antes.get(etq) or []
        if self.con["m2828"] and (i >= len(suyos) or tuple(suyos[i]) != (ruta, tipo, t)):
            return
        if etq != self.actual and not tarde:              # ya se arma otra (un video largo pide 300): esa va primero
            return self._pide(5, self._foto_clip, etq, i, ruta, tipo, t, True)
        u = self._cuadro(ruta, tipo, t)
        if u and i in (self._franjas.get(etq) or ()):
            u = self._en_su_franja(ruta, tipo, t, self._franjas[etq][i]) or u
        if not u or serie != self._serie:
            return
        fotos = list(self.fotos.get(etq) or [])
        if i < len(fotos):
            fotos[i] = u
            self.fotos = dict(self.fotos)
            self.fotos[etq] = fotos
            ahora = time.monotonic()
            # juntas, no de una en una: cada entrega hace que todos los clips miren si la suya cambió
            if ahora - self._entregado > 0.45 or not any(x[3] == self._foto_clip for x in list(self._cola.queue)):
                self._entregado = ahora
                self._manda(**{"fotos/" + etq: fotos})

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
        """Lo que lleva encima la línea ya puesta: sonidos, transiciones, títulos, voces y la intro, con su segundo."""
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
        intro = next((v for v in d.get("video") or []
                      if os.path.basename(os.path.dirname(v.get("ruta") or "")) == "intros_fotos"), None)
        return {"sfx": sorted(sfx, key=lambda x: x["a"]), "voces": voces,
                "trans": [[round(float(x[0]), 2), str(x[1] if len(x) > 1 else "")] for x in d.get("transiciones") or []],
                "titulos": [{"a": x.get("t0"), "b": x.get("t1"), "x": str(x.get("nombre") or "")} for x in d.get("titulos") or []],
                "intro": {"a": intro["t0"], "b": intro["t1"]} if intro else None}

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
                                        "huecos": 0} for i, x in enumerate(lineas)], "seg": 0, "bien": ""}
            self._manda(revisar=dict(self.revisar))

    def _antes_render(self, s):
        m, h, t = _REV_BIEN.match(s) or _REV_MAL.match(s), _REV_HUECOS.match(s), _REV_TITULOS.match(s)
        if t and self.revisar:
            self.revisar = dict(self.revisar, titulos=(self.revisar.get("titulos") or 0) + int(t.group(2)))
            return self._manda(revisar=dict(self.revisar))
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
                if v["malos"] and self.con["m2827"]:
                    v["avisos"] = self._planos_mal(etq, _avisos(s[m.end():]))
                v["dice"] = _dice(s) if v["malos"] else []       # (mejora 2819) qué es y en qué minuto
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
            self.revisar = dict(self.revisar, seg=int(m.group(1)), bien=m.group(2),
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
            return self._renderiza(int(m.group(1)), m.group(2))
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

    def _renderiza(self, seg, texto):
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
        self._desde_render.setdefault(va, seg)
        if pct == 0:
            self._desde_render[va] = seg
        x = self.lineas.get(va) or {}
        self.render = {"e": va, "x": x.get("nombre") or self._corto(va), "dur": x.get("dur") or 0, "p": pct / 100.0,
                       "seg": seg - self._desde_render[va], "hechos": hechos}
        t = pct / 100.0 * (x.get("dur") or 0)
        self._ya(va, [v[2] for v in x.get("vista") or [] if v[1] > t][:4])        # el cuadro que sale y los tres que siguen
        self._manda(render=dict(self.render))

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
        linea, ruta, mb = m.group(1), m.group(2), int(m.group(3))
        etq = rutas.etiqueta_de(linea)
        x = self.lineas.get(etq) or {}
        self.final = self.final + [{"e": etq, "x": self._corto(linea), "f": os.path.basename(ruta), "r": ruta, "mb": mb,
                                    "dur": x.get("dur") or 0, "ancho": x.get("ancho") or 0, "alto": x.get("alto") or 0,
                                    "fps": x.get("fps") or 0, "vertical": bool(x.get("vertical")), "cuadros": [],
                                    "golpe": round(60.0 / x["bpm"], 3) if x.get("bpm") else 0}]
        self._suma("videos", 1)
        if self.con["m2828"] and self.render:            # (23-dic; VISTO: quince segundos con «29:24 · faltan unos segundos» y
            hechos = list(self.render.get("hechos") or [])      # los siete videos ya en su carpeta)
            hechos += [] if etq in hechos else [etq]
            self.render = dict(self.render, hechos=hechos, **({"p": 1.0} if self.render.get("e") == etq else {}))
            self._manda(render=dict(self.render))
        self._manda(final=list(self.final), totales=dict(self.totales))
        if len(self.final) == 1:                         # (esto corre en el hilo de la ventana: el nombre se lee aquí y se dibuja allá)
            try:
                self._pide(4, self._hace_rotulo, str(self.v.trabajo_qml.raiz.property("evento") or ""))
            except Exception:
                pass

    def _hace_rotulo(self, serie, texto):
        """El nombre del evento en letra de invitación, para el final («MIS XV» -> «Mis XV»), en una imagen: cargar esa letra en la
        ventana la paraba 50 ms justo al celebrar (24-dic, MEDIDO). QRawFont la lee del archivo sin tocar las de la ventana."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QRawFont
        chicas = ("de", "del", "la", "las", "los", "y", "e")
        texto = " ".join(w.upper() if re.fullmatch(r"[xvi]+", w) else w if i and w in chicas else w[:1].upper() + w[1:]
                         for i, w in enumerate(texto.lower().split()))
        f = QRawFont(os.path.join(rutas.FUENTES, "GreatVibes-Regular.ttf"), 124.0)
        gs = f.glyphIndexesForString(texto) if f.isValid() and texto else []
        if not gs or 0 in gs:                            # (una letra que esta fuente no trae: sin el rótulo)
            return
        camino, x = QPainterPath(), 0.0
        for g, a in zip(gs, f.advancesForGlyphIndexes(gs)):
            camino.addPath(f.pathForGlyph(g).translated(x, 0.0))
            x += a.x()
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
        ruta = os.path.join(miniaturas.carpeta(), "rotulo_%d.png" % (abs(hash(texto)) % 10 ** 9))
        if im.save(ruta, "PNG") and serie == self._serie:
            self._manda(rotulo={"u": self._url(ruta), "w": im.width() / 2.0, "h": im.height() / 2.0, "b": (4.0 - r.y()) / 2.0})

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
                                      "pa": d.get("pa"), "pb": d.get("pb"), "a": d.get("a") or [], "b": d["b"]}]
        self._manda(master=list(self.master))

    def _masterizado(self, s):
        m = _MASTER.match(s)
        if not m:
            return
        if not any(x["f"] == m.group(1) for x in self.master):        # sin la curva: los números, que también son reales
            x = self._de_archivo(m.group(1))
            self.master = self.master + [{"id": self._siguiente(), "e": x.get("e") or "", "f": m.group(1), "x": x.get("x") or
                                          os.path.splitext(m.group(1))[0], "antes": float(m.group(2)), "ahora": float(m.group(4)),
                                          "pa": float(m.group(3)), "pb": float(m.group(5)), "a": [], "b": []}]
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
            self._prueba(m.group(1), nota=int(m.group(2)), vistos=int(m.group(3)))

    def _ia_final(self, s):
        m = _IA_FINAL.match(s)
        if m:
            self._prueba(m.group(1), ia=m.group(2), iaVistos=int(m.group(3)))

    def _rev_ia(self, s):
        """«REVISAR (IA) VIDEO.mov: 15:49 algo delante, …»: los planos que la última revisión pide mirar."""
        m = _REV_IA.match(s) if self.con["m2828"] else None
        if m:
            self._prueba(m.group(1), porMirar=_avisos(m.group(2))[:8])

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

    def _segundos_final(self, x):
        """Dónde mirar el video terminado: el video en partes iguales y, de cada una, el medio de su plano más largo (lejos
        de cortes y fundidos); la intro ya hecha, cuando se abre entera. Sin su línea, repartidos a lo largo."""
        lin, dur = self.lineas.get(x["e"]) or {}, float(x.get("dur") or 0)
        n = CUADROS_FINAL + 3                          # tres de sobra: los que salgan borrosos o a oscuras no van
        clips = [c for c in lin.get("clips") or [] if (c["p"] == 1 or c["i"]) and c["b"] < dur - 0.5 and c["b"] - c["a"] >= 0.5]
        if len(clips) < CUADROS_FINAL:
            return [dur * (i + 0.5) / n for i in range(n)] if dur > 3 else []
        partes = {}
        for c in clips:
            t = c["a"] + (0.6 if c["i"] else 0.5) * (c["b"] - c["a"])
            k = int(n * t / dur)
            if k not in partes or c["b"] - c["a"] > partes[k][0]:
                partes[k] = (c["b"] - c["a"], t)
        return [partes[k][1] for k in sorted(partes)]

    def _cuadros_final(self, serie, archivo, ruta):
        """Los cuadros del video YA terminado (con su intro, sus títulos y sus efectos), leídos de tres en tres; se entregan
        juntos: mientras tanto la escena pasa los de sus tomas."""
        x = next((v for v in self.final if v["f"] == archivo), None)
        if not x or x["cuadros"] or not os.path.isfile(ruta):
            return
        self._ficha_final(serie, archivo, ruta)
        x = next((v for v in self.final if v["f"] == archivo), x)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as tres:
            jpgs = [j for j in tres.map(lambda t: self._cuadro_exacto(ruta, t, LADO_FINAL), self._segundos_final(x)) if j]
        if not jpgs or serie != self._serie:
            return
        # un cuadro borroso (un título sobre el fondo desenfocado) o casi negro pesa muy poco: fuera; y de los demás, los nueve
        # con más detalle, en el orden del video
        pesos = {j: os.path.getsize(j) for j in jpgs}
        medio = sorted(pesos.values())[len(pesos) // 2]
        buenos = sorted((j for j in jpgs if pesos[j] >= 0.45 * medio), key=lambda j: -pesos[j])[:CUADROS_FINAL]
        cuadros = [self._url(j) for j in jpgs if j in buenos]
        self.final = [dict(v, cuadros=cuadros) if v["f"] == archivo else v for v in self.final]
        self._manda(final=list(self.final))

    def _ficha_final(self, serie, archivo, ruta):
        """El tamaño, los cuadros por segundo y la duración que de verdad tiene el archivo que quedó."""
        r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,avg_frame_rate:format=duration,size", "-of", "json", ruta], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=30, creationflags=rutas.SIN_VENTANA)
        d = _json(r.stdout) or {}
        v, f = (d.get("streams") or [{}])[0], d.get("format") or {}
        if not v.get("width") or serie != self._serie:
            return
        n, _s, k = str(v.get("avg_frame_rate") or "0/1").partition("/")
        ficha = {"ancho": int(v["width"]), "alto": int(v["height"]), "fps": round(float(n or 0) / max(1.0, float(k or 1)), 2),
                 "dur": round(float(f.get("duration") or 0), 1), "mb": int(round(float(f.get("size") or 0) / 1048576.0)),
                 "vertical": int(v["height"]) > int(v["width"])}
        self.final = [dict(x, **ficha) if x["f"] == archivo else x for x in self.final]
        self._manda(final=list(self.final))

    def _suma(self, clave, n):
        self.totales = dict(self.totales)
        self.totales[clave] = self.totales.get(clave, 0) + n

    POR_TEXTO = (("El juez mira las tomas elegidas", _juez_antes), ("El juez revisó antes de armar", _juez_reviso), ("Voces: ", _voces), ("REVISAR (IA) ", _rev_ia),
                 ("el juez de cuadros", _juez_cuadros), ("el juez lleva ", _juez_lleva), ("el juez: lo que queda en duda", _repasa),
                 ("== Conectando con DaVinci", _conecta), ("== Armando timelines", _ya_abrio), ("== Formato vertical", _formato), ("Plantilla «", _plantilla),
                 ("plantilla: el juez (", _juez_vio), ("Nota del plan", _nota),
                 ("Media pool:", _pool), ("Metadatos en DaVinci", _meta), ("Personas (IA", _personas), ("Escuchando ", _escucha),
                 ("escucha ", _oye),
                 ("plan de ", _plan), ("Render en dos partes", _en_partes), ("ritmo ", _ritmo), ("Intro «", _intro), ("Diseño sonoro:", _sonoro),
                 ("plantilla: intro «", _intro), ("plantilla: diseño sonoro (", _sonoro), ("plantilla: ", _pone), ("Final: fundido", _pone),
                 ("9:16: ", _pone), ("Overlays del pack", _pone), ("Efectos del pack: ", _pone),
                 ("SFX de emoción:", _emocion), ("== Revisión antes", _revisa), ("Antes del render:", _antes_render),
                 ("REVISAR (ANTES DEL RENDER)", _antes_render), ("Aviso: no pude revisar «", _sin_revisar),
                 ("Revisión antes del render en", _revision_fin), ("volumen ", _volumen), ("Audio masterizado:", _masterizado),
                 ("Imagen ", _imagen), ("Audio de ", _audio), ("Calidad de ", _calidad), ("Revision con IA de", _ia_final),
                 ("Revisión con IA de", _ia_final), ("OK ", _ok))

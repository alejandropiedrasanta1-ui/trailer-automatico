# -*- coding: utf-8 -*-
"""
progreso.py - (23-nov) Lo que lleva cada paso, lo que falta y lo que esta haciendo ahora (pantalla de trabajo).

La persona (23-nov): «mejora el proceso, ya que se mantiene el tiempo igual y no sé si está avanzando... que indique
el proceso de cada paso». VISTO en su registro (boda de 654 archivos sin analizar, 20:07-20:27): las personas, la IA y
el oido tardaron 15 min y en todo ese rato la barra se quedo en 11 % (solo contaba «  N/M  archivo»), «faltan X min»
casi no cambiaba (salia de ese 11 %) y la linea de lo que hacia estaba oculta mientras trabaja.

Sin Qt (se prueba repitiendo un registro real con sus horas): lee lo mismo que va al registro (linea) y el avance del
motor (avance), y estado(t) da:
  - cada paso: hecho / activo / pendiente, un detalle corto («40 de 57», «62 %»), su avance (0-1; -1 = sin cuenta),
    desde cuando corre (la ventana cuenta los segundos) o cuanto tardo;
  - el avance de todo (0-1) POR TIEMPO: cada paso pesa lo que se estima que tarda (motor.estimar_partes);
  - lo que falta: lo que le queda al paso de ahora, a la velocidad a la que de verdad va, mas lo estimado de los que
    vienen; la hora de fin se suaviza (no salta con cada linea);
  - «ahora»: lo que esta haciendo, en una linea.
"""
import json
import math
import re
import time

MIN_EST = 20.0                # ningun paso que de verdad corre se estima en menos (los de 0 s: material ya analizado)
SUAVE_S = 20.0                # la hora de fin se acerca a la nueva en ~20 s (no salta de minuto en minuto)
EST_VERTICAL_SOLO = 150.0     # el vertical de 1 min que se agrega solo (23-nov, medido: 213 s con su analisis; 91 s eran
#                               «Terminando de reconocer a las personas»)
EST_PLANTILLA = 26.0          # cada plantilla de referencia (23-nov, medido: 4 en 104 s)
DUR_DEFECTO = 180.0           # s de video de una version sin duracion conocida (una plantilla)
_CUENTA = re.compile(r"^\s*(\d+)/(\d+)\s+(\S.*)$")                                   # «  605/654  DSC_4998.MP4»
_PISTA = re.compile(r"^\s*(personas|IA revisión|IA detalle|IA fin|IA lenta|IA|oído)\s+(\d+)/(\d+)\b\s*(.*)$")   # «  IA 10/57  X.MP4: ...»
_LISTA = re.compile(r"^(.*?) lista: \d+ (?:clips|planos)")                         # «... 1 MIN lista: 58 clips»
_RENDER = re.compile(r"^\s*(?:\d+ s\s+)?(.+?) (\w+) (\d+)%\s*$")                   # «  95 s  1min Rendering 45%»
_ESTADOS_RENDER = ("Rendering", "Complete", "Ready", "Queued", "Failed", "Cancelled")
_FONDO_LISTO = re.compile(r" Ready for background render( \d+%)\s*$", re.I)       # DaVinci 21: en la cola de fondo
_FONDO_ESTADO = re.compile(r" Background Render (\w+)( \d+%)\s*$", re.I)        # «… Background Render Cancelled 0%»
_FASE = re.compile(r"^\s*@fase (.*?) \|\s?(.*)$")                                 # (2826) build_trailers: lo que empieza a hacer DaVinci
_FASE_FIN = re.compile(r"^\s*\S.*?: (.+) en \d+:\d\d\.$")
_OTRA_VEZ = ("Material YA ANALIZADO", "Recuperé el análisis", "== Analizando material", "Clasificacion automatica", "Momento de cada archivo",
             "Viendo cada toma con la IA", "== Plan previo", "== Formato vertical", "== Conectando con DaVinci", "Abriendo el proyecto",
             "== Armando timelines", "Archivos reenlazados", "Media pool: ", "Metadatos en DaVinci", "DaVinci contestó")
# (28-dic, la persona: «si hay metadatos ya no debe analizar») lo que se dice al abrir lo ya analizado sonaba a analizarlo otra vez
_YA_VISTO = ("Revisando fotos y videos", "Reconociendo a las personas", "Ordenando por momentos", "La IA mira cada toma", "La IA vio qué pasa en cada toma")
_FIN_JOB = re.compile(r"^(.+?): (Complete|Failed|Cancelled)\s")                    # «… 3 MIN: Complete  C:\…»
_VIDEO = re.compile(r"\.(mp4|mov|mxf|m4v|avi|mts|m2ts|mkv|insv|lrv|3gp|webm)\b", re.I)
# «IA y oído»: tres pistas a la vez; lo que pesa cada una (medido 23-nov, boda de 654 archivos: 265 / 850 / 713 s)
# (2-dic) «detalle»: Florence-2 + Qwen3 + X-CLIP (analizar_material._Detalle; medido 2-dic, boda de 394 fotos: 302 s)
# (8-dic) «fin»: la IA grande mira cada toma de principio a fin DESPUÉS de lo demás (boda del 27-nov, 161 tomas:
# 643 s la primera vista + 2632 s cuadro por cuadro; el pase entero, unos 10 s por toma): cuenta desde el principio,
# o el paso llegaría al 100 % y se quedaría ahí media hora
# (16-dic, mejora 2319) «lenta»: la IA grande revisa cada medio segundo lo que puede ir en cámara lenta (revision_lenta;
# boda 13-dic: 3979 cuadros de 39 tomas en 37 min, con el material ya analizado: la página se quedaba en «Analizar 0 %»)
PESO_PISTA = {"personas": 1.0, "vista": 2.5, "oido": 2.0, "detalle": 1.5, "fin": 1.2, "lenta": 2.5}
_NOMBRE_PISTA = {"personas": "personas", "IA": "ia", "IA revisión": "revision", "IA detalle": "detalle", "IA fin": "fin",
                 "IA lenta": "lenta", "oído": "oido"}

# (23-dic, mejora 2820; la persona: «por qué no unes analizar con IA y oído en una barra de progreso») «Analizar» es UN paso
# con sus tramos, cada uno con su cuenta: los videos, la IA que mira, el oído (el sonido y lo que se dice) y el juez.
# MEDIDO con la boda del 23-dic (1 h 45 min de análisis): el juez son 68 min y aquí no existía: «100 %», «menos de 1 min»
# y «DaVinci escucha · 110 de 118» quietos una hora y cuarto, y la barra de todo clavada en 75 %
TRAMOS = (("videos", "Videos"), ("ia", "IA"), ("oido", "Oído"), ("juez", "Juez"))
_TOMAS = re.compile(r"^\s*IA de las tomas (\d+)/(\d+)\s*$")
_VOCES = re.compile(r"^(?:\s*(\d+)/(\d+) escuchados\b|escucha (\d+)/(\d+) \|)")
_JUEZ_VA = re.compile(r"^\s*el juez lleva (\d+) cuadros")
# lo que tarda cada cosa que mira la IA, una tras otra (medido el 22 y el 23-dic, XV de 50 tomas y boda de 136: cuadro por
# cuadro 905 y 710 s, los momentos 100 y 127, el detalle 336 y 110, de principio a fin 144 y 347)
PESO_IA = (("vista", 2.6), ("tomas", 0.4), ("detalle", 0.7), ("fin", 0.8))
CAMPOS = ("detalle", "tiempo", "pct", "desde", "resta", "sale", "est", "ancho", "tramos", "fase")     # lo de cada paso, a la página


class _Falta:
    """(2820) Lo que falta, como se dice: baja siempre, a su ritmo, y no sube por un dato suelto. Si lo que de verdad queda
    pasa de largo lo dicho (la cámara lenta anuncia una hora que nadie esperaba), primero calla (None: «más de lo pensado»)
    y, si CALLA_S después sigue siendo así y hay una cuenta de verdad (firme), dice la nueva una sola vez: callar una hora
    no sirve. Sin cuenta (el juez, pasado de lo que suele tardar) sigue callando: ningún número inventado."""
    CALLA_S = 45.0

    def __init__(self):
        self.v = self.t = None
        self.tarde = self.en = None               # desde cuándo calla, y en qué paso
        self.paso, self.aprisa = None, False

    def poner(self, r, t, firme=True, paso=None, medido=False):
        """paso = el que corre: si calla por uno que ya acabó, dice la nueva al momento (23-dic; VISTO: el juez terminado y
        «Está tardando más de lo pensado» casi un minuto más, ya armando). medido = r sale de la velocidad de verdad: lo
        dicho llega a ella en medio minuto, no en tres (VISTO: la barra decía 12 min y la tarjeta, 4)."""
        if self.tarde is not None and (r <= self.v + 1.0 or (firme and (t - self.tarde >= self.CALLA_S or paso != self.en))):
            self.v, self.tarde = r, None
        elif self.v is None:
            self.v = r
        elif self.tarde is None:
            dt = max(0.0, t - self.t)
            # (al acabar un paso, lo que de él sobraba no se arrastra media hora: lo que queda ya es otra cuenta)
            self.aprisa = self.v - r > 60.0 and (self.aprisa or (paso is not None and self.paso not in (None, paso)))
            if dt:                                # más rápido si queda menos de lo dicho; más despacio si queda más
                baja = max(0.3, min(8.0, 1.0 + 4.0 * (self.v - r) / max(60.0, r)))
                if medido or self.aprisa:
                    baja = max(baja, (self.v - r) / 12.0)
                self.v = max(0.0, self.v - baja * dt) if r >= self.v else max(r, self.v - baja * dt)
            if r > 1.35 * self.v + 60.0:
                if medido:                        # no es «más de lo pensado»: es la cuenta, ya con más video hecho
                    self.v = r
                else:
                    self.tarde, self.en = t, paso
        self.t, self.paso = t, paso
        return self.v if self.tarde is None else None


def _con(n):
    """El interruptor de una mejora (nucleo/mejoras.py); sin él (una prueba suelta), encendida."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def duracion(s):
    """«40 s», «12 min», «1 h 05 min»."""
    s = max(0, int(round(s)))
    if s < 60:
        return "%d s" % s
    m = int(round(s / 60.0))
    return "%d min" % m if m < 60 else "%d h %02d min" % (m // 60, m % 60)


def falta(s):
    """«faltan 18 min», «falta 1 min», «falta 1 h 05 min»."""
    if s < 60:
        return "falta menos de 1 min"
    m = int(round(s / 60.0))
    if m >= 60:
        return "falta %d h %02d min" % (m // 60, m % 60)
    return "falta 1 min" if m == 1 else "faltan %d min" % m


def _num(texto, patron):
    a = re.search(patron, texto)
    return int(a.group(1)) if a else None


def fase_clara(texto):
    """Lo que DaVinci hace con el video (build_trailers.fase), como se dice en la página: sin «whoosh», «render» ni «línea»."""
    t = str(texto or "").strip()
    return next((y for x, y in (("capítulos listos; ", "poniendo efectos de sonido y luces"), ("ordenando la línea", "ordenando sus pistas y capítulos"),
                                ("intro, acercamientos", "poniendo la intro, acercamientos y transiciones"),
                                ("voces y mezcla", "mezclando voces y música"), ("dejando el render en cola", "dejándolo listo para renderizar"),
                                ("el nombre detrás", "poniendo el nombre detrás de la persona"),
                                ("eligiendo la voz original", "eligiendo voces y momentos en vivo")) if t.startswith(x)),
                re.sub(r" en la línea de DaVinci$", " en DaVinci", t))


def cuadros_juez(linea):
    """Cuántos cuadros cuenta una línea «juez cuadro | {…}»: el que enseña y los de su mismo segundo, que van en «o»."""
    _x, hay, otros = str(linea).partition('"o": [')
    return 1 + (otros.count("], [") + 1 if hay and not otros.startswith("]") else 0)


def _corto(m, largo=118):
    """Una linea del registro para la persona: sin «== ==», con «…» y sin espacios de sobra."""
    s = re.sub(r"\s+", " ", str(m)).strip()
    if s.startswith("== ") and s.endswith(" =="):
        s = s[3:-3]
    s = s.replace("...", "…")
    if len(s) > largo:
        s = s[:largo - 1].rstrip(" ,.;:·") + "…"
    return s


def _miles(n):
    """«4788» -> «4.788»: las mismas cifras que dibujan las escenas (23-dic: arriba «1666 cuadros» y al lado «1.774»)."""
    return re.sub(r"(?<=\d)(?=(?:\d{3})+$)", ".", str(int(n))) if _con(2850) else str(n)


def _version(etq):
    """«1min» -> «1 min», «VERTICAL 1min» -> «1 min vertical»; (2-dic) una plantilla, como su tarjeta:
    «HORIZONTAL 3 HORIZONTAL» -> «Horizontal 3»."""
    if not re.search(r"\d+min$", etq):
        e = re.sub(r" HORIZONTAL$", "", etq)
        if _con(2854):                           # (23-dic) como en su tarjeta: «Horizontal 2», no «Trailer plantilla 5»
            try:
                import automaticas
                return "Dron" if e.upper() == "VIDEO DRON" else re.sub(r"^Automatico\b", "Automático", automaticas.titulo(e))
            except Exception:
                pass
        return e[:1] + e[1:].lower()
    s = re.sub(r"(\d+)min\b", r"\1 min", etq)
    if _con(2854) and s.startswith("VERTICAL "):     # (23-dic) su tarjeta y su escena decían «1 min vertical», y la barra al revés
        return s[9:] + " vertical"
    return s.replace("VERTICAL", "vertical")


# (23-nov, la persona: «que el proceso que indica los tiempos sea más conciso y no se quede parado») Lo que dice el
# trabajo es para el registro (rutas, medidas, avisos largos: 77 letras de media y hasta 118 en la corrida del 23-nov).
# La persona ve UNA frase corta de lo que se hace ahora: (como empieza la linea, lo que se muestra). "" = no se muestra
# (queda lo de antes); {v} = la version que se arma; lo que no esta en la lista y es largo o tecnico tampoco se muestra.
AHORA_MAX = 64
_FRASES = (
    ("Material YA ANALIZADO", "Material ya analizado"), ("Recuperé el análisis", "Análisis recuperado del material"),
    ("== Analizando material", "Revisando fotos y videos"), ("Analizando ", "Revisando fotos y videos"),
    ("Reconociendo a las personas", "Reconociendo a las personas"),
    ("Terminando de reconocer", "Reconociendo a las personas"), ("Personas reconocidas", "Ya reconocí a las personas"),
    ("El oído termina", "El oído termina de escuchar"), ("Clasificacion automatica", "Ordenando por momentos"),
    ("X-CLIP miró", "La IA vio qué pasa en cada toma"), ("Medido del archivo", "Midiendo los últimos datos de cada toma"),
    # (23-dic) lo que salía tal cual («Momento de cada archivo: 44 seguros, 6 probables…» 71 s en pantalla)
    ("Momento de cada archivo", "Ordenando por momentos"), ("Viendo cada toma con la IA", "La IA mira cada toma"),
    ("La IA termina de mirar", "La IA termina de mirar cada toma"),
    ("== Plan previo", "Planeando cada versión"), ("== Plan (", "Planeando cada versión"),
    ("== Conectando con DaVinci", "Conectando con DaVinci"), ("Abriendo DaVinci", "Abriendo DaVinci"),
    ("Esperando a DaVinci", "Abriendo DaVinci"), ("DaVinci contestó", "DaVinci listo"),
    ("Abriendo el proyecto", "Abriendo el proyecto"), ("Archivos reenlazados", "Material enlazado en DaVinci"),
    ("== Armando timelines", "Armando tus videos"), ("Media pool: ", "Ordenando tus tomas en DaVinci"),
    ("Metadatos en DaVinci", "Ordenando tus tomas en DaVinci"), ("Personas (IA de DaVinci)", "Ya reconocí a las personas"),
    ("Escuchando ", "DaVinci escucha votos y brindis"), ("Ritmo: ", "Midiendo el ritmo de la música"),
    ("Música propia", "{v} · música"), ("color medido", "{v} · color plano por plano"),
    ("Estabilizados", "{v} · estabilizando"), ("Overlays de luz", "{v} · luces y destellos"),
    ("Ambiente real", "{v} · sonido"), ("SFX", "{v} · sonido"), ("texto detrás", "{v} · títulos"),
    ("Diseño sonoro", "{v} · sonido"), ("Efectos del pack", "{v} · luces y destellos"),
    ("Destellos suaves", "{v} · luces y destellos"), ("video de dron:", "Armando el video del dron"), ("Video de dron:", "Armando el video del dron"),
    ("ruido quitado", None),                         # (23-dic) lo dice cuando su video ya está armado: era del de antes
    ("== Formato vertical", "Armando el vertical"), ("== Plantillas", "Armando tus plantillas"),
    ("== Preparando las plantillas", "Preparando tus plantillas"), ("Preparando la plantilla", None),
    ("DaVinci dejó de responder", "DaVinci no respondía: me conecto de nuevo"),
    # (22-dic) «para el render» entero: el análisis también dice «Memoria de video libre para Florence-2…» y ponía Renderizando
    ("Renderizando ", "Renderizando"), ("== Renderizando", "Renderizando"),
    ("Memoria de video libre para el render", "Renderizando"),
    ("== Masterizando", "Dejando el audio listo"), ("Audio masterizado", "Audio listo"),
    ("Imagen ", "Revisando la imagen"), ("Audio de ", "Revisando el audio"), ("Escuchando el audio", "Revisando el audio"),
    ("Revisando con IA", "La IA revisa los videos"), ("Revision con IA", "La IA revisó los videos"),
    ("Proxies apagados", None), ("Proxies", "Haciendo proxies para editar"), ("Haciendo proxies", "Haciendo proxies para editar"),
    ("el juez: lo que queda en duda", "El juez repasa lo que quedó en duda"),      # (23-dic) minuto y medio con «La fiesta…»
    ("La fiesta al ritmo", None),                    # (23-dic) salía tres veces por plan y tapaba «Planeando cada versión»
    ("Haciendo la plantilla", "Creando las plantillas de DaVinci"), ("Videos en:", "Videos listos"),
    ("LISTO:", "Video terminado"), ("Listo en", ""),
    ("DaVinci se abre con su ventana", "DaVinci abre su ventana con tu video"),
    ("DaVinci a la vista con", "Tu video ya está abierto en DaVinci"),
    ("Revisión antes del render en", None),          # (23-dic) su cuenta se quedaba puesta al empezar el render
)
_CALLADAS = ("Carpeta de trabajo", "Instalacion", "Metadatos escritos", "Midiendo", "Aviso", "AVISO", "VIGIA", "Zonas",
             "Lo que DaVinci", "Renombrados", "Prioridad", "Con el video que hay", "Hay ", "▶", "[preanalisis]",
             "MAQUILLAJE ", "IGLESIA ", "FIESTA ", "Formato vertical", "La IA local", "El oído escuchó", "plantilla:",
             "1min", "3min", "15min", "30min", "45min", "VERTICAL ", "Orden del media pool", "DaVinci quedó", "== Terminado",
             # (1.9.33, la persona: «los procesos de cada paso… son muy falsos») lo interno no se muestra como si fuera
             # lo que hace: avisos de la ventana, la IA que se eligio, detalles del armado y las lecturas de plantillas
             "La ventana", "IA local para", "nitidez", "Plantilla «", "Ritmo con IA", "Voz:", "Música propia",
             "Ruido:", "Licencia", "Tarea de", "Liberando", "Registro limpiado", "Plantillas de ", "Caja negra",
             # (23-dic) medidas y avisos del registro que se quedaban minutos como «lo que hace ahora»
             "Sin estabilizar", "Sin la Plantilla", "Revisando de fondo", "La IA miró el detalle", "Florence-2",
             "Lo analizado guardado", "Calidad ", "Sonido de las tomas medido", "Dónde iría cada toma", "Pistas con nombre",
             "Tarjeta al empezar", "Fin del render", "Render de los ", "Terminado: ", "Resumen del principio", "voz: ",
             "Final: ", "Equipo:", "En DaVinci queda")


def humano(m, v=""):
    """La frase corta que ve la persona por una linea del trabajo; None = esa linea no se muestra."""
    s = re.sub(r"\s+", " ", str(m)).strip()
    if not s:
        return None
    # (3-dic) el veredicto de cada toma: lo enseña su escena, no aquí; (23-dic) y el de cada foto y el plan de cada versión
    if s.startswith(("toma ", "foto ", "plan de ")) and " | " in s:
        return None
    if s.startswith(("capitulos ", "capitulo ")) and " | " in s:    # (3-dic, propuesta 5) los capítulos: su escena
        return None
    a = re.match(r"^copia (\d+)/(\d+)\s+([\d.]+) de ([\d.]+) GB", s)   # (3-dic) de la memoria USB a la PC
    if a:
        return "Copiando de la memoria USB · %s de %s GB" % (a.group(3).replace(".", ","), a.group(4).replace(".", ","))
    if s.startswith("Copiando el material de la memoria USB"):
        return "Copiando tu material de la memoria USB a la PC"
    a = re.match(r"^(\d+)/(\d+) escuchados", s)
    if a:
        return "DaVinci escucha · %s de %s" % a.groups()
    a = re.match(r"^== Revisión antes del render: (\d+) líneas? ==$", s)      # (23-dic) salía tal cual, hasta empezar el render
    if a and _con(2850):
        return "Reviso tu video antes de renderizar" if a.group(1) == "1" else "Reviso los %s videos antes de renderizar" % a.group(1)
    a = re.match(r"^Renderizando (\d+) timelines?: ", s)
    if a and _con(2850):
        return "DaVinci prepara " + ("tu video" if a.group(1) == "1" else "los %s videos" % a.group(1))
    a = re.match(r"^Plantilla de (.+?): .+\.drp en ", s)     # (23-dic) un minuto y medio con «Haciendo proxies», apagados
    if a:
        return "Guardando su proyecto de DaVinci · %s" % _version(etiqueta(re.sub(r" - \d{4}-\d\d-\d\d$", "", a.group(1))))
    if s.startswith("Imagen ") and ("sin cuadros negros" in s or "Quedan marcadores" in s) and _con(2850):
        return "Midiendo y nivelando su volumen"         # (23-dic) su imagen ya está: el de 30 min, un minuto con «Revisando la imagen»
    a = re.search(r"VIDEO FINAL (HORIZONTAL|VERTICAL) (\d+) MIN(.*)$", s)
    if a and not s.startswith(("VIGIA", "DaVinci ", "En DaVinci queda")):     # (23-dic) salía «30 min» a secas, minutos
        cual = _version(("VERTICAL " if a.group(1) == "VERTICAL" else "") + "%smin" % a.group(2))
        resto = a.group(3)
        if " lista:" in resto:
            return _mayus("%s armado · %s planos" % (cual, (re.search(r"(\d+) clips", resto) or re.search(r"(\d+)", resto)
                                                          ).group(1)))
        if "Complete" in resto:
            return _mayus("%s renderizado" % cual)
        if "encuadre" in resto:
            return "Armando %s · encuadre" % cual
        if "sigue encuadrando" in resto:              # (23-dic) cinco minutos diciendo «música»
            return "Armando %s · encuadra a quien habla" % cual
        return None if len(resto) > 30 or _con(2850) else _mayus(cual)
    a = re.match(r"^plantilla: (\d+) huecos", s)
    if a:
        return ""                                    # (la cuenta la pone Progreso: «Plantilla 2 de 4»)
    a = re.match(r"^proxies (enlazados )?(\d+)/(\d+)", s)
    if a:
        return "%s proxies · %s de %s" % ("Enlazando" if a.group(1) else "Haciendo", a.group(2), a.group(3))
    a = re.match(r"^Preparando la plantilla «(.+?)» \((\d+) de (\d+)\)", s)
    if a:                                            # (1.9.33) «Preparando la plantilla X · 1 de 2»
        return "Preparando «%s» · %s de %s" % (a.group(1).title(), a.group(2), a.group(3))
    for empieza, frase in _FRASES:
        if s.startswith(empieza):
            if not frase:
                return None
            return frase.replace("{v}", "Armando %s" % v if v else "Armando")
    if s.startswith(_CALLADAS) or ":\\" in s or str(m)[:1].isspace():
        return None
    s = s[3:-3] if s.startswith("== ") and s.endswith(" ==") else s
    s = s.replace("...", "…")
    return s if len(s) <= AHORA_MAX else None


def etiqueta(nombre_linea):
    """«XV ANA - VIDEO FINAL HORIZONTAL 3 MIN» -> «3min» (como rutas.etiqueta_de, sin importar rutas)."""
    e = str(nombre_linea).split(" - ")[-1].strip()
    m = re.match(r"VIDEO FINAL (VERTICAL |HORIZONTAL )?(\d+) MIN$", e, re.I)
    if m:
        return ("VERTICAL " if (m.group(1) or "").upper().startswith("V") else "") + "%smin" % m.group(2)
    return e


def _mayus(s):
    return s[:1].upper() + s[1:]


class Progreso:
    repasa = False                           # todo el material estaba ya analizado (trailer_xv._arrancar)

    def __init__(self, pasos, etapas, estimados=None, versiones=(), t=None, videos_nuevos=0, saltar=(),
                 duraciones=None, tramos=None):
        """pasos: [(clave, nombre)] de la fila; etapas: [(texto del registro, clave)] = el paso que empieza;
        estimados: {clave: segundos}; versiones: lo que se arma (cuenta «Armar», el render y el masterizado);
        videos_nuevos: los videos sin analizar (al analizar, una foto tarda 0,02 s y un video ~5 s: cuentan ellos).
        saltar: (2-dic) los pasos que este trabajo no hace («Renderizar lo editado»: ni analiza, ni la IA, ni revisa):
        quedan «saltado», sin tiempo ni peso (antes salian «hechos» en 0 s).
        duraciones: (2-dic) {version: segundos de video}: el render pesa cada video por lo que dura (el de 30 min
        diez veces el de 3; antes valian igual y «faltan X min» saltaba al pasar de uno a otro).
        tramos: (23-dic, mejora 2820) {"ia", "oido", "juez": segundos} de «Analizar» (motor.tramos_analisis). Si la fila no
        trae el paso «ia», lo que pasa en él va DENTRO de «Analizar» (self.unido)."""
        self.pasos = [c for c, _ in pasos]
        self.nombres = dict(pasos)    # (2-dic) clave -> nombre de la fila («Armar»): lo dice «estado» de la API
        self.etapas = list(etapas)
        self.saltar = {c for c in (saltar or ()) if c in self.pasos}
        self.est = {c: 0.0 if c in self.saltar else float((estimados or {}).get(c) or 0.0) for c in self.pasos}
        self.n_vers = max(1, len(versiones))
        self.versiones = [str(v) for v in versiones]
        # «Armar»: cuantas cosas se arman en total (versiones + el vertical que se agrega solo + las plantillas de
        # referencia) y cuantas plantillas van. (23-nov, VISTO: «1 de 1 · 66 %» quieto 6,5 min y «faltan 2 min» todo
        # ese rato, porque el vertical automatico y 4 plantillas no contaban)
        self.n_arm = self.n_vers
        self.plantillas = (0, 0)      # (las que ya empezaron, las que son)
        self.plantillas_hechas = 0    # (2-dic) al continuar: las armadas antes del corte
        self.vertical_solo = False
        self._hito = None             # cuando se armo lo ultimo (entre hito e hito el avance sigue andando)
        self.n_vid = max(0, int(videos_nuevos or 0))
        self.inicio = time.time() if t is None else float(t)
        self.estado_paso = {c: "saltado" if c in self.saltar else "pendiente" for c in self.pasos}
        self.sin_hacer = set()        # los que quedaron atras sin correr
        self.desde, self.hasta = {}, {}
        self.cuenta = (0, 0)          # «Analizar»: archivos (n, total)
        self.vids = set()             # «Analizar»: videos ya contados
        self.pistas = {}              # «IA y oído»: pista -> {n, total, fin, t0, tn, paso}
        self.espera_fin = False       # (8-dic) con la IA grande viene después el pase «de principio a fin»
        self.listas = set()           # «Armar»: versiones ya armadas
        self.davinci = False          # «Armar»: DaVinci ya contesto (antes: abriendolo)
        self.render = 0.0             # 0-1: lo mas alto entre el avance del motor y la cola de render de DaVinci
        self.partes = {}              # cola de render: version -> 0-1
        # (2-dic, VISTO en «Renderizar lo editado» de 3 videos: sale UNO a la vez —render, audio, revision— y con el
        # primero «Complete» el render quedaba al 100 % y la fila pasaba a «Masterizar» mientras el de 30 min seguia
        # renderizando 40 min) cuantos videos salen del render y cuales ya salieron (bien o mal)
        self.n_render = 0             # 0 = aun no se sabe: las versiones
        self.salidos = set()
        self.a_render = set()         # los que se mandaron a la cola (de todas las tandas)
        self._por_video = False       # «Renderizar lo editado»: una tanda por video
        self.dur = {str(k): float(v) for k, v in (duraciones or {}).items() if v}
        self.orden_render = []        # en que orden salen (la cola de DaVinci o una tanda tras otra)
        self.t_salio = {}             # version -> cuando salio del render
        self.master = 0               # videos con el audio masterizado
        self.ahora = "Empezando…"
        self.f = 0.0
        self.terminado = None
        self._fin = self._t_fin = None
        self.unido = "ia" not in self.pasos and "analizar" in self.pasos
        self.fase = "analizar"        # (2820) en qué va «Analizar»: «analizar» (los videos) o «ia» (lo demás)
        self.arm_hechas = set()       # (2820) lo ya armado, por su etiqueta
        if self.unido:
            self._unir(estimados or {}, tramos or {})
        self._activar(next((c for c in self.pasos if c not in self.saltar), self.pasos[0]), self.inicio)

    # ---------------------------------------------------------------- lo que llega
    def _activar(self, c, t):
        for k in self.pasos[:self.pasos.index(c)]:     # los de antes quedan hechos (como la fila de la ventana)
            if k in self.saltar:
                continue
            if self.estado_paso[k] == "activo":
                self.hasta[k] = t
            if self.estado_paso[k] == "pendiente":   # (2-dic) no corrio: no hacia falta (material ya analizado)
                self.sin_hacer.add(k)
            if self.estado_paso[k] in ("pendiente", "activo"):
                self.estado_paso[k] = "hecho"
        self.estado_paso[c] = "activo"
        self.desde[c] = t
        if self.unido and c != "analizar":
            self._cerrar_tramos(t)

    def activo(self):
        return next((c for c in self.pasos if self.estado_paso[c] == "activo"), None)

    def _i_activo(self):
        c = self.activo()
        if c is not None:
            return self.pasos.index(c)
        return max([i for i, k in enumerate(self.pasos) if self.estado_paso[k] == "hecho"] or [-1])

    def total_render(self):
        """Cuantos videos salen del render en este trabajo."""
        return max(1, self.n_render or self.n_vers, len(self.a_render), len(self.salidos))

    def _render_pendiente(self):
        """True mientras quede algun video por salir del render (o el render aun no empezo)."""
        return len(self.salidos) < self.total_render()

    def _peso(self, etq):
        if etq in self.dur:
            return self.dur[etq]
        a = re.search(r"(\d+)\s*min$", etq)
        return int(a.group(1)) * 60.0 if a else DUR_DEFECTO

    def _universo(self):
        """Los videos que salen del render, en su orden (los que aun no se anuncian: las versiones)."""
        orden = list(self.orden_render)
        for e in list(self.partes) + sorted(self.salidos):
            if e not in orden:
                orden.append(e)
        for e in self.versiones:
            if len(orden) >= self.total_render():
                break
            if e not in orden:
                orden.append(e)
        return orden

    def _f_render_cola(self):
        """El avance del render pesado por lo que dura cada video (0-1), o None si aun no hay cola."""
        if not self.partes:
            return None
        u = self._universo()
        total = sum(self._peso(e) for e in u)
        falta = max(0, self.total_render() - len(u)) * DUR_DEFECTO
        return min(1.0, sum(self._peso(e) * self.partes.get(e, 0.0) for e in u) / max(1.0, total + falta))

    def _poner_render(self):
        f = self._f_render_cola()
        if f is not None:
            self.render = max(self.render, min(0.99, f) if self._render_pendiente() else f)

    def _salio(self, etq, t=None):
        self.salidos.add(etq)
        self.partes[etq] = 1.0
        self.t_salio.setdefault(etq, time.time() if t is None else t)
        self._poner_render()

    def salen(self, t):
        """{version: hora (s de la epoca)} en que sale del render cada video que falta: lo que le queda al render
        repartido por lo que le falta a cada uno, en el orden en que salen. Vacio fuera del render."""
        if self.activo() != "render" or self.terminado is not None or (not self.partes and _con(2852)):
            return {}                                  # (23-dic) antes de que DaVinci diga por cuál empieza, ninguna hora
        r = self._resto("render", t)
        dicho = self.dice.get("render") if self.unido and _con(2852) else None
        if dicho is not None and dicho.v is not None and dicho.tarde is None:
            r = dicho.v                                # (23-dic) la misma cuenta que dice la barra: la tarjeta y la escena, con ella
        u = [e for e in self._universo() if e not in self.salidos]
        resto = [(e, self._peso(e) * (1.0 - self.partes.get(e, 0.0))) for e in u]
        total = sum(x for _, x in resto)
        out, acum = {}, 0.0
        for e, x in resto:
            acum += x
            out[e] = t + r * (acum / total if total > 0 else 1.0)
        return out

    def linea(self, m, t=None):
        """Una linea de lo que va diciendo el trabajo (la misma que va al registro)."""
        t = time.time() if t is None else float(t)
        m = str(m)
        if self.terminado is not None or not m.strip():
            return
        if self.unido:
            self._andar(t)                            # lo que pasó hasta esta línea, con lo que se sabía antes de ella
        a = _FIN_JOB.match(m)                         # «… VIDEO FINAL … 3 MIN: Complete  C:\…»: ESE video salio
        if a and " - " in a.group(1):
            self._salio(etiqueta(a.group(1)), t)
        for txt, c in self.etapas:                    # el paso que empieza (nunca hacia atras), como _paso_vista
            if txt in m:
                if self.unido and c == "ia":          # (2820) la IA y el oído son parte de «Analizar»
                    if self.activo() == "analizar" and self.fase != "ia":
                        self._a_la_ia(t)
                    break
                # (23-nov, VISTO: el audio de cada video se masteriza en cuanto ese video sale; con el primero la fila
                # pasaba a «Masterizar · 1 de 2» y ahi se quedaba 202 s mientras se renderizaba el siguiente)
                # (2-dic) y lo mismo con la revision de ese video («Escuchando el audio», «Revisando con IA»): mientras
                # quede un video por renderizar, «Masterizar» espera. «Proxies y plantillas» es ya el final: siempre
                espera = c == "master" and self.estado_paso.get("render") != "saltado" and \
                    not m.startswith("Proxies y plantillas") and self._render_pendiente()
                if c in self.estado_paso and self.estado_paso[c] != "saltado" and \
                        self.pasos.index(c) > self._i_activo() and not espera:
                    self._activar(c, t)
                break
        self._contar(m, t)
        if self.repasa and self.ahora in _YA_VISTO and self.activo() == "analizar":
            self.ahora = "Material ya analizado"

    def avance(self, pct, texto, t=None):
        """El avance(pct, texto) del motor: 45-95 es el render."""
        # (nunca el 100 % mientras quede un video por salir; con la cola a la vista manda ella: pesa por duracion)
        if 45 <= pct <= 96 and not self.partes:
            self.render = max(self.render, min(0.99 if self._render_pendiente() else 1.0, (pct - 45) / 50.0))
        self.linea(texto, t)

    def _pista(self, nombre, t, n=None, total=None, fin=False):
        p = self.pistas.get(nombre)
        if p is None or (self.unido and n == 0 and p["fin"]):      # (2820) otra vuelta: las capturas de la intro
            p = self.pistas[nombre] = {"n": 0, "total": 0, "fin": False, "t0": t, "tn": t, "paso": 0}
        if n is not None and n > p["n"]:
            p["paso"] = max(p["paso"], n - p["n"])  # cada cuanto avisa (personas de 100 en 100, la IA de 10 en 10)
            p["n"], p["tn"] = n, t
        if total:
            p["total"] = total
        if fin:
            p["fin"], p["tf"] = True, t

    def _texto_pistas(self):
        """«La IA revisa cada toma 40 de 57 · personas 600 de 654 · oído 30 de 48» (lo que aun corre)."""
        p, partes = self.pistas, []
        punto = " ·" if _con(2850) else ""           # (23-dic) unas con su punto y otras no: «los mejores momentos 15 de 133»
        cuenta = lambda q, x=punto: "%s %s de %s" % (x, _miles(q["n"]), _miles(q["total"])) if q["total"] else ""
        if "revision" in p and not p["revision"]["fin"]:      # (23-nov) la cuenta va por cuadro (avanza parejo)
            partes.append("La IA revisa cuadro por cuadro" + cuenta(p["revision"], " ·"))
        elif "ia" in p and not p["ia"]["fin"]:
            # (22-dic) al rearmar la IA no mira nada: el análisis repasa lo que ya dijo («…: ya vio 54; lo que dijo de 2»)
            partes.append("Lo que la IA ya vio de tu material" if p["ia"].get("repaso") else "La IA mira cada toma" + cuenta(p["ia"]))
        if "detalle" in p and not p["detalle"]["fin"]:
            partes.append("La IA describe cada foto y video" + cuenta(p["detalle"]))
        if "tomas" in p and not p["tomas"]["fin"]:                   # (2820) antes: dos minutos con lo de antes en pantalla
            partes.append("La IA busca los mejores momentos" + cuenta(p["tomas"]))
        if "fin" in p and not p["fin"]["fin"]:      # (8-dic) el pase de la IA grande: cuadros, cortes y veredicto
            partes.append("La IA mira cada toma de principio a fin" + cuenta(p["fin"]))
        if "lenta" in p and not p["lenta"]["fin"]:  # (16-dic, mejora 2319) cada medio segundo de lo que va en lento
            partes.append("La IA revisa la cámara lenta" + cuenta(p["lenta"]))
        for clave, nombre in (("personas", "personas"), ("oido", "oído")):
            if clave in p and not p[clave]["fin"]:
                partes.append("reconociendo a las personas" if clave == "personas" and not p[clave]["total"] and _con(2850)
                              else nombre + cuenta(p[clave], ""))
        return _mayus(" · ".join(partes)) if partes else None

    def _contar(self, m, t):
        if self.unido and self.activo() == "analizar" and self._contar_analisis(m, t):
            return
        a = _PISTA.match(m)
        if a:
            self._pista(_NOMBRE_PISTA[a.group(1)], t, int(a.group(2)), int(a.group(3)))
            self.ahora = self._texto_pistas() or self.ahora
            return
        a = _CUENTA.match(m)
        if a and "escuchados" not in m:
            n, total = int(a.group(1)), int(a.group(2))
            if total:
                self.cuenta = (n, total)
                self.archivos = max(getattr(self, "archivos", 0), total)
                archivo = a.group(3).split(" | ")[0].strip()      # (3-dic) sin la ficha medida
                if _VIDEO.search(archivo):
                    self.vids.add(archivo)
                self.ahora = "Revisando fotos y videos · %s de %s" % (_miles(n), _miles(total))
            return
        # las pistas de «IA y oído» que empiezan o terminan
        pista = False
        for empieza, nombre, total in (("Reconociendo a las personas", "personas", None),
                                       ("Viendo cada toma con la IA", "ia", r"(\d+) archivos"),
                                       ("La IA local revisa cada toma", "revision", None),
                                       ("La IA mira el detalle de cada toma", "detalle", r"(\d+) archivos"),
                                       ("La IA ve de principio a fin", "fin", r"a fin (\d+) tomas"),
                                       ("La IA revisa cada medio segundo", "lenta", None),
                                       ("El oído (earshot) escucha", "oido", r"escucha (\d+) tomas")):
            if m.startswith(empieza):
                self._pista(nombre, t, 0, _num(m, total) if total else None)
                if nombre == "ia":
                    self.pistas["ia"]["repaso"] = ": ya vio " in m
                dura = _num(m, r", unos (\d+) min\)") if nombre == "lenta" else None
                if dura:
                    self.pistas["lenta"]["dura"] = dura * 60.0
                if dura and self.activo() == "ia":
                    # (16-dic, mejora 2319) la revisión lenta dice cuánto tarda (37 min en la boda 13-dic): el paso se
                    # estima con eso y el % de todo avanza con ella (antes «IA y oído» contaba 2 min y el total se
                    # quedaba en 8 % media hora)
                    self.est["ia"] = max(self.est.get("ia", 0.0), (t - self.desde.get("ia", t)) + dura * 60.0)
                if nombre == "ia" and "gemma" in m.lower():
                    self.espera_fin = True
                pista = True
        for termina, nombre in (("Personas reconocidas", "personas"), ("La IA local vio", "ia"),
                                ("La IA local revisó", "revision"), ("El oído escuchó", "oido"),
                                ("La IA miró el detalle", "detalle"), ("De principio a fin (", "fin"),
                                ("Cámara lenta revisada", "lenta")):
            if m.startswith(termina):
                self._pista(nombre, t, fin=True)
                pista = True
        if (self.activo() == "ia" or (self.unido and self.activo() == "analizar" and self.fase == "ia")) and \
                (pista or self.pistas):                          # mientras corren: lo que lleva cada una
            resumen = self._texto_pistas()
            if self.unido and pista and not resumen:             # (2820) todas acabaron: no se queda «130 de 130»
                self.ahora = "Juntando lo que vio la IA"
            if resumen:
                self.ahora = resumen
                return
        # (2-dic) lo que sale del render: cuantos y cuales (tambien al continuar y en «Renderizar lo editado»)
        a = re.match(r"^Renderizando (\d+) timelines?: (.+)$", m)
        if a:
            for n in a.group(2).split(", "):
                self.a_render.add(etiqueta(n))
                self.partes.setdefault(etiqueta(n), 0.0)
                if etiqueta(n) not in self.orden_render:
                    self.orden_render.append(etiqueta(n))
            if not self._por_video:               # una sola cola: salen esos (y los ya renderizados antes del corte)
                self.n_render = len(self.a_render)
        a = re.match(r"^Render en dos partes: primero \d+ corto\(s\) \((.+?)\) y al final \d+ largo\(s\) \((.+?)\)\.?$", m)
        if a and _con(2853):                         # (23-dic) así salen: «sale ~11:56» del largo iba antes que el de los cortos
            orden = [x.strip() for x in (a.group(1) + ", " + a.group(2)).split(",")]
            self.orden_render = orden + [e for e in self.orden_render if e not in orden]
            return
        a = re.match(r"^Plantilla «(.+?)»: ", m)
        if a and self.activo() == "armar" and _con(2850) and "DRON" not in a.group(1).upper():
            self._pl = a.group(1)
            self.ahora = "Armando %s" % _version(a.group(1))      # (23-dic) decía «tu plantilla 3 de 4» o lo del juez de antes
            return
        a = re.match(r"^== Renderizando lo editado en su proyecto: (.+?) ==$", m)
        if a:                                     # de a uno, cada video desde su proyecto: salen todos esos
            self._por_video = True
            self.n_render = len([x for x in a.group(1).split(", ") if x.strip()])
        a = re.match(r"^Ya estaban renderizados antes del corte: (.+?)\. Falta", m)
        if a:
            for e in a.group(1).split(", "):
                self.a_render.add(e.strip())
                if e.strip() not in self.orden_render:
                    self.orden_render.append(e.strip())
                self._salio(e.strip(), t)
                self.master += 1                  # (ya salieron terminados: con su audio)
        # (2-dic) al continuar: lo armado antes del corte cuenta como armado
        a = re.match(r"^(.+?) ya estaba armada antes del corte", m)
        if a and a.group(1).strip() not in self.listas:
            self.listas.add(a.group(1).strip())
            self.arm_hechas.add(etiqueta(a.group(1)))
            self._hito = t
        a = re.match(r"^La plantilla «(.+?)» ya estaba armada antes del corte", m)
        if a:
            self.plantillas_hechas += 1
            self.arm_hechas.add(a.group(1).strip())
            self._hito = t
        # la cola de render de DaVinci: «  95 s  1min Rendering 45% | 3min Ready 0%» (cada parte, su version)
        partes = []
        for x in m.split(" | "):
            # (21-dic, VISTO en la prueba de todas las plantillas: DaVinci 21 da «Ready for background render» y
            # «Background Render Cancelled»: salía un video fantasma «… Background Render» que contaba como ya salido)
            x = _FONDO_LISTO.sub(r" Ready\1", x)
            x = _FONDO_ESTADO.sub(r" \1\2", x)
            r = _RENDER.match(x)
            if r and r.group(2) in _ESTADOS_RENDER:
                partes.append(r.groups())
        if partes:
            for etq, est, pct in partes:
                if etq not in self.orden_render:
                    self.orden_render.append(etq)
                if est == "Complete":
                    self._salio(etq, t)
                    continue
                # (21-dic) «Failed»/«Cancelled» en la cola no es que salió: el render lo reintenta (el final de cada
                # uno, bien o mal, lo dice «…: Complete|Failed» —_FIN_JOB— y el fin del trabajo)
                v = int(pct) / 100.0 if est == "Rendering" else 0.0
                self.partes[etq] = max(self.partes.get(etq, 0.0), v)
            self._poner_render()
            activa = next(((e, p) for e, s, p in partes if s == "Rendering"), None)
            if activa:
                self.rinde = activa[0]
                self.ahora = "Renderizando %s · %s %%" % (_version(activa[0]), activa[1])
            return
        a = _FASE.match(m)                             # (23-dic, mejora 2826; VISTO: arriba «Armando 30 min · música» y en la
        if a:                                          # escena «Encuadrando a quien habla y las aéreas», cinco minutos)
            self._fase(a.group(1), a.group(2).strip())
            return
        a = _FASE_FIN.match(m) if getattr(self, "hace", "") else None
        if a and a.group(1).strip().lower() == self.hace.lower():
            self.hace = ""
        a = _LISTA.match(m)
        # (2820) «  «AUTOMATICO 1» lista: 26 planos» del plan adelantado NO es un video armado: con cinco, «Armar» empezaba
        # en 87 % y las tarjetas decían «Armando…» mientras aún analizaba
        if a and a.group(1).strip() not in self.listas and not (self.unido and self.activo() == "analizar"):
            self.listas.add(a.group(1).strip())
            self.arm_hechas.add(etiqueta(a.group(1)))
            self._hito, self.hace = t, ""
        if "se arma tambien el VIDEO DRON" in m and "VIDEO DRON" not in self.versiones and _con(2853):      # (23-dic) «6 de 6»
            self.versiones.append("VIDEO DRON")        # mientras armaba el séptimo
            self.n_arm = max(self.n_arm, len(self.arm_hechas)) + 1
            self._pl = "VIDEO DRON"
        if m.startswith(("DaVinci contestó", "Abriendo el proyecto", "Archivos reenlazados", "== Armando timelines")):
            if not self.davinci:
                self._hito = t
            self.davinci = True
        if "se arma tambien el VERTICAL" in m and not self.vertical_solo:      # el vertical que se agrega solo
            self.vertical_solo = True
            self.n_arm = max(self.n_arm, len(self.listas)) + 1
            self.est["armar"] = self.est.get("armar", 0.0) + EST_VERTICAL_SOLO
        if m.startswith("== Plantillas:"):                                     # «== Plantillas: A, B, C ==»
            n = len([x for x in m.strip("= ").partition(":")[2].split(",") if x.strip()])
            self.plantillas = (0, n)
            if len(self.listas) + n > self.n_arm:                              # (no venian en las versiones)
                self.est["armar"] = self.est.get("armar", 0.0) + EST_PLANTILLA * (len(self.listas) + n - self.n_arm)
                self.n_arm = len(self.listas) + n
            self._hito = t
        if re.match(r"^\s*plantilla: \d+ huecos", m) and self.plantillas[1]:
            self.plantillas = (min(self.plantillas[0] + 1, self.plantillas[1]), self.plantillas[1])
            self._hito = t
            self.ahora = "Armando tu plantilla %d de %d" % self.plantillas
            if _con(2850) and getattr(self, "_pl", ""):
                self.ahora = "Armando %s" % _version(self._pl)
            return
        if re.match(r"^\s+el juez de cuadros", m) and self.activo() == "armar" and _con(2850):      # ya repasó: sigue armando
            self.ahora = "Armando %s" % (_version(self._pl) if getattr(self, "_pl", "") else self._armando() or "tu video")
            return
        if m.startswith("Audio masterizado"):
            self.master += 1
        if _FIN_JOB.match(m) and not self._render_pendiente() and _con(2850):
            n = self.total_render()                    # (23-dic) doce segundos con «Vertical 1 min renderizado»
            self.ahora = "Ya salió: miro su imagen" if n == 1 else "Ya salieron los %d: miro su imagen" % n
            return
        if re.match(r"^Plantilla de .+?: .+\.drp en ", m) and self.total_render() > 1 and _con(2850):
            self.drp = getattr(self, "drp", 0) + 1     # la línea sale al ACABAR cada uno: «guardando» el que ya estaba
            self.ahora = "Plantillas de DaVinci listas · %d de %d" % (min(self.drp, self.total_render()), self.total_render())
            return
        if self.activo() == "armar" and _con(2850):
            if getattr(self, "hace", ""):              # lo dice DaVinci: no lo tapa una línea suelta del registro
                return
            if self.listas and m.startswith(_OTRA_VEZ):      # el vertical repasa el material: 25 s con «Ordenando por momentos»
                self.ahora = "Armando %s" % (self._armando() or "el que sigue")
                return
        try:
            h = humano(m, self._armando())
        except Exception:                             # una linea rara nunca tumba el avance: queda lo de antes
            h = None
        if h and m.startswith("LISTO:") and self.master < self.total_render() and _con(2850):
            h = "Revisando la imagen del video que sigue"     # (23-dic) «Video terminado» y seguía con los otros seis
        if h == "Renderizando" and self.activo() in ("analizar", "armar") and _con(2850):
            h = None                                   # (23-dic) «Memoria de video libre para el render…», antes de abrir el proyecto
        # (2-dic) «Renderizando» (el avance del motor, cada 5 s) no tapa «Renderizando 30 min · 45 %» (la cola)
        if h and not (self.ahora.startswith(h) and len(self.ahora) > len(h)):
            self.ahora = h

    def _fase(self, linea, que):
        """«@fase EVENTO - VIDEO… | encuadrando a quien habla»: lo que DaVinci empieza a hacer con ese video."""
        if not (self.activo() == "armar" and _con(2826)):
            return
        self.hace, que = que, fase_clara(que)
        cual = _version(etiqueta(linea)) if " - " in linea or "VIDEO FINAL" in linea else self._armando()
        if que:
            self.ahora = "Armando %s · %s" % (cual, que) if cual else "Armando · %s" % que

    def _armados(self):
        """Cuantas cosas ya quedaron armadas (versiones + plantillas ya empezadas menos la que corre)."""
        return len(self.listas) + self.plantillas_hechas + max(0, self.plantillas[0] - 1)

    def _armando(self):
        """«3 min», «1 min vertical»: la version que se arma ahora (la que sigue a las ya listas)."""
        k = len(self.listas)
        if k < len(self.versiones) and re.search(r"\d+min", self.versiones[k]):
            return _version(self.versiones[k])
        if _con(2850) and getattr(self, "_pl", "") and self.plantillas[1]:
            return _version(self._pl)
        return "el vertical" if self.vertical_solo and not self.plantillas[1] else ""

    def terminar(self, t=None):
        """Termino (bien o con error): el paso de ahora deja de contar segundos."""
        t = time.time() if t is None else float(t)
        if self.terminado is None:
            self.terminado = t
            c = self.activo()
            if c is not None:
                self.hasta[c] = t

    def tiempos(self):
        """{paso: segundos} lo que tardo de verdad cada paso que corrio y termino (para aprender: motor.guardar_tiempos)."""
        r = {c: round(self.hasta[c] - self.desde[c], 1) for c in self.pasos
             if c in self.desde and c in self.hasta and self.hasta[c] > self.desde[c]}
        if self.unido and "analizar" in r and "ia" in self.desde:      # (2820) se guarda como siempre: lo aprendido sirve
            r["analizar"] = round(self.desde["ia"] - self.desde["analizar"], 1)
            r["ia"] = round(self.hasta["analizar"] - self.desde["ia"], 1)
            for k, nombre in (("ia", "ia_mira"), ("oido", "ia_voces"), ("juez", "ia_juez")):      # y lo de cada tramo
                x = self.tr[k]
                t0 = x.get("voces") if k == "oido" else x["t0"]        # (el sonido va a la vez que la IA: no es de más)
                if t0 is not None and x["t1"] is not None:
                    r[nombre] = round(x["t1"] - t0, 1)
        return {k: v for k, v in r.items() if v > 0}

    # ---------------------------------------------------------------- (23-dic, mejora 2820) «Analizar», un solo paso
    def _unir(self, estimados, tramos):
        """Los tramos de «Analizar» y los que hacen que nada retroceda: cada avance (el de todo, el del paso y el de cada
        tramo) camina por lo que FALTA de verdad: en cada momento avanza lo que le toca para acabar a la hora prevista. Si
        falta más de lo pensado, va más despacio; si falta menos, más deprisa: ni salta, ni vuelve atrás, ni se clava."""
        ia = float(estimados.get("ia") or 0.0)
        e = {"ia": 0.5 * ia, "oido": 0.06 * ia, "juez": 0.44 * ia}
        e.update({k: float(v) for k, v in tramos.items() if k in e})
        e["videos"] = float(estimados.get("analizar") or 0.0)
        self.tr = {k: {"est": max(3.0, e[k]), "t0": None, "t1": None, "f": 0.0} for k, _ in TRAMOS}
        if "analizar" not in self.saltar:
            self.est["analizar"] = sum(x["est"] for x in self.tr.values())
        self.est["ia"] = self.tr["ia"]["est"]     # (no es un paso: lo leen las cuentas de las pistas)
        self.tr["videos"]["t0"] = self.inicio
        self.va = {}                              # lo que ha caminado: «todo» y cada paso
        self.dice = {}                            # lo que falta, como se dice (_Falta)
        self.t_va = self.inicio
        self.juez_n = self.juez_visto = 0
        self.voces = (0, 0)
        self.cerrada = None                       # desde cuándo la IA ya miró todo (queda juntar y guardar)
        self._anchos = {}

    def _a_la_ia(self, t):
        self.fase = "ia"
        self.desde["ia"] = t
        self._tramo("videos", t, fin=True)
        self._tramo("ia", t)

    def _tramo(self, k, t, fin=False):
        x = self.tr[k]
        if x["t0"] is None:
            x["t0"] = t
        if fin and x["t1"] is None:
            x["t1"], x["f"] = t, 1.0
        elif not fin and x["t1"] is not None:     # vuelve a correr (el oído: primero el sonido, después lo que se dice)
            x["t1"] = None
        return x

    def _cerrar_tramos(self, t):
        for k, x in self.tr.items():
            if x["t0"] is not None and x["t1"] is None:
                self._tramo(k, t, fin=True)

    def _contar_analisis(self, m, t):
        """Lo que en «Analizar» no contaba nadie: los mejores momentos, lo que se dice (Whisper) y el juez. True = ya está."""
        a = _TOMAS.match(m)
        if a:
            self._pista("tomas", t, int(a.group(1)), int(a.group(2)), a.group(1) == a.group(2))
            self.ahora = self._texto_pistas() or "Juntando lo que vio la IA"
            return True
        if m.startswith("La IA de las tomas mira ahora"):
            self._pista("tomas", t, 0)
            self.ahora = self._texto_pistas() or self.ahora
            return True
        if m.startswith("IA de las tomas lista en"):
            self._pista("tomas", t, fin=True)
            return False
        a = _VOCES.match(m)
        if a and self.tr["oido"].get("voces"):
            n, total = [int(x) for x in (a.group(1) or a.group(3), a.group(2) or a.group(4))]
            self.voces = (max(n, self.voces[0]), total)
            self.ahora = "Escuchando lo que se dice · %d de %d" % self.voces
            return True
        if m.startswith("Material YA ANALIZADO"):
            self._tramo("videos", t, fin=True)
            if self.cerrada is None and self.fase == "analizar":
                self.cerrada = t
                self._tramo("ia", t)              # repasa lo que ya vio
        elif m.startswith("Viendo cada toma con la IA: ya vio"):
            self.cerrada = self.cerrada or t
        elif m.startswith(("De principio a fin (", "Momento de cada archivo")):
            if self.fase == "ia":
                self.cerrada = self.cerrada or t
        elif m.startswith("El juez mira las tomas"):
            self._tramo("ia", t, fin=True)
            self._tramo("juez", t)
            self.ahora = "El juez mira las tomas elegidas"
            return True
        elif m.startswith("Voces: Whisper escucha"):
            self._tramo("ia", t, fin=True)
            x = self._tramo("oido", t)
            x["voces"] = x.get("voces") or t
            self.voces = (0, _num(m, r"escucha (\d+) tomas") or 0)
            if self.tr["juez"]["t1"] is None and not self.juez_n:      # el juez mira después de escuchar
                self.tr["juez"]["t0"] = None
            self.ahora = "Escuchando lo que se dice" + (" · 0 de %d" % self.voces[1] if self.voces[1] else "")
            return True
        elif m.startswith("Voces: ") and self.tr["oido"].get("voces"):
            self._tramo("oido", t, fin=True)
            self._tramo("juez", t)
            self.ahora = "El juez mira las tomas elegidas"
            return True
        elif m.startswith(("El juez revisó antes de armar", "El juez ya había revisado", "El juez no pudo adelantar")):
            self._tramo("juez", t, fin=True)
            self.ahora = "Las tomas elegidas ya están revisadas"
            return True
        a = _JUEZ_VA.match(m)
        if a or m.startswith("juez cuadro |"):
            if self.fase != "ia":
                self._a_la_ia(t)
            self._tramo("ia", t, fin=True)
            if self.tr["oido"]["t1"] is None and self.tr["oido"]["t0"] is not None:
                self._tramo("oido", t, fin=True)
            self._tramo("juez", t)
            if a:
                self.juez_n = max(self.juez_n, int(a.group(1)))
            elif _con(2825):                          # (23-dic; VISTO: arriba «831 cuadros» y en la escena «875») la misma
                self.juez_visto += cuadros_juez(m)    # cuenta que hace la escena (datos_armado._cuenta_juez)
                self.juez_n = max(self.juez_n, self.juez_visto)
            if a or _con(2825) or not self.ahora.startswith("El juez mira"):
                self.ahora = "El juez mira las tomas elegidas" + (
                    " · %s cuadro%s" % (_miles(self.juez_n), "" if self.juez_n == 1 else "s") if self.juez_n else "")
            return True
        return False

    def _resto_ia(self, t):
        """Segundos que le quedan a la IA que mira: por la cuenta de lo que hace, y la cámara lenta por lo que dijo que dura."""
        x, p = self.tr["ia"], self.pistas
        if x["t1"] is not None:
            return 0.0
        if self.cerrada is not None and (p.get("lenta") or {"fin": True})["fin"]:
            # ya miró todo: queda juntar, ordenar y guardar (más o menos el 10 % de lo que miró)
            tope = max(15.0, 0.1 * max(0.0, self.cerrada - (x["t0"] or self.cerrada)))
            return 5.0 + tope * math.exp(-max(0.0, t - self.cerrada) / tope)
        if x["t0"] is None:
            return x["est"]
        pasado = max(0.0, t - x["t0"])
        lenta = p.get("lenta")
        if lenta and not lenta["fin"] and lenta.get("dura"):
            n = lenta["n"] / float(lenta["total"]) if lenta["total"] else 0.0
            va = max(0.0, t - lenta["t0"])
            dijo = max(lenta["dura"] - va, 0.05 * lenta["dura"])      # (avisa por toma y una puede ser media hora: MEDIDO,
            cuenta = va * (1.0 - n) / n if n > 0.02 else dijo         # «34 de 50» quieto 20 min; lo que dijo acertó: 61 y 58)
            return 20.0 + (0.7 * dijo + 0.3 * cuenta if va < lenta["dura"] else cuenta)
        f = self._f_ia()
        r_est = max(x["est"] - pasado, 0.12 * x["est"], 0.5 * (pasado - x["est"]))
        if f >= 0.03 and pasado >= 15:
            w = min(1.0, f * 1.6)
            return (1.0 - w) * r_est + w * pasado * (1.0 - f) / f
        return r_est

    def _f_ia(self):
        """0-1 de lo que la IA tiene que mirar: va una cosa tras otra, así que la que ya empezó deja hechas las de antes."""
        p, hay = self.pistas, []

        def fr(k):
            q = p.get(k)
            return 0.0 if q is None else 1.0 if q["fin"] else min(1.0, q["n"] / float(q["total"])) if q["total"] else 0.0
        vista = 0.1 * fr("ia") + 0.9 * fr("revision")
        for k, w in PESO_IA:
            if k == "fin" and k not in p and not self.espera_fin:
                continue
            hay.append((w, vista if k == "vista" else fr(k), k in p or (k == "vista" and "revision" in p)))
        ultima = max([i for i, h in enumerate(hay) if h[2]] or [-1])
        return sum(w * (1.0 if i < ultima else f) for i, (w, f, _) in enumerate(hay)) / sum(h[0] for h in hay)

    def _restos(self, t):
        """{tramo: segundos que le quedan de verdad} de «Analizar» (lo que va a la vez que otro no se suma)."""
        r, tr = {}, self.tr
        x = tr["videos"]
        if x["t1"] is None:
            f, contado = self._sub("analizar", t)
            pasado = max(0.0, t - x["t0"])
            r_est = max(x["est"] - pasado, 0.12 * x["est"], 0.5 * (pasado - x["est"]))
            w = min(1.0, f * 1.6) if contado and f >= 0.03 and pasado >= 15 else 0.0
            r["videos"] = (1.0 - w) * r_est + (w * pasado * (1.0 - f) / f if w else 0.0)
        r["ia"] = self._resto_ia(t)
        x = tr["oido"]
        if x.get("voces") and x["t1"] is None:
            n, total = self.voces
            pasado = max(0.0, t - x["voces"])
            f = n / float(total) if total else 0.0
            r["oido"] = pasado * (1.0 - f) / f if f >= 0.05 else max(x["est"] - pasado, 0.12 * x["est"], 0.5 * pasado)
        elif not x.get("voces") and tr["juez"]["t0"] is None:
            r["oido"] = x["est"]
        x = tr["juez"]
        if x["t1"] is None:
            pasado = max(0.0, t - x["t0"]) if x["t0"] is not None else 0.0
            r["juez"] = max(x["est"] - pasado, 0.2 * pasado)
        return r

    def _resto_todo(self, t):
        """(lo que le queda al paso que corre, lo que le queda a todo), de verdad: sin suavizar."""
        c = self.activo()
        if c is None:
            return 0.0, 0.0
        r = sum(self._restos(t).values()) if c == "analizar" else self._resto(c, t)
        x = self.tr["juez"]                       # ¿lo que falta sale de una cuenta o de lo que suele tardar, ya pasado?
        self.firme = not (c == "analizar" and x["t0"] is not None and x["t1"] is None and t - x["t0"] > 0.83 * x["est"])
        if c == "armar" and self._hito:           # el video que se arma lleva más de lo suyo: no «menos de 1 min» media hora
            largo = 0.3 * (t - self._hito)
            r, self.firme = (largo, False) if largo > r else (r, True)
        return r, r + sum(self.est[k] for k in self.pasos[self.pasos.index(c) + 1:])

    @staticmethod
    def _camina(f, dt, r, lleva):
        """El avance f después de dt segundos si lleva `lleva` y faltan r: llega a 1 justo cuando r se acaba. Si va por delante
        de la cuenta (lleva / (lleva + r)) la espera casi parado; si va por detrás, la alcanza: «99 %» y «faltan 10 min» a la
        vez no puede ser."""
        justo = max(0.005, r / max(1.0, lleva + r))      # la parte que de verdad falta
        n = max(1, min(60, int(dt / 5.0)))        # (tras un rato sin avisos, a pasos cortos: no se pasa de largo)
        for _ in range(n):
            g = (1.0 - f) / justo
            g = min(4.0, g * g) if g >= 1.0 else max(0.08, g ** 6)
            f = max(f, min(0.995, 1.0 - (1.0 - f) * (1.0 - min(0.9, g * dt / n / max(1.0, r)))))
        return f

    def _andar(self, t):
        """Lo que caminó todo desde la última vez (a lo sumo cada medio segundo)."""
        c = self.activo()
        dt = t - self.t_va
        if c is None or dt < 0.5:
            return
        self.t_va = t
        r, todo = self._resto_todo(t)
        self.va["todo"] = self._camina(self.va.get("todo", 0.0), dt, todo, t - self.inicio)
        if c != "analizar":                       # los demás, por su cuenta; aquí solo que no vuelvan atrás
            self.va[c] = max(self.va.get(c, 0.0), min(0.995, self._sub(c, t)[0]))
            if c in ("revisar", "master"):        # (sin una cuenta seguida: entre video y video caminan solos)
                self.va[c] = max(self.va[c], self._camina(self.va[c], dt, r, t - self.desde[c]))
            return
        self.va[c] = self._camina(self.va.get(c, 0.0), dt, r, t - self.desde[c])
        restos = self._restos(t)
        for k in ("ia", "juez"):
            x = self.tr[k]
            if x["t0"] is None or x["t1"] is not None:
                continue
            lenta = (self.pistas.get("lenta") or {"fin": True}) if k == "ia" else {"fin": False}
            if lenta["fin"] and self.cerrada is None:      # la IA, por su cuenta: lo que ya miró
                x["f"] = max(x["f"], min(0.98, self._f_ia()))
            else:                                 # el juez, la cámara lenta y juntar lo visto, por lo que les falta
                x["f"] = self._camina(x["f"], dt, restos.get(k, 0.0), t - x["t0"])
        x = self.tr["videos"]
        if x["t1"] is None:
            f, contado = self._sub("analizar", t)
            x["f"] = max(x["f"], min(0.995, f)) if contado else self._camina(x["f"], dt, restos.get("videos", 0.0), t - x["t0"])
        x, q = self.tr["oido"], self.pistas.get("oido")
        if x["t0"] is None and q is not None:     # (el sonido va a la vez que la IA: un tercio del tramo)
            x["t0"] = q["t0"]
        if x["t0"] is not None and x["t1"] is None:
            suena = 0.0 if q is None else 1.0 if q["fin"] else q["n"] / float(q["total"] or 1)
            f = 0.35 * suena + 0.65 * (self.voces[0] / float(self.voces[1]) if self.voces[1] else 0.0)
            x["f"] = max(x["f"], min(0.995, f))

    def _tramos(self, t):
        """Los tramos de «Analizar» para la barra: nombre, estado, avance, segundos (los suyos o los estimados) y su cuenta."""
        restos, out = self._restos(t), []
        # (28-dic, la persona, con el oído apagado y el juez ya mirando: «se saltó un paso o qué pasó») lo que quedó hecho de otra vez (las voces ya
        # escuchadas) no se salta: sale hecho. Solo cuando es seguro: con material nuevo el juez puede empezar y escuchar después
        repaso = bool((self.pistas.get("ia") or {}).get("repaso") or (self.cerrada and not self.pistas))
        seguro = repaso or self.juez_n or self.tr["juez"]["t1"] is not None
        for i, (k, nombre) in enumerate(TRAMOS):
            x, d = self.tr[k], ""
            e = "pendiente" if x["t0"] is None else "activo" if x["t1"] is None else "hecho"
            if k == "oido":                       # dos ratos: el sonido (a la vez que la IA) y lo que se dice; no lo de en medio
                q = self.pistas.get("oido") or {}
                s = (q.get("tf") or q.get("tn") or 0.0) - (q.get("t0") or 0.0)
                s += (x["t1"] or t) - x["voces"] + restos.get(k, 0.0) if x.get("voces") else 0.0 if x["t1"] else x["est"]
                d = duracion(s) if e == "hecho" else ""
            elif e == "hecho":
                s = x["t1"] - x["t0"]
                d = duracion(s)
            else:
                s = x["est"] if e == "pendiente" else t - x["t0"] + restos.get(k, 0.0)
            if e == "activo":
                if k == "videos" and self.cuenta[1]:
                    d = "%s de %s" % (_miles(self.cuenta[0]), _miles(self.cuenta[1]))
                elif k == "ia":
                    q = next((self.pistas[j] for j in ("revision", "tomas", "detalle", "fin", "lenta", "ia")
                              if j in self.pistas and not self.pistas[j]["fin"] and self.pistas[j]["total"]), None)
                    d = "%s de %s" % (_miles(q["n"]), _miles(q["total"])) if q and not q.get("repaso") else ""
                    # al rearmar no mira nada: lo repasa
                    if not d and ((self.pistas.get("ia") or {}).get("repaso") or (self.cerrada and not self.pistas)):
                        d = "ya lo vio todo"
                elif k == "oido":
                    q = self.pistas.get("oido")
                    if self.voces[1]:
                        d = "%d de %d" % self.voces
                    elif q and q["fin"]:          # el sonido, hecho; lo que se dice, después de la IA: lo que tardará
                        e, d = "espera", "~" + duracion(max(60.0, x["est"]))
                    elif q and q["total"]:
                        d = "%d de %d" % (q["n"], q["total"])
                elif k == "juez" and self.juez_n:
                    d = "%s cuadro%s" % (_miles(self.juez_n), "" if self.juez_n == 1 else "s")
            ya = e == "pendiente" and seguro and any(self.tr[j]["t0"] is not None for j, _ in TRAMOS[i + 1:])
            out.append({"n": nombre, "e": "hecho" if ya else e, "f": 1.0 if ya else round(x["f"], 3), "s": self._quieto("a." + k, s, e), "d": d})
        return out

    def _tramos_videos(self, c, t):
        """Los tramos de «Armar» y «Renderizar»: cada video, por lo que pesa, y cuánto lleva."""
        if c == "render":
            hechas = self.salidos                 # los que ya salieron, primero: la barra se llena de izquierda a derecha
            u = sorted(self._universo(), key=lambda e: 0 if e in hechas else 1 if self.partes.get(e) or e == getattr(self, "rinde", None) else 2)
            pesos, va = [self._peso(e) for e in u], self.partes
        else:
            u, pesos, va = self._por_armar(t)
            hechas = self.arm_hechas
        if not 2 <= len(u) <= 9:
            return []
        out = []
        for e, p in zip(u, pesos):
            f = 1.0 if e in hechas else va.get(e, 0.0) if e else 0.0
            corre = e not in hechas and (f > 0 or (c == "render" and e == getattr(self, "rinde", None)))
            out.append({"n": _version(e) if e else "", "e": "hecho" if e in hechas else "activo" if corre else "pendiente",
                        "f": round(f, 3), "s": round(p, 1), "d": "%d %%" % round(100 * f) if corre and c == "render" else ""})
        return out

    def _por_armar(self, t):
        """([etiqueta] de lo que se arma, su peso, {la de ahora: lo que lleva 0-1}): uno de 30 min cuesta diez de los cortos
        (MEDIDO el 23-dic: 8 min el de 30, 1 min el vertical, 2-40 s cada plantilla; contados iguales iba en 14 %)."""
        u = list(self.versiones)
        u += [e for e in sorted(self.arm_hechas) if e not in u]
        u += [""] * max(0, self.n_arm - len(u))
        pesos = [30.0 + 0.25 * self._peso(e) if e else 60.0 for e in u]
        i = next((i for i, e in enumerate(u) if e not in self.arm_hechas), None)
        if i is None:
            return u, pesos, {}
        cada = max(MIN_EST, max(MIN_EST, self.est.get("armar", 0.0)) * pesos[i] / sum(pesos))
        va = 0.95 * (1.0 - math.exp(-max(0.0, t - (self._hito or self.desde.get("armar", t))) / cada))
        return u, pesos, {u[i]: va}

    def _quieto(self, k, s, e=""):
        """Los segundos con que se reparte la barra: no se mueven por poco (los tramos no bailan con cada dato)."""
        antes = self._anchos.get(k)
        if antes is None or antes[1] != e or abs(s - antes[0]) > max(5.0, 0.2 * antes[0]):
            self._anchos[k] = (round(float(s), 1), e)
        return self._anchos[k][0]

    def _medido(self, c):
        """¿Lo que le falta al paso sale de su velocidad de verdad? (el render, con un video fuera o su primera parte hecha)"""
        return c == "render" and _con(2852) and (bool(self.salidos) or self.render >= 0.17)

    def _estado_unido(self, t):
        """estado(), con «Analizar» en un solo paso y todo caminando por lo que falta."""
        self._andar(t)
        activo, corre = self.activo(), self.terminado is None
        r_paso, r_todo = self._resto_todo(t)
        pasos = {}
        for c in self.pasos:
            e = self.estado_paso[c]
            d = {"estado": e, "detalle": "", "tiempo": "", "pct": -1.0, "desde": 0.0, "resta": -1.0, "est": -1.0,
                 "ancho": 0.0, "tramos": "", "fase": self.fase if c == "analizar" else c}
            if e == "activo":
                sub, contado = (self.va.get(c, 0.0), True) if c == "analizar" else self._sub(c, t)
                d["pct"] = round(max(self.va.get(c, 0.0), min(0.995, sub)), 3)
                tr = self._tramos(t) if c == "analizar" else self._tramos_videos(c, t) if c in ("armar", "render") else []
                d["tramos"] = json.dumps(tr, ensure_ascii=False) if tr else ""
                d["detalle"] = next((x["d"] for x in reversed(tr) if x["e"] == "activo" and x["d"]), "") \
                    if c == "analizar" else self._detalle(c, sub, contado)
                if corre:
                    d["desde"] = self.desde[c] * 1000.0
                    dicho = self.dice.setdefault(c, _Falta()).poner(r_paso, t, self.firme, c, self._medido(c))
                    d["resta"] = -2.0 if dicho is None else float(round(dicho, -1))
                    if c == "render" and _con(2852):       # lo que le falta al video que sale ahora
                        s = next(iter(self.salen(t).values()), t) - t
                        d["sale"] = float(round(s / 5.0) * 5) if s < 90 else float(round(s / 30.0) * 30)
                    d["ancho"] = self._quieto(c, t - self.desde[c] + r_paso, e)
                else:
                    d["tiempo"] = duracion(t - self.desde[c])
                    d["ancho"] = self._quieto(c, t - self.desde[c], e)
            elif e == "hecho":
                d["detalle"], d["pct"] = self._resumen(c), 1.0
                if c in self.desde and c in self.hasta:
                    s = self.hasta[c] - self.desde[c]
                    d["tiempo"], d["ancho"] = duracion(s), round(s, 1)
            elif e == "pendiente":
                d["est"] = float(round(self.est[c]))
                d["ancho"] = self._quieto(c, self.est[c], e)
            pasos[c] = d
        self.f = max(self.f, min(0.99, self.va.get("todo", 0.0)))
        resto = None
        if activo is not None and corre:
            resto = self.dice.setdefault("todo", _Falta()).poner(r_todo, t, self.firme, activo, self._medido(activo))
            if resto is not None and pasos[activo]["resta"] > resto:      # lo del paso nunca es más que lo de todo
                pasos[activo]["resta"] = float(round(resto, -1))
        return {"pasos": pasos, "f": self.f, "resto": resto, "ahora": self.ahora, "activo": activo,
                "tarde": activo is not None and corre and resto is None, "pasado": t - self.inicio}

    # ---------------------------------------------------------------- lo que se muestra
    def _f_tiempo(self, c, t):
        """Sin cuenta: por el tiempo estimado (90 % al llegar a lo estimado; despues sigue, cada vez mas lento)."""
        est = max(MIN_EST, self.est.get(c, 0.0))
        x = max(0.0, t - self.desde.get(c, t)) / est
        return 0.9 * x if x < 1 else 0.9 + 0.09 * (1.0 - math.exp(-(x - 1.0)))

    def _f_pistas(self, t):
        """«IA y oído»: lo que llevan las pistas, cada una por su peso. Entre dos avisos (la IA avisa cada 10 tomas: en
        la boda del 23-nov pasaron 5 min sin ninguno) sigue a la velocidad que lleva, sin pasar del aviso siguiente:
        el % no se queda quieto ni promete mas de lo que se ve."""
        p = self.pistas
        if not p:
            return None

        def fr(nombre):
            q = p[nombre]
            if q["fin"]:
                return 1.0
            tot = q["total"] or (p["ia"]["total"] if nombre == "revision" and "ia" in p else 0)  # las mismas tomas
            if not tot:
                return 0.0
            if q["n"] > 0 and q["tn"] - q["t0"] >= 1:
                ritmo = q["n"] / (q["tn"] - q["t0"])
            else:                                     # aun sin avisos: al ritmo de lo estimado para el paso
                ritmo = tot / max(MIN_EST, self.est.get("ia", 0.0))
            paso = max(1, q["paso"] or min(10, tot))
            # se acerca al aviso siguiente cada vez mas despacio (63 % de ese tramo en lo que deberia tardar, 95 % en
            # el triple): siempre se mueve y nunca pasa de lo que de verdad va a decir el aviso
            visto = q["n"] + paso * (1.0 - math.exp(-ritmo * max(0.0, t - q["tn"]) / paso))
            return min(1.0, visto / float(tot))
        q = p.get("lenta")
        if q and q.get("dura") and not q["fin"] and all(v["fin"] for k, v in p.items() if k != "lenta"):
            # (16-dic, mejora 2319) solo queda la revisión lenta y dijo cuánto tarda: el paso va por tiempo (lo de antes
            # vale lo que tardó; con su peso fijo, un «detalle» de 11 s valía de golpe el 37 % del paso)
            antes = max(0.0, q["t0"] - self.desde.get("ia", q["t0"]))
            return (antes + fr("lenta") * q["dura"]) / (antes + q["dura"])
        partes = []
        if "personas" in p:
            partes.append(("personas", fr("personas")))
        if "ia" in p or "revision" in p:
            fi = fr("ia") if "ia" in p else 1.0
            partes.append(("vista", 0.33 * fi + (0.67 * fr("revision") if "revision" in p else 0.0)))
        if "oido" in p:
            partes.append(("oido", fr("oido")))
        if "detalle" in p:
            partes.append(("detalle", fr("detalle")))
        if "fin" in p or self.espera_fin:
            partes.append(("fin", fr("fin") if "fin" in p else 0.0))
        if "lenta" in p:
            partes.append(("lenta", fr("lenta")))
        return sum(PESO_PISTA[k] * v for k, v in partes) / sum(PESO_PISTA[k] for k, _ in partes)

    def _sub(self, c, t):
        """(avance 0-1 del paso, True si sale de una cuenta de verdad)."""
        if c == "analizar" and self.cuenta[1]:
            f = self.cuenta[0] / float(self.cuenta[1])
            if self.n_vid:                            # lo que tarda son los videos (una foto: 0,02 s; un video: ~5 s)
                f = 0.15 * f + 0.85 * min(1.0, len(self.vids) / float(self.n_vid))
            return f, True
        if c == "ia":
            f = self._f_pistas(t)
            if f is not None:
                return f, True
        if c == "armar" and self.unido and (self.davinci or self.listas):
            u, pesos, va = self._por_armar(t)
            hecho = sum(p * (1.0 if e in self.arm_hechas else va.get(e, 0.0)) for e, p in zip(u, pesos))
            return 0.05 + 0.95 * hecho / max(1.0, sum(pesos)), True
        if c == "armar" and (self.davinci or self.listas):
            # lo ya armado y, entre uno y otro, lo que va del que se arma (se acerca al siguiente sin llegar: el
            # avance nunca se queda quieto ni promete lo que aun no se ve)
            n = float(max(1, self.n_arm))
            cada = max(MIN_EST, 0.85 * max(MIN_EST, self.est.get("armar", 0.0)) / n)
            va = 0.9 * (1.0 - math.exp(-max(0.0, t - (self._hito or self.desde.get(c, t))) / cada))
            return 0.15 + 0.85 * min(n, self._armados() + va) / n, True
        if c == "render" and self.render > 0:
            return self.render, True
        if c == "master" and self.master:
            # (2-dic) «Masterizar» lleva también la comprobación del video ya hecho (la IA, proxies, plantillas): el
            # audio de todos es la mitad; lo demás avanza con el tiempo estimado, sin llegar al 100 % antes de terminar
            n = self.total_render()
            f = 0.5 * min(1.0, self.master / float(n))
            if self.master >= n:
                f = 0.5 + 0.45 * self._f_tiempo(c, t)
            return f, True
        return self._f_tiempo(c, t), False

    def _resto(self, c, t):
        """Lo que le queda al paso de ahora: lo estimado y, en cuanto hay cuenta, a la velocidad real."""
        est = max(MIN_EST, self.est.get(c, 0.0))
        pasado = max(0.0, t - self.desde.get(c, t))
        sub, contado = self._sub(c, t)
        # (3-dic, la persona: «si el paso 1 dice que termina en un minuto es mentira, termina en más») pasado lo estimado
        # quedaba el 12 % de lo estimado PARA SIEMPRE («menos de 1 min» durante 10 min). Ahora, sin cuenta, lo que queda
        # crece con lo que ya lleva (se supone que va por la mitad de lo que de verdad tarda)
        r_est = max(est - pasado, 0.12 * est, (pasado - est) * 0.5 if pasado > est else 0.0)
        if contado and sub >= 0.03 and pasado >= 15:
            # (23-dic, mejora 2852; VISTO en la boda 62: con seis de los siete videos ya renderizados aún decía 25 min y
            # quedaban 5) lo estimado del render es de otros videos y otros días: en cuanto sale el primero manda su velocidad
            w = min(1.0, sub * (6.0 if c == "render" and _con(2852) else 1.6))
            # (VISTO: «Terminando…» dos minutos y medio) con los volúmenes puestos quedan la última mirada y guardar los
            # proyectos, que no van a ese paso: manda lo que suele tardar
            if c == "master" and self.master >= self.total_render() and _con(2852):
                w = 0.0
            return (1.0 - w) * r_est + w * pasado * (1.0 - sub) / sub
        return r_est

    def tarde(self, c, t):
        """(3-dic) El paso ya pasó lo estimado y no hay una cuenta de verdad: no se promete un número."""
        est = max(MIN_EST, self.est.get(c, 0.0))
        return t - self.desde.get(c, t) > est * 1.1 and not self._sub(c, t)[1]

    def _detalle(self, c, sub, contado):
        if c == "analizar":
            return "%d de %d" % self.cuenta if self.cuenta[1] else "Revisando"
        if c == "armar":
            if self.unido and self.davinci:       # «1 de 7» = el que se arma ahora (como al renderizar)
                return "%d de %d" % (min(len(self.arm_hechas) + 1, self.n_arm), max(1, self.n_arm))
            k = self._armados()
            return "%d de %d" % (min(k, self.n_arm), self.n_arm) if k else ("Preparando" if self.davinci
                                                                             else "Abriendo DaVinci")
        if c == "master":
            n = self.total_render()
            return "%d de %d" % (min(self.master, n), n) if self.master else ""
        if c == "render" and self.total_render() > 1 and (self.salidos or self.n_render):
            # (2-dic) de a un video: «2 de 3» = el que sale ahora (el % de todo el render va en el aro)
            return "%d de %d" % (min(len(self.salidos) + 1, self.total_render()), self.total_render())
        if c in ("ia", "render"):
            return "%d %%" % int(round(sub * 100)) if contado else "Empezando"
        return ""

    def _resumen(self, c):
        """Lo que hizo un paso ya hecho («654 archivos», «3 versiones»)."""
        plural = lambda n, uno, varios: "%d %s" % (n, uno if n == 1 else varios)
        if c in self.sin_hacer:
            return "No hizo falta"
        if c == "analizar" and self.unido and getattr(self, "archivos", 0):      # (no los 17 de las capturas de la intro)
            return plural(self.archivos, "archivo", "archivos")
        if c == "analizar" and self.cuenta[1]:
            return plural(self.cuenta[1], "archivo", "archivos")
        if c == "ia" and self.pistas.get("ia", {}).get("total"):
            return plural(self.pistas["ia"]["total"], "toma", "tomas")
        if c == "armar" and self.listas:
            return plural(len(self.listas), "versión", "versiones") + (
                " y %s" % plural(self.plantillas[1], "plantilla", "plantillas") if self.plantillas[1] else "")
        if c == "render":
            n = len(self.salidos)
            return plural(n, "video", "videos") if n else ""
        if c == "master" and self.master:
            return plural(self.master, "video", "videos")
        return ""

    def estado(self, t=None):
        """{"pasos": {clave: {estado, detalle, tiempo, pct, desde}}, "f", "resto" (s o None), "ahora", "activo"}.
        desde = milisegundos de la epoca del paso que corre (la ventana cuenta), 0 si no corre."""
        t = time.time() if t is None else float(t)
        if self.terminado is not None:
            t = min(t, self.terminado)
        if self.unido:
            return self._estado_unido(t)
        activo = self.activo()
        pasos, hecho, total = {}, 0.0, 0.0
        for c in self.pasos:
            e = self.estado_paso[c]
            est = max(MIN_EST, self.est[c]) if (e == "activo" or c in self.desde) else self.est[c]
            total += est
            d = {"estado": e, "detalle": "", "tiempo": "", "pct": -1.0, "desde": 0.0, "resta": -1.0}
            if e == "activo":
                sub, contado = self._sub(c, t)
                hecho += est * min(1.0, sub)
                d["detalle"] = self._detalle(c, sub, contado)
                d["pct"] = round(min(1.0, sub), 3) if contado else -1.0
                if self.terminado is None:
                    d["desde"] = self.desde[c] * 1000.0
                else:
                    d["tiempo"] = duracion(self.terminado - self.desde[c])
            elif e == "hecho":
                hecho += est
                d["detalle"] = self._resumen(c)
                if c in self.desde and c in self.hasta:
                    d["tiempo"] = duracion(self.hasta[c] - self.desde[c])
            pasos[c] = d
        self.f = max(self.f, min(0.99, hecho / total) if total > 0 else 0.0)
        resto = None
        if activo is not None and self.terminado is None:
            # (2-dic, VISTO: «faltan 54 min · este paso: faltan ~199 min») lo que le queda al paso sale del MISMO
            # calculo que el total (antes la ventana lo sacaba aparte, del % del paso): el total nunca es menor
            r_paso = self._resto(activo, t)
            despues = sum(self.est[c] for c in self.pasos[self.pasos.index(activo) + 1:])
            if self.tarde(activo, t):                 # (3-dic) -2: «tarda más de lo pensado», sin número inventado
                pasos[activo]["resta"] = -2.0
            elif despues >= 60:                       # (si es lo ultimo que queda, el total ya lo dice)
                pasos[activo]["resta"] = float(round(r_paso, -1))     # (de 10 en 10 s: no reenvia la fila por nada)
            r = r_paso + despues
            fin = t + r
            if self._fin is None:
                self._fin = fin
            else:                                    # se acerca a la nueva hora poco a poco (por tiempo, no por linea)
                a = 1.0 - math.exp(-max(0.0, t - self._t_fin) / SUAVE_S)
                self._fin += a * (fin - self._fin)
            self._t_fin = t
            resto = max(0.0, self._fin - t, r_paso)
        return {"pasos": pasos, "f": self.f, "resto": resto, "ahora": self.ahora, "activo": activo,
                "pasado": t - self.inicio}

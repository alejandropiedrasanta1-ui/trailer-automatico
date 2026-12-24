# -*- coding: utf-8 -*-
"""i18n.py - El idioma de la ventana (8-dic, mejora 68: «interfaz en inglés»).

El programa se escribe en español; con el idioma en inglés (Ajustes > «English», o TRAILER_IDIOMA=en) lo que se VE se
traduce al mostrarse, sin tocar el código de cada texto:
  - tr(texto): los embudos de la ventana (popups, avisos, subtítulo, menús, Ajustes) lo pasan por aquí;
  - traducir_widgets(raiz): las etiquetas y botones ya creados (pestañas, barra) se traducen de una pasada;
  - Traductor (QTranslator): los qsTr("…") de los QML, con el mismo diccionario.
El REGISTRO y lo que dice el armado siguen en español: la ventana los lee con expresiones regulares en español (si se
tradujeran, dejaría de entenderlos). Un texto sin traducción sale en español, nunca vacío. Cambiar el idioma pide
volver a abrir el programa (muchos textos se ponen al crear la ventana)."""
import os
import re

_IDIOMA = {"v": None}


def idioma():
    """«es» o «en». TRAILER_IDIOMA manda; si no, lo guardado en Ajustes (QSettings de la ventana)."""
    if _IDIOMA["v"] is None:
        v = (os.environ.get("TRAILER_IDIOMA") or "").strip().lower()
        if v not in ("es", "en"):
            try:
                from PySide6.QtCore import QSettings
                v = str(QSettings("TrailerAutomatico", "ventana").value("idioma", "es") or "es")
            except Exception:
                v = "es"
        _IDIOMA["v"] = "en" if v == "en" else "es"
    return _IDIOMA["v"]


def ingles():
    return idioma() == "en"


def poner_idioma(cod):
    """Guarda el idioma (se aplica al volver a abrir)."""
    try:
        from PySide6.QtCore import QSettings
        QSettings("TrailerAutomatico", "ventana").setValue("idioma", "en" if cod == "en" else "es")
    except Exception:
        pass


EN = {
    # pestañas, barra del Inicio y botones
    "Inicio": "Home", "Horizontal": "Horizontal", "Vertical": "Vertical", "Ajustes": "Settings",
    "Tráilers": "Trailers", "Plantillas": "Templates", "Material": "Footage", "Textos": "Text",
    "Empezar": "Start", "Pon el nombre": "Add the name", "Cancelar": "Cancel", "Entendido": "Got it",
    "Sí": "Yes", "No": "No", "Cerrar": "Close", "Listo": "Done", "Copiar": "Copy", "Borrar": "Delete",
    "Escuchar": "Listen", "Activa": "Active", "En uso": "In use", "Volver al inicio": "Back to home",
    "Abrir carpeta": "Open folder", "Instalar ahora": "Install now", "Ver el detalle": "See details",
    "Borrar caché": "Clear cache", "Quitar": "Remove", "Guardar": "Save", "Continuar": "Continue",
    "Dejarlo así": "Leave it", "Vaciar": "Empty", "Armar sin renderizar": "Build without rendering",
    "Continuar el armado": "Resume the build", "Ver el registro": "View the log", "Empezar de nuevo": "Start over",
    # títulos de popup
    "Atención": "Heads up", "Confirma": "Please confirm", "Algo falló": "Something went wrong", "Aviso": "Notice",
    "¿Borrar la caché?": "Clear the cache?", "Falta espacio en el disco": "Not enough disk space",
    "Vaciar la cola": "Empty the queue", "Diagnóstico del equipo": "System diagnostics",
    # menú del logo
    "Clasificación del evento": "Event breakdown", "Abrir DaVinci Resolve": "Open DaVinci Resolve",
    "Videos terminados": "Finished videos", "Eventos anteriores": "Previous events",
    "Nombres originales": "Original file names", "Carpeta del programa": "Program folder",
    "Cambiar la carpeta de eventos terminados…": "Change the finished-events folder…",
    "Armar solo al soltar una carpeta": "Build as soon as a folder is dropped",
    "Apagar la PC al terminar": "Shut down the PC when done",
    "Ruido de DaVinci: usar el del clip actual": "DaVinci noise: use the current clip's",
    "Ruido de DaVinci: volver al del programa": "DaVinci noise: back to the program's",
    "Ver lo que va haciendo": "See what it's doing", "Agregar evento…": "Add event…", "Empezar ahora": "Start now",
    "Cambiar el orden": "Change the order",
    # pasos y estados
    "Analizar": "Analyze", "Armar": "Build", "Renderizar": "Render", "Masterizar": "Master", "Revisar": "Review",
    "Revisar material": "Review footage", "IA y oído": "AI and listening", "Plan y ritmo": "Plan and rhythm",
    "Armar versiones": "Build versions", "Abrir DaVinci": "Open DaVinci", "Analizando": "Analyzing",
    "Armando timelines": "Building timelines", "Renderizando": "Rendering", "Masterizando": "Mastering",
    "Revisando con IA": "Reviewing with AI", "Revisando el material": "Reviewing the footage",
    "Revisando antes del render": "Checking before render", "Revisión antes del render": "Pre-render check",
    "Viendo cada toma con la IA": "The AI is looking at every shot", "La IA mira el detalle": "The AI checks the detail",
    "La IA local revisa": "The local AI reviews", "Escuchando el audio": "Listening to the audio",
    "Audio final": "Final audio", "Audio masterizado": "Mastered audio", "Proxies y plantillas": "Proxies and templates",
    "Conectando con DaVinci": "Connecting to DaVinci", "Cancelado": "Cancelled",
    "En cola": "Queued", "Armando…": "Building…", "Armada": "Built", "Armado": "Built", "Renderizado": "Rendered", "Armada en DaVinci": "Built in DaVinci",
    "No salió": "Failed", "No se pudo renderizar": "Could not render", "Empezando…": "Starting…",
    "Todo listo": "All done", "Revisa los videos": "Check the videos", "Trabajando": "Working", "Error": "Error",
    "¡Listo!": "Done!", "LO QUE HACE AHORA": "WHAT IT'S DOING NOW", "LO ÚLTIMO QUE HIZO": "THE LAST THINGS IT DID", "VIDEOS": "VIDEOS",
    "VIDEOS VERTICALES": "VERTICAL VIDEOS", "MÚSICA": "MUSIC", "INTRO": "INTRO", "IA": "AI", "Luz": "Light",
    "Nitidez": "Sharpness", "Calidad": "Quality", "QUEDA ESTA": "KEEPING THIS ONE", "FUERA": "OUT", "EN TU EVENTO": "IN YOUR EVENT",
    "EN TODAS": "IN ALL", "Speed ramp": "Speed ramp", "así corta": "how it cuts", "capítulo ": "chapter ",
    "mínimo ": "minimum ", "los demás: ": "the rest: ", "Voz original en": "Original voice in",
    # Ajustes
    "Interruptores": "Switches", "Licencia": "License", "Programa": "Program", "Salida": "Output", "Caché": "Cache",
    "Caché de render": "Render cache", "Borrando…": "Deleting…", "Buscando actualizaciones…": "Checking for updates…",
    "Sin licencia": "No license", "Tu clave": "Your key", "Toca para activar": "Tap to activate",
    "Toca para verla o activarla": "Tap to view or activate it", "Desde el código": "From source",
    "No toca tu material": "Never touches your footage", "En Videos › PROXIES": "In Videos › PROXIES",
    "Menos movimiento": "Reduce motion", "Sin adornos que se repiten ni deslizamientos":
        "No looping flourishes or sliding", "Aviso al celular": "Phone notification",
    "API para IAs y programas": "API for AIs and programs", "API · MCP": "API · MCP", "English": "English",
    "Interfaz en inglés (al volver a abrir)": "English interface (after restarting)",
    "Color natural limpio en cada toma": "Clean natural color on every shot",
    "DaVinci fluido al retocar": "Smooth DaVinci when retouching", "Etiquetas y estrellas": "Tags and stars",
    "IA solo en las tomas agrandadas": "AI only on enlarged shots",
    "Los del celular entran al horizontal": "Phone clips go into the horizontal",
    "Momento y calidad en el archivo": "Moment and quality in the file", "Motion Deblur en lo clave":
        "Motion Deblur on key shots", "Movimiento fluido sin saltos": "Smooth motion without jumps",
    "Más detalle en lo vertical": "More detail in vertical clips", "Rescatar movidas": "Rescue shaky shots",
    "Speed Warp: render +47 % donde inventa": "Speed Warp: render +47 % where it interpolates",
    "Super Scale x2": "Super Scale x2", "UltraNR en todas las tomas": "UltraNR on every shot",
    "UltraSharpen (IA) en el nodo 2": "UltraSharpen (AI) on node 2", "Hoy: 1080p H.265 a 25 Mbps":
        "Now: 1080p H.265 at 25 Mbps", "Sin pedir": "Not requested",
    "Igualar luz y color": "Match light and color", "Quitar ruido": "Remove noise",
    "Usar videos verticales": "Use vertical clips", "Entregar en 4K": "Deliver in 4K",
    "Proxies para editar": "Proxies for editing", "Cerrar lo pesado": "Close heavy apps",
    "Google, Photoshop, Spotify y otros, al armar": "Google, Photoshop, Spotify and others, while building",
    "Te avisa en el teléfono al terminar o fallar": "Notifies your phone when it finishes or fails",
    "Claude Code u otro programa le dan órdenes": "Claude Code or another program can control it",
    "Abrir": "Open", "Al día": "Up to date", "Al día · buscar actualizaciones": "Up to date · check for updates",
    # Inicio, plantillas y formularios
    "Frase (opcional)": "Phrase (optional)", "Fecha del evento": "Event date",
    "Por ejemplo: Hoy empieza mi historia": "For example: Today my story begins", "Por ejemplo: ": "For example: ",
    "Suelta aquí un video": "Drop a video here", "Suelta para convertirlo en plantilla": "Drop to turn it into a template",
    "Hay más abajo: usa la rueda": "There's more below: scroll down",
    "Marca las plantillas que quieras: cada una sale como un video más.":
        "Tick the templates you want: each one becomes one more video.",
    "Reel, TikTok o CapCut: se copian sus cortes y su música": "Reel, TikTok or CapCut: its cuts and music are copied",
    "· rápido y cámara lenta en tomas de acción": "· fast and slow motion on action shots",
    "Todavía no tienes plantillas de ": "You don't have templates yet for ",
    "Cola vacía.": "Queue is empty.", "Espera a que termine lo que está haciendo.": "Wait until the current job finishes.",
    "Timelines armadas en DaVinci (sin render).": "Timelines built in DaVinci (no render).",
}

# textos con números o nombres dentro: (patrón, plantilla en inglés)
_PATRONES = [
    (r"^Listo · (\d+:\d\d)$", "Done · \\1"),
    (r"^(\d+) de (\d+) videos salieron$", "\\1 of \\2 videos came out"),
    (r"^(\d+) de (\d+) videos en «(.+)»$", "\\1 of \\2 videos in «\\3»"),
    (r"^Terminado: (\d+) videos con audio a -14 LUFS(.*)\.$", "Finished: \\1 videos with audio at -14 LUFS\\2."),
    (r"^Error: (.+)$", "Error: \\1"),
    (r"^Cola de eventos( \(\d+\))?…$", "Event queue\\1…"),
    (r"^Calidad de imagen \(cuadros nítidos y con luz\): (\d+)/100 de media(.*)\.$",
     "Image quality (sharp, well-lit frames): \\1/100 on average\\2."),
    (r"^(\d+) fotos · (\d+) videos?$", "\\1 photos · \\2 videos"),
    (r"^(\d+) fotos$", "\\1 photos"),
    (r"^(.*)buscar actualizaciones$", "\\1check for updates"),
    (r"^Al día · (.*)$", "Up to date · \\1"),
    (r"^En (\d+) de (\d+) equipos$", "On \\1 of \\2 computers"),
    (r"^(\d+) videos?$", "\\1 videos"),
    (r"^([\d, ]+) y (\d+) min$", "\\1 and \\2 min"),
    (r"^([\d, ]+) y (\d+) min · (.+)$", "\\1 and \\2 min · \\3"),
    (r"^Sin espacio para renderizar: libera espacio y vuelve a pulsar ▶\.$",
     "Not enough space to render: free some space and press ▶ again."),
    (r"^Analizando mientras esperas: (\d+) de (\d+)$", "Analyzing while you wait: \\1 of \\2"),
]
_PATRONES = [(re.compile(a), b) for a, b in _PATRONES]


def traducir(texto):
    """El texto en el idioma de la ventana (en español: tal cual)."""
    if not texto or not ingles() or not isinstance(texto, str):
        return texto
    t = EN.get(texto)
    if t is not None:
        return t
    limpio = texto.strip()
    if limpio != texto and limpio in EN:
        return texto.replace(limpio, EN[limpio])
    for pat, plant in _PATRONES:
        m = pat.match(texto)
        if m:
            return m.expand(plant)
    return texto


def tr(texto, **kw):
    return traducir(texto.format(**kw) if kw else texto)


def traducir_widgets(raiz):
    """Las etiquetas, botones y campos ya creados bajo `raiz`, de una pasada (solo en inglés)."""
    if not ingles():
        return 0
    from PySide6.QtWidgets import QLabel, QAbstractButton, QLineEdit
    n = 0
    for clase in (QLabel, QAbstractButton):
        for w in raiz.findChildren(clase):
            t = w.text()
            nuevo = traducir(t)
            if nuevo != t:
                w.setText(nuevo)
                n += 1
    for w in raiz.findChildren(QLineEdit):
        t = w.placeholderText()
        if traducir(t) != t:
            w.setPlaceholderText(traducir(t))
            n += 1
    return n


def traducir_menu(menu):
    """Las acciones de un QMenu (y sus submenús), antes de mostrarlo."""
    if not ingles():
        return
    for a in menu.actions():
        if a.menu() is not None:
            traducir_menu(a.menu())
        t = a.text()
        if t and traducir(t) != t:
            a.setText(traducir(t))


_TRADUCTOR = {}


def instalar(app):
    """En inglés: el traductor de los qsTr() de los QML (antes de cargar el primero)."""
    if not ingles() or "t" in _TRADUCTOR:
        return
    from PySide6.QtCore import QTranslator

    class Traductor(QTranslator):
        def translate(self, contexto, texto, desambiguacion=None, n=-1):
            t = traducir(texto)
            return t if t != texto else None

        def isEmpty(self):
            return False
    t = Traductor(app)
    app.installTranslator(t)
    _TRADUCTOR["t"] = t

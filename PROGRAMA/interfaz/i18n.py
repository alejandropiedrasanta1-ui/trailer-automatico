# -*- coding: utf-8 -*-
"""i18n.py - El idioma de la ventana (8-dic, mejora 68: «interfaz en inglés»).

El programa se escribe en español; con el idioma en inglés (Ajustes > «English», o TRAILER_IDIOMA=en) lo que se VE se
traduce al mostrarse, sin tocar el código de cada texto:
  - tr(texto): los embudos de la ventana (popups, avisos, subtítulo, menús, Ajustes) lo pasan por aquí;
  - traducir_widgets(raiz): las etiquetas y botones ya creados (pestañas, barra) se traducen de una pasada;
  - instalar(app): los qsTr("…") de los QML, con el mismo diccionario (un traductor nativo de Qt y, detrás, el de Python).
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
                import rutas
                v = str(rutas.ajustes_ventana().value("idioma", "es") or "es")
            except Exception:
                v = "es"
        _IDIOMA["v"] = "en" if v == "en" else "es"
    return _IDIOMA["v"]


def ingles():
    return idioma() == "en"


def cambia_algo():
    """Si lo que se ve pasa por algún cambio: el inglés, o los textos sin DaVinci."""
    return ingles() or os.environ.get("TRAILER_EDITOR") == "propio"


def poner_idioma(cod):
    """Guarda el idioma (se aplica al volver a abrir)."""
    try:
        import rutas
        rutas.ajustes_ventana().setValue("idioma", "en" if cod == "en" else "es")
    except Exception:
        pass


EN = {
    "Cancelado: lo ya armado sigue en DaVinci": "Cancelled: what’s built stays in DaVinci", "en pausa": "on hold",
    # pestañas, barra del Inicio y botones
    "Inicio": "Home", "Horizontal": "Horizontal", "Vertical": "Vertical", "Ajustes": "Settings",
    "Tráilers": "Trailers", "Plantillas": "Templates", "Material": "Footage", "Textos": "Text",
    "Empezar": "Start", "Pon el nombre": "Add the name", "Cancelar": "Cancel", "Entendido": "Got it",
    # (25-dic) armando sin DaVinci, y para editar en otro programa
    "Preparar": "Get ready", "Preparando todo": "Getting ready", "Todo a punto": "All set", "Acabado": "Finishing", "Material a punto": "Footage ready",
    "Ordenando tus tomas": "Sorting your shots", "Escuchando votos y brindis": "Listening for vows and toasts", "Dejando todo editable": "Making it editable",
    "Sigo donde iba": "Picking up where I was", "Lo ya armado se guarda.": "What's already built is saved.", "Se arma otra vez desde cero.": "It will be built again from scratch.",
    "Más fluido al retocar": "Smoother when retouching", "Míralo": "Check it",
    "Editar en Premiere": "Edit in Premiere", "Preparando para editar": "Getting it ready to edit", "Preparando para editar…": "Getting it ready to edit…",
    "Ahora, en DaVinci": "Now, in DaVinci", "Ahora, en Premiere": "Now, in Premiere", "Listo en DaVinci": "Ready in DaVinci", "Ya puedes editarlo": "You can edit it now",
    "Abre un proyecto": "Open a project", "Cierra y abre DaVinci": "Reopen DaVinci", "Importar": "Import", "Importar línea": "Import timeline", "Pega y abre": "Paste and open",
    "Doble clic": "Double-click", "No me sale": "It's not there", "Abrir": "Open", "¿Dónde lo editas?": "Where will you edit it?", "Ver los videos": "See the videos",
    "¿Retocar un video?": "Want to retouch a video?", "Instala DaVinci (gratis) o Premiere.": "Install DaVinci (free) or Premiere.", "Aún no hay qué editar": "Nothing to edit yet",
    "Sale solo al armar tu primer video.": "It shows up when you build your first video.", "Espera a que termine: después podrás editarlo.": "Wait until it finishes, then you can edit it.",
    "Espera a que termine: después lo cambias.": "Wait until it finishes, then change it.", "No pude llevarlo a DaVinci": "I couldn't take it to DaVinci", "No pude llevarlo a Premiere": "I couldn't take it to Premiere",
    "Traer mi evento": "Bring my event", "Seguir en segundo plano": "Keep going in the background",
    "Los videos quedaron armados, pero no salió ninguno. Pulsa «Continuar» para sacarlos.": "The videos were built, but none came out. Click “Resume” to export them.",
    "Mayús": "Shift", "Ese evento todavía no tiene videos armados.": "That event has no built videos yet.",
    "No encuentro DaVinci ni Premiere en este equipo.": "I can't find DaVinci or Premiere on this computer.", "No encuentro DaVinci en este equipo.": "I can't find DaVinci on this computer.",
    "DaVinci no contesta. Ábrelo y vuelve a pulsar «Editar».": "DaVinci isn't answering. Open it and click “Edit” again.",
    "DaVinci no pudo abrir ninguna línea del evento.": "DaVinci couldn't open any of the event's timelines.",
    "Sin DaVinci": "Without DaVinci", "Sin editor": "No editor", "DaVinci gratis": "Free DaVinci", "Falta 1 toma: conecta su disco.": "1 shot is missing: connect its drive.",
    "El programa hace el video; DaVinci lo abre para editar.": "The program makes the video; DaVinci opens it for editing.",
    "El programa hace el video; Premiere lo abre para editar.": "The program makes the video; Premiere opens it for editing.",
    "El programa hace el video. Con DaVinci (gratis) o Premiere, además lo editas.": "The program makes the video. With DaVinci (free) or Premiere you can also edit it.",
    "Ya está armando con ese tipo. Cámbialo al terminar.": "It is already building with that type. Change it when it finishes.",
    "¿Es una boda?": "Is it a wedding?", "¿Son XV años?": "Is it a quinceañera?",
    "Boda": "Wedding", "XV años": "Quinceañera", "Sí": "Yes", "No": "No", "Cerrar": "Close", "Listo": "Done", "Copiar": "Copy", "Borrar": "Delete", "Liberar": "Free up", "Quitarlo": "Remove it", "Traerlo": "Bring it back",
    "Abrir videos terminados": "Open finished videos", "cosa para revisar": "thing to review", "cosas para revisar": "things to review",
    # (25-dic) el estilo «Isla»
    "Sin ese permiso no puedo apagar la Mac.": "Without that permission I can’t shut down the Mac.",
    "Pulsa «Permitir» y la apago al terminar.": "Click “Allow” and I’ll shut it down when I’m done.",
    "macOS te va a preguntar": "macOS is about to ask you",
    "Sin permiso en el Escritorio: elige otra carpeta en Ajustes.": "No access to the Desktop: choose another folder in Settings.",
    "Para apagar la Mac al terminar, dale el permiso: menú del logo > «Apagar la PC al terminar».": "To shut down the Mac when done, grant the permission: logo menu > “Shut down when done”.",
    "¿Retocar un video? Pulsa «Plantillas».": "Want to tweak a video? Click “Templates”.",
    "Estrellas": "Stars", "Igualar luz": "Match light", "Lista para tu proyecto": "Ready for your project", "Recoger": "Collapse", "Videos verticales": "Vertical videos",
    "Registro": "Log", "Minimizar": "Minimize", "Maximizar": "Maximize", "Editar": "Edit", "Agregar otra carpeta": "Add another folder", "Cancelar la copia": "Cancel the copy", "Cola de eventos": "Event queue",
    "Sube un video que te guste": "Add a video you like", "Elegir video": "Choose video", "Preparando tus plantillas": "Preparing your templates",
    "Se eligen su música y sus cortes": "Choosing its music and cuts", "Ráfaga": "Burst", "Película": "Film", "Luz suave": "Soft light",
    "Fotos en 3D": "3D photos", "Mosaico": "Mosaic", "Muro": "Wall", "Giro": "Spin", "Abanico": "Fan", "Vuelo": "Flight", "Polaroids": "Polaroids",
    "Glitch": "Glitch", "Rampa": "Ramp", "Acelera": "Speed up", "Frena": "Slow down", "Latido": "Heartbeat", "Destello": "Flare", "B/N a color": "B&W to color",
    "Suelta tu carpeta": "Drop your folder", "Mirando": "Looking", "Copiando": "Copying", "Videos": "Videos", "Editar en DaVinci": "Edit in DaVinci",
    "Cristiana": "Christian", "De siempre": "Classic", "Intro": "Intro", "Sube una": "Add one", "Ver más": "See more", "Vertical 1 min": "Vertical 1 min", "Editable": "Editable",
    "¿Quito también lo que borraste?": "Also remove what you deleted?",
    "Escuchar": "Listen", "Activa": "Active", "En uso": "In use", "Volver al inicio": "Back to home",
    "Abrir carpeta": "Open folder", "Instalar ahora": "Install now", "Ver el detalle": "See details",
    "Borrar caché": "Clear cache", "Créditos": "Credits", "Quitar": "Remove", "Guardar": "Save", "Continuar": "Continue",
    "Dejarlo así": "Leave it", "Vaciar": "Empty", "Armar sin renderizar": "Build without rendering",
    "Empezar de nuevo": "Start over",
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
    "Analizar": "Analyze", "Elegir tomas": "Choose shots", "Material ya analizado": "Footage already analyzed", "Armar": "Build", "Renderizar": "Render", "Masterizar": "Master", "Plantilla DaVinci": "DaVinci template", "Revisar": "Review",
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
    "Verticales en HD": "Vertical videos in HD",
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
    "Suelta aquí la carpeta del evento": "Drop the event folder here",
    "La agrego a la lista y la ordeno en fotos, videos y dron.\nPuedes soltar más: empiezo cuando tú lo digas.":
        "I add it to the list and sort it into photos, videos and drone.\nYou can drop more: I start when you say so.",
    "Hay más abajo: usa la rueda": "There's more below: scroll down",
    "Marca las plantillas que quieras: cada una sale como un video más.":
        "Tick the templates you want: each one becomes one more video.",
    "Reel, TikTok o CapCut: se copian sus cortes y su música": "Reel, TikTok or CapCut: its cuts and music are copied",
    "· rápido y cámara lenta en tomas de acción": "· fast and slow motion on action shots",
    "Todavía no tienes plantillas de ": "You don't have templates yet for ",
    "Cola vacía.": "Queue is empty.", "Espera a que termine lo que está haciendo.": "Wait until the current job finishes.",
    "Timelines armadas en DaVinci (sin render).": "Timelines built in DaVinci (no render).",
    # (24-dic) la prueba gratis y la clave (Popup.qml, LicenciaAro.qml, licencia.py)
    "Prueba gratis": "Free trial", "Tu prueba terminó": "Your trial is over", "Corrige la fecha": "Fix the date", 
    "Tengo una clave": "I have a key", "Ahora no": "Not now", "Comprar": "Buy", "Ya está": "Done",
    "Activar": "Activate", "día": "day", "días": "days", "hora": "hour", "horas": "hours", "Pegar": "Paste", "Más": "More",
    "Tu prueba gratis terminó": "Your free trial is over", "Prueba en pausa: corrige la fecha": "Trial paused: fix the date",
    "Tu prueba gratis terminó. Activa tu clave o compra la tuya.": "Your free trial is over. Activate your key or buy one.",
    "La fecha de esta computadora se atrasó. Corrígela para seguir con tu prueba.": "This computer's date went back. Fix it to continue your trial.",
    "Tu licencia no está activa en esta computadora. Actívala o conéctate a internet para verificarla.":
        "Your license is not active on this computer. Activate it or go online to verify it.",
    "Esa clave no existe. Cópiala del correo de tu compra.": "That key doesn't exist. Copy it from your purchase email.",
    "Licencia bloqueada por un reembolso. Escríbenos por WhatsApp.": "License blocked by a refund. Message us on WhatsApp.",
    "Ya está en todas sus computadoras. Suéltala en otra: Ajustes › Licencia.": "It's already on all its computers. Release one: Settings › License.",
    "Este equipo se soltó de tu licencia. Actívalo otra vez.": "This computer was released from your license. Activate it again.",
    "No se pudo verificar la licencia.": "The license could not be verified.",
    "Conéctate a internet para verificar tu licencia.": "Go online to verify your license.",
    "Conéctate a internet para activarla.": "Go online to activate it.", "Conéctate a internet para soltar este equipo.": "Go online to release this computer.",
    "A esa clave le falta algo. Cópiala entera del correo de tu compra.": "That key is incomplete. Copy all of it from your purchase email.",
    "Escribe tu clave de licencia.": "Type your license key.", "Activando la licencia…": "Activating the license…",
    "Listo: licencia activada": "Done: license activated", "¡Gracias por tu compra!": "Thanks for your purchase!",
    "No pude empezar la prueba": "I couldn't start the trial", "Revisa que tu antivirus deje escribir al programa.": "Check that your antivirus lets the program write files.",
    "Tu licencia": "Your license", "Soltar este equipo": "Release this computer", "¿Soltar este equipo?": "Release this computer?", "Soltar": "Release",
    "Tu clave queda libre para otra computadora.": "Your key becomes free for another computer.", "Listo: equipo libre": "Done: computer released",
    "Ya puedes usar tu clave en otra.": "You can use your key on another one.", "No pude soltarlo": "I couldn't release it",
    # (24-dic) los avisos, ya cortos
    "Conectar con Claude": "Connect to Claude", "Copiar comando": "Copy command", "API encendida": "API on",
    "Otros programas de esta computadora ya pueden darle órdenes a este.": "Other programs on this computer can now control this one.",
    "Bajando la inteligencia artificial": "Downloading the AI", "Volver a armar borra tus cambios.": "Building again erases your changes.",
    "Renderizar lo editado": "Render my edits", "Volver a armar": "Build again", "Lo ya armado se queda en DaVinci.": "What's already built stays in DaVinci.",
    "Cancelar el trabajo": "Cancel the job", "Sí, cancelar": "Yes, cancel", "Seguir": "Keep going", "¿Cancelar?": "Cancel?", "Seguir trabajando": "Keep working",
    "Enviar una prueba": "Send a test", "Copiar el código": "Copy the code", "Agrega la primera": "Add the first one", "Solo vertical": "Vertical only",
    "Agregar": "Add", "Ir a Vertical": "Go to Vertical", "Agrega un Reel o un TikTok": "Add a Reel or a TikTok",
    "Salen solas al armar tu primer video.": "They appear when you build your first video.", "Aún no hay plantillas": "No templates yet",
    "Dar permisos": "Allow", "Falta un permiso": "A permission is missing", "Copiar y abrir": "Copy and open", "Ya lo hice": "I did it", "Después": "Later",
    "Arrastra aquí la carpeta del evento.": "Drag the event folder here.", "Agregar carpeta": "Add folder", "Hubo un error": "Something went wrong",
    "Sin ruido": "Denoise", "Verticales": "Vertical clips", "Rescate": "Rescue", "Celular": "Phone", "Quieto": "Calm",
    "Detalle": "Details", "Ocultar": "Hide", "Limpiar": "Clear", "Quitadas": "Removed", "Apertura": "Opening", "Romántica": "Romantic", "Épica": "Epic",
    "Poner en la cola": "Add to queue", "Vuelve: es la única de su parte": "Back in: the only one for its part", "Volver a poner": "Put back", "Cambiar": "Change",
    "Ver el registro": "See the log", "Abrir en DaVinci": "Open in DaVinci",
    "Se crea sola la primera vez que armas un evento.": "It's created the first time you build an event.",
    "Todavía no hay clasificación": "No classification yet", "Se instala sola y se vuelve a abrir.": "It installs itself and reopens.",
    "Actualizar": "Update", "Más tarde": "Later", "Tu antivirus me está bloqueando": "Your antivirus is blocking me", "Agrégame a sus excepciones.": "Add me to its exceptions.",
    "Agrégame a sus excepciones y vuelve a abrirme.": "Add me to its exceptions and open me again.", "Rutas": "Paths", "Otro": "Other", "Discos": "Drives", "Escudo": "Shield", "Disco": "Drive",
    "Tus archivos y videos no se tocan.": "Your files and videos are not touched.", "¿Otro evento?": "Another event?",
    "Tus archivos no se borran.": "Your files are not deleted.", "Dejarla": "Keep it", "6 GB, una sola vez.": "6 GB, just once.", "Bajar": "Download",
    "¿Bajar la IA que ve tus tomas?": "Download the AI that watches your shots?", "No se borra ni se mueve nada.": "Nothing is deleted or moved.",
    "Devolver": "Restore", "¿Los nombres de antes?": "Restore the original names?",
    "Si cierras ahora, el armado se detiene donde va.": "If you close now, the build stops where it is.", "Todavía está trabajando": "Still working",
    "Disco lleno": "Disk full", 
    "Tus videos y tu material no se tocan.": "Your videos and footage are not touched.", "Usa sus propias canciones. Revisa que puedas publicarlas.": "It uses its own songs. Check that you can publish them.",
    "Controlar DaVinci Resolve": "Control DaVinci Resolve", "Guardar en tus carpetas": "Save to your folders", "Leer todos los discos": "Read every disk",
    "Carpetas protegidas de Windows": "Windows protected folders", "Rutas largas": "Long paths",
    # (24-dic) el Inicio
    "Listo para empezar": "Ready to start", "Suelta la carpeta de tu evento": "Drop your event folder", "Suelta aquí": "Drop here", "Analizando…": "Analyzing…",
    "Un momento…": "One moment…", "Mirando…": "Looking…", "Copiando…": "Copying…", "Cancelando…": "Cancelling…", "Cerrando…": "Closing…",
    "Vacía": "Empty", "Armar ya": "Build now",
    # (24-dic) Ajustes, Horizontal y Vertical casi sin texto
    "Al cerrar": "On close", "Nueva": "New", "No se pudo": "Failed", "Prueba": "Trial", "Por verificar": "To verify", "Usar": "Use", "Ver": "Watch",
    "Elegir": "Choose", "Largos": "Long", "Final": "Ending", "Igual": "Same", "Sin fotos": "No photos", "Como la intro": "Like the intro",
    "Música cristiana": "Christian music", "Un video que te guste": "A video you like", "Tu video": "Your video", "Tu video largo": "Your long video",
    "Trae sus captions": "Has its own captions", "Con captions": "With captions", "Poner captions": "Add captions", "Preparando": "Getting ready",
    "Ninguna": "None", "Todas": "All", "Título": "Title", "Destellos": "Flares", "Transiciones": "Transitions",
    "Al día: buscar actualizaciones": "Up to date: check for updates", "Caché: no toca tu material": "Cache: it doesn't touch your footage",
    "Los cortes, al ritmo de su canción": "The cuts, to the beat of its song", "Las fotos de la intro": "The intro photos",
    "videos verticales": "vertical videos", "en total": "in total", "Rescatar tomas movidas": "Rescue shaky shots",
    "Caché de render para editar": "Render cache for editing", "Etiquetas y estrellas en los archivos": "Tags and stars in the files",
    # (24-dic) la página del trabajo casi sin texto
    "Plantilla": "Template", "Se detuvo": "Stopped", "tarda más": "taking longer", "Después sigue": "Next up", "fotos": "photos", "nuevos": "new",
    "personas": "people", "aplausos": "claps", "vítores": "cheers", "risas": "laughs", "momentos": "moments", "fuera": "out", "voces": "voices",
    "frases": "phrases", "canciones": "songs", "planos": "shots", "avisos": "alerts",
    "Memoria de video llena: irá más lento": "Video memory is full: it will be slower",
    "Memoria casi llena: irá más lento": "Memory almost full: it will be slower",
    "Música con derechos: en redes pueden silenciar el video": "Copyrighted music: social networks may mute the video",
    "DaVinci no respondía: sigo donde iba": "DaVinci stopped responding: picking up where I was",
    # (24-dic) las escenas del análisis casi sin texto
    "Maquillaje": "Makeup", "Iglesia": "Church", "Fiesta": "Party", "Entrada": "Entrance", "Votos": "Vows", "Anillos": "Rings", "Beso": "Kiss",
    "Vals": "Waltz", "Baile": "Dance", "Brindis": "Toast", "Pastel": "Cake", "Risas": "Laughter", "Lágrimas": "Tears", "Sonrisas": "Smiles",
    "Preparativos": "Getting ready", "Lo mejor": "The best",
    # (24-dic) las escenas del armado casi sin texto
    "Repetida": "Duplicate", "Tapada": "Blocked", "Oscura": "Too dark", "Quemada": "Overexposed", "Borrosa": "Blurry", "Movida": "Shaky",
    "De espaldas": "Facing away", "Sin novios": "No couple", "Sin gente": "No people", "No se ve": "Not visible", "Ladeada": "Tilted",
    "Cortada": "Cut off", "Había mejor": "Better found", "No gustó": "Rejected", "Floja": "Weak", "por mirar en DaVinci": "to check in DaVinci",
    "No se pudo revisar": "Couldn't be checked", "Míralo en DaVinci": "Check it in DaVinci", "Imagen": "Picture", "Sonido": "Sound",
    "Revisado": "Reviewed", "%1 usa la tarjeta de video": "%1 is using the graphics card", "Otro programa": "Another program", "La intro": "Intro",
    "El resumen": "Highlights", "Los preparativos": "Getting ready", "La ceremonia": "The ceremony", "Los votos": "The vows",
    "Los anillos": "The rings", "Unas palabras": "A few words", "La entrada": "The entrance", "La salida": "The exit",
    "La recepción": "The reception", "La celebración": "The celebration", "La fiesta": "The party", "A bailar": "Dancing", "El vals": "The waltz",
    "El primer baile": "First dance", "El baile sorpresa": "Surprise dance", "El brindis": "The toast", "El pastel": "The cake",
    "El ramo": "The bouquet", "El final": "The ending", "El evento desde el aire": "From the air", "Sigue la ceremonia": "The ceremony goes on",
    "Sigue la celebración": "The celebration goes on", "Sigue la recepción": "The reception goes on",
    "Cuadros que el juez ya miró": "Frames already checked", "Los que quedan fuera": "Left out",
    "DaVinci escucha tus videos": "DaVinci is listening to your videos", "DaVinci se abre": "DaVinci is opening",
    "Con su sonido en vivo": "With live sound", "En cámara lenta": "Slow motion", "frases importantes marcadas": "key phrases marked",
    "tomas en su sitio": "shots in place", "tomas elegidas": "shots chosen", "cortes al ritmo de la canción": "cuts on the beat",
    "en cámara lenta": "in slow motion", "planos revisados": "shots reviewed", "La nota del plan, de 100": "Plan score out of 100",
    "El juez repasa lo que quedó en duda": "Re-checking what was unclear", "Todo en su sitio": "Everything in place",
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
    (r"^Analizando  ·  ([\d.]+) de ([\d.]+)$", "Analyzing  ·  \\1 of \\2"),
    (r"^Revisando tus tomas  ·  (\d+)$", "Checking your shots  ·  \\1"),
    (r"^Empieza tu prueba gratis de (\d+) días o activa tu clave\.$", "Start your \\1-day free trial or activate your key."),
    (r"^Prueba gratis([:·]| ·) (\d+) días$", "Free trial\\1 \\2 days"), (r"^Prueba gratis([:·]| ·) 1 día$", "Free trial\\1 1 day"),
    (r"^Prueba gratis([:·]| ·) (\d+) horas$", "Free trial\\1 \\2 hours"), (r"^Prueba gratis([:·]| ·) 1 hora$", "Free trial\\1 1 hour"),
    (r"^Prueba gratis · terminada$", "Free trial · over"), (r"^Prueba gratis · en pausa$", "Free trial · paused"),
    (r"^Esa clave es de (.+)\. Las de aquí empiezan con TA-\.$", "That key is for \\1. The ones for this program start with TA-."),
    (r"^«(.+)» ya está armado$", "«\\1» is already built"), (r"^¿Sigo con «(.+)»\?$", "Resume «\\1»?"), (r"^¿Quitar «(.+)»\?$", "Remove «\\1»?"),
    (r"^Iba (.+), (.*)\.$", "It was at: \\1, \\2."), (r"^Faltan (\d+) permisos$", "\\1 permissions are missing"),
    (r"^Quedan ([\d.]+) GB y hacen falta ([\d.]+)\.$", "\\1 GB left and \\2 needed."), (r"^¿Liberar (.+)\?$", "Free up \\1?"),
    (r"^¿Traigo lo que quedó en (.+)\?$", "Bring back what’s on \\1?"), (r"^1 archivo · (.+)$", "1 file · \\1"), (r"^(\d+) archivos · (.+)$", "\\1 files · \\2"),
    (r"^Trayendo lo de (.+)…$", "Bringing back what’s on \\1…"), (r"^A la Papelera, lo de (.+)…$", "Sending what’s on \\1 to the Recycle Bin…"),
    (r"^Lo de (.+) ya está aquí$", "What was on \\1 is here now"), (r"^Lo de (.+) está en la Papelera$", "What was on \\1 is in the Recycle Bin"),
    (r"^En (.+) no hay Papelera: lo dejo donde está$", "No Recycle Bin on \\1 I’ll leave it where it is"),
    (r"^No cabe en la Papelera: lo dejo en (.+)$", "It doesn’t fit in the Recycle Bin: I’ll leave it on \\1"),
    (r"^No pude mandarlo a la Papelera: lo dejo en (.+)$", "Couldn’t send it to the Recycle Bin: I’ll leave it on \\1"),
    (r"^No cabe: hacen falta (.+) GB en (.+)$", "It doesn’t fit: \\1 GB needed on \\2"),
    (r"^¿Libero (.+) de (.+)\?$", "Free up \\1 on \\2?"), (r"^Primero paso a (.+) lo que falta\.$", "First I’ll move what’s missing to \\1."), (r"^Todo está ya en (.+)\.$", "Everything is now in \\1."),
    (r"^(.+) que ya no están en la carpeta nueva\.$", "\\1 no longer in the new folder."), (r"^Liberando (.+)…$", "Freeing up \\1…"), (r"^(.+) libres en (.+)$", "\\1 freed on \\2"),
    (r"^No pude liberar (.+): otro día lo intento\.$", "Couldn't free up \\1: I'll try another day."),
    (r"^Algo sigue abierto en (.+): el resto, otro día\.$", "Something is still open on \\1: the rest, another day."),
    (r"^(\d+) horas$", "\\1 hours"), (r"^1 hora$", "1 hour"), (r"^(\d+) días$", "\\1 days"), (r"^1 día$", "1 day"), (r"^Automático (\d+)$", "Automatic \\1"), (r"^Se detuvo: (.+)$", "Stopped: \\1"),
    (r"^Ahí no encontré fotos ni videos que sirvan(.*)$", "I found no usable photos or videos there\\1"),
    (r"^DaVinci: (\d+) tomas$", "DaVinci: \\1 shots"), (r"^Versión ([\d.]+)$", "Version \\1"), (r"^Empiezo en (\d+)$", "Starting in \\1"), (r"^Falta un video$", "One video is missing"),
    (r"^Faltan (\d+) tomas: conecta su disco\.$", "\\1 shots are missing: connect their drive."), (r"^DaVinci gratis ([\d.]+)$", "Free DaVinci \\1"),
    (r"^La versión ([\d.]+) ya está lista: (.+)$", "Version \\1 is ready: it installs when you close the program (or press «Install now»)."),
    (r"^En la cola: «(.+)» · se arma cuando termine lo que está armando \((\d+) en la cola\)\.$", "Queued: «\\1» · after this one (\\2 in the queue)."),
    (r"^En la cola: «(.+)» · se arma después del próximo armado \((\d+) en la cola\)\.$", "Queued: «\\1» · after the next build (\\2 in the queue)."),
    (r"^Sigue «(.+)» en (\d+) s \((\d+) en la cola\)\.$", "Next: «\\1» in \\2 s (\\3 in the queue)."),
    (r"^Empiezo «(.+)»\.$", "Starting «\\1»."), (r"^Empiezo «(.+)» \((\d+) más en la cola\)\.$", "Starting «\\1» (\\2 more in the queue)."),
    (r"^(.+) puede bloquearme$", "\\1 may block me"),
    (r"^Falta 1 video$", "One video is missing"), (r"^(\d+) elegidas?$", "\\1 chosen"),
]
_PATRONES = [(re.compile(a), b) for a, b in _PATRONES]


# (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también») Armando sin DaVinci
# (editores.propio) nada de lo que se VE lo nombra: el registro y el armado siguen diciendo lo mismo por dentro
SIN_DAVINCI = {
    "Abrir DaVinci": "Preparar", "Abriendo DaVinci": "Preparando todo", "Conectando con DaVinci": "Preparando todo",
    "DaVinci listo": "Todo a punto", "DaVinci se abre": "Preparando todo", "Plantilla DaVinci": "Acabado",
    "Material enlazado en DaVinci": "Material a punto", "Ordenando tus tomas en DaVinci": "Ordenando tus tomas",
    "DaVinci escucha votos y brindis": "Escuchando votos y brindis", "DaVinci escucha tus videos": "Escuchando tus videos",
    "Creando las plantillas de DaVinci": "Dejando todo editable", "DaVinci no respondía: me conecto de nuevo": "Sigo donde iba",
    "DaVinci no respondía: sigo donde iba": "Sigo donde iba", "Lo ya armado se queda en DaVinci.": "Lo ya armado se guarda.",
    "Volver a armar borra tus cambios.": "Se arma otra vez desde cero.",
    "DaVinci fluido al retocar": "Más fluido al retocar", "Armada en DaVinci": "Armada", "por mirar en DaVinci": "por mirar",
    "Míralo en DaVinci": "Míralo"}
_SIN_DV = [(re.compile(a), b) for a, b in (
    (r"^DaVinci escucha · (.+)$", r"Escuchando · \1"), (r"^DaVinci prepara (.+)$", r"Preparando \1"),
    (r"^DaVinci: (\d+) tomas$", r"\1 tomas"), (r"^Guardando su proyecto de DaVinci · (.+)$", r"Dejándolo editable · \1"),
    (r"^Plantillas de DaVinci listas · (.+)$", r"Editables · \1"), (r" (?:en|de) DaVinci(?: Resolve)?\b", ""),
    (r"\bDaVinci(?: Resolve)?(?: Studio)?\b", "el programa"))]


# (el DaVinci donde la persona lo edita sí se nombra)
_CON_DV = re.compile(r"^(?:Editar en|Ahora, en|Listo en|Cierra y abre|Instala|Sin|No pude llevarlo a|No encuentro|El programa hace el video) ?.*DaVinci"
                     r"|^DaVinci(?: Studio| gratis)?(?: [\d.]+)?$|^DaVinci no (?:contesta|pudo|dejó)")


def sin_davinci(texto):
    """Ese texto sin nombrar a DaVinci, si aquí se arma sin él (si no, tal cual)."""
    if not isinstance(texto, str) or "DaVinci" not in texto or os.environ.get("TRAILER_EDITOR") != "propio" or _CON_DV.match(texto):
        return texto
    if texto.strip() in SIN_DAVINCI:
        return texto.replace(texto.strip(), SIN_DAVINCI[texto.strip()])
    for pat, por in _SIN_DV:
        texto = pat.sub(por, texto)
    return texto[:1].upper() + texto[1:]


def traducir(texto):
    """El texto en el idioma de la ventana (en español: tal cual)."""
    if not texto or not isinstance(texto, str):
        return texto
    texto = sin_davinci(texto)
    if not ingles():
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
    """Las etiquetas, botones y campos ya creados bajo `raiz`, de una pasada (en inglés, o armando sin DaVinci)."""
    if not cambia_algo():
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
    if not cambia_algo():
        return
    for a in menu.actions():
        if a.menu() is not None:
            traducir_menu(a.menu())
        t = a.text()
        if t and traducir(t) != t:
            a.setText(traducir(t))


_TRADUCTOR = {}
# Lo que pide traducir el propio Qt al no poder abrir un archivo (ver instalar): se contesta sin Python, tal cual
_DE_QT = ("No such file or directory", "Permission denied", "Too many open files", "No space left on device")


def _qm(pares):
    """{texto: traducción} en el formato .qm de Qt (el que hace lrelease), en memoria y sin contexto: vale para todos los QML."""
    import struct
    textos, indice = bytearray(), []
    for texto, dicho in pares.items():
        s, h = texto.encode("utf-8"), 0
        for b in s:                                  # la huella con que Qt lo busca (elfHash)
            h = ((h << 4) + b) & 0xFFFFFFFF
            h = (h ^ (h & 0xF0000000) >> 24) & 0x0FFFFFFF
        indice.append((h or 1, len(textos)))
        d = dicho.encode("utf-16-be")
        textos += b"\x03" + struct.pack(">I", len(d)) + d + b"\x06" + struct.pack(">I", len(s)) + s + b"\x01"
    indice = b"".join(struct.pack(">II", *x) for x in sorted(indice))
    return (bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd") + b"\x42" + struct.pack(">I", len(indice)) + indice
            + b"\x69" + struct.pack(">I", len(textos)) + bytes(textos))


def instalar(app):
    """En inglés, o sin DaVinci: los traductores de los qsTr() de los QML (antes de cargar el primero, y otra vez si cambia
    con qué se arma). Son dos, y Qt pregunta primero al último puesto:
      1. uno NATIVO, sin nada de Python, con todo el diccionario;
      2. Traductor, solo para lo que lleva números o nombres (_PATRONES), que no puede ir en una lista.
    (25-dic) En Mac, en inglés, el programa podía quedarse parado al abrir: mientras la ventana espera un QML con el
    candado de Python cogido, el hilo que lo lee no encuentra su caché, Qt pide traducir «No such file or directory» y,
    con el traductor en Python, ese hilo esperaba el mismo candado. Ahora eso lo contesta el nativo (_DE_QT)."""
    if not cambia_algo() and not _TRADUCTOR:
        return
    from PySide6.QtCore import QTranslator
    if "t" not in _TRADUCTOR:
        class Traductor(QTranslator):
            def translate(self, contexto, texto, desambiguacion=None, n=-1):
                t = traducir(texto)
                return t if t != texto else None

            def isEmpty(self):
                return False
        _TRADUCTOR["t"] = Traductor(app)
        app.installTranslator(_TRADUCTOR["t"])
    pares = {x: traducir(x) for x in (*EN, *SIN_DAVINCI)}
    pares = {**{x: x for x in _DE_QT}, **{x: y for x, y in pares.items() if y and y != x}}
    if pares == _TRADUCTOR.get("pares"):
        return
    antes, datos, nativo = _TRADUCTOR.get("nativo"), _qm(pares), QTranslator(app)
    if nativo.load(datos):
        app.installTranslator(nativo)
        _TRADUCTOR.update(nativo=nativo, pares=pares)
        _TRADUCTOR.setdefault("datos", []).append(datos)       # Qt no los copia: tienen que seguir vivos
        if antes is not None:
            app.removeTranslator(antes)

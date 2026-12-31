# -*- coding: utf-8 -*-
"""
trailer_xv.py - "Un clic y listo": trailer automatico de CINEMA PRODUCTIONS (Windows y Mac, Qt6 / PySide6, local).

El boton del centro (▶) hace todo:
  1. revisa que 1 MATERIAL tenga fotos y videos (si falta algo, lo pide),
  2. analiza y clasifica el material (maquillaje, iglesia, fiesta),
  3. lo arma en las plantillas elegidas abajo (1, 3, 15 y/o 30 min) en DaVinci Resolve,
  4. renderiza, deja el audio a -14 LUFS, mide la imagen y abre «EVENTO TERMINADO - <evento>» (VIDEO TERMINADO y
   PLANTILLAS DE LOS VIDEOS). El material y el trabajo van por dentro del programa (1.5.7).
Se pueden arrastrar fotos, videos o carpetas a la ventana: se copian solos a FOTOS, VIDEOS o DRON.

Uso:  doble clic en "ARMAR TRAILERS" (.bat en Windows, .command en Mac)
      python trailer_xv.py --todo        (sin ventana: arma y renderiza)
      python trailer_xv.py --una-vez     (sin ventana: solo arma en DaVinci)
      python trailer_xv.py --seco        (solo el plan, no toca DaVinci)
"""
import os
import re
import sys
import math
import time
_T_ARRANQUE = time.perf_counter()        # para medir cuanto tarda en abrir (ver _tiempo)
if "--mcp" in sys.argv[1:]:              # (20-dic) el puente MCP no usa el motor, el registro ni Qt: sin cargarlos
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
    import mcp_puente                    # contesta ~130 ms antes a quien conecta (main() lo sigue atendiendo igual)
    sys.exit(mcp_puente.principal())
if "--firmes" in sys.argv[1:]:           # (27-dic, mejora 3120) un proceso con las cuentas de las tomas firmes: sin ventana ni motor
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
    import rutas
    import tomas_firmes
    sys.exit(tomas_firmes.obrero())
import random
import traceback

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # PROGRAMA (el codigo va en carpetas)
sys.path.insert(0, os.path.join(SKILL_DIR, "nucleo"))      # rutas pone en sys.path las demas carpetas
import rutas  # noqa: E402
import registro  # noqa: E402
import editores  # noqa: E402
editores.poner_modo("--trabajo" in sys.argv)      # (25-dic) con DaVinci Studio, o sin él con el motor propio: ANTES de cargar motor
import motor  # noqa: E402



def _dv_abierto():
    """¿Está abierto el DaVinci con que se arma? Armando sin él (editores.propio), nunca: el de motor es entonces de mentira."""
    return not editores.propio() and motor.resolve_abierto()


TITULO_APP = "Tráiler automático"
# (1.9.42, la persona: «solo deja boda o XV años») los demas perfiles siguen en perfiles_evento.json, sin mostrarse
# (24-dic, la persona quiere anunciar «sube tu video de referencia, de cualquier nicho») y «Otro»: deporte, viajes, un negocio (otro.py)
TIPOS = [("xv", "XV años"), ("boda", "Boda"), ("otro", "Otro")]
VERSION_TEXTO = {"1min": "1 min", "3min": "3 min", "15min": "15 min", "30min": "30 min",
                 "pelicula": "Película",       # (15-dic, mejora 2001) la Horizontal 5: dura lo que dé el material
                 "45min": "45 min"}            # (21-dic, mejora 2390) la Horizontal 6
# Las fases del boton GO (las claves son las de la escena de CineCaptions: cada una enciende una pieza del astrolabio)
PASOS_GO = [("timeline", "Revisar material"), ("voz", "Abrir DaVinci"), ("ia", "Plan y ritmo"),
            ("diseno", "Armar versiones"), ("sfx", "Renderizar"), ("resolve", "Audio final")]
PESO_GO = [("timeline", 0.04), ("voz", 0.08), ("ia", 0.05), ("diseno", 0.27), ("sfx", 0.51), ("resolve", 0.05)]
# (1.6.0, el diseño de Higgsfield) los pasos que ve la persona mientras trabaja, en una fila
# (2-dic, la persona: «esto para qué es si ya está renderizado… renderizar debería ser el último paso») «Revisar» es la
# revisión ANTES del render (revision_previa: cada plano con su archivo e imagen); lo que se mira del video ya hecho
# (imagen, tomas al revés, audio, la IA) va dentro del último paso, con el ajuste del audio y la plantilla editable de cada
# video en DaVinci. (24-dic, la persona: «Masterizar cámbialo a crear plantilla DaVinci Resolve») ese paso se llama
# «Plantilla DaVinci»; por dentro sigue siendo «master»
PASOS_VISTA = [("analizar", "Analizar"), ("ia", "IA y oído"), ("armar", "Armar"), ("revisar", "Revisar"),
               ("render", "Renderizar"), ("master", "Plantilla DaVinci")]
try:                                     # (23-dic, mejora 2820) «Analizar» lleva dentro la IA, el oído y el juez (progreso.TRAMOS)
    import mejoras as _mejoras_v
    if _mejoras_v.activa(2820):
        PASOS_VISTA = [x for x in PASOS_VISTA if x[0] != "ia"]
except Exception:
    pass
# texto del registro (o del avance) -> paso de la fila que empieza
INSIGNIA_LARGO_MAX = 600      # letras: lo más largo en que se busca un hecho que contar (las líneas de datos pasan de mil)
# (22-dic, mejoras 2610-2629) líneas que son SOLO datos para la página de trabajo (las cajas de las caras, los cuadros del
# juez, el volumen por segundo…), no hechos: no van al registro (tope de 1 MB: ahí se buscan los fallos) ni al cuadro
# de texto
SOLO_PAGINA = re.compile(r"^\s*(?:@\w+(?: .+?)? \| |juez cuadro \||juez cambia \||cuadro revisado \||escucha \d+/\d+ \||plan de .+? \| |"
                         r"volumen .+? \| \{|cara .+? \| \{)")
ETAPAS_VISTA = [("Analizando", "analizar"), ("Revisando el material", "analizar"), ("Viendo cada toma con la IA", "ia"),
                ("La IA local revisa", "ia"), ("El oído (earshot) escucha", "ia"), ("La IA mira el detalle", "ia"), ("La IA ve de principio a fin", "ia"),
                ("La IA revisa cada medio segundo", "ia"), ("El juez mira las tomas", "ia"),   # (22-dic, mejora 2558)
                ("Conectando con DaVinci", "armar"),
                ("Armando timelines", "armar"), ("== Plantillas:", "armar"), ("Revisión antes del render", "revisar"),
                ("Revisando antes del render", "revisar"), ("Renderizando", "render"), ("Masterizando", "master"),
                ("Audio masterizado", "master"), ("Escuchando el audio", "master"), ("Revisando con IA", "master"),
                ("Proxies y plantillas", "master")]


def _lo_de_cada_paso(e):
    """Lo que la fila enseña de cada paso (progreso.Progreso.estado): {clave: {detalle, tiempo, pct, desde, resta…}}."""
    from progreso import CAMPOS
    return {c: {k: d[k] for k in CAMPOS if k in d} for c, d in e["pasos"].items()}


TITULO_INICIO = "Un clic y <span style='color:#D9A441;'>listo</span>"
CANCELADO = "Cancelado"
AVISO_TRAS_FINAL_S = 8.5    # (la escena nueva del final, 2627, se queda quieta a los 7,6 s; eran 3,5)
#                             (22-dic) lo que la notificación de «terminado» espera: que la animación del final ya esté quieta
CANCELAR_S = 3                   # (2-dic) «Cancelar»: segundos para que el armado se pare solo; después se corta
# (2-dic, la persona: «ante trabones y lagueos forzar el reinicio… hace perder tiempo») el proceso del armado late cada
# 15 s (trabajo_aparte.LATIDO_S) aunque no escriba nada; si lleva SIN_SENAL_S sin latir ni escribir (atascado en una
# llamada a DaVinci que no vuelve), se corta y sigue solo donde iba, hasta REINICIOS_AUTO veces por armado. DaVinci
# que no contesta lo cierra antes el vigía (20 s: vigia_davinci.NO_RESPONDE_S)
SIN_SENAL_S = 180
REINICIOS_AUTO = 3


def _cuantos(n, tipo):
    """«1 video», «442 fotos», «9 dron»."""
    nombre = {"foto": ("foto", "fotos"), "video": ("video", "videos"), "dron": ("dron", "dron")}.get(tipo, (tipo, tipo))
    return "%d %s" % (n, nombre[0] if n == 1 else nombre[1])


ESTILO_DEFECTO = "EMOTIVO"       # (1.8.5) la musica de fabrica, hasta que la persona elija otra


def versiones_guardadas(est):
    """(horizontales, verticales): las versiones elegidas en Inicio para cada formato. Sin elegir nunca, todas las
    horizontales y ninguna vertical; siempre queda al menos una."""
    h = est.get("versiones")
    h = list(motor.VERSIONES) if h is None else [x for x in motor.VERSIONES if x in h]
    v = [x for x in motor.VERSIONES if x in (est.get("versiones_vertical") or [])]
    # (1.8.2) sin versiones pero con plantillas de referencia elegidas: solo las plantillas
    return (h or ([] if v or est.get("plantillas_ref") else list(motor.VERSIONES))), v


def opciones_guardadas():
    est = motor.leer_estado()
    h, _ = versiones_guardadas(est)
    return dict(evento=est.get("evento_manual", ""), nombre_xv=est.get("nombre_xv", ""),
                fecha_lugar=est.get("fecha_lugar", ""), frase=est.get("frase", ""),
                tipo_evento=est.get("tipo_evento", "xv"), ruido=est.get("ruido"),
                igualar=est.get("igualar", True), voz=est.get("voz"), verticales=est.get("usar_verticales", True),
                solo=h if 0 < len(h) < len(motor.VERSIONES) else None)


# ================================================================== sin ventana
def cli(args):
    def log(m):
        print(time.strftime("%H:%M:%S  ") + str(m), flush=True)
        registro.info(m)
    rutas.crear_carpetas()
    m = motor.revisar_material()
    if not m["ok"] and "--seco" not in args:
        log("Falta material: %s" % ", ".join("%d en %s" % (n, motor.NOMBRE_CARPETA[t]) for t, n in m["faltan"]))
        sys.exit(2)
    op = opciones_guardadas()
    if "--todo" in args:
        h, vert = versiones_guardadas(motor.leer_estado())
        res = motor.armar_todo(log, vertical=vert, horizontal=bool(h), **op)
        log("Videos en: %s" % res["carpeta"])
    else:
        motor.armar(log, seco="--seco" in args, **op)


# ================================================================== ventana
def _tiempo(que):
    """Con TRAILER_TIEMPOS=1 anota en el registro cuanto lleva el arranque (para medir que tarda en abrir)."""
    if os.environ.get("TRAILER_TIEMPOS"):
        registro.info("arranque %-22s %.3f s" % (que, time.perf_counter() - _T_ARRANQUE))


_DE_ARCHIVO = {}                  # (23-dic, mejora 2854) «TRAILER FINAL MI BODA» -> «Horizontal 2» (Ventana._nombres_entrega)


def _nombre_corto(etq):
    """(23-dic, mejora 2854) Cómo se llama un video en toda la página: «30 min», «1 min vertical», «Horizontal 2», «Dron»."""
    m = re.match(r"^(VERTICAL )?(\d+)min$", etq)
    if m:
        return "%s min%s" % (m.group(2), " vertical" if m.group(1) else "")
    if etq.lower() == "pelicula" or etq.upper() == "VIDEO DRON":
        return "Dron" if "DRON" in etq.upper() else "Película"
    return motor.titulo_plantilla(re.sub(r" HORIZONTAL$", "", etq.strip()))


def _video_corto(archivo):
    """(17-dic, mejora 2345) «TRAILER FINAL MIS XV (1 MIN).mov» -> «1 min»; «… VERTICAL.mov» -> «vertical»; «… (PLANTILLA 1)»
    -> «plantilla 1»; si no, el nombre sin «TRAILER FINAL»/«VIDEO LARGO» ni extensión."""
    n = re.sub(r"\.(mov|mp4|mxf)$", "", os.path.basename(archivo.strip()), flags=re.I)
    if n.upper() in _DE_ARCHIVO:
        return _DE_ARCHIVO[n.upper()]
    m = re.search(r"\((\d+) MIN\)", n, re.I)
    v = " vertical" if re.search(r"\bVERTICAL\b", n, re.I) else ""
    if m:
        return "%s min%s" % (m.group(1), v)
    m = re.search(r"\((PLANTILLA \d+)\)", n, re.I)
    if m:
        return m.group(1).lower() + v
    if _mejora(2850):
        # (23-dic, VISTO en la boda 62) cuatro videos distintos se llamaban «vertical» y otros dos, «MI BODA»
        m = re.search(r"\(([^()]+)\)$", n)
        if m:
            return m.group(1).lower()
        if re.match(r"VIDEO (LARGO|DRON)\b", n, re.I):
            return "el largo" if n.upper().startswith("VIDEO LARGO") else "el de dron"
        return "el vertical" if v else "el tráiler"
    if v:
        return "vertical"
    return re.sub(r"^(TRAILER FINAL|VIDEO LARGO)\s+", "", n, flags=re.I)[:28]


def _texto_revision(s):
    """(17-dic, mejora 2345, «sigue puliendo») lo que se revisó del video terminado, en palabras y corto, para su pastilla
    (antes iba la línea del registro cortada: «LISTO: TRAILER FINAL MIS XV ya está terminado e…», sin su «(1 MIN)»).
    None: la línea no es de la revisión."""
    a = re.match(r"^LISTO: (.+?) ya está terminado", s)
    if a:
        return "%s · terminado" % _video_corto(a.group(1))
    a = re.match(r"^Imagen (.+?): saturacion .*?\((ok|ALTA)\) \| luz .*?\((ok|REVISAR)\)", s)
    if a:
        mal = [x for x, y in (("muy saturado", a.group(2) == "ALTA"), ("luz fuera de rango", a.group(3) == "REVISAR")) if y]
        return "%s · %s" % (_video_corto(a.group(1)), " y ".join(mal) if mal else "color y luz en su punto")
    a = re.match(r"^Imagen (.+?): sin cuadros negros ni congelados", s)
    if a:
        return "%s · sin cuadros negros ni congelados" % _video_corto(a.group(1))
    a = re.match(r"^Imagen (.+?): (.+?)\. Quedan marcadores", s)
    if a:
        n = len(re.findall(r"(?:negro|congelado) [\d.]+ s en", a.group(2)))
        return "%s · %d %s" % (_video_corto(a.group(1)), n or 1, "tramos negros o congelados" if n != 1 else "tramo negro o congelado")
    a = re.match(r"^Revision con IA de (.+?): nada fuera de lugar \((\d+) cuadros\)", s)
    if a:
        return "%s · la IA vio %s cuadros: todo bien" % (_video_corto(a.group(1)), a.group(2))
    a = re.match(r"^REVISAR \(IA\) (.+?): (.+)$", s)
    if a:
        n = len(re.findall(r"\d+:\d{2} ", a.group(2)))
        return "%s · la IA marcó %d %s" % (_video_corto(a.group(1)), n, "momentos" if n != 1 else "momento")
    a = re.match(r"^Audio de (.+?): (.+?)\.?$", s)
    if a:
        if "sin clics" in a.group(2):
            return "%s · audio limpio" % _video_corto(a.group(1))
        return "%s · audio: %s" % (_video_corto(a.group(1)), re.sub(r"\s*\(.*?\)", "", a.group(2))[:60])
    a = re.match(r"^AVISO: TOMA AL REV[ÉE]S en (.+?):", s)
    if a:
        return "%s · al revés: marcada para girarla" % os.path.basename(a.group(1))[:28]
    return None


def _plural(n, uno, varios):
    return "%s %s" % (n, uno if str(n) == "1" else varios)


def _mil(n):
    """«4788» -> «4.788», como en las escenas y en la barra."""
    import progreso
    return progreso._miles(n)


def _oyo(texto):
    """«aplausos en 13, vítores en 29, risas en 5» -> sus tres insignias."""
    icono = {"aplausos": "aplausos", "vítores": "fiesta", "risas": "risa"}           # (la clave es la palabra que se enseña al llegar)
    return [(que, icono[que], n, "%s en %s" % (que.capitalize(), _plural(n, "toma", "tomas")))
            for que, n in re.findall(r"(aplausos|vítores|risas) en (\d+)", texto) if n != "0"]


def _fuera_por(n, lista):
    """«Dejé fuera 13 tomas que no sirven: algo tapa, gente de espaldas o sin cabeza» (antes: el archivo de la primera)."""
    por = []
    for x in re.findall(r"\.\w{2,4} \(([^()]+?)(?: en el \d+ ?%)?\)", lista):
        if x not in por:
            por.append(x)
    return "Dejé fuera %s%s" % (_plural(n, "toma que no sirve", "tomas que no sirven"), ": " + ", ".join(por[:2]) if por else "")


# (23-dic, mejora 2885; VISTO en la boda 62: seis avisos de tres renglones, cortados, encima de la escena) los avisos del registro,
# dichos para quien los lee. (24-dic, la persona: «menos texto es mejor») EN UNA FRASE CORTA, y solo lo que le toca saber: lo que el
# programa ya resolvió (la hora de una cámara, las tomas acostadas, los repetidos) se queda en el registro (None)
AVISOS = (
    (r"^La IA local dejó fuera |^La IA y la hora no cuadran|^\d+ tomas? grabadas? con el celular acostado|^\d+ videos? repetidos? \(|"
     r"^etapas más lentas|^.*?: (?:el reloj estaba sin poner|afiné la hora|la hora que saqué|\d+ toma\S* (?:con una hora lejos|se pisan))|"
     r"^(?:VERTICAL )?\w+ (?:APERTURA|MAQUILLAJE|IGLESIA|FIESTA): \d+ planos? repiten?", lambda m: None),
    (r"^.*?: (\d+) archivos? con fecha \S+ \(no es el día del evento\)", lambda m: "%s con fecha de otro día" % _plural(m[0], "video", "videos")),
    (r"^la memoria de video va ", lambda m: "Memoria de video llena: irá más lento"),
    (r"^(.+?) retiene [\d.,]+ GB de la memoria de video", lambda m: "%s ocupa la memoria de video: irá más lento" % m[0]),
    (r"^memoria RAM casi llena", lambda m: "Memoria casi llena: irá más lento"),
    (r"^No hay (videos?|fotos?) de (\w+)", lambda m: "No hay %s de %s" % (m[0], m[1].lower())),
    (r"^((?:VERTICAL )?\w+): de (\w+) solo hay ", lambda m: "%s: poco video de %s" % (_nombre_corto(m[0]), m[1].lower())),
    (r"^((?:VERTICAL )?\w+): (\d+) planos? que el juez da por malos?", lambda m: "%s: %s, sin otra toma mejor" % (
        _nombre_corto(m[0]), _plural(m[1], "plano flojo", "planos flojos"))),
    (r"^((?:VERTICAL )?\w+): (\d+) planos? pasan? de 2 veces la misma toma", lambda m: "%s: faltan tomas, %s" % (
        _nombre_corto(m[0]), _plural(m[1], "plano repite", "planos repiten"))),
    (r"^((?:VERTICAL )?\w+): (brindis|voto)s? de .+ entra CORTADO", lambda m: "%s: un %s entra cortado" % (_nombre_corto(m[0]), m[1])),
    (r"^suenan? .*?derechos", lambda m: "Música con derechos: en redes pueden silenciar el video"),
    (r"^(.+?\.(?:mov|mp4)) casi no suena en ", lambda m: "%s: un tramo casi sin sonido" % _mayus1(_video_corto(m[0]))),
    (r"^TOMA AL REV[ÉE]S en (.+?):", lambda m: "%s: una toma quedó al revés" % _mayus1(_video_corto(m[0]))),
    (r"^«(.+?)» es vertical y este evento no tiene", lambda m: "%s pide tomas verticales: se salta" % _nombre_corto(m[0])),
    # (24-dic) lo que le pasa a su equipo se dice aunque el registro no lo llame aviso (iba en la lista de frases)
    (r"^(?:VIGIA: .+?: cierro DaVinci|DaVinci se cerró o dejó de responder|DaVinci dejó de responder armando)",
     lambda m: "DaVinci no respondía: sigo donde iba"),
    (r"^Liberando memoria para armar: cierro (.+?) \(", lambda m: "Cerré %s para ir más rápido" % m[0]),
)
AVISA = re.compile(r"^(?:AVISO|Aviso): |^VIGIA: .+?: cierro DaVinci|^DaVinci (?:se cerró o dejó|dejó) de responder|^Liberando memoria para armar: cierro ")


def _aviso_corto(texto, tipo="info"):
    """(24-dic, la persona: «menos texto es mejor») La cápsula de arriba dice la idea; el resto, al tocarla. «Listo: » lo dice su
    palomita. Corta en un punto, dos puntos, paréntesis o coma, nunca dentro de unas «comillas». Los problemas, más enteros."""
    t = re.sub(r"\s+", " ", str(texto or "")).strip()
    a = re.match(r"(?:Listo|Lista|Done)(?: ?\([^)]*\))?: (?=\S)", t)
    if a:
        t, tipo = t[a.end():], "ok" if tipo == "info" else tipo
    tope = 80 if tipo in ("warn", "error") else 44
    if len(t) > tope:
        for corte in (r"[.;](?= )", r":(?= )", r" (?=\()", r",(?= )", r" (?=y |con |para )"):
            m = next((x for x in re.finditer(corte, t) if 9 <= x.start() <= tope
                      and t.count("«", 0, x.start()) == t.count("»", 0, x.start())), None)
            if m:
                t = t[:m.start()]
                break
        else:
            t = t[:tope].rsplit(" ", 1)[0].rstrip(",;: ") + "…"
    t = t.strip().rstrip(".")
    return t[:1].upper() + t[1:], tipo


def _una_frase(texto, tope=105):
    """(24-dic, la persona: «menos texto es mejor») «Una frase. Lo demás…» -> (la frase, lo demás): el aviso enseña una y guarda el
    resto tras la flecha. Un texto corto se queda entero."""
    t = str(texto or "").strip()
    if len(t) <= tope and t.count("\n") < 3:
        return t, ""
    a = re.match(r"(.{12,%d}?)(?:\n+|(?<=[.!?…])\s+)(\S.*)$" % tope, t, re.S)
    return (a.group(1).strip().rstrip(":"), a.group(2).strip()) if a else (t, "")


def _mayus1(t):
    return t[:1].upper() + t[1:]


def _aviso_claro(texto):
    """El aviso en una frase corta (None: no hace falta); uno que no se conoce, su primera frase, sin medidas, rutas ni nombres de
    archivo: todo eso ya está en el registro."""
    t = re.sub(r"\s+", " ", str(texto)).strip()
    for patron, decir in AVISOS:
        a = re.match(patron, t)
        if a:
            return decir(a.groups())
    t = re.sub(r"\s*\([^()]*\)|\s*«[^»]{40,}»", "", t)
    frases = [x.strip() for x in re.split(r"[:;] |\. ", t) if x.strip()]         # («VERTICAL 1min FIESTA» no es una frase)
    t = next((x for x in frases if len(x.split()) > 2 and re.search(r"\b[a-záéíóúñ]{4,}", x)), t).rstrip(" .")
    if len(t) > 64:
        t = t[:63].rsplit(" ", 1)[0].rstrip(",") + "…"
    return _mayus1(t)


# (24-dic, la persona, por tercera vez: «menos texto es mejor, en vez de texto motion graphics») LO QUE VA ENCONTRANDO, EN INSIGNIAS.
# «Lo que hace ahora» eran seis frases en fila: lo que hace ya lo enseñan la escena, el icono del paso y la barra; de lo que encuentra
# queda a la vista su icono y su número (Insignias.qml). Cada regla: (patrón, lo que deja), y deja [(palabra, icono, número, frase)]: la
# palabra sale con él al llegar, unos segundos, y se va (nada sale con el ratón: la persona, 1-dic); la frase, para el lector de
# pantalla. Con un quinto dato, de qué video es, se suman (los planos de cada video). Un icono, un significado; lo que no trae un
# número que le diga algo a quien mira («puse nota a 50 tomas»), o no se entiende por su dibujo, no está
INSIGNIAS = (
    (r"^Material YA ANALIZADO: (\d+) videos y (\d+) fotos", lambda m: [("videos", "video", m[0], _plural(m[0], "video", "videos")),
                                                                      ("fotos", "foto", m[1], _plural(m[1], "foto", "fotos"))]),
    (r"^Material NUEVO: (\d+) archivos? ", lambda m: [("nuevos", "mas", m[0], _plural(m[0], "archivo nuevo", "archivos nuevos"))]),
    (r"^Personas reconocidas en \d+ archivos.*?: (\d+) personas distintas", lambda m: [
        ("personas", "personas", m[0], _plural(m[0], "persona", "personas distintas"))]),
    (r"^El oído escuchó \d+ de \d+ tomas en \d+ s: (.+)$", lambda m: _oyo(m[0])),
    (r"^La IA local revisó \d+ cuadros.*?: (\d+) momentos clave", lambda m: [
        ("momentos", "estrella", m[0], _plural(_mil(m[0]), "momento clave", "momentos clave"))]),
    (r"La IA local dejó fuera (\d+) tomas? que no sirven?: (.+)$", lambda m: [("fuera", "x", m[0], _fuera_por(m[0], m[1]))]),
    (r"^Voces: (\d+) de \d+ tomas escuchadas en \d+ s", lambda m: [
        ("voces", "microfono", m[0], "Escuché qué se dice en %s" % _plural(m[0], "video", "videos"))]),
    (r"^(\d+) frases? clave marcadas?", lambda m: [
        ("frases", "frase", m[0], "%s en tus tomas" % _plural(m[0], "frase importante", "frases importantes"))]),
    (r"^Música propia \(.+?\): (\d+) canciones", lambda m: [
        ("canciones", "nota", m[0], "Música original en lugar de %s" % _plural(m[0], "canción", "canciones"))]),
    (r"^(?=.{0,160}? lista: \d)(.+? - .+?) lista: (\d+) (?:clips|planos)", lambda m: [
        ("planos", "pelicula", m[1], "%s en %s", _nombre_corto(motor.rutas.etiqueta_de(m[0])))]),
    (r"^Revisión antes del render en \d+ s: (\d+) avisos?", lambda m: [("avisos", "aviso", m[0], "%s por mirar", "antes")]),
    (r"^REVISAR \(IA\) (.+?\.\w{3,4}): (.+)$", lambda m: [
        ("avisos", "aviso", len(re.findall(r"\d+:\d\d ", m[1])) or 1, "%s por mirar", _video_corto(m[0]))]),
)


def _insignias(ev, linea):
    """Lo que esa línea del registro deja a la vista, en ev["insignias"]: [{k, icono, n, texto, id}] (id sube cuando cambia: es lo que
    brilla). True si algo cambió. Lo que ya estaba cambia en su sitio; y si se vuelve a mirar solo un puñado de tomas nuevas, la
    cuenta de esa vuelta no tapa la de todas."""
    if len(linea) > INSIGNIA_LARGO_MAX:              # (8-dic) una línea de datos (capítulos, fichas): no es un hecho que contar
        return False
    lista, cambio, deja = list(ev.get("insignias") or []), False, ()
    for patron, f in INSIGNIAS:
        a = re.search(patron, linea)
        if a:
            try:
                deja = f(a.groups())
            except Exception:                        # (una línea rara no para la página)
                pass
            break
    for k, icono, n, texto, *de in deja:
        n = int(n)
        if de:                                       # de cada video, los suyos
            partes = ev.setdefault("_partes", {}).setdefault(k, {})
            partes[de[0]] = n
            n = sum(partes.values())
            texto = texto % ((_plural(_mil(n), "plano", "planos"),) + ((_plural(len(partes), "video", "videos"),) if k == "planos" else ()))
        i = next((i for i, x in enumerate(lista) if x["k"] == k), len(lista))
        va = lista[i] if i < len(lista) else None
        if n <= 0 or va and (va["n"] == n or n < va["n"] and k in ("momentos", "canciones")):
            continue
        ev["n_insignia"] = ev.get("n_insignia", 0) + 1
        lista[i:i + 1] = [{"k": k, "icono": icono, "n": n, "texto": texto, "id": ev["n_insignia"]}]
        cambio = True
    if cambio:
        ev["insignias"] = lista
    return cambio


_mejora = rutas.mejora


import threading as _threading
_CANDADO_AUTOMATICAS = _threading.Lock()   # (21-dic) una sola preparación de las plantillas automáticas a la vez
APAGAR_AVISO_S = 60              # (21-dic, mejora 2509) aviso con «No apagar» antes de pedir el apagado a Windows


def orden_apagar(si):
    """(mejora 2509) Pide al sistema apagar la PC (si=True) o cancela el apagado ya pedido (si=False). En un hilo: nunca
    en el de la ventana. Windows: shutdown /s /t 60 con su aviso (sin /f: lo que no está guardado puede frenarlo) y
    /a lo cancela. Mac: System Events (sin cuenta atrás: el aviso del programa ya la dio; cancelar no aplica)."""
    import subprocess
    if os.name == "nt":
        args = (["shutdown", "/s", "/t", "60", "/c", "Tráiler automático terminó: la PC se apaga en 1 minuto."]
                if si else ["shutdown", "/a"])
        r = subprocess.run(args, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    elif si:
        r = subprocess.run(["osascript", "-e", 'tell application "System Events" to shut down'], capture_output=True,
                           text=True)
    else:
        return True
    if r.returncode != 0 and si:
        raise RuntimeError((r.stderr or r.stdout or "código %d" % r.returncode).strip()[:120])
    return True


# (15-dic, mejora 1008, MEDIDO: leer fondo_app.jpg y la foto del mosaico costaba ~12 ms cada una DENTRO de la primera
# pintada de la ventana) las dos fotos de fondo se leen en el hilo «fondos» mientras se arma la ventana (QImage suelta
# el candado de Python al leer: la ventana sigue a toda velocidad); Cielo las toma de aquí y, si aún no están, las lee él
_FONDOS = {}
_FONDOS_LISTOS = None            # threading.Event del hilo «fondos» (None: no se lanzó)


def _rutas_fondos():
    """(fondo de la ventana, foto del mosaico del Inicio): las mismas que eligen Cielo._pintar_fondo y
    Cielo._ruta_foto_mosaico."""
    fondo = os.path.join(rutas.RECURSOS, "fondo_app.jpg")
    if not os.path.isfile(fondo):
        fondo = os.path.join(rutas.RECURSOS, "cielo.jpg")
    mosaico = os.path.join(rutas.DATOS, "cache", "inicio_mosaico_vista.jpg")
    if not os.path.isfile(mosaico):
        mosaico = os.path.join(rutas.RECURSOS, "inicio_mosaico_vista.jpg")
    return fondo, mosaico


def _leer_fondos():
    from PySide6.QtGui import QImage
    try:
        for r in _rutas_fondos():
            if os.path.isfile(r) and r not in _FONDOS:
                _FONDOS[r] = QImage(r)
    except Exception:
        pass
    finally:
        _FONDOS_LISTOS.set()


def _lanzar_fondos():
    global _FONDOS_LISTOS
    if _FONDOS_LISTOS is not None or not _mejora(1008):
        return
    import threading
    _FONDOS_LISTOS = threading.Event()
    threading.Thread(target=_leer_fondos, name="fondos", daemon=True).start()


def _imagen_fondo(ruta):
    """La QImage de ruta (vacía si no existe): la que dejó el hilo «fondos» o, si no, leída aquí."""
    from PySide6.QtGui import QImage
    if _FONDOS_LISTOS is not None and ruta not in _FONDOS:
        _FONDOS_LISTOS.wait(0.03)            # a media lectura: esperarla cuesta menos que leerla otra vez
    img = _FONDOS.pop(ruta, None)
    if img is None:
        img = QImage(ruta) if os.path.isfile(ruta) else QImage()
    return img


_AVISOS_QT = {"vistos": set(), "n": 0}
AVISOS_QT_MAX = 60       # por sesión (un enlace roto de QML puede avisar en cada cuadro)
# lo de Qt que sale siempre y no dice nada (Windows al mover la ventana entre pantallas, fuentes sin OpenType…)
AVISOS_QT_IGNORAR = ("setGeometry: Unable to set geometry", "OpenType support missing", "QFont::setPointSize",
                     "propagateSizeHints", "Retrying to obtain clipboard", "QWindowsWindow::setDarkBorder")
# (22-dic, mejora 2634) cuándo perdió la ventana la tarjeta de video (Windows la reinicia si un programa la cuelga) y si Qt no
# pudo volver a ella: lo dicen sus avisos (abajo) y lo remedia Ventana._mirar_tarjeta
_TARJETA = {"perdida": 0.0, "mal": 0.0, "proximo": 0.0, "veces": 0}


def _avisos_qt_al_registro():
    """(4-dic, la persona: «que no haya errores y bugs… mejora el log en caso de algún problema que pase en Mac») los
    avisos de Qt y QML (un enlace roto, un archivo QML que no carga, un sombreador que la tarjeta de la Mac no acepta) se
    perdían: en el programa instalado no hay consola. Ahora van al registro: cada uno una vez y como mucho
    AVISOS_QT_MAX; los críticos como error."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    def manejar(modo, ctx, msg):
        try:
            if modo == QtMsgType.QtDebugMsg or modo == QtMsgType.QtInfoMsg or any(x in msg for x in AVISOS_QT_IGNORAR):
                return
            if "graphics device lost" in msg:
                _TARJETA.update(perdida=time.monotonic(), mal=0.0, proximo=0.0)
            elif _TARJETA["perdida"] and ("Failed to create D3D11 device" in msg or "failed to reinitialize" in msg):
                _TARJETA["mal"] = time.monotonic()
            clave = (msg[:200], getattr(ctx, "file", None), getattr(ctx, "line", 0))
            if clave in _AVISOS_QT["vistos"] or _AVISOS_QT["n"] >= AVISOS_QT_MAX:
                return
            _AVISOS_QT["vistos"].add(clave)
            _AVISOS_QT["n"] += 1
            donde = ("%s:%s " % (os.path.basename(ctx.file), ctx.line)) if getattr(ctx, "file", None) else ""
            if modo in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                registro.error("Qt: %s%s" % (donde, msg))
            else:
                registro.info("Qt aviso: %s%s" % (donde, msg))
        except Exception:
            pass
    qInstallMessageHandler(manejar)


PORTADA = False         # (1.6.0) el cuadro de arranque (nativo en Windows, de Qt en la Mac): quitado a pedido
# (29-nov, MEDIDO: 4-6 congelones de 50-70 ms seguidos en el primer segundo: crear cada pieza QML cuesta eso y con 40 ms
# entre una y otra el astrolabio, que está despertando, casi no pintaba) más aire entre pasos: se mueve entre ellos
PASO_QML_MS = 350        # (1.9.32: 130 -> 350, con la ventana atendiendo entre pieza y pieza)
PRIMERA_QML_MS = 4000    # (1.9.32) la primera pieza QML despues de la barra: con el Inicio ya quieto
# (15-dic, mejora 1006) y cada una con el ratón QUIETO sobre la ventana: un movimiento temprano (pasar por el astrolabio,
# ir a una pestaña) nunca coincide con una creación. Moviéndolo sin parar, se crea igual tras RATON_ESPERA_MAX_S
RATON_QUIETO_S = 1.0
RATON_MIRA_MS = 250
RATON_ESPERA_MAX_S = 10.0


def _portada_nativa():
    """Windows: la portada (recursos/portada.bmp) en una ventanita del sistema, ANTES de cargar Qt. Qt tarda mas de
    un segundo en poder mostrar su primera ventana (arma la lista de fuentes de la PC); esto se ve a las decimas del
    doble clic. Devuelve el identificador de la ventanita (para quitarla con _quitar_portada) o None."""
    if not rutas.ES_WIN:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        try:                                    # misma nitidez que tendra Qt (por monitor); si ya estaba puesta, da igual
            u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            pass
        u.LoadImageW.restype = wintypes.HANDLE
        u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                 wintypes.UINT]
        mapa = u.LoadImageW(None, os.path.join(rutas.RECURSOS, "portada.bmp"), 0, 0, 0, 0x0010)   # LR_LOADFROMFILE
        if not mapa:
            return None

        class BITMAP(ctypes.Structure):
            _fields_ = [("bmType", ctypes.c_long), ("bmWidth", ctypes.c_long), ("bmHeight", ctypes.c_long),
                        ("bmWidthBytes", ctypes.c_long), ("bmPlanes", wintypes.WORD), ("bmBitsPixel", wintypes.WORD),
                        ("bmBits", ctypes.c_void_p)]
        bm = BITMAP()
        g.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
        g.GetObjectW(mapa, ctypes.sizeof(bm), ctypes.byref(bm))
        w, h = bm.bmWidth, bm.bmHeight
        u.CreateWindowExW.restype = wintypes.HWND
        u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                      wintypes.HINSTANCE, wintypes.LPVOID]
        # WS_EX_TOOLWINDOW | WS_EX_TOPMOST ; WS_POPUP | WS_VISIBLE | SS_BITMAP
        v = u.CreateWindowExW(0x00000080 | 0x00000008, "STATIC", None, 0x80000000 | 0x10000000 | 0x0000000E,
                              (u.GetSystemMetrics(0) - w) // 2, (u.GetSystemMetrics(1) - h) // 2, w, h,
                              None, None, None, None)
        if not v:
            return None
        u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.SendMessageW(v, 0x0172, 0, mapa)       # STM_SETIMAGE, IMAGE_BITMAP
        u.UpdateWindow.argtypes = [wintypes.HWND]
        u.UpdateWindow(v)
        return v
    except Exception:
        return None


def _traer_la_abierta(pid_dueno=None):
    """El programa ya esta abierto y se le dio doble clic otra vez: en vez de un cuadro «ya esta abierto», se trae
    al frente la ventana que hay (Windows; en la Mac lo hace el sistema solo). True si la encontro."""
    if not rutas.ES_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        yo, halladas = os.getpid(), []

        def ver(h, _):
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            # (2-dic) si se sabe quién tiene el candado, solo SU ventana (otra copia del programa con otros datos no)
            if pid.value != yo and u.IsWindowVisible(h) and (not pid_dueno or pid.value == pid_dueno):
                t = ctypes.create_unicode_buffer(120)
                u.GetWindowTextW(h, t, 120)
                # (15-dic, mejora 1146) armando, el título lleva el % delante: «62 % · Tráiler automático»
                if t.value == TITULO_APP or t.value.endswith(" · " + TITULO_APP):
                    halladas.append(h)
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(ver), 0)
        if not halladas:
            return False
        if u.IsIconic(halladas[0]):
            u.ShowWindow(halladas[0], 9)                   # SW_RESTORE
        u.SetForegroundWindow(halladas[0])
        return True
    except Exception:
        return False


def _tam_guardado(geometria=None):
    """(15-dic, mejora 1017) (ancho, alto) con que abrirá la ventana si vuelve al sitio de la última vez (las mismas
    condiciones que Ventana._restaurar_sitio), o None. Se lee con una ventana de prueba SIN mostrar y con las mismas
    banderas (restoreGeometry da el mismo tamaño). Maximizada o a pantalla completa, None (como antes)."""
    if os.environ.get("TRAILER_SITIO", "1") == "0" or os.environ.get("TRAILER_MEDIR_FLUIDEZ"):
        return None
    try:
        from PySide6.QtCore import Qt as _Qt
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QWidget as _W
        g = geometria if geometria is not None else rutas.ajustes_ventana().value("geometria")
        if not g:
            return None
        prueba = _W()
        prueba.setWindowFlags(_Qt.FramelessWindowHint | _Qt.Window)
        if not prueba.restoreGeometry(g) or prueba.windowState() & (_Qt.WindowMaximized | _Qt.WindowFullScreen):
            return None
        r = prueba.frameGeometry()
        for p in QGuiApplication.screens():
            av = p.availableGeometry()
            if av.intersected(r).width() >= min(300, r.width()) and av.intersected(r).height() >= 200:
                return max(prueba.width(), min(880, av.width())), max(prueba.height(), min(580, av.height()))
    except Exception:
        pass
    return None


def _escala_al_abrir():
    """(2-dic) La escala que tendrá la ventana al abrir: su tamaño (Ventana._tam_inicial: 86 % del alto útil de la
    pantalla —94 % en una baja— con la proporción de la maqueta) entre la maqueta de 2048 x 1300 (Ventana._escalar).
    None si no se sabe (queda la de fábrica y se re-escala como antes).
    (15-dic, mejora 1017) Si vuelve al tamaño de la última vez (_restaurar_sitio), la escala de ESE tamaño: con la
    ventana estirada o encogida a mano, a los 350 ms de abrir se volvía a aplicar el estilo entero y todo saltaba."""
    try:
        from PySide6.QtGui import QGuiApplication
        av = QGuiApplication.primaryScreen().availableGeometry()
    except Exception:
        return None
    tam = _tam_guardado() if _mejora(1017) else None
    if tam is not None:
        ancho, alto = tam
    elif av.width() < 200 or av.height() < 200:
        ancho, alto = 1240, 860
    else:
        min_a, min_h = min(880, av.width()), min(580, av.height())
        baja = av.height() < 900
        alto = max(min_h, int(av.height() * (0.94 if baja else 0.86)))
        ancho = max(min_a, min(int(alto * (1.58 if baja else 1.44)), int(av.width() * 0.92)))
    return max(0.42, min(1.3, min(ancho / 2048.0, alto / 1300.0)))


def _esperar_candado(candado, qapp, espera_s=15.0):
    """(2-dic) El candado lo tiene un programa anterior sin ventana visible. Espera a que se cierre solo (un cierre con
    armado tarda hasta ~11 s: CANCELAR_S + 8) y, si sigue sin ventana, lo termina: es ESTE programa (su .exe o su
    Python), nunca otro. True si el candado quedó para esta ventana; False si apareció la ventana de antes (al frente)."""
    import time as _t
    t0 = _t.time()
    while _t.time() - t0 < espera_s:
        if candado.tryLock(400):
            return True
        if _traer_la_abierta(_dueno_candado(candado)):
            return False
        qapp.processEvents()
    pid = _dueno_candado(candado)
    if pid and pid != os.getpid() and rutas.ES_WIN:
        try:
            import apagar
            exe = (apagar._procesos().get(int(pid), (0, ""))[1] or "").lower()
            if exe.startswith(("trailerautomatico", "python", "pythonw")):
                apagar.matar_arbol(int(pid))
                try:
                    import registro
                    registro.info("Al abrir: el programa anterior (pid %d) seguía abierto sin ventana %.0f s: lo cerré."
                                  % (int(pid), _t.time() - t0))
                except Exception:
                    pass
        except Exception:
            pass
    for _ in range(20):
        candado.removeStaleLockFile()
        if candado.tryLock(250):
            return True
        if _traer_la_abierta(_dueno_candado(candado)):
            return False
    return False


def _dueno_candado(candado):
    """El pid del programa que tiene el candado (0 si no se sabe)."""
    try:
        r = candado.getLockInfo()               # PySide6: (pid, equipo, programa); otras versiones: (ok, pid, ...)
        if len(r) >= 4:
            return int(r[1]) if r[0] else 0
        return int(r[0] or 0)
    except Exception:
        return 0


def _quitar_portada(v):
    if v:
        try:
            import ctypes
            from ctypes import wintypes
            ctypes.windll.user32.DestroyWindow.argtypes = [wintypes.HWND]
            ctypes.windll.user32.DestroyWindow(v)
        except Exception:
            pass


def app():
    _tiempo("app()")
    # (1.6.0) sin portada: la persona no quiere el cuadro de arranque («elimina eso», 17-nov); la ventana sale sola
    nativa = None
    _tiempo("sin portada")
    from PySide6.QtCore import (Qt, QThread, Signal, QTimer, QPoint, QPointF, QRect, QRectF, QSize, QSizeF, QFileSystemWatcher, QVariantAnimation,
                                QEasingCurve, QEvent, QLockFile)
    try:        # (23-nov, MEDIDO: congelon de 150 ms al abrir) PySide LEE EL CODIGO de cada modulo que se importa despues
        #         (inspect.getsource) para saber si usa «__feature__»: aqui nadie lo usa, asi que no hace falta leer nada
        sys.modules["shibokensupport.feature"]._mod_uses_pyside = lambda _modulo: True
    except Exception:
        pass
    from PySide6.QtGui import (QColor, QIcon, QPainter, QPixmap, QPen, QBrush, QFont, QPainterPath,
                               QRadialGradient, QLinearGradient, QImageReader, QRegion)
    from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
                                   QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                                   QPushButton, QSizeGrip, QSlider, QStackedWidget, QVBoxLayout, QWidget, QScrollArea, QSizePolicy,
                                   QButtonGroup)
    import qt_kit
    import piezas                                  # (1.6.0) las piezas del diseño nuevo (Higgsfield, 17-nov)
    _tiempo("PySide6 importado")

    ESMERALDA = QColor("#F2F4F5")     # (1.9.32) el acento, blanco
    TEXTO, TENUE, AMBAR, ROJO = "#EAF2F0", "#97ABB0", "#F2B84B", "#F58E80"
    # ---- fuentes (medido el 2026-11-16 en una PC con 628 familias; todo esto era «tiempo de carga» al abrir)
    #  1. La primera vez que Qt mide un texto arma la lista de fuentes de la PC: 0,2 s.
    #  2. Si un estilo pide una LISTA de familias («Cascadia Mono», «Consolas», ...) o un texto trae un simbolo que su
    #     fuente no tiene (✓ ☰ ✕ ▶ ⤓ ⚠ ✎, emojis), Qt prepara ademas TODAS las fuentes de reserva: otros 0,4 s. Lo
    #     disparaba el panel de registro (oculto) por su lista, y los simbolos de la barra y las pastillas.
    # Por eso: el estilo lleva UNA familia (la primera de la lista que existe, que es lo que la lista elegia); al abrir
    # no se pinta ningun simbolo de esos (iconos dibujados y equivalentes que la fuente si trae: ≡ × ► ↓); y las dos
    # cosas se preparan en un hilo que llama a Qt directamente, sin el candado de Python (calentar_fuentes).
    FAMILIAS_UI = ("Segoe UI Variable Display", "Segoe UI", "SF Pro Display", "Helvetica Neue", "Arial")
    FAMILIAS_MONO = ("Cascadia Mono", "Consolas", "Menlo", "Courier New")

    def primera_que_hay(familias):
        """La primera familia instalada, entre comillas para el estilo (lo mismo que resolveria la lista entera)."""
        from PySide6.QtGui import QFontDatabase
        for f in familias:
            try:
                if QFontDatabase.hasFamily(f):
                    return '"%s"' % f
            except Exception:
                break
        return ", ".join('"%s"' % f for f in familias)

    def calentar_fuentes():
        """Windows: devuelve preparar(caracter), que mide un caracter llamando a Qt directamente (ctypes) y por eso
        puede correr en otro hilo SIN parar la ventana (medido: el hilo de la ventana sigue a toda velocidad; con
        QFontMetrics desde Python se quedaba parado igual). «I» arma la lista de fuentes de la PC; «✓» prepara las
        de reserva. None si no se puede (otro sistema u otra version de Qt): entonces se hace solo, al primer uso."""
        if not rutas.ES_WIN:
            return None
        try:
            import ctypes
            import shiboken6
            from PySide6.QtGui import QFontMetrics
            try:
                gui = ctypes.CDLL("Qt6Gui.dll")
            except OSError:
                import PySide6
                gui = ctypes.CDLL(os.path.join(os.path.dirname(PySide6.__file__), "Qt6Gui.dll"))
            medir = getattr(gui, "?horizontalAdvance@QFontMetrics@@QEBAHVQChar@@@Z")   # int (QChar) const, x64
            medir.restype = ctypes.c_int
            medir.argtypes = [ctypes.c_void_p, ctypes.c_ushort]
            f = QFont()
            f.setPixelSize(14)
            fm = QFontMetrics(f)
            puntero = shiboken6.getCppPointer(fm)[0]

            def preparar(caracter, _vivo=fm):                 # _vivo: el objeto de Qt no se libera mientras se use
                try:
                    medir(puntero, ord(caracter))
                except Exception:
                    pass
            return preparar
        except Exception:
            return None

    def icono_trazo(tipo, color, lado=14):
        """Iconos de trazo dibujados (palomita, lapiz): nitidos a cualquier escala y sin pedir ninguna fuente."""
        k = 4                                                  # se dibuja a 4x y Qt lo reduce segun la pantalla
        pm = QPixmap(lado * k, lado * k)
        pm.setDevicePixelRatio(k)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(color), lado * 0.13, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        s = float(lado)
        camino = QPainterPath()
        if tipo == "palomita":
            camino.moveTo(s * 0.16, s * 0.54)
            camino.lineTo(s * 0.40, s * 0.77)
            camino.lineTo(s * 0.86, s * 0.25)
        elif tipo == "lapiz":
            camino.moveTo(s * 0.14, s * 0.86)                  # punta
            camino.lineTo(s * 0.20, s * 0.62)
            camino.lineTo(s * 0.66, s * 0.16)                  # cuerpo
            camino.lineTo(s * 0.84, s * 0.34)
            camino.lineTo(s * 0.38, s * 0.80)
            camino.closeSubpath()
            camino.moveTo(s * 0.55, s * 0.27)                  # la virola
            camino.lineTo(s * 0.73, s * 0.45)
        p.drawPath(camino)
        p.end()
        return QIcon(pm)

    QSS = """
    QWidget { color: %(t)s; font-family: %(f)s; font-size: 14px; }
    QLabel { background: transparent; }
    QFrame#nav { background: rgba(14, 30, 38, 0.82); border: 1px solid rgba(201, 162, 103, 0.28);
                 border-radius: 24px; }
    QPushButton#tab { background: transparent; border: 1px solid transparent; border-radius: 16px; padding: 8px 18px;
                      color: %(m)s; font-weight: 600; }
    QPushButton#tab:hover { color: %(t)s; background: rgba(255,255,255,0.05); }
    QPushButton#tab:checked { background: #F2F4F5; color: #04150D; }
    QPushButton#icono { background: rgba(14, 30, 38, 0.82); border: 1px solid rgba(34,196,126,0.45);
                        border-radius: 12px; font-size: 24px; padding: 0 0 3px 0; }
    QPushButton#icono:hover, QPushButton#icono:checked { background: rgba(34,196,126,0.18); }
    QFrame#ventanita { background: rgba(14, 30, 38, 0.82); border: 1px solid rgba(255,255,255,0.06);
                       border-radius: 18px; }
    QPushButton#ctrl { background: transparent; border: 1px solid transparent; border-radius: 10px; font-size: 14px;
                       color: %(m)s; padding: 0; }
    QPushButton#ctrl:hover { background: rgba(255,255,255,0.08); color: %(t)s; }
    QPushButton#cerrar:hover { background: #C42B1C; color: white; }
    QPushButton#cerrar { background: transparent; border: 1px solid transparent; border-radius: 10px; color: %(m)s;
                         padding: 0 0 2px 0; font-size: 21px; }
    /* (1.9.42, la persona: «pule eso acorde a los colores») el aviso, en el negro y dorado del programa */
    QFrame#aviso { border-radius: 14px; border: 1px solid rgba(226,176,79,0.42);
                   background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(44,36,20,0.94), stop:0.35 rgba(22,21,19,0.94),
                   stop:1 rgba(16,16,17,0.94)); }
    QFrame#aviso[tipo="warn"] { border-color: rgba(242,184,75,0.75);
                   background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(70,50,12,0.95), stop:0.4 rgba(30,25,15,0.95),
                   stop:1 rgba(18,17,16,0.95)); }
    QFrame#aviso[tipo="error"] { border-color: rgba(240,122,106,0.7);
                   background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(70,22,18,0.95), stop:0.4 rgba(30,18,17,0.95),
                   stop:1 rgba(18,16,16,0.95)); }
    QLabel#aviso_i { background: #E2B04F; color: #1A1407; border-radius: 10px; font-weight: 800; font-size: 12px; }
    QLabel#aviso_i[tipo="warn"] { background: #F2B84B; }
    QLabel#aviso_i[tipo="error"] { background: #F07A6A; color: #2A0A06; }
    QLabel#aviso_t { color: #F2EEE6; font-size: 14px; }
    QLabel#hora { color: %(m)s; }
    QLabel#titulo { font-size: 40px; font-weight: 800; letter-spacing: 0.5px; }
    QLabel#sub { color: #EBCB8F; font-weight: 500; font-size: 15px; }
    QLabel#sub[tipo="ok"] { color: #C9D2D5; }   /* (1.9.32) sin verde: gris claro, como la pastilla blanca mate */
    QLabel#sub[tipo="error"] { color: #F07A6A; }
    QPushButton#pill { background: rgba(14, 30, 38, 0.80); border: 1px solid rgba(255,255,255,0.14);
                       border-radius: 12px; padding: 8px 16px; font-weight: 700; color: %(m)s; }
    QPushButton#pill:hover { color: %(t)s; border-color: #FFFFFF; }
    QPushButton#pill:checked { background: rgba(255,255,255,0.14); color: #FFFFFF; border-color: #FFFFFF; }
    QPushButton#pill:disabled { color: rgba(143,163,168,0.5); }
    QPushButton#chip { background: rgba(14, 30, 38, 0.80); border: 1px solid rgba(255,255,255,0.26);
                       border-radius: 9px; padding: 8px 18px; color: #F1F5F6; font-weight: 500; }
    QPushButton#chip:hover { background: rgba(255,255,255,0.08); }
    QFrame#vidrio { background: rgba(12, 26, 34, 0.80); border: 1px solid rgba(201,162,103,0.25);
                    border-radius: 18px; }
    QFrame#carpeta { background: rgba(12, 26, 34, 0.80); border: 1px solid rgba(34,196,126,0.35);
                     border-radius: 18px; }
    QFrame#carpeta[estado="falta"] { border-color: rgba(242,184,75,0.75); }
    QFrame#soltar { border: 2px dashed rgba(34,196,126,0.45); border-radius: 18px; background: rgba(8, 24, 28, 0.55); }
    QLabel#grande { font-size: 34px; font-weight: 800; }
    QLabel#etq { color: %(m)s; font-weight: 600; letter-spacing: 1px; font-size: 12px; }
    QLabel#estado_c { color: #7CF2C0; font-weight: 600; }
    QLabel#estado_c[estado="falta"] { color: #F2B84B; }
    QPushButton#boton { background: #F2F4F5; color: #04150D; border: 1px solid #F2F4F5; border-radius: 10px; padding: 9px 16px;
                        font-weight: 700; }
    QPushButton#boton:hover { background: #45E3A0; }
    QPushButton#borde { background: transparent; border: 1px solid rgba(255,255,255,0.14); border-radius: 10px;
                        padding: 9px 16px; font-weight: 600; }
    QPushButton#borde:hover { background: rgba(255,255,255,0.06); }
    QLineEdit, QComboBox { background: rgba(4, 14, 20, 0.85); border: 1px solid rgba(255,255,255,0.12);
                           border-radius: 10px; padding: 10px 12px; font-weight: 600; }
    QLineEdit:focus, QComboBox:focus { border-color: #F2F4F5; }
    QComboBox::drop-down { border: none; width: 26px; }
    QComboBox QAbstractItemView { background: #0E1E26; border: 1px solid rgba(255,255,255,0.12); outline: none;
                                  selection-background-color: rgba(34,196,126,0.25); selection-color: %(t)s; }
    QCheckBox { spacing: 10px; }
    QCheckBox::indicator { width: 20px; height: 20px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.2);
                           background: rgba(4,14,20,0.85); }
    QCheckBox::indicator:checked { background: #F2F4F5; border-color: #F2F4F5; }
    QSlider::groove:horizontal { height: 6px; background: rgba(255,255,255,0.10); border-radius: 3px; }
    QSlider::sub-page:horizontal { background: #F2F4F5; border-radius: 3px; }
    QSlider::handle:horizontal { background: white; border: 2px solid #F2F4F5; width: 14px; margin: -6px 0;
                                 border-radius: 9px; }
    QPlainTextEdit { background: rgba(4, 12, 18, 0.88); border: 1px solid rgba(255,255,255,0.08);
                     border-radius: 14px; padding: 8px; font-family: %(mono)s;
                     font-size: 12px; color: #B8C7CB; }
    QScrollBar:vertical { background: transparent; width: 8px; }
    QScrollBar::handle:vertical { background: rgba(255,255,255,0.15); border-radius: 4px; min-height: 24px; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar:horizontal { background: transparent; height: 8px; }
    QScrollBar::handle:horizontal { background: rgba(255,255,255,0.15); border-radius: 4px; min-width: 24px; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
    QAbstractScrollArea::corner { background: transparent; border: none; }
    QToolTip { background: #0E1E26; color: %(t)s; border: 1px solid rgba(255,255,255,0.12); padding: 6px 8px; }
    QFrame#hoja { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(30,29,27,250), stop:0.5 rgba(19,19,20,251),
                  stop:1 rgba(12,12,13,252)); border: 2px solid #D9B15C; border-radius: 30px; }
    /* (1.9.42, la persona: «igual al arrastrar algo») el «Suelta aquí», dorado como el resto */
    QFrame#hoja[modo="soltar"] { border: 2px dashed rgba(226,176,79,0.9);
                  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(40,33,20,0.95), stop:1 rgba(14,14,15,0.96)); }
    QLabel#hoja_titulo { font-size: 24px; font-weight: 800; }
    QLabel#hoja_texto { color: #C9C3B8; font-size: 15px; }
    QLabel#hoja_icono { color: #F2F4F5; font-size: 44px; font-weight: 800; }
    QMessageBox, QDialog { background: #0E1E26; }
    QMessageBox QPushButton, QDialog QPushButton { background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.16);
                                                   border-radius: 10px; padding: 8px 16px; font-weight: 600; min-width: 84px; }
    QMessageBox QPushButton:hover, QDialog QPushButton:hover { background: rgba(255,255,255,0.13); }
    QMessageBox QPushButton:default, QDialog QPushButton:default { background: #F2F4F5; color: #04150D; border-color: #F2F4F5; }
    QLabel#marca { font-size: 16px; font-weight: 800; letter-spacing: 1.5px; color: #FFFFFF; }
    QPushButton#estado { background: rgba(14, 30, 38, 0.82); border: 1px solid rgba(34,196,126,0.40); border-radius: 15px;
                         padding: 6px 14px 6px 10px; font-weight: 600; font-size: 13px; }
    QPushButton#estado:hover, QPushButton#estado:checked { background: rgba(34,196,126,0.16); }
    QPushButton#estado[tipo="warn"] { border-color: rgba(242,184,75,0.6); }
    QPushButton#estado[tipo="error"] { border-color: rgba(240,122,106,0.65); }
    QPushButton#estado[tipo="oro"] { border-color: rgba(217,164,65,0.6); }
    QFrame#dock { background: rgba(12, 26, 34, 0.86); border: 1px solid rgba(201,162,103,0.30); border-radius: 22px; }
    QPushButton#chip2 { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.13); border-radius: 12px;
                        padding: 8px 16px; font-weight: 600; }
    QPushButton#chip2:hover { border-color: rgba(34,196,126,0.6); }
    QPushButton#chip2[tipo="falta"] { border-color: rgba(242,184,75,0.75); color: #F2B84B; }
    QPushButton#chip2[tipo="oro"] { color: #EBCB8F; border-color: rgba(201,162,103,0.45); text-align: left; }
    QPushButton#chip2[tipo="ok"] { border-color: rgba(34,196,126,0.45); }
    QFrame#seg { background: rgba(4, 14, 20, 0.72); border: 1px solid rgba(255,255,255,0.10); border-radius: 12px; }
    QPushButton#segb, QPushButton#segchico { background: transparent; border: 1px solid transparent; border-radius: 9px;
                                             padding: 7px 16px; color: %(m)s; font-weight: 600; }
    QPushButton#segchico { padding: 6px 10px; font-size: 12px; }
    QPushButton#segb:hover, QPushButton#segchico:hover { color: %(t)s; }
    QPushButton#segb:checked, QPushButton#segchico:checked { background: rgba(34,196,126,0.28); color: #B9FFE0;
                                                             border-color: rgba(34,196,126,0.75); }
    QPushButton#segb:disabled:checked { background: rgba(34,196,126,0.18); color: #8FD9B8; }
    QFrame#tarjeta { background: rgba(12, 26, 34, 0.84); border: 1px solid rgba(201,162,103,0.22); border-radius: 18px; }
    QLabel#tarjeta_t { font-size: 18px; font-weight: 700; }
    QFrame#stat { background: rgba(12, 26, 34, 0.84); border: 1px solid rgba(255,255,255,0.10); border-radius: 18px; }
    QFrame#stat[estado="falta"] { border-color: rgba(242,184,75,0.65); }
    QLabel#stat_n { font-size: 38px; font-weight: 800; }
    QLabel#titulo_pag { font-size: 28px; font-weight: 800; }
    QLabel#etq_campo { color: %(t)s; font-weight: 700; font-size: 14px; }
    QPushButton#link { background: transparent; border: none; color: #8FD9B8; font-weight: 600; padding: 4px 6px; }
    QPushButton#link:hover { color: #B9FFE0; }
    """          # se completa al aplicarlo: %(t)s %(m)s y las familias %(f)s %(mono)s (ver estilo_completo)

    def estilo_completo(s=None):
        if s is not None:
            piezas.ESCALA = s
        return QSS % {"t": TEXTO, "m": TENUE, "f": primera_que_hay(FAMILIAS_UI),
                      "mono": primera_que_hay(FAMILIAS_MONO)} + qss_diseno()

    def qss_diseno():
        """(1.6.0) El estilo de las maquetas de Higgsfield, con sus medidas (piezas.px: px de la maqueta de 2048 de
        ancho por la escala de la ventana). Va despues del estilo de siempre: lo que repite, manda."""
        p = piezas.px
        # (1.7.8, auditoria) el verde de la marca, vivo, con el texto de la pestaña activa OSCURO (blanco era ~2,3:1)
        # (1.7.8, la persona: «botones Liquid Glass») vidrio en QSS: luz arriba (degradado), filo mas brillante arriba
        # que abajo y la pestaña activa como una gota de vidrio verde (brillo arriba, verde profundo abajo)
        # (1.9.32, «elegante como el instalador») el «verde» de los elegidos ahora es BLANCO con el texto oscuro
        verde = ("qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:0.18 #F7F9FA, stop:0.55 #E9EDEF, "
                 "stop:1 #C9D0D3)")
        vidrio = ("qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.13), stop:0.45 rgba(14,30,36,0.80), "
                  "stop:1 rgba(10,22,28,0.84))")
        return """
    QLabel#marca {{ font-size: {a}px; font-weight: 600; letter-spacing: 1px; color: #FFFFFF; }}
    /* (1.9.32, 1-dic, la persona eligio la 2 de 10 «Pastilla blanca mate»: «elegantes y modernas, no tan IA») sin
       vidrio ni brillos: el contenedor apenas marcado y la activa, una pastilla blanca PLANA (piezas.GotaPestanas) */
    QFrame#nav {{ background: rgba(16, 17, 18, 0.62); border: 1px solid rgba(255, 255, 255, 0.09);
                 border-radius: {nav_r}px; }}
    QPushButton#tab {{ font-size: {b}px; font-weight: 500; color: #B7C1C4; padding: {tab_v}px {tab_h}px;
                      border-radius: {tab_r}px; border: 1px solid transparent; }}
    QPushButton#tab:hover {{ background: rgba(255,255,255,0.06); color: #FFFFFF; }}
    QPushButton#tab:checked {{ background: transparent; color: #FFFFFF; border: 1px solid transparent;
                              font-weight: 600; }}
    QPushButton#tab:checked[llego="true"] {{ color: #0B0D0E; }}
    QPushButton#tab:checked:hover {{ background: transparent; border-color: transparent; }}
    QPushButton#estado {{ font-size: {c}px; font-weight: 500; padding: {e_v}px {e_h}px; border-radius: {e_r}px;
                         background: {vidrio}; border: 1px solid rgba(34, 196, 126, 0.75);
                         border-top-color: rgba(160, 255, 210, 0.95); }}
    QPushButton#estado[tipo="oro"] {{ border-color: rgba(226, 176, 79, 0.85); border-top-color: rgba(255, 228, 160, 0.95); }}
    QFrame#ventanita {{ background: transparent; border: none; }}
    QPushButton#ctrl, QPushButton#cerrar {{ background: transparent; border: none; border-radius: {ctl_r}px; }}
    QPushButton#ctrl:hover {{ background: rgba(255,255,255,0.08); }}
    QPushButton#cerrar:hover {{ background: #C42B1C; }}
    QPushButton#logo {{ background: transparent; border: none; padding: 0; }}
    QLabel#sub {{ font-size: {d}px; }}
    QFrame#dock {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(24, 56, 60, 0.90),
                  stop:1 rgba(10, 28, 34, 0.90)); border: 1px solid rgba(140, 215, 200, 0.38);
                  border-radius: {dock_r}px; }}
    QPushButton#chip2 {{ font-size: {g}px; font-weight: 400; color: #F1F5F6; padding: {ch_v}px {ch_h}px;
                        border-radius: {ch_r}px; background: rgba(255,255,255,0.035);
                        border: 1px solid rgba(255,255,255,0.20); }}
    QPushButton#chip2:hover {{ border-color: rgba(120, 230, 180, 0.6); }}
    QPushButton#barra_c {{ font-size: {g}px; font-weight: 400; color: #F1F5F6; padding: {ch_v}px {ch_h}px;
                          padding-left: {ch_e}px; text-align: left; background: transparent; border: none;
                          border-right: 1px solid rgba(140, 215, 200, 0.30); border-radius: 0px; }}
    QPushButton#barra_c:hover {{ background: rgba(255,255,255,0.05); }}
    QPushButton#barra_c[centro="1"] {{ text-align: center; padding-left: {ch_h}px; }}
    QPushButton#barra_c[lado="izq"] {{ border-top-left-radius: {dock_r}px; border-bottom-left-radius: {dock_r}px; }}
    QPushButton#barra_trailer {{ font-size: {g}px; font-weight: 500; color: #FFFFFF; padding: {ch_v}px {ch_h}px;
                                background: {verde}; border: none; border-radius: 0px;
                                border-top-right-radius: {dock_r}px; border-bottom-right-radius: {dock_r}px; }}
    QPushButton#barra_trailer:hover {{ background: #26BE80; }}    QPushButton#chip2[tipo="falta"] {{ border-color: rgba(242,184,75,0.85); color: #F2B84B; }}
    QPushButton#chip2[tipo="oro"] {{ text-align: left; padding-left: {ch_e}px; color: #F1F5F6;
                                    border-color: rgba(255,255,255,0.20); }}
    QFrame#seg {{ background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.20);
                 border-radius: {seg_r}px; }}
    QPushButton#segb {{ font-size: {g}px; font-weight: 400; color: #E3EBED; padding: {sb_v}px {sb_h}px;
                       border-radius: {sb_r}px; border: 1px solid transparent; background: transparent; }}
    QPushButton#segb:checked {{ background: {verde}; color: #0B0F10; border: 1px solid rgba(255, 255, 255, 0.9); }}
    QPushButton#segb:disabled:checked {{ background: {verde}; color: #0B0F10; }}
    QPushButton#pill {{ font-size: {g}px; font-weight: 400; color: #E3EBED; padding: {pl_v}px {pl_h}px;
                       border-radius: {pl_r}px; background: rgba(255,255,255,0.035);
                       border: 1px solid rgba(255,255,255,0.20); }}
    QPushButton#pill:hover {{ border-color: rgba(120, 230, 180, 0.7); color: #FFFFFF; }}
    QPushButton#pill:checked {{ background: {verde}; color: #0B0F10; border: 1px solid #FFFFFF; }}
    QLabel#eta {{ font-size: {g}px; font-weight: 400; color: #F1F5F6; }}
    QLabel#titulo_pag {{ font-size: {h1}px; font-weight: 700; }}
    QPushButton#boton_verde {{ font-size: {g}px; font-weight: 600; color: #0B0F10; padding: {bv_v}px {bv_h}px;
                              border-radius: {bv_r}px; background: {verde}; border: 1px solid #FFFFFF; }}
    QPushButton#boton_verde:hover {{ background: #FFFFFF; }}
    QFrame#stat {{ background: rgba(14, 32, 40, 0.80); border: 1px solid rgba(160, 205, 210, 0.22);
                  border-radius: {st_r}px; }}
    QFrame#stat[estado="falta"] {{ border-color: rgba(242,184,75,0.75); }}
    QLabel#stat_t {{ font-size: {st_t}px; font-weight: 500; }}
    QLabel#stat_n {{ font-size: {st_n}px; font-weight: 700; }}
    QPushButton#chip_ok {{ font-size: {ok_f}px; font-weight: 400; color: #FFFFFF; padding: {ok_v}px {ok_h}px;
                          border-radius: {ok_r}px; background: rgba(16, 70, 48, 0.55); border: 1px solid #2FC27F;
                          text-align: left; }}
    QPushButton#chip_ok[tipo="falta"] {{ border-color: #F2B84B; color: #F2B84B; background: rgba(70, 52, 16, 0.5); }}
    QFrame#vidrio {{ background: rgba(14, 32, 40, 0.74); border: 1px solid rgba(160, 210, 210, 0.22);
                    border-radius: {vd_r}px; }}
    QLabel#titulo_card {{ font-size: {tc}px; font-weight: 700; }}
    QLabel#ayuda_t {{ font-size: {ay}px; color: #AFC0C4; }}
    QLabel#etq_campo {{ font-size: {ec}px; font-weight: 700; color: #FFFFFF; }}
    QLineEdit {{ font-size: {le}px; font-weight: 400; padding: {le_v}px {le_h}px; border-radius: {le_r}px;
                background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.20); }}
    QLineEdit:focus {{ border-color: #2FC27F; }}
    QPushButton#pill_tipo {{ font-size: {pt}px; font-weight: 400; color: #E3EBED; padding: {pt_v}px {pt_h}px;
                            border-radius: {pt_r}px; background: rgba(255,255,255,0.03);
                            border: 1px solid rgba(255,255,255,0.20); }}
    QPushButton#pill_tipo:hover, QPushButton#pill_vista:hover {{ background: rgba(255,255,255,0.08); }}
    QPushButton#pill_tipo:checked {{ background: {verde}; color: #0B0F10; border: 1px solid #FFFFFF;
                                    font-weight: 600; }}
    QPushButton#pill_vista {{ font-size: {pv}px; font-weight: 500; color: #E3EBED; padding: {pv_v}px {pv_h}px;
                             border-radius: {pv_r}px; background: rgba(255,255,255,0.03);
                             border: 1px solid rgba(255,255,255,0.20); }}
    QPushButton#pill_vista:checked {{ background: {verde}; color: #0B0F10; border: 1px solid #FFFFFF;
                                     font-weight: 600; }}
    QLabel#nota_t {{ font-size: {nt}px; color: #9DB0B6; }}
    QFrame#tarjeta {{ background: rgba(13, 30, 38, 0.93); border: 1px solid rgba(160, 210, 210, 0.24);
                     border-radius: {tj_r}px; }}
    QLabel#tarjeta_t {{ font-size: {tj_t}px; font-weight: 700; }}
    QLabel#fila_aj {{ font-size: {fa}px; }}
    QLabel#sub_aj {{ font-size: {sa}px; }}
    QFrame#caja_estado {{ background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.14);
                         border-radius: {ce_r}px; }}
    QPushButton#borde {{ font-size: {fa}px; font-weight: 400; padding: {bo_v}px {bo_h}px; border-radius: {bo_r}px;
                        background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.26); }}
    QPushButton#borde:hover {{ background: rgba(255,255,255,0.08); }}
    QPushButton#chip {{ font-size: {g}px; padding: {bo_v}px {bo_h}px; border-radius: {bo_r}px; }}
    QPushButton#cancelar {{ font-size: {cn}px; font-weight: 500; color: #FFFFFF; padding: {cn_v}px {cn_h}px;
                           border-radius: {cn_r}px; background: rgba(255,255,255,0.03);
                           border: 1px solid rgba(255,255,255,0.40); }}
    QPushButton#cancelar:hover {{ background: rgba(255,255,255,0.08); }}
    QLabel#eta_t {{ font-size: {g}px; color: #F1F5F6; }}
    QSlider::groove:horizontal {{ height: {sl_g}px; background: rgba(140, 160, 170, 0.35); border-radius: {sl_gr}px; }}
    QSlider::sub-page:horizontal {{ background: #F2F4F5; border-radius: {sl_gr}px; }}
    QSlider::handle:horizontal {{ background: #FFFFFF; border: {sl_b}px solid #9DB0B6; width: {sl_h}px;
                                 margin: -{sl_m}px 0; border-radius: {sl_hr}px; }}
    QSlider::handle:horizontal:hover {{ border-color: #6CF2B4; }}
    QSlider::handle:horizontal:pressed {{ background: #DFFFF0; border-color: #6CF2B4; }}
    """.format(
            verde=verde, vidrio=vidrio, a=p(32), b=p(30), c=p(28), d=p(30), g=p(36), h1=p(56),
            nav_r=p(34), tab_v=p(12), tab_h=p(40), tab_r=p(30), e_v=p(12), e_h=p(26), e_r=p(28), ctl_r=p(10),
            # (18-nov, la persona: «botones con dos diseños») TODOS los botones de esquina con el mismo radio (14)
            dock_r=p(40), ch_v=p(22), ch_h=p(30), ch_r=p(14), ch_e=p(36), seg_r=p(16), sb_v=p(16), sb_h=p(26),
            sb_r=p(12), pl_v=p(16), pl_h=p(22), pl_r=p(14), bv_v=p(18), bv_h=p(46), bv_r=p(14), st_r=p(28),
            st_t=p(36), st_n=p(80), ok_f=p(34), ok_v=p(10), ok_h=p(30), ok_r=p(28), vd_r=p(30), tc=p(50), ay=p(28),
            ec=p(34), le=p(36), le_v=p(20), le_h=p(30), le_r=p(14), pt=p(25), pt_v=p(16), pt_h=p(18), pt_r=p(14),
            pv=p(28), pv_v=p(16), pv_h=p(50), pv_r=p(14), nt=p(26), tj_r=p(28), tj_t=p(44), fa=p(32), sa=p(36),
            ce_r=p(14), bo_v=p(16), bo_h=p(30), bo_r=p(14), cn=p(34), cn_v=p(14), cn_h=p(46), cn_r=p(14),
            # (1.9.12, visto en la captura: el tirador de «Cuántas tomas» salia CUADRADO) alto = canal + 2 margenes y
            # ancho = lo de dentro + 2 bordes: redondeados por separado no daban un circulo, y con el radio mayor que
            # medio lado Qt lo pinta cuadrado. Ahora todo sale de un solo lado (sl_t) y el radio es su mitad justa
            sl_g=p(10), sl_gr=p(5), sl_b=p(4), sl_m=_sl_m(), sl_h=_sl_t() - 2 * p(4), sl_hr=_sl_t() // 2)

    def _sl_m():
        return max(2, (piezas.px(36) - piezas.px(10)) // 2)

    def _sl_t():
        return piezas.px(10) + 2 * _sl_m()

    # ------------------------------------------------------------------ trabajos en segundo plano
    class Trabajo(QThread):
        linea = Signal(str)
        avance = Signal(int, str)
        fin = Signal(object)
        fallo = Signal(str)

        def __init__(self, op, funcion=None):
            super().__init__()
            self.op = op
            self.funcion = funcion                     # None = armar todo; o motor.renderizar_editado

        def run(self):
            import trabajo_aparte
            if trabajo_aparte.disponible(self.funcion):
                self._aparte(trabajo_aparte)
            else:
                self._en_hilo()

        def _aparte(self, trabajo_aparte):
            """(29-nov, MEDIDO: con el armado en este proceso la ventana respondía en 15,8 ms de media en vez de 2,5,
            con picos de 106 ms: las llamadas a DaVinci no sueltan el candado de Python) el armado en otro proceso;
            aquí solo se oyen sus mensajes. La ventana se queda motor.CANDADO mientras dura (como antes el hilo)."""
            self.padre = padre = trabajo_aparte.Padre()
            # (7-dic, VISTO en la boda 28-nov: ▶ a las 11:49 con el análisis de fondo aún corriendo; este hilo esperó su
            # turno, el análisis calló 3 min escribiendo metadatos y a las 12:00 la ventana dio el armado por «sin
            # señales»: lo «reinició» —no había proceso que matar— y cerró DaVinci a la fuerza) mientras espera su
            # turno no hay armado que vigilar: _revisar_senal lo deja estar
            self.esperando_turno = True
            with motor.CANDADO:
                self.esperando_turno = False
                if rutas.PARAR.is_set():                 # (29-nov) cancelado o cerrado mientras esperaba su turno
                    self.linea.emit("Cancelado por la persona.")
                    self.fallo.emit(CANCELADO)
                    return
                motivo = padre.lanzar(self.funcion, self.op)
                if motivo is not None:
                    registro.info("Armado aparte no disponible (%s): va en un hilo, como antes." % motivo)
                    self.padre = None
                else:
                    try:
                        self._oir(padre)
                    finally:
                        padre.cerrar()
                        padre.esperar_salida()       # (7-dic) que cierre solo: sus IA y su «fin normal»
                        padre.matar()
                    return
            self._en_hilo()

        def _oir(self, padre):
            fin = False
            while True:
                if rutas.PARAR.is_set():
                    padre.parar()
                m = padre.recibir()
                if m is None:
                    continue
                self.ultima = time.time()            # (2-dic) late o habla: sigue vivo (_revisar_senal)
                que = m[0]
                if que == "linea":
                    self.linea.emit(m[1])
                elif que == "avance":
                    self.avance.emit(m[1], m[2])
                elif que == "reg":
                    registro._log.log(m[1], m[2])
                elif que == "fin":
                    fin = True
                    self.fin.emit(m[1])
                elif que == "cancelado":
                    fin = True
                    self.linea.emit("Cancelado por la persona.")
                    self.fallo.emit(CANCELADO)
                elif que == "fallo":
                    fin = True
                    registro.error("Armado: %s" % m[2])
                    self.linea.emit("No se pudo terminar: %s" % m[1])
                    self.fallo.emit(m[1])
                elif que == "cerrado":
                    if not fin:
                        if rutas.PARAR.is_set():
                            self.linea.emit("Cancelado por la persona.")
                            self.fallo.emit(CANCELADO)
                        else:
                            import trabajo_aparte
                            texto = trabajo_aparte.motivo_cierre(m[1])      # (20-dic) Windows apagándose no es DaVinci
                            registro.error("Armado: %s" % texto)
                            self.linea.emit("No se pudo terminar: %s" % texto)
                            self.fallo.emit(texto)
                    return

        def matar(self):
            p = getattr(self, "padre", None)
            if p is not None:
                p.matar()

        def _en_hilo(self):
            import threading
            hilo = threading.current_thread()

            def log(m):
                # (1.6.0) «Cancelar»: el trabajo se corta en el siguiente mensaje de ESTE hilo (los demas hilos miran
                # rutas.PARAR al empezar cada archivo)
                if rutas.PARAR.is_set() and threading.current_thread() is hilo:
                    raise rutas.Detenido()
                self.linea.emit(str(m))
            try:
                res = (self.funcion or motor.armar_todo)(log, lambda p, t: self.avance.emit(int(p), str(t)), **self.op)
                self.fin.emit(res)
            except rutas.Detenido:
                self.linea.emit("Cancelado por la persona.")
                self.fallo.emit(CANCELADO)
            except Exception as ex:
                registro.error("Armado: %s" % traceback.format_exc())      # la traza, al registro (no a la persona)
                self.linea.emit("No se pudo terminar: %s" % ex)
                self.fallo.emit(str(ex))
            except BaseException as ex:          # (1.8.0, auditoria) un SystemExit dentro de build_trailers (exec) no
                registro.error("Armado: %s" % traceback.format_exc())     # emitia ni fin ni fallo
                self.fallo.emit("el armado se detuvo (%s)" % (ex.__class__.__name__,))

    class Preanalisis(QThread):
        """(1.8.2) El analisis en segundo plano en cuanto se suelta la carpeta (motor.preanalizar)."""
        linea = Signal(str)
        corrio = True                                    # (23-dic, mejora 2834) False: el motor estaba ocupado y no corrió

        def run(self):
            try:
                if not self._aparte():
                    motor.preanalizar(lambda m: self.linea.emit(str(m)))
            except rutas.Detenido:
                pass
            except Exception:
                registro.error("Preanalisis: %s" % traceback.format_exc())

        def _aparte(self):
            """(30-nov, MEDIDO: con el análisis en un hilo de la ventana, 31 huecos de más de 50 ms y uno de 764 ms en
            130 s: «va trabado» justo mientras la persona escribe el nombre) El análisis en SU proceso, como el armado.
            True si se hizo (o no tocaba); False si no se pudo lanzar: va en este hilo, como antes."""
            import trabajo_aparte
            if os.environ.get("TRAILER_PREANALISIS") == "0":
                return True
            if not trabajo_aparte.disponible("analizar_aparte"):
                return False
            if not motor.CANDADO.acquire(timeout=1):
                self.corrio = False
                return True                              # el motor está ocupado: como motor.preanalizar, no hace nada
            try:
                hecho, motivo = trabajo_aparte.correr_y_esperar("analizar_aparte", {"pre": True},
                                                                lambda m: self.linea.emit(str(m)))
            finally:
                motor.CANDADO.release()
            if not hecho:
                registro.info("Análisis aparte no disponible (%s): va en un hilo, como antes." % motivo)
            return hecho

    def _material_contado():
        """En un hilo: lo que hay y, de eso, cuántos videos faltan por analizar («_faltan»), contados a la vez. (25-dic) Por separado, el
        tiempo salía con la cuenta de otro material."""
        res = motor.revisar_material()
        try:
            import analizar_material as am
            res["_faltan"] = am.cuantos_faltan()
        except Exception:
            pass
        return res

    class Copia(QThread):
        """Copia ordenada a 1 MATERIAL. Si es un evento nuevo, antes guarda aparte el material del anterior."""
        avance = Signal(float, str, int, int)            # fraccion (por bytes), archivo, i, n
        fin = Signal(object)

        def __init__(self, archivos, tipo=None, examen=None, anterior=None):
            super().__init__()
            self.archivos, self.tipo, self.examen, self.anterior = archivos, tipo, examen, anterior
            self.cancelar = False
            self.copiando = True                             # (24-dic) False: ya solo cuenta lo que quedó

        def _contar(self, res):
            """(24-dic, mejora 2933, MEDIDO: 23 ms con 21 archivos, y el astrolabio arrancaba a tirones hacia la sala) lo que
            quedó en el material, contado AQUÍ, en el hilo: la ventana lo recorría entero al terminar."""
            self.copiando = False
            try:
                res["material"] = _material_contado()
            except Exception as ex:
                registro.info("El material se cuenta en la ventana (en el hilo falló: %s)." % ex)
            return res

        def run(self):
            try:
                res = {}
                carpetas = [a for a in self.archivos if os.path.isdir(a)]
                if self.tipo is None and carpetas and len(carpetas) == len(self.archivos):
                    # (1.5.7, la persona: «si te arrastran la carpeta, es la ruta donde está: simplemente renombras») la
                    # carpeta se usa DONDE ESTA, sin copiar; sus archivos se renombran en su sitio al armar
                    for k, c in enumerate(carpetas):
                        motor.usar_carpeta(c, self.anterior if k == 0 else None)
                        self.avance.emit((k + 1) / float(len(carpetas)), os.path.basename(c), k + 1, len(carpetas))
                    ex = self.examen or {}
                    res.update({"copiados": dict(ex.get("cuenta") or {}), "ya_estaban": 0, "otros": ex.get("otros") or {},
                                "bytes": 0, "en_su_sitio": True,
                                "archivado": (None, 1) if self.anterior is not None else None})
                    self.fin.emit(self._contar(res))
                    return
                if self.anterior is not None:
                    res["archivado"] = motor.archivar_material(self.anterior)
                ultimo = [0.0, 0]

                def paso(hechos, total, nombre, i, n):   # sin inundar la ventana de avisos
                    f = hechos / float(total or 1)
                    if i != ultimo[1] or f - ultimo[0] >= 0.004:
                        ultimo[0], ultimo[1] = f, i
                        self.avance.emit(f, nombre, i, n)
                res.update(motor.copiar_material(self.archivos, paso, self.tipo, lambda: self.cancelar, self.examen))
                self.fin.emit(self._contar(res))
            except motor.Cancelado:
                self.fin.emit({"error": "copia cancelada", "cancelada": True})
            except Exception as ex:
                registro.error("Copia de material: %s" % traceback.format_exc())
                self.fin.emit({"error": str(ex)})

    class Chequeo(QThread):
        fin = Signal(object)

        def run(self):
            try:
                self.fin.emit(motor.chequeo())
            except Exception as ex:
                self.fin.emit([("Chequeo", False, str(ex))])

    class EstadoDV(QThread):                     # pregunta a DaVinci sin congelar la ventana
        fin = Signal(object)

        def run(self):
            try:
                self.fin.emit(motor.estado_davinci())
            except Exception:
                self.fin.emit((False, ""))

    # ------------------------------------------------------------------ interruptor (en vez de casilla)
    class Interruptor(QCheckBox):
        """Pista redonda con perilla que se desliza: se entiende de un vistazo si esta encendido."""
        def __init__(self, texto):
            super().__init__(texto)
            self.setCursor(Qt.PointingHandCursor)
            self._x = 0.0
            self._anim = QVariantAnimation(self)
            self._anim.setDuration(170)
            self._anim.setEasingCurve(QEasingCurve.OutCubic)
            self._anim.valueChanged.connect(self._mover)
            self.toggled.connect(self._cambio)

        def _mover(self, v):
            self._x = float(v)
            self.update()

        def _cambio(self, on):
            if not self.isVisible():
                self._x = 1.0 if on else 0.0
                return
            self._anim.stop()
            self._anim.setStartValue(self._x)
            self._anim.setEndValue(1.0 if on else 0.0)
            self._anim.start()

        def sizeHint(self):
            from PySide6.QtCore import QSize
            return QSize(60 + self.fontMetrics().horizontalAdvance(self.text()), 32)

        def hitButton(self, pos):
            return self.rect().contains(pos)

        def paintEvent(self, _):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            h, w = 24.0, 44.0
            y = (self.height() - h) / 2
            apagado, encendido = QColor(255, 255, 255, 38), QColor("#EEF1F2")
            t = self._x
            mezcla = QColor(int(apagado.red() + (encendido.red() - apagado.red()) * t),
                            int(apagado.green() + (encendido.green() - apagado.green()) * t),
                            int(apagado.blue() + (encendido.blue() - apagado.blue()) * t),
                            int(apagado.alpha() + (255 - apagado.alpha()) * t))
            p.setPen(QPen(QColor(255, 255, 255, 50), 1) if t < 0.5 else Qt.NoPen)
            p.setBrush(mezcla)
            p.drawRoundedRect(QRectF(1, y, w, h), h / 2, h / 2)
            r = h - 6
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFFFFF") if self.isEnabled() else QColor("#8FA3A8"))
            p.drawEllipse(QRectF(4 + t * (w - 6 - r), y + 3, r, r))
            p.setPen(QColor(TEXTO if self.isEnabled() else TENUE))
            p.drawText(QRectF(w + 14, 0, self.width() - w - 14, self.height()), Qt.AlignVCenter | Qt.AlignLeft,
                       self.text())

    # ------------------------------------------------------------------ hoja sobre la ventana
    class IconoSoltar(QWidget):
        """(1.9.42) El icono del «Suelta aquí»: un círculo dorado con la carpeta y una flecha que baja y entra en ella,
        con su halo que respira. Solo se pinta este cuadrito (no la ventana) y solo mientras se ve, a 60 c/s por tiempo."""
        LADO = 104

        def __init__(self, padre=None):
            super().__init__(padre)
            self.setFixedSize(self.LADO, self.LADO)
            self._t0 = time.time()
            self._reloj = QTimer(self)
            self._reloj.setInterval(piezas.CUADRO_MS)
            self._reloj.timeout.connect(self.update)

        def showEvent(self, e):
            self._t0 = time.time()
            self._reloj.start()
            super().showEvent(e)

        def hideEvent(self, e):
            self._reloj.stop()
            super().hideEvent(e)

        def paintEvent(self, _):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            t = ((time.time() - self._t0) % 1.6) / 1.6
            L = float(self.LADO)
            halo = 0.5 + 0.5 * math.sin(t * 2 * math.pi)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(226, 176, 79, int(28 + 42 * halo)))
            p.drawEllipse(QRectF(0, 0, L, L))
            p.setBrush(QColor("#E2B04F"))
            m = L * 0.12
            p.drawEllipse(QRectF(m, m, L - 2 * m, L - 2 * m))
            lado = L * 0.40
            pm = piezas.icono("carpeta", "#1A1407", lado)
            p.drawPixmap(QRectF((L - lado) / 2, L * 0.44, lado, lado), pm, QRectF(pm.rect()))
            # la flecha: baja de arriba hasta la carpeta y se apaga al entrar
            baja = min(1.0, t / 0.75)
            y = L * 0.22 + L * 0.16 * (1 - (1 - baja) ** 3)
            alfa = int(255 * (1.0 if t < 0.6 else max(0.0, 1 - (t - 0.6) / 0.25)))
            pen = QPen(QColor(26, 20, 7, alfa), max(2.0, L * 0.05))
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            cx = L / 2
            p.drawLine(QPointF(cx, y - L * 0.12), QPointF(cx, y + L * 0.06))
            p.drawLine(QPointF(cx - L * 0.07, y - L * 0.01), QPointF(cx, y + L * 0.06))
            p.drawLine(QPointF(cx + L * 0.07, y - L * 0.01), QPointF(cx, y + L * 0.06))

    class Hoja(QWidget):
        """Fondo oscurecido + tarjeta al centro, sobre toda la ventana: «suelta aqui», preguntas, datos del evento y la
        cuenta atras. Sin cuadros de dialogo del sistema."""
        def __init__(self, padre):
            super().__init__(padre)
            self.modo = None
            self.botones = []
            fuera = QVBoxLayout(self)
            fuera.setContentsMargins(24, 24, 24, 24)
            fuera.addStretch(1)
            fila = QHBoxLayout()
            fila.addStretch(1)
            self.tarjeta = QFrame(objectName="hoja")
            self.tarjeta.setMinimumWidth(380)
            self.tarjeta.setMaximumWidth(640)
            fila.addWidget(self.tarjeta, 10)
            fila.addStretch(1)
            fuera.addLayout(fila)
            fuera.addStretch(1)
            v = QVBoxLayout(self.tarjeta)
            v.setContentsMargins(32, 26, 32, 24)
            v.setSpacing(12)
            self.icono = QLabel("", objectName="hoja_icono")
            self.icono.setAlignment(Qt.AlignCenter)
            self.icono_soltar = IconoSoltar()            # (1.9.42) el del «Suelta aquí», dibujado y animado
            self.titulo = QLabel("", objectName="hoja_titulo")
            self.titulo.setAlignment(Qt.AlignCenter)
            self.titulo.setWordWrap(True)
            self.texto = QLabel("", objectName="hoja_texto")
            self.texto.setAlignment(Qt.AlignCenter)
            self.texto.setWordWrap(True)
            self.zona = QVBoxLayout()
            self.fila_b = QHBoxLayout()
            self.fila_b.setSpacing(10)
            v.addWidget(self.icono_soltar, 0, Qt.AlignHCenter)
            self.icono_soltar.hide()
            for x in (self.icono, self.titulo, self.texto):
                v.addWidget(x)
            v.addLayout(self.zona)
            v.addSpacing(6)
            v.addLayout(self.fila_b)
            self.hide()

        def mostrar(self, modo, titulo, texto="", botones=(), contenido=None, icono=""):
            self.modo = modo
            self.icono_soltar.setVisible(modo == "soltar")
            self.icono.setText("" if modo == "soltar" else icono)
            self.icono.setVisible(bool(icono) and modo != "soltar")
            self.titulo.setText(titulo)
            self.texto.setText(texto)
            self.texto.setVisible(bool(texto))
            for lay in (self.zona, self.fila_b):
                while lay.count():
                    w = lay.takeAt(0).widget()
                    if w is not None:
                        w.setParent(None)
                        w.deleteLater()
            if contenido is not None:
                self.zona.addWidget(contenido)
            self.botones = []
            if botones:
                self.fila_b.addStretch(1)
                for txt, accion, primario in botones:
                    b = QPushButton(txt, objectName="boton" if primario else "borde")
                    b.setCursor(Qt.PointingHandCursor)
                    b.clicked.connect(accion)
                    self.fila_b.addWidget(b)
                    self.botones.append(b)
                self.fila_b.addStretch(1)
            repulir(self.tarjeta, modo=modo)
            self.setGeometry(self.parentWidget().rect())
            if not self.isVisible():                  # (1.7) la barra en QML no se ve encima de la hoja
                self._tapados = piezas.tapar_quick(self.window())
            self.show()
            self.raise_()

        def ocultar(self, modo=None):
            if modo is None or self.modo == modo:
                self.modo = None
                self.hide()
                piezas.destapar_quick(getattr(self, "_tapados", None))
                self._tapados = []

        def paintEvent(self, _):
            QPainter(self).fillRect(self.rect(), QColor(3, 9, 13, 190))

        def mousePressEvent(self, e):
            e.accept()                            # lo de abajo no recibe clics mientras la hoja esta abierta

    # ------------------------------------------------------------------ fondo: cielo con estrellas
    class Cielo(QWidget):
        def __init__(self):
            super().__init__()
            rnd = random.Random(7)
            self.estrellas = [(rnd.random(), rnd.random(), rnd.choice((0.6, 0.8, 1.0, 1.0, 1.4, 1.8)),
                               rnd.random() * 6.28, 0.6 + rnd.random() * 1.6) for _ in range(260)]
            self.constelaciones = [[(0.06, 0.20), (0.15, 0.13), (0.22, 0.16), (0.30, 0.10)],
                                   [(0.07, 0.62), (0.12, 0.70), (0.20, 0.66), (0.24, 0.80), (0.14, 0.86)],
                                   [(0.78, 0.66), (0.84, 0.60), (0.91, 0.64), (0.88, 0.76), (0.95, 0.80)],
                                   [(0.80, 0.18), (0.86, 0.12), (0.93, 0.22)]]
            self.t = 0.0
            self._fondo = None                  # (ancho, alto, escala, QPixmap): degradados y constelaciones, ya pintados
            self._peli = self._cuadro = None    # (1.6.0) el cielo que se mueve (recursos/animaciones/cielo.mp4)
            self._t_tam = QTimer(self, singleShot=True, interval=450)
            self._t_tam.timeout.connect(self._video)
            # (1.6.1, la persona: «no se ve fluido») el video del cielo llega a 8 cuadros por segundo: en vez de saltar
            # de uno a otro (se veia a tirones en toda la ventana), cada cuadro se FUNDE con el anterior a 30 por
            # segundo. Mismo video y mismo proceso de ffmpeg; solo dos copias por pintada.
            self._antes = None                  # el cuadro anterior (img, datos)
            self._t_cuadro, self._periodo = 0.0, 0.125
            self._reloj = QTimer(self)
            self._reloj.timeout.connect(self._tic)
            self._reloj.start(self._paso_ms())

        PASO_MS = 50        # 20 por segundo: repintar TODA la ventana cuesta 8-12 ms (medido); las nebulosas van lentas
        # (15-dic, mejora 1191, MEDIDO con TRAILER_MEDIR_DESPERTARES=1: 16-20 despertares por segundo en TODAS las
        # páginas) sin video ni estrellas que titilan, el reloj solo vigila el ritmo del mosaico (en uso, minimizada,
        # trabajando): cada 250 ms basta, y lo que cambia de golpe (entrar al Inicio, trabajar) lo pide al momento
        PASO_QUIETO_MS = 250

        def _paso_ms(self):
            return self.PASO_MS if (self.VIDEO or self.TITILAN) else self.PASO_QUIETO_MS
        # (18-nov, la persona: «las animaciones de fondo nada fluido y sin sentido», «va algo trabado y lagueado») El
        # video del cielo (nebulosas a 8 cuadros por segundo, fundidas) obligaba a repintar TODA la ventana 20 veces
        # por segundo, con todo lo de encima: eso frenaba botones, paginas y el astrolabio. Ahora el cielo es la imagen
        # quieta y solo titilan unas estrellas, repintando nada mas sus pocos pixeles. VIDEO = True lo trae de vuelta.
        VIDEO = False
        TITILAN = 0              # (1.9.32) con la foto de fondo, sin estrellas que titilan (antes 26)

        _nebulosa = None

        def poner_nebulosa(self):
            """(1.7.7, la persona eligio «Nebulosa esmeralda») El fondo vivo: qml/Nebulosa.qml (un shader en la tarjeta de
            video) DEBAJO de todo. No repinta la ventana de widgets (lo de encima no se vuelve a pintar): solo la tarjeta
            mezcla la imagen. Va un rato despues de abrir. Si Qt Quick o el shader fallan, queda la imagen quieta.
            TRAILER_NEBULOSA=0 la apaga."""
            # (1.9.32, la persona: «el fondo de la app es el problema»; eligio la foto desenfocada QUIETA, y luego: «la
            # página de inicio déjale el mosaico que tenía antes») la tarjeta queda SOLO para el mosaico del Inicio, sobre
            # la misma foto desenfocada (fondo_app.jpg), y se esconde en las demas paginas (ahi la foto la pinta Cielo,
            # quieta). Sin el shader de la nebulosa (TRAILER_NEBULOSA=1 lo trae); TRAILER_FOTOS_INICIO=0 apaga todo.
            if self._nebulosa is not None or os.environ.get("TRAILER_FOTOS_INICIO") == "0":
                return
            try:
                from PySide6.QtQuickWidgets import QQuickWidget
                from PySide6.QtCore import QUrl
                import barra_qml
                _tiempo("mosaico QML: empieza")
                q = QQuickWidget(barra_qml.motor_qml(), self)      # (1.9.45) el motor QML compartido
                q.setResizeMode(QQuickWidget.SizeRootObjectToView)
                q.setAttribute(Qt.WA_TransparentForMouseEvents, True)
                q.setFocusPolicy(Qt.NoFocus)
                q.setSource(QUrl.fromLocalFile(os.path.join(barra_qml.CARPETA, "Nebulosa.qml")))
                if q.status() == QQuickWidget.Error or q.rootObject() is None:
                    raise RuntimeError("; ".join(e.toString() for e in q.errors()) or "sin raiz")
                q.setGeometry(self.rect())
                q.lower()
                raiz_q = q.rootObject()
                raiz_q.setProperty("conNebulosa", os.environ.get("TRAILER_NEBULOSA") == "1")
                fondo = os.path.join(rutas.RECURSOS, "fondo_app.jpg")
                if os.path.isfile(fondo):
                    raiz_q.setProperty("fondo", QUrl.fromLocalFile(fondo).toString())
                self._nebulosa = q
                self.TITILAN = 0                    # las estrellas ya titilan en el shader
                self._cuadros_nebulosa = None
                _tiempo("mosaico QML: creado")
                self._poner_fotos(raiz_q)
                _tiempo("mosaico QML: fotos puestas")
                # (1.9.33, la persona: «el inicio siempre inicia de negro y luego se pone el collage») la tarjeta se
                # muestra cuando sus columnas YA cargaron (fotosListas); hasta entonces la ventana pinta la foto del
                # mosaico (_foto_mosaico), asi que nunca se ve negro
                q.setVisible(os.environ.get("TRAILER_NEBULOSA") == "1")
                raiz_q.fotosListasChanged.connect(self._mosaico_cargado)
                self.update()
            except Exception as ex:
                registro.info("La nebulosa no cargó (queda el cielo quieto): %s" % ex)
                self._nebulosa = False

        _en_inicio = True

        def _poner_fotos(self, raiz_qml):
            """(1.9.29, la persona eligio la propuesta 5 del Inicio: «fondo animado y fotos de boda de internet bonitas…
            bodas y xv») El mosaico de fotos del Inicio (qml/Nebulosa.qml): recursos/inicio_fotos (Unsplash, licencia
            libre; CREDITOS.txt), en otro orden cada vez que se abre. TRAILER_FOTOS_INICIO=0 lo apaga."""
            if os.environ.get("TRAILER_FOTOS_INICIO") == "0":
                return
            try:
                from PySide6.QtCore import QUrl
                # (1.9.32, la persona: «va trabado y al arrancar no carga rápido») 8 columnas ya armadas
                # (herramientas/hacer_mosaico.py) en otro orden cada vez, y un rato DESPUES de abrir: el Inicio sale
                # primero y el mosaico entra fundiendose cuando la ventana ya esta quieta
                carpeta = os.path.join(rutas.RECURSOS, "inicio_mosaico")
                # (1.9.33) SIEMPRE en el mismo orden: asi el mosaico vivo es igual a la foto que se pinta al abrir
                fotos = [QUrl.fromLocalFile(os.path.join(carpeta, f)).toString()
                         for f in sorted(os.listdir(carpeta)) if f.lower().endswith(".jpg")]
                vineta = os.path.join(rutas.RECURSOS, "inicio_vineta.png")
                raiz_qml.setProperty("vineta", QUrl.fromLocalFile(vineta).toString() if os.path.isfile(vineta) else "")
                raiz_qml.setProperty("fotos", fotos)
                paginas = getattr(self.window(), "paginas", None)
                if paginas is not None:
                    self._en_inicio = paginas.currentIndex() == 0
                raiz_qml.setProperty("enInicio", self._en_inicio)
            except Exception as ex:
                registro.info("Fotos del Inicio: %s" % ex)

        _listo_mosaico = False

        def _mosaico_cargado(self):
            """(1.9.33) Las columnas del mosaico ya cargaron: la tarjeta se muestra (encima de la misma foto que ya
            pintaba la ventana) y se guarda su foto para el proximo arranque (rutas.CACHE/inicio_mosaico_vista.jpg)."""
            q = self._nebulosa
            if not q or self._listo_mosaico:
                return
            self._listo_mosaico = True
            if self._en_inicio:
                QTimer.singleShot(60, q.show)
            if not os.path.isfile(self._ruta_foto_mosaico(propia=True)):
                QTimer.singleShot(900, self._guardar_foto_mosaico)

        def _ruta_foto_mosaico(self, propia=False):
            propia_r = os.path.join(rutas.DATOS, "cache", "inicio_mosaico_vista.jpg")
            if propia or os.path.isfile(propia_r):
                return propia_r
            return os.path.join(rutas.RECURSOS, "inicio_mosaico_vista.jpg")    # la de fabrica (primer arranque)

        def _guardar_foto_mosaico(self):
            q = self._nebulosa
            if not q or not q.isVisible():
                return
            try:
                img = q.grabFramebuffer()
            except Exception:
                return
            destino = self._ruta_foto_mosaico(propia=True)
            import threading

            def guardar():
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                img.save(destino, "JPG", 86)
            threading.Thread(target=guardar, name="foto del mosaico", daemon=True).start()

        def trabajando(self, si):
            """(1.9.33, la persona: «que tenga el mismo fondo que en la página de Inicio») trabajando, el mosaico se ve
            detras de la pantalla de trabajo pero QUIETO (sin reloj): una sola pintada, nada que trabe."""
            self._trabajando = bool(si)
            self._ritmo_nebulosa(self.isVisible() and not self.window().isMinimized())

        def mosaico(self, en_inicio):
            """El mosaico de fotos se ve (fundido) solo en el Inicio. (1.9.32) Fuera del Inicio la tarjeta se ESCONDE (no
            pinta ni gasta: la foto de fondo la pinta Cielo, quieta)."""
            self._en_inicio = bool(en_inicio)
            self.update()                       # (1.9.33) la foto del mosaico (Inicio) o el fondo negro (las demas)
            if self._nebulosa:
                try:
                    if os.environ.get("TRAILER_NEBULOSA") != "1":
                        # (23-dic, mejora 2830, VISTO: las fotos desaparecían en un cuadro) al salir se apagan (170-260 ms,
                        # Nebulosa.qml) sobre el fondo de siempre y la tarjeta se esconde después
                        if self._en_inicio or not self._nebulosa.isVisible() or piezas.quieto() or not _mejora(2830):
                            self._nebulosa.setVisible(self._en_inicio and self._listo_mosaico)
                        else:
                            QTimer.singleShot(260 if _mejora(2931) else 340, self._esconder_mosaico)
                    self._nebulosa.rootObject().setProperty("enInicio", self._en_inicio)
                except Exception:
                    pass
                # (15-dic, mejora 1191) el ritmo ya (el reloj del cielo ahora salta cada 250 ms)
                self._ritmo_nebulosa(self.isVisible() and not self.window().isMinimized())

        def _esconder_mosaico(self, veces=6):
            """(24-dic, MEDIDO: al ir a Ajustes se escondía a hora fija, con un tercio de su luz todavía, y las fotos se cortaban)
            cuando ya se apagó del todo."""
            if self._en_inicio or not self._nebulosa:
                return
            try:
                luz = float(self._nebulosa.rootObject().property("luz") or 0.0)
            except Exception:
                luz = 0.0
            if luz > 0.02 and veces > 0:
                QTimer.singleShot(50, lambda: self._esconder_mosaico(veces - 1))
                return
            self._nebulosa.hide()

        def _ritmo_nebulosa(self, ver):
            """30 cuadros con la ventana en uso, 10 sin foco (ahi suele estar DaVinci usando la tarjeta), 0 minimizada."""
            if not self._nebulosa:
                return
            # (1.9.12) «en uso» = con el foco y el raton movido hace poco (piezas.en_uso); quieta un rato, tambien a 10
            c = 0 if not ver else (30 if piezas.en_uso(self) else 10)
            if not self._en_inicio and os.environ.get("TRAILER_NEBULOSA") != "1":
                c = 0                           # (1.9.32) fuera del Inicio la tarjeta esta escondida: su reloj, quieto
            if getattr(self, "_trabajando", False) or getattr(self, "tapado", False):     # (25-dic) tapado: el estilo Isla va encima
                c = 0                           # (1.9.33) trabajando: el mosaico se ve, pero QUIETO (no repinta)
            liviano = False
            try:                                # (30-nov) PC humilde (modo liviano): el cielo a la mitad
                import rendimiento
                if rendimiento.liviano_ya():
                    liviano = True
                    c = min(c, rendimiento.CIELO_FPS_LIVIANO if c > 10 else 5)
            except Exception:
                pass
            quietas = liviano or getattr(self, "_trabajando", False)
            if quietas != getattr(self, "_fotos_quietas", None):     # (1.9.29) y el mosaico de fotos, quieto
                self._fotos_quietas = quietas
                try:
                    self._nebulosa.rootObject().setProperty("fotosQuietas", quietas)
                except Exception:
                    pass
            try:                                # (1.7.8) «menos movimiento» de Windows: el cielo quieto
                import barra_qml
                if barra_qml.movimiento_reducido():
                    c = 0
            except Exception:
                pass
            if c != getattr(self, "_cuadros_nebulosa", None):
                self._cuadros_nebulosa = c
                try:
                    self._nebulosa.rootObject().setProperty("cuadros", c)
                except Exception:
                    pass

        def _tic(self):
            self.t += self._reloj.interval() / 1000.0
            ver = self.isVisible() and not self.window().isMinimized()      # minimizada no se pinta nada
            self._ritmo_nebulosa(ver)
            if self._nebulosa:                  # la nebulosa lo hace todo en la tarjeta: aqui no se repinta nada
                return
            if not self.VIDEO:
                if ver and self.window().isActiveWindow():
                    from PySide6.QtGui import QRegion
                    from PySide6.QtCore import QRect
                    w, h, zona = self.width(), self.height(), QRegion()
                    for x, y, _r, _f, _v in self.estrellas[:self.TITILAN]:
                        zona += QRect(int(x * w) - 4, int(y * h) - 4, 8, 8)
                    self.update(zona)
                return
            if self._peli is not None:
                self._peli.pausar(not ver)
                self._peli.lento(not self.window().isActiveWindow())
            # con la ventana en uso, el fundido (30 por segundo); sin foco, solo al llegar cada cuadro (poca CPU:
            # repintar toda la ventana cuesta ~9 ms y ahi suele estar DaVinci trabajando)
            if ver and (self._cuadro is None or self.window().isActiveWindow()):
                self.update()

        def showEvent(self, e):
            super().showEvent(e)
            if self.VIDEO and self._peli is None:          # un rato despues de abrir (regla de arranque)
                QTimer.singleShot(1500, self._video)

        def _video(self):
            """(1.6.0) El cielo de Higgsfield en movimiento (nebulosas que fluyen), a 1/3 de su velocidad (8 cuadros
            por segundo: calma y poca CPU) y del tamaño de la ventana: ffmpeg lo escala en su proceso y aqui solo se
            copia cada cuadro."""
            import animacion
            ruta = animacion.ruta("cielo.mp4")
            if not ruta:
                return
            if self._peli is None:
                self._peli = animacion.Pelicula(self._al_cuadro, None, self)
            esc = self.devicePixelRatioF()
            w, h = int(self.width() * esc) // 2 * 2, int(self.height() * esc) // 2 * 2
            if self._peli.ruta and self._peli.tam == (w, h):
                return
            self._peli.reproducir(ruta, w, h, fps=8, bucle=True)

        def _al_cuadro(self, img, datos):
            ahora = time.monotonic()
            if self._cuadro is not None and self._cuadro[0].size() == img.size():
                self._antes = self._cuadro
                if 0.03 < ahora - self._t_cuadro < 1.0:             # el ritmo real con que llegan (lento sin foco)
                    self._periodo = 0.7 * self._periodo + 0.3 * (ahora - self._t_cuadro)
            else:
                self._antes = None
            self._cuadro = (img, datos)
            self._t_cuadro = ahora
            if not self.window().isActiveWindow():
                self._antes = None              # sin foco: sin fundido, una pintada por cuadro
                self.update()

        def pausar(self, si):                   # bajo la escena de Inicio no hace falta animarlo
            # (antes buscaba «el primer QTimer» y era el del cambio de tamaño: el reloj del cielo no se tocaba)
            self._reloj.stop() if si else self._reloj.start(self._paso_ms())

        def resizeEvent(self, e):
            super().resizeEvent(e)
            if self._nebulosa:
                self._nebulosa.setGeometry(self.rect())
            agarre = getattr(self.window(), "agarre", None)        # (1.7.9) siempre en la esquina de abajo
            if agarre is not None:
                agarre.move(self.width() - agarre.width(), self.height() - agarre.height())
                agarre.raise_()
            if getattr(self, "al_cambiar", None):
                self.al_cambiar()
            if self._peli is not None:
                self._t_tam.start()

        _mosaico_pm = None
        _en_horizontal = False
        _portada_ruta = ""
        _portada_pm = None

        def horizontal(self, si):
            """(1.9.34, la persona eligio el «Cartel de cine centrado»: «que abarque también hasta arriba») en la pagina
            Horizontal la ventana entera lleva de fondo la portada de la plantilla que se mira (poner_portada)."""
            if bool(si) != self._en_horizontal:
                self._en_horizontal = bool(si)
                self.update()

        def poner_portada(self, ruta):
            ruta = ruta if ruta and os.path.isfile(ruta) else ""
            if ruta != self._portada_ruta:
                self._portada_ruta, self._portada_pm = ruta, None
                if self._en_horizontal:
                    self.update()

        def _foto_portada(self, w, h, escala):
            """La portada a toda la ventana, oscurecida para leer encima (mas arriba, por las pestañas, y abajo se funde
            con el negro). Una vez por tamaño y portada."""
            if not self._portada_ruta:
                return None
            if self._portada_pm is not None and self._portada_pm[:3] == (w, h, escala):
                return self._portada_pm[3]
            from PySide6.QtGui import QImage
            img = QImage(self._portada_ruta)
            if img.isNull():
                return None
            pm = QPixmap(max(1, int(w * escala)), max(1, int(h * escala)))
            pm.setDevicePixelRatio(escala)
            p = QPainter(pm)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            esc = max(w / img.width(), h / img.height())
            tw, th = img.width() * esc, img.height() * esc
            p.drawImage(QRectF((w - tw) / 2, (h - th) / 2, tw, th), img)
            p.fillRect(QRectF(0, 0, w, h), QColor(6, 7, 8, 128))
            g = QLinearGradient(0, 0, 0, h)
            g.setColorAt(0.0, QColor(6, 7, 8, 150))
            g.setColorAt(0.16, QColor(6, 7, 8, 40))
            g.setColorAt(0.55, QColor(6, 7, 8, 30))
            g.setColorAt(0.82, QColor(6, 7, 8, 170))
            g.setColorAt(1.0, QColor(6, 7, 8, 245))
            p.fillRect(QRectF(0, 0, w, h), g)
            r = QRadialGradient(QPointF(w / 2.0, h * 0.42), max(w, h) * 0.62)
            r.setColorAt(0.0, QColor(0, 0, 0, 0))
            r.setColorAt(1.0, QColor(0, 0, 0, 150))
            p.fillRect(QRectF(0, 0, w, h), r)
            p.end()
            self._portada_pm = (w, h, escala, pm)
            return pm

        def _foto_mosaico(self, w, h, escala):
            """(1.9.33) La foto del mosaico del Inicio (la ultima que se vio; la primera vez, la de fabrica), a toda la
            ventana; None si no hay. Se escala una vez por tamaño."""
            if self._mosaico_pm is not None and self._mosaico_pm[:3] == (w, h, escala):
                return self._mosaico_pm[3]
            if getattr(self, "_img_mosaico", None) is None:
                self._img_mosaico = _imagen_fondo(self._ruta_foto_mosaico())     # (mejora 1008) ya leída en su hilo
            img = self._img_mosaico
            if img.isNull():
                return None
            pm = QPixmap(max(1, int(w * escala)), max(1, int(h * escala)))
            pm.setDevicePixelRatio(escala)
            p = QPainter(pm)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            esc = max(w / img.width() * img.devicePixelRatio(), h / img.height() * img.devicePixelRatio())
            tw, th = img.width() / img.devicePixelRatio() * esc, img.height() / img.devicePixelRatio() * esc
            p.drawImage(QRectF((w - tw) / 2, (h - th) / 2, tw, th), img)
            p.end()
            self._mosaico_pm = (w, h, escala, pm)
            return pm

        def _pintar_fondo(self, w, h, escala):
            """Lo que no cambia (dos degradados a toda la ventana y las constelaciones), pintado una sola vez por
            tamano: rellenar esos degradados en cada latido costaba varios ms y arrastraba a todo lo de encima."""
            pm = QPixmap(max(1, int(w * escala)), max(1, int(h * escala)))
            pm.setDevicePixelRatio(escala)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            todo = QRectF(0, 0, w, h)
            # (1.6.0) el cielo de la maqueta: la imagen de Higgsfield (estrellas y nebulosas verdes), sin constelaciones
            img = getattr(self, "_img_cielo", None)
            if img is None:
                # (1.9.32, la persona eligio entre 10 fondos el «negro con luz suave al centro»: recursos/fondo_app.jpg,
                # negro difuminado con un gris carbon muy leve en el medio, QUIETO; sin el, el cielo de antes)
                # (15-dic, mejora 1008) leída en el hilo «fondos» mientras se armaba la ventana (_rutas_fondos)
                self._img_cielo = img = _imagen_fondo(_rutas_fondos()[0])
            if not img.isNull():
                esc = max(w / img.width(), h / img.height())
                tw, th = img.width() * esc, img.height() * esc
                p.drawImage(QRectF((w - tw) / 2, (h - th) / 2, tw, th), img)
            else:
                g = QRadialGradient(QPointF(w * 0.5, h * 0.45), max(w, h) * 0.75)
                g.setColorAt(0.0, QColor("#12303A"))
                g.setColorAt(0.45, QColor("#0B1C26"))
                g.setColorAt(1.0, QColor("#050C13"))
                p.fillRect(todo, g)
            p.end()
            return pm

        def paintEvent(self, _):
            w, h, escala = self.width(), self.height(), self.devicePixelRatioF()
            p = QPainter(self)
            if self._cuadro is not None:        # el cuadro del video (si aun es de otro tamaño, estirado)
                img = self._cuadro[0]
                justo = abs(img.width() - w * escala) < 3 and abs(img.height() - h * escala) < 3
                donde = QRectF(0, 0, img.width() / escala, img.height() / escala) if justo else QRectF(0, 0, w, h)
                u = min(1.0, (time.monotonic() - self._t_cuadro) / max(0.04, self._periodo))
                if self._antes is not None and u < 1.0:             # fundido del cuadro anterior al nuevo
                    p.drawImage(donde, self._antes[0])
                    p.setOpacity(u)
                    p.drawImage(donde, img)
                    p.setOpacity(1.0)
                else:
                    p.drawImage(donde, img)
            elif self._en_horizontal and self._foto_portada(w, h, escala) is not None:
                p.drawPixmap(0, 0, self._foto_portada(w, h, escala))     # (1.9.34) Horizontal: su portada hasta arriba
            elif self._en_inicio and self._foto_mosaico(w, h, escala) is not None:
                p.drawPixmap(0, 0, self._foto_mosaico(w, h, escala))     # (1.9.33) al abrir: ya el collage, no negro
            else:
                # (15-dic, mejora 1008) el fondo se escala solo cuando se pinta: al abrir (Inicio) se ve la foto del
                # mosaico y escalar este también costaba en la primera pintada
                if self._fondo is None or self._fondo[:3] != (w, h, escala):
                    self._fondo = (w, h, escala, self._pintar_fondo(w, h, escala))
                p.drawPixmap(0, 0, self._fondo[3])
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            for x, y, r, fase, vel in self.estrellas[:70 if self.VIDEO else self.TITILAN]:    # unas pocas titilan
                a = 30 + 170 * (0.5 + 0.5 * math.sin(self.t * vel + fase))
                p.setBrush(QColor(220, 240, 245, int(a)))
                p.drawEllipse(QPointF(int(x * w), int(y * h)), r * 0.9, r * 0.9)

    def icono_app():
        """El icono del programa (icono_app.py) en varios tamanos: la barra de tareas elige el que le toca."""
        hecho = os.path.join(rutas.RECURSOS, "icono.ico")       # lo deja hacer_portada.py; dibujarlo aqui costaba 0,12 s
        if os.path.exists(hecho):
            ico = QIcon(hecho)
            if not ico.isNull():
                return ico
        import icono_app as ic
        ico = QIcon()
        for t in (16, 24, 32, 48, 64, 128, 256):
            ico.addPixmap(QPixmap.fromImage(ic.dibujar(t)))
        return ico

    def repulir(w, **props):
        for k, v in props.items():
            w.setProperty(k, v)
        w.style().unpolish(w)
        w.style().polish(w)

    # ------------------------------------------------------------------ ventana
    class BordeVentana(QWidget):
        """(1.8.9) Una tira invisible en un borde o esquina de la ventana sin marco. El cursor de estirar lo pone Qt solo
        (sin Python a cada movimiento del raton) y al apretar el sistema cambia el tamaño (startSystemResize)."""
        CURSORES = {Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor, Qt.TopEdge: Qt.SizeVerCursor,
                    Qt.BottomEdge: Qt.SizeVerCursor, Qt.LeftEdge | Qt.TopEdge: Qt.SizeFDiagCursor,
                    Qt.RightEdge | Qt.BottomEdge: Qt.SizeFDiagCursor, Qt.RightEdge | Qt.TopEdge: Qt.SizeBDiagCursor,
                    Qt.LeftEdge | Qt.BottomEdge: Qt.SizeBDiagCursor}

        def __init__(self, ventana, bordes):
            super().__init__(ventana)
            self.bordes = bordes
            self.setCursor(self.CURSORES[bordes])
            self.setAttribute(Qt.WA_NoSystemBackground, True)
            self.setStyleSheet("background: transparent; border: none;")
            # (15-dic, mejora 1177) la esquina de abajo a la derecha se deja ver: con el ratón encima, tres rayitas de
            # agarre se funden (120 ms) y se van al salir; quieta no pinta nada (como antes)
            self._agarre = bordes == (Qt.RightEdge | Qt.BottomEdge) and _mejora(1177)
            self._alfa = 0.0
            if self._agarre:
                self._anim = QVariantAnimation(self, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
                self._anim.valueChanged.connect(self._poner_alfa)

        def _poner_alfa(self, v):
            self._alfa = float(v)
            self.update()

        def _fundir(self, hasta, ms):
            if not self._agarre:
                return
            self._anim.stop()
            if piezas.quieto():
                self._poner_alfa(hasta)
                return
            self._anim.setDuration(ms)
            self._anim.setStartValue(self._alfa)
            self._anim.setEndValue(float(hasta))
            self._anim.start()

        def enterEvent(self, e):
            self._fundir(1.0, 120)
            super().enterEvent(e)

        def leaveEvent(self, e):
            self._fundir(0.0, 220)
            super().leaveEvent(e)

        def colocar(self, grueso, maximizada):
            v = self.parentWidget()
            w, h, b = v.width(), v.height(), self.bordes
            esquina = grueso * 2
            x = 0 if b & Qt.LeftEdge else (w - grueso if b == Qt.RightEdge else w - esquina if b & Qt.RightEdge
                                           else esquina)
            y = 0 if b & Qt.TopEdge else (h - grueso if b == Qt.BottomEdge else h - esquina if b & Qt.BottomEdge
                                          else esquina)
            ancho = grueso if b in (Qt.LeftEdge, Qt.RightEdge) else (w - 2 * esquina if b in (Qt.TopEdge, Qt.BottomEdge)
                                                                     else esquina)
            alto = grueso if b in (Qt.TopEdge, Qt.BottomEdge) else (h - 2 * esquina if b in (Qt.LeftEdge, Qt.RightEdge)
                                                                    else esquina)
            if b in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge,
                     Qt.RightEdge | Qt.BottomEdge):
                ancho = alto = esquina
            self.setGeometry(x, y, max(1, ancho), max(1, alto))
            self.setVisible(not maximizada)
            self.raise_()

        def paintEvent(self, e):
            if not self._agarre or self._alfa <= 0.01:
                return
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            w, h = float(self.width()), float(self.height())
            p.setPen(QPen(QColor(255, 255, 255, int(150 * self._alfa)), 1.4, Qt.SolidLine, Qt.RoundCap))
            for k in (0.30, 0.55, 0.80):                 # tres rayitas en diagonal, de la esquina hacia dentro
                d = w * k
                p.drawLine(QPointF(w - 2.5, h - 2.5 - d), QPointF(w - 2.5 - d, h - 2.5))

        def mousePressEvent(self, e):
            h = self.window().windowHandle()
            if e.button() == Qt.LeftButton and h is not None and not self.window().isMaximized():
                h.startSystemResize(self.bordes)
                e.accept()
                return
            super().mousePressEvent(e)

    class Ventana(QWidget):
        def __init__(self):
            super().__init__()
            os.environ["TRAILER_PAGINA"] = "1"   # (22-dic, 2610-2617) el análisis manda también lo medido (datos_analisis)
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
            self.setWindowTitle(TITULO_APP)
            self.setWindowIcon(icono_app())
            _tiempo("  icono")
            self.setAcceptDrops(True)
            self._tam_inicial()
            self.trabajo = self.copia = self.cheq = None
            self.isla = self._telon = None       # (25-dic) el otro estilo de la ventana (isla.py): se elige en Ajustes
            self.flujo = None                    # soltar una carpeta: None | mirando | pregunta | copiando | datos | cuenta
            # (1.6.0, la persona: «primero pongo las carpetas y después, cuando yo decido, empieza») sala de espera:
            # soltar solo agrega la carpeta a la lista; arma al pulsar el boton. Lo soltado mientras mira otra, a la cola.
            self._cola_soltar = []
            self._falta_datos = False            # evento nuevo sin nombres: se piden al pulsar el boton
            self._ultimo_fallo = None
            self.resultado = None
            self.material = {"ok": False, "cuenta": {"foto": 0, "video": 0, "dron": 0}, "faltan": []}
            self.est = motor.leer_estado()
            self._carpetas = [c for c in (self.est.get("carpetas") or []) if isinstance(c, str)]
            # en espera: hay carpetas puestas y aun no se ha pulsado el boton (ni el evento esta ya terminado)
            self._en_espera = bool(self._carpetas) and (self.est.get("terminado") or "") != self.est.get("evento", "-")

            fondo = QVBoxLayout(self)
            fondo.setContentsMargins(0, 0, 0, 0)
            self.cielo = Cielo()
            fondo.addWidget(self.cielo)
            raiz = QVBoxLayout(self.cielo)
            raiz.setContentsMargins(22, 18, 22, 14)
            raiz.setSpacing(12)

            # --- barra superior (1.6.0: el icono, el nombre y una pastilla de estado en vez de la franja de avisos)
            barra = QHBoxLayout()
            barra.setSpacing(piezas.px(26))
            # un clic: el menu con lo que no esta en el diseño. (15-dic, mejora 1042) responde al ratón: se aclara y se hunde
            self.b_logo = (piezas.BotonLogo if _mejora(1042) else QPushButton)(objectName="logo")
            self.b_logo.setIcon(icono_app())
            self.b_logo.setIconSize(QSize(piezas.px(72), piezas.px(72)))
            self.b_logo.setCursor(Qt.PointingHandCursor)
            self.b_logo.setToolTip("Más: carpetas, DaVinci, nombres originales…")
            self.b_logo.clicked.connect(self._menu_mas)
            barra.addWidget(self.b_logo)
            marca = QLabel("CINEMA PRODUCTIONS", objectName="marca")
            # (1.9.42, la persona: «reemplaza el texto Cinema Productions por esto», su logo en blanco) el logo, nitido
            # en pantallas con escala (si no esta, el texto de siempre)
            logo = QPixmap(os.path.join(rutas.RECURSOS, "marca_cinema.png"))
            if not logo.isNull():
                dpr = max(1.0, self.devicePixelRatioF())
                alto = piezas.px(34)
                logo = logo.scaledToHeight(int(round(alto * dpr)), Qt.SmoothTransformation)
                logo.setDevicePixelRatio(dpr)
                marca.setText("")
                marca.setPixmap(logo)
                marca.setToolTip("Cinema Productions")
            barra.addWidget(marca)
            barra.addStretch(1)
            nav = QFrame(objectName="nav")
            hn = QHBoxLayout(nav)
            hn.setContentsMargins(6, 6, 6, 6)
            hn.setSpacing(2)
            self.grupo_tabs = QButtonGroup(self)
            self.tabs = {}
            # el numero de cada pestaña es el de su pagina (self.paginas); el orden a la vista va aparte
            # (1.9.28, la persona: «que sea mejor horizontal y vertical en nombre de páginas») lo que se VE dice el
            # formato: «Tráilers» es lo horizontal y «Plantillas» lo vertical (por dentro siguen con su nombre)
            a_la_vista = {"Tráilers": "Horizontal", "Plantillas": "Vertical"}
            for i, txt in enumerate(("Inicio", "Material", "Textos", "Ajustes", "Tráilers", "Plantillas")):
                b = piezas.Pestana(a_la_vista.get(txt, txt), {"Inicio": "casa", "Tráilers": "tendida", "Plantillas": "parada"}.get(txt, "mandos"))
                b.setCursor(Qt.PointingHandCursor)
                self.grupo_tabs.addButton(b, i)
                self.tabs[txt] = b
            # (19-nov, la persona: «la página de Textos elimínala» y «crea una página para plantillas y otra de
            # tráilers súper minimalista, solo de escoger el estilo; la de Material elimínala») Textos y Material sin
            # pestaña: sus piezas siguen por dentro (el armado lee los nombres; el material se suelta en la ventana)
            for txt in ("Inicio", "Tráilers", "Plantillas", "Ajustes", "Material", "Textos"):
                hn.addWidget(self.tabs[txt])
            self.tabs["Material"].hide()
            self.tabs["Textos"].hide()
            self.tabs["Inicio"].setChecked(True)
            # (1.7.9, revision de pulido) las 4 pestañas del MISMO ancho: separacion pareja y la gota no cambia de
            # tamaño al viajar
            self._igualar_tabs()
            QTimer.singleShot(0, self._igualar_tabs)          # ya con el estilo puesto
            # (1.7.8) la gota de vidrio verde de la pestaña activa: se desliza de una pestaña a otra
            self.gota_tabs = piezas.GotaPestanas(nav, self.grupo_tabs)
            self._atajos()                           # (8-dic, mejora 55)
            QTimer.singleShot(6000, self._leer_menu_fondo)       # (15-dic, mejora 1126) el menú del logo, ya leído
            import i18n                              # (8-dic, mejora 68) pestañas, barra y botones ya creados
            QTimer.singleShot(0, lambda: i18n.traducir_widgets(self))
            QTimer.singleShot(1500, lambda: i18n.traducir_widgets(self))
            self.punto = QLabel("●")
            self.punto.setStyleSheet("color:%s; font-size:16px; padding: 0 10px;" % TENUE)
            self.punto.setToolTip("DaVinci Resolve")
            hn.addWidget(self.punto)
            self.punto.hide()                        # (1.6.0) DaVinci va en la pastilla de estado
            barra.addWidget(nav)
            # (5-dic, la persona: «cuando esté armando ocultas el menú para que toda la página de armado se
            # complete») las pestañas se guardan: _pagina_trabajo las oculta mientras arma (su hueco se queda, para
            # que la barra de arriba no salte) y vuelven con el Inicio
            self.nav = nav
            _sp = nav.sizePolicy()
            _sp.setRetainSizeWhenHidden(True)
            nav.setSizePolicy(_sp)
            barra.addStretch(1)
            # la pastilla de estado: «Todo listo» / «Trabajando» / avisos; un clic muestra lo que va haciendo
            self.b_log = QPushButton("Revisando…", objectName="estado", checkable=True)
            self.b_log.setCursor(Qt.PointingHandCursor)
            self.b_log.setIconSize(QSize(piezas.px(24), piezas.px(24)))
            self.b_log.setIcon(piezas.qicono("punto", TENUE, piezas.px(24)))
            self.b_log.setToolTip("Ver lo que va haciendo")
            barra.addWidget(self.b_log)
            self.b_log.hide()                          # (1.9.33) la pastilla de estado ya no se ve (_estado)
            barra.addSpacing(6)
            ctrls = QFrame(objectName="ventanita")
            hc = QHBoxLayout(ctrls)
            hc.setContentsMargins(6, 4, 6, 4)
            # (23-nov, la persona: «un icono de registro a la par del icono minimizar que cuando le dé clic pueda ver el
            # registro de errores») punto rojo = un error nuevo desde la ultima vez que se miro (_revisar_registro)
            self.b_registro = piezas.BotonIcono("registro", "Registro de errores")
            self.b_registro.clicked.connect(self._ver_registro)
            hc.addWidget(self.b_registro)
            for tipo, ayuda, acc in (("min", "Minimizar", self.showMinimized), ("max", "Maximizar", self._maximizar),
                                     ("x", "Cerrar", self.close)):         # (1.6.0) dibujados y sin caja (maqueta)
                b = piezas.BotonIcono(tipo, ayuda, rojo=tipo == "x")
                b.clicked.connect(acc)
                hc.addWidget(b)
            barra.addWidget(ctrls)
            self.aro_prueba = piezas.AroPrueba(self, ctrls)      # (24-dic) lo que queda de la prueba gratis
            self.aro_prueba.clic.connect(lambda: self._pedir_licencia())
            raiz.addLayout(barra)
            _tiempo("  barra")

            # --- aviso
            self.aviso = QFrame(objectName="aviso")
            ha = QHBoxLayout(self.aviso)
            ha.setContentsMargins(12, 8, 14, 8)
            self.aviso_i = QLabel("i", objectName="aviso_i")
            self.aviso_i.setFixedSize(20, 20)
            self.aviso_i.setAlignment(Qt.AlignCenter)
            self.aviso_t = QLabel("Revisando…", objectName="aviso_t")
            self.aviso.mousePressEvent = lambda e: self._aviso_entero()
            self.aviso_h = QLabel("", objectName="hora")         # (24-dic) sin la hora: menos que leer
            self.aviso_h.hide()
            ha.addWidget(self.aviso_i)
            ha.addWidget(self.aviso_t, 1)
            self.b_actualizar = QPushButton("Instalar ahora", objectName="boton")      # aparece con una version nueva lista
            self.b_actualizar.setCursor(Qt.PointingHandCursor)
            self.b_actualizar.clicked.connect(self._instalar_ahora)
            self.b_actualizar.hide()
            ha.addWidget(self.b_actualizar)
            # (8-dic, mejora 59) el aviso que se puede arreglar trae su botón («Ver el detalle», «Liberar espacio»)
            self.b_arreglo = QPushButton("", objectName="boton")
            self.b_arreglo.setCursor(Qt.PointingHandCursor)
            self.b_arreglo.clicked.connect(lambda: (self.aviso.hide(), (getattr(self, "_arreglo", None) or (lambda: None))()))
            self.b_arreglo.hide()
            ha.addWidget(self.b_arreglo)
            ha.addWidget(self.aviso_h)
            raiz.addWidget(self.aviso)
            self.aviso.hide()                        # (1.6.0) solo aparece un rato con cada aviso (ver _avisar)
            self.actualizacion = None            # {"version", "ruta"} cuando ya se bajo una version nueva
            self._instalando = False

            # --- paginas + registro
            medio = self._medio = QHBoxLayout()
            self.paginas = QStackedWidget()
            medio.addWidget(self.paginas, 1)
            self.registro = QPlainTextEdit(readOnly=True)
            self.registro.setFixedWidth(400)
            self.registro.hide()
            medio.addWidget(self.registro)
            raiz.addLayout(medio, 1)
            self.paginas.addWidget(self._pagina_inicio())
            _tiempo("  pagina Inicio")
            for pag in (self._pagina_material(), self._pagina_textos(), self._pagina_ajustes(),
                        self._pagina_trailers(), self._pagina_plantillas()):
                sa = QScrollArea()                       # en una pantalla chica se desplazan en vez de agrandar la ventana
                sa.setWidgetResizable(True)
                sa.setFrameShape(QFrame.NoFrame)
                sa.setStyleSheet("QScrollArea { background: transparent; border: none; }")
                sa.viewport().setAutoFillBackground(False)
                sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                sa.setWidget(pag)
                pag.setAutoFillBackground(False)        # setWidget lo enciende: el cielo debe verse detras
                self.paginas.addWidget(sa)
            self.grupo_tabs.idClicked.connect(self._cambiar_pagina)
            import animacion
            # (1.6.0) la pagina de antes se desvanece (24-dic: pintado sobre toda la ventana, con el menú por delante)
            self.fundido = animacion.Fundido(self.paginas, self.cielo, (self.nav,))
            self.llegada = animacion.Llegada(self)              # (24-dic, mejora 2930) y las piezas del Inicio llegan
            _tiempo("  demas paginas")
            import escena_go                         # la escena de Inicio de CineCaptions (esfera de particulas)
            self.escena = escena_go.EscenaGo(self.cielo)
            self.escena.lower()
            self.escena.poner_pasos([])              # (1.6.0) los pasos van en self.pasos (fila de pasos del diseño)
            self.escena.proveedor = self._geo_escena
            self.escena.datos_barra = self._datos_barra
            self.escena.etiquetas_ocultas.connect(self._quitar_reserva)
            self.boton.seguir_a(self.escena)
            self.cielo.al_cambiar = self._acomodar
            self.paginas.currentChanged.connect(self._pagina)
            QTimer.singleShot(0, lambda: self._pagina(self.paginas.currentIndex()))
            # (1.9.45, la persona: «elimina eso, que ya no salga») el panel con el texto del registro ya no se abre
            # nunca: lo que pasa se ve en la pantalla de trabajo y el detalle en el icono del registro (Registro)
            self.hoja = Hoja(self.cielo)             # «suelta aqui», preguntas y cuenta atras, sobre toda la ventana
            QTimer.singleShot(0, self._brillos)
            # (23-nov) el punto rojo del registro: al rato de abrir (en un hilo) y luego cada 3 s mirando la cuenta
            self._errores_vistos = registro.errores()
            self._registro_desde = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 5))
            QTimer.singleShot(6000, self._revisar_registro)
            self._reloj_registro = QTimer(self, interval=3000)
            self._reloj_registro.timeout.connect(self._error_nuevo)
            if rutas.ES_WIN:
                self._reloj_registro.timeout.connect(self._mirar_tarjeta)      # (2634)
            self._reloj_registro.start()
            # (30-nov, un usuario: «va trabado») el latido de la ventana: si se congela, el registro dice en que estaba
            registro.latido()
            self._latido_registro = QTimer(self, interval=500)
            self._latido_registro.timeout.connect(registro.latido)
            self._latido_registro.start()
            QTimer.singleShot(8000, registro.vigilar_ventana)      # despues del arranque (que si tarda)
            QTimer.singleShot(1500, motor.estado_a_mano)           # (2633) el estado, leído fuera del hilo de la ventana
            # (30-nov) el perfil (liviano/normal) se calcula en un hilo: la ventana solo lo lee ya hecho
            QTimer.singleShot(300, lambda: __import__("threading").Thread(
                target=lambda: __import__("rendimiento").perfil(), daemon=True).start())
            _tiempo("  escena")

            # (1.7.9, revision de pulido) el agarre para cambiar el tamaño, INVISIBLE en la esquina (sus puntitos se
            # veian en todas las paginas y su fila comia ~28 px abajo); los bordes de la ventana tambien la estiran
            from PySide6.QtWidgets import QGraphicsOpacityEffect
            self.agarre = QSizeGrip(self.cielo)
            self.agarre.setFixedSize(18, 18)
            efecto = QGraphicsOpacityEffect(self.agarre)
            efecto.setOpacity(0.0)
            self.agarre.setGraphicsEffect(efecto)

            # --- vigilancia de carpetas y chequeo
            self.vigia = QFileSystemWatcher([d for d in rutas.CARPETAS.values() if os.path.isdir(d)], self)
            self.espera = QTimer(self, singleShot=True, interval=800)
            self.espera.timeout.connect(self._revisar_material_fondo)
            self.vigia.directoryChanged.connect(lambda _: self.espera.start())
            self.t_dv = QTimer(self)
            self.t_dv.timeout.connect(self._ver_davinci)
            self.t_dv.start(10000)
            # (1.8.9) los bordes para cambiar el tamaño son tiras propias (BordeVentana): antes un filtro de eventos
            # de TODA la app hacia pasar por Python cada evento de cada pieza (~2000 por segundo; MEDIDO: el popup de
            # canciones con 11 congelones en vez de 1 y re-escalar 280 ms en vez de 190)
            self._tiras = [BordeVentana(self, b) for b in BordeVentana.CURSORES]
            for e in self.findChildren(QLineEdit):                 # el menu del clic derecho, en español
                e.installEventFilter(self)
            self._sin_recorte()                                    # (al final: mide texto, y las fuentes ya cargaron)
            self._chips_editable()
            self.t_eta = QTimer(self)                # «Listo a las 17:40» sigue al reloj
            self.t_eta.timeout.connect(self._sub_material)
            self.t_eta.start(60000)
            # (1.9.0, medido) la ventana nace ya compuesta por la tarjeta de video (RHI, Direct3D 11): la primera pieza
            # QML (la barra, a los 0,7 s) la obligaba a cambiar de modo y rehacer su superficie (barra: 205-233 ms ->
            # 25 ms; dos congelones al abrir -> uno). Basta una pieza de textura escondida desde antes de mostrarla
            # (solo esta ventana: QT_WIDGETS_RHI haria lo mismo con cada menu y cada aviso suelto). TRAILER_RHI=0: como
            # antes.
            if (rutas.ES_WIN or rutas.ES_MAC) and os.environ.get("TRAILER_RHI") != "0":     # (25-dic: también en Mac, MEDIDO: rehacía la ventana ya a la vista)
                try:
                    from PySide6.QtWidgets import QRhiWidget
                    self._ancla_rhi = QRhiWidget(self)
                    self._ancla_rhi.setGeometry(0, 0, 1, 1)
                    self._ancla_rhi.hide()
                    # (22-dic, 2634) hecho su trabajo se quita: escondida, se quedaba con la tarjeta de antes y al segundo
                    # reinicio de la tarjeta Qt la leía ya borrada (el programa se cerraba solo)
                    QTimer.singleShot(6000, self._quitar_ancla)
                except Exception:
                    self._ancla_rhi = None
            _tiempo("  final")
            QTimer.singleShot(300, self._arranque)
            QTimer.singleShot(700, self._barra_a_qml)    # (1.7) con la ventana ya a la vista
            self._estilo_al_abrir()
            QTimer.singleShot(1300, self.cielo.poner_nebulosa)    # (1.7.7) el fondo vivo, despues de la barra
            QTimer.singleShot(6000, self._mudar_proxies)  # (19-nov) los proxies de antes, a Videos

        # ============================================================== paginas
        def _pagina_inicio(self):
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(0)
            # el astrolabio va en un hueco que toma el espacio libre y NO esta en el layout: asi su tamano fijo no impide
            # achicar la ventana (en una laptop de 768 px de alto no cabia); _centrar_boton lo pone en medio.
            # (1.6.0) Es la imagen del astrolabio de la maqueta (Higgsfield); trabajando, el de la ventana verde con el
            # avance real encima.
            self.hueco_boton = QWidget()
            self.hueco_boton.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.hueco_boton.setMinimumHeight(160)
            self.boton = piezas.Astrolabio(os.path.join(rutas.RECURSOS, "astrolabio_inicio.png"),
                                           os.path.join(rutas.RECURSOS, "astrolabio_trabajo.png"))
            self.boton.setParent(self.hueco_boton)
            self.boton.clicked.connect(lambda *_: self._play())
            v.addWidget(self.hueco_boton, 1)
            if _mejora(2201):
                # (15-dic, mejora 2201, VISTO en capturas: al soltar una carpeta la sala y el texto achican el hueco,
                # pero el astrolabio seguia del tamaño de antes y el borde del hueco le cortaba el aro de abajo con
                # una raya recta sobre el titulo) el Resize de hueco_boton (eventFilter) ya no llegaba:
                # desde 1.8.9 el filtro solo se pone en los QLineEdit. Ahora se pone en el hueco (en el astrolabio no:
                # pinta 24-60 veces por segundo y cada pintada pasaria por Python; tras cada poner_lado ya se centra)
                self.hueco_boton.installEventFilter(self)
            # (1.6.0) el titulo entre dos adornos dorados, como en el diseño
            fila_t = QHBoxLayout()
            fila_t.setSpacing(piezas.px(56))
            fila_t.addStretch(1)
            self.adornos = (piezas.Adorno("izq"), piezas.Adorno("der"))
            fila_t.addWidget(self.adornos[0], 0, Qt.AlignVCenter)
            self.titulo = piezas.Titulo(TITULO_INICIO, tam=100)    # blanco y «listo» en oro, como la maqueta
            fila_t.addWidget(self.titulo)
            fila_t.addWidget(self.adornos[1], 0, Qt.AlignVCenter)
            self.titulo.vecinos = self.adornos       # (24-dic, mejora 2936) se recogen y salen con el texto
            fila_t.addStretch(1)
            v.addLayout(fila_t)
            self.sub = piezas.Renglon("", objectName="sub")
            self.sub.setAlignment(Qt.AlignCenter)
            self.sub.setWordWrap(True)
            v.addWidget(self.sub)
            self.reserva = QWidget()                 # (1.6.0) ya no se usa: los pasos van en self.panel_trabajo
            self.reserva.setFixedHeight(0)
            v.addWidget(self.reserva)
            # (1.6.1) la sala de espera: las carpetas soltadas flotando y el boton «Empezar» (piezas.Sala)
            self.sala = piezas.Sala()
            self.sala.empezar.connect(lambda: self._play())
            self.sala.agregar.connect(self._agregar_carpeta)      # (1.9.32) la ficha «+»: sumar otra carpeta
            self.sala.quitar.connect(self._quitar_carpeta)        # (8-dic, mejora 64) la «×» de cada ficha
            self.sala.contado.connect(self._empezar_espera_cuenta)   # (15-dic, mejora 1035)
            self.sala.hide()
            v.addWidget(self.sala)
            # (22-dic, mejora 2617) la tira de la espera (qml/AnalisisEspera.qml): su sitio, vacío hasta que haya análisis
            self._hueco_tira, self.tira_espera = QWidget(), None
            ft = QVBoxLayout(self._hueco_tira)
            ft.setContentsMargins(piezas.px(90), piezas.px(18), piezas.px(90), 0)
            self._hueco_tira.hide()
            v.addWidget(self._hueco_tira)
            v.addSpacing(4)
            # chips de lo ya hecho: abrir videos, editar en DaVinci, renderizar lo editado, cancelar la copia
            fila_c = QHBoxLayout()
            fila_c.setSpacing(14)                   # (18-nov) iban pegados y con letra chica
            fila_c.addStretch(1)
            self.chip_videos =QPushButton("Abrir videos terminados", objectName="chip")
            self.chip_videos.setCursor(Qt.PointingHandCursor)
            self.chip_videos.clicked.connect(self._abrir_videos)
            self.chip_videos.hide()
            fila_c.addWidget(self.chip_videos)
            # la linea de cada evento queda editable en DaVinci: retocar y volver a sacar el video sin rearmar
            self.chip_editar = QPushButton("Editar en DaVinci", objectName="chip")
            self.chip_editar.setCursor(Qt.PointingHandCursor)
            self.chip_editar.setToolTip("Elige un video y DaVinci abre SOLO su proyecto, con su línea en Edición: "
                                        "retoca lo que no te guste (cortes, textos, color, música).")
            self.chip_editar.clicked.connect(self._editar_en_davinci)
            fila_c.addWidget(self.chip_editar)
            self.chip_render = QPushButton("Renderizar lo editado", objectName="chip")
            self.chip_render.setCursor(Qt.PointingHandCursor)
            self.chip_render.setToolTip("Saca de nuevo los videos con lo que cambiaste a mano en DaVinci, con el audio "
                                        "a -14 LUFS, SIN volver a armar (▶ sí arma desde cero).")
            self.chip_render.clicked.connect(self._renderizar_editado)
            fila_c.addWidget(self.chip_render)
            self.chip_editar.hide()                 # se muestran al final de __init__: aqui aun no tienen ventana y
            self.chip_render.hide()                 # mostrarlos crearia una ventanita suelta (0,15 s y un parpadeo)
            self.chip_cancelar = QPushButton("Cancelar la copia", objectName="chip")
            self.chip_cancelar.setCursor(Qt.PointingHandCursor)
            self.chip_cancelar.clicked.connect(self._cancelar_copia)
            self.chip_cancelar.hide()
            fila_c.addWidget(self.chip_cancelar)
            fila_c.addStretch(1)
            v.addLayout(fila_c)
            v.addSpacing(12)
            # (1.6.0) el panel de abajo (el «dock» del diseño): lo que hay, el evento, el formato, las duraciones y la
            # hora en que estara listo. Los dos formatos guardan sus duraciones; el selector muestra las de uno
            px = piezas.px
            self.dock = QFrame(objectName="dock")
            dv = QVBoxLayout(self.dock)
            dv.setContentsMargins(0, 0, 0, 0)
            dv.setSpacing(0)
            # (19-nov, la persona: «más minimalista, 3 botones: tráiler, plantillas y el nombre») el panel es UNA barra:
            # el nombre | Plantillas | Tráiler (verde). Lo demás (formato, duraciones, material, la hora, evento
            # nuevo) va dentro de sus popups
            f1 = QHBoxLayout()
            f1.setSpacing(0)
            self.b_nombre = piezas.Chip("", "lapiz", "#EBCB8F", nombre="barra_c", lado=46)
            self.b_nombre.setProperty("lado", "izq")
            self.b_nombre.setToolTip("Los nombres del XV o de los novios")
            self.b_nombre.clicked.connect(self._editar_nombre)
            f1.addWidget(self.b_nombre, 16)
            self.b_plantillas = piezas.Chip("   Plantillas", "claqueta", "#EEF3F4", nombre="barra_c", lado=46)
            self.b_plantillas.setProperty("centro", "1")
            self.b_plantillas.setToolTip("Cada video terminado, editable en DaVinci: abrirlo o sacarlo de nuevo")
            self.b_plantillas.clicked.connect(self._plantillas)
            f1.addWidget(self.b_plantillas, 10)
            self.b_trailer = piezas.Chip("   Tráiler", "play", "#FFFFFF", nombre="barra_trailer", lado=40)
            self.b_trailer.setToolTip("Qué videos salen y empezar a armarlos")
            self.b_trailer.clicked.connect(self._trailer)
            f1.addWidget(self.b_trailer, 10)
            # (1.7) la barra en QML entra un momento despues de abrir (_barra_a_qml): crearla cuesta ~0,5 s
            self.barra_qml = None
            self._f1_barra = f1
            # (2-dic, la persona: «sigue saliendo la interfaz vieja… unos segundos y luego vuelve a la nueva»; VISTO en
            # la grabación de la ventana: los 0,25-0,7 s primeros se veía esta barra vieja, azul verdosa) si la de QML va
            # a entrar, la de siempre no se ve (guarda su sitio: nada salta) y el panel queda sin fondo; si la de QML no
            # carga, _barra_a_qml la vuelve a mostrar
            self._barra_vieja_oculta = os.environ.get("TRAILER_QML") != "0" and os.path.isfile(
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "BarraInicio.qml"))                 if not getattr(sys, "frozen", False) else os.environ.get("TRAILER_QML") != "0"
            if self._barra_vieja_oculta:
                for b in (self.b_nombre, self.b_plantillas, self.b_trailer):
                    pol = b.sizePolicy()
                    pol.setRetainSizeWhenHidden(True)
                    b.setSizePolicy(pol)
                    b.hide()
                self.dock.setStyleSheet("QFrame#dock { background: transparent; border: none; }")
            dv.addLayout(f1)
            # las piezas de antes siguen (las llenan _pintar_evento y _sub_material) pero ya no se ven
            self.chips_mat = {}
            for tipo in ("foto", "video", "dron"):
                ch = piezas.Chip("", tipo, "#EEF3F4", self.dock, lado=50)
                ch.hide()
                self.chips_mat[tipo] = ch
            self.chip_mat = piezas.Chip("", "video", "#EEF3F4", self.dock, lado=50)
            self.chip_evento = piezas.Chip("", "lapiz", "#EEF3F4", self.dock, lado=46)
            self.chip_que = piezas.Chip("", "pelicula", "#EEF3F4", self.dock, lado=46)
            self.l_eta = QLabel("", self.dock, objectName="eta")
            self.chip_nuevo = piezas.ChipGiro("", "refrescar", "#EEF3F4", self.dock, lado=46)
            for x in (self.chip_mat, self.chip_evento, self.chip_que, self.l_eta, self.chip_nuevo):
                x.hide()
            self.caja_videos = QWidget(self.dock)    # va dentro del popup de chip_que; aqui, guardada sin verse
            self.caja_videos.hide()
            cv = QVBoxLayout(self.caja_videos)       # arriba el formato, abajo sus duraciones (en el popup no caben juntos)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.setSpacing(px(24))
            f_fmt = QHBoxLayout()
            f2 = QHBoxLayout()
            f2.setSpacing(px(18))
            cv.addLayout(f_fmt)
            cv.addLayout(f2)
            self.seg_formato = piezas.Segmentado(["Horizontal", "Vertical"], 0)
            self.seg_formato.setToolTip("Horizontal 16:9: usa los videos horizontales y también los verticales.\n"
                                        "Vertical 9:16 para celular: lo grabado en vertical y lo horizontal recortado a lo "
                                        "importante (la festejada al centro).")
            self.seg_formato.cambio.connect(self._ver_formato)
            f_fmt.addStretch(1)
            f_fmt.addWidget(self.seg_formato)
            f_fmt.addStretch(1)
            f2.addStretch(1)
            eleg_h, eleg_v = versiones_guardadas(self.est)
            self._palomita = piezas.qicono("palomita", "#FFFFFF", px(30))   # dibujada: «✓» no esta en la fuente
            self.pills, self.pills_v, self.etqs_formato, self.bs_todas = {}, {}, [], []
            for ayuda, pills, elegidas in (
                    ("16:9 · usa los videos horizontales y también los verticales", self.pills, eleg_h),
                    ("9:16 para celular · lo horizontal se recorta a lo importante", self.pills_v, eleg_v)):
                for ver in motor.VERSIONES:
                    b = QPushButton((" " if ver in elegidas else "") + VERSION_TEXTO[ver], objectName="pill", checkable=True)
                    b.setIconSize(QSize(px(30), px(30)))
                    b.setIcon(self._palomita if ver in elegidas else QIcon())
                    b.setCursor(Qt.PointingHandCursor)
                    b.setChecked(ver in elegidas)
                    b.setToolTip(ayuda)
                    b.toggled.connect(self._cambio_plantillas)
                    pills[ver] = b
                    f2.addWidget(b)
            f2.addStretch(1)
            fila_d = QHBoxLayout()
            fila_d.setContentsMargins(px(90), 0, px(90), 0)
            fila_d.addWidget(self.dock, 1)
            v.addLayout(fila_d)
            # mientras trabaja, en vez del panel: los pasos y el avance de cada version (con «Cancelar»)
            self.panel_trabajo = QWidget()
            self.panel_trabajo.setMaximumWidth(px(1760))
            pt = QVBoxLayout(self.panel_trabajo)
            pt.setContentsMargins(0, 0, 0, 0)
            pt.setSpacing(px(40))
            self.pasos = piezas.Pasos(PASOS_VISTA)
            pt.addWidget(self.pasos)
            self.versiones = piezas.Versiones()
            self.versiones.cancelar.connect(self._cancelar)
            pt.addWidget(self.versiones)
            self._pt_trabajo, self.trabajo_qml = pt, None    # (1.7) _barra_a_qml los cambia por la de QML
            fila_p = QHBoxLayout()
            fila_p.addStretch(1)
            fila_p.addWidget(self.panel_trabajo, 10)
            fila_p.addStretch(1)
            v.addLayout(fila_p)
            self._v_inicio, self._fila_p = v, fila_p       # (1-dic) trabajando, la fila crece a toda la pagina
            self.panel_trabajo.hide()
            v.addSpacing(8)
            self._ver_formato(0)
            self._pintar_evento()
            return w

        def _empezar_espera_cuenta(self):
            """(15-dic, mejora 1035) Mientras la sala cuenta lo que trae cada carpeta, «Empezar» lleva su arco y no arma
            (así no se arma una carpeta vacía y se ve por qué no responde todavía)."""
            b = getattr(self, "barra_qml", None)
            if b is not None:
                b.poner_contando(bool(_mejora(1035) and hasattr(self, "sala") and self.sala.contando()))

        def _empezar_barra(self):
            """«Empezar» de la barra: con la cuenta a medias (mejora 1035), espera."""
            if _mejora(1035) and hasattr(self, "sala") and self.sala.contando():
                return
            self._play()

        def _barra_a_qml(self):
            """(1.7, la persona: «quédate con QML / Qt Quick por partes; es más rápido») la barra del Inicio pasa a
            la de QML (barra_qml.py, la pinta la tarjeta grafica). Va despues de abrir: crearla y su primer cuadro
            cuestan ~0,5 s; hasta entonces se ven los tres botones de siempre (mismo diseño). Si Qt Quick no carga,
            se quedan esos."""
            if self.barra_qml is not None:
                return
            _tiempo("barra QML: empieza")
            try:
                import barra_qml
                if not barra_qml.disponible():
                    raise RuntimeError("Qt Quick no está")
                barra_qml.motor_qml()
                _tiempo("barra QML: motor listo")
                # (1.8.5) Plantillas elige las de la pagina Plantillas (antes abria los proyectos de DaVinci, que
                # siguen en «Editar en DaVinci» / «Renderizar lo editado»)
                self.barra_qml = barra_qml.BarraQML(self.dock, self._editar_nombre, self._plantillas_barra, self._trailer,
                                                    self._empezar_barra)
                self._refrescar_barra()
                # (5-dic, la persona: «falta el botón de empezar») la barra nace 0,7 s después de abrir: «Empezar» se
                # decidía antes (_sub_material) y quedaba apagado hasta que cambiara el material
                self.barra_qml.poner_empezar(bool(self._en_espera and self.trabajo is None
                                                  and getattr(self, "copia", None) is None and self._carpetas))
                self._empezar_espera_cuenta()
                f1 = self._f1_barra
                for b in (self.b_nombre, self.b_plantillas, self.b_trailer):
                    f1.removeWidget(b)
                    b.hide()
                f1.addWidget(self.barra_qml.widget, 1)
                self.dock.setStyleSheet("QFrame#dock { background: transparent; border: none; }")
                self._pintar_evento()
                if _mejora(1036):                    # (15-dic) el lápiz invita una vez, ya entrada la barra
                    QTimer.singleShot(900, lambda: self.paginas.currentIndex() == 0 and self.barra_qml.invitar())
                _tiempo("barra QML: puesta")
                # (15-dic, mejora 1013) siempre, no solo con TRAILER_TIEMPOS: si una versión abre más lento, se ve en el
                # registro de la persona (desde que arranca Python hasta la barra del Inicio a la vista)
                registro.info("Lista para usar en %.1f s" % (time.perf_counter() - _T_ARRANQUE))
            except Exception as ex:
                registro.info("La barra en QML no cargó (quedan los botones de siempre): %s" % ex)
                self.barra_qml = None
            if self.barra_qml is None:
                if getattr(self, "_barra_vieja_oculta", False):      # (2-dic) sin QML: vuelven los de siempre
                    for b in (self.b_nombre, self.b_plantillas, self.b_trailer):
                        b.show()
                    self.dock.setStyleSheet("")
                return
            # (1.8.9, MEDIDO) todo junto congelaba la ventana 0,4 s justo al abrir: el resto va por partes, una en cada
            # vuelta (la pantalla de trabajo, los popups y cada pagina), con la ventana atendiendo entre una y otra
            self._pasos_qml = [self._trabajo_a_qml, self._popup_a_qml, self._soltar_a_qml] + [
                (lambda i=i: self._pagina_a_qml(i)) for i in (4, 5, 3)]
            # (1.9.32, la persona: «al arrancar no carga rápido la página de inicio»; MEDIDO: cada pieza congela 150-350 ms
            # y en los 2 primeros segundos se juntaban 2 s de congelones mientras el Inicio aparecia) las demas paginas
            # se arman cuando el Inicio ya esta quieto; si se toca una pestaña antes, esa se arma al tocarla
            QTimer.singleShot(PRIMERA_QML_MS, self._siguiente_qml)
            QTimer.singleShot(PRIMERA_QML_MS // 3, lambda: barra_qml.adelanta(      # (29-dic, mejora 3297) en su orden, sin parar la ventana
                "Trabajo.qml", "Popup.qml", "Soltar.qml", *(("Isla.qml", "IslaFoco.qml") if self._isla_puesta() else ("Trailers.qml", "Plantillas.qml", "Ajustes.qml"))))
            self._raton_moviendose()                     # (mejora 1006) desde aquí se sabe si el ratón se mueve
            self._raton_espera_t0 = None
            # (1.9.33) proxies o cache de render apagados: lo que quedo de ellos se borra, con el programa ya quieto
            QTimer.singleShot(25000, lambda: self._limpiar_apagados(callado=True))
            # (1.9.33) las plantillas que saldrían, al día con los detectores de hoy, en segundo plano (otro proceso):
            # el armado ya no se queda «pensando» 40 min releyéndolas
            QTimer.singleShot(45000, self._plantillas_al_dia_fondo)

        def _siguiente_qml(self):
            if getattr(self, "_pasos_qml", None) and not (self._isla_puesta() and len(self._pasos_qml) <= 3):
                # (25-dic: con Isla puesta, las tres páginas de siempre no se ven y no se crean; isla.ocultar sigue por donde iba)
                # (2-dic, la persona: «muchos bugs o trabones la interfaz en el armado y al terminar»; VISTO en el
                # registro: la ventana trabada 9,6 s y 6,4 s armando las páginas que no se ven con el armado ya en
                # marcha) mientras arma, las páginas que faltan esperan (si se toca su pestaña, se arma al tocarla);
                # la de trabajo y los popups, no
                arma = getattr(self, "trabajo", None) is not None
                if arma and len(self._pasos_qml) <= 3:
                    QTimer.singleShot(3000, self._siguiente_qml)
                    return
                if not arma and time.time() - getattr(self, "_fin_trabajo_t", 0.0) < 8.0:
                    QTimer.singleShot(2000, self._siguiente_qml)        # recién terminado: que acabe su final
                    return
                import barra_qml
                if barra_qml.trayendo() and getattr(self, "_traen_n", 0) < 60:      # (29-dic, 3297) aún se están trayendo: 12 s como mucho
                    self._traen_n = getattr(self, "_traen_n", 0) + 1
                    QTimer.singleShot(200, self._siguiente_qml)
                    return
                if self._raton_moviendose():                     # (mejora 1006) con el ratón quieto
                    QTimer.singleShot(RATON_MIRA_MS, self._siguiente_qml)
                    return
                if getattr(self, "_raton_espera_t0", None) is not None:
                    _tiempo("pieza QML: esperó %.1f s al ratón (%s)" % (time.monotonic() - self._raton_espera_t0,
                                                                        getattr(self, "_raton_motivo", "")))
                self._raton_espera_t0 = None
                self._pasos_qml.pop(0)()
                QTimer.singleShot(PASO_QML_MS, self._siguiente_qml)
            else:
                QTimer.singleShot(1500, self._preparar_fotos)

        def _raton_moviendose(self):
            """(15-dic, mejora 1006) True si el ratón se movió sobre la ventana en el último RATON_QUIETO_S. Sin filtro de
            eventos: mira dónde está cada vez que se llama (cada RATON_MIRA_MS mientras espera). Fuera de la ventana,
            minimizada, o tras RATON_ESPERA_MAX_S esperando por la misma pieza: False (se crea)."""
            if not _mejora(1006):
                return False
            from PySide6.QtGui import QCursor
            ahora, pos = time.monotonic(), QCursor.pos()
            visto = getattr(self, "_raton_visto", None)
            if visto is None or visto[0] != pos:
                self._raton_visto = visto = (pos, ahora)
            t0 = getattr(self, "_raton_espera_t0", None)
            if not self.isVisible() or self.isMinimized():
                self._raton_motivo = "escondida"
            elif not self.frameGeometry().contains(pos):
                self._raton_motivo = "fuera"
            elif ahora - visto[1] >= RATON_QUIETO_S:
                self._raton_motivo = "quieto"
            elif t0 is not None and ahora - t0 >= RATON_ESPERA_MAX_S:
                self._raton_motivo = "tope"
            else:
                if t0 is None:
                    self._raton_espera_t0 = ahora
                return True
            return False

        def _preparar_fotos(self):
            """(1.9.0, medido) La foto de la ventana que va detras de cada popup (grab) costaba 70-176 ms la primera vez
            y ~25 ms despues de cambiar de tamaño: antes de fotografiar, Qt le da a TODAS las piezas (tambien a las de
            las paginas que no se ven: los widgets de siempre, debajo de las paginas QML) los avisos de mover y cambiar
            de tamaño que tienen pendientes. Aqui se les dan antes, en reposo, de a trozos (~6 ms por vuelta), en el
            mismo orden que Qt; asi el popup abre sin esperar. OJO: grab() de una pieza ESCONDIDA no sirve para esto:
            Qt re-acomoda la ventana entera y la pinta (la escena GO oculta armaba sus texturas: 160-220 ms)."""
            if time.perf_counter() - _T_ARRANQUE < 7.0:     # (1.9.32) no mientras el Inicio aparece: despues, en reposo
                QTimer.singleShot(1500, self._preparar_fotos)
                return
            self._trozos_foto = [w for w in self.findChildren(QWidget) if not w.isWindow()]
            QTimer.singleShot(0, self._foto_trozo)

        def _foto_trozo(self):
            from PySide6.QtGui import QMoveEvent, QResizeEvent
            trozos = getattr(self, "_trozos_foto", None)
            if not trozos or getattr(self, "popup_abierto", None) is not None or not self.isVisible() \
                    or self.isMinimized():
                self._trozos_foto = None                 # (un popup ya hizo su foto; minimizada no hace falta)
                return
            if self._raton_moviendose():                 # (mejora 1006) también con el ratón quieto: un trozo
                QTimer.singleShot(RATON_MIRA_MS, self._foto_trozo)     # pasaba de 100 ms (MEDIDO con «raton»)
                return
            self._raton_espera_t0 = None
            try:
                from PySide6.QtQuickWidgets import QQuickWidget
            except ImportError:
                QQuickWidget = type(None)
            t = time.perf_counter()
            # (15-dic, MEDIDO pieza por pieza) el tirón de «ajustes · achicar» es el PRIMER pintado de Ajustes escondida
            # (51-65 ms, una vez, ~7.5 s tras abrir; pasa igual sin achicar). Dejarla pendiente hasta el clic lo pasaba
            # al primer cuadro de la página (6-10 → 73-97 ms): se queda aquí
            while trozos and time.perf_counter() - t < 0.006:
                w = trozos[0]
                # (medido) una pagina QML escondida se vuelve a pintar entera al cambiar de tamaño (5-38 ms): va sola
                try:
                    if isinstance(w, QQuickWidget) and time.perf_counter() - t > 0.0005 \
                            and w.testAttribute(Qt.WA_PendingResizeEvent):
                        break
                except RuntimeError:
                    pass
                trozos.pop(0)
                try:
                    if w.testAttribute(Qt.WA_PendingMoveEvent):
                        w.setAttribute(Qt.WA_PendingMoveEvent, False)
                        QApplication.sendEvent(w, QMoveEvent(w.pos(), w.pos()))
                    if w.testAttribute(Qt.WA_PendingResizeEvent):
                        w.setAttribute(Qt.WA_PendingResizeEvent, False)
                        QApplication.sendEvent(w, QResizeEvent(w.size(), QSize()))
                except RuntimeError:                     # una pieza ya borrada
                    pass
            if trozos:
                QTimer.singleShot(30, self._foto_trozo)
            else:
                self._trozos_foto = None

        def _trabajo_a_qml(self):
            # (1.7, parte 2) la pantalla de trabajo: los pasos y las versiones en QML (qml/Trabajo.qml). Los adaptadores
            # tienen la misma API que piezas.Pasos / piezas.Versiones: el resto de la ventana no cambia
            import barra_qml
            if self.barra_qml is not None and self.trabajo_qml is None:
                try:
                    t = barra_qml.TrabajoQML(self.panel_trabajo, PASOS_VISTA, self._cancelar, self.pasos, self.versiones)
                    viejo = self.versiones.b_cancelar
                    t.versiones.b_cancelar.setEnabled(viejo.isEnabled())
                    t.versiones.b_cancelar.setText(viejo.text())
                    t.versiones.poner_eta(self.versiones.l_eta.text())
                    for w in (self.pasos, self.versiones):
                        self._pt_trabajo.removeWidget(w)
                        w.hide()
                        w.deleteLater()
                    self._pt_trabajo.addWidget(t.widget)
                    self.trabajo_qml, self.pasos, self.versiones = t, t.pasos, t.versiones
                    qt_kit.correr_en_hilo(self, self._cargar_escenas, None, baja=True)
                    # (2-dic) doble clic en un video terminado, «Volver al inicio» y «Abrir carpeta» del final
                    t.raiz.abrirVideo.connect(self._abrir_video_terminado)
                    t.raiz.volverClic.connect(self._volver_del_final)
                    t.raiz.abrirCarpeta.connect(self._abrir_videos)
                    # (25-dic) armado sin DaVinci: «Editar en DaVinci / Premiere» (después del clic: abre un aviso)
                    t.raiz.editarClic.connect(lambda cual: QTimer.singleShot(0, lambda c=str(cual): self._editar_clic(c)))
                    if getattr(self, "trabajo", None) is not None and _mejora(2318):
                        # (16-dic, mejora 2318) nació con el armado ya en marcha (▶ antes de que la barra QML
                        # existiera): entra a toda la ventana con el avance, los nombres y el evento que ya tenía
                        self._entrar_pagina_trabajo(getattr(self, "_prog", 0.0))
                        self._nombres_entrega(list(self.versiones.filas))
                        if getattr(self, "_t_trabajo", None):
                            t.poner_inicio(self._t_trabajo)
                        t.raiz.setProperty("editado", getattr(self, "_funcion_trabajo", None) is not None)
                except Exception as ex:
                    registro.info("La pantalla de trabajo en QML no cargó (queda la de siempre): %s" % ex)

        def _asegurar_popup_qml(self, siempre=False):
            """(15-dic, mejora 1006) Un aviso antes de que le tocara su turno al popup QML (con el ratón en marcha las
            piezas esperan): se arma ya, así no sale el popup de widgets. siempre: sin mirar la 1006 (mejora 2332)."""
            pasos = getattr(self, "_pasos_qml", None)
            if getattr(self, "popup_qml", None) is None and pasos and self._popup_a_qml in pasos and (
                    siempre or _mejora(1006)):
                pasos.remove(self._popup_a_qml)
                self._popup_a_qml()

        def _popup_qml_al_momento(self):
            """(17-dic, mejora 2332, la persona con la captura del cuadro viejo del nombre: «elimina esa interfaz y solo
            deja la nueva») Cualquier pregunta tocada antes de que el popup QML se armara (los 4 primeros segundos, o
            con el ratón en marcha) salía con el diseño de widgets: ahora el de QML se arma en ese momento.
            piezas.preguntar lo llama; devuelve el popup QML o None."""
            if _mejora(2332):
                self._asegurar_popup_qml(siempre=True)
            return getattr(self, "popup_qml", None)

        def _popup_a_qml(self):
            # (1.7, parte 3) los popups en QML (qml/Popup.qml): se crea ya, asi el primero no tarda
            import barra_qml
            if self.barra_qml is not None and getattr(self, "popup_qml", None) is None:
                try:
                    self.popup_qml = barra_qml.PopupQML(self)
                except Exception as ex:
                    self.popup_qml = None
                    registro.info("Los popups en QML no cargaron (quedan los de siempre): %s" % ex)

        def _soltar_a_qml(self):
            """(24-dic, mejora 2932) «Suelta aquí» en QML (qml/Soltar.qml): se arma en reposo, así la primera carpeta que
            pasa por encima no espera. Devuelve la pieza o None (queda la hoja de siempre)."""
            s = getattr(self, "soltar_qml", None)
            if s is not None or not _mejora(2932) or self.barra_qml is None or getattr(self, "_soltar_falla", False):
                return s
            try:
                import barra_qml
                self.soltar_qml = barra_qml.SoltarQML(self)
            except Exception as ex:
                self.soltar_qml, self._soltar_falla = None, True
                registro.info("«Suelta aquí» en QML no cargó (queda la hoja de siempre): %s" % ex)
            return self.soltar_qml

        def _pagina_a_qml(self, indice):
            # (1.7, parte 4) las paginas Tráilers, Plantillas y Ajustes en QML. Los widgets de siempre siguen (sin
            # verse) guardando el estado; la pagina QML los lee (PaginaQML.leer) y les pide (acciones)
            import barra_qml
            if self.barra_qml is None:
                return
            if getattr(self, "paginas_qml", None) is None:
                self.paginas_qml = {}
                self.paginas.currentChanged.connect(
                    lambda i: self.paginas_qml[i].entrar(self._direccion_pagina(i), self._entra_luego) if i in self.paginas_qml
                    else self._direccion_pagina(i))
            if indice in self.paginas_qml:
                return
            archivo, poner, leer, acciones, soltar = {
                4: ("Trailers.qml", self._pag_trailers, self._datos_trailers, self._acciones_trailers,
                    self._soltar_plantillas_trailer),          # (26-nov) soltar un video = plantilla de tráiler
                5: ("Plantillas.qml", self._pag_plantillas, self._datos_plantillas, self._acciones_plantillas,
                    self._soltar_plantillas),
                3: ("Ajustes.qml", None, self._datos_ajustes, self._acciones_ajustes, None)}[indice]
            try:
                if poner is not None:
                    pag, lay = poner
                    p = barra_qml.PaginaQML(archivo, pag, leer, acciones(), soltar)
                    for c in pag.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
                        if c is not p.widget:
                            c.hide()
                    lay.setContentsMargins(0, 0, 0, 0)
                    lay.insertWidget(0, p.widget, 10)
                else:
                    p = barra_qml.PaginaQML(archivo, self.aj_mas.parentWidget(), leer, acciones(), soltar)
                    for c in (self.aj_principal, self.aj_mas, self.b_mas_aj):
                        c.hide()
                    self._aj_der.insertWidget(0, p.widget)
                    p.encaja = True                    # (29-nov) Ajustes se ve entera: se encoge a lo alto si hace falta
                self.paginas_qml[indice] = p
            except Exception as ex:
                registro.info("La página %s en QML no cargó (queda la de siempre): %s" % (archivo, ex))

        # ---- (1.7) lo que muestran las paginas QML y lo que piden (las piezas de siempre, sin verse, mandan)
        def _datos_trailers(self):
            m = getattr(self, "seg_musica", None)
            return {"estilos": [b.text() for b in m.botones] if m else [], "estilo": m.actual() if m else -1,
                    "intros": [b.text() for b in self.seg_intro.botones], "intro": self.seg_intro.actual(),
                    "intros_base": getattr(self, "intros_base", 99),      # (9-dic) las de después van en «Ver más»
                    "final_nombre": self._final_nombre(),                 # (22-dic, mejora 2546) con qué cierra el tráiler
                    "speed_ramp": bool(self.est.get("speed_ramp", False)),
                    "cristiana": bool(self.est.get("musica_cristiana", False)),   # (21-dic, mejora 2393)
                    # (1.9.6) Plantilla 1 (la de siempre) o 2 (como «denis y iris»; solo si esta importada)
                    "plantilla": 2 if self.est.get("plantilla_trailer") == 2 else 1,
                    "base": self.est.get("plantilla_base", True) is not False,   # (1.9.33) la Plantilla 1/2 se puede apagar
                    "plantilla2": self._hay_plantilla_2(),
                    "solo_auto": motor.solo_plantillas_h(),      # (8-dic noche) sin las tarjetas 1 y 2 ni las de subir
                    # (30-nov) la portada de cada tarjeta y si tiene video para ver con ▶ (se buscan en un hilo)
                    "vistas": {str(k): {"portada": v[0], "video": bool(v[1])}
                               for k, v in self._vistas_plantillas().items()},
                    "propias": (propias := list(self._plantillas_trailer() or [])),
                    "largas": (largas := list(self._plantillas_trailer("largo") or [])),
                    # (2-dic) «Poner captions»: las encendidas y si la Horizontal 2 trae los suyos
                    "captions": [x.get("nombre") for x in propias + largas if motor.lleva_captions(self.est, x.get("nombre"))],
                    "p2_captions": bool((getattr(self, "_trae_cap", None) or {}).get(motor.PLANTILLA_TRAILER_2)),
                    "p2_con_captions": motor.lleva_captions(self.est, motor.PLANTILLA_TRAILER_2)}

        def _vistas_plantillas(self):
            """{1|2: (url de la portada, ruta del video)} de las tarjetas Plantilla 1 y 2. (30-nov, la persona: «tiene
            que tener la vista previa igual que Plantilla 1», eligio «tarjeta con imagen y ▶») Plantilla 2: la portada
            y el video de «denis y iris» (su carpeta de fabrica o la de DATOS). Plantilla 1: el ultimo video terminado
            con ese estilo (1, 15 o 30 min horizontal) y un cuadro suyo. Se buscan en un hilo; hasta entonces, {}."""
            if getattr(self, "_vistas_p", None) is None:
                self._vistas_p = {}
                import threading
                threading.Thread(target=self._buscar_vistas_plantillas, daemon=True, name="vistas").start()
            return self._vistas_p

        def _buscar_vistas_plantillas(self):
            import glob
            import subprocess
            from PySide6.QtCore import QUrl
            out = {}
            try:
                import plantilla_ref
                for base in (plantilla_ref.carpeta(), plantilla_ref.carpeta_fabrica()):
                    d = os.path.join(base, motor.PLANTILLA_TRAILER_2)
                    if os.path.isfile(os.path.join(d, "info.json")):
                        vid = next((os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith("referencia.")), "")
                        por = os.path.join(d, "portada.jpg")
                        ant = out.get(2)
                        out[2] = ((QUrl.fromLocalFile(por).toString() if os.path.isfile(por) else (ant or ("",))[0]),
                                  vid)
                        if vid:                          # la que tiene el video manda; si no, se sigue buscando
                            break
            except Exception as ex:
                registro.info("Vista de la Plantilla 2: %s" % ex)
            try:
                videos = [v for v in glob.glob(os.path.join(rutas.SALIDA, "EVENTO TERMINADO - *", "VIDEO TERMINADO",
                                                            "*.mov"))
                          + glob.glob(os.path.join(rutas.SALIDA, "EVENTO TERMINADO - *", "VIDEO TERMINADO", "*",
                                                   "*.mov"))     # (mejora 2506) en sus carpetas
                          if re.search(r"VIDEO FINAL (HORIZONTAL )?(1|15|30) MIN\.mov$", v, re.I)
                          or (re.search(r"[\\/](TRAILER FINAL|VIDEO LARGO) [^\\/]*\.mov$", v, re.I)  # (1.9.41)
                              and "VERTICAL" not in os.path.basename(v).upper())] if __import__("permisos").salida_vista() else []
                if videos:
                    vid = max(videos, key=os.path.getmtime)
                    jpg = os.path.join(rutas.DATOS, "vistas", "plantilla1.jpg")
                    if not os.path.isfile(jpg) or os.path.getmtime(jpg) < os.path.getmtime(vid):
                        os.makedirs(os.path.dirname(jpg), exist_ok=True)
                        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "9", "-i", vid, "-frames:v", "1", "-vf",
                                        "scale=640:-2", jpg], capture_output=True, timeout=60,
                                       creationflags=rutas.SIN_VENTANA)
                    out[1] = (QUrl.fromLocalFile(jpg).toString() + "?%d" % int(os.path.getmtime(jpg))
                              if os.path.isfile(jpg) else "", vid)
            except Exception as ex:
                registro.info("Vista de la Plantilla 1: %s" % ex)
            self._vistas_p = out

        def _ver_plantilla(self, n):
            """▶ en la tarjeta Plantilla 1 / 2: su video en un popup (vistas_ajustes.VistaVideo)."""
            v = (getattr(self, "_vistas_p", None) or {}).get(int(n))
            if not v or not v[1] or not os.path.isfile(v[1]):
                self._avisar("Esa plantilla todavía no tiene un video para ver.", "warn")
                return
            import vistas_ajustes
            vista = vistas_ajustes.VistaVideo(v[1])
            piezas.preguntar(self, "Plantilla %d" % int(n), "", ("Cerrar",), "info", 0,
                             contenido=vista)

        def _ver_plantilla_ref(self, nombre):
            """(1-dic, 1.9.29, la persona: «con doble clic reproduce la plantilla vertical o horizontal») Su video
            (referencia.*) en un popup (vistas_ajustes.VistaVideo, el mismo del ▶ de Plantilla 1 / 2). Buscarlo son
            unos info.json chicos y un listdir: en un hilo igual."""
            def buscar():
                import plantilla_ref
                for d in plantilla_ref.lista(todas=True):
                    if d.get("nombre") != nombre:
                        continue
                    base = d.get("carpeta") or ""
                    for f in sorted(os.listdir(base)) if os.path.isdir(base) else []:
                        if f.lower().startswith("referencia."):
                            return os.path.join(base, f), d
                    return None, d
                return None, None

            def listo(r, error):
                ruta, d = r if error is None and r else (None, None)
                if not ruta:
                    self._avisar("No encuentro el video de «%s»." % nombre.title(), "warn")
                    return
                import vistas_ajustes
                vertical = bool(d.get("vertical")) or int(d.get("alto") or 0) > int(d.get("ancho") or 0)
                bonito = re.sub(r"Xv", "XV", nombre.title())
                if _mejora(2833):
                    bonito = bonito.replace("Automatico", "Automático")
                # (1.9.42, la persona eligio la propuesta 5, «Cine») el video llena la tarjeta y encima va todo; con
                # «Usar esta plantilla» se marca o se quita (vertical: Vertical; de tráiler o larga: Horizontal)
                clave = {"trailer": "plantillas_trailer", "largo": "plantillas_largas"}.get(d.get("seccion"))
                if clave:
                    en_uso = nombre in (self.est.get(clave) or [])
                    usar = lambda n, c=clave: self._marcar_plantilla_trailer(n, c)
                else:
                    en_uso = nombre in set(self.plantillas.marcadas)
                    usar = self._acciones_plantillas()["marcar"]
                dur = float(d.get("dur") or 0)
                n_pl = len(d.get("planos") or [])
                ritmo = dur / n_pl if n_pl else 0
                partes = ["%d planos" % n_pl, "%d s" % int(round(dur))]
                if ritmo:
                    partes.append("ritmo %s" % ("rápido" if ritmo < 1.6 else "medio" if ritmo < 3 else "lento"))
                n_d = d.get("destellos")
                n_d = len(n_d) if isinstance(n_d, (list, tuple)) else (n_d if isinstance(n_d, int) else 0)
                if n_d:
                    partes.append("%d destello%s" % (n_d, "" if n_d == 1 else "s"))
                vista = vistas_ajustes.VistaCine(ruta, bonito, " · ".join(partes), vertical=vertical,
                                                 segundos=dur or None, en_uso=en_uso, usar=usar,
                                                 alto_max=self.height() - piezas.px(160),
                                                 ancho_max=self.width() - piezas.px(200))
                piezas.preguntar(self, bonito, "", (), "info", 0, contenido=vista, lleno=True)
            qt_kit.correr_en_hilo(self, buscar, listo, baja=True)

        def _plantillas_trailer(self, seccion="trailer"):
            """(26-nov, la persona: «en la página de Tráiler deja un apartado donde pueda subir mi plantilla y ya tú la
            armas») Las plantillas de TRÁILER que subio la persona (info «seccion» = «trailer»; la «Plantilla 2» va en
            su tarjeta de arriba), con las marcadas (estado «plantillas_trailer»: las arma motor.armar_plantillas_ref).
            Se leen una vez y otra vez al subir una (son unos info.json chicos). (30-nov, la persona: «las plantillas de
            tráilers son para armados de 1 a 3 minutos; crea otra sección de plantillas de 15 a 30 minutos») seccion
            «largo»: las de 15 a 30 min (estado «plantillas_largas»)."""
            from PySide6.QtCore import QUrl
            if getattr(self, "_propias_t", None) is None:
                try:
                    import plantilla_ref
                    todas_t = plantilla_ref.lista(todas=True)
                    self._trae_cap = {i.get("nombre"): bool(i.get("captions")) for i in todas_t}
                    self._propias_t = [i for i in todas_t
                                       if i.get("seccion") in ("trailer", "largo")
                                       and not plantilla_ref.escondida(i)     # (8-dic noche) solo las automáticas
                                       and i.get("nombre") != motor.PLANTILLA_TRAILER_2]
                except Exception as ex:
                    registro.info("Plantillas de tráiler: %s" % ex)
                    self._propias_t = []
            marcadas = set(self.est.get("plantillas_largas" if seccion == "largo" else "plantillas_trailer") or [])
            out = []
            try:                                 # (18-dic) en el orden de la ventana: Horizontal 0 (1 min), 1, 2…
                import automaticas
                orden_h = list(automaticas.ORDEN_H)
            except Exception:
                orden_h = []
            propias = sorted([x for x in self._propias_t if x.get("seccion") == seccion],
                             key=lambda x: (orden_h.index(str(x.get("nombre", "")).upper())
                                            if str(x.get("nombre", "")).upper() in orden_h else len(orden_h),
                                            str(x.get("nombre", ""))))
            for i in propias:
                portada = os.path.join(i.get("carpeta", ""), "portada.jpg")
                dur = float(i.get("dur") or 0)
                # (8-dic noche) las automáticas dicen para qué son y cómo arman, no «N planos · horizontal»; sin
                # video de ejemplo no hay «Ver ejemplo», y el video largo no lleva «Poner captions»
                auto, planos = bool(i.get("automatico")), i.get("planos") or []
                etq = motor.etiqueta_plantilla(i.get("nombre", "")) if auto else ""
                if i.get("motor") == "1min":         # (18-dic) la Horizontal 0: sin voz original (regla del 1 min)
                    det = "1 min · intro de fotos, su canción y la fiesta al final · también sale en vertical 9:16"
                elif i.get("motor"):
                    det = "%d min · el video del evento, con la voz original de los momentos importantes" % round(dur / 60.0)
                elif auto:
                    fotos = sum(1 for p in planos if p.get("foto_intro"))
                    # (23-dic, mejora 2833) la Horizontal 2 (automaticas.UNA_CANCION_H): una sola, la suya, y dura lo que
                    # ella dure (la «dur» de su plantilla es la de esa canción)
                    try:
                        una = _mejora(2833) and automaticas.una_cancion(i.get("nombre"))
                    except Exception:
                        una = False
                    det = ("%d:%02d, lo que dura su canción: una sola, de principio a fin · %d cortes a su ritmo%s" if una else
                           "%d:%02d · %d cortes al ritmo de su canción%s") % (
                        int(dur // 60), int(dur % 60), len(planos), " · intro con %d fotos" % fotos if fotos else "")
                else:
                    det = "%d:%02d · %d planos · %s" % (int(dur // 60), int(dur % 60), len(planos),
                                                        "vertical" if i.get("vertical") else "horizontal")
                if etq:
                    det = "%s · %s" % (etq, det)
                out.append({"nombre": i.get("nombre", ""), "titulo": motor.titulo_plantilla(i.get("nombre", "")),
                            # (24-dic) su ritmo, dibujado en Horizontal (TiraCortes.qml), como ya en Vertical
                            "dur": round(dur, 1), "cortes": [round(float(p.get("ini") or 0) / dur, 4) for p in planos[1:]
                                                             if dur > 0 and 0 < float(p.get("ini") or 0) < dur],
                            "detalle": det + (" · se arma" if i.get("nombre") in marcadas else ""),
                            "portada": QUrl.fromLocalFile(portada).toString() if os.path.isfile(portada) else "",
                            "marcada": i.get("nombre") in marcadas, "auto": auto, "etiqueta": etq,
                            "ejemplo": not auto, "captions_ok": not i.get("motor"),
                            "trae_captions": bool(i.get("captions"))})
            return out

        def _marcar_plantilla_trailer(self, nombre, clave="plantillas_trailer"):
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                marcadas = set(est.get(clave) or []) ^ {str(nombre)}
                est[clave] = self.est[clave] = sorted(marcadas)
                if not motor.solo_plantillas_h() and est.get("plantilla_base", True) is False and not (est.get("plantillas_trailer") or est.get("plantillas_largas")
                                                                     or est.get("plantillas_ref")):
                    est["plantilla_base"] = self.est["plantilla_base"] = True   # (1.9.33) sin ninguna: vuelve la de siempre
                motor.guardar_estado(est)
            self._ya_se_ve("Listo: «%s» %s." % (motor.titulo_plantilla(nombre), "se arma con lo demás" if nombre in marcadas
                                              else "ya no se arma"))
            self._refrescar_barra()

        def _elegir_plantilla_trailer(self):
            archivos, _ = QFileDialog.getOpenFileNames(self, "Video para convertir en plantilla de tráiler",
                                                       os.path.expanduser("~"),
                                                       "Videos (*.mov *.mp4 *.m4v *.mkv *.avi *.webm)")
            if archivos:
                self._subir_plantillas_trailer(archivos)

        def _elegir_plantilla_larga(self):
            archivos, _ = QFileDialog.getOpenFileNames(self, "Video largo (15 a 30 min) para convertir en plantilla",
                                                       os.path.expanduser("~"),
                                                       "Videos (*.mov *.mp4 *.m4v *.mkv *.avi *.webm)")
            if archivos:
                self._subir_plantillas_trailer(archivos)          # la duracion decide la seccion (plantilla_ref)

        def _soltar_plantillas_trailer(self, archivos):
            import plantillas_ui
            videos = [a for a in archivos if a.lower().endswith(plantillas_ui.VIDEO_EXT)]
            if videos:
                self._subir_plantillas_trailer(videos)
            else:
                self._avisar("Para una plantilla de tráiler suelta un video.", "warn")

        def _hacer_preparar(self, archivos, seccion, aviso):
            """Prepara las plantillas en el proceso aparte (o, si no se puede, en este hilo). Devuelve sus nombres."""
            import plantilla_ref
            import trabajo_aparte
            hecho, res = trabajo_aparte.correr_y_esperar(
                "preparar_plantilla", {"archivos": list(archivos), "seccion": seccion}, registro.info, avance=aviso)
            if hecho:
                return res
            registro.info("Preparar plantilla aparte no disponible (%s): va en un hilo." % res)
            return [plantilla_ref.preparar(a, seccion=seccion, avance=aviso, log=registro.info)["nombre"]
                    for a in archivos]

        def _preparar_plantillas(self, archivos, seccion, listo):
            """(1-dic, 1.9.28, la persona: «cuando suelto una plantilla de muestra, que tenga animación de que la está
            analizando y lista para usar en mi proyecto, ya sea vertical u horizontal») El popup QML con la forma
            «preparando» (Popup.qml): la plantilla en SU formato, con sus propios cuadros pasando bajo un escaner, sus
            cortes apareciendo y los pasos; al terminar, el sello «Lista para tu proyecto» y se cierra solo. Si el
            popup QML esta ocupado, el de widgets de siempre (_preparar_plantillas_widgets)."""
            # (18-dic, la persona, con la captura del cuadro viejo de «Tráiler»: «sale eso en vez de lo nuevo») si el
            # popup QML aún no se armó (recién abierto el programa o con el ratón en marcha), se arma ya (mejora 2332)
            qml = self._popup_qml_al_momento()
            if qml is None or qml.abierto() or not archivos:
                return self._preparar_plantillas_widgets(archivos, seccion, listo)
            import vistas_ajustes
            import plantilla_ref
            puente = vistas_ajustes.PuenteAvance()
            self._puente_plantilla = puente               # vive mientras dure
            estado = {"pasos": list(plantilla_ref.PASOS_PREPARAR), "actual": 0, "detalle": "", "fin": False,
                      "error": "", "cuadros": [], "vertical": False,
                      "nombre": os.path.splitext(os.path.basename(archivos[0]))[0]}
            abierto = {"si": True}

            def enviar():
                if abierto["si"]:
                    qml.raiz.setProperty("datos", dict(estado))

            def paso(i, texto):
                estado["actual"] = max(estado["actual"], min(int(i), len(estado["pasos"]) - 1))
                estado["detalle"] = texto or ""
                enviar()
            puente.paso.connect(paso)

            def cuadros():                                 # sus cuadros (en orden) y si es vertical, en un hilo
                import miniaturas
                from PySide6.QtCore import QUrl
                from PySide6.QtGui import QImageReader
                ruta = archivos[0]
                dur = miniaturas._duracion(ruta) or 10.0
                jpgs = [miniaturas.hacer(ruta, "video", dur * f) for f in (0.08, 0.22, 0.36, 0.5, 0.64, 0.78, 0.92)]
                jpgs = [j for j in jpgs if j]
                tam = QImageReader(jpgs[0]).size() if jpgs else None
                vertical = bool(tam is not None and tam.height() > tam.width())
                return [QUrl.fromLocalFile(j).toString() for j in jpgs], vertical

            def con_cuadros(res, error):
                if error is None and res:
                    estado["cuadros"], estado["vertical"] = res
                    enviar()
            qt_kit.correr_en_hilo(self, cuadros, con_cuadros, baja=True)

            def fin(res, error):
                estado["fin"] = True
                estado["actual"] = len(estado["pasos"]) - 1
                estado["error"] = "" if error is None else ("No se pudo: %s" % str(error)[:110])
                enviar()
                if abierto["si"]:                          # el sello se ve y el popup se cierra solo
                    QTimer.singleShot(1900 if error is None else 4500,
                                      lambda: qml.raiz.cerrar(0) if abierto["si"] else None)
                listo(res, error)
            qt_kit.correr_en_hilo(self, lambda: self._hacer_preparar(archivos, seccion,
                                                                     lambda p, t: puente.paso.emit(int(p), str(t))), fin)
            n = len(archivos)
            try:
                qml.preguntar("Preparando tu plantilla" if n == 1 else "Preparando %d plantillas" % n,
                              "",
                              ("Seguir en segundo plano",), "info", 0, None, "preparando", dict(estado))
            finally:
                abierto["si"] = False

        def _preparar_plantillas_widgets(self, archivos, seccion, listo):
            """(30-nov, la persona: «mejor análisis cuando suba una plantilla y la animación de como preparando la
            plantilla, y ya tenga listo el armado») Todo el análisis de la plantilla (cortes, la IA en cada plano,
            textos, velocidades, huellas de CLIP) al subirla, en el proceso aparte (la ventana no se traba), con sus
            pasos animados en un popup (vistas_ajustes.VistaPreparando). listo(nombres, error) como antes."""
            import vistas_ajustes
            import plantilla_ref
            vista = vistas_ajustes.VistaPreparando(plantilla_ref.PASOS_PREPARAR)
            puente = vistas_ajustes.PuenteAvance()
            puente.paso.connect(vista.poner)
            self._puente_plantilla = puente               # vive mientras dure

            def hacer():
                import trabajo_aparte
                aviso = lambda p, t: puente.paso.emit(int(p), str(t))           # noqa: E731
                hecho, res = trabajo_aparte.correr_y_esperar(
                    "preparar_plantilla", {"archivos": list(archivos), "seccion": seccion}, registro.info, avance=aviso)
                if hecho:
                    return res
                registro.info("Preparar plantilla aparte no disponible (%s): va en un hilo." % res)
                return [plantilla_ref.preparar(a, seccion=seccion, avance=aviso, log=registro.info)["nombre"]
                        for a in archivos]

            def fin(res, error):
                try:
                    vista.terminar(error is None, "" if error is None else str(error)[:120])
                except RuntimeError:
                    pass                                   # el popup ya se cerro («Seguir en segundo plano»)
                listo(res, error)
            qt_kit.correr_en_hilo(self, hacer, fin)
            n = len(archivos)
            piezas.preguntar(self, "Preparando tu plantilla" if n == 1 else "Preparando %d plantillas" % n,
                             "",
                             ("Seguir en segundo plano",), "info", 0, contenido=vista)

        def _subir_plantillas_trailer(self, archivos):
            """Convierte los videos en plantillas de tráiler (cortes, música y portada) en un hilo; salen marcadas."""

            def listo(res, error):
                if error is not None:
                    self._avisar("No se pudo convertir en plantilla: %s" % error, "warn")
                    return
                largas = []
                try:
                    import plantilla_ref
                    secc = {i.get("nombre"): i.get("seccion") for i in plantilla_ref.lista(todas=True)}
                    largas = [n for n in res if secc.get(n) == "largo"]
                    with motor._CANDADO_ESTADO:
                        est = motor.leer_estado()
                        for clave, nombres in (("plantillas_trailer", [n for n in res if n not in largas]),
                                               ("plantillas_largas", largas)):
                            if nombres:
                                est[clave] = sorted(set(est.get(clave) or []) | set(nombres))
                                self.est[clave] = est[clave]
                        motor.guardar_estado(est)
                except Exception as ex:
                    registro.info("No se marco la plantilla de tráiler nueva: %s" % ex)
                self._propias_t = None
                self._avisar("Lista%s: %s. Se arma%s con lo demás%s." % (
                    "" if len(res) == 1 else "s", ", ".join(n.title() for n in res), "" if len(res) == 1 else "n",
                    " (va en «Plantillas de 15 a 30 minutos»: dura más de 5 min)" if largas else ""))
                for p in (getattr(self, "paginas_qml", None) or {}).values():      # la tarjeta nueva, a la vista
                    try:
                        p.sincronizar()
                    except Exception:
                        pass
                self._refrescar_barra()
            self._preparar_plantillas(archivos, "trailer", listo)

        def _datos_modo_horizontal(self):
            """(1.9.33, la persona: «en horizontales ya tiene la opción de editar en automático, que selecciono el tipo,
            o editar con plantilla, que ya depende el tiempo de la plantilla seleccionada») Lo del popup de Horizontal:
            {"plantillas": [[clave, titulo, «3:34 · 640 MB», portada]], "modo": "auto"|"plantilla", "pl": [claves]}.
            Claves: «p2» (la Plantilla 2, como «Denis e Iris»), «t:<nombre>» (tus plantillas de tráiler) y «l:<nombre>»
            (las largas). El peso: el de 1 min horizontal por lo que dura."""
            from PySide6.QtCore import QUrl
            self._plantillas_trailer()                   # lee tus plantillas si aun no (unos info.json chicos)
            por_s = self._gb_video("1min") / 60.0
            dur_txt = lambda d: "%d:%02d · %s" % (int(d // 60), int(d % 60), motor.texto_peso(por_s * d))
            filas, pl = [], []
            if self._hay_plantilla_2():
                v = (self._vistas_plantillas().get(2) or (None, None))
                filas.append(["p2", "Horizontal 2 · «Denis e Iris»", dur_txt(175.0), v[0] or ""])
                if self.est.get("plantilla_trailer") == 2 or self.est.get("plantilla2_extra") is True:
                    pl.append("p2")
            try:                                 # (18-dic, como la página de Tráilers) Horizontal 0 (1 min), 1, 2…
                import automaticas
                orden_h = [str(x).upper() for x in automaticas.ORDEN_H]
            except Exception:
                orden_h = []

            def lugar(x):
                n_ = str(x.get("nombre", "")).upper()
                return (orden_h.index(n_) if n_ in orden_h else len(orden_h), str(x.get("nombre", "")))
            for pref, seccion, clave_est in (("t", "trailer", "plantillas_trailer"), ("l", "largo", "plantillas_largas")):
                marcadas = set(self.est.get(clave_est) or [])
                for i in sorted([x for x in (getattr(self, "_propias_t", None) or []) if x.get("seccion") == seccion],
                                key=lugar):
                    n = i.get("nombre", "")
                    portada = os.path.join(i.get("carpeta", ""), "portada.jpg")
                    filas.append(["%s:%s" % (pref, n), motor.titulo_plantilla(n), dur_txt(float(i.get("dur") or 0)),
                                  QUrl.fromLocalFile(portada).toString() if os.path.isfile(portada) else ""])
                    if n in marcadas:
                        pl.append("%s:%s" % (pref, n))
            base = self.est.get("plantilla_base", True) is not False
            # (2-dic, la persona: «no puedo seleccionar ambas cosas, plantilla y el armado») «ambos»: las duraciones
            # del programa Y las plantillas marcadas (la base encendida con plantillas marcadas ya armaba las dos)
            modo = ("plantilla" if not base or self.est.get("plantilla_trailer") == 2 else "ambos") if pl else "auto"
            if motor.solo_plantillas_h():                # (8-dic noche) solo plantillas: ni «Automático» ni duraciones
                return {"plantillas": filas, "modo": "plantilla" if pl else "ninguno", "pl": pl,
                        "solo_plantillas": True}
            if not pl and filas:
                pl = [filas[0][0]]                       # al pasar a «Con plantilla», ya una elegida
            return {"plantillas": filas, "modo": modo, "pl": pl}

        def _poner_modo_horizontal(self, modo, pl):
            """(1.9.33) Guarda lo elegido en el popup de Horizontal. «auto»: la Plantilla 1 (el programa edita a las
            duraciones marcadas), sin plantillas propias. «plantilla»: solo las elegidas (la Plantilla 2 en lugar de las
            duraciones; tus plantillas con la base apagada: motor.base_apagada).
            (2-dic) «ambos»: las duraciones del programa y además las plantillas elegidas (la Plantilla 2 como un video
            más: motor.plantilla2_extra). «auto» ya no arma el de 3 min como la Plantilla 2 (motor.tres_como_referencia)."""
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                propias = [c[2:] for c in pl if c.startswith("t:")]
                largas = [c[2:] for c in pl if c.startswith("l:")]
                est["plantilla2_extra"] = False
                if motor.solo_plantillas_h():                # (8-dic noche) solo las elegidas; la base, nunca
                    est["plantilla_trailer"], est["plantilla_base"] = 1, False
                    est["plantillas_trailer"], est["plantillas_largas"] = propias, largas
                elif modo == "plantilla" and pl:
                    est["plantilla_trailer"] = 2 if "p2" in pl else 1
                    est["plantillas_trailer"], est["plantillas_largas"] = propias, largas
                    est["plantilla_base"] = "p2" in pl or not (propias or largas)
                elif modo == "ambos" and pl:
                    est["plantilla_trailer"], est["plantilla_base"] = 1, True
                    est["plantillas_trailer"], est["plantillas_largas"] = propias, largas
                    est["plantilla2_extra"] = "p2" in pl
                else:
                    est["plantilla_trailer"], est["plantilla_base"] = 1, True
                    est["plantillas_trailer"], est["plantillas_largas"] = [], []
                for k in ("plantilla_trailer", "plantillas_trailer", "plantillas_largas", "plantilla_base",
                          "plantilla2_extra"):
                    self.est[k] = est[k]
                motor.guardar_estado(est)
            self._refrescar_barra()
            self._plan_al_dia()

        def _hay_plantilla_2(self):
            """Si la plantilla 2 del tráiler está (su info.json; sin leer nada pesado). (26-nov, la persona: «deja esta
            [denis y iris] por default»: salía «Falta importar el video de referencia» en el programa instalado) viene
            DE FÁBRICA en recursos/plantillas_ref; la de DATOS, si hay, manda (plantilla_ref.lista)."""
            if motor.solo_plantillas_h():            # (8-dic noche, la persona: «elimina la 1, la 2 y la 3»)
                return False
            if not hasattr(self, "_plantilla2"):
                import plantilla_ref
                self._plantilla2 = any(
                    os.path.isfile(os.path.join(base, motor.PLANTILLA_TRAILER_2, "info.json"))
                    for base in (plantilla_ref.carpeta(), plantilla_ref.carpeta_fabrica()))
            return self._plantilla2

        def _acciones_trailers(self):
            return {"estilo": lambda i: self.seg_musica.botones[int(i)].click(),
                    "intro": lambda i: self.seg_intro.botones[int(i)].click(),
                    "oir": lambda i: self._ver_canciones(int(i)),
                    "ver_intro": lambda i: self._ver_intro(int(i)),
                    "mas_intros": lambda _v: self._mas_intros(),
                    "mas_finales": lambda _v: self._mas_finales(),
                    "speed_ramp": lambda si: self._speed_ramp(bool(si)),
                    "cristiana": lambda si: self._musica_cristiana(bool(si)),
                    "mirando": self._mirando_portada,
                    "plantilla": lambda n: self._plantilla_trailer(int(n)),
                    "ver_plantilla": lambda n: self._ver_plantilla(int(n)),
                    "ver_propia": lambda n: self._ver_plantilla_ref(str(n)),
                    "plantilla_propia": lambda n: self._marcar_plantilla_trailer(str(n)),
                    "agregar_plantilla": lambda _v: self._elegir_plantilla_trailer(),
                    "plantilla_larga": lambda n: self._marcar_plantilla_trailer(str(n), "plantillas_largas"),
                    "agregar_larga": lambda _v: self._elegir_plantilla_larga(),
                    "captions": lambda n: self._captions_plantilla(str(n))}

        def _captions_plantilla(self, nombre):
            """(2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»)
            Enciende / apaga «Poner captions» de UNA plantilla (estado «captions_plantillas»: lo lee motor al armarla
            -> armar_ref.captions_propios). Solo para las que no traen los suyos."""
            if nombre in ("p2", "2"):
                nombre = motor.PLANTILLA_TRAILER_2
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                clave = "captions_sin" if _mejora(3102) else "captions_plantillas"      # (3102) las llevan todas: se guarda la que se apaga
                est[clave] = self.est[clave] = sorted(set(est.get(clave) or []) ^ {nombre})
                motor.guardar_estado(est)
            nom = "Horizontal 2" if nombre == motor.PLANTILLA_TRAILER_2 else motor.titulo_plantilla(nombre)
            self._ya_se_ve("Listo: «%s» %s." % (nom, "lleva captions" if motor.lleva_captions(self.est, nombre) else "sin captions"))

        def _mirando_portada(self, url):
            """(1.9.34) La portada que se mira en Horizontal: de fondo en toda la ventana (Cielo.poner_portada)."""
            from PySide6.QtCore import QUrl
            self.cielo.poner_portada(QUrl(str(url)).toLocalFile() if url else "")

        def _paginas_accion(self, nombre, valor):
            """(1.9.6, para medir_fluidez) Hace una accion de una pagina QML como si se pulsara en ella."""
            for p in (getattr(self, "paginas_qml", None) or {}).values():
                if nombre in getattr(p, "acciones", {}):
                    p._accion(nombre, valor)
                    return

        def _plantilla_trailer(self, n):
            """(1.9.6) Tráilers > Plantilla 1 / 2: estado «plantilla_trailer» (lo lee motor.plantilla_trailer).
            (1.9.33, la persona: «no puedo desactivar la plantilla 1») pulsar la que ya esta en uso la APAGA (estado
            «plantilla_base» False: motor.base_apagada), si hay otra plantilla marcada; pulsarla otra vez la enciende."""
            est = motor.leer_estado()
            actual = 2 if est.get("plantilla_trailer") == 2 else 1
            encendida = est.get("plantilla_base", True) is not False
            if n == actual or not encendida:
                if n == actual and encendida:
                    if not (est.get("plantillas_trailer") or est.get("plantillas_largas") or est.get("plantillas_ref")):
                        self._avisar("Marca primero otra plantilla: sin ninguna no hay tráiler que armar.", "warn")
                        return
                    est["plantilla_base"] = self.est["plantilla_base"] = False
                    motor.guardar_estado(est)
                    self._ya_se_ve("Listo: la Horizontal %d ya no se arma; solo tus plantillas marcadas." % actual)
                    self._refrescar_barra()
                    return
                est["plantilla_base"] = self.est["plantilla_base"] = True
            est["plantilla_trailer"] = self.est["plantilla_trailer"] = 2 if n == 2 else 1
            motor.guardar_estado(est)                # (PaginaQML._accion vuelve a leer la pagina despues del clic)
            self._ya_se_ve("Listo: %s." % ("Horizontal 2, un tráiler de 2:55 como «Denis e Iris»" if n == 2
                                         else "Horizontal 1, los tráilers de 1, 3, 15 y 30 min"))

        def _speed_ramp(self, si):
            """(1.9.1, la persona: «agrega la opción en Tráiler de speed ramp») Lo lee build_trailers (SPEED_RAMP)."""
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est["speed_ramp"] = self.est["speed_ramp"] = bool(si)
                motor.guardar_estado(est)
            self._ya_se_ve("Listo: %s." % ("con speed ramp en algunas tomas de acción" if si else "sin speed ramp"))

        def _musica_cristiana(self, si):
            """(21-dic, mejora 2393; la persona: «en la página horizontal, una opción para cambiar a música cristiana en
            todas las plantillas, para personas religiosas, y nada de reguetón o banda») Lo lee musica_propia.cristiana:
            todo suena con el estilo CRISTIANA (sin canciones todavía, el CLÁSICO) y sin el mix de fiesta."""
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est["musica_cristiana"] = self.est["musica_cristiana"] = bool(si)
                motor.guardar_estado(est)
            if not si:
                self._ya_se_ve("Listo: la música de siempre.")
                return
            n = 0
            try:
                import musica_propia
                n = len(musica_propia.canciones_cristianas())
            except Exception:
                pass
            if n:
                self._ya_se_ve("Listo: música cristiana en todas las plantillas (%d canci%s), sin el mix de fiesta."
                             % (n, "ón" if n == 1 else "ones"))
            else:
                self._avisar("Listo: sin reguetón ni banda. Aún no hay canciones cristianas: mientras tanto suena el "
                             "estilo Clásico. Agrégalas en Ajustes › Música › Cristiana.")

        PLANTILLAS_OPCIONES = {"plantillas_texto": "Título con los nombres", "plantillas_destellos": "Destellos de luz",
                               "plantillas_fundidos": "Transiciones"}

        def _datos_plantillas(self):
            from PySide6.QtCore import QUrl
            lista = []
            for i in self.plantillas.infos:
                portada = os.path.join(i.get("carpeta", ""), "portada.jpg")
                # (6-dic, pagina «Baraja») «así corta»: donde empieza cada plano despues del primero, de 0 a 1
                dur = float(i.get("dur") or 0)
                cortes = [round(float(p.get("ini") or 0) / dur, 4) for p in (i.get("planos") or [])[1:]
                          if dur > 0 and 0 < float(p.get("ini") or 0) < dur]
                lista.append({"nombre": i.get("nombre", ""), "dur": round(dur, 1),
                              "planos": len(i.get("planos") or []), "cortes": cortes,
                              "portada": QUrl.fromLocalFile(portada).toString() if os.path.isfile(portada) else "",
                              "trae_captions": bool(i.get("captions"))})     # (2-dic) «Poner captions»
            cuenta = getattr(self, "_pl_cuenta", None) or {}
            extra = {}
            if _mejora(2518) and "1min" in self.pills_v:
                # (21-dic, mejora 2518; la persona: «SALE UNA PLANTILLA VERTICAL Y NO ESCOGÍ NINGUNA») el VERTICAL 1 min
                # del programa solo se elegía en el popup de duraciones, que desde la 1.9.33 se abre solo con lo
                # horizontal: quedaba marcado (la API, una versión vieja) SIN VERSE en ningún sitio. Ahora, aquí
                extra["vertical1min"] = bool(self.pills_v["1min"].isChecked())
            if _mejora(2834) and self._pl_prepara:
                seg = int(time.time() - self._pl_prepara_t0)
                extra["prepara"] = "%s  ·  lleva %d:%02d" % (self._pl_prepara, seg // 60, seg % 60)
            return dict(extra, **{"lista": lista, "marcadas": sorted(self.plantillas.marcadas),
                    "captions": [x.get("nombre") for x in lista if motor.lleva_captions(self.est, x.get("nombre"))],
                    "opciones": [{"clave": k, "texto": self.PLANTILLAS_OPCIONES.get(k, k), "si": ch.isChecked()}
                                 for k, ch in self.ch_pl.items()],
                    # (1-dic, 1.9.29) el boton XV | Boda: cual se ve y cuantas hay de cada una
                    "categoria": motor.categoria_plantillas(self.est),
                    "categorias": [{"clave": c, "texto": __import__("i18n").traducir(t), "n": int(cuenta.get(c, 0))}
                                   for c, t in (("boda", "Boda"), ("xv", "XV años"))]})

        def _poner_vertical_1min(self, si):
            """(mejora 2518) El interruptor «Video de 1 min en vertical» de la página Vertical: la duración «1 min» del
            formato vertical (pills_v), guardada ya como en el popup de duraciones."""
            b = self.pills_v.get("1min")
            if b is None or self.trabajo is not None or b.isChecked() == bool(si):
                return
            b.setChecked(bool(si))                   # (toggled -> _cambio_plantillas: palomitas, texto y la hora)
            try:
                with motor._CANDADO_ESTADO:
                    d = motor.leer_estado()
                    d.update({"versiones": self._versiones(), "versiones_vertical": self._versiones_v()})
                    motor.guardar_estado(d)
            except Exception as ex:
                registro.info("No se guardó el vertical de 1 min: %s" % ex)
            self._ya_se_ve("Listo: %s el video de 1 min en vertical." % ("al armar sale también" if si else "ya no sale"))
            self._refrescar_barra()

        def _acciones_plantillas(self):
            def marcar(nombre):
                marcadas = set(self.plantillas.marcadas) ^ {nombre}
                self.plantillas.elegidas(sorted(marcadas))
                self._plantillas_elegidas(sorted(marcadas))
            def todas(si):
                """(1.9.42) Seleccionar / quitar todas las de la categoria que se ve (las de la otra no se tocan)."""
                vistas = {i.get("nombre", "") for i in self.plantillas.infos}
                marcadas = (set(self.plantillas.marcadas) | vistas) if si else (set(self.plantillas.marcadas) - vistas)
                self.plantillas.elegidas(sorted(marcadas))
                self._plantillas_elegidas(sorted(marcadas))
            return {"marcar": marcar,
                    "todas": lambda v: todas(bool(v)),
                    "opcion": lambda v: self.ch_pl[v["clave"]].setChecked(bool(v["si"])),
                    "vertical1min": lambda v: self._poner_vertical_1min(bool(v)),     # (mejora 2518)
                    "agregar": lambda _v: self._elegir_plantilla(),
                    "categoria": lambda v: self._categoria_plantillas(str(v)),
                    "ver": lambda v: self._ver_plantilla_ref(str(v)),
                    "captions": lambda v: self._captions_plantilla(str(v))}

        def _categoria_plantillas(self, cat):
            """(1-dic, 1.9.29, la persona: «un botón de XV o boda») Cambia la categoria de la pagina Vertical: se ven
            (y salen al armar) solo sus plantillas. Se guarda ya (estado «plantillas_categoria»)."""
            if cat not in ("boda", "xv") or cat == motor.categoria_plantillas(self.est):
                return
            self._guardar_clave("plantillas_categoria", cat)
            self._cargar_plantillas()
            self._ya_se_ve("Plantillas de %s: al armar salen las que marques aquí." % ("XV años" if cat == "xv" else "boda"))

        def _soltar_plantillas(self, archivos):
            import plantillas_ui
            videos = [a for a in archivos if a.lower().endswith(plantillas_ui.VIDEO_EXT)]
            if videos:
                self._importar_plantillas(videos)
            else:
                self._avisar("Para una plantilla suelta un video (Reel, TikTok, CapCut).", "warn")

        def _datos_ajustes(self):
            import barra_qml
            ia, oido = self.l_ia.text(), self.l_oido.text()
            propio = editores.propio()                   # (25-dic) sin DaVinci, lo que solo hace DaVinci no sale
            return {"interruptores": [{"clave": k, "texto": t, "si": ch.isChecked()} for k, t, ch in (
                        ("igualar", "Igualar luz y color", self.ch_igualar),
                        ("ruido", "Quitar ruido", self.ch_ruido),
                        ("nitidez", "Nitidez", self.ch_nitidez),
                        ("vert", "Usar videos verticales", self.ch_vert),
                        ("datos", "Etiquetas y estrellas en los archivos", self.ch_datos),
                        ("rescate", "Rescatar tomas movidas", self.ch_rescate),
                        ("flujo", "Optical Flow", self.ch_flujo),
                        ("super", "Super Scale x2 Enhanced", self.ch_super),
                        ("proxies", "Proxies para editar", self.ch_proxies),
                        ("cache", "Caché de render para editar", self.ch_cache))
                        if not (propio and k in editores.SOLO_DAVINCI)] + self._ficha_editor() + [
                        # (2-dic) la API para IAs y programas, con su dirección a la vista si está encendida
                        {"clave": "api", "texto": "API para IAs y programas", "si": self.ch_api.isChecked(),
                         "nota": self._nota_api()},
                        # (7-dic) el aviso al celular, con su código a la vista si está encendido
                        {"clave": "celular", "texto": "Aviso al celular", "si": self.ch_celular.isChecked(),
                         "nota": self._nota_celular()},
                        # (8-dic, mejora 100) menos movimiento: sin adornos que se repiten (lo que informa sigue)
                        {"clave": "quieto", "texto": "Menos movimiento", "si": bool(barra_qml.movimiento_reducido()),
                         "nota": "Sin adornos que se repiten ni deslizamientos"},
                        # (8-dic, mejora 68) la interfaz en inglés (se aplica al volver a abrir)
                        {"clave": "ingles", "texto": "English", "si": __import__("i18n").ingles(),
                         "nota": "Interfaz en inglés (al volver a abrir)"}],
                    # (23-nov) su tarjeta «Rendimiento» (icono rayo): lo que el programa cierra y la prioridad
                    "rendimiento": [{"clave": k, "texto": t, "nota": n, "si": ch.isChecked()} for k, t, n, ch in (
                        # (1.9.28, la persona: «no está funcionando nada») los textos dicen lo que de verdad hace
                        # cada uno: Google y Claude NUNCA se cierran (liberar.NUNCA); la prioridad es solo de lo propio
                        # (2-dic, la persona: «dejalo activo siempre… y elimina ese botón») «Cerrar DxO y Retouch» y
                        # «Prioridad alta» ya no están: los dos, siempre (liberar._dxo_activo, liberar.prioridad)
                        # (4-dic) en Mac no cierra nada (liberar.py es de Windows): ahí no sale
                        ("liberar", "Cerrar lo pesado", "Google, Photoshop, Spotify y otros, al armar", self.ch_liberar),)
                        if rutas.ES_WIN],
                    "proxies_ruta": rutas.carpeta_proxies() if self.ch_proxies.isChecked() else "",
                    # (19-nov) el ruido de DaVinci (temporal, el que mas limpia), a la vista: antes solo en el menu
                    "ruido_dv": {"texto": self.l_ruido_dv.text(), "hay": not self.b_ruido_quitar.isHidden(),
                                 "ocupado": not self.b_ruido_dv.isEnabled()},
                    "voz": [{"clave": k, "texto": b.text(), "si": b.isChecked()} for k, b in self.ch_voz.items()],
                    "ruido": self.s_ruido.value(),
                    "ia": {"texto": ia, "ok": "Lista" in ia, "boton": "" if self.b_ia.isHidden() else self.b_ia.text()},
                    "oido": {"texto": oido, "ok": "Listo" in oido,
                             "boton": "" if self.b_oido.isHidden() else self.b_oido.text()},
                    "cache": {"texto": self.l_cache.text(), "frac": round(float(self.barra_cache.frac), 3),
                              "borrando": bool(getattr(self, "_borrando_cache", False))},
                    "sale4k": motor._en_4k(),            # (28-dic, la persona: «en Ajustes dice 1080 aún») lo que de verdad sale (3151)
                    "version": self.l_version.text(), "act": "" if self.l_act.isHidden() else self.l_act.text(),
                    "buscando": not self.b_buscar.isEnabled(),
                    "estilo_ventana": "isla" if self._isla_puesta() else "clasico",         # (25-dic) la piel de la ventana
                    "licencia": getattr(self, "_lic_resumen", "") or "Licencia"}          # (1.8.4) el boton de vidrio, «ocupado»

        def _ficha_editor(self):
            """(25-dic) El editor de este equipo, en Ajustes. Con DaVinci Studio es un interruptor: se arma en él o «Sin DaVinci»; con otro
            (o con ninguno) dice cuál hay: el video lo hace el programa."""
            lista = getattr(self, "_editores", None)
            if lista is None:                            # (aún mirando: 2 s después de abrir)
                return []
            studio, propio = any(e["id"] == "davinci_studio" for e in lista), editores.propio()
            e = dict(lista[0], version="") if lista else None
            return [{"clave": "editor", "texto": "Sin DaVinci" if studio and propio else editores.corto(e), "fijo": not studio,
                     "si": not propio if studio else bool(lista), "nota": " · ".join(editores.corto(x) for x in lista)}]

        # ---- (25-dic, la persona: «me gustó el 3, pero déjalo en ajustes como interfaz de estilo por si me quedo con el que tengo») el
        # estilo de la ventana: el de siempre o «Isla» (isla.py), que va encima y usa todo lo de aquí
        def _isla_puesta(self):
            return self.isla is not None and self.isla.puesta()

        def _estilo_al_abrir(self):
            """Con Isla elegida, un telón con su mismo dibujo desde el primer cuadro (la ventana de siempre no llega a verse) y, ya a la
            vista, la de verdad."""
            import isla
            if isla.elegida(self.est):
                self._telon = isla.Telon(self.cielo)
                QTimer.singleShot(60, lambda: self._poner_estilo("isla", guardar=False))

        def _poner_estilo(self, cual, guardar=True):
            import isla
            si = cual == "isla"
            if guardar:
                self._guardar_clave(isla.CLAVE, "isla" if si else "clasico")
                registro.info("Estilo de la ventana: %s" % ("Isla" if si else "el de siempre"))
            try:
                if si and not self._isla_puesta():
                    if self.isla is None:
                        self.isla = isla.Isla(self)
                    self.isla.mostrar()
                elif not si and self._isla_puesta():
                    self.isla.ocultar()
            except Exception as ex:                  # (sin tarjeta o sin Qt Quick: queda la de siempre)
                registro.info("El estilo Isla no cargó (queda el de siempre): %s: %s" % (type(ex).__name__, ex))
                self.paginas.show()
                self.isla = None
            if self._telon is not None:              # (por delante hasta el primer cuadro de Isla: antes asomaba un hueco oscuro)
                telon, self._telon = self._telon, None
                if self._isla_puesta():
                    telon.raise_()
                    self.isla.al_pintar(telon.quitar)
                else:
                    telon.quitar()

        def _nota_celular(self):
            # (se pide cada 400 ms con Ajustes a la vista: el código va guardado en la ventana, sin leer el disco)
            t = getattr(self, "_tema_celular", None) or str(self.est.get("celular_tema") or "")
            if self.ch_celular.isChecked() and t:
                return "En ntfy: %s" % t                 # (corto: en la ficha cabe entero)
            return "Te avisa en el teléfono al terminar o fallar"

        def _cambio_celular(self, si):
            """(7-dic) Ajustes > «Aviso al celular»: se guarda («aviso_celular») y, al encenderlo, el código de este
            equipo y los pasos para recibirlo (app ntfy), con un botón que manda una prueba."""
            self.est["aviso_celular"] = bool(si)
            if not si:
                self._guardar_clave("aviso_celular", False)
                self._ya_se_ve("Aviso al celular apagado.")
                return
            import aviso_celular

            def listo(t, error):                         # el interruptor y el código, guardados JUNTOS en su hilo
                if error is not None or not t:
                    self._avisar("No se pudo preparar el aviso al celular: %s" % (error or "sin código"), "warn")
                    return
                self._tema_celular = t
                self._popup_celular()
            qt_kit.correr_en_hilo(self, lambda: aviso_celular.encender(True), listo, baja=True)

        def _popup_celular(self):
            """El código de este equipo y cómo recibir los avisos; «Enviar una prueba» la manda en su hilo."""
            import aviso_celular
            while True:
                r = self._popup(
                    "", ("Enviar una prueba", "Copiar el código", "Listo"), "info", "Aviso al celular", icono="celular",
                    escena={"es": "celular", "codigo": self._tema_celular},      # (25-dic) ntfy, el «+» y el código, escribiéndose
                    mas="En la app gratis «ntfy», toca «+» y escribe el código. «ntfy» está en Play Store y App Store. Los avisos solo dicen el evento y cómo salió, y los ve solo quien "
                        "tenga el código.")
                if r == 0:
                    def listo(ok, error):
                        self._avisar("Prueba enviada: mira tu teléfono." if ok and error is None else
                                     "No se pudo enviar la prueba (¿hay internet?).", "info" if ok else "warn")
                    qt_kit.correr_en_hilo(self, lambda: aviso_celular.enviar(
                        "Prueba de Tráiler automático", "Si ves esto, los avisos llegan a tu celular.", forzar=True,
                        esperar=True), listo, baja=True)
                    return
                if r == 1:
                    QApplication.clipboard().setText(self._tema_celular)
                    self._avisar("Código copiado: %s" % self._tema_celular)
                    continue                           # el popup vuelve: falta «Listo» o la prueba
                return

        def _nota_api(self):
            try:
                import api_local
                if api_local.encendida():
                    return "Encendida en %s · MCP en /mcp" % api_local.direccion().replace("http://", "")
            except Exception:
                pass
            return "Claude Code u otro programa le dan órdenes"

        def _acciones_ajustes(self):
            ch = {"igualar": self.ch_igualar, "vert": self.ch_vert, "liberar": self.ch_liberar,
                  "proxies": self.ch_proxies, "cache": self.ch_cache, "ruido": self.ch_ruido, "nitidez": self.ch_nitidez,
                  "datos": self.ch_datos, "4k": self.ch_4k, "rescate": self.ch_rescate, "api": self.ch_api,
                  "flujo": self.ch_flujo, "super": self.ch_super, "celular": self.ch_celular}

            def abrir_proxies(_v):
                os.makedirs(rutas.carpeta_proxies(), exist_ok=True)
                rutas.abrir(rutas.carpeta_proxies())
            def interruptor(v):
                if v["clave"] == "ingles":               # (8-dic, mejora 68) se guarda; vale al volver a abrir
                    import i18n
                    i18n.poner_idioma("en" if v["si"] else "es")
                    self._popup("Reopen the program." if v["si"] else "Vuelve a abrir el programa.",
                                titulo="English" if v["si"] else "Español", icono="idioma")
                    return
                if v["clave"] == "editor":               # (25-dic) con DaVinci o sin él
                    self._cambio_editor(bool(v["si"]))
                    return
                if v["clave"] == "quieto":               # (8-dic, mejora 100) no es una casilla: va al motor QML
                    import barra_qml
                    barra_qml.poner_movimiento_reducido(bool(v["si"]))
                    return
                ch[v["clave"]].setChecked(bool(v["si"]))
            return {"interruptor": interruptor,
                    "abrir_proxies": abrir_proxies,
                    "ruido_dv_guardar": lambda _v: self._guardar_ruido_dv(),
                    "ruido_dv_quitar": lambda _v: self._quitar_ruido_dv(),
                    "voz": lambda v: self.ch_voz[v["clave"]].setChecked(bool(v["si"])),
                    "ruido": lambda v: self.s_ruido.setValue(int(v)),
                    "instalar_ia": lambda _v: self._instalar_ia(),
                    "instalar_oido": lambda _v: self._instalar_oido(),
                    "borrar_cache": lambda _v: self._borrar_cache(),
                    "buscar": lambda _v: self._buscar_actualizacion(manual=True),
                    "estilo_ventana": lambda v: self._poner_estilo(str(v)),
                    "creditos": lambda _v: self._ver_creditos(),
                    "licencia": lambda _v: self._gestionar_licencia()}

        def _ver_creditos(self):
            """(25-dic) Ajustes > «Créditos»: suben, como al final de una película (EscenaCreditos.qml), y se abre LICENCIAS.txt: todo lo que el
            programa lleva de otros, con su licencia."""
            import barra_qml
            from PySide6.QtCore import QUrl
            qml = None if barra_qml.movimiento_reducido() else self._popup_qml_al_momento()
            if qml is not None and not qml.abierto():
                logo = os.path.join(rutas.RECURSOS, "icono_fuente.png")
                qml.preguntar("", "", (), "info", 0, 0, "creditos", {"logo": QUrl.fromLocalFile(logo).toString() if os.path.isfile(logo) else ""})
            if not getattr(self, "_cerrando", False):
                barra_qml.abrir_en_hilo(os.path.join(rutas.RECURSOS, "licencias", "LICENCIAS.txt"))

        def _elegir_videos(self, titulo="¿Qué videos salen?",
                           texto="Horizontal para pantalla y YouTube; vertical para el celular. Marca las duraciones.",
                           botones=("Listo",), solo=None):
            """(19-nov) El formato y las duraciones, en un popup (antes, una fila fija en el Inicio). Devuelve el boton."""
            if self.trabajo is not None:
                return None
            # (18-dic, la persona, con la captura del cuadro viejo de «Tráiler»: «sale eso en vez de lo nuevo») si el
            # popup QML aún no se armó (recién abierto el programa o con el ratón en marcha), se arma ya (mejora 2332)
            qml = self._popup_qml_al_momento()
            if qml is not None and not qml.abierto():  # (1.7) en QML: el formato y sus duraciones, en pastillas
                vacio_ok = bool(self.plantillas.marcadas)      # (1.8.5) con plantillas, el tráiler puede quedar fuera
                # (1-dic, la persona: «que lo muestre el programa a la hora de armar») debajo de cada duracion, lo que
                # pesara el video terminado (motor.gb_video: medido con el preajuste de entrega; x3,2 en 4K)
                datos = {"formato": max(0, self.seg_formato.actual()), "h": self._versiones(), "v": self._versiones_v(),
                         "solo": solo,
                         "versiones": [[k, VERSION_TEXTO[k], motor.texto_peso(self._gb_video(k)),
                                        motor.texto_peso(self._gb_video(k, vertical=True))]
                                       for k in motor.VERSIONES], "vacio_ok": vacio_ok}
                if solo == "h":                          # (1.9.33) «Automático» o «Con plantilla»
                    datos.update(self._datos_modo_horizontal())
                r, res = qml.preguntar(titulo, texto, botones, "info", 0, None, "trailer", datos)
                if r == 0 and solo == "h" and res.get("modo") == "ninguno":   # (5-dic) sin horizontal
                    res["h"] = []
                    if datos.get("plantillas"):
                        self._poner_modo_horizontal("auto", [])
                elif r == 0 and solo == "h" and datos.get("plantillas"):
                    self._poner_modo_horizontal(res.get("modo") or "auto", res.get("pl") or [])
                if r == 0:
                    for pills, quiero in ((self.pills, res.get("h") or []), (self.pills_v, res.get("v") or [])):
                        for k, b in pills.items():
                            b.blockSignals(True)
                            b.setChecked(k in quiero)
                            b.blockSignals(False)
                    f = 1 if res.get("v") and not res.get("h") else 0      # (1.8.5) ya no hay pestañas: lo marcado
                    self.seg_formato.poner(f)
                    self._ver_formato(f)
                    self._cambio_plantillas(vacio_ok=vacio_ok)   # palomitas, texto y la hora en que estara listo
                    try:                                         # (1.8.5) que quede guardado aunque no se arme aun
                        with motor._CANDADO_ESTADO:
                            d = motor.leer_estado()
                            d.update({"versiones": self._versiones(), "versiones_vertical": self._versiones_v()})
                            motor.guardar_estado(d)
                    except Exception as ex:
                        registro.info("No se guardo el tráiler elegido: %s" % ex)
                self._sub_material()
                return r
            if self.caja_videos.styleSheet() != self._hoja():   # el popup pone su estilo a todos los botones: aqui,
                self.caja_videos.setStyleSheet(self._hoja())        # el de la ventana (con su escala de ahora)
            self.caja_videos.show()
            piezas.sin_recorte(self.seg_formato.botones + self._pastillas())    # cada boton, del ancho de su texto
            try:
                r = piezas.preguntar(self, titulo, texto, botones, "info", 0, contenido=self.caja_videos)
            finally:
                self.caja_videos.setParent(self.dock)            # el popup se borra: las pastillas vuelven aqui
                self.caja_videos.hide()
            self._sub_material()
            return r

        # (19-nov, la persona: «3 botones: tráiler, plantillas y el nombre») los tres de la barra del Inicio
        def _trailer(self):
            """Tráiler: horizontal, vertical o los dos, con sus duraciones (1.8.5: solo ELIGE; se empieza tocando el
            centro o «Empezar»). Dice lo que hay de material y la hora en que estará."""
            if self.trabajo is not None:
                self.b_log.setChecked(True)
                return
            # (1.9.33, la persona: «aquí solo deben salir las horizontales y el tiempo que dura y el peso que va a
            # tener») solo la fila horizontal (lo vertical va en su boton), sin el texto del material
            self._sub_material()
            # (8-dic noche, la persona, con la captura de las dos líneas de texto: «elimina eso») solo las tarjetas
            self._elegir_videos("Horizontal", "", ("Listo", "Cancelar"), solo="h")
            self._refrescar_barra()

        def _plantillas_barra(self):
            """(1.8.5, la persona: «en plantillas me debe de cargar las plantillas que tengo en la página Plantillas»)
            Las plantillas de video (Reel, TikTok, CapCut) en pastillas: se marcan las que salen al armar."""
            if self.trabajo is not None:
                self.b_log.setChecked(True)
                return
            # (3-dic, la persona, con la captura del cuadro: «un botón de plantilla de boda o XV») las de los dos
            # tipos: arriba se elige el tipo (el mismo de la página Vertical, «plantillas_categoria») y salen las suyas
            import plantilla_ref
            infos = list(getattr(self, "_pl_todas", None) or getattr(self.plantillas, "infos", None) or [])
            cat_antes = motor.categoria_plantillas(self.est)
            if not infos:
                r = self._popup("", ("Agregar", "Ir a Vertical", "Cancelar"), "info",
                                titulo="Agrega un Reel o un TikTok", escena={"es": "reel", "fotos": []})
                if r == 0:
                    self._elegir_plantilla()
                elif r == 1:
                    self._cambiar_pagina(5)
                return
            nombres = [i.get("nombre", "") for i in infos if i.get("nombre")]
            etiquetas = {n: n.title() for n in nombres}
            titulo = "Plantillas"
            # (1.9.33, la persona: «igual para vertical»: lo que dura y lo que va a pesar)
            texto = "Cada una con lo que dura y lo que va a pesar. Toca una para ponerla o quitarla."
            # (18-dic, la persona, con la captura del cuadro viejo de «Tráiler»: «sale eso en vez de lo nuevo») si el
            # popup QML aún no se armó (recién abierto el programa o con el ratón en marcha), se arma ya (mejora 2332)
            qml = self._popup_qml_al_momento()
            if qml is not None and not qml.abierto():
                # (1.9.12, la persona, con la captura de 22 pastillas sin imagen: «no entiendo esto») cada plantilla
                # con su portada, su nombre y lo que dura; dice cuantas salen y deja marcar todas o ninguna
                from PySide6.QtCore import QUrl
                filas = []
                for i in infos:
                    n = i.get("nombre")
                    if not n:
                        continue
                    portada = os.path.join(i.get("carpeta", ""), "portada.jpg")
                    filas.append([n, etiquetas[n], QUrl.fromLocalFile(portada).toString() if os.path.exists(portada)
                                  else "", "%.0f s · %s" % (i.get("dur", 0), motor.texto_peso(
                                      self._gb_video("1min", vertical=True) * float(i.get("dur", 0) or 0) / 60.0)),
                                  "" if plantilla_ref.de_las_dos(i) else plantilla_ref.categoria(i)])   # (7-dic) "" = las dos
                cuenta = {c: sum(1 for f in filas if f[4] in (c, "")) for c in plantilla_ref.CATEGORIAS}
                cats = [[c, __import__("i18n").traducir(t), cuenta.get(c, 0)] for c, t in (("boda", "Boda"), ("xv", "XV años"))]
                r, res = qml.preguntar(titulo, texto, ("Listo", "Agregar otra", "Cancelar"), "pregunta", 0, None,
                                       "portadas", {"videos": filas, "varios": True, "categorias": cats,
                                                    "categoria": cat_antes,
                                                    "elegidos": [n for n in nombres if n in self.plantillas.marcadas]})
                lista = [n for n in nombres if n in (res.get("elegidos") or [])]
                cat = str(res.get("categoria") or cat_antes)
                # (5-dic, la persona: «pulsé todas las plantillas verticales, no armó ninguna») si todas las marcadas
                # son de un solo tipo, ese es el tipo (antes quedaba «xv» con 14 de boda y el armado las quitaba)
                tipos = {f[4] for f in filas if f[0] in lista and f[4]}
                if r == 0 and len(tipos) == 1:
                    cat = tipos.pop()
                if r in (0, 1) and cat != cat_antes:
                    self._categoria_plantillas(cat)       # la página Vertical y el armado usan ese tipo
            else:
                r, lista = self._elegir_de_videos(titulo, texto, nombres, set(self.plantillas.marcadas), True,
                                                  ("Listo", "Agregar otra", "Cancelar"), etiquetas)
            if r == 0:
                if sorted(lista) != sorted(self.plantillas.marcadas):
                    self.plantillas.elegidas(sorted(lista))
                    self._plantillas_elegidas(sorted(lista))
            elif r == 1:
                self._elegir_plantilla()

        def _refrescar_barra(self):
            """(1.8.5) La barra del Inicio dice lo que va a salir: plantillas elegidas y el tráiler (o nada)."""
            barra = getattr(self, "barra_qml", None)
            if barra is None:
                return
            h, pls = self._horizontal_sale()
            v = self._versiones_v()
            if pls and getattr(self, "_propias_t", None) is None and not getattr(self, "_leyendo_propias", False):
                self._leyendo_propias = True              # lo que dura cada plantilla: sus info.json, en un hilo

                def leer():
                    import plantilla_ref
                    return [i for i in plantilla_ref.lista(todas=True) if i.get("seccion") in ("trailer", "largo")
                            and not plantilla_ref.escondida(i)       # (8-dic noche) solo las automáticas
                            and i.get("nombre") != motor.PLANTILLA_TRAILER_2]

                def listo(r, e):
                    self._leyendo_propias = False
                    if not e and getattr(self, "_propias_t", None) is None:
                        self._propias_t = r or []
                        self._refrescar_barra()
                qt_kit.correr_en_hilo(self, leer, listo, baja=True)
            marcadas = sorted(getattr(self.plantillas, "marcadas", None) or [])
            if not h and not pls and not v and not marcadas:
                h = list(motor.VERSIONES)                  # lo mismo que hace _guardar: sin nada, el tráiler
            # (1.9.28) el boton ya se llama «Horizontal»: debajo, que duraciones salen (y si va tambien en vertical)
            def duraciones(vs):
                t = [VERSION_TEXTO.get(x, x).replace(" min", "") for x in vs]
                return (", ".join(t[:-1]) + " y " + t[-1] if len(t) > 1 else t[0]) + " min" if t else ""
            # (1.9.41, la persona: «seleccioné la plantilla 3 y sin embargo dice 1 minuto») con plantilla, su nombre y
            # lo que dura, como lo va a armar el motor
            partes = ([duraciones(h)] if h else []) + [
                t + (" · %d:%02d" % (int(sg // 60), int(sg % 60)) if sg else "") for t, sg in pls]
            if motor.solo_plantillas_h() and (h or pls):
                # (8-dic noche) el botón ya dice «Horizontal»: al lado, solo lo que dura cada una que sale, de la más
                # corta a la más larga («3 min, 2:55 y 15 min»), no «Horizontal 2 · 2:55»
                seg = sorted([float(sg) for _, sg in pls if sg] + [float(motor.SEGUNDOS.get(x, 0)) for x in h])
                t_ = ["%d min" % round(s / 60.0) if abs(s - 60.0 * round(s / 60.0)) <= 3.0
                      else "%d:%02d" % (int(s) // 60, int(s) % 60) for s in seg if s]
                partes = [(", ".join(t_[:-1]) + " y " + t_[-1]) if len(t_) > 1 else t_[0]] if t_ else partes
            if partes:
                tr = " + ".join(partes) + (" · y vertical" if v else "")
            else:
                tr = "Solo vertical · " + duraciones(v) if v else ""
            barra.poner_eleccion(marcadas, tr)

        def _horizontal_sale(self):
            """(1.9.41) Lo que sale en Horizontal, igual que motor._armar_todo: (duraciones del programa, [(plantilla,
            segundos)]). Con plantilla (base apagada) no salen las duraciones; con la Horizontal 2, solo ella."""
            est = self.est
            propias = list(est.get("plantillas_trailer") or []) + list(est.get("plantillas_largas") or [])
            base = est.get("plantilla_base", True) is not False or not (propias or est.get("plantillas_ref"))
            if motor.solo_plantillas_h():                # (8-dic noche) sin la de siempre ni la Horizontal 2
                base = False
            dur = {i.get("nombre"): float(i.get("dur") or 0) for i in (getattr(self, "_propias_t", None) or [])}
            vers, pls = [], []
            if base:
                if est.get("plantilla_trailer") == 2 and self._hay_plantilla_2():
                    pls.append(("Horizontal 2", 175.0))
                else:
                    vers = self._versiones()
                    if est.get("plantilla2_extra") is True and self._hay_plantilla_2():   # (2-dic) las dos cosas
                        pls.append(("Horizontal 2", 175.0))
            # (8-dic) TRAILER PLANTILLA 6 / 7 = el video de 15 / 30 min del programa: salen como esa duración
            de_motor = motor.plantillas_de_motor(est)
            pls += [(motor.titulo_plantilla(n), dur.get(n)) for n in propias if n not in de_motor]
            if de_motor:
                vers = [v for v in motor.VERSIONES + motor.versiones_largas()     # (mejora 2001) y la película
                        if v in set(vers) | set(de_motor.values())]
            return vers, pls

        def _editar_nombre(self):
            """El nombre del XV o de los novios (y de qué es el evento). «Evento nuevo» deja el programa en blanco.
            (17-dic, mejora 2332, la persona: «elimina esa interfaz y solo deja la nueva») solo el cuadro QML: el de
            widgets (pastillas chicas, «El nombre sale en los títulos del video.») ya no existe; se arma al momento."""
            qml = self._popup_qml_al_momento()
            if qml is None:
                registro.aviso("El cuadro del nombre (QML) no cargó: no se abre el viejo.")
                return
            if not qml.abierto():                          # (1.7) en QML: el tipo en pastillas y el nombre
                vista_f = self._fecha_mostrada()
                # (24-dic: «menos texto») dónde salen el nombre y la fecha se ve en la portada (PortadaNombre.qml), no se explica
                from PySide6.QtCore import QUrl
                url = lambda *r: QUrl.fromLocalFile(os.path.join(rutas.RECURSOS, *r)).toString()
                r, res = qml.preguntar("¿De quién es?", "", ("Guardar", "Evento nuevo", "Cancelar"), "info", 0, 2, "nombre",
                                       {"portada": url("fondo_titulo.jpg"), "letra": url("fuentes", "GreatVibes-Regular.ttf"),
                                        "tipos": [t for _, t in TIPOS], "claves": [c for c, _ in TIPOS], "tipo_i": max(0, self.c_tipo.currentIndex()),
                                        "nombre": self.e_nombre.text(), "fecha": vista_f})
                # (8-dic, la persona, con la captura de «Frase (opcional)»: «quita eso») el popup ya no manda «frase»:
                # Popup.qml esconde ese campo y la frase guardada no se toca
                if r == 0 and res.get("fecha_mala"):
                    self._avisar("La fecha no es válida (día/mes/año): quedó la de antes.", "warn")
                self._nombre_elegido(r, res.get("tipo_i", self.c_tipo.currentIndex()), res.get("nombre", ""),
                                     None if res.get("fecha_mala") or res.get("fecha") == vista_f else res.get("fecha"),
                                     res.get("frase"))
                return

        def _fecha_mostrada(self):
            """(3-dic) La fecha del evento para el cuadro junto al nombre: la que puso la persona o la del material (la
            del nombre del evento, «XV 2026-11-21»), AAAA-MM-DD o «»."""
            est = motor.leer_estado()
            f = motor.fecha_evento(est)
            if f:
                return f
            m = re.search(r"(\d{4}-\d{2}-\d{2})", str(est.get("evento") or ""))
            return m.group(1) if m else ""

        def _nombre_elegido(self, r, tipo_i, nombre, fecha=None, frase=None):
            """Lo que se eligio en el popup del nombre: guardar, evento nuevo o nada. fecha (3-dic): AAAA-MM-DD que
            escribió la persona (None: no la tocó; «»: la borró, vuelve la del material). frase (8-dic, mejora 62):
            la frase del video (None: no se tocó)."""
            if r == 0:
                import otro
                antes = self.c_tipo.currentData()
                if self.trabajo is not None and int(tipo_i) != self.c_tipo.currentIndex():
                    # (29-dic, VISTO en el registro: el tipo pasó de «Otro» a «Boda» a los 6 s de empezar; el material se clasificó como boda
                    # y el video se armó como «Otro») con un trabajo en marcha el tipo no cambia a mitad
                    tipo_i = self.c_tipo.currentIndex()
                    self._avisar("Ya está armando con ese tipo. Cámbialo al terminar.", "warn")
                self.c_tipo.setCurrentIndex(max(0, int(tipo_i)))
                self.e_nombre.setText((nombre or "").strip())
                cambios = {"tipo_evento": self.c_tipo.currentData(), "nombre_xv": self.e_nombre.text().strip()}
                cambia_ia = otro.es(antes) != otro.es(cambios["tipo_evento"])
                if cambia_ia and antes and not otro.es(antes):
                    cambios["tipo_fiesta"] = antes          # (25-dic) el evento que siga a un «Otro» vuelve a este (motor.archivar_material)
                if fecha is not None:
                    cambios["fecha_evento"] = fecha
                if frase is not None:
                    self.e_frase.setText(str(frase).strip())
                    cambios["frase"] = self.e_frase.text()
                    self.est["frase"] = cambios["frase"]
                try:                                        # que quede guardado aunque no se arme todavia
                    motor.poner_datos_evento(cambios)
                except Exception as ex:
                    registro.info("No se guardo el nombre: %s" % ex)
                self.est["tipo_evento"] = cambios["tipo_evento"]
                if cambia_ia and self._en_espera and self.trabajo is None and (getattr(self, "material", None) or {}).get("ok"):
                    self._preanalizar()                     # (25-dic) la IA pregunta otras cosas en un «Otro»: que lo mire ya, no al empezar
            elif r == 1:
                self._proyecto_nuevo()

        def _plantillas(self):
            """Plantillas: cada video terminado tiene su proyecto de DaVinci. Se marca uno y se abre, o se sacan de
            nuevo los marcados (sin volver a armar). Junta «Editar en DaVinci» y «Renderizar lo editado»."""
            if editores.propio():
                self._editar_pregunta()
                return
            if self.trabajo is not None:
                self._avisar("Espera a que termine: después podrás editar sus plantillas.", "warn")
                return
            est = motor.leer_estado()
            # (19-nov, la persona: «debe de tirarme las plantillas que ya hay») las de TODOS los eventos terminados,
            # primero el de ahora; antes, sin el evento actual terminado, decia «Todavía no hay plantillas»
            grupos = motor.eventos_con_plantillas()
            if not grupos:
                evento = est.get("evento")
                if evento and est.get("timelines") and motor.evento_terminado():    # de antes: una sola linea
                    r = self._popup("", ("Abrir en DaVinci", "Renderizar lo editado", "Cancelar"), "pregunta",
                                    titulo=evento, icono="capas")
                    if r == 0:
                        self._editar_en_davinci()
                    elif r == 1:
                        self._renderizar_editado()
                    return
                self._popup("Salen solas al armar tu primer video.", titulo="Aún no hay plantillas", icono="capas")
                return
            varios = len(grupos) > 1
            claves, etiquetas = [], {}
            for ev, vids in grupos:
                for v in vids:
                    k = "%s|%s" % (ev, v)
                    claves.append(k)
                    corto = self._etiqueta_video(v)
                    etiquetas[k] = "%s · %s" % (ev, corto) if varios else corto
            ev0 = grupos[0][0]
            abiertos = ["%s|%s" % (est.get("editando_evento"), v) for v in est.get("editando") or []]
            abiertos = [k for k in abiertos if k in etiquetas]
            r, elegidos = self._elegir_de_videos(
                "Plantillas" if varios else "Plantillas de %s" % ev0,
                "Abre un video en DaVinci para retocarlo: solo su proyecto, con su línea en Edición. «Renderizar» saca "
                "de nuevo los marcados, sin volver a armar.",
                claves, abiertos[-1:] or claves[:1], True, ("Abrir en DaVinci", "Renderizar", "Cancelar"), etiquetas)
            if not elegidos or r not in (0, 1):
                return
            evento = elegidos[0].split("|", 1)[0]
            del_evento = [k.split("|", 1)[1] for k in elegidos if k.split("|", 1)[0] == evento]
            if r == 0:
                self._editar_en_davinci(del_evento[0], evento)
            else:
                if len(del_evento) < len(elegidos):
                    self._avisar("Se renderiza un evento a la vez: ahora los de «%s»." % evento, "warn")
                self._renderizar_editado(del_evento, evento)

        @staticmethod
        def _etiqueta_video(v):
            """«VIDEO FINAL HORIZONTAL 1 MIN» -> «1 min»; «PLANTILLA 1 VERTICAL - 2026-11-08» -> «Plantilla 1»."""
            txt = re.sub(r" - \d{4}-\d\d-\d\d$", "", v.upper()).replace("VIDEO FINAL ", "").replace("HORIZONTAL ", "")
            txt = txt.replace(" MIN", " min")
            if txt.startswith("PLANTILLA") or rutas.es_video_plantilla(v):
                txt = txt.replace(" VERTICAL", "")
            return txt[:1] + txt[1:].lower() if not txt[:1].isdigit() else txt

        def _ver_formato(self, i):
            """El selector Horizontal | Vertical muestra las duraciones de ese formato (las dos se guardan)."""
            for b in self.pills.values():
                b.setVisible(i == 0)
            for b in self.pills_v.values():
                b.setVisible(i == 1)

        def _tarjeta_carpeta(self, tipo, titulo, ayuda):
            """(1.6.0) Tarjeta de Fotos / Videos / Dron: el numero grande y tres miniaturas encimadas. Un clic agrega."""
            px = piezas.px
            t = QFrame(objectName="stat")
            t.setToolTip(ayuda + "\n\nClic: agregar " + titulo.lower())
            t.setCursor(Qt.PointingHandCursor)
            g = QHBoxLayout(t)
            g.setContentsMargins(px(44), px(24), px(26), px(22))
            g.setSpacing(px(10))
            col = QVBoxLayout()
            col.setSpacing(0)
            cab = QHBoxLayout()
            cab.setSpacing(px(22))
            ic = QLabel()
            ic.setPixmap(piezas.icono("pelicula" if tipo == "video" else tipo, piezas.ORO, px(52)))   # dorados
            cab.addWidget(ic)
            et = QLabel(titulo, objectName="stat_t")
            cab.addWidget(et)
            cab.addStretch(1)
            col.addLayout(cab)
            n = QLabel("0", objectName="stat_n")
            col.addWidget(n)
            e = QLabel("", objectName="estado_c")
            col.addWidget(e)
            col.addStretch(1)
            g.addLayout(col, 1)
            pila = piezas.Pila()
            g.addWidget(pila, 0, Qt.AlignVCenter)
            t.mousePressEvent = lambda ev, tp=tipo: self._agregar(tp) if ev.button() == Qt.LeftButton else None
            self.tarjetas[tipo] = (t, n, e)
            self.pilas[tipo] = pila
            return t

        def _atajos(self):
            """(8-dic, mejora 55) Atajos: Ctrl+1..4 = Inicio, Horizontal, Vertical, Ajustes · Ctrl+O = agregar la
            carpeta del evento · Ctrl+Enter = Empezar (solo en la sala de espera). Esc ya cierra los avisos (Popup).
            Mientras arma no hacen nada (las pestañas están ocultas y no se suelta material)."""
            from PySide6.QtGui import QShortcut, QKeySequence

            def pestana(nombre):
                b = self.tabs.get(nombre)
                if b is not None and b.isVisible() and b.isEnabled() and self.trabajo is None:
                    b.click()

            def agregar():
                if self.trabajo is None:
                    self._agregar_carpeta()

            def empezar():
                if self.trabajo is None and getattr(self, "_en_espera", False) and getattr(self, "_carpetas", None):
                    self._play()

            pares = [("Ctrl+%d" % (i + 1), lambda n=n: pestana(n))
                     for i, n in enumerate(("Inicio", "Tráilers", "Plantillas", "Ajustes"))]
            pares += [("Ctrl+O", agregar), ("Ctrl+Return", empezar), ("Ctrl+Enter", empezar),
                      ("Ctrl+,", lambda: pestana("Ajustes"))]          # (15-dic, mejora 1154) como en Mac y otras apps
            self._atajos_qt = []
            for tecla, fn in pares:
                s = QShortcut(QKeySequence(tecla), self)
                s.setContext(Qt.ApplicationShortcut)
                s.activated.connect(fn)
                self._atajos_qt.append(s)

        def _quitar_carpeta(self, ruta):
            """(8-dic, mejora 64) La «×» de una ficha de la sala: esa carpeta sale del evento (soltada por error). No
            se borra nada: sus archivos quedan donde están. Sin carpetas, se sale de la sala de espera."""
            if self.trabajo is not None or self.flujo is not None:
                return
            nombre = os.path.basename(str(ruta).rstrip("\\/")) or str(ruta)
            if not self._si("Tus archivos no se borran.", "Quitar", "Dejarla", "aviso", titulo="¿Quitar «%s»?" % nombre, icono="carpeta",
                            escena={"es": "carpeta", "hace": "saca"}):
                return
            try:
                self._carpetas = motor.quitar_carpeta(ruta)
            except Exception as ex:
                self._avisar("No se pudo quitar la carpeta: %s" % ex, "error")
                return
            registro.info("Sala: carpeta quitada del evento (sin borrar nada): %s" % ruta)
            if not self._carpetas:
                self._en_espera = False
            self._ya_analizado, self._faltan_analizar = False, None
            self._revisar_material_fondo()
            self._sub_material()
            self._ya_se_ve("«%s» ya no es parte del evento (no se borró nada)." % nombre)

        def _agregar_carpeta(self):
            """(1.6.0) «Agregar carpeta»: como soltarla en la ventana (se usa donde está, sin copiarla)."""
            d = QFileDialog.getExistingDirectory(self, "Agregar la carpeta del evento", os.path.expanduser("~"))
            if d:
                self._recibir([d])

        def _minis_plan(self, pedidos):
            import miniaturas

            def listo(res, error):
                if error is None and res:
                    self.plan_v.poner_minis({r: QPixmap(j) for r, j in res.items()})
            for k in range(0, len(pedidos), 24):         # por tandas: las primeras se ven enseguida
                tanda = pedidos[k:k + 24]
                qt_kit.correr_en_hilo(self, lambda t=tanda: miniaturas.varias(t), listo, baja=True)

        def _cargar_plan(self):
            """«Qué entra al video»: el plan de cada version y lo que queda fuera (receta.plan_ventana), en un hilo.
            (5-dic, la persona: «consume el 100 de cpu y no avanza y va todo trabado»; VISTO: 15 procesos al cerrar, cada
            plan 148 s con 14 plantillas) UNO a la vez: si se pide otra vez mientras corre, se hace una sola vez al
            terminar."""
            import analizar_material as am
            if getattr(self, "_plan_corriendo", False):
                self._plan_otra_vez = True
                return
            self._plan_corriendo, self._plan_otra_vez = True, False

            def calcular():
                import json
                import importlib.util
                # (3-dic) en el proceso aparte: 21 s de Python aquí trababan la ventana (motor.plan_ventana)
                try:
                    import trabajo_aparte
                    hecho, res = trabajo_aparte.correr_y_esperar("plan_ventana", {}, lambda m: None)
                    if hecho:
                        return res
                except rutas.Detenido:
                    return None
                except Exception as ex:
                    # (5-dic) nunca se recalcula aquí si el proceso falló o se cerró: aquí eran 148 s de Python que
                    # trababan la ventana (y al cerrar, cada uno lanzaba el suyo)
                    # (21-dic, VISTO en el registro: «falló (código 1)» justo cuando la ventana se cerraba: el cierre
                    # corta los procesos del programa) al cerrar no es un fallo: no se anota
                    if not getattr(self, "_cerrando", False):
                        registro.info("Qué entra al video: el proceso aparte falló (%s)." % ex)
                    return None
                if trabajo_aparte.disponible("plan_ventana"):
                    return None                  # (5-dic) no se pudo lanzar: tampoco aquí (solo con el aparte apagado)
                # (26-nov, VISTO en el popup de errores de un equipo recien instalado: «Qué entra al video: [Errno 2] No
                # such file or directory: ...\analisis\material.json», 2 veces) todavia no hay nada analizado: no es un
                # error, simplemente no hay plan que mostrar (igual si el analisis esta a medio escribir)
                try:
                    with open(am._cache_ruta(), encoding="utf-8") as f:
                        j = json.load(f)
                except (OSError, ValueError):
                    return None
                if not j.get("items"):
                    return None
                spec = importlib.util.spec_from_file_location("receta", rutas.codigo("receta.py"))
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.plan_ventana({"items": j.get("items") or [], "fecha": j.get("fecha")},
                                        motor.leer_estado().get("tipo_evento", "xv"))

            def listo(res, error):
                self._plan_corriendo = False
                if getattr(self, "_plan_otra_vez", False) and not getattr(self, "_cerrando", False):
                    self._plan_otra_vez = False
                    QTimer.singleShot(0, self._cargar_plan)   # lo pedido mientras corría: una vez, con lo último
                    return
                if error is not None or not res:
                    if error is not None:
                        registro.error("Qué entra al video: %s" % error)
                    return
                hay = {c for c, _ in res.get("versiones") or []}
                # (19-nov) las pestañas de reserva toman el nombre de cada plantilla elegida
                fijas = 6
                plantillas = [(c, t) for c, t in res.get("versiones") or [] if c.startswith("PLANTILLA") or
                              c not in {x for x, _ in self.VERS_PLAN[:fijas]}]
                for k in range(fijas, len(self.VERS_PLAN)):
                    par = plantillas[k - fijas] if k - fijas < len(plantillas) else ("__plantilla%d" % (k - fijas), "")
                    self.VERS_PLAN[k] = par
                    self.seg_plan.botones[k].setText(par[1])
                if res.get("error_plantillas"):
                    # (17-dic) «no hay tomas verticales para AUTOMATICO 1» es lo normal en un evento sin celular: salía 14
                    # veces como ERROR y encendía el aviso de «hay un error nuevo» en el icono del registro
                    (registro.aviso if str(res["error_plantillas"]).startswith("no hay tomas verticales")
                     else registro.error)("Qué entra al video (plantillas): %s" % res["error_plantillas"])
                for (clave, _t), b in zip(self.VERS_PLAN, self.seg_plan.botones):
                    b.setVisible(clave in hay)
                self.plan_v.editable = self.trabajo is None
                self.plan_v.poner(res)
                self._ayuda_plan_a_la_vista()
                actual = next((n for n, (c, _) in enumerate(self.VERS_PLAN) if c == self.plan_v.clave), 0)
                self.seg_plan.poner(actual)
            qt_kit.correr_en_hilo(self, calcular, listo, baja=True)

        def _toma_decidida(self, nombre, que):
            """La persona quito una toma del video o pidio usar una descartada: al estado, y el plan se rehace."""
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                no = [n for n in est.get("tomas_no") or [] if n != nombre]
                si = [n for n in est.get("tomas_si") or [] if n != nombre]
                if que == "no":
                    no.append(nombre)
                elif que == "si":
                    si.append(nombre)
                est["tomas_no"], est["tomas_si"] = no, si
                self.est["tomas_no"], self.est["tomas_si"] = no, si
                motor.guardar_estado(est)
            self._ya_se_ve({"no": "Listo: «%s» no entra al video.", "si": "Listo: «%s» se usa de todos modos.",
                          "auto": "Listo: «%s» vuelve a lo que decidió el programa."}[que] % nombre)
            self._cargar_plan()

        def _tarjeta_plantillas(self):
            """Material > «Plantillas de video» (la persona, 18-nov: «crea una sección para escoger qué plantilla quiero
            usar en la página de Material»)."""
            import plantillas_ui
            px = piezas.px                 # (19-nov) sin esto la 1.6.19 se caia al abrir (NameError en Material)
            tarjeta = QFrame(objectName="vidrio")
            lay = QVBoxLayout(tarjeta)
            lay.setContentsMargins(px(24), px(26), px(24), px(26))
            lay.setSpacing(px(14))
            fila = QHBoxLayout()
            fila.setContentsMargins(px(14), 0, px(14), 0)
            fila.setSpacing(px(26))
            ic = QLabel()
            ic.setPixmap(piezas.icono("pelicula", piezas.ORO, px(54)))
            fila.addWidget(ic)
            fila.addWidget(QLabel("Plantillas de video", objectName="titulo_card"))
            self.l_plantillas = QLabel("Opcional: cada una sale como un video más, con sus cortes y su música.")
            self.l_plantillas.setStyleSheet("color:%s;" % TENUE)
            self.l_plantillas.setWordWrap(True)       # que no empuje los botones fuera de la ventana
            self.l_plantillas.setMinimumWidth(0)
            fila.addWidget(self.l_plantillas, 1)
            b = QPushButton("  Agregar plantilla", objectName="borde")
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip("Un video (Reel, TikTok, CapCut) se convierte en plantilla: se detectan sus cortes y se usa su "
                         "música. También puedes soltar el video sobre las tarjetas.")
            b.clicked.connect(self._elegir_plantilla)
            fila.addWidget(b)
            # (19-nov, la persona: «que no tenga tantas cosas que abrumen») cerrada hasta que se pide
            self.b_ver_pl = QPushButton("Ver plantillas", objectName="borde")
            self.b_ver_pl.setCursor(Qt.PointingHandCursor)
            self.b_ver_pl.clicked.connect(lambda: self._ver_plantillas(not self.cuerpo_pl.isVisible()))
            fila.addWidget(self.b_ver_pl)
            lay.addLayout(fila)
            self.cuerpo_pl = QWidget()
            lay_pl = QVBoxLayout(self.cuerpo_pl)
            lay_pl.setContentsMargins(0, 0, 0, 0)
            lay_pl.setSpacing(px(14))
            lay.addWidget(self.cuerpo_pl)
            # (19-nov, la persona: «deja opción de omitir texto para las plantillas»; «deja la opción para quitar
            # barridos de luz o transiciones: lo importante es que repliques tal cual la plantilla») lo extra, a elegir
            opciones = QHBoxLayout()
            opciones.setContentsMargins(px(14), 0, px(14), 0)
            opciones.setSpacing(px(18))
            self.ch_pl = {}
            for clave, txt, tip in (
                    ("plantillas_texto", "Título con los nombres",
                     "Al inicio de cada plantilla, los nombres en letra elegante (donde no tapen caras)."),
                    ("plantillas_destellos", "Destellos de luz",
                     "Donde la plantilla original tiene un destello blanco, uno suave. Apagado: corte seco."),
                    ("plantillas_fundidos", "Transiciones",
                     "Donde la plantilla original funde de una toma a otra, un fundido. Apagado: corte seco.")):
                l_op = QLabel(txt, objectName="fila_aj")
                ch = piezas.Interruptor("")
                ch.setChecked(self.est.get(clave, True) is not False)
                l_op.setToolTip(tip)
                ch.setToolTip(tip)
                ch.toggled.connect(lambda si, c=clave, n=txt: self._plantillas_opcion(c, n, si))
                self.ch_pl[clave] = ch
                opciones.addWidget(l_op)
                opciones.addWidget(ch)
                opciones.addSpacing(px(22))
            opciones.addStretch(1)
            nota = QLabel("Todo apagado: la plantilla tal cual, con sus cortes y su música.")
            nota.setStyleSheet("color:%s;" % TENUE)
            opciones.addWidget(nota)
            lay_pl.addLayout(opciones)
            self.plantillas = plantillas_ui.PlantillasRef()
            self.plantillas.cambio.connect(self._plantillas_elegidas)
            self.plantillas.soltado.connect(self._importar_plantillas)
            lay_pl.addWidget(self.plantillas)
            self.cuerpo_pl.setVisible(bool(self.est.get("plantillas_ref")))    # abierta solo si ya hay elegidas
            self.b_ver_pl.setText("Ocultar" if self.cuerpo_pl.isVisibleTo(tarjeta) else "Ver plantillas")
            QTimer.singleShot(0, self._cargar_plantillas)
            return tarjeta

        def _ver_plantillas(self, ver):
            import animacion
            self.cuerpo_pl.setVisible(ver)
            self.b_ver_pl.setText("Ocultar" if ver else "Ver plantillas")
            if ver:
                animacion.aparecer(self.cuerpo_pl)

        # (23-dic, mejora 2834, VISTO: al abrir por primera vez —o tras una actualización que las rehace— la página
        # Vertical decía «Suelta aquí un video», como si no hubiera ninguna, los minutos que tardan en prepararse)
        _pl_prepara = ""

        def _prepara_dice(self, m):
            """Una línea de la preparación de las automáticas (llega en su hilo): al registro y a la página Vertical."""
            registro.info(m)
            t = re.match(r"Plantilla automática «([^»]+)»: ([^(]+)", str(m))
            if t:
                que = re.sub(r"canción «mezcla_[^»]*»?", "su canción", t.group(2))       # (25-dic) sin nombres internos ni «.mp3»
                que = re.sub(r"\.(mp3|m4a|wav|flac|ogg|aac)(?=»)", "", que)
                self._pl_prepara = "%s: %s" % (motor.titulo_plantilla(t.group(1)), que.strip(" .…"))

        def _cargar_plantillas(self):
            def leer():
                import plantilla_ref
                candado = False
                try:                                # (7-dic) AUTOMATICO 1-3 y PLANTILLA 4, la primera vez (en este hilo)
                    import automaticas
                    # (21-dic, VISTO probando la página Vertical: cada vez que se abría la página salía OTRO proceso a
                    # preparar las automáticas mientras el de antes seguía, y chocaban en sus archivos) una a la vez:
                    # si ya hay una preparando, esta solo lee la lista
                    candado = automaticas.faltan() and _CANDADO_AUTOMATICAS.acquire(blocking=False)
                    if candado:
                        self._pl_prepara, self._pl_prepara_t0 = "Se eligen su música y sus cortes", time.time()
                        # (17-dic, mejora 2346, MEDIDO con un muestreo de todos los hilos) en este hilo, la IA del
                        # ritmo (musica_ia: ONNX) se quedaba con el candado de Python ~0,65 s al crear su sesión y la
                        # ventana se congelaba al abrir; en su proceso (trabajo_aparte, por debajo de lo normal), no
                        hecho = False
                        if _mejora(2346):
                            import trabajo_aparte
                            try:
                                hecho, _ = trabajo_aparte.correr_y_esperar("automaticas_preparar", {}, self._prepara_dice)
                            except RuntimeError as ex:      # el proceso falló: aquí, como antes
                                registro.info("Plantillas automáticas aparte: %s; van en este hilo." % ex)
                            except rutas.Detenido:          # cancelado o la ventana se cierra: la próxima vez
                                registro.info("Plantillas automáticas en pausa: se hacen la próxima vez.")
                                hecho = True
                        if not hecho:
                            automaticas.preparar(self._prepara_dice)
                        self._propias_t = None      # Tráilers vuelve a leer «Tus plantillas de tráiler» (PLANTILLA 4)
                except Exception as ex:
                    registro.info("Plantillas automáticas: %s" % ex)
                finally:
                    if candado:
                        _CANDADO_AUTOMATICAS.release()
                lista = plantilla_ref.lista()
                # (30-nov, MEDIDO: 61 ms en el hilo de la ventana al abrir) las portadas se decodifican AQUI (QImage
                # sirve fuera del hilo de la ventana); ella solo las convierte
                from PySide6.QtGui import QImage
                imgs = {}
                for d in lista or []:
                    ruta = os.path.join(d.get("carpeta", ""), "portada.jpg")
                    if d.get("nombre") and os.path.exists(ruta):
                        im = QImage(ruta)
                        if not im.isNull():
                            imgs[d["nombre"]] = im
                leer.imgs = imgs
                return lista

            def listo(res, error):
                self._pl_prepara = ""                # (mejora 2834)
                if error is None:
                    # (1.9.12, 26-nov, la persona, viendo 22 en el cuadro: «solo deben salir las 7 plantillas que ya
                    # vienen por default»; eligio «solo mostrar las 7») A la vista quedan PLANTILLA 1 a 7. Las demas
                    # (8 a 14 de fabrica y las que tenia agregadas) se OCULTAN una sola vez: sus nombres van al estado
                    # (plantillas_ocultas) y salen de las elegidas; no se borra ningun archivo. Lo que agregue desde
                    # ahora («Agregar plantilla») si se ve. Para traer una de vuelta: quitarla de plantillas_ocultas.
                    try:
                        est = motor.leer_estado()
                        import automaticas
                        if automaticas.esconder_viejas(est, res):      # (28-dic: nunca las automáticas ni las que subió)
                            motor.guardar_estado(est)
                        ocultas = set(est.get("plantillas_ocultas") or [])
                        res = [i for i in res or [] if i.get("nombre") not in ocultas]
                        self.est["plantillas_ref"] = [n for n in self.est.get("plantillas_ref") or []
                                                      if n not in ocultas]
                    except Exception as ex:
                        registro.info("Plantillas a la vista: %s" % ex)
                    # (8-dic, la persona: «solo quédate con automático 1-2-3… en las plantillas verticales») lo que
                    # quedó marcado de antes y ya no sale (plantilla_ref.escondida) se desmarca; nada se borra
                    try:
                        import plantilla_ref as _pr
                        if _pr.SOLO_AUTOMATICAS:
                            visibles = {i.get("nombre") for i in res or []}
                            est = motor.leer_estado()
                            quedan = [n for n in est.get("plantillas_ref") or [] if n in visibles]
                            if quedan != (est.get("plantillas_ref") or []):
                                est["plantillas_ref"] = quedan
                                motor.guardar_estado(est)
                            self.est["plantillas_ref"] = [n for n in self.est.get("plantillas_ref") or []
                                                          if n in visibles]
                    except Exception as ex:
                        registro.info("Plantillas verticales a la vista: %s" % ex)
                    # (1-dic, 1.9.29, la persona: «en la página vertical un botón de XV o boda») solo las de la
                    # categoria elegida (plantilla_ref.categoria; sin decirlo, de boda)
                    import plantilla_ref
                    cat = motor.categoria_plantillas(self.est)
                    # (7-dic) AUTOMATICO 1-3 (automaticas.py) salen en las dos
                    de_cat = lambda i, c: plantilla_ref.de_las_dos(i) or plantilla_ref.categoria(i) == c   # (24-dic: y las subidas)
                    self._pl_cuenta = {c: sum(1 for i in res or [] if de_cat(i, c)) for c in plantilla_ref.CATEGORIAS}
                    todas, res = list(res or []), [i for i in res or [] if de_cat(i, cat)]
                    # (24-dic) la que sube la persona, al frente de la baraja; la última, la primera
                    res.sort(key=lambda i: (0, -int(re.sub(r"\D", "", str(i.get("nombre"))) or 0)) if i.get("subida") else (1, 0))
                    self._pl_todas = todas                  # (3-dic) el cuadro del Inicio muestra Boda | XV años
                    self.plantillas.poner(res or [], getattr(leer, "imgs", None))
                    try:                            # (7-dic) AUTOMATICO 1-3 y TRAILER PLANTILLA 4 marcadas por defecto
                        import automaticas
                        est = motor.leer_estado()
                        if automaticas.marcar_por_defecto(est):
                            motor.guardar_estado(est)
                            for k in ("plantillas_ref", "plantillas_trailer", "automaticas_defecto"):
                                self.est[k] = est.get(k)
                    except Exception as ex:
                        registro.info("Automáticas por defecto: %s" % ex)
                    try:                            # (8-dic noche) horizontal: solo las automáticas (sin la 1, la 2
                        est = motor.leer_estado()   # ni las subidas: nada se borra, solo dejan de salir)
                        if motor.ordenar_horizontal(est):
                            motor.guardar_estado(est)
                        if motor.solo_plantillas_h():
                            for k in ("plantilla_base", "plantilla_trailer", "plantilla2_extra", "plantillas_trailer",
                                      "plantillas_largas"):
                                self.est[k] = est.get(k)
                    except Exception as ex:
                        registro.info("Horizontal en orden: %s" % ex)
                    # (1.8.5, la persona: «son 4 plantillas que deben estar seleccionadas por default») mientras la
                    # persona no elija, TODAS marcadas (y guardadas: el motor las lee del estado)
                    elegidas = self.est.get("plantillas_ref") or []
                    try:
                        est = motor.leer_estado()
                        if not est.get("plantillas_ref_persona"):
                            elegidas = [i.get("nombre") for i in todas if i.get("nombre")]   # de las dos categorias
                            if sorted(est.get("plantillas_ref") or []) != sorted(elegidas):
                                est["plantillas_ref"] = list(elegidas)
                                motor.guardar_estado(est)
                            self.est["plantillas_ref"] = list(elegidas)
                    except Exception as ex:
                        registro.info("Plantillas por defecto: %s" % ex)
                    self.plantillas.elegidas(elegidas)
                    self._refrescar_barra()
            qt_kit.correr_en_hilo(self, leer, listo, baja=True)

        def _plantillas_elegidas(self, nombres):
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est["plantillas_ref"] = self.est["plantillas_ref"] = list(nombres)
                est["plantillas_ref_persona"] = True          # (1.8.5) ya eligio: no se vuelven a marcar todas
                motor.guardar_estado(est)
            self._ya_se_ve("Listo: al armar también sale %s." % ", ".join(n.title().replace("Xv ", "XV ").replace("Automatico", "Automático" if _mejora(2833) else "Automatico")
                                                                          for n in nombres) if nombres
                         else "Listo: sin plantillas de video.")
            self._refrescar_barra()
            self._plan_al_dia()
            self._cargar_plan()                     # su pestaña en «Qué entra al video», con sus huecos

        def _plantillas_opcion(self, clave, nombre, si):
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est[clave] = self.est[clave] = bool(si)
                motor.guardar_estado(est)
            self._ya_se_ve("Listo: plantillas %s «%s»." % ("con" if si else "sin", nombre.lower()))

        def _elegir_plantilla(self):
            archivos, _ = QFileDialog.getOpenFileNames(self, "Videos para convertir en plantilla", os.path.expanduser("~"),
                                                       "Videos (*.mov *.mp4 *.m4v *.mkv *.avi *.webm)")
            if archivos:
                self._importar_plantillas(archivos)

        def _importar_plantillas(self, archivos):
            """Convierte los videos en plantillas LISTAS para armar (_preparar_plantillas: con sus pasos animados)."""

            def listo(res, error):
                if error is not None:
                    self._avisar("No se pudo convertir en plantilla: %s" % error, "warn")
                    return
                self._avisar("Lista%s: %s." % ("" if len(res) == 1 else "s", ", ".join(n.title() for n in res)))
                try:                                   # (1-dic, 1.9.29) entra en la categoria que se esta viendo
                    import plantilla_ref
                    cat = motor.categoria_plantillas(self.est)
                    for n in res or []:
                        plantilla_ref.poner_categoria(n, cat)
                except Exception as ex:
                    registro.info("No se puso la categoria de la plantilla nueva: %s" % ex)
                try:                                   # (1.8.5) la que se agrega sale marcada
                    with motor._CANDADO_ESTADO:
                        est = motor.leer_estado()
                        est["plantillas_ref"] = sorted(set(est.get("plantillas_ref") or []) | set(res))
                        self.est["plantillas_ref"] = est["plantillas_ref"]
                        motor.guardar_estado(est)
                except Exception as ex:
                    registro.info("No se marco la plantilla nueva: %s" % ex)
                self._cargar_plantillas()
            self._preparar_plantillas(archivos, None, listo)

        def _tomas_cambiadas(self):
            """El slider «Cuántas tomas»: al estado (build_trailers.factor_planos) y el plan se rehace."""
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est["tomas_ritmo"] = self.est["tomas_ritmo"] = int(self.s_tomas.value())
                motor.guardar_estado(est)
            self._cargar_plan()

        def _plan_reordenado(self, clave, ids):
            """La persona arrastro una toma a otro lugar (o pidio el orden del programa): al estado y el plan se rehace."""
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                orden = dict(est.get("orden_planos") or {})
                if ids:
                    orden[clave] = ids
                else:
                    orden.pop(clave, None)
                est["orden_planos"] = self.est["orden_planos"] = orden
                motor.guardar_estado(est)
            self._ya_se_ve("Listo: el %s va en el orden que pusiste." % clave.replace("V ", "vertical ").replace("min", " min")
                         if ids else "Listo: vuelve al orden del programa.")
            self._cargar_plan()

        def _traer_minis(self, pedidos):
            """Miniaturas de la Línea del día, en un hilo (miniaturas.py); se pintan a medida que llegan."""
            import miniaturas

            def listo(res, error):
                if error is None and res:
                    self.linea.poner_minis({r: QPixmap(j) for r, j in res.items()})
            qt_kit.correr_en_hilo(self, lambda: miniaturas.varias(pedidos), listo, baja=True)

        def _minis_pila(self, tipo, items):
            import miniaturas
            pedidos = [(i["ruta"], i["tipo"], None) for i in items]

            def listo(res, error):
                if error is None and res:
                    self.pilas[tipo].poner([QPixmap(res[r]) for r, _, _ in pedidos if r in res])
            qt_kit.correr_en_hilo(self, lambda: miniaturas.varias(pedidos), listo, baja=True)

        def _foto_vista(self, items):
            """La mejor foto de la persona festejada (o la mas nitida) de fondo en la vista previa de Textos."""
            fotos = [i for i in items if i["tipo"] == "foto" and i.get("ruta") and not i.get("descartar")]
            if not fotos:
                return

            def puntaje(i):
                ia = i.get("ia") or {}
                et = set(ia.get("etiquetas") or [])
                return (2 if et & {"festejada", "novia", "novios"} else 0) + (1 if i.get("prota") else 0) + \
                    (0 if ia.get("util") is False else 1), -abs(hash(i["nombre"])) % 7
            ruta = max(fotos, key=puntaje)["ruta"]

            def leer():
                r = QImageReader(ruta)
                r.setAutoTransform(True)                 # la orientacion EXIF del celular
                tam = r.size()
                if tam.isValid() and tam.width() > 1600:
                    r.setScaledSize(tam.scaled(1600, 1600, Qt.KeepAspectRatio))
                return r.read()

            def listo(img, error):
                if error is None and img is not None and not img.isNull():
                    self.vista.poner_fondo(QPixmap.fromImage(img))
            qt_kit.correr_en_hilo(self, leer, listo, baja=True)

        def _pagina_material(self):
            import linea_dia
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(piezas.px(18), piezas.px(14), piezas.px(18), piezas.px(10))
            v.setSpacing(piezas.px(30))
            cab = QHBoxLayout()
            cab.setSpacing(piezas.px(12))
            px = piezas.px
            raya = QFrame()
            raya.setFixedSize(px(8), px(58))
            raya.setStyleSheet("background: #E2B04F; border-radius: 2px;")
            cab.addWidget(raya)
            cab.addSpacing(px(14))
            tit = QLabel("Material del evento", objectName="titulo_pag")
            cab.addWidget(tit)
            cab.addStretch(1)
            self.l_copia = QLabel("")
            self.l_copia.setWordWrap(False)
            self.l_copia.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.l_copia.setStyleSheet("color:%s;" % TENUE)
            cab.addWidget(self.l_copia)
            self.b_agregar = QPushButton("  Agregar carpeta", objectName="boton_verde")     # aire entre icono y texto
            self.b_agregar.setIcon(piezas.qicono("carpeta", "#FFFFFF", px(46)))
            self.b_agregar.setIconSize(QSize(px(46), px(46)))
            self.b_agregar.setCursor(Qt.PointingHandCursor)
            self.b_agregar.setToolTip("Elige la carpeta del evento: se usa donde está (no se copia). "
                                      "También puedes arrastrarla a la ventana.")
            self.b_agregar.clicked.connect(self._agregar_carpeta)
            cab.addWidget(self.b_agregar)
            v.addLayout(cab)
            fila = QHBoxLayout()
            fila.setSpacing(piezas.px(30))
            self.tarjetas, self.pilas = {}, {}
            fila.addWidget(self._tarjeta_carpeta("foto", "Fotos", "Se usan 8 para los destellos de la intro: "
                                                 "pon al menos 8 (mejor muchas: el programa elige las más nítidas "
                                                 "y no repite fotos de una ráfaga)."))
            fila.addWidget(self._tarjeta_carpeta("video", "Videos", "Videos de cámara y celular de todo el evento: "
                                                 "maquillaje, iglesia y fiesta."))
            fila.addWidget(self._tarjeta_carpeta("dron", "Dron", "Tomas aéreas (opcional). Abren el tráiler "
                                                 "y las versiones largas."))
            v.addLayout(fila)
            # lo que ya se hizo con el material: medido, visto por la IA, escuchado por el oido
            fila_e = QHBoxLayout()
            fila_e.setSpacing(8)
            self.chips_estado = {}
            fila_e.setSpacing(px(24))
            for clave in ("medido", "ia", "oido"):
                ch = piezas.Chip("", "check_lleno", "#F2F4F5", nombre="chip_ok", lado=36)
                ch.setCursor(Qt.ArrowCursor)
                ch.setProperty("tipo", "ok")
                ch.hide()
                fila_e.addWidget(ch)
                self.chips_estado[clave] = ch
            fila_e.addStretch(1)
            self.b_analizar = QPushButton("Analizar ahora", objectName="borde")
            self.b_analizar.setCursor(Qt.PointingHandCursor)
            self.b_analizar.setToolTip("Revisa hora, nitidez, luz, color y audio de cada archivo y los ordena por "
                                       "momento. Lo ya analizado no se repite: después el botón de Inicio va directo.")
            self.b_analizar.clicked.connect(self._analizar_ahora)
            fila_e.addWidget(self.b_analizar)
            v.addLayout(fila_e)
            # (19-nov) las plantillas de referencia tienen su pagina (_pagina_plantillas)
            # --- la linea del dia (el analisis)
            org = QFrame(objectName="vidrio")
            go = QVBoxLayout(org)
            go.setContentsMargins(px(24), px(26), px(24), px(26))
            go.setSpacing(px(14))
            fila_t = QHBoxLayout()
            fila_t.setContentsMargins(px(14), 0, px(14), 0)
            fila_t.setSpacing(px(26))
            ic = QLabel()
            ic.setPixmap(piezas.icono("pelicula", piezas.ORO, px(54)))
            fila_t.addWidget(ic)
            t2 = QLabel("Qué entra al video", objectName="titulo_card")
            fila_t.addWidget(t2)
            self.l_org = QLabel("")
            self.l_org.setStyleSheet("color:%s;" % TENUE)
            self.l_org.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            fila_t.addWidget(self.l_org, 1)
            go.addLayout(fila_t)
            self.linea = linea_dia.LineaDia()
            self.linea.limites_cambiados.connect(self._limites_cambiados)
            self.linea.cuentas_vivas.connect(self._pintar_cuentas)
            self.linea.pide_minis.connect(self._traer_minis)
            self.linea.toma_movida.connect(self._toma_movida)
            # (18-nov, la persona: «línea del día no entiendo qué hace... rediseña para que sea algo útil de verdad»; eligio
            # la propuesta A) en su lugar, «Qué entra al video»: el plan de la version elegida plano por plano y lo que
            # queda fuera con su motivo (plan_video.py). La linea sigue existiendo, sin verse (lo que la usa no cambia).
            self.linea.hide()
            import plan_video
            self.VERS_PLAN = [("1min", "1 min"), ("3min", "3 min"), ("15min", "15 min"), ("30min", "30 min"),
                              ("V 1min", "Vertical 1 min"), ("V 3min", "Vertical 3 min")]
            # (19-nov) + una pestaña por plantilla de video elegida (sus huecos, uno por corte): se nombran al cargar
            self.VERS_PLAN += [("__plantilla%d" % k, "Plantilla") for k in range(6)]
            self.seg_plan = piezas.Pastillas([t for _, t in self.VERS_PLAN], 0, nombre="pill_tipo", espacio=10)
            for b in self.seg_plan.botones[4:]:     # (19-nov) verticales y plantillas: solo cuando el plan las trae
                b.hide()                            # (las 12 a la vez ensanchaban la pagina mas que la ventana)
            fila_p = QHBoxLayout()
            fila_p.setContentsMargins(px(14), 0, px(14), 0)
            fila_p.addWidget(self.seg_plan)
            fila_p.addStretch(1)
            # (18-nov, la persona: «que exista un slider para decir cuántas tomas, ya que hay muchas tomas y estresa»)
            # pocas = planos mas largos; el plan se rehace al soltar (build_trailers.factor_planos)
            fila_p.addWidget(QLabel("Cuántas tomas", objectName="fila_aj"))
            fila_p.addSpacing(px(14))
            fila_p.addWidget(QLabel("Pocas", objectName="nota_t"))
            self.s_tomas = QSlider(Qt.Horizontal)
            self.s_tomas.setRange(0, 100)
            self.s_tomas.setValue(int(self.est.get("tomas_ritmo", 50)))
            self.s_tomas.setMinimumWidth(px(220))
            self.s_tomas.setToolTip("Pocas: planos más largos y tranquilos. Muchas: más cortes. Los cortes siguen el "
                                    "ritmo de la música. El plan de arriba se rehace al soltar.")
            self._t_tomas = QTimer(self, singleShot=True, interval=350)
            self._t_tomas.timeout.connect(self._tomas_cambiadas)
            self.s_tomas.valueChanged.connect(lambda _v: self._t_tomas.start())
            fila_p.addWidget(self.s_tomas)
            fila_p.addWidget(QLabel("Muchas", objectName="nota_t"))
            go.addLayout(fila_p)
            self.plan_v = plan_video.PlanVideo()
            self.seg_plan.cambio.connect(lambda i: self.plan_v.elegir(self.VERS_PLAN[i][0]))
            self.plan_v.pide_minis.connect(self._minis_plan)
            self.plan_v.decidida.connect(self._toma_decidida)
            self.plan_v.reordenada.connect(self._plan_reordenado)
            go.addWidget(self.plan_v, 1)
            self.l_momentos = {}
            self.l_avisos = QLabel("")
            self.l_avisos.setWordWrap(True)
            self.l_avisos.setTextFormat(Qt.RichText)
            self.l_avisos.setStyleSheet("color:%s; font-size: 12px;" % AMBAR)
            go.addWidget(self.l_avisos)
            fila_a = QHBoxLayout()
            fila_a.setContentsMargins(px(14), 0, px(14), 0)
            fila_a.setSpacing(px(20))
            ic2 = QLabel()
            ic2.setPixmap(piezas.icono("info", "#AFC0C4", px(40)))
            fila_a.addWidget(ic2)
            ayuda = QLabel("Clic en una toma para quitarla del video o para usarla de todos modos", objectName="ayuda_t")
            ayuda.setToolTip("Lo que decidas a mano se respeta en el próximo armado. Las fotos de la intro las elige "
                             "el programa.")
            fila_a.addWidget(ayuda, 1)
            go.addLayout(fila_a)
            self._ayuda_plan = (ic2, ayuda)
            self._ayuda_plan_a_la_vista()
            v.addWidget(org, 1)
            self.analisis = None
            return w

        def _ayuda_plan_a_la_vista(self):
            """(15-dic, mejora 2206, VISTO en las capturas: «Clic en una toma para quitarla…» salía debajo del aviso
            «Cuando el material esté analizado…», sin ninguna toma que tocar) la ayuda solo con tomas en el plan."""
            hay = bool((self.plan_v.datos or {}).get("versiones")) or not _mejora(2206)
            for x in getattr(self, "_ayuda_plan", ()):
                x.setVisible(hay)

        # ============================================================== organizacion (analisis del material)
        def _cargar_organizacion(self):
            """Pinta el ultimo analisis guardado y dice si sigue al dia con lo que hay en 1 MATERIAL."""
            import analizar_material as am

            def leer():
                ult = am.leer_ultimo()
                return ult, bool(ult.get("items")) and ult.get("huella") == am.huella(rutas.BASE), am.no_compatibles()
            qt_kit.correr_en_hilo(self, leer, lambda r, e: self._pintar_organizacion(*r) if r else None)

        def _pintar_organizacion(self, res, al_dia, raros=()):
            import linea_dia
            items = res.get("items") or []
            self.linea.poner(items, res.get("fecha"), res.get("momentos"))
            self.linea.editable = bool(items) and self.trabajo is None and self.analisis is None
            nota_raros = ""
            if raros:
                nota_raros = "%d archivo%s no se usa%s (formato no compatible o vacío): %s" % (
                    len(raros), "s" if len(raros) > 1 else "", "n" if len(raros) > 1 else "",
                    ", ".join("%s/%s" % c for c in raros[:3]) + ("…" if len(raros) > 3 else ""))
            if not items:
                self.l_org.setText("todavía sin analizar")
                self.b_analizar.setText("Analizar ahora")
                self.b_analizar.show()
                for ch in self.chips_estado.values():
                    ch.hide()
                self.l_avisos.setText(nota_raros)
                return
            # (1.6.0) los chips de lo hecho, las miniaturas de las tarjetas y la foto de la vista previa
            videos = [i for i in items if i["tipo"] != "foto"]
            con_ia = sum(1 for i in videos if (i.get("ia") or {}).get("escena") or (i.get("ia") or {}).get("instantes"))
            con_audio = [i for i in videos if i.get("audio_pista", True) is not False]
            con_oido = sum(1 for i in con_audio if (i.get("oido") or {}).get("paso"))
            chs = self.chips_estado
            chs["medido"].setText("Medido" if al_dia else "Hay material nuevo")
            repulir(chs["medido"], tipo="ok" if al_dia else "falta")
            chs["ia"].setText("IA %d/%d" % (con_ia, len(videos)))
            chs["oido"].setText("Oído %d/%d" % (con_oido, len(con_audio)))
            for clave, ch in chs.items():
                ch.setVisible(clave != "oido" or con_oido > 0)
            self.b_analizar.setVisible(not al_dia)
            for tipo in ("foto", "video", "dron"):
                cand = [i for i in items if i["tipo"] == tipo and i.get("ruta")]
                if cand:
                    self._minis_pila(tipo, [cand[int(len(cand) * f)] for f in (0.15, 0.5, 0.85)] if len(cand) > 3
                                     else cand)
            self._foto_vista(items)
            self._cargar_plan()
            try:
                import datetime as _dt
                f = _dt.date.fromisoformat(res["fecha"])
                dias = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
                meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                         "octubre", "noviembre", "diciembre")
                fecha = "%s %d de %s de %d" % (dias[f.weekday()], f.day, meses[f.month - 1], f.year)
            except Exception:
                fecha = res.get("fecha") or ""
            camaras = res.get("camaras") or []
            self.l_org.setText("%s  ·  %d archivos  ·  %d cámara%s" % (
                fecha, len(items), len(camaras), "" if len(camaras) == 1 else "s"))
            self.b_analizar.setText("Analizar lo nuevo")
            self._fecha_material = res.get("fecha")
            self._pintar_cuentas(self.linea.cuentas())
            av = list(res.get("avisos") or [])
            if nota_raros:
                av.append(nota_raros)
            vert = sum(1 for i in items if i["tipo"] != "foto" and not i.get("horizontal", True))
            if vert:                     # ya no quedan fuera: entran al horizontal y son los del formato vertical
                varios = vert > 1
                if self.ch_vert.isChecked():
                    av.append("%d video%s vertical%s (celular parado): entra%s entero%s al video horizontal, con los "
                              "lados desenfocados, y %s del formato VERTICAL." % (
                                  vert, "s" if varios else "", "es" if varios else "", "n" if varios else "",
                                  "s" if varios else "", "son los" if varios else "es el"))
                else:
                    av.append("%d video%s vertical%s (celular parado): fuera del video horizontal (lo apagaste en "
                              "Ajustes); %s del formato VERTICAL." % (
                                  vert, "s" if varios else "", "es" if varios else "", "son los" if varios else "es el"))
            for mom in linea_dia.MOMENTOS:
                if not any(i["tipo"] != "foto" and i.get("momento") == mom and not i.get("descartar") for i in items):
                    av.append("%s no tiene videos: esa parte se llena con material de todo el evento." %
                              linea_dia.NOMBRE[mom])
            self.l_avisos.setText("<br>".join(a.replace("&", "&amp;").replace("<", "&lt;") for a in av[:6]))

        def _pintar_cuentas(self, cuentas):
            import linea_dia
            for mom, l in self.l_momentos.items():
                fotos, vids, mins = cuentas.get(mom, (0, 0, 0.0))
                l.setText("<span style='color:%s; font-weight:800;'>●  %s</span><br>"
                          "<span style='color:#EAF2F0;'>%d fotos · %d videos · %.0f min</span>" % (
                              linea_dia.COLOR[mom].name(), linea_dia.NOMBRE[mom], fotos, vids, mins))

        def _analizar_ahora(self):
            if self.trabajo is not None or self.analisis is not None:
                return
            if self.copia is not None:
                self._avisar("Espera a que termine de copiar el material.", "warn")
                return
            import analizar_material as am
            self.analisis = True
            self.linea.editable = False
            self.b_analizar.setEnabled(False)
            self.b_analizar.setText("Analizando…")
            self._avisar("Analizando el material (la primera vez tarda unos minutos; después ▶ va directo)…")
            ultima = {"t": ""}

            def log(m):
                ultima["t"] = str(m)
                registro.info(m)

            def correr():
                if not motor.CANDADO.acquire(timeout=1):
                    raise RuntimeError("ya hay un trabajo en marcha")
                try:
                    import trabajo_aparte            # (30-nov) en su proceso: la ventana no se traba mientras analiza
                    hecho, res = trabajo_aparte.correr_y_esperar("analizar_aparte", {}, log)
                    if hecho:
                        return res
                    registro.info("Análisis aparte no disponible (%s): va en un hilo, como antes." % res)
                    return am.analizar(rutas.BASE, log=log)
                finally:
                    motor.CANDADO.release()
            self.t_analisis = QTimer(self)
            self.t_analisis.timeout.connect(lambda: self.l_org.setText("  ·  " + ultima["t"][:90]) if ultima["t"] else None)
            self.t_analisis.start(400)
            qt_kit.correr_en_hilo(self, correr, self._fin_analisis)

        def _fin_analisis(self, res, error):
            self.t_analisis.stop()
            self.analisis = None
            self.b_analizar.setEnabled(True)
            if error is not None:
                self._avisar("No se pudo analizar: %s" % error, "error")
                self._cargar_organizacion()
                return
            self._avisar("Material analizado y ordenado por momento.")
            self._cargar_organizacion()

        def _toma_movida(self, nombre, momento):
            """(1.6.0) En la Linea del dia se arrastro una toma a otro carril: queda como excepcion a mano
            (CLASIFICACION «archivos») y se reordena (rapido: no se vuelve a medir)."""
            import analizar_material as am
            import linea_dia
            self.linea.editable = False

            def correr():
                am.guardar_excepcion(nombre, momento)
                return am.reclasificar(rutas.BASE, log=registro.info)

            def listo(res, error):
                if error is not None:
                    self._avisar("No pude mover la toma: %s" % error, "error")
                else:
                    self._avisar("Listo: «%s» va ahora en %s. Se usa en el próximo armado." % (
                        nombre, linea_dia.NOMBRE.get(momento, momento)))
                self._cargar_organizacion()
            qt_kit.correr_en_hilo(self, correr, listo)

        def _limites_cambiados(self, limites):
            import analizar_material as am
            self.linea.editable = False

            def correr():
                am.guardar_momentos(limites)
                return am.reclasificar(rutas.BASE, log=registro.info)

            def listo(res, error):
                if error is not None:
                    self._avisar("No pude guardar los límites: %s" % error, "error")
                else:
                    self._avisar("Listo: iglesia %s · fiesta %s. Se usa en el próximo ▶." % (
                        limites.get("IGLESIA", "?"), limites.get("FIESTA", "?")))
                self._cargar_organizacion()
            qt_kit.correr_en_hilo(self, correr, listo)

        def _pagina_textos(self):
            # (1.6.0, el diseño de Higgsfield) a la izquierda el formulario; a la derecha la vista previa en vivo
            px = piezas.px
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(px(0), px(40), px(4), px(20))
            cuerpo = QHBoxLayout()
            cuerpo.setSpacing(px(24))
            caja = QFrame(objectName="vidrio")
            g = QVBoxLayout(caja)
            g.setContentsMargins(px(26), px(62), px(36), px(40))
            g.setSpacing(px(22))
            self.c_tipo = QComboBox(caja)            # el valor (lo leen motor y el estado); se elige con self.seg_tipo
            for clave, texto in TIPOS:
                self.c_tipo.addItem(texto, clave)
            actual = next((k for k, (c, _) in enumerate(TIPOS) if c == self.est.get("tipo_evento", "xv")), 0)
            self.c_tipo.setCurrentIndex(actual)
            self.c_tipo.hide()
            l_tipo = QLabel("Tipo de evento", objectName="etq_campo")
            l_tipo.setContentsMargins(px(26), 0, 0, 0)
            l_tipo.setToolTip("Los capítulos, frases y el «gracias» cambian solos según el tipo de evento.")
            g.addWidget(l_tipo)
            self.seg_tipo = piezas.Pastillas([t for _, t in TIPOS], actual, nombre="pill_tipo", espacio=10)
            self.seg_tipo.cambio.connect(self.c_tipo.setCurrentIndex)
            g.addWidget(self.seg_tipo)
            g.addSpacing(px(70))
            self.e_nombre = QLineEdit(self.est.get("nombre_xv", ""))
            self.e_nombre.setPlaceholderText("Valeria  ·  K & R")
            self.e_frase = QLineEdit(self.est.get("frase", ""))
            self.e_frase.setPlaceholderText("Vacío = la del tipo de evento")
            self.e_fecha = QLineEdit(self.est.get("fecha_lugar", ""))
            self.e_fecha.setPlaceholderText("Vacío = la fecha del material")
            # (2-dic, la persona: «siempre se borra el nombre del evento… no recuerda nada») el nombre, la frase, la
            # tarjeta y el tipo se guardaban SOLO al pulsar ▶: si el programa se cerraba antes (o lo cerraba una
            # actualización) se perdían. Ahora se guardan al escribir (1 s después de la última tecla, en un hilo)
            self._reloj_datos = QTimer(self)
            self._reloj_datos.setSingleShot(True)
            self._reloj_datos.setInterval(1000)
            self._reloj_datos.timeout.connect(self._guardar_datos_evento)
            for _w in (self.e_nombre, self.e_frase, self.e_fecha):
                _w.textChanged.connect(lambda *_: self._reloj_datos.start())
                _w.editingFinished.connect(self._guardar_datos_evento)
            self.c_tipo.currentIndexChanged.connect(lambda *_: self._reloj_datos.start())
            for etq, wid in (("Nombres", self.e_nombre), ("Frase bajo el nombre", self.e_frase),
                             ("Tarjeta final", self.e_fecha)):
                l = QLabel(etq, objectName="etq_campo")
                l.setContentsMargins(px(22), 0, 0, 0)
                g.addWidget(l)
                wid.setContentsMargins(px(14), 0, 0, 0)
                g.addWidget(wid)
                g.addSpacing(px(50))
            g.addStretch(1)
            cuerpo.addWidget(caja, 33)
            caja2 = QFrame(objectName="vidrio")
            g2 = QVBoxLayout(caja2)
            g2.setContentsMargins(px(10), px(20), px(10), px(30))
            g2.setSpacing(px(36))
            self.vista = piezas.VistaTitulo(rutas.FUENTES)
            fondo = os.path.join(rutas.RECURSOS, "fondo_titulo.jpg")      # (Higgsfield) hasta que haya fotos del evento
            if os.path.isfile(fondo):
                self.vista.poner_fondo(QPixmap(fondo))
            g2.addWidget(self.vista)
            self.seg_vista = piezas.Pastillas(["Título", "Capítulo", "Gracias", "Tarjeta final"], 0,
                                              nombre="pill_vista", espacio=16, estirar=True)
            self.seg_vista.cambio.connect(self._pintar_vista)
            fila_s = QHBoxLayout()
            fila_s.setContentsMargins(px(20), 0, px(20), 0)     # (18-nov) con 105 la pagina no cabia y salia cortada
            fila_s.addWidget(self.seg_vista, 1)
            g2.addLayout(fila_s)
            pie = QLabel("Vista previa en vivo", objectName="nota_t")
            pie.setAlignment(Qt.AlignCenter)
            g2.addWidget(pie)
            g2.addStretch(1)
            cuerpo.addWidget(caja2, 67)
            v.addLayout(cuerpo)
            v.addStretch(1)
            for wid in (self.e_nombre, self.e_frase, self.e_fecha):
                wid.textChanged.connect(self._pintar_evento)
                wid.textChanged.connect(self._pintar_vista)
            self.c_tipo.currentIndexChanged.connect(self._pintar_evento)
            self.c_tipo.currentIndexChanged.connect(self._pintar_vista)
            self.c_tipo.currentIndexChanged.connect(self.seg_tipo.poner)   # si otro lado cambia el tipo
            self.c_tipo.currentIndexChanged.connect(self._musica_del_tipo)  # (1.9.3) su musica
            self._pintar_vista()
            return w

        def _pintar_vista(self, *_):
            """La vista previa del titulo con lo escrito (o lo que el tipo de evento pone solo)."""
            if not hasattr(self, "vista"):
                return
            if not hasattr(self, "_perfiles"):
                try:
                    self._perfiles = motor.cargar_perfiles()
                except Exception:
                    self._perfiles = {}
            perfil = self._perfiles.get(self.c_tipo.currentData() or "xv") or {}
            caps = perfil.get("capitulos") or {}          # {MOMENTO: ["Los preparativos", "Capítulo I"], ...}
            primero = next(iter(caps.values()), []) if isinstance(caps, dict) else caps
            if isinstance(primero, (list, tuple)):
                cap, cap_n = (list(primero) + ["", ""])[:2]
            else:
                cap, cap_n = str(primero or ""), ""
            cap, cap_n = str(cap or "Los preparativos"), str(cap_n or "Capítulo I")
            fecha = self.e_fecha.text().strip()
            if not fecha and getattr(self, "_fecha_material", None):
                f = str(self._fecha_material)
                fecha = "%s · %s · %s" % (f[8:10], f[5:7], f[:4]) if len(f) >= 10 else f
            self.vista.poner(["titulo", "capitulo", "gracias", "final"][max(0, self.seg_vista.actual())],
                             nombre=self.e_nombre.text().strip() or "Valeria",
                             frase=self.e_frase.text().strip() or perfil.get("titulo") or "",
                             capitulo=cap, capitulo_n=cap_n,
                             gracias=perfil.get("gracias") or "", fecha=fecha)

        def _pintar_ruido_dv(self, info=None):
            info = info if info is not None else motor.estado_ruido_davinci()
            if info.get("hay"):
                vio = ", ".join(info.get("de_ruido") or [])
                self.l_ruido_dv.setText("Ruido de DaVinci: el del clip «%s»" % info.get("clip", "?"))
                self.l_ruido_dv.setToolTip("Guardado el %s del clip «%s»%s. Se aplica a todas las tomas al armar." % (
                    info.get("fecha", "?"), info.get("clip", "?"),
                    " (%s)" % vio if vio else " (ojo: en ese clip no vi reducción de ruido)"))
            else:
                self.l_ruido_dv.setText("Ruido de DaVinci: el del programa")
                self.l_ruido_dv.setToolTip("Sin guardar: las tomas usan el filtro del programa. Para usar el de "
                                           "DaVinci, déjalo a tu gusto en un clip (página Color) y guárdalo aquí.")
            self.b_ruido_quitar.setVisible(bool(info.get("hay")))

        def _guardar_ruido_dv(self):
            if self.trabajo is not None:
                self._avisar("Espera a que termine el trabajo en curso para guardar el ruido de DaVinci.", "warn")
                return
            self.b_ruido_dv.setEnabled(False)
            self.l_ruido_dv.setText("Leyendo el clip que DaVinci tiene bajo el cursor…")

            def listo(info, error):
                self.b_ruido_dv.setEnabled(True)
                if error is not None:
                    registro.error("Ruido de DaVinci: %s" % error)
                    self._pintar_ruido_dv()
                    self._avisar("No se pudo guardar el ruido de DaVinci: %s" % error, "error")
                    return
                self._pintar_ruido_dv(info)
                if info.get("de_ruido"):
                    self._avisar("Ruido de DaVinci guardado. Vuelve a armar para que se aplique a todas las tomas.", "ok")
                else:
                    self._avisar("Guardé el clip, pero no vi reducción de ruido en él. Revisa que el cursor de DaVinci "
                                 "esté sobre el clip correcto y vuelve a guardar.", "warn")
            qt_kit.correr_en_hilo(self, lambda: motor.capturar_ruido_davinci(registro.info), listo)

        def _quitar_ruido_dv(self):
            self._pintar_ruido_dv(motor.quitar_ruido_davinci())
            self._avisar("Ruido de DaVinci quitado: las tomas vuelven a usar el filtro del programa al armar.", "info")

        def _estilos_musica(self):
            """Las carpetas de estilo de la musica original («1 CINE LATINO»...), o [] si el programa no la trae."""
            d = os.path.join(rutas.RECURSOS, "musica")
            try:
                return sorted(n for n in os.listdir(d) if n[:1].isdigit() and os.path.isdir(os.path.join(d, n)))
            except OSError:
                return []

        def _estilo_musica(self):
            """Lo elegido en Ajustes > Sonido > Música: el nombre del estilo o «PLANTILLA»."""
            seg = getattr(self, "seg_musica", None)
            if seg is None:
                return self.est.get("musica_estilo", "")
            i = seg.actual() - 1                 # 0 = Auto (el del tipo de evento); el ultimo = Plantilla
            if i < 0:
                return "AUTO"
            return self.estilos_musica[i].lstrip("0123456789 ") if i < len(self.estilos_musica) else "PLANTILLA"

        def _intro_tipo(self):
            seg = getattr(self, "seg_intro", None)
            return self.intros[seg.actual()] if seg is not None and 0 <= seg.actual() < len(self.intros) \
                else self.est.get("intro_tipo", "zoom")

        def _guardar_musica(self):
            """Guarda al momento lo elegido en Ajustes > Sonido (música e intro): el armado lo lee del estado."""
            if getattr(self, "_poniendo_musica", False):
                return                               # (lo puso el cambio de tipo de evento, no la persona)
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                # (1.9.3) por tipo de evento: lo elegido para un XV no suena en una boda (musica_propia.estilo_guardado)
                por = dict(est.get("musica_estilo_tipo") or {})
                if not por and est.get("musica_estilo_persona") and est.get("musica_estilo"):
                    por["xv"] = est["musica_estilo"]       # lo elegido antes de 1.9.3 queda para XV
                por[self._tipo_musica()] = self._estilo_musica()
                est["musica_estilo_tipo"] = self.est["musica_estilo_tipo"] = por
                est["musica_estilo"] = self.est["musica_estilo"] = self._estilo_musica()
                est["musica_estilo_persona"] = self.est["musica_estilo_persona"] = True   # (1.8.5) ya eligio
                est["intro_tipo"] = self.est["intro_tipo"] = self._intro_tipo()
                motor.guardar_estado(est)

        def _tipo_musica(self):
            c = getattr(self, "c_tipo", None)
            return str((c.currentData() if c is not None else None) or self.est.get("tipo_evento") or "xv").lower()

        def _musica_del_tipo(self, *_):
            """(1.9.3) Al cambiar el tipo de evento, Ajustes > Música muestra lo elegido para ESE tipo."""
            seg = getattr(self, "seg_musica", None)
            if seg is None:
                return
            import musica_propia
            quiero = (musica_propia.estilo_guardado(self.est, self._tipo_musica()) or ESTILO_DEFECTO).upper()
            i = next((k + 1 for k, n in enumerate(self.estilos_musica) if quiero in n.upper()),
                     len(self.estilos_musica) + 1 if quiero == "PLANTILLA" else 0)
            self._poniendo_musica = True
            try:
                seg.poner(i)
            finally:
                self._poniendo_musica = False

        def _pagina_ajustes(self):
            """(1.6.0) IGUAL a la maqueta (docs/capturas/propuesta_4_ajustes.png): el bodegon de fondo
            (recursos/ajustes_bodegon.png, recortado y vivo sobre el cielo) y las tarjetas Video, Sonido, Inteligencia, Disco
            y Programa. Lo que no esta en la maqueta (armar solo al soltar, ruido de DaVinci, carpetas, nombres
            originales) va en el menu del logo (_menu_mas)."""
            px = piezas.px
            # (26-nov, la persona, con una captura del bodegón: «elimina esto») el bodegón (claqueta, cámara, rosa, tiara
            # y anillos) ya no se pinta en Ajustes: FondoPagina sin imagen no dibuja nada ni abre su video
            w = piezas.FondoPagina("")
            v = QHBoxLayout(w)
            # (1.9.12) sin el bodegon, las tarjetas van CENTRADAS (antes dejaban a la izquierda el hueco del bodegon)
            v.setContentsMargins(px(30), px(40), px(30), px(20))
            v.setSpacing(0)
            v.addStretch(10)
            der = QVBoxLayout()
            der.setSpacing(px(40))
            # (18-nov, la persona: «hay incoherencias») las tarjetas en UNA rejilla de 6 columnas (19-nov: la de
            # «Más opciones»): Video y Voz arriba, del mismo alto; las tres de abajo iguales y alineadas
            # --- Video
            tv, lv = piezas.tarjeta("Video", "video")
            # (2-dic, la persona: «dejarlo activo siempre y elimínalo») siempre se renderiza al terminar: ya no hay
            # interruptor en Ajustes (este queda solo por dentro, siempre encendido; un «no» guardado antes no vale)
            self.ch_render = piezas.Interruptor("")
            self.ch_render.setChecked(True)
            self.ch_igualar = piezas.Interruptor("")
            self.ch_igualar.setChecked(self.est.get("igualar", True))
            self.ch_igualar.setToolTip("Igualar luz y balance de blancos de cada toma.")
            # (1.9.28, PROBADO con un recorrido de la ventana: estos tres se veian cambiar pero no se guardaban hasta el
            # proximo armado; al cerrar el programa volvian) se guardan al momento, como los demas
            for _ch, _clave in ((self.ch_igualar, "igualar"),):
                _ch.toggled.connect(lambda si, k=_clave: self._guardar_clave(k, bool(si)))
            self.ch_igualar.toggled.connect(self._igualar_en_davinci)
            self.ch_vert = piezas.Interruptor("")
            self.ch_vert.setChecked(bool(self.est.get("usar_verticales", True)))
            self.ch_vert.toggled.connect(lambda si: self._guardar_clave("usar_verticales", bool(si)))
            self.ch_vert.setToolTip("Encendido (lo normal), el video horizontal acepta videos horizontales y verticales: "
                                    "los verticales entran recortados para llenar la pantalla y DaVinci reencuadra "
                                    "siguiendo a la persona. Apagado, quedan fuera del horizontal (siguen en el media "
                                    "pool). El formato vertical de Inicio usa los verticales y lo horizontal recortado a lo "
                                    "importante.")
            self.ch_liberar = piezas.Interruptor("")      # (18-nov) liberar.py
            self.ch_liberar.setChecked(self.est.get("liberar_auto", True) is not False)
            self.ch_liberar.setToolTip("Al pulsar ▶ cierra solos los programas pesados (DxO PureRAW, Photoshop, "
                                       "Premiere, Lightroom, Topaz, CineCaptions, Retouch4me) como si pulsaras la X: "
                                       "cada uno puede pedir guardar. Con la memoria de video libre la IA va hasta 4 "
                                       "veces más rápida. Nunca toca Windows ni DaVinci.")
            # (23-nov, la persona: «que cuando arranque cierre absolutamente todos los procesos Google - Claude... y se
            # dé la prioridad») sus dos interruptores, en la tarjeta «Rendimiento»; se guardan al tocarlos
            # (2-dic, la persona: «dejalo activo siempre y elimina ese botón») los dos, siempre encendidos y fuera de
            # Ajustes: quedan aqui solo por dentro
            self.ch_google = piezas.Interruptor("")
            self.ch_google.setChecked(True)
            self.ch_google.setToolTip("Al abrir el programa y al armar cierra del todo DxO y Retouch4me "
                                      "(también lo que dejan en segundo plano): su memoria y la tarjeta quedan "
                                      "para el video. Claude y Google Chrome no se cierran: puedes seguir "
                                      "trabajando en ellos.")
            self.ch_prioridad = piezas.Interruptor("")
            self.ch_prioridad.setChecked(True)
            self.ch_prioridad.setToolTip("Windows atiende primero al programa, a DaVinci, a la IA (Ollama) y a ffmpeg.")
            for clave, ch in (("liberar_auto", self.ch_liberar),):
                ch.toggled.connect(lambda si, k=clave: self._cambio_rendimiento(k, si))
            # (19-nov, la persona) los proxies para editar: si o no; si, todos en Videos/PROXIES TRAILER AUTOMATICO
            self.ch_proxies = piezas.Interruptor("")
            self.ch_proxies.setChecked(rutas.proxies_activos())
            self.ch_proxies.setToolTip("Copias livianas (540p) de los videos para que DaVinci edite fluido. Encendido, "
                                       "van todas (de cualquier evento o plantilla) en tu carpeta Videos, en «%s». "
                                       "Apagado, no se hacen: DaVinci usa los originales." % rutas.NOMBRE_PROXIES)
            self.ch_proxies.toggled.connect(self._cambio_proxies)
            # (1.9.28, la persona: «agrega la opción de activar o desactivar el caché de los videos») la cache de render
            # de DaVinci en los proyectos para editar (rutas.cache_activa, editable.cache)
            self.ch_cache = piezas.Interruptor("")
            self.ch_cache.setChecked(rutas.cache_activa())
            self.ch_cache.setToolTip("DaVinci guarda en disco lo ya calculado (ruido, color, efectos) para que la edición "
                                     "vaya fluida. Ocupa varios GB por evento; apagado no se guarda (se borra con "
                                     "«Borrar caché»).")
            self.ch_cache.toggled.connect(self._cambio_cache)
            # (24-nov, la persona: «mejora los metadatos a los archivos originales») lo que el analisis entiende de cada
            # foto y video, escrito en el archivo: a la vista y con su interruptor (antes solo el estado, sin boton)
            self.ch_datos = piezas.Interruptor("")
            self.ch_datos.setChecked(self.est.get("metadatos_visibles", True) is not False)
            self.ch_datos.setToolTip("Encendido, lo que se entiende de cada foto y video queda escrito dentro del archivo "
                                     "original: título, comentarios, etiquetas y estrellas, que se ven, se ordenan y se "
                                     "buscan en el Explorador de Windows. Solo se toca la cabecera (la imagen no cambia) "
                                     "y la original queda guardada. Tus propias estrellas y etiquetas no se pisan.")
            self.ch_datos.toggled.connect(self._cambio_datos)
            # (1.9.3, MEDIDO en un armado real: 1 min en 4K H.265 = 152 MB y 91 s de render, contra ~71 MB y ~62 s en HD)
            self.ch_4k = piezas.Interruptor("")
            self.ch_4k.setChecked(bool(self.est.get("entrega_4k", False)))
            self.ch_4k.setToolTip("Encendido, los videos (horizontal y vertical) salen en 4K: más detalle en una TV o en "
                                  "YouTube. El render tarda como una vez y media y el video pesa el doble (~150 MB por "
                                  "minuto). Para WhatsApp e Instagram no hace falta. Las plantillas de redes siguen en HD.")
            self.ch_4k.toggled.connect(self._cambio_4k)
            # (17-dic, mejora 2333, la persona con la captura de Ajustes: «elimina eso») «Entregar en 4K» ya no sale en
            # Ajustes: siempre 1080p H.265 a 25 Mbps. Quien lo tenía encendido no se queda en 4K sin poder apagarlo.
            if _mejora(2333) and self.ch_4k.isChecked():
                self.ch_4k.setChecked(False)
            # (1.9.46, la persona: «aplica todo» de DaVinci 21.2.1) Motion Deblur en los momentos clave movidos
            self.ch_rescate = piezas.Interruptor("")
            self.ch_rescate.setChecked(self.est.get("rescatar_movidas", True) is not False)
            self.ch_rescate.setToolTip("Encendido, si un momento clave (vals, pastel, brindis, beso…) salió movido, "
                                       "DaVinci lo rescata con Motion Deblur antes de armar (más nítido, nunca toca el "
                                       "original). Como mucho 2 momentos de 5 s: unos 2-3 min cada uno, una sola vez.")
            self.ch_rescate.toggled.connect(self._cambio_rescate)
            # (5-dic, la persona: «aprovecha DaVinci al máximo… optical flow… upscale x2 enhanced, deja la opción de
            # activar en Ajustes») armado/calidad.py: los dos apagados de fábrica (alargan el render)
            self.ch_flujo = piezas.Interruptor("")
            self.ch_flujo.setChecked(bool(self.est.get("flujo_optico", False)))
            self.ch_flujo.setToolTip("Encendido, DaVinci inventa con Optical Flow (Speed Warp) los cuadros que faltan en "
                                     "las tomas de otra cadencia (celular, 25 o 30 cuadros en un video de 24): el "
                                     "movimiento sale fluido, sin saltos ni cuadros repetidos. El render tarda hasta "
                                     "una vez y media en esos tramos; en los demás, igual.")
            self.ch_flujo.toggled.connect(lambda si: self._cambio_calidad("flujo_optico", si))
            self.ch_super = piezas.Interruptor("")
            self.ch_super.setChecked(bool(self.est.get("super_escala", False)))
            self.ch_super.setToolTip("Encendido, DaVinci mejora con IA (Super Scale 2x Enhanced) solo las tomas que salen "
                                     "agrandadas: lo horizontal puesto en un video vertical, los acercamientos, las tomas "
                                     "pequeñas y todo al entregar en 4K. Un video horizontal normal no cambia ni tarda más; "
                                     "el vertical tarda cerca del doble en renderizar.")
            self.ch_super.toggled.connect(lambda si: self._cambio_calidad("super_escala", si))
            # (2-dic, la persona: «en ajustes una que diga API para controlarlo desde Claude Code u otra IA u otro
            # programa») la API local y su MCP (api_local): apagada de fábrica
            self.ch_api = piezas.Interruptor("")
            self.ch_api.setChecked(bool(self.est.get("api_activa", False)))
            self.ch_api.setToolTip("Encendida, Claude Code, otra IA u otro programa de esta computadora pueden darle "
                                   "órdenes al programa (ver el estado, empezar o continuar un armado, cancelar, "
                                   "agregar material) con su clave. Solo desde esta computadora.")
            self.ch_api.toggled.connect(self._cambio_api)
            # (7-dic, la persona: «aplica… el aviso al celular») al terminar o fallar, un aviso en el teléfono (ntfy,
            # aviso_celular): apagado de fábrica; al encenderlo, el código y cómo suscribirse
            self.ch_celular = piezas.Interruptor("")
            self.ch_celular.setChecked(bool(self.est.get("aviso_celular", False)))
            self.ch_celular.toggled.connect(self._cambio_celular)
            lv.setSpacing(px(16))
            for txt, ch in (("Igualar luz y color", self.ch_igualar),
                            ("Usar videos verticales", self.ch_vert),
                            ("Etiquetas y estrellas en los archivos", self.ch_datos),
                            ("Cerrar programas pesados al armar", self.ch_liberar),
                            ("Proxies para editar", self.ch_proxies),
                            ("Caché de render para editar", self.ch_cache)):
                if ch is self.ch_liberar and not rutas.ES_WIN:
                    continue                               # (4-dic) en Mac no cierra nada
                fila = QHBoxLayout()
                l = QLabel(txt, objectName="fila_aj")
                l.setToolTip(ch.toolTip())
                fila.addWidget(l, 1)
                fila.addWidget(ch)
                lv.addLayout(fila)
            lv.addStretch(1)
            # (19-nov) voz original y ruido: su tarjeta, dentro de «Más opciones»
            tvz, lvz = piezas.tarjeta("Voz y ruido", "onda")
            lvz.addSpacing(px(20))
            fila_r = QHBoxLayout()
            fila_r.setSpacing(px(24))
            fila_r.addWidget(QLabel("Quitar ruido", objectName="fila_aj"))
            self.s_ruido = QSlider(Qt.Horizontal)
            self.s_ruido.setRange(0, 100)
            self.s_ruido.setValue(int(self.est.get("ruido") if self.est.get("ruido") is not None else 60))
            self.l_ruido = QLabel(str(self.s_ruido.value()), objectName="fila_aj")
            self.l_ruido.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.s_ruido.valueChanged.connect(lambda x: self.l_ruido.setText(str(x)))
            self.s_ruido.setMinimumWidth(px(160))
            fila_r.addWidget(self.s_ruido, 1)
            fila_r.addWidget(self.l_ruido)
            # (1.9.28, la persona: «quitar ruido quiero que sea como los demás botones de encendido o apagado») un
            # interruptor: encendido, la fuerza que tenia (o 100); apagado, 0. Con el ruido de DaVinci guardado o el de
            # fabrica (ruido.drx_activo) se aplica solo en cada proyecto
            self._ruido_on = self.s_ruido.value() or 100
            self.ch_ruido = piezas.Interruptor("")
            self.ch_ruido.setChecked(self.s_ruido.value() > 0)
            self.ch_ruido.setToolTip("Quita el ruido de cada toma, de día y de noche, en todos los videos.")

            def _ruido_si(si):
                if not si and self.s_ruido.value() > 0:
                    self._ruido_on = self.s_ruido.value()
                self.s_ruido.setValue(self._ruido_on if si else 0)
                valor = self.s_ruido.value()
                self.est["ruido"] = valor

                # (2-dic, la persona: «y este al nodo 1») además de los armados, el nodo 1 de la línea abierta en
                # DaVinci se prende o se apaga ya (en un hilo; nunca con un armado corriendo)
                trabajando = self.trabajo is not None

                def hacer():
                    with motor._CANDADO_ESTADO:
                        d = motor.leer_estado()
                        d["ruido"] = valor
                        motor.guardar_estado(d)
                    if trabajando or not _dv_abierto():
                        return None
                    import ruido
                    # (17-dic, auditoría) solo la línea de un EVENTO (nunca una plantilla ni el molde) y con el candado de DaVinci:
                    # sin él, pulsar ▶ enseguida dejaba este hilo cambiando nodos mientras el armado cambiaba de proyecto
                    if not motor.CANDADO.acquire(timeout=1):
                        return None
                    try:
                        r = motor._dvr().scriptapp("Resolve")
                        tl = motor.linea_de_evento_abierta(r)
                        return ruido.encender_nodo1_linea(tl, bool(si), registro.info) if tl else None
                    finally:
                        motor.CANDADO.release()

                def listo(n, error):
                    extra = "" if error is not None or n is None else " (en la línea abierta de DaVinci: %d tomas)" % n
                    if n and error is None:
                        self._avisar("DaVinci: %d tomas" % n, "ok")
                    self._ya_se_ve("Quitar ruido %s: el nodo 1 (UltraNR) %s en cada toma%s." % (
                        "encendido" if si else "apagado", "va" if si else "no va", extra))
                qt_kit.correr_en_hilo(self, hacer, listo, baja=True)
            self.ch_ruido.toggled.connect(_ruido_si)
            # (1-dic, la persona: «crea en ajustes el botón de nitidez… el segundo paso para mejorar la calidad») despues
            # de quitar el ruido (UltraNR), la nitidez de cada toma (ruido.nitidez_activa). Apagado: ninguna toma la lleva
            self.ch_nitidez = piezas.Interruptor("")
            self.ch_nitidez.setChecked(bool(self.est.get("nitidez", True)))
            self.ch_nitidez.setToolTip("El nodo 2 «2 NITIDEZ» (tu UltraSharpen IA) en cada toma de video, después de "
                                       "quitar el ruido. Apagado, ninguna toma lo lleva.")

            def _nitidez_si(si):
                # (2-dic, la persona: «al activar eso activa el nodo 2») «Nitidez» es el nodo 2 de la persona
                # («2 NITIDEZ», UltraSharpen IA): vale para los armados y, si DaVinci está abierto con una línea y no
                # hay un armado corriendo, se prende o se apaga ya en esa línea (en un hilo: la API no va en la ventana)
                self._guardar_clave("nitidez", bool(si))
                if self.trabajo is not None:
                    self._ya_se_ve("Nitidez %s: vale desde el próximo armado." % ("encendida" if si else "apagada"))
                    return

                def en_davinci():
                    import ruido
                    if not _dv_abierto() or not os.path.isfile(ruido.RUTA_NODO2):
                        return None
                    # (17-dic, auditoría) solo la línea de un EVENTO (nunca una plantilla ni el molde) y con el candado de DaVinci:
                    # sin él, pulsar ▶ enseguida dejaba este hilo cambiando nodos mientras el armado cambiaba de proyecto
                    if not motor.CANDADO.acquire(timeout=1):
                        return None
                    try:
                        r = motor._dvr().scriptapp("Resolve")
                        tl = motor.linea_de_evento_abierta(r)
                        return ruido.encender_nodo2_linea(tl, bool(si), registro.info) if tl else None
                    finally:
                        motor.CANDADO.release()

                def listo(n, error):
                    extra = "" if error is not None or n is None else " (en la línea abierta de DaVinci: %d tomas)" % n
                    if n and error is None:
                        self._avisar("DaVinci: %d tomas" % n, "ok")
                    self._ya_se_ve("Nitidez %s: el nodo 2 (UltraSharpen) %s en cada toma%s." % (
                        "encendida" if si else "apagada", "va" if si else "no va", extra))
                qt_kit.correr_en_hilo(self, en_davinci, listo, baja=True)
            self.ch_nitidez.toggled.connect(_nitidez_si)
            # --- Musica: el estilo y la intro (lo unico de Ajustes que queda a la vista)
            ts, ls = piezas.tarjeta("Música", "nota")
            ls.addSpacing(px(20))
            l_voz = QLabel("Voz original", objectName="sub_aj")
            l_voz.setToolTip("Lo que se dice en el evento (la palabra del pastor, el brindis, los discursos) suena sobre "
                             "la música. Solo entra cuando alguien habla de corrido: nada de ruidos ni voces sueltas.")

            def fila_seg(etiqueta, seg, en=None):
                # (17-nov) etiqueta a la izquierda y su selector al lado: con Música e Intro, una encima de otra la
                # tarjeta crecia y empujaba las de abajo fuera de la ventana
                f = QHBoxLayout()
                f.setSpacing(px(16))
                etiqueta.setFixedWidth(px(200))
                f.addWidget(etiqueta)
                f.addWidget(seg, 1)
                (en or ls).addLayout(f)
            guardada = self.est.get("voz") if isinstance(self.est.get("voz"), dict) else {}
            self.seg_voz = piezas.Segmentado(["1 min", "3 min", "15 min", "30 min"], None, exclusivo=False)
            self.ch_voz = {}
            # (18-nov, la persona: «que pueda desactivar el sonido de 30 min») antes iba siempre y el boton estaba fijo
            for clave, b in zip(("1min", "3min", "15min", "30min"), self.seg_voz.botones):
                b.setChecked(bool(guardada.get(clave, motor.VOZ_DEFECTO[clave])))
                b.setToolTip("Solo cuando alguien habla de corrido: pastor, brindis, discursos.")
                self.ch_voz[clave] = b
            fila_seg(l_voz, self.seg_voz, lvz)
            lvz.addSpacing(px(20))
            lvz.addWidget(piezas.separador_h())
            lvz.addSpacing(px(14))
            lvz.addLayout(fila_r)
            lvz.addStretch(1)
            # (17-nov) Musica: los estilos de musica original (recursos/musica/<N ESTILO>) o las canciones de la plantilla
            self.estilos_musica = self._estilos_musica()
            if self.estilos_musica:
                l_mus = QLabel("Estilo", objectName="sub_aj")
                l_mus.setToolTip("Música original del programa, hecha a la medida de los videos (sin dueño: no la "
                                 "bloquean en redes). Cada estilo trae su intro, romántica, fiesta y épica. "
                                 "«Plantilla» deja las canciones que trae la plantilla de DaVinci.")
                # (1.8.5, la persona: «deja por default el estilo emotivo») mientras no elija otro: EMOTIVO
                import musica_propia                 # (1.9.3) lo elegido para el tipo de evento de ahora
                quiero = (musica_propia.estilo_guardado(self.est, self._tipo_musica()) or ESTILO_DEFECTO).upper()
                actual = next((i + 1 for i, n in enumerate(self.estilos_musica) if quiero and quiero in n.upper()),
                              len(self.estilos_musica) + 1 if quiero == "PLANTILLA" else 0)
                self.seg_musica = piezas.Segmentado(
                    ["Auto"] + [n.lstrip("0123456789 ").capitalize().replace("Clasico", "Clásico")
                                for n in self.estilos_musica] + ["Plantilla"], actual)
                self.seg_musica.botones[0].setToolTip("El estilo que le va al tipo de evento: XV cine latino, boda "
                                                      "emotivo, bautizo clásico, graduación y cumpleaños juvenil.")
                self.seg_musica.cambio.connect(lambda _i: self._guardar_musica())
                ls.addWidget(l_mus)              # 6 opciones: a lo ancho, con su etiqueta encima (al lado no cabe)
                ls.addWidget(self.seg_musica)
            # (17-nov) Intro: el ritmo de las 8 fotos de la apertura, cada uno con su SFX (build_trailers.INTROS)
            ls.addSpacing(px(14))
            l_int = QLabel("Intro", objectName="sub_aj")
            l_int.setToolTip("Cómo entran las 8 fotos del principio antes de que arranque el video: «Zoom» cada foto se "
                             "aleja suave y parejo, con cortes cada vez más seguidos; «Destello» un destello dorado en cada corte y una "
                             "luz que cruza; «B/N a color» fotos en blanco y negro y el video entra a color; «Rampa» pareja, «Acelera» de lenta a rápida, «Frena» "
                             "ráfaga que se detiene, «Latido» de dos en dos. Cada una lleva su efecto de sonido y la "
                             "música entra con el impacto.")
            self.intros = ["zoom", "destello", "byn", "rampa", "acelera", "frena", "latido"]   # (1.9.28) +2
            # (9-dic, la persona: «abajo deja un icono de ver más y metes estas intros») las 10 de composición
            # (armado/intro_fotos.py) van detrás: en la página se ven en «Ver más» (_mas_intros) y la elegida, de ficha
            self.intros_base = len(self.intros)
            nombres_mas = {}
            try:
                import intro_fotos
                nombres_mas = {c: intro_fotos.ESTILOS[c]["nombre"] for c in intro_fotos.ORDEN}
                self.intros += list(intro_fotos.ORDEN)
            except Exception as ex:
                registro.info("Las intros de composición no cargaron: %s" % ex)
            # (1.9.0, la persona: «crea una intro rapid zoom» y que quede POR DEFECTO) una sola vez: la elegida pasa a
            # «Zoom» (se guardaba sola con la música, asi que no se sabe si «Rampa» la eligio ella); luego manda ella
            if not self.est.get("intro_zoom_defecto"):
                self.est["intro_tipo"], self.est["intro_zoom_defecto"] = "zoom", True
                try:
                    with motor._CANDADO_ESTADO:
                        d = motor.leer_estado()
                        d["intro_tipo"], d["intro_zoom_defecto"] = "zoom", True
                        motor.guardar_estado(d)
                except Exception as ex:
                    registro.info("No se guardó la intro por defecto: %s" % ex)
            quiero_i = str(self.est.get("intro_tipo", "zoom")).lower()
            nombres_i = dict(nombres_mas, byn="B/N a color")          # = build_trailers.INTRO_NOMBRES
            self.seg_intro = piezas.Segmentado([nombres_i.get(n, n.capitalize()) for n in self.intros],
                                               self.intros.index(quiero_i) if quiero_i in self.intros else 0)
            self.seg_intro.cambio.connect(lambda _i: self._guardar_musica())
            fila_seg(l_int, self.seg_intro)
            # (18-nov, la persona: «si doy doble click me salga el pop up con todas las canciones de cada música de
            # estilo, y en las intro igual: doble click me da el ejemplo de cómo se ve»)
            self._doble = {}
            for n, b in enumerate(getattr(self, "seg_musica", None).botones if self.estilos_musica else []):
                self._doble[b] = ("musica", n)
                b.setToolTip((b.toolTip() + "\n" if b.toolTip() else "") + "Doble clic: ver y oír sus canciones.")
                b.installEventFilter(self)
            for n, b in enumerate(self.seg_intro.botones):
                self._doble[b] = ("intro", n)
                b.setToolTip("Doble clic: ver un ejemplo de esta intro.")
                b.installEventFilter(self)
            ls.addStretch(1)
            # (19-nov, la persona: «que no tenga tantas cosas que abrumen») a la vista solo la Musica; lo demas, en
            # «Más opciones» (se cambia de una vista a la otra: la pagina nunca crece)
            self.aj_principal = QWidget()
            rp = QGridLayout(self.aj_principal)
            rp.setContentsMargins(0, 0, 0, 0)
            for c in range(6):
                rp.setColumnStretch(c, 1)
            self.tarjeta_musica = ts                 # (19-nov) va en la pagina Tráilers (_pagina_trailers)
            self.aj_mas = QWidget()
            rej = QGridLayout(self.aj_mas)
            rej.setContentsMargins(0, 0, 0, 0)
            rej.setSpacing(px(30))
            for c in range(6):
                rej.setColumnStretch(c, 1)
            rej.addWidget(tv, 0, 0, 1, 3)
            rej.addWidget(tvz, 0, 3, 1, 3)
            # --- Inteligencia: la IA local que ve y el oido que escucha
            ti, li = piezas.tarjeta("Inteligencia", "chip")
            li.addSpacing(px(10))
            # (17-nov, la persona: «te faltó la IA de vista») «IA local» ES la vista: se llama por lo que hace
            self.p_ia, self.l_ia, self.b_ia = self._fila_estado(li, "Vista")
            self.b_ia.clicked.connect(self._instalar_ia)
            self.p_oido, self.l_oido, self.b_oido = self._fila_estado(li, "Oído")
            self.b_oido.clicked.connect(self._instalar_oido)
            # (2-dic, Plotline «Your style») tus videos terminados: el programa aprende tu ritmo (armado/estilo.py)
            self.p_estilo, self.l_estilo, self.b_estilo = self._fila_estado(li, "Tu estilo")
            self.b_estilo.setText("Abrir carpeta")
            self.b_estilo.show()
            self.b_estilo.clicked.connect(self._abrir_estilo)
            li.addStretch(1)
            rej.addWidget(ti, 1, 0, 1, 2)
            QTimer.singleShot(1500, self._revisar_ia)
            QTimer.singleShot(1600, self._revisar_oido)
            QTimer.singleShot(1700, self._revisar_estilo)
            # --- Disco: lo que ocupa la cache y «Borrar caché»
            td, ld = piezas.tarjeta("Disco", "disco")
            ld.addSpacing(px(10))
            self.l_cache = QLabel("Midiendo la caché…", objectName="fila_aj")
            ld.addWidget(self.l_cache)
            self.barra_cache = piezas.BarraUso()
            ld.addWidget(self.barra_cache)
            b = QPushButton("  Borrar caché", objectName="borde")
            b.setIcon(piezas.qicono("papelera", TEXTO, px(44)))
            b.setIconSize(QSize(px(44), px(44)))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(self._borrar_cache)
            ld.addWidget(b)
            ld.addStretch(1)
            rej.addWidget(td, 1, 2, 1, 2)
            # --- Programa: version y actualizaciones (como CineCaptions)
            tp, lp = piezas.tarjeta("Programa", "engrane")
            lp.addSpacing(px(16))
            self.l_version = QLabel("Versión %s · Al día" % rutas.version(), objectName="fila_aj")
            lp.addWidget(self.l_version)
            self.l_act = QLabel("", objectName="nota_t")       # lo que dicen las actualizaciones (si hay algo)
            self.l_act.setWordWrap(True)
            self.l_act.hide()
            lp.addWidget(self.l_act)
            lp.addSpacing(px(16))
            self.b_buscar = QPushButton("  Buscar actualizaciones", objectName="borde")
            self.b_buscar.setIcon(piezas.qicono("refrescar", TEXTO, px(48)))
            self.b_buscar.setIconSize(QSize(px(48), px(48)))
            self.b_buscar.setCursor(Qt.PointingHandCursor)
            self.b_buscar.clicked.connect(lambda: self._buscar_actualizacion(manual=True))
            lp.addWidget(self.b_buscar)
            lp.addStretch(1)
            rej.addWidget(tp, 1, 4, 1, 2)
            self._aj_der = der                           # (1.7) _barra_a_qml pone ahi qml/Ajustes.qml
            der.addWidget(self.aj_principal)
            der.addWidget(self.aj_mas)
            self.aj_principal.hide()                 # (19-nov) la Musica se fue a Tráilers: aqui, lo demas a la vista
            fila_mas = QHBoxLayout()
            fila_mas.addStretch(1)
            self.b_mas_aj = QPushButton("Más opciones", objectName="borde")
            self.b_mas_aj.setCursor(Qt.PointingHandCursor)
            self.b_mas_aj.setToolTip("Video, voz original, ruido, inteligencia, disco y versión del programa.")
            self.b_mas_aj.clicked.connect(lambda: self._ver_mas_ajustes(not self.aj_mas.isVisible()))
            fila_mas.addWidget(self.b_mas_aj)
            self.b_mas_aj.hide()
            der.addLayout(fila_mas)
            der.addStretch(1)
            v.addLayout(der, 80)
            v.addStretch(10)
            self._aj_lay = v                          # _ajustar_angosta cambia el reparto con la ventana angosta
            # lo que no esta en la maqueta: vive en el menu del logo (los objetos siguen, sin verse)
            oculto = QWidget(w)
            oculto.hide()
            self.ch_auto = piezas.Interruptor("")
            self.ch_auto.setParent(oculto)
            self.ch_auto.setChecked(self.est.get("armar_al_soltar", False))      # (1.6.0) apagado: sala de espera
            self.l_ruido_dv = QLabel("", oculto)
            self.b_ruido_dv = QPushButton("", oculto)
            self.b_ruido_quitar = QPushButton("", oculto)
            self.l_base = QLabel(rutas.SALIDA, oculto)
            self._pintar_ruido_dv()
            QTimer.singleShot(2500, self._medir_cache)
            return w

        def _cambio_rendimiento(self, clave, si):
            """(23-nov) Ajustes > Rendimiento: se guarda ya (vale desde la proxima vez que se abra) y, al encender la
            prioridad o el cierre, se aplica en el momento. El disco y los procesos, en un hilo."""
            def hacer():
                with motor._CANDADO_ESTADO:
                    d = motor.leer_estado()
                    d[clave] = bool(si)
                    motor.guardar_estado(d)
                if si and clave != "liberar_auto":
                    import liberar
                    if clave == "prioridad_alta":
                        return ("prioridad", liberar.prioridad(registro.info, trabajando=False))
                    return ("cerrar", liberar.cerrar_google_y_claude(registro.info))
                return None

            # (1.9.28, la persona: «no está funcionando nada»: al moverlos no pasaba nada a la vista) cada uno dice
            # lo que hizo
            def listo(r, error):
                if error is not None:
                    self._avisar("No se pudo guardar el ajuste: %s" % error, "error")
                    return
                if clave == "liberar_auto":
                    self._ya_se_ve("Al armar, se %s los programas pesados (Photoshop, Lightroom…)." % (
                        "cerrarán con la X" if si else "dejan abiertos"))
                elif clave == "prioridad_alta":
                    self._ya_se_ve("Prioridad alta %s para el programa y lo que él abre (ffmpeg, sus IA)." % (
                        "puesta" if si else "apagada: desde la próxima vez"))
                elif si:
                    n = (r or ("", 0))[1] or 0
                    self._ya_se_ve("DxO y Retouch4me se cierran al abrir%s." % (
                        ": cerré %d ahora" % n if n else " (ahora no había ninguno abierto)"))
                else:
                    self._ya_se_ve("Al abrir ya no se cierra nada.")
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _igualar_en_davinci(self, si):
            """(2-dic) «Igualar luz y color» = el nodo 3 «3 COLOR»: además de los armados, se prende o se apaga ya en la
            línea abierta de DaVinci (en un hilo; nunca con un armado corriendo)."""
            if self.trabajo is not None:
                return

            def hacer():
                if not _dv_abierto():
                    return None
                import ruido
                # (17-dic, auditoría) solo la línea de un EVENTO (nunca una plantilla ni el molde) y con el candado de DaVinci:
                # sin él, pulsar ▶ enseguida dejaba este hilo cambiando nodos mientras el armado cambiaba de proyecto
                if not motor.CANDADO.acquire(timeout=1):
                    return None
                try:
                    r = motor._dvr().scriptapp("Resolve")
                    tl = motor.linea_de_evento_abierta(r)
                    return ruido.encender_nodo3_linea(tl, bool(si), registro.info) if tl else None
                finally:
                    motor.CANDADO.release()

            def listo(n, error):
                extra = "" if error is not None or n is None else " (en la línea abierta de DaVinci: %d tomas)" % n
                if n and error is None:
                    self._avisar("DaVinci: %d tomas" % n, "ok")
                self._ya_se_ve("Igualar luz y color %s: el nodo 3 %s en cada toma%s." % (
                    "encendido" if si else "apagado", "va" if si else "no va", extra))
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _guardar_clave(self, clave, valor):
            """(1.9.28) Guarda un ajuste en el estado ya (en un hilo: el disco no frena la ventana)."""
            self.est[clave] = valor

            def hacer():
                with motor._CANDADO_ESTADO:          # (7-dic) leer y escribir juntos: otro hilo no lo pisa
                    d = motor.leer_estado()
                    d[clave] = valor
                    motor.guardar_estado(d)
            qt_kit.correr_en_hilo(self, hacer, lambda r, e: None, baja=True)

        def _guardar_datos_evento(self):
            """(2-dic) Nombre, frase, tarjeta final y tipo del evento al estado ya (en un hilo), sin esperar a ▶."""
            datos = {"nombre_xv": self.e_nombre.text().strip(), "frase": self.e_frase.text().strip(),
                     "fecha_lugar": self.e_fecha.text().strip(), "tipo_evento": self.c_tipo.currentData()}
            if all(self.est.get(k) == v for k, v in datos.items()):
                return
            self.est.update(datos)

            def hacer():
                motor.poner_datos_evento(datos)
            qt_kit.correr_en_hilo(self, hacer, lambda r, e: None, baja=True)

        def _cambio_api(self, si):
            """(2-dic) Ajustes > «API»: enciende o apaga la API local (api_local, estado «api_activa»). Al encenderla,
            el comando para Claude Code queda copiado y se dice la dirección y la clave."""
            import api_local
            self._guardar_clave("api_activa", bool(si))
            if not si:
                api_local.apagar()
                self._ya_se_ve("API apagada: ningún programa puede darle órdenes.")
                return
            try:
                url = api_local.encender(self)
            except Exception as ex:
                self._avisar("No se pudo encender la API: %s" % ex, "warn")
                return
            registro.info("API encendida en %s" % url)
            # (2-dic, la persona, viendo el aviso con la dirección, la clave y el comando que se salía de la tarjeta:
            # «mejora este pop up, que solo lo pueda copiar y ya») corto, y un botón que copia el comando
            # (2-dic, la persona, viendo «Agregar conector personalizado» de Claude: «solo poner aquí y ya te
            # conectas») ese diálogo pide una dirección pública de internet: no sirve para un programa de esta PC.
            # Un clic lo conecta a Claude Code y a la app de Claude (api_local.conectar_claude)
            elegido = self._popup("", ("Conectar con Claude", "Copiar comando", "Cerrar"), "info", "API encendida", icono="codigo",
                                  mas="Otros programas de esta computadora ya pueden darle órdenes a este.")
            if elegido == 0:
                self._conectar_claude()
            elif elegido == 1:
                self._copiar_comando_api()

        def _conectar_claude(self):
            """El puente del programa, en Claude Code y en la app de Claude, en un hilo (corre el comando claude)."""
            import api_local

            def listo(hechos, error):
                if error is not None or not hechos:
                    self._avisar("No pude conectar Claude: %s" % (error or "no encontré Claude en esta PC"), "warn")
                    return
                bien = [d for d, ok, _ in hechos if ok]
                mal = ["%s (%s)" % (d, det) for d, ok, det in hechos if not ok]
                if bien:
                    self._avisar("Conectado a %s: en Claude Code, en las sesiones nuevas; en la app de Claude, al "
                                 "reiniciarla." % " y ".join(dict.fromkeys(bien)))
                if mal:
                    self._avisar("No se pudo en: %s" % "; ".join(mal), "warn")
                registro.info("Conectar con Claude: %s" % hechos)
            qt_kit.correr_en_hilo(self, api_local.conectar_claude, listo, baja=True)

        def _copiar_comando_api(self):
            """El comando que conecta Claude Code (el puente, api_local.comando_claude), al portapapeles."""
            import api_local
            try:
                from PySide6.QtWidgets import QApplication
                QApplication.clipboard().setText(api_local.comando_claude())
                self._avisar("Copiado: pégalo en una terminal para conectar Claude Code (la dirección y la clave "
                             "también están en api.json).")
            except Exception as ex:
                self._avisar("No se pudo copiar: %s" % ex, "warn")

        def _api_al_abrir(self):
            """(2-dic) Si la API quedó encendida, se enciende sola al abrir (sin aviso). (22-dic) TRAILER_API=1 la
            enciende SOLO en esta sesión (pruebas desde el código), sin cambiar el ajuste guardado."""
            if not self.est.get("api_activa") and os.environ.get("TRAILER_API") != "1":
                return
            try:
                import api_local
                registro.info("API encendida en %s" % api_local.encender(self))
            except Exception as ex:
                registro.info("No se pudo encender la API al abrir: %s" % ex)

        def _cambio_rescate(self, si):
            """(1.9.46) Ajustes > «Rescatar tomas movidas»: estado «rescatar_movidas» (motor.rescatar_movidas)."""
            def hacer():
                with motor._CANDADO_ESTADO:
                    d = motor.leer_estado()
                    d["rescatar_movidas"] = bool(si)
                    motor.guardar_estado(d)
            self.est["rescatar_movidas"] = bool(si)
            qt_kit.correr_en_hilo(self, hacer, lambda r, e: None, baja=True)

        def _cambio_calidad(self, clave, si):
            """(5-dic) Ajustes > «Optical Flow» y «Super Scale x2 Enhanced»: estado «flujo_optico» / «super_escala»
            (armado/calidad.py los pone en DaVinci antes del render). El tiempo estimado cambia."""
            self._guardar_clave(clave, bool(si))
            try:
                self._sub_material()                     # la hora estimada junto a los videos
            except Exception:
                pass

        def _cambio_4k(self, si):
            """(1.9.3) Ajustes > «Entregar en 4K»: estado «entrega_4k» (lo lee build_trailers al encolar el render)."""
            def hacer():
                with motor._CANDADO_ESTADO:
                    d = motor.leer_estado()
                    d["entrega_4k"] = bool(si)
                    motor.guardar_estado(d)
            self.est["entrega_4k"] = bool(si)
            qt_kit.correr_en_hilo(self, hacer, lambda r, e: None, baja=True)
            try:
                self._sub_material()                     # (1-dic) el peso de los videos junto a la hora cambia x3,2
            except Exception:
                pass

        def _cambio_datos(self, si):
            """(24-nov) Ajustes > «Etiquetas y estrellas en los archivos»: se guarda ya (estado «metadatos_visibles»,
            el que mira analizar_material._metadatos_visibles). El disco, en un hilo."""
            def hacer():
                with motor._CANDADO_ESTADO:
                    d = motor.leer_estado()
                    d["metadatos_visibles"] = bool(si)
                    motor.guardar_estado(d)
            self.est["metadatos_visibles"] = bool(si)
            qt_kit.correr_en_hilo(self, hacer, lambda r, e: None, baja=True)

        def _cambio_proxies(self, si):
            """Ajustes > «Proxies para editar»: se guarda ya; al encenderlo, la carpeta en Videos y los de antes ahi."""
            c = rutas.leer_config()
            c["proxies_activos"] = bool(si)
            rutas.guardar_config(c)
            if not si:
                self._ya_se_ve("Proxies apagados: DaVinci editará con los videos originales.")
                self._limpiar_apagados()             # (1.9.33) y los que habia se borran
                return
            os.makedirs(rutas.carpeta_proxies(), exist_ok=True)
            self._ya_se_ve("Proxies encendidos: van todos en %s." % rutas.carpeta_proxies())
            self._mudar_proxies()

        def _cambio_cache(self, si):
            """(1.9.28) Ajustes > «Caché de render para editar»: se guarda ya (vale para los próximos proyectos)."""
            c = rutas.leer_config()
            c["cache_render"] = bool(si)
            rutas.guardar_config(c)
            self._ya_se_ve("Caché de render %s: vale desde el próximo armado." % ("encendida" if si else "apagada"))
            if not si:
                self._limpiar_apagados()             # (1.9.33) y la que habia se borra

        def _plantillas_al_dia_fondo(self):
            if self.trabajo is not None or getattr(self, "_al_dia_corriendo", False):
                return
            self._al_dia_corriendo = True
            import trabajo_aparte

            def hacer():
                import plantilla_ref
                el, infos, _ = motor._plantillas_a_armar(motor.leer_estado(), motor.tres_como_referencia())
                if all(plantilla_ref.esta_al_dia(infos[n]) for n in el if n in infos):
                    return 0                            # nada que hacer: ni se lanza el proceso
                # (2-dic, MEDIDO: el ▶ llegó 1 s después de lanzarla y releyó la PLANTILLA 2 durante TODO el render del
                # de 3 min, 416 s, compitiendo por la tarjeta) si empieza un armado, se para: el armado la prepara solo
                try:
                    hecho, res = trabajo_aparte.correr_y_esperar("plantillas_al_dia", {}, registro.info,
                                                                 seguir=lambda: self.trabajo is None)
                except rutas.Detenido:
                    registro.info("Puesta al día de las plantillas en pausa: empezó un armado.")
                    return 0
                return res if hecho else 0

            def listo(n, error):
                self._al_dia_corriendo = False
                if error is None and n:
                    registro.info("Plantillas puestas al día en segundo plano: %d." % n)
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _limpiar_apagados(self, callado=False):
            """(1.9.33, la persona: «si esto está desactivado no debería haber caché») Con «Proxies para editar» o
            «Caché de render» apagados, lo que quedo de ellos se borra (en un hilo): los proxies de la carpeta Videos y
            la caché de render de DaVinci (esta solo con DaVinci cerrado: nunca se cierra a la fuerza). Tambien al abrir."""
            if self.trabajo is not None or getattr(self, "_borrando_cache", False):
                return
            claves = ([] if rutas.proxies_activos() else ["proxies"]) + ([] if rutas.cache_activa() else ["davinci"])
            if not claves:
                return
            import limpieza
            self._borrando_cache = True

            def todo():
                return limpieza.borrar(registro.info, davinci_abierto=_dv_abierto(), claves=claves)

            def fin(r, error):
                self._borrando_cache = False
                self._medir_cache()
                if error is None and r and r[0] > 0 and not callado:
                    self._avisar("Caché de lo apagado borrada: %s liberados." % limpieza.texto_tam(r[0]), "ok")
            qt_kit.correr_en_hilo(self, todo, fin, baja=True)

        def _mudar_proxies(self):
            """Los proxies de antes (por dentro) a la carpeta de Videos, en un hilo (son GB: otro disco = copiar)."""
            if not rutas.proxies_activos() or not os.path.isdir(rutas.PROXIES_VIEJOS):
                return
            import editable

            def listo(n, error):
                if error is None and n:
                    self._avisar("Proxies mudados a tu carpeta Videos: %d." % n)
            qt_kit.correr_en_hilo(self, lambda: editable.mudar_proxies(registro.info), listo, baja=True)

        def _pagina_trailers(self):
            """(19-nov, la persona: «la de tráilers súper minimalista, solo de escoger el estilo y listo») el estilo
            de la música y la intro (la tarjeta Música, que antes estaba en Ajustes). Cada clic se guarda solo."""
            px = piezas.px
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(px(140), px(60), px(140), px(40))
            v.setSpacing(px(16))
            v.addStretch(1)
            t = QLabel("Elige el estilo", objectName="titulo_pag")
            t.setAlignment(Qt.AlignCenter)
            v.addWidget(t)
            s = QLabel("Un clic y listo: se guarda solo. Doble clic para oír sus canciones o ver la intro.")
            s.setAlignment(Qt.AlignCenter)
            s.setStyleSheet("color:%s;" % TENUE)
            v.addWidget(s)
            v.addSpacing(px(40))
            v.addWidget(self.tarjeta_musica)
            self._pag_trailers = (w, v)                # (1.7) _barra_a_qml la cambia por qml/Trailers.qml
            v.addStretch(2)
            return w

        def _pagina_plantillas(self):
            """(19-nov, la persona: «crea una página que sea para plantillas») las plantillas de video (Reels, TikTok,
            CapCut que el programa copia con las tomas del evento): antes, cerradas dentro de Material."""
            px = piezas.px
            w = QWidget()
            v = QVBoxLayout(w)
            v.setContentsMargins(px(60), px(50), px(60), px(30))
            v.setSpacing(px(24))
            v.addWidget(self._tarjeta_plantillas())
            self._pag_plantillas = (w, v)              # (1.7) _barra_a_qml la cambia por qml/Plantillas.qml
            self.b_ver_pl.hide()                     # en su pagina, siempre abierta
            self.cuerpo_pl.show()
            v.addStretch(1)
            return w

        def _ver_mas_ajustes(self, ver):
            """Ajustes: de la Musica a «Más opciones» y de vuelta, con un fundido."""
            import animacion
            self.aj_principal.setVisible(not ver)
            self.aj_mas.setVisible(ver)
            self.b_mas_aj.setText("Volver" if ver else "Más opciones")
            animacion.aparecer(self.aj_mas if ver else self.aj_principal)

        def _diagnostico(self):
            """(8-dic, mejora 60) Menú del logo > «Diagnóstico del equipo»: lo del equipo (como en el registro), la
            memoria de video libre AHORA y el perfil con que trabaja (normal o liviano), en un popup con «Copiar».
            Se lee en un hilo (registro de Windows y NVML: milisegundos, pero nunca en el hilo de la ventana)."""
            def leer():
                import equipo
                import rendimiento
                txt = equipo.texto(True)
                try:
                    libre = rendimiento.vram_libre_gb()
                except Exception:
                    libre = None
                try:
                    perfil = rendimiento.perfil()
                except Exception:
                    perfil = None
                extra = ["Memoria de video libre ahora: %s" % ("%.1f GB" % libre if libre is not None else "?"),
                         "Perfil de trabajo: %s" % (perfil or "?")]
                return txt + "\n" + "\n".join(extra)

            def listo(txt, error):
                if error is not None or not txt:
                    self._avisar("No se pudo leer el equipo: %s" % (error or "sin datos"), "warn")
                    return
                if self._popup("Diagnóstico del equipo\n\n" + txt, ("Copiar", "Listo"), "info", primario=1, icono="pulso", mas="") == 0:
                    QApplication.clipboard().setText(txt)
                    self._avisar("Diagnóstico copiado.")
            qt_kit.correr_en_hilo(self, leer, listo, baja=True)

        @staticmethod
        def _leer_menu():
            """(15-dic, mejora 1126) Lo del disco para el menú del logo: ([(nombre, ruta, mtime)] de los 8 EVENTO
            TERMINADO más nuevos, cuántos eventos hay en la cola). Se llama en un hilo (_leer_menu_fondo)."""
            try:
                hechos = []
                import permisos                       # (25-dic) el Escritorio de una Mac no se lee hasta que haga falta: macOS pregunta
                for e in (os.scandir(rutas.SALIDA) if permisos.salida_vista() else ()):
                    if e.is_dir() and e.name.startswith(rutas.PREFIJO_TERMINADO):
                        hechos.append((e.name, e.path, e.stat().st_mtime))
                hechos = sorted(hechos, key=lambda h: -h[2])[:8]
            except OSError:
                hechos = []
            try:
                n_cola = len(motor.leer_cola())
            except Exception:
                n_cola = 0
            return hechos, n_cola

        def _leer_menu_fondo(self):
            if getattr(self, "_menu_leyendo", False):
                return
            self._menu_leyendo = True

            def listo(r, error):
                self._menu_leyendo = False
                if error is None and r is not None:
                    self._menu_datos = r
            qt_kit.correr_en_hilo(self, self._leer_menu, listo, baja=True)

        def _menu_mas(self):
            """(1.6.0) El menu del logo: lo que la maqueta no muestra pero se usa."""
            from PySide6.QtWidgets import QMenu
            m = QMenu(self)
            m.addAction("Clasificación del evento", self._clasificacion)
            if not editores.propio():                    # (25-dic) sin DaVinci no hay qué abrir
                m.addAction("Abrir DaVinci Resolve", rutas.abrir_resolve)
            m.addAction("Videos terminados", self._abrir_terminado)
            # (15-dic, mejora 1126) lo que el menú lee del disco (eventos terminados y la cola) lo deja listo un hilo
            # (_leer_menu_fondo, al abrir el programa y tras cada apertura del menú): con el Escritorio en un disco lento
            # o de red, el scandir y los stat paraban la ventana al tocar el logo. La primera vez, si aún no llegó, se lee aquí
            datos = getattr(self, "_menu_datos", None) or self._leer_menu()
            self._leer_menu_fondo()
            hechos, n_cola = datos
            if hechos:                           # (8-dic, mejora 56) los últimos eventos terminados, a un clic
                sm = m.addMenu("Eventos anteriores")
                for nombre, ruta, mtime in hechos:
                    sm.addAction("%s  ·  %s" % (nombre[len(rutas.PREFIJO_TERMINADO):][:40],
                                                time.strftime("%d/%m %H:%M", time.localtime(mtime))),
                                 lambda c=ruta: rutas.abrir(c))
            m.addAction("Nombres originales", self._restaurar_nombres)
            m.addAction("Carpeta del programa", lambda: rutas.abrir(rutas.PROGRAMA))
            m.addAction("Diagnóstico del equipo", self._diagnostico)     # (8-dic, mejora 60)
            if rutas.CONGELADO:
                m.addAction("Cambiar la carpeta de eventos terminados…", self._cambiar_base)
            m.addSeparator()
            # (7-dic) la cola de eventos, con cuántos esperan (n_cola: de _leer_menu)
            m.addAction("Cola de eventos%s…" % (" (%d)" % n_cola if n_cola else ""), self._menu_cola)
            auto = m.addAction("Armar solo al soltar una carpeta")
            auto.setCheckable(True)
            auto.setChecked(self.ch_auto.isChecked())
            auto.toggled.connect(self.ch_auto.setChecked)
            if _mejora(2509):                            # (21-dic) apagar al terminar: una vez, no se guarda
                apg = m.addAction("Apagar la PC al terminar")
                apg.setCheckable(True)
                apg.setChecked(bool(getattr(self, "_apagar_al_final", False)))
                apg.toggled.connect(self._poner_apagar)
            dv = self.l_ruido_dv.text()
            if not editores.propio():
                m.addAction("Ruido de DaVinci: usar el del clip actual", self._guardar_ruido_dv).setToolTip(dv)
            if not editores.propio() and (self.b_ruido_quitar.isVisible() or "clip" in dv):
                m.addAction("Ruido de DaVinci: volver al del programa", self._quitar_ruido_dv)
            m.addSeparator()
            m.addAction("Ver lo que va haciendo", lambda: self.b_log.setChecked(not self.b_log.isChecked()))
            import i18n                                  # (8-dic, mejora 68)
            i18n.traducir_menu(m)
            donde = self.b_logo.mapToGlobal(self.b_logo.rect().bottomLeft())
            if self._isla_puesta():                      # (25-dic) negro y liso, bajo SU logo
                donde = piezas.menu_isla(m, self.isla.widget.mapToGlobal(QPoint(20, 60)))
            m.exec(donde)

        def _fila_estado(self, lay, nombre):
            """Una fila de Inteligencia (en su cajita, como la maqueta): punto de color y «IA local · Lista»; si falta
            algo, el enlace para instalarlo."""
            px = piezas.px
            caja = QFrame(objectName="caja_estado")
            fila = QHBoxLayout(caja)
            fila.setContentsMargins(px(26), px(14), px(20), px(14))
            fila.setSpacing(px(20))
            p = QLabel()
            p.setPixmap(piezas.icono("punto", TENUE, px(26)))
            fila.addWidget(p)
            l = QLabel(nombre + " · revisando…", objectName="fila_aj")
            fila.addWidget(l, 1)
            b = QPushButton("Instalar", objectName="link")
            b.setCursor(Qt.PointingHandCursor)
            b.hide()
            fila.addWidget(b)
            lay.addWidget(caja)
            return p, l, b

        def _medir_cache(self):
            """Cuanto ocupa lo que «Borrar caché» puede liberar (en un hilo: recorrer la cache de DaVinci tarda)."""
            import limpieza

            def listo(items, error):
                if error is not None or items is None:
                    self.l_cache.setText("No se pudo medir la caché")
                    return
                total = sum(i["bytes"] for i in items)
                self.l_cache.setText("%s de caché" % limpieza.texto_tam(total))
                self.barra_cache.poner(total / 30e9)
            qt_kit.correr_en_hilo(self, limpieza.que_hay, listo, baja=True)

        # ============================================================== IA local (1.5.7)
        def _revisar_ia(self):
            """En un hilo: ¿hay IA local que vea las tomas? (Ollama con un modelo de vision). (1.9.32, MEDIDO: importar
            vision_ia en el hilo de la ventana traia urllib, http, email y ssl: congelaba ~0,4 s al abrir) se importa
            dentro del hilo."""
            def estado():
                import vision_ia
                return vision_ia.estado()
            qt_kit.correr_en_hilo(self, estado, self._pintar_ia, baja=True)

        def _pintar_ia(self, r, error):
            if error is not None or not r:
                self.l_ia.setText("No se pudo revisar la vista.")
                return
            texto, accion = r
            self.l_ia.setText("Vista · %s" % ("Lista" if accion is None else "falta instalarla"))
            self.l_ia.setToolTip(texto)
            self.p_ia.setPixmap(piezas.icono("punto", ESMERALDA.name() if accion is None else AMBAR, 10))
            self.b_ia.setVisible(accion is not None)
            self.b_ia.setEnabled(True)
            self.b_ia.setText({"modelo": "Instalar el modelo", "ollama": "Descargar Ollama"}.get(accion, "Instalar"))
            self._accion_ia = accion

        def _instalar_ia(self):
            import vision_ia
            if getattr(self, "_accion_ia", None) == "ollama":
                from PySide6.QtCore import QUrl
                from PySide6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl(vision_ia.DESCARGA_OLLAMA))
                self.l_ia.setText("Instala Ollama (se abrió su página), abre el programa otra vez y pulsa «Instalar el modelo».")
                return
            if not self._si("6 GB, una sola vez.", "Bajar", "Ahora no", titulo="¿Bajar la IA que ve tus tomas?", icono="descarga", escena={"es": "baja"}):
                return
            self.b_ia.setEnabled(False)
            self.l_ia.setText("Bajando el modelo… (puede tardar varios minutos)")
            qt_kit.correr_en_hilo(self, lambda: vision_ia.instalar_modelo(registro.info),
                                  lambda r, e: self._revisar_ia())

        # ============================================================== oido (1.5.9)
        def _revisar_oido(self):
            """En un hilo: ¿esta earshot, el oido que escucha cada toma y el audio final? (15-dic, MEDIDO con
            medir_fluidez: `import oido` en el hilo de la ventana, a 1,6 s de abrir, llegó a 571 ms con el equipo
            cargado: shutil y los compresores) el import también va en el hilo."""
            def estado():
                import oido
                return oido.estado()
            qt_kit.correr_en_hilo(self, estado, self._pintar_oido, baja=True)

        def _pintar_oido(self, r, error):
            if error is not None or not r:
                self.l_oido.setText("No se pudo revisar el oído.")
                return
            texto, listo = r
            self.l_oido.setText("Oído · %s" % ("Listo" if listo else "no instalado (opcional)"))
            self.l_oido.setToolTip(texto)
            self.p_oido.setPixmap(piezas.icono("punto", ESMERALDA.name() if listo else TENUE, 10))
            self.b_oido.setText("Cómo instalarlo")
            self.b_oido.setVisible(not listo)

        def _instalar_oido(self):
            import oido
            QApplication.clipboard().setText(oido.INSTALAR)
            self._popup("Pega el comando en una terminal y vuelve a abrir el programa.", titulo="Instalar el oído", icono="oido",
                        mas="%s\n\n(ya está copiado; baja 1 GB la primera vez · %s)" % (oido.INSTALAR, oido.PAGINA))

        # ============================================================== tu estilo (2-dic)
        def _revisar_estilo(self):
            """En un hilo: mide los videos nuevos de «Tu estilo» (una vez cada uno) y dice cuántos cuentan."""
            ocupado = self.trabajo is not None or self.analisis is not None     # medir gasta: no con un armado

            def hacer():
                import estilo
                return estilo.resumen() if ocupado else estilo.aprender(registro.info)
            qt_kit.correr_en_hilo(self, hacer, self._pintar_estilo, baja=True)

        def _pintar_estilo(self, r, error):
            if error is not None or not r:
                self.l_estilo.setText("Tu estilo · no se pudo revisar")
                return
            n = r.get("n", 0)
            self.l_estilo.setText("Tu estilo · %s" % ("%d video%s tuyo%s" % (n, "" if n == 1 else "s", "" if n == 1
                                                                          else "s") if n else "pon tus videos"))
            self.l_estilo.setToolTip("Pon en la carpeta videos que tú terminaste: las versiones automáticas de un "
                                     "largo parecido siguen tu ritmo (cuánto dura cada plano al abrir y en medio).")
            self.p_estilo.setPixmap(piezas.icono("punto", ESMERALDA.name() if n else TENUE, 10))

        def _abrir_estilo(self):
            import estilo
            import barra_qml                     # (4-dic, pyflakes) faltaba: el botón daba NameError y no abría
            barra_qml.abrir_en_hilo(estilo.carpeta())
            QTimer.singleShot(4000, self._revisar_estilo)

        # ============================================================== actualizaciones
        def _buscar_actualizacion(self, manual=False):
            """En un hilo: lee el version.json firmado; si hay una version nueva la baja sola y queda lista para instalar
            al cerrar (o con «Instalar ahora»). Instalado nada mas: en el codigo solo avisa."""
            import actualizaciones as act
            if getattr(self, "_buscando", False) or self.actualizacion:
                if manual and self.actualizacion:
                    self._avisar("La versión %s ya está lista: se instala al cerrar (o pulsa «Instalar ahora»)."
                                 % self.actualizacion["version"])
                return
            self._buscando = True
            if manual:
                self.b_buscar.setEnabled(False)
                self.l_act.setText("Buscando…")
            avance = {"t": ""}

            # (30-nov, la persona: «verifica que si hay actualización salte un pop up avisando y le dé clic y se descargue
            # y se instale solo») primero solo se mira si hay version nueva (rapido); si la hay, el POPUP pregunta:
            # «Actualizar ahora» la baja (con su avance) y la instala sola al terminar; «Más tarde» la baja igual y se
            # instala al cerrar, como antes
            def trabajo():
                return act.comprobar()
            self.t_bajar = QTimer(self)
            self.t_bajar.timeout.connect(lambda: self._avance_bajada(avance))
            self.t_bajar.start(500)

            def bajar(r, ahora):
                """Baja la version r en un hilo; al terminar, la instala ya (ahora) o la deja para el cierre."""
                self._buscando = True

                def prog(h, t):
                    avance["t"] = "Bajando la versión %s… %d %%" % (r["version"], 100 * h // t) if t else \
                        "Bajando la versión %s… %.0f MB" % (r["version"], h / 1e6)

                def fin(ruta, error):
                    self._buscando = False
                    self.t_bajar.stop()
                    avance["t"] = ""
                    if error is not None or not ruta:
                        self.l_act.setText("No se pudo bajar la versión nueva: %s" % str(error)[:120])
                        self._avisar("No se pudo bajar la versión %s: se intenta otra vez más tarde." % r["version"],
                                     "warn")
                        return
                    self.actualizacion = {"version": r["version"], "ruta": ruta}
                    self.b_actualizar.show()
                    if ahora:
                        self._instalar_ahora()
                    else:
                        self.l_act.setText("Versión %s lista: se instala sola al cerrar el programa. %s"
                                           % (r["version"], (r.get("notas") or "").split("\n")[0][:160]))
                        self._avisar("La versión %s ya está lista: se instala al cerrar el programa (o pulsa "
                                     "«Instalar ahora»)." % r["version"])
                self.t_bajar.start(500)
                qt_kit.correr_en_hilo(self, lambda: act.descargar(r["archivo"], prog), fin)

            def listo(r, error):
                self._buscando = False
                self.t_bajar.stop()
                self.b_buscar.setEnabled(True)
                if error is not None:
                    self.l_act.setText("No se pudo buscar ni bajar la versión nueva: %s" % str(error)[:120])
                    if manual:
                        self._avisar("Actualizaciones: %s" % str(error)[:140], "warn")
                    return
                if r["estado"] == "al_dia":
                    self.l_act.setText("Al día: tienes la última versión (%s)." % rutas.version())
                    if manual:
                        self._avisar("Tienes la última versión (%s)." % rutas.version())
                elif r["estado"] == "error":
                    self.l_act.setText("Actualizaciones: %s" % r.get("mensaje", ""))
                    if manual:
                        self._avisar("Actualizaciones: %s" % r.get("mensaje", ""), "warn")
                elif rutas.CONGELADO or os.environ.get("TRAILER_PROBAR_POPUP_ACT") == "1":
                    if getattr(self, "popup_abierto", None) is not None:      # otro aviso a la vista: despues
                        self._buscando = True
                        QTimer.singleShot(3000, lambda: listo(r, None))
                        return
                    # (15-dic, mejora 1127) la búsqueda de cada 4 h no interrumpe un armado (el aviso traía la ventana
                    # al frente y le quitaba el foco a DaVinci): espera a que termine; si la persona pulsó «Buscar», sí
                    if self.trabajo is not None and not manual and _mejora(1127):
                        self._buscando = True
                        if not getattr(self, "_act_esperando", False):
                            self._act_esperando = True
                            registro.info("Actualizacion %s: espera a que termine el armado" % r["version"])
                        QTimer.singleShot(10000, lambda: listo(r, None))
                        return
                    self._act_esperando = False
                    notas = (r.get("notas") or "").strip()
                    self.l_act.setText("Hay una versión nueva: %s." % r["version"])
                    # (30-nov, VISTO probando: el popup salio detras de Chrome y nadie lo veia) la ventana al frente y,
                    # si Windows no deja robar el foco, su icono parpadea en la barra de tareas
                    try:
                        if self.isMinimized():
                            self.showNormal()
                        self.raise_()
                        self.activateWindow()
                        QApplication.alert(self, 0)
                    except Exception:
                        pass
                    registro.info("Actualizacion %s: aviso a la vista" % r["version"])
                    eleccion = self._popup("", ("Actualizar", "Más tarde"), "info", "Versión %s" % r["version"], icono="descarga", escena={"es": "version"},
                                           mas="Se instala sola y se vuelve a abrir.\n\n" + notas[:400])
                    registro.info("Actualizacion %s: la persona eligio %s" % (
                        r["version"], "actualizar ahora" if eleccion == 0 else "mas tarde"))
                    if rutas.CONGELADO:
                        bajar(r, eleccion == 0)
                else:
                    self.l_act.setText("Hay una versión nueva (%s) (en el código no se instala)." % r["version"])
            qt_kit.correr_en_hilo(self, trabajo, listo)

        def _avance_bajada(self, avance):
            """(30-nov) El avance de la descarga, a la vista (en Ajustes y, si va a instalar ya, en el aviso)."""
            if avance.get("t"):
                self.l_act.setText(avance["t"])
                if getattr(self, "_ultimo_aviso_bajada", 0) < time.time() - 4:
                    self._ultimo_aviso_bajada = time.time()
                    self._avisar(avance["t"])

        def _lanzar_instalacion(self, reabrir):
            import actualizaciones as act
            import threading
            hecho = {}

            def lanzar():
                try:
                    hecho["modo"] = act.instalar(self.actualizacion["ruta"], reabrir=reabrir)
                except Exception as ex:
                    hecho["error"] = str(ex)
            h = threading.Thread(target=lanzar, daemon=True)
            h.start()
            h.join(8)
            if "error" in hecho:
                registro.error("No se pudo lanzar la actualizacion: %s" % hecho["error"])
            else:
                registro.info("Actualizacion %s lanzada (%s)" % (self.actualizacion["version"], hecho.get("modo")))
            return "error" not in hecho

        def _instalar_ahora(self):
            if not self.actualizacion:
                return
            if self.trabajo is not None:
                self._avisar("Espera a que termine el armado: luego pulsa «Instalar ahora» (o se instala al cerrar).", "warn")
                return
            self._instalando = True
            self._avisar("Instalando la versión %s: el programa se cierra y se vuelve a abrir solo…"
                         % self.actualizacion["version"])
            if self._lanzar_instalacion(reabrir=True):
                # Windows: esta ventana la cierra el instalador cuando YA esta en pantalla (es su primer paso). Antes
                # se cerraba a los 0,6 s y quedaban varios segundos sin nada a la vista mientras Windows revisaba el
                # instalador recien bajado. Si no aparece, se cierra igual al cabo de un rato.
                QTimer.singleShot(90000 if rutas.ES_WIN else 600, self.close)
            else:
                self._instalando = False
                self._avisar("No se pudo empezar la instalación: se intenta al cerrar.", "error")

        def _cambiar_base(self):
            """Dónde se crean las carpetas «EVENTO TERMINADO - <evento>» (por defecto, el Escritorio). El material y el
            trabajo van siempre por dentro del programa (1.5.7)."""
            d = QFileDialog.getExistingDirectory(self, "Dónde quedan los eventos terminados", rutas.SALIDA)
            if d:
                c = rutas.leer_config()
                c["carpeta_terminados"] = d
                rutas.guardar_config(c)
                self._popup("%s\nVuelve a abrir el programa." % d, titulo="Listo", icono="carpeta", mas="")

        def _restaurar_nombres(self):
            """(1.5.7) Deshace el renombrado del material del evento (vuelven los nombres que traian los archivos)."""
            if self.trabajo is not None or self.copia is not None:
                self._avisar("Espera a que termine lo que está haciendo.", "warn")
                return
            if not self._si("No se borra ni se mueve nada.", "Devolver", "Cancelar", titulo="¿Los nombres de antes?", icono="refrescar"):
                return
            qt_kit.correr_en_hilo(self, lambda: motor.restaurar_nombres(registro.info),
                                  lambda n, error: self._avisar(
                                      "No se pudieron restaurar los nombres: %s" % error if error is not None
                                      else "Nombres originales restaurados: %d archivos." % (n or 0),
                                      "error" if error is not None else "ok"))

        def _borrar_cache(self):
            """(17-nov) «Borrar caché»: lo que el programa vuelve a hacer solo si hace falta (caché de render de DaVinci,
            proxies, respaldos viejos, actualizaciones ya instaladas, temporales; limpieza.py). Nunca el material, los
            videos terminados, las plantillas, las capturas de la intro ni los nombres originales."""
            if self.trabajo is not None or self.copia is not None:
                self._avisar("Espera a que termine lo que está haciendo.", "warn")
                return
            # (1-dic, 1.9.29, la persona: «cuando borro la caché no me deja y no se actualiza»; VISTO en su registro:
            # cerrar DaVinci tardo casi 2 min sin nada en pantalla, volvio a pulsar y corrieron CUATRO borrados a la vez,
            # pisandose: cada uno conto decenas de miles de archivos «en uso») uno solo a la vez, con aviso al momento,
            # «Borrando…» en el enlace y la medida de nuevo al terminar
            if getattr(self, "_borrando_cache", False):
                self._avisar("Ya estoy borrando la caché: espera a que termine.", "warn")
                return
            self._borrando_cache = True
            import limpieza

            def soltar():
                self._borrando_cache = False
                self._medir_cache()

            def fin(r, error):
                soltar()
                if error is not None or not r:
                    self._avisar("No se pudo borrar la caché: %s" % error, "error")
                    return
                libres, fallas, saltadas = r
                texto = "Caché borrada: %s liberados." % limpieza.texto_tam(libres)
                if "davinci" in saltadas:
                    texto += " La de DaVinci queda: no se pudo cerrar (¿está renderizando?). Ciérralo y vuelve a borrar."
                if fallas:
                    texto += " %d archivos en uso quedaron." % fallas
                self._avisar(texto, "ok")

            def listo(r, error):
                if error is not None or not r:
                    soltar()
                    self._avisar("No se pudo revisar la caché: %s" % error, "error")
                    return
                items, abierto = r
                if not items:
                    soltar()
                    self._avisar("No hay caché que borrar: el disco ya está limpio.", "ok")
                    return
                lineas, total = [], 0
                for it in items:
                    extra = ""
                    if it["clave"] == "davinci" and abierto:     # (26-nov) DaVinci se cierra solo, guardando antes
                        extra = "  (DaVinci se cierra solo; el proyecto se guarda antes)"
                    total += it["bytes"]
                    lineas.append("•  %s: %s%s" % (it["texto"], limpieza.texto_tam(it["bytes"]), extra))
                msg = "DaVinci se cierra y se abre solo." if abierto else ""      # (que lo tuyo no se toca lo enseña la escena)
                if not self._si(msg, "Borrar", "Cancelar", titulo="¿Liberar %s?" % limpieza.texto_tam(total), escena={"es": "borra"},
                                mas="Tus videos y tu material no se tocan.\n\n" + "\n".join(lineas)):
                    soltar()
                    return
                self.l_cache.setText("Borrando la caché…")
                self._avisar("Borrando la caché%s: sigue trabajando, te aviso al terminar." % (
                    " (primero cierro DaVinci guardando el proyecto: puede tardar un par de minutos)" if abierto else ""))

                def todo():                                  # en su hilo: cerrar DaVinci tarda y usa su API
                    sigue = abierto and not motor.cerrar_davinci(registro.info)
                    return limpieza.borrar(registro.info, davinci_abierto=sigue)
                qt_kit.correr_en_hilo(self, todo, fin)
            self.l_cache.setText("Revisando la caché…")
            qt_kit.correr_en_hilo(self, lambda: (limpieza.que_hay(), _dv_abierto()), listo)

        def _abrir_terminado(self):
            """La carpeta EVENTO TERMINADO del último evento (o donde se crean, si todavía no hay ninguna)."""
            evento = (self.resultado or {}).get("evento") or motor.leer_estado().get("evento")
            carpeta = rutas.carpeta_terminado(evento) if evento else ""
            rutas.abrir(carpeta if carpeta and os.path.isdir(carpeta) else rutas.SALIDA)

        # ============================================================== estado
        def _ir(self, nombre):
            self.tabs[nombre].setChecked(True)
            self._cambiar_pagina(list(self.tabs).index(nombre))

        ORDEN_VISTA = ("Inicio", "Tráilers", "Plantillas", "Ajustes")

        def _igualar_tabs(self):
            """(1.7.9) Las 4 pestañas del mismo ancho (el de la mas ancha, en negrita): separacion pareja y la gota no
            cambia de tamaño al viajar. Se rehace al cambiar la escala de la ventana (cambia la letra)."""
            visibles = [self.tabs[t] for t in self.ORDEN_VISTA if t in self.tabs]
            for b in visibles:
                b.setMinimumWidth(0)
                b.setMaximumWidth(16777215)
            negrita = QFont(visibles[0].font())
            negrita.setWeight(QFont.DemiBold)
            from PySide6.QtGui import QFontMetrics
            extra = max(0, max(b.sizeHint().width() - b.fontMetrics().horizontalAdvance(b.text()) for b in visibles))
            ancho = max(QFontMetrics(negrita).horizontalAdvance(b.text()) for b in visibles) + extra
            ancho = max(ancho, math.ceil(max(b.ancho_abierta() for b in visibles) + extra * 0.7))      # (25-dic) su dibujo y su palabra
            for b in visibles:
                b.setFixedWidth(ancho)

        def _foto_pagina(self, solo=None):
            """(23-dic, mejora 2830) La página que se ve, SIN fondo (grab() le pone el gris de los widgets y tapaba el
            mosaico con un rectángulo), para fundirla sobre la que entra. None si no toca (minimizada, menos movimiento) o
            si el programa acaba de abrir: la primera foto de la ventana cuesta 200-370 ms hasta que _preparar_fotos pasa.
            solo = QRegion (24-dic, mejora 2933): nada más esos trozos (con todo, la barra de abajo salía dos veces, corrida)."""
            pag = self.paginas.currentWidget()
            if (pag is None or not self.isVisible() or self.isMinimized() or piezas.quieto()
                    or time.perf_counter() - _T_ARRANQUE < 9.0):
                return None
            # (MEDIDO: de 15-34 ms a 8-19; se va en 0,13 s, no se nota); un trozo, entero: es poco y son letras
            esc = max(0.9, pag.devicePixelRatioF() * (0.6 if solo is None else 1.0))
            pm = QPixmap(max(1, round(pag.width() * esc)), max(1, round(pag.height() * esc)))
            pm.setDevicePixelRatio(esc)
            pm.fill(Qt.transparent)
            if solo is not None:                     # (render pone el trozo en la esquina: se le dice dónde va)
                pag.render(pm, solo.boundingRect().topLeft(), solo, QWidget.RenderFlag.DrawChildren | QWidget.RenderFlag.IgnoreMask)
                return pm
            pag.render(pm, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren | QWidget.RenderFlag.IgnoreMask)
            return pm

        def _direccion_pagina(self, i):
            """(1.7.8) +1 si la pagina nueva esta a la derecha de la anterior en la barra de pestañas, -1 si a la
            izquierda (la pagina entra deslizandose desde ese lado), 0 si no se sabe."""
            lado = self._hacia(i)
            self._pagina_vista = i
            return lado

        def _hacia(self, i):
            """El lado de _direccion_pagina, sin dar la página por vista (24-dic, mejora 2930: la de antes se va al otro)."""
            nombres = list(self.tabs)
            antes = getattr(self, "_pagina_vista", 0)
            try:
                a = self.ORDEN_VISTA.index(nombres[antes])
                b = self.ORDEN_VISTA.index(nombres[i])
            except (ValueError, IndexError):
                return 0
            return (b > a) - (b < a)

        def _llega_inicio(self):
            """(24-dic, mejora 2930, VISTO cuadro a cuadro: al volver al Inicio, los interruptores de Ajustes quedaban 170 ms
            encimados sobre el astrolabio) Las piezas del Inicio, escondidas ya, para que lleguen una tras otra cuando se fue
            la página de antes: el astrolabio, el título con sus líneas, la sala y la barra. Todo en 0,35 s. Con un trabajo a
            la vista, su página entera."""
            if piezas.quieto() or not self.isVisible() or self.isMinimized():
                self.llegada.preparar([])
                return
            if self.hueco_boton.isHidden():          # armando (o el final): el Inicio es la página de trabajo
                self.llegada.preparar([])
                if self.trabajo_qml is not None:
                    self.trabajo_qml.volver()
                return
            self.llegada.preparar([(self.boton, 40, 240), (self.titulo, 70, 230), (self.adornos[0], 90, 260),
                                   (self.adornos[1], 90, 260), (self.sub, 100, 210), (self.sala, 110, 230)]
                                  + [(c, 130, 200) for c in (self.chip_videos, self.chip_editar, self.chip_render)])
            if self.barra_qml is not None:
                self.barra_qml.entrar(120)
            if self.tira_espera is not None:
                self.tira_espera.entrar(110)

        _entra_luego = False                         # (24-dic, mejora 2930) la página QML entra con el primer cuadro de Fundido

        def _cambiar_pagina(self, i):
            """(1.6.0) Cambio de pestaña con fundido: la foto de la pagina de antes se desvanece sobre la nueva."""
            if i == self.paginas.currentIndex():
                return
            if self._isla_puesta():                  # (25-dic) la pieza cambia de forma; la página de siempre, sin verse
                self.paginas.setCurrentIndex(i)
                return
            seva = _mejora(2930)                     # (24-dic) la de antes se va ANTES de que se vea la nueva
            piezas.tocar_uso()                       # (1.9.12) cambiar de pagina es uso: sus adornos se ven al entrar
            if i == 0 and _mejora(1036) and getattr(self, "barra_qml", None) is not None:
                QTimer.singleShot(260, self.barra_qml.invitar)   # (mejora 1036) al volver al Inicio, el lápiz invita
            if i in (3, 4, 5) and i not in (getattr(self, "paginas_qml", None) or {}):
                self._pagina_a_qml(i)                # (29-nov) clic antes de que le tocara su turno al abrir: ya
            if i == 3 and getattr(self, "barra_qml", None) is not None:      # (29-dic, 3297) aquí se elige «Isla»: que esté traída cuando la pida
                import barra_qml
                QTimer.singleShot(700, lambda: barra_qml.adelanta("Isla.qml", "IslaFoco.qml"))
            QTimer.singleShot(0, self._ajustar_angosta)
            # (1.7.8, auditoria de animaciones) una pagina QML entra sola (entrar(): fundido y subida en la tarjeta):
            # con la foto encima se veian DOS fundidos a la vez y el de la foto repintaba toda la zona con el procesador
            if i in (getattr(self, "paginas_qml", None) or {}):
                # (2-dic, VISTO en la grabación de la ventana: «interfaz vieja unos segundos») mientras la página entra
                # (fundido, aún sin su alto) se veía la barra de desplazamiento de siempre, una raya blanca a la
                # derecha: no se ve hasta que termina de entrar; después, solo si la página no cabe
                sa = self.paginas.widget(i)
                if isinstance(sa, QScrollArea):
                    sa.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                    QTimer.singleShot(450, lambda sa=sa: sa.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded))
                # (23-dic, mejora 2830, VISTO cuadro a cuadro: la de antes desaparecía en un cuadro y quedaba todo negro
                # hasta que la nueva pintaba, 40-200 ms) la de antes se va en 150 ms mientras la nueva entra
                foto = self._foto_pagina() if _mejora(2830) else None
                lado = self._hacia(i)
                self._entra_luego = foto is not None and seva
                try:
                    self.paginas.setCurrentIndex(i)
                finally:
                    self._entra_luego = False
                if foto is not None and seva:        # hacia el otro lado, en 0,1 s (la nueva espera 50 ms: qml «entra»)
                    self.fundido.irse(foto, 100, dx=-lado * piezas.px(56), al_empezar=self.paginas_qml[i].entra_ya)
                elif foto is not None:
                    self.fundido.empezar(foto, 130)
                return
            if seva and i == 0:
                foto, lado = self._foto_pagina(), self._hacia(i)
                if foto is not None:
                    self._llega_inicio()
                self.paginas.setCurrentIndex(i)
                if foto is not None:
                    self.fundido.irse(foto, 100, dx=-lado * piezas.px(56), al_empezar=self.llegada.empezar)
                return
            # (15-dic, mejora 1166) con «menos movimiento», sin el fundido (ni la foto que lo hace)
            foto = (self.paginas.currentWidget().grab() if self.isVisible() and not self.isMinimized()
                    and not piezas.quieto() else None)
            self.paginas.setCurrentIndex(i)
            if foto is not None:
                self.fundido.empezar(foto, 130 if _mejora(2830) else 0)

        def _ya_se_ve(self, texto, *_tipo):
            """(24-dic, la persona: «menos texto es mejor») Lo que el propio botón ya enseña —encendido, «En uso», su palomita— no se repite
            en un letrero: queda en el registro."""
            registro.info(texto)

        def _avisar(self, texto, tipo="info", accion=None):
            """(1.6.0) La franja de avisos ya no queda fija: aparece con cada aviso y se va sola (7 s; 20 s si es un
            problema). Con una actualizacion lista para instalar se queda.
            accion (8-dic, mejora 59): (texto del botón, función) para arreglarlo desde el aviso."""
            if getattr(self, "_final_fijo", False) and tipo in ("info", "ok") and not accion:
                registro.info(texto)                     # (2-dic) la pantalla final ya lo dice: sin franja que la empuje
                return
            self._arreglo = accion[1] if accion else None
            import i18n                                  # (8-dic, mejora 68)
            entero = i18n.traducir(texto)
            texto, tipo = _aviso_corto(entero, tipo)     # (24-dic) la idea a la vista; entera, al TOCARLA (_aviso_entero) y en el registro
            self._aviso_todo = entero if len(entero) - len(texto) > 8 else ""
            if self._aviso_todo:
                registro.info("Aviso: %s" % entero)
            if self._isla_puesta():                      # (25-dic) en su pastilla, que baja y se va sola
                nueva = not self.b_actualizar.isHidden()     # (la versión lista para instalar se queda, con su botón)
                que = accion or (("Instalar ahora", self._instalar_ahora) if nueva else None)
                self.isla.avisa(texto, tipo, (i18n.traducir(que[0]), que[1]) if que else None, bool(self._aviso_todo), nueva)
                return
            if accion:
                self.b_arreglo.setText(i18n.traducir(accion[0]))
            self.b_arreglo.setVisible(bool(accion))
            self.aviso_t.setWordWrap(False)
            self.aviso_t.setText(texto)
            self.aviso.setCursor(Qt.PointingHandCursor if self._aviso_todo else Qt.ArrowCursor)
            repulir(self.aviso, tipo=tipo)
            repulir(self.aviso_i, tipo=tipo)
            if tipo == "ok":
                self.aviso_i.setPixmap(piezas.icono("palomita", "#1A1407", 12))
            else:
                self.aviso_i.setText("i" if tipo == "info" else "!")
            # (con la página del armado a la vista, en su renglón: sus piezas se pintan por encima de lo que flota)
            if _mejora(2831) and self.b_actualizar.isHidden() and not self.panel_trabajo.isVisible():
                self._aviso_flota()
            elif (self.panel_trabajo.isVisible() and self.trabajo_qml is not None and not accion
                  # (25-dic) ya en el final la pastilla no se ve, y la versión lista necesita su botón: esos, en la franja
                  and self.b_actualizar.isHidden() and not self.trabajo_qml.raiz.property("final")):
                self._aviso_en_pagina(texto)             # (24-dic) en la pastilla de la página: la franja la empujaba 30 px
                return
            else:
                estaba = self.aviso.isVisible()
                self._aviso_fijo()
                self.aviso.show()
                if not estaba and not piezas.quieto():
                    self._aviso_crece()
            if not hasattr(self, "t_aviso"):
                self.t_aviso = QTimer(self, singleShot=True)
                self.t_aviso.timeout.connect(lambda: None if self.b_actualizar.isVisible() else self._aviso_se_va())
            self.t_aviso.start(7000 if tipo in ("info", "ok") and not accion else 20000)

        # (23-dic, mejora 2831, VISTO cuadro a cuadro en Ajustes: al tocar un interruptor salía el aviso, la página entera
        # bajaba 35 px y el ratón quedaba sobre la ficha de arriba; en el Inicio, el astrolabio se encogía de golpe) el
        # aviso flota debajo del menú, a su medida, entra y sale suave y no mueve nada. El de la versión nueva, que se
        # queda, sigue en su renglón
        _flotando = _aviso_yendo = False
        _v_aviso = 0.0

        def _aviso_entero(self, _e=None):
            """(24-dic) Un clic en la cápsula enseña el aviso completo (nada sale al pasar el ratón: la persona, 1-dic)."""
            todo = getattr(self, "_aviso_todo", "")
            if not todo or self._aviso_yendo:
                return
            self._aviso_todo = ""
            self.aviso_t.setText(todo)
            self.aviso.setCursor(Qt.ArrowCursor)
            if self._flotando:
                self._colocar_aviso()
            else:                                        # (25-dic) la franja fija (la que lleva botón): en dos renglones si hace falta
                self.aviso_t.setWordWrap(True)
            self.t_aviso.start(max(9000, self.t_aviso.remainingTime()))

        def _aviso_en_pagina(self, texto):
            """(24-dic, la persona: «sigue puliendo la interfaz y sus animaciones») Con la página del trabajo a la vista, los avisos
            salen en SU pastilla, que nace y se va sola; la franja de arriba entraba de golpe y bajaba la página entera."""
            ev = getattr(self, "_eventos", None)
            if ev is None:
                ev = self._eventos = {"armadas": [], "revisiones": []}
            ev["n_aviso"] = ev.get("n_aviso", 0) + 1
            ev["avisos"] = (ev.get("avisos") or [])[-4:] + [{"t": texto, "n": ev["n_aviso"]}]
            self.trabajo_qml.poner_eventos({k: v for k, v in ev.items() if not k.startswith("_")})

        def _aviso_crece(self):
            """(24-dic) La franja fija (la que lleva botón) se abre en 240 ms en vez de empujar la página de golpe."""
            alto = self.aviso.sizeHint().height()
            a = self._anim_crece = QVariantAnimation(self, startValue=0, endValue=alto, duration=240,
                                                     easingCurve=QEasingCurve(QEasingCurve.OutCubic))
            self.aviso.setMaximumHeight(0)
            a.valueChanged.connect(lambda v: self.aviso.setMaximumHeight(int(v)))
            a.finished.connect(lambda: self.aviso.setMaximumHeight(16777215))
            a.start()

        def _aviso_flota(self):
            estaba = self._flotando and self.aviso.isVisible()
            if not self._flotando:
                self._flotando = True
                self.aviso.hide()
                self._hueco_aviso = self.cielo.layout().indexOf(self.aviso)
                self.cielo.layout().removeWidget(self.aviso)
            desde = 0.0 if not estaba else self._v_aviso if self._aviso_yendo else 0.45     # (otro encima: un respingo)
            self._aviso_yendo = False
            self._colocar_aviso()
            self._mover_aviso(1.0 if piezas.quieto() else desde)
            self.aviso.show()
            self.aviso.raise_()
            if not piezas.quieto():
                self._animar_aviso(1.0, 240)

        def _aviso_fijo(self):
            if not self._flotando:
                return
            self._flotando = self._aviso_yendo = False
            an = getattr(self, "_anim_aviso", None)
            if an is not None:
                an.stop()
            self.aviso.setGraphicsEffect(None)
            self.aviso_t.setWordWrap(False)
            self.aviso.setMinimumSize(0, 0)
            self.aviso.setMaximumSize(16777215, 16777215)
            self.cielo.layout().insertWidget(max(0, self._hueco_aviso), self.aviso)

        def _colocar_aviso(self):
            """Centrado debajo del menú y tan ancho como su texto; si no cabe, en más renglones."""
            if not self._flotando:
                return
            a, m = self.aviso, self.cielo.layout().contentsMargins()
            tope = self.cielo.width() - m.left() - m.right()
            letra = max(14, piezas.px(23))           # (VISTO a 2300 de ancho: con sus 14 px fijos no se leía)
            if letra != getattr(self, "_letra_aviso", 14):
                self._letra_aviso = letra
                for et in (self.aviso_t, self.aviso_h):
                    et.setStyleSheet("font-size: %dpx;" % letra)
            self.aviso_t.setWordWrap(False)
            a.setMinimumSize(0, 0)
            a.setMaximumSize(16777215, 16777215)
            a.ensurePolished()
            a.layout().invalidate()
            ancho = a.layout().sizeHint().width() + piezas.px(20)
            if ancho > tope:
                self.aviso_t.setWordWrap(True)
                a.layout().invalidate()
                ancho = tope
            alto = a.layout().totalHeightForWidth(ancho) if a.layout().hasHeightForWidth() else 0
            a.setFixedSize(ancho, max(alto, a.layout().minimumSize().height()))
            abajo = self.nav.mapTo(self.cielo, QPoint(0, self.nav.height())).y()
            self._sitio_aviso = QPoint((self.cielo.width() - ancho) // 2, abajo + max(1, piezas.px(2)))
            self._mover_aviso(self._v_aviso)

        def _mover_aviso(self, v):
            self._v_aviso = v = float(v)
            self.aviso.move(self._sitio_aviso - QPoint(0, int(round((1.0 - v) * piezas.px(20)))))
            ef = self.aviso.graphicsEffect()
            if v >= 0.999:
                if ef is not None:
                    self.aviso.setGraphicsEffect(None)       # quieto, sin efecto: no cuesta nada
                return
            if ef is None:
                from PySide6.QtWidgets import QGraphicsOpacityEffect
                ef = QGraphicsOpacityEffect(self.aviso)      # (una franja de 36 px de alto: no es una pieza grande)
                self.aviso.setGraphicsEffect(ef)
            ef.setOpacity(max(0.0, v))

        def _animar_aviso(self, hasta, ms):
            an = getattr(self, "_anim_aviso", None)
            if an is None:
                an = self._anim_aviso = QVariantAnimation(self)
                an.setEasingCurve(QEasingCurve.OutCubic)
                an.valueChanged.connect(lambda v: self._mover_aviso(v) if self._flotando else None)
                an.finished.connect(lambda: self.aviso.hide() if self._aviso_yendo else None)
            an.stop()
            an.setDuration(ms)
            an.setStartValue(float(self._v_aviso))
            an.setEndValue(float(hasta))
            an.start()

        def _aviso_se_va(self):
            if piezas.quieto() or not self.aviso.isVisible():
                self.aviso.hide()
                return
            if not self._flotando:                       # (24-dic) la fija se cierra, no desaparece: la página sube con ella
                a = self._anim_crece = QVariantAnimation(self, startValue=self.aviso.height(), endValue=0, duration=200,
                                                         easingCurve=QEasingCurve(QEasingCurve.OutCubic))
                a.valueChanged.connect(lambda v: self.aviso.setMaximumHeight(int(v)))
                a.finished.connect(lambda: (self.aviso.hide(), self.aviso.setMaximumHeight(16777215)))
                a.start()
                return
            self._aviso_yendo = True
            self._animar_aviso(0.0, 180)

        def _estado(self, texto, tipo="ok", ayuda=None):
            """La pastilla de arriba a la derecha: un punto de color y pocas palabras («Todo listo», «Trabajando»)."""
            color = {"ok": ESMERALDA.name(), "warn": AMBAR, "error": ROJO, "oro": "#D9A441"}.get(tipo, TENUE)
            self.b_log.setText(texto)
            # (19-nov, la persona: «que no abrume») con todo en orden y quieto no se ve: solo trabajando o con avisos
            # (1.9.33, 1-dic, la persona sobre la pastilla «● Trabajando»: «elimina esto») ya NO se ve nunca: el estado
            # lo cuenta la pantalla de trabajo y el registro se abre desde el menu del logo («Ver lo que va haciendo»)
            self.b_log.setVisible(False)
            self._estado_vivo = (color, tipo)          # (1.6.0) el punto late (mas rapido trabajando)
            self._latir_estado()
            repulir(self.b_log, tipo=tipo)
            if ayuda is not None:
                self.b_log.setToolTip(ayuda + "\n\nClic: ver lo que va haciendo")

        def _latir_estado(self):
            color, tipo = getattr(self, "_estado_vivo", (TENUE, "ok"))
            if not hasattr(self, "t_latido"):
                self.t_latido = QTimer(self, interval=90)
                self.t_latido.timeout.connect(self._latir_estado)
            # (15-dic, mejora 1192) la pastilla no se ve desde la 1.9.33: el reloj de 90 ms despertaba la ventana 11 veces
            # por segundo para nada. Solo corre con la pastilla a la vista; _estado lo vuelve a llamar si reaparece
            if not self.b_log.isVisible():
                self.t_latido.stop()
                return
            if not self.t_latido.isActive():
                self.t_latido.start()
            if self.isMinimized():                   # (1.9.12) minimizada no se dibuja
                return
            f = 0.5 + 0.5 * math.sin(time.monotonic() * (5.0 if tipo == "oro" else 2.0))
            self.b_log.setIcon(QIcon(piezas.punto_latido(color, piezas.px(24), f)))

        def _brillos(self):
            """(1.6.0) Botones, pastillas y pestañas brillan suave al pasar el raton."""
            import animacion
            colores = {"chip": piezas.ORO, "chip2": piezas.ORO, "segb": piezas.ORO, "pill": "#7CF5C0",
                       "boton_verde": "#B8FFE0", "cancelar": piezas.ORO, "pill_tipo": piezas.ORO,
                       "pill_vista": piezas.ORO, "boton": piezas.ORO, "borde": piezas.ORO, "estado": piezas.ORO}
            # (1.9.37) las pestañas ya no: el aro dorado no va con la «Pastilla blanca mate» (su :hover del estilo basta)
            # (18-nov, la persona: «al pasar el mouse se ve redondeado, muy mal») el brillo se pintaba como pastilla o
            # con 16 px fijos encima de botones de 9-12 px: dos formas a la vez. Ahora usa el radio REAL de cada boton
            # (el de su estilo), asi el brillo calza con el borde.
            import re
            hoja = QApplication.instance().styleSheet() + "\n" + self.styleSheet()     # manda la ultima regla
            radios = {}
            for n in colores:
                m = re.findall(r"#%s\b[^{]*\{[^}]*?border-radius:\s*(\d+)px" % n, hoja)
                radios[n] = float(m[-1]) if m else 10.0
            for b in self.findChildren(QPushButton):
                n = b.objectName()
                if n in colores:
                    animacion.brillo_al_pasar(b, colores[n], radios[n])
            r = piezas.px(40)                       # la barra del Inicio: el radio del panel (dock_r)
            for b, color, abierto in ((self.b_nombre, piezas.ORO, "der"), (self.b_plantillas, piezas.ORO, "ambos"),
                                      (self.b_trailer, "#B8FFE0", "izq")):
                animacion.brillo_al_pasar(b, color, r, abierto)

        def _tipo_texto(self):
            return self.c_tipo.currentText() if hasattr(self, "c_tipo") else \
                dict(TIPOS).get(self.est.get("tipo_evento", "xv"), "XV años")

        _titulo_sala = False

        def _titulo_espera(self, espera):
            """(1.9.29, la persona eligio la propuesta 5 del Inicio: el mosaico de fotos y, con el material soltado, el
            nombre del evento en grande) En la sala de espera el titulo es el nombre (el que se escribio; si no, el de
            la carpeta soltada); al salir de la espera vuelve «Un clic y listo». Mientras se mira el material o se arma,
            el titulo es de ellos: aqui no se toca."""
            if self.trabajo is not None or self.flujo is not None:
                self._titulo_sala = False
                return
            if espera:
                nombre = self.e_nombre.text().strip() if hasattr(self, "e_nombre") else self.est.get("nombre_xv", "")
                if not nombre and self._carpetas:
                    nombre = os.path.basename(str(self._carpetas[0]).rstrip("\\/"))
                if nombre:
                    # (piezas.Titulo pinta el texto tal cual: sin «&amp;»; solo fuera los < > de las etiquetas)
                    corto = nombre if len(nombre) <= 30 else nombre[:29].rstrip() + "…"
                    self.titulo.setText(corto.replace("<", "").replace(">", ""))
                    self.sala.titulo = nombre
                    self.sala.update()
                    self._titulo_sala = True
                    return
            if self._titulo_sala:
                self._titulo_sala = False
                self.titulo.setText(TITULO_INICIO)

        def _sub(self, texto, tipo=""):
            """El renglón de debajo del título. (24-dic, «menos texto») listo para empezar = " ": ya lo dice el botón «Empezar»; guarda su
            sitio para que las fichas no salten cuando aparece «Analizando…»."""
            import i18n                                  # (8-dic, mejora 68)
            self.sub.decir(i18n.traducir(texto), lambda: repulir(self.sub, tipo=tipo))
            # (1.6.0) vacio no ocupa lugar; trabajando no se ve (la maqueta: solo «Trabajando…», pasos y versiones)
            self.sub.setVisible(bool(texto) and self.trabajo is None and not self.panel_trabajo.isVisible())

        def _pintar_evento(self, *_):
            tipo = self._tipo_texto()
            nombre = self.e_nombre.text().strip() if hasattr(self, "e_nombre") else self.est.get("nombre_xv", "")
            if self._titulo_sala:                                     # (1.9.29) el nombre nuevo, en el titulo de la sala
                self._titulo_espera(True)
            self.chip_evento.setText(("   %s" % (("%s · %s" % (tipo, nombre)) if nombre else "Pon los nombres"))
                                     .replace("&", "&&"))
            if hasattr(self, "b_nombre"):                             # (19-nov) la barra: solo el nombre
                self.b_nombre.setText(("   " + (nombre or "Pon el nombre")).replace("&", "&&"))
                self.b_nombre.setToolTip("%s · toca para cambiar el nombre" % tipo)
            if getattr(self, "barra_qml", None) is not None:
                self.barra_qml.poner_nombre(nombre or "Pon el nombre", "%s · toca para cambiar el nombre" % tipo)
            if self.chip_evento.icon().isNull():                      # el lapiz, dibujado («✎» no esta en la fuente)
                self.chip_evento.setIconSize(QSize(14, 14))
                self.chip_evento.setIcon(icono_trazo("lapiz", "#EBCB8F", 14))

        def _cambio_plantillas(self, _=None, vacio_ok=False):
            if not vacio_ok and not any(b.isChecked() for b in self._pastillas()):
                quien = self.sender()                             # siempre al menos una, de un formato u otro
                (quien if quien in self._pastillas() else self.pills[motor.VERSIONES[0]]).setChecked(True)
            for pills in (self.pills, self.pills_v):
                for v, b in pills.items():
                    b.setIcon(self._palomita if b.isChecked() else QIcon())
                    b.setText((" " if b.isChecked() else "") + VERSION_TEXTO[v])     # un respiro entre palomita y texto
            self._sub_material()
            self._refrescar_barra()

        def _pastillas(self, con_todas=False, con_etiquetas=False):
            """Las pastillas de los dos formatos (y, si se piden, sus botones «Todas» y sus etiquetas)."""
            return list(self.pills.values()) + list(self.pills_v.values()) + (self.bs_todas if con_todas else []) + \
                (self.etqs_formato if con_etiquetas else [])

        def _estimar(self):
            """Segundos que tardara todo, con lo que hay y las versiones elegidas. None si aún no se sabe cuánto de eso está ya
            analizado (25-dic, VISTO en el registro: «Material YA ANALIZADO… estará listo en unas 1.8 h»: sin la cuenta, lo daba
            todo por nuevo)."""
            c = self.material.get("cuenta") or {}
            if (c.get("video") or c.get("dron")) and not (getattr(self, "_faltan_analizar", None) or (0, 0))[1]:
                return None
            return motor.segundos_en_total(self._estimar_partes()) or None

        def _etiquetas_que_salen(self):
            """Los videos que va a sacar «Empezar», como se llama su línea en DaVinci: las filas de la página del armado y lo que
            se cuenta para saber cuánto tarda (_lo_que_sale)."""
            vers = self._horizontal_sale()[0] + ["VERTICAL " + x for x in self._versiones_v()]   # (1.9.41)
            # (19-nov, prueba real: salian 6 videos y solo se veia «1 min») tambien las plantillas marcadas; el
            # VERTICAL 1 min automatico entra cuando el armado lo anuncia (_versiones_vista)
            hay = {i.get("nombre") for i in getattr(self.plantillas, "infos", [])}
            vers += [n for n in sorted(self.plantillas.marcadas) if n in hay]
            # (2-dic, la persona: «supuestamente me va a entregar 3 y solo veo 2») las plantillas HORIZONTALES que
            # salen (la Horizontal 3, la Plantilla 2 como video de más) también tienen su fila: su línea en DaVinci
            # se llama «<NOMBRE> HORIZONTAL» (así la encuentran «lista» y el render)
            est_v = self.est
            if est_v.get("plantilla_base", True) is not False or motor.solo_plantillas_h():
                pl_h = list(est_v.get("plantillas_trailer") or []) + list(est_v.get("plantillas_largas") or [])
                de_motor = motor.plantillas_de_motor(est_v)      # (8-dic) las 6 y 7 ya van como 15 / 30 min
                pl_h = [n for n in pl_h if n not in de_motor]
                if est_v.get("plantilla2_extra") is True and self._hay_plantilla_2():
                    pl_h.insert(0, motor.PLANTILLA_TRAILER_2)
                vers += ["%s HORIZONTAL" % str(n).upper() for n in pl_h if "%s HORIZONTAL" % str(n).upper() not in vers]
            return vers

        def _lo_que_sale(self):
            """(25-dic, mejora 3073) {etiqueta: segundos que dura} de todos los videos que van a salir: los de la página más los que el
            armado agrega solo (el vertical de 1 min, si va siempre, y el del dron)."""
            vers = self._etiquetas_que_salen()
            if "1min" in vers and "VERTICAL 1min" not in vers and not motor._vertical_solo_elegido():
                vers.append("VERTICAL 1min")
            if (self.material.get("cuenta") or {}).get("dron") and _mejora(2350):
                vers.append("VIDEO DRON")
            dura = {str(i.get("nombre")).upper(): float(i.get("dur") or 0)
                    for i in list(getattr(self, "_propias_t", None) or []) + list(getattr(self.plantillas, "infos", None) or [])}
            return {v: dura.get(re.sub(r" HORIZONTAL$", "", v).upper()) or motor.duracion_version(v) for v in vers}

        def _estimar_partes(self, aprendido=True):
            """(23-nov) Lo mismo, paso por paso ({analizar, ia, armar, render, master, revisar}: progreso.py); deja en
            self._nuevos_est los videos sin analizar (al analizar, cuentan ellos). aprendido=False: la cuenta sin
            corregir con los trabajos anteriores (la que se guarda al terminar: motor.guardar_tiempos)."""
            try:
                cuenta = self.material.get("cuenta") or {}
                n = int(cuenta.get("video", 0)) + int(cuenta.get("dron", 0))
                gb = n * 0.4
                nuevos = None                # (18-nov) lo ya analizado no se cuenta otra vez (decia 80 min de mas)
                # (1.8.9, MEDIDO: leer las fichas y medir 700 archivos de D: frenaba la ventana hasta 0,4 s al abrir)
                # la cuenta la hace el hilo de _revisar_material_fondo; aqui solo se usa la ultima
                faltan, total = getattr(self, "_faltan_analizar", None) or (0, 0)
                if total:
                    nuevos = int(round(n * faltan / float(total)))
                    self._ya_analizado = faltan == 0
                self._nuevos_est = n if nuevos is None else nuevos
                if _mejora(3073):
                    salen = self._lo_que_sale()
                    return motor.estimar_partes(n, gb, self._horizontal_sale()[0], [v for v in salen if v.startswith("VERTICAL ")],
                                                getattr(self, "_con_render", True), nuevos, 0, aprendido, est=self.est, salen=salen)
                vert = self._versiones_v() or (["1min"] if n else [])
                try:                             # las plantillas de referencia marcadas tambien se arman (26 s c/u)
                    hay = {i.get("nombre") for i in getattr(self.plantillas, "infos", [])}
                    n_pl = len([x for x in self.plantillas.marcadas if x in hay])
                except Exception:
                    n_pl = 0
                return motor.estimar_partes(n, gb, self._versiones(), vert, getattr(self, "_con_render", True), nuevos,
                                            n_pl, aprendido, est=self.est)       # (5-dic) Optical Flow / Super Scale
            except Exception:
                return None

        def _gb_video(self, version, vertical=False):
            """(1-dic) GB del video terminado de esa duracion, con «Entregar en 4K» y el 3 min de la referencia (solo el
            horizontal se arma como la referencia: el vertical pesa como los demas)."""
            ch = getattr(self, "ch_4k", None)
            cuatro_k = ch.isChecked() if ch is not None else bool(self.est.get("entrega_4k", False))
            return motor.gb_video(version, cuatro_k,
                                  not vertical and self.est.get("tres_min_referencia") is True)

        def _versiones(self):
            """Versiones elegidas del formato horizontal."""
            if motor.solo_plantillas_h():            # (8-dic noche) sin «la de siempre»: solo el video largo que
                return motor.versiones_de_plantilla(self.est)    # piden las Horizontal 3 y 4 (15 y 30 min)
            return [v for v, b in self.pills.items() if b.isChecked()]

        def _versiones_v(self):
            """Versiones elegidas del formato vertical (9:16; lo horizontal entra recortado a lo importante)."""
            return [v for v, b in self.pills_v.items() if b.isChecked()]

        def _texto_versiones(self):
            vs, pls = self._horizontal_sale()             # (1.9.41) con plantilla: su nombre, no «1 min»
            h = ", ".join([VERSION_TEXTO[v] for v in vs] + [t for t, _ in pls])
            vv = ", ".join(VERSION_TEXTO[v] for v in self._versiones_v())
            return h + (((" · " if h else "") + "vertical " + vv) if vv else "")

        def _sub_material(self):
            """(1.6.0) Lo que hay va en las pastillas del panel (en ambar lo que falta) y la hora en que estara listo."""
            m = self.material
            c = m["cuenta"]
            faltan = dict(m["faltan"])
            for tipo, ch in getattr(self, "chips_mat", {}).items():
                ch.setText("   " + _cuantos(c.get(tipo, 0), tipo))         # el aire entre icono y texto (maqueta)
                repulir(ch, tipo="falta" if faltan.get(tipo) else "")
            if hasattr(self, "chip_mat"):            # (19-nov) un solo resumen: lo que falta o lo que hay
                falta = [_cuantos(n, t) for t, n in faltan.items() if n]
                hay = [_cuantos(c.get(t, 0), t) for t in ("foto", "video", "dron") if c.get(t)]
                self.chip_mat.setText("   " + ("Falta " + " y ".join(falta) if falta else
                                               " · ".join(hay) if hay else "Sin material"))
                repulir(self.chip_mat, tipo="falta" if falta else "")
            if hasattr(self, "chip_que"):
                corto = lambda vs: " · ".join(VERSION_TEXTO[v].split()[0] for v in vs) + " min" if vs else ""
                h, vv = corto(self._versiones()), corto(self._versiones_v())
                self.chip_que.setText("   " + (h + (" + vertical " + vv if vv else "") if h else
                                               "Vertical " + vv if vv else "Elige los videos"))
            if hasattr(self, "l_eta"):
                s = self._estimar() if self.trabajo is None else None
                # (1-dic, la persona: «muéstralo a la hora de armar») junto a la hora, lo que pesaran los videos elegidos
                gb = (sum(self._gb_video(v) for v in self._versiones()) +
                      sum(self._gb_video(v, vertical=True) for v in self._versiones_v())) if s else 0.0
                self.l_eta.setText(("Listo a las %s" % time.strftime("%H:%M", time.localtime(time.time() + s)) +
                                    ("  ·  %s" % motor.texto_peso(gb) if gb else "")) if s else "")
            # (1.6.1) la sala de espera: las carpetas flotando y «Empezar», mientras no este trabajando ni mirando otra
            espera = self._en_espera and self.trabajo is None and self.copia is None
            if hasattr(self, "sala"):
                # (24-dic, VISTO cuadro a cuadro: al fallar o cancelar, la ficha de la carpeta salía encima de la página del error y
                # la bajaba de golpe) con esa página puesta, no: llega con el Inicio (_quitar_reserva pasa por aquí)
                tapada = _mejora(2935) and self.hueco_boton.isHidden()
                self.sala.poner(self._carpetas if espera and not tapada else [])
                if not (espera and self._carpetas):
                    self._tira_espera(False)
            if getattr(self, "barra_qml", None) is not None:      # (1.9.32) «Empezar» va en la barra
                self.barra_qml.poner_empezar(bool(espera and self._carpetas))
                self._empezar_espera_cuenta()
            self._titulo_espera(espera)
            if self.trabajo is not None or self.flujo is not None:
                return
            n = len(self._carpetas)
            if m["ok"] and n and self._en_espera:
                # (1.9.29, propuesta 5 del Inicio) «Sala de espera · 9 fotos · 87 videos · 1 dron · Boda · …»
                # (1.9.32, propuesta 3 de la sala) las cuentas van en las fichas de cada carpeta (piezas.Sala)
                self._sub(" ", "ok")
            elif m["ok"]:
                self._sub("")
            elif n:
                self._sub("Falta %s" % " y ".join(_cuantos(k, t) for t, k in m["faltan"]))
            else:                                                 # (24-dic: «menos texto») nada puesto: cómo se empieza, solo a quien
                nuevo = getattr(self, "_novato", None)            # aún no ha hecho ningún evento (el astrolabio lo enseña con un gesto)
                if nuevo is None:
                    self._ver_si_novato()
                self._sub("Suelta la carpeta de tu evento" if nuevo else " ")       # (un espacio: su renglón no salta)
            self.boton.invitar(bool(not n and not m["ok"] and getattr(self, "_novato", None)))

        def _ver_si_novato(self):
            """(24-dic) ¿Ya terminó algún evento en esta computadora? (en su hilo; una vez)"""
            self._novato = False

            def mirar():
                d = os.path.join(rutas.DATOS, rutas.PLANTILLAS_DENTRO)
                return not os.path.isdir(d) or not any(os.path.isdir(os.path.join(d, x)) for x in os.listdir(d))

            def listo(si, error):
                self._novato = bool(si) and error is None
                if self._novato and self.trabajo is None:
                    self._sub_material()
            qt_kit.correr_en_hilo(self, mirar, listo, baja=True)

        def _preanalizar(self):
            """(1.8.2, la persona: «aplica todo») Analiza mientras la persona escribe el nombre y elige: al pulsar
            Empezar casi todo ya esta medido y visto por la IA. Si ya hay uno andando (otra carpeta soltada), el que
            sigue lo encadena al terminar: el analisis es por archivo y lo hecho no se repite."""
            t = getattr(self, "trabajo", None)
            if t is not None and t.isRunning():
                # (4-dic, la persona: «cuando esté renderizando... que solo trabaje el renderizado») con un armado o un
                # render en marcha la IA no mira material nuevo: espera a que termine (_liberar lo empieza)
                self._preanalisis_tras_trabajo = True
                return
            pre = getattr(self, "preanalisis", None)
            if pre is not None and pre.isRunning():
                self._preanalisis_otra = True
                return
            self._preanalisis_otra = False
            self._parar_plan()                       # (22-dic, mejora 2547) el juez de la espera deja libre la tarjeta
            self._escenas_esperar()
            QTimer.singleShot(0, lambda: self._tira_espera(True))       # (22-dic, mejora 2617)
            self._pre_dice, self._pre_t0 = "", time.time()              # (23-dic, mejora 2834) lo que dirá la tira
            self.preanalisis = Preanalisis()
            self._pg_espera = None                       # (mejora 2850) otra cuenta para lo que dice la sala de espera
            self.preanalisis.linea.connect(self._linea_preanalisis)
            self.preanalisis.finished.connect(self._fin_preanalisis)
            self.preanalisis.start()

        def _tira_dice(self):
            """(23-dic, mejora 2834, VISTO: con el disco ocupado la tira de la espera quedó 75 s como una caja vacía) hasta que
            llega lo primero medido dice qué hace el análisis en ese momento: su última línea o, si aún no ha dicho nada,
            que está empezando, con lo que lleva. Se apaga en cuanto hay día que enseñar."""
            if not _mejora(2834):
                return
            t, pre = self.tira_espera, getattr(self, "preanalisis", None)
            if not hasattr(self, "_t_dice"):
                self._t_dice = QTimer(self, interval=500)
                self._t_dice.timeout.connect(self._tira_dice)
            if t is None or pre is None or t.raiz.property("dia") is not None:
                self._t_dice.stop()
                return
            if not self._t_dice.isActive():
                self._t_dice.start()
            if not pre.isRunning() and pre.corrio:
                t.decir("")
                return
            seg = int(time.time() - getattr(self, "_pre_t0", time.time()))
            c = self.material["cuenta"]
            hay = " y ".join(_cuantos(c.get(x, 0), x) for x in ("foto", "video", "dron") if c.get(x))
            t.decir((getattr(self, "_pre_dice", "") or "Empezando a analizar %s" % (hay or "el material")) +
                    ("  ·  lleva %d:%02d" % (seg // 60, seg % 60) if seg >= 5 else ""))

        def _fin_preanalisis(self):
            if getattr(self, "_preanalisis_otra", False) and self.trabajo is None:
                self._preanalizar()
            elif _mejora(2834) and not self.preanalisis.corrio and self.trabajo is None and self._en_espera:
                # (23-dic, mejora 2834) el motor estaba ocupado y el análisis NO corrió: antes decía «Material analizado»
                self._pre_dice = "El análisis espera a que el programa termine otra tarea"
                QTimer.singleShot(5000, lambda: self._preanalizar() if self._en_espera and self.trabajo is None else None)
            elif self.trabajo is None and self._en_espera:
                self._ya_analizado = True
                # (25-dic) y la cuenta también: seguía diciendo que faltaba todo y, al pulsar «Empezar» con el evento ya
                # analizado aquí, el tiempo salía como si nada estuviera hecho (y así se guardaba para aprender)
                c = self.material.get("cuenta") or {}
                self._faltan_analizar = (0, int(c.get("video", 0)) + int(c.get("dron", 0)))
                self._sub_material()
                self._sub(" ", "ok")
                QTimer.singleShot(1500, lambda: None if any(hasattr(d, "hay_dia") and d.hay_dia() for _n, d in self._escenas())
                                  else self._tira_espera(False))    # (22-dic, mejora 2617) sin horas que enseñar, sin tira
                self._adelantar_davinci()
                self._adelantar_plan()

        def _adelantar_plan(self):
            """(8-dic, la persona: «planifica los espacios para que el armado solo se ponga y listo») Material analizado
            y esperando «Empezar»: el plan de cada plantilla marcada se hace ya en el proceso aparte, por debajo de lo
            normal (motor.plan_adelantado); lo que mide queda guardado y el armado solo pone. Si empieza un armado, se
            para (el armado lo hace él). (22-dic, mejora 2547) y ahí mismo el juez mira las tomas elegidas
            (motor._juez_adelantado): lo cuenta la línea de la sala de espera."""
            if self.trabajo is not None:
                return
            if getattr(self, "_plan_adelantando", False):
                self._plan_otra = True               # el que corre es de antes (otra carpeta, otras plantillas): se
                self._parar_plan()                   # corta y, al irse, empieza el de ahora
                return
            self._plan_adelantando, self._plan_otra = True, False
            turno = self._plan_turno = getattr(self, "_plan_turno", 0) + 1
            import trabajo_aparte

            def cuenta(_p, texto):
                m = re.match(r"juez (\d+)$", str(texto))
                if m and self.trabajo is None and self._en_espera and self._plan_turno == turno:
                    self._sub("Revisando tus tomas  ·  %s" % m.group(1), "ok")
                elif str(texto) == "las demas" and self.trabajo is None and self._en_espera and self._plan_turno == turno:
                    self._sub(" ", "ok")                 # (3200) lo suyo ya está; las demás plantillas, sin decir nada
            # (23-dic, VISTO) guardado en la ventana: suelto, Python lo destruía en el OTRO hilo al acabar (puede tumbar el
            # programa) y se perdía lo último que había contado
            avisa = self._avisa_plan = qt_kit.Avisador(cuenta)

            def hacer():
                try:
                    hecho, res = trabajo_aparte.correr_y_esperar(
                        "plan_adelantado", {"juez": True, "todas": True}, registro.info, avance=avisa,
                        seguir=lambda: self.trabajo is None and self._plan_turno == turno)
                except rutas.Detenido:
                    return None
                return res if hecho else None

            def listo(res, error):
                self._plan_adelantando = False
                if getattr(self, "_plan_otra", False):
                    self._plan_otra = False
                    if self.trabajo is None and self._en_espera:
                        self._adelantar_plan()
                    return
                if error is None and res and self.trabajo is None and self._en_espera:
                    self._sub(" ", "ok")
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _mirar_las_demas(self):
            """(28-dic, mejora 3200; la persona: «si luego quiero armar otra plantilla, listo, no debe volver a analizar») Con el evento
            terminado y la PC libre (nada en marcha, DaVinci cerrado y sitio en la tarjeta), el juez mira las tomas de las demás plantillas:
            la próxima ya no espera. Si no es buen momento, lo vuelve a intentar a los 5 min. Lo corta cualquier trabajo que empiece."""
            libre = lambda: self.trabajo is None and self.flujo is None and self.copia is None      # noqa: E731
            if getattr(self, "_demas_va", False) or getattr(self, "_demas_listo", False) or not _mejora(3200):
                return
            otra_vez = lambda: QTimer.singleShot(300000, self._mirar_las_demas)                    # noqa: E731
            if not libre() or self._en_espera:                # (en la sala de espera ya lo hace _adelantar_plan)
                if self.trabajo is None:
                    otra_vez()
                return
            self._demas_va = True

            def hacer():
                import rendimiento
                import trabajo_aparte
                sitio = rendimiento.vram_libre_gb()
                if motor.resolve_abierto() or (sitio is not None and sitio < 9.0):
                    return None
                hecho, _res = trabajo_aparte.correr_y_esperar("plan_adelantado", {"juez": True, "todas": True}, registro.info,
                                                              seguir=lambda: libre() and not self._en_espera)
                return hecho

            def listo(hecho, error):
                self._demas_va = False
                self._demas_listo = bool(hecho and error is None)
                if not self._demas_listo and self.trabajo is None:
                    otra_vez()
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _parar_plan(self):
            """(22-dic) El plan adelantado que esté corriendo ya no vale: se le pide parar (lo que miró queda guardado)."""
            self._plan_turno = getattr(self, "_plan_turno", 0) + 1

        def _plan_al_dia(self):
            """(22-dic, mejora 2547) Cambió lo que se va a armar mientras se espera «Empezar»: a los 4 s sin más cambios, el
            plan y el juez van con lo elegido ahora (lo ya mirado no se mira otra vez)."""
            if not getattr(self, "_ya_analizado", False) or not self._en_espera or self.trabajo is not None:
                return
            t = getattr(self, "_t_plan_al_dia", None)
            if t is None:
                t = self._t_plan_al_dia = QTimer(self)
                t.setSingleShot(True)

                def toca():
                    pre = getattr(self, "preanalisis", None)
                    if self._en_espera and self.trabajo is None and not (pre is not None and pre.isRunning()):
                        self._adelantar_plan()
                t.timeout.connect(toca)
            t.start(4000)

        def _adelantar_davinci(self):
            """(8-dic, la persona: «la opción más rápida») Material analizado y esperando «Empezar»: DaVinci se abre ya,
            ESCONDIDO, en un hilo (motor.abrir_davinci_escondido) y el armado no espera su arranque (20-28 s). Si en
            motor.ESCONDIDO_MIN no se arma, se cierra; también al cerrar el programa (_apagar_todo)."""
            if self.trabajo is not None or getattr(self, "_escondido_abriendo", False) or editores.propio():
                return
            self._escondido_abriendo = True

            def listo(desde, error):
                self._escondido_abriendo = False
                if error is None and desde:
                    self._davinci_escondido = desde
                    QTimer.singleShot(int(motor.ESCONDIDO_MIN * 60 * 1000),
                                      lambda d=desde: self._cerrar_davinci_escondido(d))
            qt_kit.correr_en_hilo(self, lambda: motor.abrir_davinci_escondido(registro.info), listo, baja=True)

        def _soltar_davinci(self):
            """(25-dic, VISTO) Tras cancelar o fallar, el DaVinci del armado sigue ESCONDIDO por si se continúa: 15 GB de memoria
            y 10 de tarjeta. Si en motor.ESCONDIDO_MIN nadie arma, se cierra, como el que espera «Empezar»."""
            desde = rutas.davinci_sin_ventana_desde()
            if desde:
                self._davinci_escondido = desde
                QTimer.singleShot(int(motor.ESCONDIDO_MIN * 60 * 1000), lambda d=desde: self._cerrar_davinci_escondido(d))

        def _cerrar_davinci_escondido(self, desde):
            """Pasados motor.ESCONDIDO_MIN sin armar: fuera (motor.cerrar_davinci_escondido mira que siga escondido,
            que sea ESE y que nadie arme: uno a la vista o con un armado nunca se cierra)."""
            if self.trabajo is not None or getattr(self, "_davinci_escondido", None) != desde:
                return
            self._davinci_escondido = None
            self._cerrar_escondido_aparte(desde)

        def _cerrar_escondido_aparte(self, desde=0.0):
            """(8-dic) motor.cerrar_davinci_escondido en el proceso aparte (trabajo_aparte): sus llamadas a DaVinci no
            sueltan el candado de Python y, desde un hilo de aquí, la ventana se trabó 3 s (VISTO al abrir). desde=0:
            el que haya escondido (uno que quedó de antes). Sin proceso aparte, en el hilo, como antes."""
            def hacer():
                if not motor.davinci_sin_ventana_abierto():
                    return False
                import trabajo_aparte
                hecho, res = trabajo_aparte.correr_y_esperar("cerrar_escondido_aparte", {"desde": desde},
                                                             registro.info)
                return res if hecho else motor.cerrar_davinci_escondido(
                    desde or rutas.davinci_sin_ventana_desde(), registro.info)
            qt_kit.correr_en_hilo(self, hacer, lambda r, e: None, baja=True)

        def _tira_espera(self, si, empieza=False):
            """(22-dic, mejora 2617) La tira de la sala de espera (qml/AnalisisEspera.qml): lo que el análisis va midiendo.
            Su sitio se guarda a la vez que salen las fichas (después nada salta) y la pieza se arma 0,7 s más tarde, con
            las fichas ya quietas. Solo con la sala a la vista y si al astrolabio le queda sitio; si no, se va y se suelta."""
            h = getattr(self, "_hueco_tira", None)
            if h is None:
                return
            alto = piezas.px(146 + 18)
            si = bool(si and _mejora(2617) and self.trabajo is None and self.barra_qml is not None and not self.sala.isHidden())
            if si and h.isHidden() and self.hueco_boton.height() - alto < max(165, piezas.px(230)):
                si = False
            if si == (not h.isHidden()):
                return
            if si:
                h.setFixedHeight(alto)
                h.show()
                # el material de ESTA sala (lo de otro evento, fuera): sus horas salen antes de medirlo
                self._rutas_mat, self._rutas_t = {}, 0.0
                self._rutas_mat_al_dia()
                QTimer.singleShot(700, self._tira_ya)
                return
            h.hide()
            t, self.tira_espera = self.tira_espera, None
            for nombre, datos in self.__dict__.get("_esc_datos") or []:
                if nombre == "datos_analisis":
                    datos.poner_tira(None)
                    if self.trabajo is None and not empieza:      # sin «Empezar»: ese evento ya no está en la sala
                        datos.terminar()
            if t is not None:
                t.widget.hide()
                QTimer.singleShot(4000, t.widget.deleteLater)

        def _tira_ya(self):
            h = self._hueco_tira
            if h.isHidden() or self.tira_espera is not None:
                return
            if getattr(self, "popup_abierto", None) is not None or self.trabajo_qml is None or self._raton_moviendose():
                QTimer.singleShot(RATON_MIRA_MS, self._tira_ya)
                return
            self._raton_espera_t0 = None
            try:
                import barra_qml
                t = barra_qml.EsperaQML(h)
                h.layout().addWidget(t.widget)
                self.tira_espera = t
                self._tira_dice()
                for nombre, datos in self._escenas():
                    if nombre == "datos_analisis":
                        if not datos.en_espera():        # se soltó antes de que naciera la página de trabajo
                            datos.esperar()
                        datos.poner_tira(t.entregar)
            except Exception as ex:
                self._escena_falla("la tira de la espera", ex)
                h.hide()

        def _linea_preanalisis(self, m):
            """Si ya se pulso Empezar, el avance del analisis se ve como el del trabajo; si no, en una linea discreta."""
            if self.trabajo is not None:
                self._linea(m)
                return
            self._escenas_linea(m.strip(), solo="datos_analisis")     # (22-dic) lo medido espera ya puesto a «Empezar»
            if m.startswith("  @"):                      # solo datos para la página
                return
            if not SOLO_PAGINA.match(m):
                registro.info("[preanalisis] " + m)
                if m.strip() and not re.match(r"\s*(AVISO|Aviso|Bóveda|Tope)\b", m):     # (mejora 2834) lo que hace ya
                    k = re.match(r"\s+(\d+)/(\d+)\s+([^|]+)", m)
                    self._pre_dice = ("Midiendo %s de %s: %s" % (k.group(1), k.group(2), k.group(3).strip()) if k
                                      else m.strip().split(":")[0].split("(")[0].rstrip(" .…"))[:90]
            a = re.match(r"\s+(\d+)/(\d+)\s+(\S.*)$", m)
            if _mejora(2850):                            # (23-dic) media hora con «la ia local revisa cada toma…», sin decir
                import progreso                          # por dónde va: lo mismo que cuenta la página del trabajo
                if getattr(self, "_pg_espera", None) is None:
                    self._pg_espera = progreso.Progreso(PASOS_VISTA, ETAPAS_VISTA)
                pg, antes = self._pg_espera, self._pg_espera.ahora
                pg.linea(m)
                if pg.ahora != antes and pg.ahora and self.flujo is None:
                    k = re.search(r"\d[\d.]* de \d[\d.]*", pg.ahora)     # (24-dic: «menos texto») lo que hace lo cuenta la tira
                    self._sub("Analizando  ·  %s" % k.group(0) if k else "Analizando…")
            elif a and self.flujo is None:
                self._sub("Analizando  ·  %s de %s" % (a.group(1), a.group(2)))
            elif m.startswith(("La IA local", "Viendo cada toma", "El oído")) and self.flujo is None:
                self._sub("Analizando…")

        def _revisar_material_fondo(self):
            """Lo mismo, pero contando los archivos en otro hilo: recorrer 1 MATERIAL frenaba la ventana unos 60 ms
            cada vez que cambiaba la carpeta y justo al abrir."""
            def listo(res, error):
                if error is not None:
                    self._avisar("No pude revisar 1 MATERIAL: %s" % error, "error")
                elif res:
                    self._revisar_material(res)
            qt_kit.correr_en_hilo(self, self._material_y_faltan, listo)

        @staticmethod
        def _material_y_faltan():
            """(1.8.9) En el hilo: lo que hay y cuantos archivos faltan por analizar (fichas + tamaños)."""
            try:
                mudadas = motor.seguir_mudadas(registro.info)     # (22-dic, mejora 2630) la carpeta que la persona movió
            except Exception as ex:
                mudadas = {}
                registro.info("Carpetas movidas: no se pudieron buscar (%s)." % ex)
            res = _material_contado()
            if mudadas:
                res["_mudadas"] = mudadas
            return res

        def _contar_material(self):
            """_material_contado en su hilo; espera el resultado con la ventana viva. None si falló o si se cierra. (25-dic) Al
            pulsar «Empezar» con el análisis de la espera a medias, lo que ya hizo no se cuenta como por hacer."""
            from PySide6.QtCore import QEventLoop
            bucle, caja = QEventLoop(), {}

            def listo(res, error):
                caja["res"], caja["error"] = res, error
                bucle.quit()
            qt_kit.correr_en_hilo(self, _material_contado, listo)
            if not caja:
                bucle.exec()
            if caja.get("error") is not None:
                self._avisar("No pude revisar 1 MATERIAL: %s" % caja["error"], "error")
            return caja.get("res")

        def _revisar_material(self, hecho=None, faltan=False):
            """hecho: la cuenta ya hecha en un hilo; faltan=True: esa cuenta no trae los que faltan por analizar (se piden)."""
            try:
                self.material = hecho or motor.revisar_material()
            except Exception as ex:
                self._avisar("No pude revisar 1 MATERIAL: %s" % ex, "error")
                return
            mudadas = self.material.pop("_mudadas", None)
            if mudadas:                              # (2630) el evento sigue desde el sitio nuevo de su carpeta
                self._carpetas = [c for c in (motor.leer_estado().get("carpetas") or []) if isinstance(c, str)]
                self._avisar("Moviste la carpeta del evento y la encontré: %s" % " · ".join(mudadas.values()))
            if "_faltan" in self.material:
                self._faltan_analizar = self.material.pop("_faltan")
            elif hecho is None or faltan:            # revisado aqui mismo: la cuenta de lo analizado, en el hilo
                self._faltan_analizar = None         # (25-dic) la de antes era de otro material: hasta que llegue, no se dice tiempo
                def listo_faltan(res, error):
                    if error is None and res:
                        self._faltan_analizar = res
                        self._sub_material()
                qt_kit.correr_en_hilo(self, lambda: __import__("analizar_material").cuantos_faltan(), listo_faltan)
            for tipo, (t, n, e) in self.tarjetas.items():
                cuantos = self.material["cuenta"][tipo]
                falta = dict(self.material["faltan"]).get(tipo)
                import animacion
                animacion.contar(n, cuantos)                   # (1.6.0) el numero sube contando
                if falta:
                    e.setText("Faltan %d" % falta if cuantos else "Vacía: agrega %s" % (
                        "al menos 8 fotos" if tipo == "foto" else "videos"))
                else:
                    e.setText("" if cuantos else "Opcional")   # (1.6.0) lo que esta bien no se repite
                repulir(t, estado="falta" if falta else "ok")
                repulir(e, estado="falta" if falta else "ok")
            for d in rutas.CARPETAS.values():
                if os.path.isdir(d) and d not in self.vigia.directories():
                    self.vigia.addPath(d)
            self._sub_material()
            if self.analisis is None and self.trabajo is None:
                self._cargar_organizacion()

        def _arranque(self):
            rutas.crear_carpetas()
            import apagar                                # (29-nov) lo que dejó una vez anterior (IA, armado, oído)
            qt_kit.correr_en_hilo(self, lambda: apagar.restos(registro.info), lambda r, e: None, baja=True)
            # (8-dic) un DaVinci ESCONDIDO que quedó de antes (programa cerrado mientras abría o con un armado cortado):
            # nadie lo ve ni lo usa; se guarda y se cierra con su Quit (nunca con un armado en marcha)
            self._cerrar_escondido_aparte()
            self._revisar_material_fondo()
            self._estado("Revisando…", "", "Chequeo de arranque…")     # (1.6.0) en la pastilla, no en una franja
            self.cheq = Chequeo()
            self.cheq.fin.connect(self._fin_chequeo)
            self.cheq.start()
            self._ver_davinci()
            if os.environ.get("TRAILER_PRUEBA_ARRASTRE"):                # en la prueba: sin internet ni tareas del sistema
                return
            QTimer.singleShot(2500, self._comprobar_licencia)            # (1.9.19) licencia: al abrir y cada 12 h
            QTimer.singleShot(5000, self._ofrecer_continuar)             # (1.9.40) un armado que quedo a medias
            QTimer.singleShot(200, self._api_al_abrir)                   # (2-dic) la API, si quedó encendida (ya)
            QTimer.singleShot(1800, self._mirar_editores)                # (25-dic) qué editores hay en este equipo
            QTimer.singleShot(12000, self._aviso_antivirus)             # (30-nov) guia de la excepcion del antivirus
            QTimer.singleShot(15000, self._ia_por_defecto)               # (1-dic) las IA grandes se bajan solas
            self.t_lic = QTimer(self)
            self.t_lic.timeout.connect(self._comprobar_licencia)
            self.t_lic.start(12 * 3600 * 1000)
            self.t_prueba = QTimer(self)                                 # (24-dic) el anillo de la prueba gratis se vacía
            self.t_prueba.timeout.connect(self._ver_prueba)
            self.t_prueba.start(5 * 60 * 1000)
            QTimer.singleShot(4000, self._buscar_actualizacion)          # actualizaciones: al abrir y cada 4 h
            self.t_act = QTimer(self)
            self.t_act.timeout.connect(self._buscar_actualizacion)
            self.t_act.start(4 * 3600 * 1000)
            if rutas.CONGELADO and rutas.ES_WIN:                          # la tarea programada (con el programa cerrado)
                import actualizar_fondo
                qt_kit.correr_en_hilo(self, actualizar_fondo.asegurar_programada,
                                      lambda r, e: registro.info("Tarea de actualizaciones: %s" % (e or r)))
                self._mirar_casa()                                        # (24-dic) la carpeta elegida al instalar; con ella o sin ella, lo que se apartó al actualizar
            elif rutas.CONGELADO and rutas.ES_MAC:                        # Mac: se arrastra a Aplicaciones, sin instalador
                import tareas                                             # lo que hacia el .pkg lo hace el programa al abrirse
                qt_kit.correr_en_hilo(self, tareas.primer_arranque, self._fin_primer_arranque)

        def _fin_primer_arranque(self, r, e):
            import actualizar_fondo
            registro.info("Primer arranque (Mac): %s" % (e or r))
            if actualizar_fondo.app_de_paso():                            # abierta desde el disco, sin arrastrarla
                QTimer.singleShot(6000, lambda: self._avisar(
                    "Arrastra Tráiler automático a Aplicaciones y ábrelo desde ahí: así se actualiza solo.", "warn"))

        def _fin_chequeo(self, res):
            """(1.6.0) El chequeo de arranque va a la pastilla de estado (ya no a una franja fija)."""
            mal = [(n, d) for n, ok, d in res if not ok]
            self._chequeo = (len(res), mal)
            if self.trabajo is not None:                 # (19-nov) no pisa «Trabajando» (ni oculta la pastilla)
                return
            detalle = "\n".join("· " + (d if ok else "Falta: " + d) for n, ok, d in res)
            # (1.8.5, la persona: «elimina eso») sin la pastilla «1 aviso»: lo que falta ya lo dice Ajustes
            # (Inteligencia, Programa) y queda en el registro; arriba solo se ve trabajando
            if mal:
                registro.info("Chequeo de arranque:\n" + detalle)
            self._estado("Todo listo", "ok", "Chequeo de arranque: %d de %d en orden." % (len(res) - len(mal), len(res)))
            QTimer.singleShot(800, self._revisar_permisos)
            if not getattr(self, "_liberado_al_abrir", False):       # (23-nov) Google y Claude fuera + prioridad alta
                self._liberado_al_abrir = True
                qt_kit.correr_en_hilo(self, lambda: __import__("liberar").al_abrir(registro.info, trabajando=False),
                                      lambda r, e: None, baja=True)

        # ---- (1.8.2, la persona: «un popup con todos los permisos... si ya tiene todos ya no sale») permisos.py
        def _revisar_permisos(self, despues=None):
            import permisos

            def listo(res, error):
                if error is not None or res is None:
                    return
                faltan = permisos.faltan(res)
                if despues is not None:
                    despues(faltan)
                    return
                if faltan and self.trabajo is None:
                    self._pedir_permisos(faltan)
            qt_kit.correr_en_hilo(self, permisos.revisar, listo)

        def _pedir_permisos(self, faltan, mensajes=()):
            import permisos
            lista = "\n".join("·  %s: %s" % (p["nombre"], p["para"]) for p in faltan)
            previo = ("\n\n" + "\n".join(mensajes)) if mensajes else ""
            tr = __import__("i18n").traducir
            # (25-dic) cada uno con su dibujo, una palabra y su candado (EscenaAviso «permisos»); para qué es, tras la flecha
            de = {"scripting": ("corte", "DaVinci"), "escribir": ("carpeta", "Guardar"), "carpetas": ("escudo", "Carpetas"), "discos": ("disco", "Discos"),
                  "rutas_largas": ("etiqueta", "Rutas"), "disco_mac": ("disco", "Disco")}
            cuales = [dict(zip(("i", "t"), de.get(p.get("id"), ("candado", p["nombre"])))) for p in faltan]
            for c in cuales:
                c["t"] = tr(c["t"])
            if self._popup((previo + ("" if rutas.ES_WIN else "\n\nActiva «Tráiler automático» en cada lista.")).strip(),
                           ("Dar permisos", "Ahora no"), "aviso", icono="candado", mas=lista, escena={"es": "permisos", "cuales": cuales, "fotos": []},
                           titulo="Falta un permiso" if len(faltan) == 1 else "Faltan %d permisos" % len(faltan),
                           # (20-nov) Enter/Esc = «Ahora no»: lo que pide administrador solo con un CLIC a proposito
                           # (en una prueba un Enter suelto lo acepto y Windows lo dio sin preguntar)
                           primario=1) != 0:
                return
            self._avisar("Dando los permisos…")

            def hecho(msj, error):
                msj = list(msj or []) + ([str(error)] if error is not None else [])

                def revisado(siguen):
                    if siguen:
                        self._pedir_permisos(siguen, msj)
                    else:
                        self._avisar("Listo: el programa tiene todos los permisos.", "ok")
                self._revisar_permisos(revisado)
            qt_kit.correr_en_hilo(self, lambda: permisos.dar(faltan), hecho)

        def _ver_davinci(self):
            if editores.propio():                        # (25-dic) se arma sin él
                return
            if self.trabajo is not None:
                self.punto.setStyleSheet("color:#F2F4F5; font-size:16px; padding: 0 10px;")
                return
            if getattr(self, "dv", None) is not None and self.dv.isRunning():
                return
            self.dv = EstadoDV()
            self.dv.fin.connect(self._pintar_davinci)
            self.dv.start()

        def _pintar_davinci(self, r):
            if r is None:
                return
            ok, proyecto = r
            self.punto.setStyleSheet("color:%s; font-size:16px; padding: 0 10px;" % ("#F2F4F5" if ok else AMBAR))
            self.punto.setToolTip("DaVinci Resolve abierto%s" % (" · " + proyecto if proyecto else "") if ok else
                                  "DaVinci Resolve cerrado: ▶ lo abre solo")

        # ============================================================== material: agregar / soltar
        def _agregar(self, tipo):
            filtros = {"foto": "Fotos (*.jpg *.jpeg *.png *.heic *.tif *.tiff *.webp)",
                       "video": "Videos (*.mp4 *.mov *.mkv *.avi *.mxf *.m4v *.mts)",
                       "dron": "Videos de dron (*.mp4 *.mov *.mkv *.m4v)"}
            archivos, _ = QFileDialog.getOpenFileNames(self, "Agregar a %s" % motor.NOMBRE_CARPETA[tipo],
                                                       os.path.expanduser("~"), filtros[tipo] + ";;Todo (*)")
            if archivos:
                self._recibir(archivos, tipo)

        # ---- soltar una carpeta: se mira, se pregunta lo justo, se copia ordenada y se arma el trailer solo
        def dragEnterEvent(self, e):
            # (7-dic) mientras ARMA: la carpeta de otro evento va a la cola de eventos (_encolar), sin hoja encima
            if e.mimeData().hasUrls() and self.trabajo is not None and self.flujo is None:
                e.acceptProposedAction()
                if self._isla_puesta():              # (25-dic) se inclina hacia ella: se ve que la recibe
                    self.isla.arrastra(True, e.position())
                return
            # (1.6.0) tambien mientras mira o toma otra carpeta: lo soltado espera su turno (_cola_soltar)
            if e.mimeData().hasUrls() and self.trabajo is None and self.flujo in (None, "mirando", "copiando"):
                e.acceptProposedAction()
                if self._isla_puesta():              # (25-dic) la pieza se abre y se inclina hacia la carpeta
                    self.isla.arrastra(True, e.position())
                    return
                titulo, texto = "Suelta aquí", ""             # (24-dic: «menos texto») lo cuenta la flecha que entra en la carpeta
                s = self._soltar_a_qml()
                if s is not None:                    # (24-dic, mejora 2932) sube a su sitio, y al soltar va a la esmeralda
                    s.mostrar(titulo, texto)
                else:
                    self.hoja.mostrar("soltar", titulo, texto, icono="↓")

        def _soltar_fuera(self):
            """Ya no hay nada encima de la ventana (o lo soltado no era un archivo)."""
            if self.isla is not None:
                self.isla.arrastra(False)
            self.hoja.ocultar("soltar")
            if getattr(self, "soltar_qml", None) is not None:
                self.soltar_qml.ocultar()

        def dragMoveEvent(self, e):
            if self._isla_puesta():
                self.isla.arrastra(True, e.position())
            super().dragMoveEvent(e)

        def dragLeaveEvent(self, e):
            self._soltar_fuera()

        def dropEvent(self, e):
            archivos = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            if archivos and self._isla_puesta() and self.paginas.currentIndex() in (4, 5):
                # (25-dic) con Isla, un video soltado en Horizontal o Vertical es una plantilla, como en las páginas de siempre
                import plantillas_ui
                if all(a.lower().endswith(plantillas_ui.VIDEO_EXT) for a in archivos):
                    self._soltar_fuera()
                    e.acceptProposedAction()
                    f = self._soltar_plantillas_trailer if self.paginas.currentIndex() == 4 else self._soltar_plantillas
                    QTimer.singleShot(0, lambda: f(archivos))
                    return
            s = getattr(self, "soltar_qml", None)
            cae = bool(archivos) and s is not None and s.a_la_vista()
            if not cae:
                self._soltar_fuera()
            if archivos:
                e.acceptProposedAction()
                if _mejora(1061) and hasattr(self, "sala"):   # (15-dic) las fichas nuevas salen de donde cayó
                    self.sala.poner_origen(e.position())      # (en la ventana)
                self._recibir(archivos)
                if cae:                              # (24-dic, mejora 2932) después de _recibir: ya se está en el Inicio
                    self._soltar_cae(s)

        def _soltar_cae(self, s):
            """(24-dic, mejora 2932) La tarjeta de «Suelta aquí» se mete en la esmeralda, que la recibe con su onda; de ahí
            salen después las fichas de la sala."""
            if self.boton.isHidden() or self.hueco_boton.isHidden() or self.paginas.currentIndex() != 0:
                s.ocultar()
                return
            punto = self.boton.mapTo(self, self.boton.esmeralda().toPoint())
            if _mejora(1061):
                self.sala.poner_origen(punto)
            s.caer(punto, self.boton.recibir)

        def _recibir(self, archivos, tipo=None):
            """Lo soltado (o elegido con «Agregar…», con su tipo): primero se mira sin copiar nada."""
            if self.trabajo is None and (getattr(self, "_final_fijo", False) or
                                         _mejora(2935) and self.hueco_boton.isHidden()):
                # (2-dic) la pantalla final da paso a lo nuevo (24-dic: y la de un armado que falló: si a los 7 s aún miraba lo
                # soltado, _quitar_reserva se iba sin hacer nada y el error se quedaba puesto)
                self._volver_del_final()
            if self.trabajo is not None and tipo is None and self.flujo is None:
                # (7-dic, la persona eligió la «cola de eventos») soltado mientras arma = OTRO evento: a la cola (fuera
                # del soltar: un popup dentro del soltar deja al Explorador esperando)
                QTimer.singleShot(0, lambda: self._encolar(archivos))
                return
            if self.trabajo is not None or self.flujo in ("datos", "cuenta", "pregunta"):
                self._avisar("Espera a que termine lo que está haciendo y vuelve a soltar el material.", "warn")
                return
            if self.copia is not None or self.flujo is not None:      # (1.6.0) mirando otra: esta espera su turno
                self._cola_soltar.append((archivos, tipo))
                self._avisar("La agrego en cuanto termine con la anterior.")
                return
            self.flujo = "mirando"
            self._soltado = (archivos, tipo)
            self._ir("Inicio")
            import i18n
            self.titulo.setText(i18n.traducir("Mirando…"))
            self._sub(" ")
            qt_kit.correr_en_hilo(self, lambda: (motor.examinar_origen(archivos, tipo), motor.evento_actual(),
                                                 motor.es_evento_nuevo()), self._recibido)

        def _recibido(self, r, error):
            archivos, tipo = self._soltado
            if error is not None or not r:
                self._fin_flujo("No pude leer lo que soltaste: %s" % error, "error")
                return
            examen, (ev_nombre, ev_fecha), terminado = r
            c = examen["cuenta"]
            otros = motor.texto_otros(examen["otros"])
            if not sum(c.values()):
                self._fin_flujo("Ahí no encontré fotos ni videos que sirvan%s." % ((" (" + otros + ")") if otros else ""),
                                "warn")
                return
            # (1.5.7, la persona: «se vuelva a arrastrar otra carpeta, solo la unes al análisis») sin preguntar: se une al
            # evento que hay; si ese ya está terminado (con su EVENTO TERMINADO), lo soltado empieza uno nuevo y el
            # material del anterior se guarda por dentro (no se borra nada)
            anterior = (ev_nombre or terminado) if tipo is None and terminado else None
            if getattr(self, "_cola_item", None) is not None and not anterior and any(self.material["cuenta"].values()):
                anterior = ev_nombre or "evento anterior"    # (7-dic) uno de la cola es SIEMPRE otro evento
            # (2-dic, la persona: «siempre se borra el nombre del evento y se pierde el material, no recuerda nada»)
            # volver a soltar las MISMAS carpetas de un evento ya terminado (para armarlo otra vez) no es un evento
            # nuevo: su nombre y su material se quedan
            if anterior and self._mismo_material(archivos):
                registro.info("Se soltó otra vez el material de «%s»: sigue siendo ese evento." % anterior)
                anterior = None
            self._copiar(archivos, tipo, examen, anterior)

        def _mismo_material(self, archivos):
            """¿Todo lo soltado es (o está dentro de) las carpetas del evento actual, o las contiene?"""
            try:
                actuales = [os.path.normcase(os.path.abspath(c)) for c in motor.leer_estado().get("carpetas") or []]
            except Exception:
                return False
            if not actuales or not archivos:
                return False
            for a in archivos:
                n = os.path.normcase(os.path.abspath(a))
                if not any(n == c or n.startswith(c + os.sep) or c.startswith(n + os.sep) for c in actuales):
                    return False
            return True

        def _copiar(self, archivos, tipo, examen, anterior):
            self.hoja.ocultar()
            self.flujo = "copiando"
            self._evento_nuevo = anterior is not None or not any(self.material["cuenta"].values())
            self._tipo_copia = tipo
            c = examen["cuenta"]

            def vestir():
                # (24-dic, VISTO por un revisor: con archivos sueltos, que sí se copian, la barra se iba y volvía en un cuadro, el
                # título saltaba con el texto de antes y «Cancelar la copia» salía de golpe) lo de antes se va y lo nuevo llega
                antes = self._foto_escrito(barra=True, sala=True) if _mejora(2933) else None
                de = self._rect_astro()
                self._copia_a_la_vista = True
                import i18n
                self.titulo.setText(i18n.traducir("Copiando…"))
                self._sub("%d fotos · %d videos · %d dron  ·  %.1f GB" % (c["foto"], c["video"], c["dron"],
                                                                          examen["bytes"] / 1e9), "ok")
                self.boton.poner_estado("trabajando", centro="Copiando")
                self.boton.poner_progreso(0.0)
                self.dock.hide()                     # (1.6.0) mientras toma el material, sin el panel de abajo
                self.chip_cancelar.show()
                if antes is not None:
                    self.titulo.ya()
                    self.boton._viaja = True         # (sin la barra tiene más sitio y baja un poco: va, no salta)
                    try:
                        self.paginas.widget(0).layout().activate()
                        self._astro_a_su_lado()
                    finally:
                        self.boton._viaja = False
                    a = self._rect_astro()
                    mueve = abs(a.height() - de.height()) + abs(a.top() - de.top()) > 6 and self.boton.isVisible()
                    self.llegada.preparar([(self.titulo, 90, 230), (self.adornos[0], 110, 260), (self.adornos[1], 110, 260),
                                           (self.sub, 130, 210), (self.sala, 130, 220), (self.chip_cancelar, 150, 200)])
                    self.fundido.irse(antes[0], 100, dy=piezas.px(14), viaje=(self.boton, de, a, 300) if mueve else None,
                                      al_empezar=self.llegada.empezar, zona=antes[1])
            self.copia = Copia(archivos, tipo, examen, anterior)
            # (23-dic, mejora 2834, VISTO cuadro a cuadro: con la carpeta usada donde está, esto duraba 60-90 ms: el
            # astrolabio se hacía máquina, la barra se iba, salía «Cancelar la copia» y todo volvía) solo si de verdad tarda
            if _mejora(2834):
                self._copia_a_la_vista = False
                # (24-dic, mejora 2932) copiando: ya terminó (o solo cuenta) y espera a que la tarjeta llegue a la esmeralda
                QTimer.singleShot(400, lambda yo=self.copia: vestir() if self.copia is yo and yo.isRunning() and yo.copiando
                                  else None)
            else:
                vestir()
            # _fin_copia suelta self.copia cuando el hilo AUN no acaba de salir de run(): si Qt destruye un QThread que
            # sigue corriendo, cierra el programa sin avisar (paso 1 vez de 4 en la prueba). Aqui queda vivo hasta el final.
            self._hilos_vivos = [h for h in getattr(self, "_hilos_vivos", []) if h.isRunning()] + [self.copia]
            self.copia.avance.connect(self._avance_copia)
            self.copia.fin.connect(self._fin_copia)
            self.copia.start()

        _copia_a_la_vista = True

        def _avance_copia(self, f, nombre, i, n):
            if not self._copia_a_la_vista:           # (mejora 2834) todavía no se ve la copia
                return
            self.boton.poner_progreso(min(0.99, f))
            self._sub("%d %%  ·  %d de %d  ·  %s" % (int(f * 100), i, n, nombre[:44]), "ok")

        def _cancelar_copia(self):
            if self.copia is not None:
                self.copia.cancelar = True
                self._sub("Cancelando la copia…")

        # (23-dic, mejora 2834, VISTO: la carpeta «Boda Ana y José» entraba a la sala como «XV años», el tipo del evento
        # de antes, y así se iba a armar)
        TIPO_EN_NOMBRE = (("boda", re.compile(r"\b(bodas?|novios|wedding|matrimonio)\b", re.I)),
                          ("xv", re.compile(r"\b(xv|quince|quincea[ñn]era|15 ?a[ñn]os)\b", re.I)))
        # (24-dic) y si no dice ninguna fiesta pero sí otra cosa («Torneo de futbol», «Viaje a Tikal»), es un «Otro». Solo palabras
        # que no son el sitio de una boda ni un apellido: ni «restaurante», ni «club de tenis», ni «Carreras»
        OTRO_EN_NOMBRE = re.compile(
            r"\b(deportes?|torneos?|partidos?|f[uú]tbol|b[aá]squet(bol)?|basket(ball)?|voleibol|marat[oó]n|ciclismo|crossfit|"
            r"viajes?|vacaciones|excursi[oó]n|desfile|concierto|productos?|recetas?)\b", re.I)

        def _tipo_de_la_carpeta(self):
            """El tipo que dice el nombre de la carpeta soltada, si dice uno solo y la persona no ha puesto el nombre del
            evento (quien lo puso ya eligió el tipo en ese mismo cuadro)."""
            if self.e_nombre.text().strip() or not self._carpetas:
                return
            nombres = " ".join(re.sub(r"[_\-.]+", " ", os.path.basename(str(c).rstrip("\\/"))) for c in self._carpetas)
            tipos = [t for t, rx in self.TIPO_EN_NOMBRE if rx.search(nombres)] or (
                ["otro"] if self.OTRO_EN_NOMBRE.search(nombres) else [])
            if not tipos and rutas.mejora(3271):         # (29-dic) «BODA 62/03 VIDEO ORIGINAL/DRON»: lo dice la carpeta de arriba
                import otro
                de_arriba = otro.fiesta_de(otro.carpetas_de_arriba(self._carpetas))
                tipos = [de_arriba] if de_arriba else []
            i = self.c_tipo.findData(tipos[0]) if len(tipos) == 1 else -1
            if i >= 0 and i != self.c_tipo.currentIndex():
                registro.info("El nombre de la carpeta dice «%s»: el evento queda de ese tipo." % self.c_tipo.itemText(i))
                antes = self.c_tipo.currentData()
                self.c_tipo.setCurrentIndex(i)       # (de ahí cambia su música, como al elegirlo a mano)
                self.est["tipo_evento"] = tipos[0]
                try:                                 # y guardado YA: el análisis que empieza ahora lo lee del estado
                    motor.poner_datos_evento(dict({"tipo_evento": tipos[0]}, **({"tipo_fiesta": antes} if tipos[0] == "otro" and antes else {})))
                except Exception as ex:
                    registro.info("No se guardó el tipo del evento: %s" % ex)

        def _fin_copia(self, res):
            # (23-dic, mejora 2834) de «Mirando…» a la sala, UN solo cambio (sin el cuadro con el astrolabio cortado por el
            # título) y la de antes que se funde
            s = getattr(self, "soltar_qml", None)
            if s is not None and s.volando():        # (24-dic, mejora 2932) la tarjeta aún va a la esmeralda: enseguida
                QTimer.singleShot(30, lambda: self._fin_copia(res))
                return
            # (24-dic, mejora 2933, VISTO cuadro a cuadro: dos astrolabios a la vez, el grande tapando el nombre del evento) el
            # astrolabio VIAJA a su sitio de la sala (más chico y más arriba), y el título nuevo llega cuando se fue el otro
            en_inicio = self.paginas.currentIndex() == 0 and self.trabajo is None
            viaja = (_mejora(2933) and en_inicio and self.isVisible() and not self.isMinimized() and not piezas.quieto()
                     and self.boton.isVisible())
            de = self._rect_astro() if viaja else None
            sin_barra = self.dock.isHidden()         # (la copia tardó y la barra se fue: vuelve con lo demás)
            foto = zona = fichas = None
            arriba = self.paginas.mapTo(self.cielo, QPoint(0, 0))
            if viaja:
                foto, zona = self._foto_escrito(sala=True) or (None, None)
                if self.sala.isVisible():
                    fichas = QRect(self.sala.mapTo(self.paginas, QPoint(0, 0)), self.sala.size())
            elif _mejora(2834) and self.paginas.currentIndex() == 0:
                foto = self._foto_pagina()
            # (con «menos movimiento» también de una vez, sin foto: VISTO, salía un cuadro con el astrolabio cortado por el título)
            if foto is None and not viaja and not (_mejora(2933) and en_inicio and self.isVisible()):
                self._fin_copia_2(res)
                return
            self.boton._viaja = viaja                # (su tamaño nuevo, sin rehacer el video a medio viaje: resizeEvent)
            self.paginas.setUpdatesEnabled(False)
            try:
                self._fin_copia_2(res)
                self.titulo.ya()                     # (24-dic, mejora 2936) el nombre del evento, con su ancho, antes de medir
                pre = getattr(self, "preanalisis", None)
                if pre is not None and pre.isRunning():
                    self._tira_espera(True)          # con las fichas, a la vez: no se encoge dos veces
                if viaja:                            # (si se fue el aviso rojo de un error, las páginas suben: medir ya ahí)
                    self.cielo.layout().activate()
                self.paginas.widget(0).layout().activate()
                self._astro_a_su_lado()
            finally:
                self.boton._viaja = False
                self.paginas.setUpdatesEnabled(True)
            if self.paginas.currentIndex() == 0 and self.trabajo is None:
                a = self._rect_astro() if viaja else None
                if viaja and self.boton.isVisible():
                    corre = arriba - self.paginas.mapTo(self.cielo, QPoint(0, 0))
                    de.translate(QPointF(corre))
                    # (otra carpeta a una sala que ya estaba: el astrolabio no se mueve, solo cambia lo escrito)
                    mueve = abs(a.height() - de.height()) + abs(a.top() - de.top()) > 6
                    if fichas is not None and foto is not None and not mueve:      # y sus fichas se corren solas: fuera de la foto
                        p = QPainter(foto)
                        p.setCompositionMode(QPainter.CompositionMode_Clear)
                        p.fillRect(fichas, Qt.transparent)
                        p.end()
                        zona = zona.subtracted(QRegion(fichas))
                    t0 = 200 if mueve else 60        # (con 150 el nombre salía debajo del astrolabio, que aún iba de camino)
                    self.llegada.preparar([(self.titulo, t0, 260), (self.adornos[0], t0 + 40, 300),
                                           (self.adornos[1], t0 + 40, 300), (self.sub, t0 + 60, 240)]
                                          + ([(self.sala, 150, 220)] if mueve else []))      # (cuando el astrolabio ya subió)
                    self.fundido.irse(foto, 120, dy=-piezas.px(34), viaje=(self.boton, de, a, 340) if mueve else None,
                                      al_empezar=self.llegada.empezar, zona=zona, corre=corre)
                    if sin_barra and self.barra_qml is not None:
                        self.barra_qml.entrar(t0)
                elif foto is not None:
                    self.fundido.empezar(foto, 220)

        def _deja_inicio(self):
            """(24-dic, mejora 2935, VISTO cuadro a cuadro: al pulsar «Empezar» el astrolabio, el título y la barra desaparecían en
            un cuadro y el centro quedaba vacío 0,4 s) Lo que hay en el Inicio justo antes de esconderlo: la foto de lo escrito y
            de la barra, dónde está el astrolabio y su esmeralda. None si no toca."""
            if not (_mejora(2935) and self.paginas.currentIndex() == 0 and self.trabajo_qml is not None and self.isVisible()
                    and not self.isMinimized() and not piezas.quieto() and self.boton.isVisible()):
                return None
            self.llegada.fin()
            foto, zona = self._foto_escrito(barra=True, sala=True, tira=True) or (None, None)
            return foto, self._rect_astro(), zona, self.boton.esmeralda()

        def _por_la_esmeralda(self, antes):
            """(24-dic, mejora 2935) Se entra al armado POR la esmeralda: el astrolabio se acerca y se deshace, y detrás llega la
            página del armado (Trabajo.qml, «entra»)."""
            if antes is None or self.paginas.currentIndex() != 0:
                return
            foto, de, zona, g = antes
            k = 1.34                                 # crece alrededor de la esmeralda
            a = QRectF(de.left() - g.x() * (k - 1), de.top() - g.y() * (k - 1), de.width() * k, de.height() * k)
            # (se deshace antes de que llegue el «0 %», que sale por delante: Trabajo.qml, «entra»)
            self.fundido.irse(foto, 130, dy=piezas.px(26), viaje=(self.boton, de, a, 300, (40, 210)), zona=zona,
                              al_empezar=self.trabajo_qml.entra_ya)

        def _foto_escrito(self, barra=False, sala=False, tira=False):
            """(24-dic, mejora 2933) (foto, QRegion) de lo escrito bajo el astrolabio —sin él— tal como se ve, en coordenadas de
            las páginas; barra: también la de abajo; sala: las fichas; tira: la de la espera. None si no toca (_foto_pagina)."""
            if self.paginas.currentIndex() != 0:
                return None
            self.titulo.ya()
            zona = QRegion()
            for w in ([self.titulo, *self.adornos, self.sub, self.chip_videos, self.chip_editar, self.chip_render, self.chip_cancelar]
                      + ([self.dock] if barra else []) + ([self.sala] if sala else []) + ([self._hueco_tira] if tira else [])):
                if w.isVisible():
                    zona |= QRegion(QRect(w.mapTo(self.paginas, QPoint(0, 0)), w.size()))
            if zona.isEmpty():
                return None
            self.boton._viaja = True
            try:
                foto = self._foto_pagina(zona)
            finally:
                self.boton._viaja = False
            return (foto, zona) if foto is not None else None

        def _rect_astro(self):
            """(24-dic, mejora 2933) El astrolabio, en coordenadas de las páginas (donde pinta animacion.Fundido)."""
            return QRectF(QPointF(self.boton.mapTo(self.paginas, QPoint(0, 0))), QSizeF(self.boton.size()))

        def _fin_copia_2(self, res):
            self.copia = None
            self.chip_cancelar.hide()
            self.dock.show()
            self.boton.poner_estado("listo")
            self.titulo.setText("Material ordenado")
            if "error" in res:
                self._revisar_material()
                self._fin_flujo("Copia cancelada: lo ya copiado queda guardado." if res.get("cancelada")
                                else "No se pudo copiar: %s" % res["error"], "warn" if res.get("cancelada") else "error")
                return
            c = res["copiados"]
            partes = ["%d %s" % (n, motor.NOMBRE_CARPETA[t].lower()) for t, n in c.items() if n]
            resumen = ("En su carpeta: " if res.get("en_su_sitio") else "Ordenado: ") + (
                " · ".join(partes) if partes else "nada nuevo")
            if self._evento_nuevo and self._tipo_copia is None:
                # (2-dic, la persona: «sigue borrando el nombre cuando lo pongo y luego coloco el material») los textos
                # son los que quedaron en el estado: motor.archivar_material ya borró los del evento anterior y dejó
                # los que se escribieron DESPUÉS de terminarlo (antes se vaciaban siempre aquí)
                try:
                    est_n = motor.leer_estado()
                except Exception:
                    est_n = {}
                for w, k in ((self.e_nombre, "nombre_xv"), (self.e_frase, "frase"), (self.e_fecha, "fecha_lugar")):
                    w.setText(str(est_n.get(k) or ""))
                self.est.update({k: est_n.get(k, "") for k in ("nombre_xv", "frase", "fecha_lugar")})
                i = self.c_tipo.findData(est_n.get("tipo_evento"))
                if i >= 0 and self.c_tipo.currentData() == "otro" and i != self.c_tipo.currentIndex():
                    self.c_tipo.setCurrentIndex(i)           # (25-dic) el anterior era un «Otro»: este vuelve a la fiesta de antes
                    self.est["tipo_evento"] = est_n["tipo_evento"]
            try:                                         # (1.6.0) la lista de la sala de espera
                self._carpetas = [c for c in (motor.leer_estado().get("carpetas") or []) if isinstance(c, str)]
            except Exception:
                pass
            self._en_espera = True
            if _mejora(2834) and self._evento_nuevo and self._tipo_copia is None and getattr(self, "_cola_item", None) is None:
                self._tipo_de_la_carpeta()
            self._chips_editable(False)                  # (19-nov) material nuevo esperando: editar el de antes, no
            self._falta_datos = self._tipo_copia is None and (self._evento_nuevo or not self.e_nombre.text().strip())
            # (25-dic) primero se cuenta y después se dice: el tiempo y el «ya analizado» salían con la cuenta del material de ANTES
            # (un evento nuevo detrás de uno analizado se daba por analizado y no se adelantaba nada en la espera)
            self._ya_analizado = False
            self._revisar_material(res.get("material"), faltan=True)
            seg = self._estimar()                        # (1.5.7) en cuanto tiempo estara listo
            if seg:
                if self._ya_analizado:
                    resumen = "Material YA ANALIZADO: elige la plantilla y pulsa Empezar  ·  " + resumen
                resumen += "  ·  estará listo en " + motor.texto_tiempo(seg)
            if res["ya_estaban"]:
                resumen += "  ·  %d ya estaban" % res["ya_estaban"]
            otros = motor.texto_otros(res["otros"])
            if otros:
                resumen += "\nNo se usan: " + otros
            if res.get("archivado") and res["archivado"][1]:
                resumen += "\nEvento nuevo: el anterior ya estaba terminado (su material queda guardado por dentro)."
            if self.material["ok"] and not getattr(self, "_ya_analizado", False):
                self._preanalizar()
            elif self.material["ok"]:                   # (8-dic) ya analizado: DaVinci escondido, listo para armar
                self._adelantar_davinci()
            self.l_copia.setText(resumen.split("\n")[0].split("  ·  ")[0])      # corto: cabe en una linea junto al boton
            registro.info("Soltado. " + resumen.replace("\n", "  ·  "))         # (24-dic: «menos texto») en la ventana ya lo dice su ficha
            item = getattr(self, "_cola_item", None)
            if item is not None:                         # (7-dic) un evento de la cola: sus datos y a armar, solo
                self._cola_item = None
                if self.material["ok"]:
                    self.e_nombre.setText(item.get("nombre_xv") or "")
                    self.e_frase.setText("")
                    self.e_fecha.setText("")
                    i = self.c_tipo.findData(item.get("tipo_evento"))
                    if i >= 0:
                        self.c_tipo.setCurrentIndex(i)
                    self._falta_datos = False
                    registro.info("Cola de eventos: «%s» listo, a armar." % motor.nombre_en_cola(item))
                    self.hoja.ocultar()
                    self.flujo = None
                    QTimer.singleShot(0, self._armar_flujo)
                    return
                self._cola_fallo(item, "le falta material (%s)" % ", ".join(
                    "%d %s" % (n, motor.NOMBRE_CARPETA[t].lower()) for t, n in self.material["faltan"]))
            if not self.material["ok"]:
                self._fin_flujo("")                      # (lo que falta, en el renglón de la sala y su ficha en ámbar)
            elif self._tipo_copia is not None or not self.ch_auto.isChecked() or self._cola_soltar:
                # (1.6.0) sala de espera: no arma solo; se pueden soltar mas carpetas y empieza al pulsar el boton
                self._fin_flujo("")
            elif self._evento_nuevo or not self.e_nombre.text().strip():
                # (9-dic, la persona, con la captura del cuadro «¿De quién es el evento?»: «elimina esto») evento nuevo
                # sin nombres: ya no se piden; queda en la sala y arma con «Empezar» (sin nombre: «MI BODA» / «MIS XV»,
                # rutas.titulo_videos; quien quiera el nombre lo pone tocando el nombre del evento: _editar_nombre)
                self._fin_flujo("")
            else:
                self._cuenta_atras()

        def _cuenta_atras(self):
            """Mismo evento con material nuevo: arma solo en unos segundos, salvo que se cancele."""
            self.flujo = "cuenta"
            self._quedan = 6

            def tic():
                if self.flujo != "cuenta":
                    self.t_cuenta.stop()
                    return
                if isla and (isla._haciendo or getattr(self, "popup_abierto", None) is not None):
                    return                       # (con Isla la sala sigue a la mano: mientras pone el nombre o elige otra carpeta, la cuenta espera)
                self._quedan -= 1
                if self._quedan <= 0:
                    self.t_cuenta.stop()
                    self._armar_flujo()
                elif isla:
                    isla.cuenta(self._quedan, ahora_no)
                else:
                    self.hoja.titulo.setText("Empiezo en %d" % self._quedan)
            isla = self.isla if self._isla_puesta() else None        # (25-dic) en su pastilla, con la sala a la vista
            if isla:
                def ahora_no():
                    self._fin_flujo("")
                    isla.cuenta(0, None)
                isla.cuenta(5, ahora_no)
            else:
                self.hoja.mostrar("cuenta", "Empiezo en 5", "", [("Armar ya", self._armar_flujo, True),
                                                                 ("Ahora no", lambda: self._fin_flujo(""), False)], icono="✓")
            self.t_cuenta = QTimer(self)
            self.t_cuenta.timeout.connect(tic)
            self.t_cuenta.start(1000)

        def _armar_flujo(self):
            self.hoja.ocultar()
            if self.flujo == "cuenta" and self._isla_puesta():
                self.isla.cuenta(0, None)
            self.flujo = None
            self.titulo.setText(TITULO_INICIO)
            self._play(auto=True)

        def _fin_flujo(self, texto, tipo="info"):
            self.hoja.ocultar()
            self.flujo = None
            self.titulo.setText(TITULO_INICIO)
            if texto:
                self._avisar(texto, tipo)
            self._sub_material()
            item = getattr(self, "_cola_item", None)
            if item is not None:                         # (7-dic) el de la cola no llegó a armarse: se salta
                self._cola_item = None
                self._cola_fallo(item, texto)
            if self._cola_soltar and self.trabajo is None:           # (1.6.0) la siguiente carpeta que esperaba turno
                archivos, tipo_c = self._cola_soltar.pop(0)
                QTimer.singleShot(0, lambda: self._recibir(archivos, tipo_c))

        # ============================================================== cola de eventos (7-dic)
        # (la persona eligió «cola de eventos: sueltas 2 o 3 eventos y el programa los arma uno tras otro, por ejemplo
        # de noche») Mientras arma, la carpeta de otro evento que se suelte va a la cola (motor.encolar_evento, con sus
        # nombres y su tipo); también desde el menú del logo («Cola de eventos»). Al terminar BIEN un armado sigue el
        # primero de la cola a los 20 s (_seguir_cola): se suelta como evento nuevo (el terminado queda guardado) y se
        # arma solo con lo elegido (versiones, plantillas, ajustes). Si falla, la cola espera; si a uno le falta
        # material o su carpeta ya no está, se salta y sigue el siguiente.
        def _encolar(self, archivos):
            carpetas = [a for a in archivos if os.path.isdir(a)]
            if not carpetas:
                self._avisar("Para la cola de eventos suelta la CARPETA del evento (no archivos sueltos).", "warn")
                return
            if self._mismo_material(carpetas):
                self._avisar("Esa carpeta ya es del evento de ahora: no va a la cola.", "warn")
                return
            # (25-dic) el tipo que ya dice el nombre de la carpeta («XV Valeria»); si no lo dice, el del evento de ahora
            dicen = [t for t, rx in self.TIPO_EN_NOMBRE if rx.search(" ".join(os.path.basename(os.path.normpath(x)) for x in carpetas))]
            tipo_c = dicen[0] if len(dicen) == 1 else self.c_tipo.currentData()
            nombre_c = os.path.basename(os.path.normpath(carpetas[0]))
            cuando = "cuando termine lo que está armando" if self.trabajo is not None else "después del próximo armado"
            # (25-dic, la persona: «menos texto y más motions») el mismo cuadro en los dos estilos: su carpeta llega y se forma detrás del que se
            # está armando (isla.EscenaCola); de quién es, en pastillas
            import isla
            w, leer = isla.forma_cola(TIPOS, tipo_c, self._isla_puesta(), arma=self.trabajo is not None)
            r = piezas.preguntar(self, "«%s»" % nombre_c, "", ("Poner en la cola", "Cancelar"), "info", 0, escape=1,
                                 contenido=w)
            if r != 0:
                return
            try:
                cola = motor.encolar_evento(carpetas, *leer())
            except Exception as ex:
                self._avisar("No se pudo poner en la cola: %s" % ex, "error")
                return
            nombre = motor.nombre_en_cola(cola[-1])
            self._sigue_a_la_pagina()                 # (9-dic) «Sigue: …» en la página del armado
            registro.info("Cola de eventos: + «%s» (%s) · %d en la cola." % (nombre, "; ".join(carpetas), len(cola)))
            self._avisar("En la cola: «%s» · se arma %s (%d en la cola)." % (nombre, cuando, len(cola)))

        def _menu_cola(self):
            """El menú del logo > «Cola de eventos»: lo que espera turno; agregar, empezar ya o vaciar.
            (8-dic, mejora 65) Con lo que tarda cada uno y la hora en que estará todo (sus carpetas se cuentan en un
            hilo), y «Cambiar el orden»."""
            try:
                cola = motor.leer_cola()
            except Exception:
                cola = []
            if cola and not getattr(self, "_cola_medida", None):
                if getattr(self, "_midiendo_cola", False):       # (otro clic mientras cuenta las carpetas: ya viene)
                    return
                self._midiendo_cola = True

                def medir():
                    return [motor.medir_evento_cola(e) for e in cola]

                def listo(r, error):
                    self._midiendo_cola = False
                    self._cola_medida = r if error is None else [None] * len(cola)
                    try:
                        self._menu_cola()
                    finally:
                        self._cola_medida = None
                qt_kit.correr_en_hilo(self, medir, listo, baja=True)
                return
            medidas = getattr(self, "_cola_medida", None) or [None] * len(cola)
            libre = self.trabajo is None and self.copia is None and self.flujo is None
            sala = bool(getattr(self, "_en_espera", False) and self._carpetas)
            if cola:
                prog = getattr(self, "_progreso", None)
                t = max(time.time(), float(getattr(prog, "_fin", None) or 0) if not libre else 0.0)
                filas = []
                for i, (e, m) in enumerate(zip(cola, medidas)):
                    dur = None
                    if m and m[0]:
                        try:                              # (25-dic) m[2]: los que aún no están analizados
                            salen = self._lo_que_sale()
                            dur = motor.segundos_en_total(motor.estimar_partes(
                                m[0], m[1], self._horizontal_sale()[0], [v for v in salen if v.startswith("VERTICAL ")],
                                getattr(self, "_con_render", True), m[2], est=dict(self.est or {}, carpetas=["en cola"]), salen=salen))   # (3113) sus voces, sin limpiar
                        except Exception:
                            dur = None
                    if dur:
                        t += dur
                    filas.append("%d. %s%s" % (i + 1, motor.nombre_en_cola(e), "  ·  %d videos, ~%d min" % (
                        m[0], max(1, round(dur / 60.0))) if dur else ""))
                # (31-dic: con su escena, a la vista solo cuáles son y a qué hora acaban; cómo va la cola, tras la flecha)
                texto, mas = "\n".join(filas), "Se arman solos, uno tras otro, cuando termina bien el armado de antes."
                if all(medidas) and t > time.time() + 60:
                    texto += "\n\nTodo listo hacia las %s%s." % (time.strftime("%H:%M", time.localtime(t)),
                                                             "" if time.localtime(t).tm_yday == time.localtime().tm_yday
                                                             else " de mañana")
                if libre and sala:
                    mas += "\n\nAhora hay material en la sala de espera: pulsa Empezar y la cola sigue después."
            else:
                texto, mas = "La cola está vacía.", ("Mientras arma, suelta en la ventana la carpeta de OTRO evento: queda "
                                                     "en la cola y se arma solo al terminar. O agrégala aquí.")
            botones = ["Agregar evento…"] + (["Empezar ahora"] if cola and libre and not sala else []) + (
                ["Cambiar el orden"] if len(cola) > 1 else []) + (["Vaciar la cola"] if cola else []) + ["Cerrar"]
            r = self._popup(texto, tuple(botones), "info", "Cola de eventos", icono="capas", mas=mas,
                            escena={"es": "cola", "n": len(cola), "fotos": [], "empieza": botones.index("Empezar ahora") if "Empezar ahora" in botones
                                    else -1} if cola else None)      # (fotos: [] = las del programa; las de este evento no son las de los que esperan)
            elegido = botones[r] if 0 <= r < len(botones) else "Cerrar"
            if elegido == "Agregar evento…":
                carpeta = QFileDialog.getExistingDirectory(self, "Carpeta del evento para la cola",
                                                           os.path.expanduser("~"))
                if carpeta:
                    self._encolar([carpeta])
            elif elegido == "Empezar ahora":
                self._empezar_de_cola()
            elif elegido == "Cambiar el orden":          # (8-dic, mejora 65) cuál va primero
                nombres = [motor.nombre_en_cola(e)[:28] for e in cola[1:4]]
                r2 = self._popup("¿Cuál se arma primero?\n\nAhora va primero «%s»." % motor.nombre_en_cola(cola[0]),
                                 tuple(nombres) + ("Dejarlo así",), "info")
                if 0 <= r2 < len(nombres):
                    motor.adelantar_en_cola(r2 + 1)
                    self._sigue_a_la_pagina()
                    registro.info("Cola de eventos: «%s» pasa a ser el primero." % motor.nombre_en_cola(cola[r2 + 1]))
                    self._avisar("Cola: ahora va primero «%s»." % motor.nombre_en_cola(cola[r2 + 1]))
            elif elegido == "Vaciar la cola":
                if self._si("¿Quitar los %d eventos de la cola? Sus carpetas no se tocan." % len(cola),
                            "Vaciar", "Cancelar", "aviso", titulo="Vaciar la cola", escena={"es": "cola", "hace": "vacia", "n": len(cola), "fotos": []}):
                    motor.vaciar_cola()
                    self._sigue_a_la_pagina()
                    registro.info("Cola de eventos: vaciada (%d)." % len(cola))
                    self._avisar("Cola vacía.")

        def _seguir_cola(self, espera_s=20):
            """Al terminar bien: el siguiente de la cola, en espera_s (da tiempo al «pling» y a ver la pantalla final)."""
            try:
                cola = motor.leer_cola()
            except Exception:
                cola = []
            if not cola:
                return
            nombre = motor.nombre_en_cola(cola[0])
            registro.info("Cola de eventos: sigue «%s» en %d s (%d en la cola)." % (nombre, espera_s, len(cola)))
            self._avisar("Sigue «%s» en %d s (%d en la cola)." % (nombre, espera_s, len(cola)))
            QTimer.singleShot(espera_s * 1000, self._empezar_de_cola)

        def _empezar_de_cola(self):
            if self.trabajo is not None or self.copia is not None or self.flujo is not None:
                QTimer.singleShot(15000, self._empezar_de_cola)     # la persona está en algo: un poco después
                return
            try:
                item = motor.sacar_de_cola()
            except Exception as ex:
                registro.info("Cola de eventos: no se pudo leer (%s)." % ex)
                return
            if not item:
                return
            nombre = motor.nombre_en_cola(item)
            faltan = [c for c in item.get("carpetas") or [] if not os.path.isdir(c)]
            if faltan:
                self._cola_fallo(item, "no encontré su carpeta (%s)" % faltan[0])
                return
            self._cola_item = item
            if getattr(self, "_final_fijo", False):
                self._volver_del_final()
            try:
                quedan = len(motor.leer_cola())
            except Exception:
                quedan = 0
            registro.info("Cola de eventos: empieza «%s» (%d más en la cola)." % (nombre, quedan))
            self._avisar("Empiezo «%s»%s." % (nombre, " (%d más en la cola)" % quedan if quedan else ""))
            self._recibir(list(item["carpetas"]))

        def _cola_fallo(self, item, motivo):
            """Uno de la cola no pudo armarse (material, carpeta): se avisa (también al celular) y sigue el siguiente."""
            nombre = motor.nombre_en_cola(item)
            registro.info("Cola de eventos: «%s» se salta: %s" % (nombre, motivo))
            self._avisar("«%s» no se pudo armar: sigo con el siguiente (%s)." % (nombre, motivo), "warn")
            self._aviso_celular("error", "«%s» de la cola no se pudo armar: %s" % (nombre, motivo), nombre=nombre)
            QTimer.singleShot(3000, lambda: self._seguir_cola(5))

        def _aviso_celular(self, tipo, texto="", nombre=None):
            """(7-dic) El aviso al teléfono (aviso_celular, ntfy) si está encendido: al terminar o al fallar (una vez,
            no cada 2 min como el sonido). Con la cola, dice qué sigue. En su hilo: nunca frena la ventana."""
            if not getattr(self, "ch_celular", None) or not self.ch_celular.isChecked():
                return
            try:
                import aviso_celular
                if nombre is None:
                    nombre = ((self.resultado or {}).get("evento") if tipo == "ok" else "") or \
                        self.e_nombre.text().strip() or "tu evento"
                cola = motor.leer_cola()
                sigue = ("\nSigue en la cola: %s%s." % (motor.nombre_en_cola(cola[0]), " (y %d más)" % (len(cola) - 1)
                                                         if len(cola) > 1 else "")) if cola else ""
                if tipo == "ok":
                    n = len([v for v in ((self.resultado or {}).get("videos") or []) if v[1]])
                    aviso_celular.enviar("Terminado: %s" % nombre, ("%d video%s listo%s." % (
                        n, "" if n == 1 else "s", "" if n == 1 else "s") if n else "Armado en DaVinci.") + sigue)
                else:
                    salto = "de la cola" in str(texto)          # uno de la cola que se saltó: la cola sigue
                    aviso_celular.enviar("Error: %s" % nombre, str(texto or "Revisa el programa.")[:400] + (
                        sigue if salto else "\nLa cola espera a que lo revises." if cola else ""), error=True)
            except Exception as ex:
                registro.info("Aviso al celular: %s" % ex)

        def _popup(self, texto, botones=("Entendido",), tipo="info", titulo=None, primario=0, icono="", aro=None, mas=None, escena=None):
            """(1.6.1) Las preguntas y avisos van en un popup dentro de la ventana (piezas.Popup, diseño de Higgsfield),
            no en cuadros del sistema. Devuelve el numero del boton elegido (Esc = el ultimo). Sin titulo, usa el primer
            parrafo del texto si es corto.
            (24-dic, la persona: «menos texto, motion graphics») icono: de qué va, dibujado en el emblema; aro (0-1): cuánto. A la
            vista va UNA frase; lo demás (mas, o lo que sobre de un texto largo) se guarda tras la flecha. mas="" = todo a la vista.
            (25-dic, la persona: «menos texto y más motions») escena: {es: "cancela"…, lo suyo} (EscenaAviso.qml): lo que pasa, pasando, en el sitio
            del emblema; lo que la escena ya enseña no se escribe (texto vacío)."""
            if titulo is None:
                primero, _, resto = texto.partition("\n\n")
                if resto and len(primero) <= 70 and "\n" not in primero:
                    titulo, texto = primero, resto
                else:
                    titulo = {"aviso": "Atención", "pregunta": "Confirma", "error": "Algo falló"}.get(tipo, "Aviso")
            if mas is None:
                texto, mas = _una_frase(texto)
            self._asegurar_popup_qml()
            import i18n                                  # (8-dic, mejora 68) en inglés si se eligió
            return piezas.preguntar(self, i18n.traducir(titulo), i18n.traducir(texto),
                                    tuple(i18n.traducir(b) for b in botones), tipo, primario,
                                    datos=dict({"icono": icono, "aro": aro, "mas": i18n.traducir(mas)},
                                               **({"escena": self._con_fotos(escena)} if escena else {})))

        def _con_fotos(self, escena):
            """La escena de un aviso con las fotos de ESTE evento (las miniaturas que ya tiene la página del trabajo; sin ellas, las del
            programa) y, si no lo trae, por dónde va el trabajo (parte, 0-1)."""
            e = dict(escena)
            try:
                raiz = self.trabajo_qml.raiz
                fotos = raiz.property("fotos")
                fotos = fotos.toVariant() if hasattr(fotos, "toVariant") else fotos
                e.setdefault("fotos", [str(f.toString() if hasattr(f, "toString") else f) for f in (fotos or [])[:6]])
                e.setdefault("parte", float(raiz.property("progreso") or 0))
            except Exception:                            # (aún no se ha abierto esa página)
                pass
            return e

        def _si(self, texto, si="Sí", no="No", tipo="pregunta", titulo=None, **mas):
            return self._popup(texto, (si, no), tipo, titulo, **mas) == 0

        # ---- (1.9.19) licencia: claves TA- de cinemaproductions.shop (nucleo/licencia.py). Red y disco, en hilos.
        def _comprobar_licencia(self):
            """Al abrir y cada 12 h: verifica la licencia en un hilo; si no vale, pide la clave."""
            try:
                import licencia
            except PermissionError as ex:
                # (30-nov, un usuario con Kaspersky) el antivirus no deja leer los archivos del programa: se explica
                # (una vez por sesion) en vez de un «Error no atrapado» cada 12 h
                registro.error("Licencia: el antivirus bloqueó los archivos del programa (%s)" % ex)
                if not getattr(self, "_aviso_antivirus", False):
                    self._aviso_antivirus = True
                    QTimer.singleShot(1500, lambda: self._popup(
                        "Agrégame a sus excepciones y vuelve a abrirme.", ("Entendido",), "aviso", "Tu antivirus me está bloqueando", icono="candado",
                        mas=os.path.dirname(sys.executable), escena={"es": "antivirus"}))
                return

            def listo(r, e):
                if e is not None or r is None:
                    registro.info("Licencia: no se pudo verificar (%s)" % e)
                    return
                registro.info("Licencia: %s%s" % (r.codigo, " (%s)" % r.detalle if r.detalle else ""))
                self._lic_resumen = licencia.resumen()
                self._ver_prueba()
                if not r.ok:
                    QTimer.singleShot(600, lambda: self._pedir_licencia(r.mensaje))
            qt_kit.correr_en_hilo(self, lambda: licencia.seguro(licencia.comprobar), listo, baja=True)

        def _ver_prueba(self):
            """(24-dic) El anillo de la prueba gratis, arriba, al día. Con licencia (o desde el código) no está."""
            import licencia
            import prueba_gratis
            if licencia.saltar():
                return
            qt_kit.correr_en_hilo(self, lambda: prueba_gratis.para_ver() if licencia.local() is None else None,
                                  lambda v, e: self.aro_prueba.poner(v) if e is None else None, baja=True)

        def _empezar_prueba(self):
            """(24-dic) Los 3 días empiezan: el anillo se queda arriba y, en su hilo, se compara con la hora del servidor."""
            import licencia
            import prueba_gratis
            if not prueba_gratis.empezar():
                registro.error("Prueba gratis: no se pudo guardar en esta computadora")
                self._popup("Revisa que tu antivirus deje escribir al programa.", tipo="error", titulo="No pude empezar la prueba")
                return
            registro.info("Prueba gratis: empieza")
            self._lic_resumen = licencia.resumen()
            self.aro_prueba.poner(prueba_gratis.para_ver(), llega=True)
            self._comprobar_licencia()

        # (30-nov, la persona: «puede salir un pop up de permisos...?» -> un popup GUIADO) Un antivirus de terceros (un
        # usuario con Kaspersky: lo marco como troyano por comportamiento y le borro archivos) no se puede saltar desde el
        # programa: la persona tiene que agregar la excepcion. Si hay uno activo, al abrir sale una vez con los pasos de
        # ESE antivirus, la carpeta lista para copiar y un boton para abrirla. «Ya lo hice» no vuelve a salir.
        PASOS_ANTIVIRUS = {
            "Kaspersky": "Abre Kaspersky › Configuración (el engrane) › Seguridad › Amenazas y exclusiones › Administrar "
                         "exclusiones › Agregar. Pega la carpeta y marca «Todos los componentes». Si ya borró algo: "
                         "Kaspersky › Más herramientas › Cuarentena › Restaurar.",
            "Avast": "Abre Avast › Menú › Configuración › General › Excepciones › Agregar excepción y pega la carpeta.",
            "AVG": "Abre AVG › Menú › Configuración › General › Excepciones › Agregar excepción y pega la carpeta.",
            "ESET": "Abre ESET › Configuración › Configuración avanzada › Motor de detección › Exclusiones › Editar › "
                    "Agregar y pega la carpeta.",
            "Bitdefender": "Abre Bitdefender › Protección › Antivirus › Abrir › Configuración › Administrar excepciones "
                           "› Agregar una excepción y pega la carpeta.",
            "Norton": "Abre Norton › Configuración › Antivirus › Análisis y riesgos › Exclusiones › Configurar y pega la "
                      "carpeta.",
            "McAfee": "Abre McAfee › Mi protección › Análisis en tiempo real › Archivos excluidos › Agregar archivo/carpeta.",
        }

        # (1-dic, la persona: «que todas las IA y plantillas vengan por default en los instaladores») las IA grandes
        # (motor Python + Gemma 4, CLIP, SigLIP 2, WavLM, Whisper: nucleo/ia_propia.py) se bajan SOLAS al abrir. El
        # instalador abre el programa al terminar, asi que es ese primer arranque; tambien tras una actualizacion que
        # cambie config/ia.json. Todo en un hilo; el avance va en los avisos (cada 10 %); «Ahora no» lo deja ~1 dia.
        def _ia_por_defecto(self):
            if os.environ.get("TRAILER_IA_DESCARGA") == "0" or getattr(self, "_ia_parar", None) is not None:
                return
            import ia_propia

            def ver():
                if time.time() - float(motor.leer_estado().get("ia_descarga_despues") or 0) < 20 * 3600:
                    return None
                return ia_propia.plan()

            def listo(pl, error):
                if error is not None:
                    registro.info("IA: no se pudo ver qué falta (%s)" % error)
                elif pl:
                    self._ia_bajar(pl)
            qt_kit.correr_en_hilo(self, ver, listo, baja=True)

        def _ia_bajar(self, pl):
            import threading
            import ia_propia
            parar = self._ia_parar = threading.Event()
            av = {"h": 0, "t": 1, "txt": "", "paso": 0}
            registro.info("IA: se bajan solas: %s" % ia_propia.resumen(pl))

            def prog(h, t, txt):
                av.update(h=h, t=t, txt=txt)

            def mirar():
                pct = int(100 * av["h"] / max(1, av["t"]))
                if pct // 10 > av["paso"] and pct < 100:
                    av["paso"] = pct // 10
                    self._avisar("Bajando las IA: %d %% (%s)." % (pct, av["txt"]))
            self.t_ia = QTimer(self)
            self.t_ia.timeout.connect(mirar)
            self.t_ia.start(2000)

            def trabajo():
                import rendimiento
                rendimiento.bajar_hilo()
                return ia_propia.bajar(prog, parar, registro.info, pl=pl)

            def fin(r, error):
                self.t_ia.stop()
                self._ia_parar = None
                if isinstance(error, ia_propia.Cancelado):
                    registro.info("IA: descarga en pausa (sigue la próxima vez)")
                elif error is not None:
                    registro.error("IA: no se pudieron bajar: %s" % error)
                    self._avisar("No se pudieron bajar las IA del programa (%s). Se intenta otra vez al abrirlo."
                                 % str(error)[:140], "warn")
                elif r.get("fallos"):
                    self._avisar("Faltó bajar parte de las IA del programa: se intenta otra vez al abrirlo.", "warn")
                elif r.get("hechos"):
                    self._avisar("Listo: las IA del programa ya están en este equipo.", "ok")
            qt_kit.correr_en_hilo(self, trabajo, fin, baja=True)
            QTimer.singleShot(1500, lambda: self._ia_contar(pl, parar))

        def _ia_contar(self, pl, parar):
            """El aviso de que se estan bajando (cuando no hay otro a la vista). «Ahora no» las pausa ~1 dia."""
            if parar.is_set() or self._ia_parar is not parar:
                return
            if getattr(self, "popup_abierto", None) is not None:
                QTimer.singleShot(5000, lambda: self._ia_contar(pl, parar))
                return
            import ia_propia
            r = self._popup("%s. Sigue usando el programa." % ia_propia.resumen(pl).split(" en ")[0],
                            ("Entendido", "Ahora no"), "info", "Bajando la inteligencia artificial", icono="descarga", escena={"es": "baja"})
            if r == 1 and not parar.is_set():
                parar.set()
                with motor._CANDADO_ESTADO:
                    est = motor.leer_estado()
                    est["ia_descarga_despues"] = time.time()
                    motor.guardar_estado(est)
                registro.info("IA: la persona eligió bajarlas más tarde")

        def _ofrecer_continuar(self):
            """(1.9.40, la persona: «que detecte dónde se quedó y que continúe si cierro el programa, DaVinci o se
            apaga la máquina») Si un armado quedó a medias (motor.leer_pendiente), se ofrece seguir donde se quedó:
            lo ya armado y renderizado no se repite. «Ahora no» lo deja anotado (un ▶ nuevo lo reemplaza)."""
            def listo(pend, error):
                if error or not pend:
                    return
                if getattr(self, "popup_abierto", None) is not None or self.copia is not None:
                    QTimer.singleShot(8000, self._ofrecer_continuar)      # otro aviso o copiando: después
                    return
                if self.trabajo is not None:
                    return
                ev = pend.get("evento") or "tu evento"
                hechos = len(pend.get("pases") or []) + len(pend.get("plantillas") or {})
                videos = len(pend.get("renderizadas") or [])
                detalle = (" Ya hay %d video%s terminado%s." % (videos, "" if videos == 1 else "s",
                                                                "" if videos == 1 else "s") if videos else
                           " Lo ya armado en DaVinci se queda." if hechos else "")
                registro.info("Armado a medias de %s (%s): se ofrece continuar" % (ev, pend.get("etapa")))
                if self._si(detalle.strip(), "Continuar", "Ahora no", "pregunta", titulo="¿Sigo con «%s»?" % ev,
                            escena={"es": "corte", "sigue": True, "fotos": [],
                                    "parte": {"anali": 0.2, "arman": 0.5, "rende": 0.7, "termi": 0.85}.get(str(pend.get("etapa") or "")[:5], 0.35)},
                            mas="Iba %s, %s." % (pend.get("etapa") or "empezando", pend.get("cuando") or "")):
                    registro.info("La persona eligió continuar el armado de %s" % ev)
                    op = dict(pend.get("op") or {}, continuar=True)
                    self._arrancar(op, bool(op.get("render", True)), "Continuando el armado de %s…" % ev)
            qt_kit.correr_en_hilo(self, motor.leer_pendiente, listo, baja=True)

        ESPERA_LIBERAR = 45000                                # ms: que la ventana se asiente antes de preguntar

        def _mirar_casa(self):
            """(24-dic) Al abrir, en su hilo: lo que dejó a medias la mudanza a la carpeta elegida y los temporales viejos. (25-dic) Si en otra
            carpeta, donde se empezó a instalar y se dejó, quedó algo que aquí no está, se pregunta por ello; y luego, por lo de antes."""
            import limpieza
            import mudanza

            def ver():
                mudanza.terminar_pendiente(registro.info)
                limpieza.temporales_viejos()
                try:                                 # (27-dic) se mudó: Claude, si estaba conectado, lo buscaba donde estaba antes
                    import api_local
                    for donde in api_local.reapuntar_claude():
                        registro.info("Conexión con %s: apuntada a la carpeta nueva del programa" % donde)
                except Exception as ex:
                    registro.info("Aviso: no se pudo mirar la conexión con Claude (%s)" % ex)
                return mudanza.quedo_atras()

            def listo(atras, e):
                if rutas.CASA or e:
                    registro.info("Carpeta del programa: %s%s" % (rutas.CASA or "la de siempre", " · %s" % e if e else ""))
                if atras and not e:
                    QTimer.singleShot(self.ESPERA_LIBERAR // 3, lambda: self._ofrecer_atras(*atras))
                else:
                    self._mirar_pendiente()
            qt_kit.correr_en_hilo(self, ver, listo, baja=True)

        def _ofrecer_atras(self, n, b, disco, cuales):
            """(25-dic) Una sola vez: «¿Traigo lo que quedó en D:?». Esc es «Traerlo»: lo que no pierde nada. Al resolverse, la pregunta de
            siempre (_mirar_pendiente): nunca las dos a la vez."""
            if any(getattr(self, x, None) is not None for x in ("popup_abierto", "trabajo", "copia", "analisis")):
                QTimer.singleShot(60000, lambda: self._ofrecer_atras(n, b, disco, cuales))
                return
            import limpieza
            import mudanza
            traer = not self._si("%d archivo%s · %s" % (n, "" if n == 1 else "s", limpieza.texto_tam(b)), "Quitarlo", "Traerlo", titulo="¿Traigo lo que quedó en %s?" % disco,
                                 icono="disco", primario=1, escena={"es": "trae", "de": disco, "a": self._disco_casa()}, mas="\n".join("\\".join(x.split("\\")[-2:]) for x in cuales[:12]) + ("\n…" if n > 12 else ""))
            if getattr(self, "_cerrando", False):                 # cerró el programa sin contestar: se le pregunta la próxima vez
                return
            registro.info("Lo que quedó a medias en %s (%d archivos): %s" % (disco, n, "se trae" if traer else "a la Papelera"))
            self._avisar(("Trayendo lo de %s…" if traer else "A la Papelera, lo de %s…") % disco)

            def hecho(siguen, e):
                if e or siguen:
                    registro.error("Lo que quedó en %s no se pudo resolver entero: %s" % (disco, e or " · ".join(siguen)))
                    self._avisar(str(e) if isinstance(e, mudanza.NoCabe) else "Algo sigue abierto en %s el resto, otro día." % disco, "warn")
                else:
                    self._avisar(("Lo de %s ya está aquí" if traer else "Lo de %s está en la Papelera") % disco, "ok")
                self._mirar_pendiente()
            qt_kit.correr_en_hilo(self, lambda: mudanza.traer_atras(traer, registro.info), hecho, baja=True)

        @staticmethod
        def _disco_casa():
            """«E:», el disco de la carpeta elegida al instalar (para dibujarlo)."""
            return os.path.splitdrive(str(rutas.CASA or ""))[0]

        def _mirar_pendiente(self):
            """Lo que queda en el disco de antes (mudanza.pendiente), que solo se quita si la persona dice que sí."""
            import shutil

            import mudanza

            def ver():
                b, donde = mudanza.pendiente()
                falta = bool(donde) and mudanza.sin_pasar()     # (25-dic) algo quedó a medias en otra carpeta: liberar lo pasa primero
                discos = sorted({os.path.splitdrive(d)[0] for d in donde})
                lleno = total = 0.0
                if discos:
                    u = shutil.disk_usage(discos[0] + "\\")
                    lleno, total = 1 - u.free / max(1, u.total), u.total
                return b, donde, " y ".join(discos), lleno, falta, total

            def listo(r, e):
                if not e and r and r[1]:
                    registro.info("Lo de antes sigue en %s: %s" % (r[2], " · ".join(r[1])))
                    QTimer.singleShot(self.ESPERA_LIBERAR, lambda: self._ofrecer_liberar(*r))
            qt_kit.correr_en_hilo(self, ver, listo, baja=True)

        def _ofrecer_liberar(self, b, donde, disco, lleno, falta=False, total=0):
            """«¿Libero 112 GB de C:?» con el programa quieto. «Ahora no»: otra vez en una semana."""
            if any(getattr(self, x, None) is not None for x in ("popup_abierto", "trabajo", "copia", "analisis")):
                QTimer.singleShot(60000, lambda: self._ofrecer_liberar(b, donde, disco, lleno, falta, total))
                return
            if time.time() - float(motor.leer_estado().get("liberar_despues") or 0) < 7 * 86400:
                return
            import limpieza
            import mudanza
            tam = "%d GB" % round(b / 1e9) if b >= 1e10 else limpieza.texto_tam(b)
            # (25-dic) dónde está ya todo y lo que se vacía, dibujado (EscenaAviso «libera»)
            tr = __import__("i18n").traducir
            if not self._si("", "Liberar", "Ahora no", titulo="¿Libero %s de %s?" % (tam, disco), icono="disco",
                            escena={"es": "libera", "de": disco.split(" ")[0], "a": self._disco_casa(), "lleno": lleno, "parte": b / total if total else 0.25, "falta": bool(falta)},
                            mas=tr(("Primero paso a %s lo que falta." if falta else "Todo está ya en %s.") % rutas.CASA) + "\n\n" + "\n".join(donde)):
                with motor._CANDADO_ESTADO:
                    est = motor.leer_estado()
                    est["liberar_despues"] = time.time()
                    motor.guardar_estado(est)
                registro.info("La persona deja para después liberar %s de %s" % (tam, disco))
                return
            registro.info("La persona dice que se libere %s de %s" % (tam, disco))

            def seguir(f, e):                                 # lo que ya borró en la carpeta nueva: ¿también se quita, o vuelve?
                traer = True
                if e is None and f and f[0]:
                    tam_b = limpieza.texto_tam(f[1])
                    traer = not self._si("%s que ya no están en la carpeta nueva." % tam_b, "Quitarlo", "Traerlo", titulo="¿Quito también lo que borraste?",
                                         icono="papelera", primario=1, escena={"es": "trae", "de": disco.split(" ")[0], "a": self._disco_casa()}, mas="\n".join(f[2][:12]) + ("\n…" if f[0] > 12 else ""))
                    registro.info("Lo que borró en la carpeta nueva (%d archivos, %s): %s" % (f[0], tam_b, "vuelve" if traer else "se quita también"))
                self._avisar("Liberando %s…" % disco)
                qt_kit.correr_en_hilo(self, lambda: mudanza.liberar(registro.info, traer=traer), hecho, baja=True)

            def hecho(r, e):
                if e:
                    registro.error("No se pudo liberar %s: %s" % (disco, e))
                    self._avisar("No pude liberar %s otro día lo intento." % disco, "warn")
                elif r[1]:
                    registro.info("Sigue abierto por otro programa: %s" % " · ".join(r[1]))
                    self._avisar("Algo sigue abierto en %s el resto, otro día." % disco, "warn")
                else:
                    self._avisar("%s libres en %s" % (tam, disco), "ok")
            qt_kit.correr_en_hilo(self, mudanza.faltan, seguir, baja=True)

        def _aviso_antivirus(self):
            """Una vez por antivirus (estado «antivirus_excepcion»): los pasos para agregar la carpeta del programa."""
            if not (rutas.CONGELADO or os.environ.get("TRAILER_PROBAR_ANTIVIRUS") == "1") or not rutas.ES_WIN:
                return
            if getattr(self, "popup_abierto", None) is not None or self.trabajo is not None:
                QTimer.singleShot(20000, self._aviso_antivirus)          # otro aviso o armando: despues
                return

            def ver():
                import equipo
                avs = [a for a in equipo.antivirus() if a != "Microsoft Defender"]
                return avs or (["Kaspersky"] if os.environ.get("TRAILER_PROBAR_ANTIVIRUS") == "1" else [])

            def listo(avs, error):
                if error is not None or not avs:
                    return
                est = motor.leer_estado()
                hechos = set(est.get("antivirus_excepcion") or [])
                falta = [a for a in avs if a not in hechos]
                if not falta:
                    return
                av = falta[0]
                carpeta = os.path.dirname(sys.executable) if rutas.CONGELADO else rutas.PROGRAMA
                pasos = self.PASOS_ANTIVIRUS.get(av, "Abre %s y busca «Exclusiones» o «Excepciones»; agrega la "
                                                      "carpeta del programa." % av)
                registro.info("Antivirus %s activo: se muestran los pasos de la excepcion" % av)
                try:                                    # al frente (o el icono parpadea): si no, queda detras de todo
                    if self.isMinimized():
                        self.showNormal()
                    self.raise_()
                    self.activateWindow()
                    QApplication.alert(self, 0)
                except Exception:
                    pass
                r = self._popup("Agrégame a sus excepciones.", ("Copiar y abrir", "Ya lo hice", "Después"), "aviso", "%s puede bloquearme" % av,
                                icono="candado", escena={"es": "antivirus", "deja": True}, mas=carpeta + "\n\n%s\n\nAlgunos antivirus lo confunden con un virus porque lee tus videos y abre DaVinci." % pasos)
                if r == 0:
                    QApplication.clipboard().setText(carpeta)
                    try:
                        os.startfile(carpeta)
                    except OSError:
                        pass
                    self._avisar("Carpeta copiada: pégala en las exclusiones de %s." % av)
                elif r == 1:
                    with motor._CANDADO_ESTADO:
                        est = motor.leer_estado()
                        est["antivirus_excepcion"] = sorted(set(est.get("antivirus_excepcion") or []) | {av})
                        motor.guardar_estado(est)
                    registro.info("Antivirus %s: la persona dice que agrego la excepcion" % av)
            qt_kit.correr_en_hilo(self, ver, listo, baja=True)

        def _pedir_licencia(self, motivo="", clave=""):
            """(24-dic, la persona: «3 días de prueba y luego la licencia o que lo compren», «menos texto, motion graphics») UN aviso
            para todo (Popup.qml, forma «licencia»): empezar la prueba, lo que queda, que terminó o escribir la clave. Se pasa de la
            prueba a la clave sin cerrarlo. motivo: la frase de por qué no vale la clave (solo sale con la clave)."""
            import licencia
            import prueba_gratis
            from PySide6.QtCore import QUrl
            if getattr(self, "_pidiendo_licencia", False):
                return
            motivo = __import__("i18n").traducir(motivo)
            qml = self._popup_qml_al_momento()
            if getattr(self, "popup_abierto", None) is not None or (qml is not None and qml.abierto()):
                QTimer.singleShot(3000, lambda: self._pedir_licencia(motivo, clave))      # otro aviso a la vista (permisos…): despues
                return
            v = prueba_gratis.para_ver()
            if licencia.local() is not None or clave or qml is None or (v["codigo"] == "nunca" and not prueba_gratis.disponible()):
                modo = "clave"
            else:
                modo = {"nunca": "ofrecer"}.get(v["codigo"], v["codigo"])
            self._pidiendo_licencia = True
            try:
                if qml is None:                              # sin QML: el cuadro de siempre, con su campo
                    campo = QLineEdit(clave)
                    campo.setPlaceholderText("TA-XXXX-XXXX-XXXX-XXXX")
                    campo.setAlignment(Qt.AlignCenter)
                    campo.setMinimumWidth(piezas.px(620))
                    b = piezas.preguntar(self, "Tu clave", motivo, ("Activar", "Comprar", "Ahora no"), "info", 0, 2, campo)
                    clave = campo.text()
                else:
                    self.popup_abierto = qml
                    try:
                        b, r = qml.preguntar("", motivo if modo == "clave" else "", ("", "", ""),
                                             "error" if modo == "clave" and clave else "info", 0, 2, "licencia",
                                             dict(v, modo=modo, clave=clave, destino=[int(x) for x in (self.isla.sitio_prueba() if self._isla_puesta() else self.aro_prueba.sitio())]))
                    finally:
                        self.popup_abierto = None
                    modo, clave = r.get("modo") or modo, r.get("clave") or ""
            finally:
                self._pidiendo_licencia = False
            if b == 2:
                return
            if modo == "ofrecer":
                self._empezar_prueba()
            elif modo == "reloj":
                self._comprobar_licencia()
            elif modo == "clave" and b == 0:
                self._avisar("Activando la licencia…")

                def listo(r, e):
                    if e is not None or r is None:
                        r = licencia.Resultado(False, "error", "No se pudo activar.", detalle=e)
                    registro.info("Licencia: activar → %s%s" % (r.codigo, " (%s)" % r.detalle if r.detalle else ""))
                    self._lic_resumen = licencia.resumen()
                    self._ver_prueba()
                    if r.ok:
                        self._popup("¡Gracias por tu compra!", titulo="Listo: licencia activada", escena={"es": "clave", "hace": "activa"})
                    else:
                        self._pedir_licencia(r.mensaje, clave)       # (con lo escrito, para corregirlo)
                qt_kit.correr_en_hilo(self, lambda: licencia.seguro(licencia.activar, clave), listo)
            else:
                from PySide6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl(licencia.LIC_URL_COMPRA))

        def _gestionar_licencia(self):
            """Ajustes › Programa › Licencia: ver la clave y el ID de este equipo, o desactivarlo para usarla en otro."""
            import licencia
            if licencia.saltar() or not licencia.local():
                if licencia.saltar():
                    self._popup("Desde el código no se pide licencia. Instalado, sí.", titulo="Licencia")
                else:
                    self._pedir_licencia()
                return
            b = self._popup("%s\n%s" % (licencia.resumen().replace("Licencia ", ""), licencia.id_equipo()),
                            ("Cerrar", "Soltar este equipo"), "info", "Tu licencia")
            if b == 1 and self._si("Tu clave queda libre para otra computadora.", "Soltar", "Cancelar", "aviso", "¿Soltar este equipo?",
                                escena={"es": "clave", "hace": "suelta"}):
                def listo(r, e):
                    if e is not None or r is None:
                        r = licencia.Resultado(False, "error", "No se pudo soltar.", detalle=e)
                    registro.info("Licencia: soltar → %s%s" % (r.codigo, " (%s)" % r.detalle if r.detalle else ""))
                    self._lic_resumen = licencia.resumen()
                    self._ver_prueba()
                    if r.ok:
                        self._popup("Ya puedes usar tu clave en otra.", titulo="Listo: equipo libre", escena={"es": "clave", "hace": "libre"})
                    else:
                        self._popup(r.mensaje, titulo="No pude soltarlo", tipo="error")
                qt_kit.correr_en_hilo(self, lambda: licencia.seguro(licencia.desactivar), listo)

        # ---- (1.6.1) proyecto nuevo: el boton de refrescar del Inicio
        def _proyecto_nuevo(self):
            if self.trabajo is not None or self.copia is not None or self.flujo is not None:
                self._avisar("Espera a que termine lo que está haciendo para empezar un proyecto nuevo.", "warn")
                return
            if self._si("Tus archivos y videos no se tocan.", "Empezar", "Cancelar", titulo="¿Otro evento?", icono="refrescar"):
                self._hacer_proyecto_nuevo()

        def _hacer_proyecto_nuevo(self):
            self.flujo = "nuevo"
            self._sub("Un momento…")

            def limpiar():
                nombre = motor.evento_actual()[0] or motor.evento_terminado()
                return motor.archivar_material(nombre)        # lo de dentro pasa a ANTERIORES; el estado, en blanco

            def listo(res, error):
                self._cola_soltar = []
                if error is not None:
                    self._fin_flujo("No pude empezar el proyecto nuevo: %s" % error, "error")
                    return
                self.est = motor.leer_estado()
                self._carpetas, self._en_espera, self._falta_datos = [], False, False
                for w in (self.e_nombre, self.e_frase, self.e_fecha):
                    w.setText("")
                self.l_copia.setText("")
                self.chip_videos.hide()
                self._chips_editable(False)
                self._revisar_material()
                self._fin_flujo("Proyecto nuevo: suelta la carpeta del evento.")
            qt_kit.correr_en_hilo(self, limpiar, listo)

        # ============================================================== play
        def _guardar(self):
            versiones, verticales = self._versiones(), self._versiones_v()
            # (1.8.2) sin versiones pero con plantillas marcadas: SOLO las plantillas (antes salian tambien las 4)
            if not versiones and not verticales and not sorted(getattr(self.plantillas, "marcadas", None) or []):
                versiones = list(motor.VERSIONES)
            with motor._CANDADO_ESTADO:
                d = motor.leer_estado()
                escritos = {"tipo_evento": self.c_tipo.currentData(), "nombre_xv": self.e_nombre.text().strip(),
                            "frase": self.e_frase.text().strip(), "fecha_lugar": self.e_fecha.text().strip()}
                if any(d.get(k, "") != v for k, v in escritos.items()):
                    d["_datos_t"] = time.time()          # (2-dic) la persona los cambió: mandan sobre copias viejas
                d.update({"tipo_evento": self.c_tipo.currentData(), "nombre_xv": self.e_nombre.text().strip(),
                          "frase": self.e_frase.text().strip(), "fecha_lugar": self.e_fecha.text().strip(),
                          "versiones": versiones, "versiones_vertical": verticales, "ruido": self.s_ruido.value(),
                          "igualar": self.ch_igualar.isChecked(), "renderizar": True,
                          "armar_al_soltar": self.ch_auto.isChecked(),
                          "voz": {k: ch.isChecked() for k, ch in self.ch_voz.items()},
                          "usar_verticales": self.ch_vert.isChecked(), "musica_estilo": self._estilo_musica(),
                          "liberar_auto": self.ch_liberar.isChecked(),
                          "cerrar_google_claude": True, "prioridad_alta": True,
                          "metadatos_visibles": self.ch_datos.isChecked(),
                          "entrega_4k": self.ch_4k.isChecked(),
                          "flujo_optico": self.ch_flujo.isChecked(), "super_escala": self.ch_super.isChecked(),
                          "intro_tipo": self._intro_tipo()})
                motor.guardar_estado(d)
            return dict(evento=d.get("evento_manual", ""), nombre_xv=d["nombre_xv"], fecha_lugar=d["fecha_lugar"],
                        frase=d["frase"], tipo_evento=d["tipo_evento"], ruido=d["ruido"], igualar=d["igualar"],
                        voz=d["voz"], verticales=d["usar_verticales"],
                        solo=versiones if 0 < len(versiones) < len(motor.VERSIONES) else None,
                        horizontal=bool(versiones), vertical=verticales, render=d["renderizar"])

        def _pedir_material(self):
            faltan = self.material["faltan"]
            falta = " y ".join("%d fotos más" % n if t == "foto" else "un video" for t, n in faltan)
            if self._popup("Arrastra aquí la carpeta del evento.", ("Agregar carpeta", "Ahora no"), "aviso",
                           titulo="Falta %s" % falta, icono="video" if faltan[0][0] != "foto" else "foto",
                           escena={"es": "carpeta", "falta": "video" if faltan[0][0] != "foto" else "foto"}) == 0:
                self._agregar_carpeta()           # (19-nov) sin pagina de Material: la carpeta del evento, donde esta

        def _chips_editable(self, ver=None):
            """«Editar en DaVinci» y «Renderizar lo editado» se ven cuando hay un evento armado (y no se esta trabajando)."""
            if ver is None:                       # (19-nov) solo con el evento TERMINADO (sus videos ya salieron)
                est = motor.leer_estado()
                ver = bool(est.get("timelines") and motor.evento_terminado()) and self.trabajo is None \
                    and not getattr(self, "_en_espera", False)
            # (19-nov) ya no se ven: los dos van dentro de «Plantillas», en la barra del Inicio
            donde = self._editar_donde() if ver else []          # (25-dic) armado sin DaVinci: a su DaVinci gratis o a su Premiere
            if donde:
                import i18n
                self.chip_editar.setText(i18n.traducir(donde[0][1]))
            # (en el final ya va entre sus botones: ahí arriba empujaba la página)
            self.chip_editar.setVisible(bool(donde) and not self.panel_trabajo.isVisible())
            self.chip_render.hide()

        def _ya_armado(self):
            """El evento que hay en 1 MATERIAL ya esta armado en DaVinci con este mismo material: su nombre, o ''."""
            try:
                est = motor.leer_estado()
                if est.get("evento") and est.get("timelines") and est.get("huella") == motor.huella():
                    return est["evento"]
            except Exception:
                pass
            return ""

        def _otro_a_proposito(self):
            """(29-dic, mejora 3271; VISTO: la boda 62 quedó en «Otro» antes de empezar y se armó sin votos, anillos ni primer baile, y sus 865
            archivos cambiaron de nombre) El tipo es «Otro» y el evento o su carpeta dicen boda o XV: se pregunta, una vez por material. False: cancelar."""
            import otro
            if not rutas.mejora(3271) or not otro.es(self.c_tipo.currentData()):
                return True
            est = motor.leer_estado()
            carpetas = list(est.get("carpetas") or self._carpetas or [])
            tipo = otro.fiesta_de([est.get("evento")] + [os.path.basename(str(c).rstrip("\\/")) for c in carpetas] + otro.carpetas_de_arriba(carpetas))
            i = self.c_tipo.findData(tipo) if tipo else -1
            este = "|".join(sorted(os.path.normcase(str(c)) for c in carpetas))
            if i < 0 or est.get("otro_a_proposito") == este:
                return True
            boda = tipo == "boda"
            r = self._popup("", ("Boda" if boda else "XV años", "Otro", "Cancelar"), "pregunta", titulo="¿Es una boda?" if boda else "¿Son XV años?")
            registro.info("▶ el tipo es «Otro» y el nombre dice %s: la persona eligió %s" % (tipo, {0: tipo, 1: "otro"}.get(r, "cancelar")))
            if r == 0:
                self.c_tipo.setCurrentIndex(i)
                self.est["tipo_evento"] = tipo
                motor.poner_datos_evento({"tipo_evento": tipo})
            elif r == 1:
                motor.poner_datos_evento({"otro_a_proposito": este})
            return r in (0, 1)

        def _preguntar_ya_armado(self, evento):
            """▶ vuelve a armar desde cero y reemplaza las lineas: si la persona las retoco a mano, lo perderia.
            Devuelve "editado", "armar" o None (cancelar)."""
            if editores.propio():                    # (25-dic) lo editado en su DaVinci o su Premiere va aparte: no se pierde
                r = self._popup("Se arma otra vez desde cero.", ("Ver los videos", "Volver a armar", "Cancelar"), "pregunta",
                                titulo="«%s» ya está armado" % evento, icono="capas", escena={"es": "rearma", "limpio": True})
                if r == 0:
                    qt_kit.correr_en_hilo(self, self._abrir_terminado, lambda _r, _e: None, baja=True)
                return "armar" if r == 1 else None
            r = self._popup("Volver a armar borra tus cambios.", ("Renderizar lo editado", "Volver a armar", "Cancelar"), "pregunta",
                            titulo="«%s» ya está armado" % evento, escena={"es": "rearma"})
            return "editado" if r == 0 else "armar" if r == 1 else None

        def _editar_en_davinci(self, video=None, evento=None):
            """video (y su evento, si es de otro evento terminado): ya elegido en el popup de Plantillas."""
            if editores.propio() or not video and self._editar_donde(evento):      # (o se armó sin DaVinci, antes de tener Studio)
                self._editar_pregunta(evento)
                return
            if self.trabajo is not None:
                self._avisar("Espera a que termine: después podrás retocarlo en DaVinci.", "warn")
                return
            evento = evento or motor.leer_estado().get("evento")
            videos = [video] if video else motor.videos_editables(evento)
            if not videos:                       # eventos de antes, sin proyecto por video: la linea en EVENTOS CINEMA
                self._avisar("Abriendo DaVinci en la línea del evento…")
                qt_kit.correr_en_hilo(self, lambda: motor.abrir_editable(registro.info), self._editar_listo)
                return
            # (19-nov, la persona: «no me des tantas líneas de tiempo abiertas... ábreme solo la plantilla con la que
            # estoy trabajando») se elige el video y DaVinci abre SOLO su proyecto, con su unica linea
            elegidos = videos if video else self._elegir_de_videos(
                "¿Qué video editas?", "DaVinci guarda y cierra lo que tenga abierto y abre solo el proyecto de ese "
                "video, con su línea de tiempo en Edición.", videos, [videos[0]], False, "Abrir en DaVinci")
            if not elegidos:
                return
            video = elegidos[0]
            self._avisar("Abriendo en DaVinci solo «%s»…" % video)
            qt_kit.correr_en_hilo(self, lambda: motor.abrir_video_editable(registro.info, video, evento),
                                  self._editar_listo)

        # ---- (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también») armado SIN DaVinci: el
        # evento, listo para editarlo en el DaVinci o el Premiere de este equipo (nucleo/editores.py)
        def _mirar_editores(self, luego=None):
            """Qué editores hay aquí (mira el disco y el registro de Windows: en su hilo). Con DaVinci Studio, solo lo dice Ajustes."""
            def listo(r, error):
                if error is None:
                    if r and r != getattr(self, "_editores", None):
                        registro.info("Editores: %s. Se arma %s." % (", ".join(editores.corto(e) for e in r),
                                                                     "sin DaVinci" if editores.propio() else "en DaVinci"))
                    self._editores = r or []
                    self._chips_editable()
                    if self._isla_puesta():
                        self.isla.sincronizar(forzar=True)
                if luego is not None:
                    luego()
            if editores.activo():                        # (editores.LISTO: apagado, no se mira ni se enseña nada)
                qt_kit.correr_en_hilo(self, editores.instalados, listo, baja=True)

        def _editar_donde(self, evento=None):
            """[[id, «Editar en DaVinci»]…]: a dónde se puede llevar ese evento (el de ahora). Vacío si se armó en DaVinci Studio (ahí
            sigue lo de siempre), si no hay editor o no están sus líneas."""
            hay = [e["id"] for e in getattr(self, "_editores", None) or []]
            if not hay:
                return []
            evento = evento or motor.leer_estado().get("evento")
            if not evento or not editores.lineas_de(evento):
                return []
            if not editores.propio() and motor.videos_editables(evento):      # (rearmado en Studio: manda su proyecto)
                return []
            dv = next((i for i in hay if i.startswith("davinci")), "")
            return ([[dv, "Editar en DaVinci"]] if dv else []) + (
                [["premiere", "Premiere" if dv else "Editar en Premiere"]] if "premiere" in hay else [])

        def _editar_pregunta(self, evento=None):
            """«Editar» sin decir dónde: directo si solo hay un editor; si hay dos, se elige."""
            donde = self._editar_donde(evento)
            if len(donde) > 1:
                r = self._popup("", ("DaVinci", "Premiere", "Cancelar"), "pregunta", titulo="¿Dónde lo editas?", icono="corte")
                if r not in (0, 1):
                    return
                self._editar_en(donde[r][0], evento)
            else:
                self._editar_en(donde[0][0] if donde else "", evento)

        def _editar_clic(self, cual):
            """El botón de la pantalla final: un doble clic no abre dos cuadros."""
            q = getattr(self, "popup_qml", None)
            if getattr(self, "popup_abierto", None) is None and not (q is not None and q.abierto()):
                self._editar_en(cual)

        def _editar_en(self, editor="", evento=None):
            """Lleva el evento a ese editor: prepara los archivos (en el proceso aparte), abre el programa y enseña, en el mismo cuadro,
            lo poco que le toca a la persona (qml/EditorPasos.qml). Con DaVinci Studio no le toca nada: queda abierto."""
            if self.trabajo is not None:
                self._avisar("Espera a que termine: después podrás editarlo.", "warn")
                return
            evento = evento or motor.leer_estado().get("evento")
            donde = self._editar_donde(evento)
            e = next((x for x in getattr(self, "_editores", None) or [] if x["id"] == (editor or (donde[0][0] if donde else ""))), None)
            if e is None or not donde:
                hay = bool(getattr(self, "_editores", None))
                self._popup("Sale solo al armar tu primer video." if hay else "Instala DaVinci (gratis) o Premiere.",
                            titulo="Aún no hay qué editar" if hay else "¿Retocar un video?", icono="corte", mas="")
                self._mirar_editores()                   # (por si lo acaba de instalar)
                return
            va = getattr(self, "_llevando", None)
            if va:                                       # ya va en segundo plano: el mismo cuadro, otra vez
                if not va["abierto"]:
                    self._editor_ensena(va["nombre"], va)
                return
            nombre = "Premiere" if e["id"] == "premiere" else "DaVinci"
            self._llevando = va = {"r": None, "error": None, "abierto": False, "nombre": nombre}
            registro.info("Editar «%s» en %s." % (evento, editores.corto(e)))

            def hacer():
                import trabajo_aparte
                if e["id"] == "davinci_studio":          # tarda en abrir: mientras, los archivos
                    editores.lanzar(e)
                with self._candado_editor():             # (si aún los prepara al terminar de armar, se espera)
                    hecho, r = trabajo_aparte.correr_y_esperar("editar_en", {"evento": evento, "editor": e["id"]}, registro.info)
                    if not hecho:
                        r = editores.abrir(evento, e["id"], log=registro.info, lanza=False)
                if e["id"] != "davinci_studio":
                    editores.lanzar(e)
                return r

            def listo(r, error):
                self._llevando = None
                va.update(r=r, error=error)
                registro.info("Editar en %s: %s" % (nombre, error if error is not None else "listo. %s" % " · ".join(
                    dict.fromkeys(a for v in r["videos"] for a in v.get("avisos") or []))))      # (qué cambia: aquí, no en la ventana)
                if va["abierto"]:                        # el cuadro sigue ahí: pasa a los pasos (o se cierra y lo cuenta)
                    self._editor_cambia(nombre, va)
                elif self.trabajo is None and (error is not None or not r.get("listo")):
                    self._editor_ensena(nombre, va)
                elif error is None:
                    self._avisar("Listo en DaVinci" if r.get("listo") else "Ya puedes editarlo", "ok")
            qt_kit.correr_en_hilo(self, hacer, listo)
            self._editor_ensena(nombre, va)

        def _candado_editor(self):
            if getattr(self, "_candado_ed", None) is None:
                self._candado_ed = _threading.Lock()
            return self._candado_ed

        def _editor_vista(self, nombre, va, b=False):
            """Lo que enseña el cuadro ahora mismo: (título, texto, datos, botones). b: el otro camino («No me sale»)."""
            import i18n
            tr, r = i18n.traducir, va["r"]
            fotos = list(getattr(self.isla, "_fotos", None) or [])[:9] if self.isla is not None else []
            if r is None:
                return tr("Preparando para editar"), "", {"fase": "prepara", "fotos": fotos}, [tr("Seguir en segundo plano")]
            if r.get("listo"):
                return tr("Listo en DaVinci"), "", {"fase": "listo", "fotos": fotos}, [tr("Entendido")]
            pasos = [dict(p, t=tr(p["t"]), teclas=[tr(x) for x in p.get("teclas") or []]) for p in (r["plan_b"] if b else r["pasos"])]
            faltan = len({x for v in r["videos"] for x in v.get("faltan") or []})
            return (tr("Ahora, en %s" % nombre), tr("Faltan %d tomas: conecta su disco." % faltan if faltan > 1 else
                                                    "Falta 1 toma: conecta su disco.") if faltan else "",
                    {"fase": "pasos", "pasos": pasos, "menu": r.get("menu") or [], "fotos": fotos},
                    [tr("Listo")] + ([tr("No me sale")] if r.get("plan_b") and not b else []))

        def _editor_cambia(self, nombre, va):
            """Ya está: el cuadro abierto pasa de «Preparando» a los pasos, sin cerrarse. Con un fallo se cierra (y lo cuenta quien lo abrió)."""
            qml = self.popup_qml
            if va["error"] is not None:
                qml.raiz.cerrar(0)
                return
            titulo, texto, datos, botones = self._editor_vista(nombre, va)
            self._editor_copia(nombre, va)
            qml.cambiar(titulo=titulo, texto=texto, botones=botones, esc=0, datos=datos)
            if va["r"].get("listo"):                     # ya está abierto en DaVinci, delante: este cuadro se va solo
                QTimer.singleShot(3200, lambda: qml.raiz.cerrar(0) if va["abierto"] else None)

        def _editor_copia(self, nombre, va, b=False):
            """La ruta, al portapapeles, cuando un paso es pegarla."""
            if va["r"].get("copiado") and (b or any(p["e"] == "pega" for p in va["r"]["pasos"])):
                QApplication.clipboard().setText(va["r"]["copiado"])

        def _editor_ensena(self, nombre, va):
            """El cuadro (qml/Popup.qml, forma «editor»): «Preparando», los pasos y, si no le sale, el otro camino."""
            qml, b = self._popup_qml_al_momento(), False
            if qml is None or qml.abierto():             # sin Qt Quick, o con otro aviso delante: en letras, cuando esté
                if va["r"] is None and va["error"] is None:
                    self._avisar("Preparando para editar…")
                    return
                if va["error"] is None:
                    titulo, texto, datos, _b = self._editor_vista(nombre, va)
                    self._editor_copia(nombre, va)
                    self._popup("\n".join("%d. %s%s" % (i + 1, p["t"], " (%s)" % " + ".join(p["teclas"]) if p.get("teclas") else "")
                                          for i, p in enumerate(datos.get("pasos") or [])) or texto, titulo=titulo, icono="corte", mas="")
                    return
            while va["error"] is None:
                titulo, texto, datos, botones = self._editor_vista(nombre, va, b)
                if va["r"] is not None:
                    self._editor_copia(nombre, va, b)
                va["abierto"] = True
                try:
                    i, _res = qml.preguntar(titulo, texto, botones, "info", 0, 0, "editor", datos)
                finally:
                    va["abierto"] = False
                if i != 1 or b or va["r"] is None:
                    break
                b = True
            if va["error"] is not None:
                self._popup(str(va["error"]).split("\n")[0], titulo="No pude llevarlo a %s" % nombre, tipo="error")

        def _preparar_editor(self):
            """Al terminar de armar sin DaVinci, los archivos para editar se hacen solos, de fondo: el botón responde en el acto."""
            evento = (self.resultado or {}).get("evento")
            donde = [i for i, _t in self._editar_donde(evento)] if evento else []
            if not donde:
                return

            def hacer():
                import trabajo_aparte
                with self._candado_editor():
                    for i in donde:
                        trabajo_aparte.correr_y_esperar("preparar_editor", {"evento": evento, "editor": i}, registro.info)
            qt_kit.correr_en_hilo(self, hacer, lambda _r, e: registro.info(
                "Archivos para editar: %s" % ("listos" if e is None else "no se pudieron hacer (%s)" % e)), baja=True)

        def _editar_al_final(self):
            """Los botones de editar de la pantalla final (los dos estilos: Trabajo.qml e IslaFinal.qml los leen de aquí)."""
            if self.trabajo_qml is not None:
                import i18n
                self.trabajo_qml.raiz.setProperty("editarEn", [[i, i18n.traducir(t)] for i, t in self._editar_donde(
                    (self.resultado or {}).get("evento"))])

        def _cambio_editor(self, con_davinci):
            """Ajustes > el editor: con DaVinci Studio, si se arma en él o con el motor del programa (vale desde ya); sin Studio, qué hay."""
            lista = getattr(self, "_editores", None) or []
            if not any(e["id"] == "davinci_studio" for e in lista):
                self._popup("El programa hace el video; %s lo abre para editar." % ("Premiere" if lista[0]["id"] == "premiere" else "DaVinci")
                            if lista else "El programa hace el video. Con DaVinci (gratis) o Premiere, además lo editas.",
                            titulo=editores.corto(lista[0] if lista else None), icono="corte", mas="")
                self._mirar_editores()
                return
            if self.trabajo is not None or self.copia is not None:
                self._avisar("Espera a que termine: después lo cambias.", "warn")
                return
            desde, self._davinci_escondido = getattr(self, "_davinci_escondido", None), None

            def hacer():
                import davinci_virtual                   # noqa: F401  (cargarlo tarda: aquí, no en la ventana)
                import trabajo_aparte
                if desde and not con_davinci:            # el que esperaba escondido ya no hace falta
                    trabajo_aparte.correr_y_esperar("cerrar_escondido_aparte", {"desde": desde}, registro.info)

            def listo(_r, _error):
                import barra_qml
                import i18n
                registro.info("Se arma %s." % ("sin DaVinci" if editores.elegir("studio" if con_davinci else "propio") == "propio" else "en DaVinci"))
                i18n.instalar(QApplication.instance())
                barra_qml.motor_qml().retranslate()      # (lo que nombra a DaVinci, al día)
                self._chips_editable()
                self._mirar_editores()
            qt_kit.correr_en_hilo(self, hacer, listo)

        def _elegir_de_videos(self, titulo, texto, videos, marcados, varios, boton, etiquetas=None):
            """(19-nov) Popup con una pastilla por video («1 min», «Vertical 1 min»...). varios=False: uno solo.
            Devuelve la lista elegida ([] = cancelar). Con varios botones (tupla): (numero del boton, lista)."""
            def etiqueta(v):                     # etiquetas: {valor: texto} (Plantillas de varios eventos)
                return (etiquetas or {}).get(v) or self._etiqueta_video(v)
            # (18-dic, la persona, con la captura del cuadro viejo de «Tráiler»: «sale eso en vez de lo nuevo») si el
            # popup QML aún no se armó (recién abierto el programa o con el ratón en marcha), se arma ya (mejora 2332)
            qml = self._popup_qml_al_momento()
            if qml is not None and not qml.abierto():      # (1.7) en QML: una pastilla por video
                botones = boton if isinstance(boton, tuple) else (boton, "Cancelar")
                r, res = qml.preguntar(titulo, texto, botones, "pregunta", 0, None, "videos",
                                       {"videos": [[v, etiqueta(v)] for v in videos], "varios": bool(varios),
                                        "elegidos": [v for v in videos if v in marcados]})
                lista = [v for v in videos if v in (res.get("elegidos") or [])]
                if isinstance(boton, tuple):
                    return r, lista
                return lista if r == 0 else []
            px = piezas.px
            elegir = QWidget()
            g = QGridLayout(elegir)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(px(10))
            elegir.setStyleSheet(                # el popup pone su propio estilo a los botones: aqui el de elegir
                "QPushButton { font-size: %dpx; font-weight: 500; color: #E3EBED; padding: %dpx %dpx;"
                " background: rgba(255,255,255,0.04); border: 1px solid rgba(226,176,79,0.45); border-radius: %dpx; }"
                "QPushButton:hover { background: rgba(255,255,255,0.10); }"
                "QPushButton:checked { background: #F2F4F5; color: #0B0F10; border: 1px solid #FFFFFF; }"
                % (px(26), px(14), px(26), px(30)))
            grupo = QButtonGroup(elegir)
            grupo.setExclusive(not varios)
            for i, v in enumerate(videos):
                b = QPushButton(etiqueta(v), checkable=True)
                b.setMinimumWidth(px(250))
                b.setCursor(Qt.PointingHandCursor)
                b.setChecked(v in marcados)
                grupo.addButton(b, i)
                g.addWidget(b, i // 3, i % 3)
            botones = boton if isinstance(boton, tuple) else (boton, "Cancelar")
            r = piezas.preguntar(self, titulo, texto, botones, "pregunta", 0, contenido=elegir)
            lista = [videos[i] for i, b in enumerate(grupo.buttons()) if b.isChecked()]
            if isinstance(boton, tuple):
                return r, lista
            return lista if r == 0 else []

        def _editar_listo(self, nombre, error):
            if error is not None:
                self._avisar("No pude abrirlo en DaVinci: %s" % error, "warn")
            else:
                self._avisar("DaVinci quedó en Edición con «%s». Retoca lo que quieras y pulsa "
                             "«Renderizar lo editado»." % nombre)

        def _renderizar_editado(self, elegidos=None, evento_elegido=None):
            """Saca de nuevo los videos con las lineas tal como estan en DaVinci (sin volver a armar). elegidos: ya
            marcados en el popup de Plantillas (si no, se pregunta); evento_elegido: si son de otro evento terminado."""
            if editores.propio():                    # (25-dic) lo editado sale desde su editor
                self._editar_pregunta(evento_elegido)
                return
            if self.trabajo is not None:
                self.b_log.setChecked(True)
                return
            if self.copia is not None:
                self._avisar("Espera a que termine de copiar el material.", "warn")
                return
            est = motor.leer_estado()
            evento = evento_elegido or est.get("evento")
            if not evento:
                self._avisar("Todavía no hay ningún evento armado: pulsa ▶ primero.", "warn")
                return
            op = {"evento": evento}
            videos = motor.videos_editables(evento)
            if elegidos:
                op["videos"] = list(elegidos)
            elif videos:                 # (19-nov) cuales se sacan de nuevo: marcados los que se abrieron para editar
                abiertos = [v for v in est.get("editando") or [] if v in videos
                            and est.get("editando_evento") in (None, evento)]
                op["videos"] = self._elegir_de_videos(
                    "¿Qué videos sacas de nuevo?", "Cada uno sale desde su proyecto de DaVinci, con lo que retocaste "
                    "y el audio a -14 LUFS. No se vuelve a armar nada.", videos, abiertos or videos[:1], True,
                    "Renderizar")
                if not op["videos"]:
                    return
            self._arrancar(op, True, "Renderizando lo editado de %s (sin volver a armar)…" % evento,
                           motor.renderizar_editado)
            self._marcar("sfx", "activo")                 # el armado no corre: directo al render

        def _play(self, auto=False):
            # (18-nov) cada ▶/«Empezar» queda en el registro con el motivo si no arranca: antes un clic que no hacia
            # nada no dejaba rastro y no se sabia si llego el clic o si se freno aqui
            registro.info("▶ pulsado%s" % (" (solo)" if auto else ""))
            self._reinicios_auto = 0                     # (2-dic) cada armado nuevo tiene sus REINICIOS_AUTO
            self._reinicio_auto = False                  # (7-dic) un «reinicio» que no cortó nada no pasa al siguiente
            self._no_arranco = None                      # (4-dic) el motivo, para la API (el registro se escribe aparte)

            def no_arranca(motivo):
                self._no_arranco = motivo
                registro.info("▶ no arranca: %s" % motivo)
            if self.trabajo is not None:
                no_arranca("ya esta trabajando")
                self.b_log.setChecked(True)
                return
            import licencia                               # (1.9.19) sin licencia activa no se arma
            if not licencia.vigente():
                no_arranca("sin licencia activa")
                self._pedir_licencia(licencia.falta()[1])
                if not licencia.vigente():
                    return
                self._no_arranco = None                   # (24-dic) acaba de empezar la prueba gratis: sigue
            if self.copia is not None:
                no_arranca("todavia copia material")
                self._avisar("Espera a que termine de copiar el material.", "warn")
                return
            # (24-dic) contar los archivos, en su hilo: con el evento en una USB o un disco dormido trababa la ventana
            if getattr(self, "_contando_play", False):
                no_arranca("ya esta empezando")
                return
            self._contando_play = True
            try:
                hecho = self._contar_material()
            finally:
                self._contando_play = False
            if hecho is None:
                no_arranca("no se pudo contar el material")
                return
            if self.trabajo is not None or self.copia is not None:      # mientras contaba empezó otra cosa
                no_arranca("empezo otro trabajo mientras contaba el material")
                return
            self._revisar_material(hecho)
            if not self.material["ok"]:
                no_arranca("falta material (%s)" % (self.material.get("falta") or self.material.get("motivo") or "?"))
                self._avisar("Falta material: suelta la carpeta del evento y vuelve a pulsar ▶.", "warn")
                self._pedir_material()
                return
            if self.flujo is not None and not auto:       # (1.6.0) aun mira lo ultimo que se solto
                no_arranca("aun mira la carpeta soltada")
                self._avisar("Espera un momento: termino de mirar la carpeta que soltaste.", "warn")
                return
            self._falta_datos = False                     # (9-dic) los nombres ya no se piden: ▶ arma directo
            self._cola_soltar = []
            if not auto and not self._otro_a_proposito():
                no_arranca("la persona canceló al preguntarle si es una boda")
                return
            if not auto:                                  # ya armado con este material: ¿lo editado o desde cero?
                armado = self._ya_armado()
                if armado:                                # (28-dic) otra plantilla no borra nada de las de antes: se arma sin preguntar
                    try:
                        armado = armado if motor.videos_que_se_pisan(armado, list(self._lo_que_sale())) else ""
                    except Exception as ex:
                        registro.info("▶ no se pudo mirar qué videos se harían otra vez (%s): se pregunta" % ex)
                if armado:
                    que = self._preguntar_ya_armado(armado)
                    registro.info("▶ ya armado: la persona eligio %s" % (que or "cancelar"))
                    if que is None:
                        return
                    if que == "editado":
                        self._renderizar_editado()
                        return
            if rutas.ES_MAC and not getattr(self, "_salida_ok", False):
                # (25-dic) los terminados van al Escritorio y macOS pregunta la primera vez: AHORA, con la persona delante, y no al
                # guardar el primer video, quizá horas después y sin nadie (el armado se quedaba esperando)
                import permisos

                def dejo(deja, _error):
                    self._salida_ok = bool(deja)
                    if deja:
                        self._play(auto)
                    else:
                        registro.info("▶ no arranca: macOS no deja guardar en el Escritorio")
                        self._avisar("Sin permiso en el Escritorio: elige otra carpeta en Ajustes.", "warn")
                if not permisos.salida_vista():
                    no_arranca("macOS pide permiso para guardar en el Escritorio: contéstalo en la Mac y arranca solo")
                    qt_kit.correr_en_hilo(self, permisos.pedir_salida, dejo)
                    return
                self._salida_ok = True
            op = self._guardar()
            # (9-dic) la API puede pedir «armar sin render» para ESTE armado (`api_local.armar(render=False)`): el
            # interruptor ya no existe en Ajustes (2-dic) y `render: false` se ignoraba (renderizó 5 videos de más)
            if getattr(self, "_render_pedido", None) is False:
                op["render"] = False
            self._render_pedido = None
            if op.get("render", True):
                try:
                    libre, necesita = motor.espacio_para_render(self._versiones() + self._versiones_v())
                except Exception:
                    libre, necesita = 1e9, 0.0
                if libre < necesita and editores.propio():      # (25-dic) sin DaVinci, armar sin hacer el video no deja nada que ver
                    if self._popup("", ("Borrar caché", "Cancelar"), "aviso", titulo="Disco lleno",
                                   escena={"es": "lleno", "libre": libre, "necesita": necesita}) == 0:
                        self._borrar_cache()
                    return
                if libre < necesita:
                    if not self._si("", "Armar sin renderizar", "Cancelar", "aviso", titulo="Disco lleno",
                                    escena={"es": "lleno", "libre": libre, "necesita": necesita}):
                        self._avisar("Sin espacio para renderizar: libera espacio y vuelve a pulsar ▶.", "warn",
                                     ("Borrar caché", self._borrar_cache))
                        return
                    op["render"] = False
            self._arrancar(op, bool(op.get("render", True)), "Armando %s…" % self._texto_versiones())
            if self.analisis is not None:
                self._avisar("Termino de analizar el material y sigo solo…")

        def _arrancar(self, op, con_render, texto, funcion=None):
            """Pone la ventana a trabajar y lanza el hilo: armar todo (funcion=None) o renderizar lo editado.
            (1.8.0, auditoria) Protegido: si algo falla al preparar la vista, la ventana no se queda en «Trabajando…»
            con las pastillas apagadas."""
            if self.trabajo is not None:                 # (nunca dos a la vez: el segundo pisaba al primero y los dos mandaban en DaVinci)
                registro.info("No arranca otro trabajo: ya hay uno en marcha.")
                self._avisar("Espera a que termine lo que está haciendo.", "warn")
                return
            try:
                self._arrancar_vista(op, con_render, texto, funcion)
            except Exception as ex:
                registro.error("Arrancar: %s" % traceback.format_exc())
                t = getattr(self, "trabajo", None)
                if t is not None and t.isRunning():
                    return                               # el hilo ya corre: el fallo fue despues, al terminar de pintar
                self.trabajo = None
                self._fallo(str(ex))
                self._liberar()

        def _entrar_pagina_trabajo(self, prog, viaje=False):
            """La página del armado (Trabajo.qml) a toda la ventana: al empezar o (16-dic, mejora 2318) cuando la
            página nace con el armado ya en marcha. viaje (24-dic): llega detrás del astrolabio (_por_la_esmeralda); sin él —al
            continuar con la página ya puesta— no espera por nadie (se apagaba 0,14 s)."""
            t = self.trabajo_qml
            t.poner_final("")
            t.poner_progreso(prog)
            self._pagina_trabajo(True)            # (1-dic) el armado ocupa toda la pagina
            self._fotos_t, self._fotos_n, self._mini_cola = [], [], []   # (5-dic) nada del evento anterior
            self._rutas_mat, self._mini_sin_ruta, self._mini_no_estan = {}, [], set()   # (9-dic)
            t.poner_fotos([], [])
            self._fotos_trabajo()
            try:                                  # (9-dic) en modo liviano la página no corre los adornos
                import rendimiento
                t.raiz.setProperty("liviano", bool(rendimiento.liviano_ya()))
                t.raiz.setProperty("renombres", {})
            except Exception:
                pass
            self._sigue_a_la_pagina()
            t.raiz.setProperty("porLaEsmeralda", bool(viaje))
            t.entrar()

        def _trabajo_qml_ya(self):
            """(16-dic, mejora 2318) La página del armado se arma YA si aún no existe (se quita de las piezas que esperan
            a que el Inicio esté quieto): ~0,3 s, al pulsar ▶."""
            pend = getattr(self, "_pasos_qml", None) or []
            if self._trabajo_a_qml in pend:
                pend.remove(self._trabajo_a_qml)
            self._trabajo_a_qml()

        def _arrancar_vista(self, op, con_render, texto, funcion=None):
            # (16-dic, VISTO por la persona: «la página de armado no es la que debe ser, es la vieja») la página del
            # armado en QML nace 4 s después de la barra (PRIMERA_QML_MS) y con el ratón quieto: con ▶ antes (en el
            # registro: «Lista para usar» 19:32:11, «▶ pulsado» 19:32:13) el armado salía en la de widgets, con el menú,
            # el título y el mosaico del Inicio. Ahora se arma al pulsar.
            if self.trabajo_qml is None and self.barra_qml is not None and _mejora(2318):
                try:
                    self._trabajo_qml_ya()
                except Exception:
                    registro.error("Página del armado al pulsar: %s" % traceback.format_exc())
            deja = self._deja_inicio()                   # (24-dic, mejora 2935)
            self.registro.clear()
            self._final_fijo = False                     # (2-dic) la pantalla final de antes ya no se queda
            self._archivo_etq = {}                       # (2-dic) «TRAILER FINAL ANA (1 MIN)» -> «1min» (_rutas_vista)
            self._en_espera = False                      # (1.6.0) ya dio la orden: se acaba la sala de espera
            self.sala.poner([])
            self._tira_espera(False, empieza=True)       # (22-dic, mejora 2617) lo medido sigue en la página (_escenas_empezar)
            self.chip_videos.hide()
            self._chips_editable(False)
            self._con_render = con_render
            self.pasos_go = {k: "pendiente" for k, _ in PASOS_GO}
            self._prog = 0.0
            self.boton.poner_estado("trabajando", centro="Preparando")
            self.boton.poner_progreso(0.0)
            self.escena.empezar()
            self._marcar("timeline", "activo")
            # (1.6.0) en vez del panel de abajo: la fila de pasos y el avance de cada version
            rutas.PARAR.clear()
            self.dock.hide()
            for a in self.adornos:
                a.hide()
            self.pasos.reiniciar()
            self.pasos.poner("analizar", "activo")
            if funcion is None:
                vers = self._etiquetas_que_salen()
            elif op.get("videos"):                   # (19-nov) solo los videos elegidos (los demas no salen en rojo)
                vers = [self._etiqueta_linea(op.get("evento"), v) for v in op["videos"]]
            else:                                    # renderizar lo editado: las lineas del evento (estado de AHORA)
                vers = [motor.rutas.etiqueta_de(t) for t in motor.leer_estado().get("timelines") or []]
            self.versiones.poner_versiones(vers)
            self.versiones.poner_eta("")
            self._nombres_entrega(vers)
            if funcion is None:                          # (23-nov) «Armando…» recien al armar (antes, mientras analizaba)
                for v in vers:
                    self.versiones.poner(v, "cola", "En espera")
            elif vers:
                self.versiones.poner(vers[0], "armando", "En cola")
            self.panel_trabajo.show()
            if self.trabajo_qml is not None:          # (1.7) en QML aparecen solos (un efecto de Qt no le llega)
                self._entrar_pagina_trabajo(0.0, deja is not None)
                self._por_la_esmeralda(deja)
            else:
                import animacion
                animacion.aparecer(self.panel_trabajo, 450)  # (1.6.0) los pasos y las versiones aparecen suaves
            self.sub.hide()                          # la maqueta: solo «Trabajando…», los pasos y las versiones
            self.titulo.tam = 86
            self._clips = {}
            self._acomodar()
            self.titulo.setText("Trabajando…")
            self._sub("Empezando…")
            self._estado("Trabajando", "oro", texto)
            for b in self._pastillas(True):
                b.setEnabled(False)
            try:                                         # si IntelliSearch esta trabajando, cede el paso
                import indexar
                indexar.PARAR.set()
            except Exception:
                pass
            self.linea.editable = False
            self._t_trabajo = time.time()
            # (23-nov, la persona: «se mantiene el tiempo igual y no sé si está avanzando») cada paso con lo que lleva,
            # lo que hace ahora y lo que falta, por tiempo estimado de cada paso y la velocidad real (progreso.py)
            import progreso
            partes = self._estimar_partes() or {}
            tramos = motor.tramos_analisis(partes) if funcion is None and partes else None      # (23-dic, mejora 2820)
            # (23-nov) la cuenta sin corregir, para aprender de este trabajo cuando termine bien (_cerrar_avance)
            self._partes_base = (self._estimar_partes(aprendido=False) or {}) if funcion is None else {}
            if funcion is not None:                      # renderizar lo editado: ni analiza ni arma (abre y renderiza)
                # (2-dic) el render y lo de despues, de los videos que DE VERDAD salen y por lo que dura cada uno (antes:
                # las versiones marcadas en la ventana); lo que tarden se aprende (solo render y master: abrir DaVinci
                # no es armar)
                partes = dict(partes, analizar=0.0, ia=0.0, armar=60.0, revisar=0.0, **motor.estimar_render(vers))
                self._partes_base = motor.estimar_render(vers, aprendido=False)
            self._funcion_trabajo = funcion
            self._resto = None
            self._eventos = None                         # (1.9.36) lo real de las escenas, desde cero
            self._juicio_por = {}
            if self.trabajo_qml is not None and hasattr(self.trabajo_qml, "poner_eventos"):
                self.trabajo_qml.poner_eventos({})
            self._escenas_empezar(op)
            # (2-dic) «Renderizar lo editado» ni analiza, ni pasa por la IA, ni revisa antes: esos pasos quedan saltados
            # (antes salian «Analizar 0 s» como si se hubieran hecho)
            faltan, total = getattr(self, "_faltan_analizar", None) or (0, 0)
            repasa = funcion is None and total > 0 and not faltan      # (28-dic) con todo ya analizado aquí solo se eligen las tomas: que lo diga
            self._progreso = progreso.Progreso([(c, "Abrir DaVinci" if funcion is not None and c == "armar" else
                                                 "Elegir tomas" if repasa and c == "analizar" else n)
                                                for c, n in PASOS_VISTA], ETAPAS_VISTA, partes, vers, self._t_trabajo,
                                               getattr(self, "_nuevos_est", 0) if funcion is None else 0,
                                               saltar=("analizar", "ia", "revisar") if funcion is not None else (),
                                               duraciones={**{v: motor.duracion_version(v) for v in vers},
                                                           **(self._lo_que_sale() if funcion is None and _mejora(3073) else {})},
                                               tramos=tramos)
            # (2-dic) en «Renderizar lo editado» el paso de en medio solo abre DaVinci: se llama asi
            self._progreso.repasa = repasa
            if hasattr(self.pasos, "renombrar"):
                self.pasos.renombrar("analizar", "Elegir tomas" if repasa else dict(PASOS_VISTA)["analizar"])
                self.pasos.renombrar("armar", "Abrir DaVinci" if funcion is not None else dict(PASOS_VISTA)["armar"])
                import i18n                            # (25-dic) «Plantilla DaVinci» o «Acabado», según con qué se arma hoy
                self.pasos.renombrar("master", i18n.traducir(dict(PASOS_VISTA)["master"]))
            if self.trabajo_qml is not None:
                self.trabajo_qml.raiz.setProperty("editado", funcion is not None)
                self.trabajo_qml.raiz.setProperty("editarEn", [])
            self._eta_previo = sum(partes.values()) if partes else None
            if self.trabajo_qml is not None:
                self.trabajo_qml.poner_inicio(self._t_trabajo)
                self.trabajo_qml.poner_ahora("Empezando…")
            self._callar_avisos()                      # (2-dic) un trabajo nuevo: el error de antes ya no se repite
            self.trabajo = Trabajo(op, funcion)
            self.trabajo.linea.connect(self._linea)
            self.trabajo.avance.connect(self._avance)
            self.trabajo.fin.connect(self._fin)
            self.trabajo.fallo.connect(self._fallo)
            self.trabajo.finished.connect(self._liberar)
            self.trabajo.start()
            # (2-dic, la persona: «ante trabones y lagueos forzar el reinicio… hace perder tiempo») si el armado pasa
            # SIN_SENAL_S sin latir ni escribir (una llamada a DaVinci que no vuelve) se corta y sigue solo donde iba
            # (lo armado y renderizado queda): _revisar_senal
            self._ultima_senal = time.time()
            if getattr(self, "_reloj_senal", None) is None:
                self._reloj_senal = QTimer(self)
                self._reloj_senal.setInterval(10000)
                self._reloj_senal.timeout.connect(self._revisar_senal)
            self._reloj_senal.start()
            # (1.8.0, auditoria) «Listo a las» solo se recalculaba cuando llegaba avance: mientras DaVinci abria o
            # renderizaba el de 30 min se quedaba viejo. (23-nov) Cada 2 s: el % de cada paso sigue andando entre
            # aviso y aviso. Y con cada linea, a lo sumo cada 150 ms (_pedir_refresco)
            if getattr(self, "_reloj_eta", None) is None:
                self._reloj_eta = QTimer(self)
                self._reloj_eta.setInterval(2000)
                self._reloj_eta.timeout.connect(self._refrescar_avance)
                self._refresco = QTimer(self, singleShot=True, interval=150)
                self._refresco.timeout.connect(self._refrescar_avance)
            self._reloj_eta.start()
            self._refrescar_avance()

        # (texto del registro, % , texto, fase que empieza)
        LINEAS = [("Analizando material", 3, "Revisando fotos y videos", "timeline"),
                  ("Analizando ", 5, "Analizando el material nuevo", "timeline"),
                  ("El juez mira las tomas", 9, "El juez revisa las tomas elegidas", "timeline"),
                  ("Conectando con DaVinci", 12, "Abriendo DaVinci Resolve", "voz"),
                  ("Armando timelines", 16, "Plan, ritmo y color", "ia"),
                  ("Escuchando", 21, "La IA de DaVinci escucha votos y brindis", "ia"),
                  ("Media pool", 19, "Ordenando el media pool", "ia"),
                  ("1min lista", 24, "Versión de 1 min lista", "diseno"), ("3min lista", 30, "Versión de 3 min lista", "diseno"),
                  ("15min lista", 37, "Versión de 15 min lista", "diseno"), ("30min lista", 44, "Versión de 30 min lista", "diseno"),
                  ("Renderizando", 46, "Renderizando", "sfx"), ("Audio masterizado", 96, "Dejando el audio listo", "resolve")]

        def _marcar(self, clave, estado):
            """Una fase cambia: la escena lanza su cometa, el astrolabio enciende su pieza."""
            if self.pasos_go.get(clave) == estado or self.pasos_go.get(clave) == "hecho":
                return
            orden = [k for k, _ in PASOS_GO]
            if estado == "activo":                       # las anteriores quedan hechas (o saltadas)
                for k in orden[:orden.index(clave)]:
                    if self.pasos_go[k] in ("pendiente", "activo"):
                        self.pasos_go[k] = "hecho"
                        self.escena.paso(k, "hecho")
                self.boton.poner_estado("trabajando", centro=dict(PASOS_GO)[clave])
                self.boton.poner_fase(clave)
                self.escena.poner_fase(clave)
            self.pasos_go[clave] = estado
            self.escena.paso(clave, estado)

        def _pagina_trabajo(self, si):
            """(1-dic, la persona: «si va por el armado, que sea toda la página de ese armado con animaciones y
            procesos») Trabajando, la pantalla de trabajo (QML) ocupa todo el Inicio: sin el astrolabio ni el titulo
            grande (el orbe, el titulo del paso y el escenario van dentro de Trabajo.qml). Al terminar, todo vuelve."""
            t = self.trabajo_qml
            if t is None:
                return
            self._trabajo_puesto = bool(si)
            if si and self._flotando:                # (mejora 2831)
                self.aviso.hide()
            self.hueco_boton.setVisible(not si)
            self.titulo.setVisible(not si)
            if getattr(self, "nav", None) is not None:   # (5-dic) armando, sin el menú: la página de armado es todo
                # (17-dic, mejora 2334, la persona: «deja el menú en la página de armado») el menú se queda a la vista
                # mientras arma (las páginas que faltan se arman al tocar su pestaña, _siguiente_qml)
                ver = not si or _mejora(2334)
                vuelve = ver and self.nav.isHidden()
                self.nav.setVisible(ver)
                if vuelve and _mejora(1143):
                    self._pestanas_en_cascada()
            if hasattr(self, "cielo"):                # (1.9.33) trabajando, el mosaico de atras se queda QUIETO
                self.cielo.trabajando(si)
                # (5-dic, propuesta 4 «Mosaico que se ordena») armando, el fondo es el negro con luz carbón: las fotos
                # del mosaico del Inicio se confundían con el muro de tomas reales de la página de armado
                self.cielo.mosaico(not si)
            if si:
                self.sub.hide()
            t.pagina(si)
            self.panel_trabajo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding if si else QSizePolicy.Preferred)
            # (5-dic) y a lo ancho también: la página de armado llena la ventana (sin los huecos de los lados)
            self.panel_trabajo.setMaximumWidth(16777215 if si else piezas.px(1760))   # (5-dic) «px» suelto no existía aquí: NameError al volver al Inicio
            try:
                self._fila_p.setStretch(0, 0 if si else 1)
                self._fila_p.setStretch(2, 0 if si else 1)
            except Exception:
                pass
            try:
                self._v_inicio.setStretchFactor(self._fila_p, 1 if si else 0)
            except Exception:
                pass

        def _pestanas_en_cascada(self):
            """(15-dic, mejora 1143) Al volver del armado, las pestañas reaparecen una tras otra (40 ms, fundido de
            220 ms) y la píldora llega al final a la suya; antes volvían todas de golpe."""
            vis = [self.tabs[t] for t in self.ORDEN_VISTA if t in self.tabs and not self.tabs[t].isHidden()]
            g = getattr(self, "gota_tabs", None)
            if piezas.quieto() or not vis:
                return
            if g is not None:
                g._anim_alfa.stop()
                g._poner_alfa(0.0)
            piezas.aparecer_en_cascada(vis, 40, 220, al_final=(lambda: g._fundir(1.0)) if g is not None else None)

        MINI_ADELANTE = 8        # (21-dic) miniaturas que se hacen ANTES de que el análisis llegue a esos archivos

        def _mini_adelantar(self, archivo):
            """(21-dic, la persona: «en las animaciones de análisis carga el video y deja el espacio en gris; mejor pon un
            frame de la toma que analizas») la ficha esperaba a que se hiciera la miniatura de la toma DESPUÉS de leer su
            línea, en cola con las demás: con videos 4K quedaba gris un rato. Ahora las de los MINI_ADELANTE archivos que
            siguen en la lista se hacen de fondo (de a una tanda, en su hilo, prioridad baja) y quedan en la caché de
            miniaturas: al llegar el análisis a cada uno, su cuadro sale al momento."""
            if getattr(self, "_mini_adel_ocupado", False) or self.trabajo_qml is None:
                return
            rutas_mat = getattr(self, "_rutas_mat", {}) or {}
            orden = list(rutas_mat)
            if archivo not in rutas_mat:
                return
            i = orden.index(archivo)
            hechos = self.__dict__.setdefault("_mini_adel_hechos", set())
            sig = [a for a in orden[i + 1:i + 1 + self.MINI_ADELANTE] if a not in hechos]
            if not sig:
                return
            hechos.update(sig)
            pedidos = [(rutas_mat[a][0], rutas_mat[a][1], None) for a in sig]
            self._mini_adel_ocupado = True

            def hacer():
                import miniaturas
                return len(miniaturas.varias(pedidos, hilos=1, lado=640))

            def listo(_n, _error):
                self._mini_adel_ocupado = False
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _miniatura_de(self, archivo, en_orden=False, t=None):
            """(3-dic, la persona: «colocas maquillando a la novia y simplemente está parada»: la escena de la IA ponía la
            foto de OTRA toma cuando la de ese archivo no estaba en la muestra) La miniatura real del archivo que se
            analiza, hecha en un hilo (una a la vez; si llegan más, solo la última espera). Se suma a las fotos.
            (7-dic, la persona: «les falta la portada») t = el segundo del video que entra en el tráiler (capítulos
            «ts»): su miniatura se rehace de ahí y REEMPLAZA la del 40 % del archivo (el piso borroso de un paneo)."""
            nombres = getattr(self, "_fotos_n", [])
            rutas_mat = getattr(self, "_rutas_mat", {})
            if t is not None and archivo:
                quiere = self.__dict__.setdefault("_mini_t", {})
                if archivo in quiere:
                    t = None                         # ya tiene (o espera) la del tráiler: la primera manda
                else:
                    quiere[archivo] = t
            rehacer = t is not None or archivo in getattr(self, "_mini_t", {}) and archivo not in getattr(
                self, "_mini_hecha_t", ())
            if (archivo and archivo not in rutas_mat and archivo not in nombres and self.trabajo_qml is not None
                    and archivo not in getattr(self, "_mini_no_estan", ())):
                # (9-dic, la persona: «problemas visuales»: la ficha «La IA mira esta toma» salía NEGRA) la lista del
                # material aún no llegó, o el análisis renombró el archivo («265.jpg» → «FOTO 096 (MAQUILLAJE).jpg»):
                # se anota y el mapa se pone al día (antes se callaba y esa toma nunca tenía su imagen)
                faltan = self.__dict__.setdefault("_mini_sin_ruta", [])
                if archivo not in faltan:
                    faltan.append(archivo)
                    del faltan[:-24]
                self._rutas_mat_al_dia()
                return
            if (not archivo or (archivo in nombres and not rehacer) or archivo not in rutas_mat
                    or self.trabajo_qml is None):
                return
            if getattr(self, "_mini_ocupado", False):
                # (3-dic) una cola corta: los veredictos del armado llegan de golpe y cada toma quiere SU miniatura
                cola = getattr(self, "_mini_cola", None) or []
                if en_orden:
                    # (5-dic) los veredictos se enseñan en el orden en que llegan: sus miniaturas, igual (la cola se
                    # atiende por el final; la que entra «en orden» va al principio y espera a las de antes)
                    if archivo not in cola:
                        self._mini_cola = ([archivo] + cola)[-140:]
                    return
                cola = [x for x in cola if x != archivo] + [archivo]
                self._mini_cola = cola[-140:]         # (5-dic) y cada toma de cada capítulo (12 capítulos x 9)
                return
            self._mini_ocupado = True
            ruta, tipo = rutas_mat[archivo]

            seg = getattr(self, "_mini_t", {}).get(archivo) if tipo != "foto" else None

            def hacer():
                import miniaturas
                jpg = miniaturas.varias([(ruta, tipo, seg)], hilos=1, lado=640).get(ruta)   # (5-dic) la foto grande
                return jpg or (None if os.path.exists(ruta) else False)

            def listo(jpg, error):
                self._mini_ocupado = False
                if jpg is False:                     # (9-dic) ya no está ahí: el análisis lo renombró
                    jpg = None
                    if getattr(self, "_rutas_mat", {}).get(archivo, (None,))[0] == ruta:
                        self._rutas_mat.pop(archivo, None)
                        self._miniatura_de(archivo)
                if seg is not None:
                    self.__dict__.setdefault("_mini_hecha_t", set()).add(archivo)
                if jpg and self.trabajo_qml is not None and archivo in self._fotos_n:
                    if seg is not None:              # (7-dic) la del tráiler en el lugar de la del 40 %
                        i = self._fotos_n.index(archivo)
                        self._fotos_t = self._fotos_t[:i] + [jpg] + self._fotos_t[i + 1:]
                        self.trabajo_qml.poner_fotos(self._fotos_t, self._fotos_n, getattr(self, "_notas_muro", None))
                elif jpg and self.trabajo_qml is not None:
                    self._fotos_t = (self._fotos_t + [jpg])[-400:]
                    self._fotos_n = (self._fotos_n + [archivo])[-400:]
                    self.trabajo_qml.poner_fotos(self._fotos_t, self._fotos_n, getattr(self, "_notas_muro", None))
                cola = getattr(self, "_mini_cola", None) or []
                if cola:                              # (5-dic) la más nueva primero: es la que se ve en grande
                    self._mini_cola = cola[:-1]
                    self._miniatura_de(cola[-1])
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _rutas_mat_al_dia(self, espera_ms=0):
            """(9-dic) {archivo: (ruta, tipo)} del material como está AHORA en el disco (en un hilo), más los nombres
            de antes del último renombrado (`nombres.json`) apuntando al archivo nuevo: las tomas que esperaban su
            miniatura (`_mini_sin_ruta`) la piden. A lo sumo una pasada cada 3 s; la que no aparece ni así no se
            vuelve a buscar (`_mini_no_estan`)."""
            if getattr(self, "_rutas_ocupado", False) or self.trabajo_qml is None:
                return
            falta = 3.0 - (time.time() - getattr(self, "_rutas_t", 0.0))
            if falta > 0 or espera_ms:
                self._rutas_ocupado = True

                def despues():
                    self._rutas_ocupado = False
                    self._rutas_t = 0.0
                    self._rutas_mat_al_dia()
                QTimer.singleShot(max(int(espera_ms), int(max(0.0, falta) * 1000) + 20), despues)
                return
            self._rutas_ocupado = True
            pedidas = list(getattr(self, "_mini_sin_ruta", []))

            def hacer():
                import json
                import analizar_material
                tipo_de = {}
                mapa = {}
                for t, r in analizar_material.listar(motor.BASE):
                    mapa[os.path.basename(r)] = (r, t)
                    tipo_de[os.path.normcase(r)] = t
                try:
                    with open(os.path.join(rutas.ANALISIS, "nombres.json"), encoding="utf-8") as f:
                        ultimo = (json.load(f) or [{}])[-1]
                    for antes, ahora in ultimo.get("cambios") or []:
                        t = tipo_de.get(os.path.normcase(ahora))
                        if t and os.path.basename(antes) not in mapa:
                            mapa[os.path.basename(antes)] = (ahora, t)
                except Exception:
                    pass
                return mapa

            def listo(mapa, error):
                self._rutas_ocupado = False
                self._rutas_t = time.time()
                if error is not None or not mapa or self.trabajo_qml is None:
                    return
                self._rutas_mat = mapa
                self._mini_pendientes(pedidas)
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _sigue_a_la_pagina(self):
            """(9-dic, propuesta 90) El evento que sigue en la cola, a la página del armado («Sigue: …»), o nada."""
            if self.trabajo_qml is None:
                return
            try:
                cola = motor.leer_cola()
                sigue = motor.nombre_en_cola(cola[0]) if cola else ""
            except Exception:
                sigue = ""
            try:
                self.trabajo_qml.raiz.setProperty("sigue", str(sigue or ""))
            except Exception:
                pass

        def _renombres_a_la_pagina(self):
            """(9-dic, propuesta 21) El armado acaba de renombrar el material en su carpeta: la página se entera de
            {nombre de antes: nombre nuevo} (el último apunte de `nombres.json`, leído en un hilo) y las teselas del
            muro cambian de nombre en su sitio y viajan a su orden nuevo. Antes se ponen al día los nombres de las
            miniaturas ya hechas: la misma imagen sirve con el nombre nuevo."""
            if self.trabajo_qml is None or getattr(self, "_renombres_ocupado", False):
                return
            self._renombres_ocupado = True

            def hacer():
                import json
                with open(os.path.join(rutas.ANALISIS, "nombres.json"), encoding="utf-8") as f:
                    ultimo = (json.load(f) or [{}])[-1]
                return {os.path.basename(x): os.path.basename(y) for x, y in ultimo.get("cambios") or []
                        if os.path.basename(x) != os.path.basename(y)}

            def listo(mapa, error):
                self._renombres_ocupado = False
                if error is not None or not mapa or self.trabajo_qml is None:
                    return
                nombres = getattr(self, "_fotos_n", [])
                if any(n in mapa for n in nombres):
                    self._fotos_n = [mapa.get(n, n) for n in nombres]
                    self.trabajo_qml.poner_fotos(getattr(self, "_fotos_t", []), self._fotos_n,
                                                 getattr(self, "_notas_muro", None))
                self._rutas_mat_al_dia()
                try:
                    self.trabajo_qml.raiz.setProperty("renombres", mapa)
                except Exception:
                    pass
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _mini_pendientes(self, pedidas=None):
            """(9-dic) Las tomas que esperaban a que el mapa del material estuviera al día piden su miniatura; las
            que se pidieron ANTES de esa pasada y siguen sin aparecer ya no se buscan."""
            rutas_mat = getattr(self, "_rutas_mat", {})
            faltan = getattr(self, "_mini_sin_ruta", [])
            self._mini_sin_ruta = [n for n in faltan if n not in rutas_mat and n not in (pedidas or ())]
            if pedidas:
                self.__dict__.setdefault("_mini_no_estan", set()).update(n for n in pedidas if n not in rutas_mat)
            for n in faltan:
                if n in rutas_mat:
                    self._miniatura_de(n)
            if self._mini_sin_ruta:                  # llegaron mientras se listaba: otra pasada
                self._rutas_mat_al_dia()

        def _fotos_trabajo(self):
            """(1-dic) Miniaturas reales del material para las escenas del armado (en un hilo: disco y ffmpeg). Del
            analisis si ya hay; si es el primer armado, de los archivos (fotos primero: salen al instante)."""
            import miniaturas

            def hacer():
                import json
                import analizar_material
                # (1.9.33, la persona: «no es un análisis de verdad: los videos y fotos que cargué no salen aquí») SIEMPRE
                # el material de ESTE evento (las carpetas soltadas, donde están); antes se leia material.json, que
                # puede ser del evento anterior. Del analisis solo se toma lo que descarto
                items = [(r, t) for t, r in analizar_material.listar(motor.BASE)]
                medidos = {}
                try:
                    with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
                        todos = json.load(f).get("items") or []
                    fuera = {os.path.normcase(i["ruta"]) for i in todos if i.get("ruta") and i.get("descartar")}
                    items = [x for x in items if os.path.normcase(x[0]) not in fuera] or items
                    # (7-dic) lo ya medido de ESTE material (por su ruta): la nitidez de cada tesela del muro
                    estos = {os.path.normcase(r) for r, _ in items}
                    medidos = {os.path.normcase(i["ruta"]): i for i in todos
                               if i.get("ruta") and os.path.normcase(i["ruta"]) in estos and not i.get("error")}
                except Exception:
                    pass
                fotos = [x for x in items if x[1] == "foto"]
                videos = [x for x in items if x[1] != "foto"]
                elegidos = []
                for grupo, n in ((fotos, 10), (videos, 14)):
                    if grupo:
                        paso = max(1, len(grupo) // n)
                        elegidos += grupo[::paso][:n]
                res = miniaturas.varias([(r, t, None) for r, t in elegidos], hilos=2)
                orden = [(res[r], os.path.basename(r)) for r, _ in elegidos if r in res]
                orden = orden[::2] + orden[1::2]           # fotos y videos mezclados
                notas = {}
                if medidos:
                    med = analizar_material.mediana_fotos(list(medidos.values()))
                    for r, _ in elegidos:
                        d = medidos.get(os.path.normcase(r))
                        v = analizar_material.nitidez_pct(d, med) if d else None
                        if v is not None:
                            notas[os.path.basename(r)] = v
                return ([a for a, _ in orden], [b for _, b in orden], {os.path.basename(r): (r, t) for r, t in items},
                        notas)

            def listo(res, error):
                if error is None and res:
                    self._rutas_mat = res[2]               # (3-dic) para la miniatura de cada archivo que se analiza
                    self._rutas_t = time.time()
                    self._fotos_t, self._fotos_n = list(res[0]), list(res[1])
                    self._mini_t, self._mini_hecha_t = {}, set()    # (7-dic) los segundos del tráiler, de cero
                    self._notas_muro = dict(res[3])
                    if res[0] and self.trabajo_qml is not None:
                        self.trabajo_qml.poner_fotos(res[0], res[1], res[3])
                    self._mini_pendientes()                # (9-dic) las que la IA ya miraba mientras se listaba
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _poner_prog(self, f):
            f = max(self._prog, min(0.99, f))
            self._prog = f
            if self.trabajo_qml is not None:
                self.trabajo_qml.poner_progreso(f)
            self.boton.poner_progreso(f)
            self.escena.progreso(f)
            self._poner_eta(f)
            import barra_tareas                          # (8-dic, mejora 51) el % en el icono de la barra de tareas
            self._barra_error = False
            barra_tareas.poner(self, f, barra_tareas.NORMAL)
            # (15-dic, mejora 1146) el % también en el título: se ve en Alt+Tab y en la vista previa de la barra de
            # tareas (vuelve a TITULO_APP en _liberar). Solo al cambiar el número entero
            titulo = "%d %% · %s" % (int(f * 100), TITULO_APP)
            if self.trabajo is not None and self.windowTitle() != titulo:
                self.setWindowTitle(titulo)

        def _poner_eta(self, f=None):
            """(1.5.7, la persona: «que me diga en cuánto tiempo va a estar listo») (23-nov) Lo que falta sale de
            progreso.Progreso (_refrescar_avance): lo que le queda al paso que corre, a la velocidad a la que de
            verdad va, mas lo estimado de los que vienen. Antes salia del % de toda la barra, que en el analisis con IA
            se quedaba quieto 15 min: «faltan X min» casi no cambiaba."""
            import progreso
            resto = getattr(self, "_resto", None)
            if self.trabajo is not None and resto is None and getattr(self, "_tarde", False):
                self.versiones.poner_eta("Está tardando más de lo pensado")    # (mejora 2820) ni una hora vieja ni una inventada
                return
            if self.trabajo is None or resto is None:
                return
            if resto < 60:                               # (1.8.0) nunca una hora que ya paso
                self.versiones.poner_eta("Terminando…")
                return
            fin = time.strftime("%H:%M", time.localtime(time.time() + resto))
            self.versiones.poner_eta("Listo a las <b>%s</b>  ·  <span style='color:%s;'>%s</span>" % (
                fin, TENUE, progreso.falta(resto)))

        def _pedir_refresco(self):
            r = getattr(self, "_refresco", None)
            if r is not None and not r.isActive():
                r.start()

        def _refrescar_avance(self):
            """(23-nov) Cada 2 s y con cada linea (a lo sumo cada 150 ms): la fila de pasos (detalle, aro y tiempo de
            cada uno), la linea de lo que hace ahora, el progreso de todo y la hora de fin (progreso.Progreso)."""
            pg = getattr(self, "_progreso", None)
            if pg is None or self.trabajo is None:
                return
            e = pg.estado()
            activo = e["activo"]
            if hasattr(self.pasos, "poner_estados"):     # (1.9.33) la fila = el avance real, paso por paso
                self.pasos.poner_estados({c: d.get("estado") for c, d in e["pasos"].items()})
            elif activo and self.pasos.estado.get(activo) == "pendiente":
                self.pasos.poner(activo, "activo")       # los de antes quedan hechos
            self.pasos.poner_detalles(_lo_de_cada_paso(e))
            if self.trabajo_qml is not None:
                self.trabajo_qml.poner_ahora(e["ahora"])
                self.trabajo_qml.raiz.setProperty("ventanaVista", not self.isMinimized())   # (5-dic)
            # la primera version dice «Armando…» cuando DaVinci ya esta armando (no mientras analiza)
            if self._funcion_trabajo is None and (activo in ("armar", "revisar", "render", "master") and pg.davinci
                                                  if _mejora(2850) else pg.davinci or pg.listas) and self.versiones.filas and \
                    all(f.estado == "cola" for f in self.versiones.filas.values()):
                primera = next(iter(self.versiones.filas))
                self.versiones.filas[primera].poner("armando", "Armando…")
            self._horas_versiones(pg)
            self._resto, self._tarde = e["resto"], bool(e.get("tarde"))
            self._poner_prog(e["f"])                     # el boton y la escena; y la hora de fin (_poner_eta)

        def _horas_versiones(self, pg):
            """(2-dic, la persona eligio «hora de salida en cada tarjeta») «sale ~11:44» en cada video que falta del
            render y «listo 11:03» en el que ya salio (progreso.Progreso.salen / t_salio)."""
            if not hasattr(self.versiones, "poner_horas"):
                return
            salen = pg.salen(time.time())
            horas = {}
            for etq in self.versiones.filas:
                if etq in pg.t_salio:
                    horas[etq] = "salió %s" % time.strftime("%H:%M", time.localtime(pg.t_salio[etq]))
                elif etq in salen:
                    horas[etq] = "sale ~%s" % time.strftime("%H:%M", time.localtime(salen[etq]))
            self.versiones.poner_horas(horas)

        def _cerrar_avance(self, ahora="", bien=False):
            """(23-nov) Al terminar o fallar: cada paso con lo que tardo, el reloj del pie parado. bien = termino bien:
            lo que tardo cada paso queda guardado y el proximo estimado se corrige con eso (motor.factores_tiempo)."""
            pg = getattr(self, "_progreso", None)
            if pg is None:
                return
            pg.terminar()
            base = getattr(self, "_partes_base", None)
            if bien and base:
                real = pg.tiempos()
                qt_kit.correr_en_hilo(self, lambda: motor.guardar_tiempos(base, real), lambda r, e: None)
            e = pg.estado()
            self.pasos.poner_detalles(_lo_de_cada_paso(e))
            if self.trabajo_qml is not None:
                self.trabajo_qml.poner_inicio(0)
                self.trabajo_qml.raiz.setProperty("ventanaVista", True)    # (5-dic) el final siempre se mueve
                self.trabajo_qml.poner_ahora(ahora)
            self._progreso = None
            for t in (getattr(self, "_reloj_eta", None), getattr(self, "_refresco", None)):
                if t is not None:
                    t.stop()

        def _paso_vista(self, texto):
            """(1.6.0) La fila de pasos avanza con lo que va diciendo el trabajo (nunca hacia atras)."""
            orden = [c for c, _ in PASOS_VISTA]
            actual = self.pasos.activo()
            for clave_txt, paso in ETAPAS_VISTA:
                if clave_txt in texto:
                    paso = paso if paso in orden else "analizar"      # (mejora 2820) la IA y el oído van dentro
                    if actual is None or orden.index(paso) > orden.index(actual):
                        self.pasos.poner(paso, "activo")
                    return

        def _agregar_version(self, etq):
            """Una fila mas en el avance, sin perder lo que ya muestran las otras."""
            antes = [(e, f.estado, f.texto, f.pct, f.detalle) for e, f in self.versiones.filas.items()]
            b = self.versiones.b_cancelar
            cancelar = (b.isEnabled(), b.text())         # poner_versiones lo deja en «Cancelar»
            orden = [e for e, *_ in antes]
            # los tráilers juntos (el vertical despues de los horizontales) y las plantillas al final
            pos = max([i + 1 for i, e in enumerate(orden) if re.search(r"\d+min$", e)] or [0])
            self.versiones.poner_versiones(orden[:pos] + [etq] + orden[pos:])
            for e, estado, texto, pct, detalle in antes:
                self.versiones.poner(e, estado, texto, pct, detalle)
            b.setEnabled(cancelar[0])
            b.setText(cancelar[1])
            self._acomodar()

        @staticmethod
        def _etiqueta_linea(evento, video):
            """(17-dic, auditoría: se llamaba _etiqueta_video, igual que la de UN argumento de más arriba; esta, definida
            después en la misma clase, la PISABA y el popup de Plantillas —abrir en DaVinci— y las pastillas de cada video
            llamaban con un argumento: TypeError) (2-dic, VISTO: la tarjeta de la plantilla «HORIZONTAL 3 HORIZONTAL - 2026-11-21» salia como «2026-11-21» y
            nunca avanzaba) la etiqueta de la linea de un video del evento: «VIDEO FINAL HORIZONTAL 3 MIN» -> «3min»; el
            de una plantilla, su linea en DaVinci («HORIZONTAL 3 HORIZONTAL», sin la fecha que lleva su archivo)."""
            if str(video).upper().startswith("VIDEO FINAL"):
                return motor.rutas.etiqueta_de("%s - %s" % (evento, video))
            for t in motor.leer_estado().get("timelines") or []:      # la linea cuyo video se llama asi
                try:
                    if motor.rutas.nombre_video(t) == video:
                        return motor.rutas.etiqueta_de(t)
                except Exception:
                    pass
            return re.sub(r" - \d{4}-\d{2}-\d{2}$", "", str(video)).strip()

        def _nombres_entrega(self, etiquetas):
            """(5-dic) La página de armado dice el nombre REAL de cada video («TRAILER FINAL ANA (1 MIN)»,
            rutas.nombre_entrega) y el del evento arriba («ANA» o «MIS XV», rutas.titulo_videos)."""
            if self.trabajo_qml is None or not hasattr(self.versiones, "poner_nombres"):
                return
            nombres = {}
            for e in etiquetas or []:
                try:
                    nombres[e] = motor.rutas.nombre_entrega(e)
                except Exception:
                    pass
            cortos = {}
            if _mejora(2854):                            # (23-dic) su nombre corto, y de qué video es cada archivo
                cortos = {e: _nombre_corto(e) for e in etiquetas or []}
                _DE_ARCHIVO.update({n.upper(): cortos[e] for e, n in nombres.items()})
            self.versiones.poner_nombres(nombres, cortos)
            try:
                self.trabajo_qml.raiz.setProperty("evento", str(motor.rutas.titulo_videos() or ""))
            except Exception:
                pass

        def _rutas_vista(self, m, filas):
            """(2-dic, la persona: «doble clic para ver el render que terminó desde la interfaz») De que archivo es cada
            tarjeta: «Renderizando 3 timelines: A, B» da la linea de cada version (y de ahi el nombre de su archivo,
            rutas.nombre_entrega); «LISTO: TRAILER FINAL ANA (1 MIN).mov ya está terminado» dice cual ya se puede ver.
            True si la linea era de estas."""
            if not hasattr(self.versiones, "poner_ruta"):
                return False
            if getattr(self, "_archivo_etq", None) is None:
                self._archivo_etq = {}
            a = re.match(r"^Renderizando \d+ timelines?: (.+)$", m)
            if a:
                for t in a.group(1).split(", "):
                    try:
                        self._archivo_etq[motor.rutas.nombre_entrega(t.strip()).upper()] = motor.rutas.etiqueta_de(t.strip())
                    except Exception:
                        pass
                self._nombres_entrega(list(getattr(self.versiones, "filas", {}) or {}))   # ya con las versiones de la entrega
                return False                         # (la cuenta del render tambien la lee)
            a = re.match(r"^LISTO: (.+?\.(?:mov|mp4)) ya está terminado", m, re.I)
            if not a:
                return False
            archivo = a.group(1).strip()
            etq = self._archivo_etq.get(os.path.splitext(archivo)[0].upper())
            if etq not in filas:                     # sin el mapa: la primera ya renderizada que aun no tiene archivo
                etq = next((e for e, f in filas.items() if f.estado == "listo" and not self.versiones.ruta(e)),
                           next((e for e, f in filas.items() if f.estado == "render"), None))
            if etq in filas:
                if filas[etq].estado != "listo" or filas[etq].texto.startswith("Renderizado"):
                    filas[etq].poner("listo", "Listo", 1.0)
                self.versiones.poner_ruta(etq, archivo)     # solo el nombre: la carpeta se busca al abrirlo
            return True

        def _abrir_video_terminado(self, etq):
            """(2-dic) Doble clic en la tarjeta de un video listo: lo abre el reproductor del sistema (en un hilo). Si
            solo se sabe su nombre, se busca en VIDEO TERMINADO del evento; si no aparece, se abre esa carpeta.
            (5-dic) Si solo está armada (aún sin render): su vista previa (vista_previa.hacer, en un hilo)."""
            f = (getattr(self.versiones, "filas", None) or {}).get(etq)
            if f is not None and getattr(f, "estado", "") == "armada":
                self._ver_armada(etq)
                return
            ruta = self.versiones.ruta(etq) if hasattr(self.versiones, "ruta") else ""
            evento = (self.resultado or {}).get("evento") if self.trabajo is None else None
            carpeta_res = (self.resultado or {}).get("carpeta") if self.trabajo is None else None

            def buscar():
                import glob
                if ruta and os.path.isabs(ruta):
                    for x in (ruta, os.path.splitext(ruta)[0] + ".mp4"):
                        if os.path.isfile(x):
                            return x
                nombre = os.path.basename(ruta) if ruta else ""
                ev = evento or motor.leer_estado().get("evento") or ""
                carpetas = [rutas.videos_terminados(ev)] if ev else []
                carpetas += glob.glob(os.path.join(rutas.SALIDA, "EVENTO TERMINADO - *", "VIDEO TERMINADO"))
                carpetas += [os.path.join(c, s) for c in list(carpetas) for s in rutas.SUB_VIDEOS]   # (mejora 2506)
                if nombre:
                    for c in carpetas:
                        for x in (os.path.join(c, nombre), os.path.join(c, os.path.splitext(nombre)[0] + ".mp4")):
                            if os.path.isfile(x):
                                return x
                for c in ([carpeta_res] if carpeta_res else []) + carpetas[:1]:
                    if c and os.path.isdir(c):
                        return c                     # sin el archivo: la carpeta de los videos
                return None

            def listo(r, error):
                if not r:
                    self._popup("Míralo en «EVENTO TERMINADO», en el escritorio." if not rutas.CASA else "Míralo en «EVENTOS TERMINADOS».",
                                titulo="Video terminado")
                    return
                registro.info("Abriendo el video terminado: %s" % r)
                self._reproducir(r)
            qt_kit.correr_en_hilo(self, buscar, listo, baja=True)

        def _ver_armada(self, etq):
            """(5-dic) La vista previa de una línea armada, antes del render: las tomas y la música, sin color ni
            títulos (vista_previa.py). La primera vez tarda unos segundos; luego abre al instante."""
            if etq in getattr(self, "_haciendo_vista", set()):
                return
            self._haciendo_vista = getattr(self, "_haciendo_vista", set()) | {etq}
            registro.info("Vista previa de %s (armada, sin render)…" % etq)

            def hacer():
                import vista_previa
                return vista_previa.hacer(etq)

            def listo(r, error):
                self._haciendo_vista.discard(etq)
                if error is not None or not r:
                    self._popup("", titulo="Sin vista previa de %s" % etq, tipo="error", mas=str(error or "No tiene tomas."))
                    return
                self._reproducir(r)
            qt_kit.correr_en_hilo(self, hacer, listo, baja=True)

        def _reproducir(self, ruta):
            import barra_qml
            barra_qml.abrir_en_hilo(ruta)

        def _volver_del_final(self):
            """(2-dic) «Volver al inicio» de la pantalla final: la pantalla de avance se va fundiendose y vuelve el
            Inicio (antes se iba sola a los 7 s, de golpe, y no daba tiempo a abrir los videos)."""
            if self.trabajo is not None:
                return
            self._final_fijo = False
            self._quitar_reserva(videos=bool((self.resultado or {}).get("videos")))     # (la carpeta sigue a mano en el Inicio)

        def _versiones_vista(self, m):
            """(1.6.0) El estado de cada version: «1min lista» al armarse; en el render, «1min Rendering 45%»."""
            filas = self.versiones.filas
            if self._rutas_vista(m, filas):
                return
            a = re.match(r"^Calidad de (.+?): (\d+)/100", m)     # (8-dic, mejora 48/75) para el resumen del final
            if a:
                self.__dict__.setdefault("_puntajes", {})[a.group(1)] = int(a.group(2))
                return
            # (2-dic) el fin de cada video del render («… - VIDEO FINAL HORIZONTAL 3 MIN: Complete  C:\…»): su tarjeta
            # queda «Listo» (antes se quedaba en el ultimo % que se vio: «93 %» con el video ya terminado)
            a = re.match(r"^(.+? - .+?): (Complete|Failed|Cancelled)\s+(.*?)(?: \(\d+ MB\))?$", m)
            if a and motor.rutas.etiqueta_de(a.group(1)) in filas:
                f = filas[motor.rutas.etiqueta_de(a.group(1))]
                self._salio_del_render(f) if a.group(2) == "Complete" else f.poner("error", "No se pudo renderizar")
                if a.group(2) == "Complete" and a.group(3).strip() and hasattr(self.versiones, "poner_ruta"):
                    self.versiones.poner_ruta(motor.rutas.etiqueta_de(a.group(1)), a.group(3).strip())
                    if _mejora(2854):                # (23-dic; VISTO: «Volumen de el vertical», y su tarjeta sin su «Listo»)
                        n = os.path.splitext(re.split(r"[\\/]", a.group(3).strip())[-1])[0].upper()
                        self.__dict__.setdefault("_archivo_etq", {})[n] = motor.rutas.etiqueta_de(a.group(1))
                        _DE_ARCHIVO[n] = _nombre_corto(motor.rutas.etiqueta_de(a.group(1)))
                return
            # (2-dic) al continuar: lo ya renderizado o armado antes del corte
            a = re.match(r"^Ya estaban renderizados antes del corte: (.+?)\. Falta", m)
            if a:
                for e in a.group(1).split(", "):
                    if e.strip() in filas:
                        filas[e.strip()].poner("listo", "Listo", 1.0)
                return
            a = re.match(r"^(.+?) ya estaba armada antes del corte", m)
            if a and motor.rutas.etiqueta_de(a.group(1)) in filas:
                filas[motor.rutas.etiqueta_de(a.group(1))].poner("armada", "Armado" if _mejora(2854) else "Armada")
                return
            # (19-nov) el VERTICAL 1 min que el armado agrega solo (hay videos verticales): su fila, al anunciarlo
            if "se arma tambien el vertical 1 min" in m.lower() and "VERTICAL 1min" not in filas:
                self._agregar_version("VERTICAL 1min")
                filas = self.versiones.filas
            # (mejora 2350) el VIDEO DRON que no se pudo armar (motor.armar_video_dron / _armar_todo): su fila lo dice ya
            # (sin render, al final quedaba «Armada en DaVinci»)
            if "VIDEO DRON" in filas and "video de dron" in m.lower() and \
                    ("no se pudo armar" in m.lower() or "no se armó" in m.lower()):
                filas["VIDEO DRON"].poner("error", "No se armó")
                return
            # (mejora 2350) el VIDEO DRON que el armado suma solo (hay dron que se ve bien): su fila, con su nombre real
            if "se arma tambien el video dron" in m.lower() and "VIDEO DRON" not in filas:
                self._agregar_version("VIDEO DRON")
                filas = self.versiones.filas
                try:
                    self._nombres_entrega(list(filas))
                except Exception:
                    pass
                if "VIDEO DRON" in filas:
                    filas["VIDEO DRON"].poner("armando", "Armando…")
                return
            a = re.search(r"\b((?:VERTICAL )?\d+min) lista", m)
            b = re.search(r"VIDEO FINAL (VERTICAL |HORIZONTAL )?(\d+) MIN lista", m, re.I)    # nombre de linea de la 1.5.7
            etq = a.group(1) if a else (("VERTICAL " if (b.group(1) or "").upper().startswith("V") else "") + b.group(2)
                                        + "min") if b else None
            if etq is None:                          # (19-nov) las plantillas: «XV 2026-11-08 - PLANTILLA 1 lista: ...»
                etq = next((e for e in filas if re.search(r"(^|- )%s lista\b" % re.escape(e), m)), None)
            if etq in filas:
                n = re.search(r"lista: (\d+) (?:clips|planos)", m)  # «plano 87 de 140» en el render
                if n:
                    self._clips[etq] = int(n.group(1))
                filas[etq].poner("armada", "Armado" if _mejora(2854) else "Armada")      # («30 min, armado», como en la lista)
                sig = next((e for e, f in filas.items() if f.estado == "cola"), None)
                if sig and not re.search(r"\b\d+min \w+ \d+%", m):
                    filas[sig].poner("armando", "Armando…")
                return
            # la cola de render: «  95 s  1min Rendering 45% | PLANTILLA 1 Ready 0% | ...» (cada parte, su fila)
            render = []
            for parte in m.split(" | "):
                r = re.match(r"^\s*(?:\d+ s\s+)?(.+?) (\w+) (\d+)%\s*$", parte)
                if r:
                    render.append(r.groups())
            for etq, estado, pct in render:
                f = filas.get(etq)
                if f is None:
                    continue
                if estado == "Complete":
                    self._salio_del_render(f)
                elif estado in ("Failed", "Cancelled"):
                    f.poner("error", "No se pudo renderizar")
                elif estado == "Rendering":
                    clips = getattr(self, "_clips", {}).get(etq)
                    va = next((d.plano_en(etq, int(pct) / 100.0) for n, d in self.__dict__.get("_esc_datos") or []
                               if n == "datos_armado" and hasattr(d, "plano_en")), None)      # (mejora 2853) por su línea
                    f.poner("render", ("%s %%" if _mejora(2854) else "%s%%") % pct, int(pct) / 100.0, "plano %d de %d" % va if va else
                            "plano %d de %d" % (max(1, round(int(pct) / 100.0 * clips)), clips) if clips else "")
                else:
                    f.poner("cola", "En cola")

        def _salio_del_render(self, f):
            """Un video que sale de DaVinci: «Renderizado»; «Listo» lo dice su «LISTO: …», con el volumen ya puesto (23-dic; VISTO:
            el de 30 min decía «Listo» dos minutos antes, mientras la escena le ajustaba el volumen)."""
            if f.estado == "listo":
                return
            falta = _mejora(2854) and self._funcion_trabajo is None
            f.poner("listo", "Renderizado" if falta else "Listo", 1.0)

        @staticmethod
        def _nombre_version(texto):
            """«EVENTO - VIDEO FINAL VERTICAL 1 MIN» -> «1 min vertical»; una plantilla, su nombre («Plantilla 1»)."""
            if _mejora(2854):
                return _nombre_corto(motor.rutas.etiqueta_de(texto))
            a = re.search(r"VIDEO FINAL (HORIZONTAL |VERTICAL )?(\d+) MIN", texto)
            if a:
                return "%s min%s" % (a.group(2), " vertical" if (a.group(1) or "").startswith("V") else "")
            return texto.split(" - ")[-1].strip().title()

        def _evento_trabajo(self, m):
            """(1.9.36) Lo REAL que muestra la pantalla de trabajo, leido de cada linea del armado (barra_qml
            .TrabajoQML.poner_eventos). Solo manda si cambio algo."""
            t = getattr(self, "trabajo_qml", None)
            if t is None or not hasattr(t, "poner_eventos"):
                return
            ev = getattr(self, "_eventos", None)
            if ev is None:
                ev = self._eventos = {"armadas": [], "revisiones": []}
            s = str(m).strip()
            cambio = False
            # (17-dic, mejora 2343) también «IA lenta»: la revisión de la cámara lenta, con su tira (revision_lenta)
            a = re.match(r"^IA (?:detalle |fin |lenta )?(\d+)/(\d+)\s+(.+?): (.*?)(?: \| (\{.*\}))?$", s)
            if a:
                ev["ia"] = {"n": int(a.group(1)), "total": int(a.group(2)), "archivo": a.group(3),
                            "texto": a.group(4)[:140]}
                # (8-dic) el pase «de principio a fin» de la IA grande trae lo que vio cuadro por cuadro: la página lo
                # dibuja (Trabajo.qml, «fin»: cuadros [[segundo, estado]], d = lo que dura, a-b = de dónde a dónde sirve,
                # e = emoción 1-5, v = veredicto, p = plano, k = cámara, f = fase)
                if a.group(5):
                    import json
                    try:
                        fin = json.loads(a.group(5))
                    except ValueError:
                        fin = None
                    if isinstance(fin, dict) and isinstance(fin.get("c"), list):
                        num = lambda v, d=0.0: float(v) if isinstance(v, (int, float)) else d
                        ev["ia"]["fin"] = {
                            "c": [{"t": num(c[0]), "e": str(c[1])[:14]} for c in fin["c"][:14]
                                  if isinstance(c, list) and len(c) >= 2],
                            "d": num(fin.get("d")), "a": num(fin.get("a")), "b": num(fin.get("b")),
                            "e": int(num(fin.get("e"))), "v": str(fin.get("v") or "")[:12],
                            "p": str(fin.get("p") or "").replace("_", " ")[:16],
                            "k": str(fin.get("k") or "")[:14], "f": str(fin.get("f") or "")[:14]}
                        if fin.get("lento"):              # (mejora 2343) segundos limpios y cuadros sucios
                            ev["ia"]["fin"].update(lento=True, l=num(fin.get("l")), m=int(num(fin.get("m"))))
                            # el texto de la ficha en palabras, no el del registro («espaldas 6.75 s, estorbo 13.25 s»)
                            nombres = {"estorbo": "algo delante", "delante": "algo delante", "espaldas": "de espaldas",
                                       "borrosa": "borrosa", "sin_ver": "sin ver"}
                            dice = []
                            for mot in re.findall(r"(\w+) \d+(?:\.\d+)? s", a.group(4)):
                                if nombres.get(mot, mot) not in dice:
                                    dice.append(nombres.get(mot, mot))
                            ev["ia"]["texto"] = ("Fuera del lento: " + ", ".join(dice)) if dice else \
                                "Limpia: puede ir en lento de principio a fin"
                self._miniatura_de(a.group(3))               # (3-dic) SU miniatura, nunca la de otra toma
                cambio = True
            # (7-dic, la persona: «no es igual al ejemplo») las caras de una foto (caras.repaso): sus cajas de 0 a 1, cuál
            # es la festejada y en cuántas fotos sale; la página la enseña en modo «caras» con sus recuadros
            a = None if cambio else re.match(r"^caras (.+?) \| (\{.*\})$", s)
            if a:
                import json
                try:
                    dato = json.loads(a.group(2))
                except ValueError:
                    dato = None
                if isinstance(dato, dict) and isinstance(dato.get("c"), list):
                    ev["n_caras"] = ev.get("n_caras", 0) + 1
                    ev["caras"] = dict(dato, id=ev["n_caras"], archivo=a.group(1).strip()[:80])
                    self._miniatura_de(ev["caras"]["archivo"])
                    cambio = True
            # (2-dic, la persona: «no sé qué está haciendo») el archivo que el análisis revisa ahora («  12/65  X.MP4»)
            a = None if cambio else re.match(r"^(\d+)/(\d+)\s+(\S.*)$", s)
            if a and int(a.group(2)) > 0 and (" | " in a.group(3) or re.search(r"\.\w{2,4}$", a.group(3).strip())):
                # (5-dic) solo un ARCHIVO: «34/60 reconocidos (12 s)» de la IA entraba al muro como una toma más
                # (3-dic) «12/65  X.MP4 | 1920x1080 · 30p · 0:12 · iPhone · nítida 73 % · firme»: la ficha medida
                archivo, _, ficha = a.group(3).partition(" | ")
                ev["analiza"] = {"n": int(a.group(1)), "total": int(a.group(2)), "archivo": archivo.strip()[:80],
                                 "ficha": ficha.strip()[:260]}
                vistos = ev.setdefault("vistos", [])
                if not vistos or vistos[0]["archivo"] != ev["analiza"]["archivo"]:
                    ev["n_visto"] = ev.get("n_visto", 0) + 1
                    vistos.insert(0, {"id": ev["n_visto"], "archivo": ev["analiza"]["archivo"],
                                      "ficha": ev["analiza"]["ficha"]})
                    del vistos[24:]
                self._miniatura_de(ev["analiza"]["archivo"])
                self._mini_adelantar(ev["analiza"]["archivo"])
                cambio = True
            # (3-dic, la persona: «cómo decide qué toma es buena o mala, todo en tiempo real») el veredicto REAL del
            # armado por toma («toma X.MP4 | sirve: 12 s buenos de 20 (fuera: movida)» / «toma X | fuera: oscura»)
            # (5-dic, la persona: «una animación del por qué se descartó el pedazo… o el video», «fotos malas»): la
            # línea trae al final los datos de la animación: de una toma, su mapa («b12.M4.b30»: tramos buenos y malos
            # con la letra del motivo, en medios segundos) y lo que dura; de una foto, la caja de la cara que decide,
            # lo medido (0-100) y, si es repetida, la foto que queda. Las fotos llegan solo las que quedan FUERA
            a = None if cambio else re.match(r"^(toma|foto) (.+?) \| (sirve|fuera): (.*?)(?: \| (\{.*\}))?$", s)
            if a:
                j = ev.setdefault("juicio", {"sirve": 0, "fuera": 0, "motivos": {}, "lista": [], "n": 0})
                tipo, que, toma, dice = a.group(1), a.group(3), a.group(2).strip(), a.group(4).strip()
                extra = {}
                if a.group(5):
                    import json
                    try:
                        extra = json.loads(a.group(5))
                    except ValueError:
                        extra = {}
                # (5-dic) por ARCHIVO: el plan se rehace (y otra vez para el vertical) y repite todas sus líneas; antes
                # «sirven / fuera» salía doble o triple y cada toma volvía a pasar por el microanálisis
                por = getattr(self, "_juicio_por", None)
                if por is None:
                    por = self._juicio_por = {}
                if por.get(toma) != (que, dice, tipo):
                    por[toma] = (que, dice, tipo)
                    tomas = [v for v in por.values() if v[2] == "toma"]
                    j["sirve"] = sum(1 for v in tomas if v[0] == "sirve")
                    j["fuera"] = len(tomas) - j["sirve"]
                    motivos = {}
                    for v in tomas:
                        if v[0] == "fuera":
                            motivos[v[1]] = motivos.get(v[1], 0) + 1
                    j["motivos"] = motivos
                    j["n"] += 1
                    fila = {"id": j["n"], "archivo": toma[:80], "veredicto": que, "texto": dice[:90], "tipo": tipo,
                            "mapa": str(extra.get("m") or "")[:900], "dur": float(extra.get("d") or 0.0),
                            "cara": ",".join("%.4f" % float(x) for x in extra["c"][:4])
                            if isinstance(extra.get("c"), list) and len(extra["c"]) >= 4 else "",
                            "valor": int(extra["v"]) if isinstance(extra.get("v"), (int, float)) else -1,
                            "gemela": str(extra.get("g") or "")[:80]}
                    j["lista"] = (j["lista"] + [fila])[-12:]
                    self._miniatura_de(toma, en_orden=True)
                    if fila["gemela"]:
                        self._miniatura_de(fila["gemela"], en_orden=True)
                    cambio = True
            # «fotos | 294 sirven · 105 fuera | {"repetida": 82, "ojos cerrados": 10}»: la cuenta de TODAS las fotos
            a = None if cambio else re.match(r"^fotos \| (\d+) sirven · (\d+) fuera(?: \| (\{.*\}))?$", s)
            if a:
                j = ev.setdefault("juicio", {"sirve": 0, "fuera": 0, "motivos": {}, "lista": [], "n": 0})
                cuenta = {}
                if a.group(3):
                    import json
                    try:
                        cuenta = {str(k)[:40]: int(v) for k, v in json.loads(a.group(3)).items()}
                    except (ValueError, TypeError, AttributeError):
                        cuenta = {}
                nuevo = {"sirven": int(a.group(1)), "fuera": int(a.group(2)), "motivos": cuenta}
                if j.get("fotos") != nuevo:
                    j["fotos"] = nuevo
                    cambio = True
            # (3-dic, la persona eligió la propuesta 5: «la historia por capítulos») los capítulos del video que se arma
            # (build_trailers.capitulos_de, con la portada y el abanico de fotos de cada uno) y cuál se llena mientras
            # DaVinci pone sus planos («capitulo k | i/n»; «capitulos puestos | N» al terminar)
            a = None if cambio else re.match(r"^capitulos (.+?) \| (\[.*\])$", s)
            if a:
                import json
                try:
                    lista = [c for c in json.loads(a.group(2)) if isinstance(c, dict) and c.get("t")][:16]
                except ValueError:
                    lista = []
                if lista:
                    ev["capitulos"] = {"id": (ev.get("capitulos") or {}).get("id", 0) + 1, "lista": lista,
                                       "version": self._nombre_version(a.group(1)), "k": -1, "f": 0.0,
                                       "puestos": False}
                    # (17-dic, mejora 2344) la canción de ESTE video («ritmo <sufijo> | {…}», build_trailers)
                    v = re.search(r"(\d+)\s*MIN\b", a.group(1).upper())   # «… - 3min» o «VIDEO FINAL … 3 MIN»
                    clave = (v.group(1) + "min") if v else ("pelicula" if "PELICULA" in a.group(1).upper() else "")
                    ev["capitulos"].update(clave=clave, ritmo=(ev.get("_ritmos") or {}).get(clave))
                    for c in lista:                   # (5-dic) y cada toma de su fila («tomas»)
                        ts = c.get("ts") if isinstance(c.get("ts"), dict) else {}
                        for archivo in [c.get("portada")] + list(c.get("fotos") or []) + list(c.get("tomas") or []):
                            if archivo:
                                self._miniatura_de(archivo, t=ts.get(archivo))   # (7-dic) del segundo que entra
                    cambio = True
            a = None if cambio else re.match(r"^ritmo (\S+) \| (\{.*\})$", s)
            if a:
                import json
                try:
                    dato = json.loads(a.group(2))
                except ValueError:
                    dato = None
                if isinstance(dato, dict) and dato.get("g"):
                    ev.setdefault("_ritmos", {})[a.group(1)] = dato
                    if ev.get("capitulos") and ev["capitulos"].get("clave") == a.group(1):
                        ev["capitulos"]["ritmo"] = dato
                    cambio = True
            a = None if cambio else re.match(r"^capitulo (\d+) \| (\d+)/(\d+)$", s)
            if a and ev.get("capitulos"):
                ev["capitulos"].update(k=int(a.group(1)), f=int(a.group(2)) / float(max(1, int(a.group(3)))))
                cambio = True
            if not cambio and s.startswith("capitulos puestos | ") and ev.get("capitulos"):
                ev["capitulos"]["puestos"] = True
                cambio = True
            # (8-dic) solo si la línea dice « lista: »: sobre la línea larga de los capítulos (2-6 mil letras de JSON)
            # este patrón probaba cada letra hasta el final (MEDIDO: ~100 ms de tirón en la ventana al llegar la historia)
            a = re.search(r"(?:VIDEO FINAL (HORIZONTAL |VERTICAL )?(\d+) MIN|(\S.*?)) lista: (\d+) (?:clips|planos)", s) \
                if " lista: " in s and not (s.startswith("«") and _mejora(2850)) else None      # (el plan aún no es un video)
            if a and not cambio:
                nombre = self._nombre_version(a.group(0).rsplit(" lista: ", 1)[0])
                ev["armadas"] = (ev["armadas"] + [{"nombre": nombre, "clips": int(a.group(4))}])[-8:]
                if ev.get("capitulos"):
                    ev["capitulos"]["puestos"] = True
                cambio = True
            a = re.match(r"^Audio masterizado: (.+?)\s+\(antes ([-\d.]+) LUFS.*?ahora ([-\d.]+) LUFS", s)
            if a:
                ev["master"] = {"archivo": a.group(1), "antes": float(a.group(2)), "ahora": float(a.group(3))}
                cambio = True
            # (1.9.38) la hoja con el cuadro de cada aviso de la IA (revision_ia.hoja_revisar): se ve en la pantalla
            a = re.match(r"^Hoja REVISAR: (.+?\.jpg) \((\d+) avisos", s)
            if a and os.path.isfile(a.group(1)):
                from PySide6.QtCore import QUrl
                base, n = os.path.splitext(os.path.basename(a.group(1)))[0], int(a.group(2))
                previa = base.endswith("(antes del render)")
                hoja = {"ruta": a.group(1), "url": QUrl.fromLocalFile(a.group(1)).toString(), "video": base, "n": n}
                if _mejora(2850):                  # (23-dic; VISTO: «10 cosas para revisar», «1 cosa…» y «3 cosas…», sin de qué video)
                    quien = re.sub(r"\s*\(antes del render\)$", "", base)      # «AUTOMATICO 1 VERTICAL - 2026-11-14 (antes del render)»
                    quien = self._nombre_version(re.sub(r"(?: VERTICAL| HORIZONTAL)? - \d{4}-\d\d-\d\d$", "", quien)) if previa else _video_corto(base)
                    hoja["texto"] = "%s: %s" % (quien[:1].upper() + quien[1:], _plural(n, "plano por mirar", "planos por mirar") if previa
                                                else "la IA marcó %d" % n)
                ev["hojas"] = ([h for h in ev.get("hojas", []) if h["ruta"] != a.group(1)] + [hoja])[-4:]
                cambio = True
            for empieza, ok in (("Imagen ", None), ("Audio de ", None), ("Revision con IA de ", None),
                                ("REVISAR (IA) ", False), ("AVISO: TOMA AL REV", False), ("LISTO: ", True)):
                if s.startswith(empieza):
                    if ok is not None:
                        bien = ok
                    elif empieza == "Audio de ":
                        bien = "sin clics" in s
                    elif empieza == "Revision con IA de ":
                        bien = "nada fuera de lugar" in s
                    else:                                  # «Imagen …»: (ok) o «sin cuadros negros ni congelados»
                        bien = not re.search(r"ALTA|REVISAR", s) and ("ok" in s or "sin cuadros" in s)
                    texto = re.sub(r"\s*\(.*?\)\s*", " ", s).replace(".mov", "").replace(".mp4", "")
                    if _mejora(2345):                  # (17-dic) en palabras y con su video («1 min»)
                        texto = _texto_revision(s) or texto
                    rv = {"texto": texto[:110], "ok": bool(bien)}
                    if " · " in texto and _mejora(2345):     # el video y lo que dice («1 min» · «audio limpio»)
                        rv.update(v=texto.split(" · ", 1)[0], corto=texto.split(" · ", 1)[1][:100])
                    ev["revisiones"] = (ev["revisiones"] + [rv])[-7:]
                    cambio = True
                    break
            # (1.9.43, la persona: «la página de armado pule más, que tenga animaciones o análisis reales de lo que
            # realmente está haciendo, más interactivo») tu día por momentos, las horas y «Lo que hace ahora»
            a = re.match(r"^(MAQUILLAJE|IGLESIA|FIESTA)\s+(\d+) fotos \|\s*(\d+) videos \(\s*(\d+) dron\) \|\s*([\d.]+) min", s)
            if a:
                ev.setdefault("momentos", {})[a.group(1)] = {"fotos": int(a.group(2)), "videos": int(a.group(3)),
                                                            "dron": int(a.group(4)), "min": float(a.group(5))}
                h = re.search(r" · (\d{1,2}:\d{2}) a (\d{1,2}:\d{2})$", s)     # (mejora 2343) sus horas
                if h:
                    ev["momentos"][a.group(1)].update(desde=h.group(1), hasta=h.group(2))
                cambio = True
            a = re.match(r"^Clasificaci[oó]n automatica creada.*?\):\s*(.+)$", s)
            if a:
                ev["horas"] = dict((k, v) for k, v in re.findall(r"(MAQUILLAJE|IGLESIA|FIESTA) (\d{1,2}:\d{2})", a.group(1)))
                cambio = True
            # (9-dic, propuestas 75 y 98) otro programa entró a la tarjeta de video a mitad del render (la página lo
            # marca en el cuadro hasta que ese video queda listo) y los avisos que no son error (una pastilla ámbar)
            a = re.match(r"^AVISO: (.+?) empezó a usar la tarjeta de video", s)
            if a:
                ev["gpu"] = {"quien": a.group(1)[:40], "n": (ev.get("gpu") or {}).get("n", 0) + 1}
                cambio = True
            elif AVISA.match(s):
                texto = _aviso_claro(re.sub(r"^(AVISO|Aviso): ", "", s))
                if not _mejora(2885):
                    if texto:
                        ev["n_aviso"] = ev.get("n_aviso", 0) + 1
                        ev["aviso"] = {"t": texto, "n": ev["n_aviso"]}
                        cambio = True
                else:                                 # cada uno UNA vez (el análisis los repite en cada pasada)
                    clave = re.sub(r"\d+", "", texto or "")
                    if texto and clave not in ev.setdefault("_avisados", set()):
                        ev["_avisados"].add(clave)
                        ev["n_aviso"] = ev.get("n_aviso", 0) + 1
                        ev["avisos"] = (ev.get("avisos") or [])[-4:] + [{"t": texto, "n": ev["n_aviso"]}]
                        cambio = True
            if s.startswith("LISTO: ") and ev.pop("gpu", None) is not None:
                cambio = True
            if s.startswith("Renombrados en su carpeta: "):
                self._renombres_a_la_pagina()         # (propuesta 21) las teselas viajan a su sitio nuevo
            if _insignias(ev, s):
                cambio = True
            if cambio:
                t.poner_eventos({k: v for k, v in ev.items() if not k.startswith("_")})   # (2344) «_»: solo de Python
            self._escenas_linea(s, ev)                   # (22-dic) lo de cada escena nueva, en su módulo

        # ---- (22-dic, la persona: «mejorar las animaciones de los análisis y armando y de ia y oído y de todos los pasos
        # … más impactantes y con datos reales») Las escenas nuevas de la página de trabajo leen lo suyo de dos módulos:
        # datos_analisis.py («datosAnalisis»: Analizar, IA y oído) y datos_armado.py («datosArmado»: de Armar al final).
        # Cada uno trae `class Datos(ventana, entregar)` con empezar(op) · linea(s, ev) · terminar(). linea() corre en el
        # hilo de la ventana (solo mira el texto; el disco va en su hilo); entregar(d, parte=False) se llama desde
        # cualquier hilo y junta lo que llega en 80 ms (barra_qml.Buzon). Si uno falta o falla, la página sigue igual
        def _escenas(self):
            """[(nombre, Datos)] de los dos módulos; se crean al empezar el primer trabajo."""
            hay = self.__dict__.get("_esc_datos")
            if hay is None:
                t = getattr(self, "trabajo_qml", None)
                if t is None or not hasattr(t, "buzon"):     # la página aún no nace (sale unos segundos después de abrir)
                    return []
                hay = self._esc_datos = []
                for nombre, propiedad in (("datos_analisis", "datosAnalisis"), ("datos_armado", "datosArmado")):
                    try:
                        if nombre == "datos_analisis":
                            import datos_analisis as modulo
                        else:
                            import datos_armado as modulo
                        hay.append((nombre, modulo.Datos(self, t.buzon(propiedad))))
                    except Exception as ex:
                        self._escena_falla(nombre, ex)
            return hay

        @staticmethod
        def _cargar_escenas():
            """(22-dic, MEDIDO) En su hilo, al nacer la página: cargados al pulsar «Empezar» paraban la ventana."""
            for m in ("datos_analisis", "datos_armado"):
                try:
                    __import__(m)
                except Exception:                    # (si uno falla, _escenas lo vuelve a intentar y lo anota)
                    pass

        def _escena_falla(self, nombre, ex):
            """Una línea en el registro por módulo y tipo de fallo: la página de trabajo nunca se cae por una escena."""
            clave = (nombre, type(ex).__name__, str(ex)[:60])
            dichas = self.__dict__.setdefault("_esc_fallos", set())
            if clave not in dichas:
                dichas.add(clave)
                registro.info("Escena «%s» sin datos: %s: %s" % (nombre, type(ex).__name__, str(ex)[:200]))

        def _escenas_linea(self, s, ev=None, solo=None):
            for nombre, datos in self._escenas():
                try:
                    if solo is None or nombre == solo:
                        datos.linea(s, ev or {})
                except Exception as ex:
                    self._escena_falla(nombre, ex)

        def _escenas_empezar(self, op):
            for nombre, datos in self._escenas():
                try:
                    datos.empezar(dict(op or {}))
                except Exception as ex:
                    self._escena_falla(nombre, ex)

        def _escenas_esperar(self):
            """(22-dic, mejora 2617) Empieza el análisis de la espera: lo que mide queda guardado para sus escenas (y para la
            tira de la sala), y al pulsar «Empezar» la página ya lo trae."""
            for nombre, datos in self._escenas():
                try:
                    if hasattr(datos, "esperar"):
                        datos.esperar()
                except Exception as ex:
                    self._escena_falla(nombre, ex)

        def _escenas_terminar(self):
            for nombre, datos in self.__dict__.get("_esc_datos") or []:
                try:
                    datos.terminar()
                except Exception as ex:
                    self._escena_falla(nombre, ex)

        @staticmethod
        def _url_de_ruta(ruta):
            """«file:///…» de un archivo del disco, para un Image de QML ("" sin ruta). Vale desde cualquier hilo."""
            from PySide6.QtCore import QUrl
            return QUrl.fromLocalFile(str(ruta)).toString() if ruta else ""

        def _dato_de_paso(self, m):
            """(23-dic, segunda vuelta; VISTO en la boda 62: arriba «Armando 30 min · música» y en la escena «Encuadrando a quien
            habla», cinco minutos) «@fase VIDEO… | encuadrando a quien habla» no va al registro, pero dice qué hace DaVinci en ESE
            momento: lo cuenta la pista del icono del paso, con las mismas palabras que la escena."""
            import progreso
            pg = getattr(self, "_progreso", None)
            if pg is not None and _mejora(2850) and _mejora(2826) and progreso._FASE.match(m.strip()):
                pg.linea(m)
                self._pedir_refresco()

        def _revisar_senal(self):
            """(2-dic) El armado lleva SIN_SENAL_S sin dar señales: se corta su proceso y continúa solo (como mucho
            REINICIOS_AUTO veces por armado). DaVinci colgado lo cierra antes el vigía (20 s)."""
            t = self.trabajo
            if t is None:
                self._reloj_senal.stop()
                return
            # (7-dic) aún espera su turno (el análisis de fondo tiene el motor): no hay armado callado, solo en fila. La
            # cuenta empieza cuando arranque su proceso
            if getattr(t, "esperando_turno", False):
                self._ultima_senal = time.time()
                return
            quieto = time.time() - max(getattr(self, "_ultima_senal", 0.0), getattr(t, "ultima", 0.0))
            if quieto < SIN_SENAL_S or getattr(self, "_reinicio_auto", False):
                return
            # (2-dic, VISTO 13:31: con Florence-2, Qwen3 y CLIP mirando las fotos el armado no escribió nada 3 min, el
            # vigía lo dio por «esperando a DaVinci», cerró DaVinci y lo reinició) si el proceso del armado o lo que
            # lanzó (las IA, ffmpeg) sigue gastando procesador o disco, está TRABAJANDO: no se corta
            if self._armado_trabaja(t):
                self._ultima_senal = time.time()
                if not getattr(self, "_dicho_callado", False):
                    self._dicho_callado = True
                    registro.info("El armado lleva %d min sin escribir pero sigue trabajando (procesador o disco de "
                                  "sus IA): no se corta." % (quieto // 60))
                return
            n = getattr(self, "_reinicios_auto", 0)
            if n >= REINICIOS_AUTO:
                return
            # (7-dic) armado aparte cuyo proceso aún no arrancó o ya salió: nada que cortar ni que reiniciar (en un hilo,
            # padre None, sigue como antes: cerrar DaVinci suelta la llamada trabada)
            padre = getattr(t, "padre", None)
            if padre is not None and (padre.proc is None or padre.proc.poll() is not None):
                self._ultima_senal = time.time()
                return
            self._reinicios_auto = n + 1
            self._reinicio_auto = True
            registro.info("El armado lleva %d min sin dar señales: lo reinicio y sigue donde iba (%d de %d)."
                          % (quieto // 60, n + 1, REINICIOS_AUTO))
            self._avisar("El armado se quedó parado %d min: lo reinicio y sigue donde iba." % (quieto // 60), "warn")
            try:
                t.matar()
            except Exception:
                pass
            # sin latir = una llamada a DaVinci que no vuelve: DaVinci también se cierra (al seguir se abre otra vez)
            self._cerrando_dv = True

            def cerrar():
                import vigia_davinci
                if vigia_davinci.abierto():
                    vigia_davinci.cerrar("el armado se quedó esperando a DaVinci")

            def listo(*_):
                self._cerrando_dv = False
            qt_kit.correr_en_hilo(self, cerrar, listo)

        def _armado_trabaja(self, t):
            """(2-dic) ¿El proceso del armado y sus hijos (IA, ffmpeg) gastaron procesador o disco desde la última
            mirada? Mira cada SIN_SENAL_S (en la ventana: Toolhelp y GetProcessTimes, sin consolas)."""
            try:
                padre = getattr(t, "padre", None)
                pid = padre.proc.pid if padre is not None and padre.proc is not None else None
                if not pid:
                    return False
                import apagar
                import vigilante
                procs = apagar._procesos()
                arbol, nuevos = {pid}, [pid]
                while nuevos:
                    nuevos = [q for q, (pp, _exe) in procs.items() if pp in arbol and q not in arbol]
                    arbol.update(nuevos)
                ahora = {}
                for q in arbol:
                    cpu, io = vigilante.actividad(q)
                    ahora[q] = (cpu or 0.0, io or 0)
                previo = getattr(self, "_act_armado", None)      # (pid del armado, medida): solo del MISMO armado
                antes = previo[1] if previo and previo[0] == pid else {}
                self._act_armado = (pid, ahora)
                cpu_d = sum(max(0.0, c - antes.get(q, (c, i))[0]) for q, (c, i) in ahora.items())
                io_d = sum(max(0, i - antes.get(q, (c, i))[1]) for q, (c, i) in ahora.items())
                # (sin mirada anterior, la primera vez cuenta lo gastado desde que nació el proceso: no se corta)
                return not antes or cpu_d >= 2.0 or io_d >= 8 * 1024 * 1024
            except Exception:
                return False

        def _continuar_auto(self):
            """Tras un reinicio por falta de señales: el mismo armado, donde se quedó (motor.leer_pendiente)."""
            if self.trabajo is not None or getattr(self, "_cerrando_dv", False):
                QTimer.singleShot(2000, self._continuar_auto)    # aún se cierra el proceso viejo o DaVinci
                return
            pend = motor.leer_pendiente()
            if not pend or not pend.get("op"):
                return
            op = dict(pend.get("op") or {}, continuar=True)
            self._arrancar(op, bool(op.get("render", True)), "Sigue el armado de %s…" % (pend.get("evento") or "tu evento"))

        def _linea(self, m):
            self._ultima_senal = time.time()          # (2-dic) el armado da señales (_revisar_senal)
            if m.startswith("  @"):                   # (22-dic, mejoras 2610-2617) solo datos para las escenas: ni registro
                self._escenas_linea(m.strip())        # ni el paso en que va…
                if m.startswith(("  @fase ", "  @juez ")):
                    self._dato_de_paso(m)             # …pero lo que se hace en ese segundo, sí (23-dic)
                return
            # (22-dic, MEDIDO: 46 ms de la ventana) los capítulos traen 15-22 mil letras de datos para la página: en el cuadro
            # de texto solo su principio (en el archivo del registro, entera), y a las tarjetas no les dicen nada
            larga = m.startswith("capitulos ") and " | [" in m
            if not SOLO_PAGINA.match(m):
                self.registro.appendPlainText(m.split(" | [")[0] if larga else m)
                registro.info(m)
            if not larga:
                self._versiones_vista(m)
            self._evento_trabajo(m)                      # (1.9.36) lo real de cada escena
            pg = getattr(self, "_progreso", None)
            if pg is not None:                           # (23-nov) el % de cada paso y la hora de fin: progreso.py
                pg.linea(m)                              # (y el paso que corre: sabe que «Masterizar» no empieza
                self._pedir_refresco()                   # mientras quede algo en la cola de render)
            else:
                self._paso_vista(m)
            a = re.match(r"\s+(\d+)/(\d+)\s+(\S.*)$", m)         # avance del analisis: «  12/65  DSC_0012.MP4»
            if a and int(a.group(2)) > 0:
                self._sub("Analizando %s de %s · %s" % (a.group(1), a.group(2), a.group(3).split(" | ")[0][:40]))
                return
            if m.startswith("Esperando a"):              # (1.8.0) DaVinci tarda en abrir / una copia sigue: que se vea
                self._sub(m)
                return
            for clave, pct, texto, fase in self.LINEAS:  # (la escena: la fase que empieza; el % ya no sale de aqui)
                if clave in m:
                    if self.pasos_go.get(fase) != "hecho":
                        self._marcar(fase, "activo")
                    self._sub(texto + "…")
                    break

        def _avance(self, pct, texto):
            if pct >= 96:
                self._marcar("resolve", "activo")
            elif pct >= 46:
                self._marcar("sfx", "activo")
            pg = getattr(self, "_progreso", None)
            if pg is not None:
                pg.avance(pct, texto)
                self._pedir_refresco()
            else:
                self._paso_vista(texto)
            self._sub(texto + "…")

        def _cancelar(self):
            """(1.6.0) «Cancelar»: lo ya armado queda en DaVinci; el trabajo se corta en el paso que va (el render se
            detiene en DaVinci)."""
            if self.trabajo is None or rutas.PARAR.is_set():      # (ya se está cancelando: no se pregunta dos veces)
                return
            si = self._si("", "Sí, cancelar", "Seguir", "aviso", "¿Cancelar?", escena={"es": "cancela"}, mas="Lo ya armado se queda en DaVinci.")
            if not si or self.trabajo is None:
                return
            self._cancelar_sin_preguntar()

        def _cancelar_por_tecla(self):
            """(15-dic, mejora 1152) La misma pregunta que «Cancelar», con «Seguir» por defecto: una Esc sin querer y
            luego Enter (o Esc otra vez) siguen trabajando."""
            if self.trabajo is None or rutas.PARAR.is_set() or getattr(self, "popup_abierto", None) is not None:
                return
            r = self._popup("", ("Sí, cancelar", "Seguir"), "aviso", "¿Cancelar?", primario=1, escena={"es": "cancela"}, mas="Lo ya armado se queda en DaVinci.")
            if r == 0 and self.trabajo is not None:
                self._cancelar_sin_preguntar()

        def _cancelar_sin_preguntar(self):
            """El corte de «Cancelar» (también desde la API: api_local.cancelar)."""
            if self.trabajo is None:
                return
            rutas.PARAR.set()
            self.versiones.b_cancelar.setEnabled(False)
            self.versiones.b_cancelar.setText("Cancelando…")
            self._sub("Cancelando…")
            # (2-dic, la persona: «al cancelar el trabajo no lo cancela de inmediato») el armado se paraba recién en su
            # siguiente paso (minutos en una llamada larga a DaVinci, ffmpeg o la IA): 3 s para pararse solo y, si no,
            # se corta su proceso y el render de DaVinci se detiene. Lo armado queda en DaVinci.
            QTimer.singleShot(CANCELAR_S * 1000, self._cortar_trabajo)

        def _cortar_trabajo(self):
            """(2-dic) El armado no se detuvo solo en CANCELAR_S: su proceso (y lo que abrió: ffmpeg, la IA, el vigía)
            se termina y, en un hilo, se detiene el render de DaVinci. DaVinci no se cierra."""
            t = self.trabajo
            if t is None or not t.isRunning():
                return
            registro.info("Cancelar: el armado no se detuvo en %d s; lo corto ya (lo armado queda en DaVinci)."
                          % CANCELAR_S)
            try:
                t.matar()
            except Exception:
                pass
            qt_kit.correr_en_hilo(self, lambda: motor.parar_render(registro.info), lambda r, e: None, baja=True)

        # ---- la escena: geometria y barra de abajo
        def _geo_escena(self):
            c = self.boton.mapTo(self.cielo, self.boton.rect().center())
            r = self.boton.width() * (0.62 if self.boton.estado == "trabajando" else 0.50)
            arriba = self.reserva.mapTo(self.cielo, self.reserva.rect().topLeft())
            cx = self.reserva.mapTo(self.cielo, self.reserva.rect().center()).x()
            if self.reserva.height() > 0:
                r = min(r, max(110.0, arriba.y() - c.y() - 22.0))
            return QPointF(c), float(r), QRectF(cx - 240, arriba.y(), 480, len(PASOS_GO) * 34)

        def _tramos(self):
            pesos = dict(PESO_GO)
            if not getattr(self, "_con_render", True):
                pesos["sfx"] = pesos["resolve"] = 0.0
            total = sum(pesos.values()) or 1.0
            out, x = [], 0.0
            for k, _ in PASOS_GO:
                w = pesos[k] / total
                out.append((k, x, x + w, getattr(self, "pasos_go", {}).get(k, "pendiente")))
                x += w
            return out

        def _datos_barra(self):
            return None                              # (1.6.0) sin la barra de la escena: el avance va en self.versiones
            b = self.boton
            if b.estado == "trabajando":
                prog = b._prog_visto
            elif b.estado in ("hecho", "error") and 0.0 <= b._cierre < 2.6:
                prog = 1.0 if b.estado == "hecho" else b._prog_visto
            else:
                return None
            izq = der = ""
            if b.estado == "trabajando":
                orden = [k for k, _ in PASOS_GO]
                activa = next((k for k in orden if self.pasos_go.get(k) == "activo"), None)
                if activa:
                    izq = "%d/%d · %s" % (orden.index(activa) + 1, len(orden), dict(PASOS_GO)[activa])
                der = "%d%%" % int(round(prog * 100))
            elif b.estado == "hecho":
                der = "100%"
            return {"prog": prog, "tramos": self._tramos(), "estado": b.estado, "cierre": b._cierre, "izq": izq, "der": der}

        def _quitar_reserva(self, videos=False):
            """Termino el trabajo (o la escena guardo sus etiquetas): vuelve el panel de abajo. (2-dic) Con la pantalla
            final fija (hay videos para ver) espera a «Volver al inicio». videos (24-dic): enseña «Abrir videos terminados»,
            ya con la foto tomada (antes, el botón corría la página y salía en la foto)."""
            if getattr(self, "_final_fijo", False):
                return
            if (_mejora(2935) and self.panel_trabajo.isHidden() and not self.hueco_boton.isHidden()
                    and not self.dock.isHidden()):
                # (24-dic, VISTO cuadro a cuadro) ya se había vuelto («Volver al inicio» u otra carpeta antes de los 7 s de
                # _liberar): la barra desaparecía 0,2 s y entraba otra vez, sola
                return
            if self.boton.estado != "trabajando" and self.trabajo is None:
                # (24-dic, mejora 2935) la página del armado se va y las piezas del Inicio llegan una tras otra (salían de
                # golpe); con «Volver al inicio» ya se fundió sola (Trabajo.qml, «salida»)
                llega = _mejora(2935) and self.paginas.currentIndex() == 0 and self.hueco_boton.isHidden()
                foto = None
                if llega and self.panel_trabajo.isVisible() and self.trabajo_qml is not None:
                    try:
                        # («Volver al inicio» ya la está fundiendo: con la foto salía otra vez, y con lo del Inicio encima)
                        if float(self.trabajo_qml.raiz.property("opacity")) > 0.6:
                            foto = self._foto_pagina()
                    except Exception:
                        foto = None
                self.panel_trabajo.hide()
                if _mejora(2935) and self.boton.estado in ("hecho", "error"):
                    self.boton._vuelta.stop()          # (24-dic) ya lo celebró la página del final: aquí vuelve quieto
                    self.boton.poner_estado("reposo")
                self._pagina_trabajo(False)            # (1-dic) vuelven el astrolabio y el titulo
                for a in self.adornos:
                    a.show()
                self.titulo.tam = 100
                self.titulo.setText(self.titulo.text())
                self.sub.setVisible(bool(self.sub.text()))
                if videos:
                    self.chip_videos.show()
                    self._chips_editable()               # (25-dic) y, armado sin DaVinci, «Editar en…»
                if llega and self.barra_qml is not None:
                    self.barra_qml.entrar(120)         # (24-dic) a 0 ANTES de enseñarla: salía un cuadro entera
                self.dock.show()
                import animacion
                if not llega or self.barra_qml is None:
                    animacion.aparecer(self.dock, 450)
                self._ver_formato(self.seg_formato.actual())
                self._sub_material()
                self._acomodar()
                if llega:
                    self._llega_inicio()
                    self.fundido.irse(foto, 110, dy=piezas.px(26), al_empezar=self.llegada.empezar)

        def _tam_inicial(self):
            """(1.9.12, la persona: «no es adaptable a diferentes pantallas»; MEDIDO: nacia de 1240 x 860 fijos y en una
            pantalla de 720 de alto util (1080p al 150 %, laptop de 1366 x 768) quedaba cortada por abajo) El tamaño
            sale de la pantalla donde va a abrir: 86 % de su alto util y la proporcion de la maqueta (1,44), sin pasar
            del 92 % del ancho; centrada. El minimo tampoco puede ser mayor que la pantalla.
            (8-dic, mejora 66) Si ya se abrió antes, vuelve al tamaño, sitio y monitor de la última vez (QSettings;
            Qt la mete dentro si ese monitor ya no está)."""
            from PySide6.QtGui import QGuiApplication
            if self._restaurar_sitio():
                return
            try:
                av = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            except Exception:
                av = None
            if av is None or av.width() < 200 or av.height() < 200:
                self.setMinimumSize(880, 580)
                self.resize(1240, 860)
                return
            self.setMinimumSize(min(880, av.width()), min(580, av.height()))
            baja = av.height() < 900                 # pantalla baja (laptop, 1080p al 150 %): casi todo su alto
            alto = max(self.minimumHeight(), int(av.height() * (0.94 if baja else 0.86)))
            ancho = max(self.minimumWidth(), min(int(alto * (1.58 if baja else 1.44)), int(av.width() * 0.92)))
            self.resize(ancho, alto)
            self.move(av.x() + (av.width() - ancho) // 2, av.y() + (av.height() - alto) // 2)

        def _restaurar_sitio(self):
            """(8-dic, mejora 66) Tamaño, posición y monitor guardados al cerrar. True si se pusieron y caben en
            alguna pantalla de las que hay ahora (con un monitor desconectado se abre como la primera vez)."""
            if os.environ.get("TRAILER_SITIO", "1") == "0" or os.environ.get("TRAILER_MEDIR_FLUIDEZ"):
                return False                       # (9-dic) una ventana de prueba no usa el sitio de la persona
            try:
                from PySide6.QtGui import QGuiApplication
                g = rutas.ajustes_ventana().value("geometria")
                if not g or not self.restoreGeometry(g):
                    return False
                r = self.frameGeometry()
                for p in QGuiApplication.screens():
                    av = p.availableGeometry()
                    if av.intersected(r).width() >= min(300, r.width()) and av.intersected(r).height() >= 200:
                        self.setMinimumSize(min(880, av.width()), min(580, av.height()))
                        return True
            except Exception:
                pass
            return False

        def _guardar_sitio(self):
            # (9-dic, VISTO: las capturas de prueba dejaron guardado SU tamaño y el programa de la persona abrió así)
            # una ventana de prueba (medir_fluidez, capturas) nunca guarda el sitio
            if os.environ.get("TRAILER_SITIO", "1") == "0" or os.environ.get("TRAILER_MEDIR_FLUIDEZ"):
                return
            try:
                rutas.ajustes_ventana().setValue("geometria", self.saveGeometry())
            except Exception:
                pass

        def showEvent(self, e):
            super().showEvent(e)
            h = self.windowHandle()
            if h is not None and not getattr(self, "_oye_pantalla", False):
                self._oye_pantalla = True
                h.screenChanged.connect(self._cambio_pantalla)

        def changeEvent(self, e):
            super().changeEvent(e)
            # (15-dic, mejora 1139) volvió a la ventana con un final que no se vio: se repite (ya restaurada y pintando)
            if (e.type() == QEvent.ActivationChange and getattr(self, "_final_sin_ver", False) and self.isActiveWindow()
                    and not self.isMinimized()):
                self._final_sin_ver = False
                QTimer.singleShot(350, self._repetir_final)

        def _repetir_final(self):
            if getattr(self, "_final_fijo", False) and self.trabajo is None and self.trabajo_qml is not None:
                self.trabajo_qml.repetir_final()

        def _cambio_pantalla(self, pantalla):
            """(1.9.12) La ventana paso a otro monitor (otro tamaño u otra escala de Windows): si no cabe en el nuevo
            se encoge y se mete dentro, y todo se vuelve a medir y a dibujar con la nitidez de esa pantalla (iconos y
            fotos guardados eran de la otra). En un rato: Windows aun esta moviendo la ventana."""
            QTimer.singleShot(250, self._ajustar_a_pantalla)

        def _ajustar_a_pantalla(self):
            try:
                av = self.screen().availableGeometry()
            except Exception:
                return
            self.setMinimumSize(min(880, av.width()), min(580, av.height()))
            if not (self.isMaximized() or self.isFullScreen() or self.isMinimized()):
                g = self.geometry()
                ancho, alto = min(g.width(), av.width()), min(g.height(), av.height())
                x = max(av.x(), min(g.x(), av.x() + av.width() - ancho))
                y = max(av.y(), min(g.y(), av.y() + av.height() - alto))
                if (x, y, ancho, alto) != (g.x(), g.y(), g.width(), g.height()):
                    self.setGeometry(x, y, ancho, alto)
            self._escala_forzar = True               # misma escala pero otra nitidez: se rehace igual
            self._escalar_luego()

        def _acomodar(self):
            """El tamano del astrolabio sigue al espacio libre (como en CineCaptions)."""
            if hasattr(self, "escena"):
                self.escena.setGeometry(self.cielo.rect())
            if hasattr(self, "hoja") and self.hoja.isVisible():
                self.hoja.setGeometry(self.cielo.rect())
            an = getattr(self, "_anim_astro", None)
            if an is not None:                       # (mejora 2201) la ventana cambio: el astrolabio va de golpe
                an.stop()
            self._ventana_acomodada = self.size()
            self.boton.poner_lado(self._lado_astro())     # (1.6.0) el astrolabio
            self._centrar_boton()
            if self._flotando and self.aviso.isVisible():     # (mejora 2831) el aviso que flota sigue centrado
                self._colocar_aviso()
            self._escalar_luego()
            self._ajustar_angosta()
            if hasattr(self, "gota_tabs"):           # (1.7.9) la gota, en su pestaña ya acomodada
                QTimer.singleShot(0, self.gota_tabs._recolocar)

        def _ajustar_angosta(self, _vuelta=0):
            """(1.9.12, MEDIDO en 880 x 580: Material pedia 941 de ancho y habia 836: la tarjeta de Dron y «Agregar
            carpeta» quedaban cortadas) Con la ventana angosta las pilas de fotos de Material se encogen lo justo para
            que quepa, y las tarjetas de Ajustes usan casi todo el ancho (ancha, vuelven a su 80 % centrado).
            (15-dic, mejora 1103, MEDIDO con «medir_fluidez ajustes» a 880 x 580: con Material escondida su ancho no se
            asienta y las pilas iban 0,94 → 1,0 → … sin parar: esto corría 10 veces por segundo en reposo y cada vuelta
            re-encajaba Ajustes) las vueltas de las pilas son como mucho 6 y no vuelven a encajar las páginas QML."""
            nuevo = _mejora(1103)
            for p in (getattr(self, "paginas_qml", None) or {}).values():
                if nuevo and _vuelta:
                    break
                if p.encaja:
                    QTimer.singleShot(0, p.encajar)     # (29-nov) a lo alto: barra_qml.PaginaQML.encajar
                else:
                    QTimer.singleShot(0, p._alto)       # (1.9.32) Tráilers llena el alto que se ve (altoZona)
            lay = getattr(self, "_aj_lay", None)
            if lay is not None:
                lado = 3 if self.width() < 1150 else 10
                if lay.stretch(0) != lado:
                    lay.setStretch(0, lado)
                    lay.setStretch(1, 100 - 2 * lado)
                    lay.setStretch(2, lado)
            pilas = list((getattr(self, "pilas", None) or {}).values())
            try:
                pag = self.paginas.widget(list(self.tabs).index("Material"))
            except (ValueError, AttributeError):
                return
            if not pilas or not isinstance(pag, QScrollArea) or pag.widget() is None:
                return
            # desde como estan ahora (sin volver a 1 para medir: lo que pide la pagina se entera un paso despues)
            entero = float(max(1, piezas.px(340) * len(pilas)))
            ahora = sum(p.width() for p in pilas)
            falta = pag.widget().minimumSizeHint().width() - pag.viewport().width()
            k = max(0.3, min(1.0, (ahora - falta - 6) / entero))
            if abs(k - pilas[0].k) > 0.004:
                for p in pilas:
                    p.encoger(k)
                if not nuevo or _vuelta < 6:                      # otra vuelta con la medida ya al dia
                    QTimer.singleShot(80, lambda: self._ajustar_angosta(_vuelta + 1))

        def _lado_astro(self):
            pag = self.paginas.widget(0)
            libre = self.hueco_boton.height() - 4
            return int(max(160, min(libre, pag.width() * 0.42)))

        def _astro_a_su_lado(self):
            """(15-dic, mejora 2201) El hueco del astrolabio cambio sin que cambie la ventana (la sala de espera al
            soltar o al quitar carpetas, el texto de abajo): el astrolabio va a su tamaño nuevo. Achicarse, de golpe
            (junto con el titulo, que tambien sube de golpe, y sin un cuadro cortado por el borde); crecer, suave
            (280 ms, ya hay sitio). Con «menos movimiento», siempre de golpe."""
            if not hasattr(self, "boton") or self.size() != getattr(self, "_ventana_acomodada", None):
                return                               # la ventana cambio: ya viene _acomodar (sin un tamaño de paso)
            nuevo, actual = self._lado_astro(), self.boton.height()
            an = getattr(self, "_anim_astro", None)
            if an is not None and an.state() == QVariantAnimation.Running:
                if int(an.endValue()) == nuevo:
                    return
                an.stop()
            if abs(nuevo - actual) < 2:
                self._centrar_boton()
                return
            if nuevo < actual or piezas.quieto() or not self.hueco_boton.isVisible():
                self.boton.poner_lado(nuevo)
                self._centrar_boton()
                return
            if an is None:
                an = QVariantAnimation(self, duration=280)
                an.setEasingCurve(QEasingCurve.OutCubic)
                an.valueChanged.connect(lambda val: (self.boton.poner_lado(int(round(float(val)))), self._centrar_boton()))
                self._anim_astro = an
            an.setStartValue(float(actual))
            an.setEndValue(float(nuevo))
            an.start()

        def _centrar_boton(self):
            h = self.hueco_boton
            self.boton.move(max(0, (h.width() - self.boton.width()) // 2), max(0, (h.height() - self.boton.height()) // 2))

        def _pagina(self, i):
            en_inicio = i == 0
            self._en_pag_inicio = en_inicio
            # (1.9.29) el mosaico de fotos de bodas y XV, solo en el Inicio; (1.9.33) y NO mientras trabaja (la persona:
            # «se siente muy lagueado y trabado»: el mosaico se movia detras de la pantalla de trabajo)
            # (25-dic: ni al volver de Ajustes mientras arma, que lo encendia otra vez)
            self.cielo.mosaico(en_inicio and not getattr(self, "_trabajo_puesto", False))
            self.cielo.horizontal(i == 4)            # (1.9.34) Horizontal: su portada de fondo, hasta arriba
            if i == 4:
                # (6-dic, «Carrusel de pantallas») el teclado, a la página: las flechas pasan de pantalla sin tener que
                # hacer clic antes (el foco se quedaba en la pestaña). La portada de fondo ya no se manda («mirando»)
                QTimer.singleShot(0, lambda: self.paginas.currentIndex() == 4 and 4 in (getattr(self, "paginas_qml", None) or {})
                                  and not self._isla_puesta() and self.paginas_qml[4].widget.setFocus())
            # (1.6.0, la maqueta) la escena de particulas ya no se ve: el astrolabio es la imagen de Higgsfield
            self.escena.setVisible(False)
            self.escena.activar(False)
            self.cielo.pausar(False)
            if en_inicio:
                self._acomodar()

        def _escalar_luego(self):
            """(1.6.0) Al cambiar de tamaño, todo sigue a la maqueta: medidas y letras por ancho / 2048 (en un rato,
            cuando se suelta el borde: re-aplicar el estilo a toda la ventana cuesta)."""
            if not hasattr(self, "t_escala"):
                self.t_escala = QTimer(self, singleShot=True, interval=350)
                self.t_escala.timeout.connect(self._escalar)
            self.t_escala.start()

        def _escalar(self):
            # (1.9.12) hasta 1,3: en 2560 x 1440 y 4K la ventana grande dejaba todo del tamaño de la maqueta (2048)
            # en medio de mucho vacio
            # y desde 0,42 (antes 0,5): en la ventana mas chica (880 de ancho = 0,43) el piso de 0,5 dejaba todo mas
            # grande que su sitio: Material se cortaba a la derecha y en Ajustes se montaban textos e interruptores
            s = max(0.42, min(1.3, min(self.width() / 2048.0, self.height() / 1300.0)))
            forzar, self._escala_forzar = getattr(self, "_escala_forzar", False), False
            if abs(s - piezas.ESCALA) < 0.015 and not forzar:
                return False
            _tiempo("re-escala %.3f -> %.3f" % (piezas.ESCALA, s))     # (mejora 1017) cuántas al abrir (TRAILER_TIEMPOS)
            # (1.8.9) sin pintar mientras se re-aplica el estilo: cada pieza repulida pedia su repintado (y se veia la
            # ventana a medio cambiar); al final se pinta una sola vez
            self.setUpdatesEnabled(False)
            try:
                # (1.9.0, medido: 120 de los 170 ms al maximizar) la hoja va en la VENTANA, no en la app:
                # QApplication.setStyleSheet re-pule cada widget una vez por cada antepasado (Qt recorre todos los
                # estilados y, de cada uno, otra vez sus hijos); en la ventana, cada widget dos veces (24 ms). Las
                # reglas de la ventana pisan a las de la app (cascada de Qt), asi que se ve igual.
                self.setStyleSheet(estilo_completo(s))
            except Exception:
                self.setUpdatesEnabled(True)
                raise
            # (29-nov, MEDIDO: 50-95 ms de un tirón al soltar el borde o maximizar) en DOS pasos, con la ventana sin
            # pintar entre uno y otro: aquí la hoja (lo más caro); en la vuelta siguiente, las piezas propias y las QML
            QTimer.singleShot(0, self._escalar_2)
            return True

        def _escalar_2(self):
            try:
                for w in self.findChildren(QWidget):
                    if hasattr(w, "reescalar"):
                        w.reescalar()
                if getattr(self, "tira_espera", None) is not None:
                    self._hueco_tira.setFixedHeight(piezas.px(146 + 18))
                for q in [getattr(self, "barra_qml", None), getattr(self, "trabajo_qml", None), getattr(self, "tira_espera", None)] + \
                        list((getattr(self, "paginas_qml", None) or {}).values()):
                    if q is not None:                # (1.7) las piezas en QML no son widgets propios
                        q.reescalar()
                self.b_logo.setIconSize(QSize(piezas.px(72), piezas.px(72)))
                self._estado(self.b_log.text(), self.b_log.property("tipo") or "ok")
                self.b_log.setIconSize(QSize(piezas.px(24), piezas.px(24)))
                self._sin_recorte()
                self._brillos()                      # los radios del estilo cambiaron con la escala
                self._acomodar()
            finally:
                self.setUpdatesEnabled(True)
            # (1.9.12, visto en la captura de 1366 x 728: el astrolabio quedaba chico con un hueco debajo) el sitio
            # libre se media aqui dentro, con la pagina aun acomodada para la escala de antes: otra vez ya asentada
            QTimer.singleShot(0, self._acomodar)
            QTimer.singleShot(150, self._acomodar)
            QTimer.singleShot(900, self._preparar_fotos)    # (1.9.0) lo que quedo pendiente, en reposo

        def _hoja(self):
            """La hoja de estilo de ahora: la de la ventana si ya se re-escalo (1.9.0), si no la de la app."""
            return self.styleSheet() or QApplication.instance().styleSheet()

        def _sin_recorte(self):
            """(1.6.1) Pestañas y pastillas con sitio para su texto en negrita (piezas.sin_recorte)."""
            piezas.sin_recorte(list(self.tabs.values()))
            if hasattr(self, "gota_tabs"):
                self._igualar_tabs()                 # (1.7.9) y las 4 del mismo ancho
            for p in self.findChildren(piezas.Pastillas):
                piezas.sin_recorte(p.botones)

        def resizeEvent(self, e):
            super().resizeEvent(e)
            self._poner_tiras()
            if hasattr(self, "boton"):
                self._ancho_registro()
                # (3-dic, la persona: «cuando se ajusta a la pantalla hace un trabón y luego se ajusta, se ve fatal»)
                # un salto de tamaño (maximizar, restaurar, encajar con Win+flecha) se pintaba con la escala de antes
                # y 350 ms después todo cambiaba de golpe: ahora la escala nueva va ANTES de pintar (sin pintar en medio);
                # al arrastrar el borde sigue esperando a que se suelte
                viejo, nuevo = e.oldSize(), e.size()
                if viejo.isValid() and viejo.width() > 0 and viejo.height() > 0 and (
                        abs(nuevo.width() - viejo.width()) > 0.12 * viejo.width() or
                        abs(nuevo.height() - viejo.height()) > 0.12 * viejo.height()):
                    if hasattr(self, "t_escala"):
                        self.t_escala.stop()
                    if self.updatesEnabled():
                        self.setUpdatesEnabled(False)
                        QTimer.singleShot(0, self._escalar_salto)
                QTimer.singleShot(0, self._acomodar)

        def _escalar_salto(self):
            """(3-dic) La escala nueva tras un salto de tamaño; si no cambió, solo se vuelve a pintar."""
            if not self._escalar():
                self.setUpdatesEnabled(True)

        def _ancho_registro(self, *_):
            """El panel del registro se angosta para no cortar la pagina (ventana chica, pestaña Material). Si ni asi
            cabe, esa pagina se desplaza de lado en vez de quedar cortada."""
            pag = self.paginas.currentWidget()
            scroll = isinstance(pag, QScrollArea)
            libre = 400
            if self.b_log.isChecked():
                # (18-nov) el Inicio pedia 470 fijos y su panel (fotos/videos/dron, 1-30 min, «Listo a las») quedaba
                # cortado: ahora pide lo que de verdad necesita
                pide = pag.widget().minimumSizeHint().width() if scroll else max(470, pag.sizeHint().width())
                libre = self._medio.geometry().width() - pide - max(0, self._medio.spacing())
                self.registro.setFixedWidth(max(260, min(400, libre)))
                # en el Inicio no hay desplazamiento: si el panel no cabe junto al registro, el registro se aparta
                # (el error ya sale en la barra de arriba) y vuelve en las otras pestañas o con la ventana mas ancha
                self.registro.setVisible(False)        # (1.9.45) el panel del registro ya no sale nunca
            if scroll:
                pag.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded if libre < 260 else Qt.ScrollBarAlwaysOff)

        def _fin(self, res):
            self._reinicio_auto = False                  # (7-dic) terminó: un fallo después ya no es «reinicio»
            self.resultado = res or {}
            videos = self.resultado.get("videos") or []
            ok = [v for v in videos if v[1]]
            for k, _ in PASOS_GO:                      # lo que no corrio (sin render) queda saltado
                e = self.pasos_go.get(k)
                if e in ("pendiente", "activo"):
                    sin_render = not self._con_render and k in ("sfx", "resolve")
                    self._marcar(k, "saltado" if (sin_render and e == "pendiente") else "hecho")
            self.boton.poner_progreso(1.0)
            self.escena.progreso(1.0)
            bien = not videos or len(ok) == len(videos)
            for c, _ in PASOS_VISTA:                   # (1.6.0) la fila de pasos y cada version, al final
                if self.pasos.estado.get(c) in ("pendiente", "activo") and (videos or c in ("analizar", "ia", "armar")):
                    self.pasos.poner(c, "hecho")
                elif self.pasos.estado.get(c) == "activo":         # sin videos (solo armar): no quedo a medias
                    self.pasos.poner(c, "pendiente")
            hechos = {motor.rutas.etiqueta_de(n) for n, si, _ in videos if si}
            for etq, f in self.versiones.filas.items():
                if videos:
                    f.poner("listo", "Listo", 1.0) if etq in hechos else f.poner("error", "No salió")
                elif f.estado in ("armada", "armando", "cola"):
                    f.poner("listo", "Armada en DaVinci", 1.0)
            if hasattr(self.versiones, "poner_ruta"):    # (2-dic) doble clic en cada tarjeta: su video
                for n, si, ruta in videos:
                    if si and ruta:
                        self.versiones.poner_ruta(motor.rutas.etiqueta_de(n), ruta)
            # (2-dic, la persona: «doble clic para ver el render que terminó desde la interfaz») con videos, la pantalla
            # final se QUEDA hasta «Volver al inicio» (antes se iba sola a los 7 s); sin la franja ni el boton de arriba,
            # que la empujaban hacia abajo de golpe (y otra vez hacia arriba al irse la franja)
            self._final_fijo = bool(videos) and self.trabajo_qml is not None
            self.versiones.b_cancelar.setEnabled(False)
            import progreso
            # (23-nov) cada paso con lo que tardo; el reloj, parado; y, si todo salio, se aprende de lo que tardo
            self._cerrar_avance("", bien=bien)
            self.versiones.poner_eta("Terminado a las <b>%s</b>  ·  <span style='color:%s;'>tardó %s</span>" % (
                time.strftime("%H:%M"), TENUE, progreso.duracion(time.time() - getattr(self, "_t_trabajo", time.time()))))
            self._estado("Todo listo" if bien else "Revisa los videos", "ok" if bien else "warn")
            if not bien:                               # (7-dic) el aviso dice lo de ESTE armado (no un fallo de antes)
                self._ultimo_fallo = "Salieron %d de %d videos." % (len(ok), len(videos))
            else:                                      # (22-dic, VISTO por la API: «lo último falló» tras un armado que
                self._ultimo_fallo = None              # terminó bien: quedaba el fallo de uno de antes)
            self._aviso_sonoro("ok" if bien else "error")       # (2-dic) «pling… proyecto terminado» o el error
            if self.trabajo_qml is not None:           # (1-dic) el escenario termina con su palomita
                self.trabajo_qml.poner_progreso(1.0)
                self.trabajo_qml.poner_final("ok" if bien else "aviso",
                                             "" if bien else "%d de %d videos salieron" % (len(ok), len(videos)))
                # (15-dic, mejora 1139) terminó sin que nadie lo viera (minimizada o en otro programa): al volver a la
                # ventana, el final se repite una vez (changeEvent → _repetir_final)
                self._final_sin_ver = _mejora(1139) and (self.isMinimized() or not self.isActiveWindow())

            def cerrar():
                self.escena.terminar(bien, "ok" if bien else "aviso")
                self.boton.poner_estado("hecho", centro="", tono="ok" if bien else "aviso")
            cerrar()                                   # (1.6.0) sin la explosion de la escena (ya no se ve)
            import i18n
            self.titulo.setText(i18n.traducir("¡Listo!"))
            if videos:
                self._sub("%d de %d videos en «%s»" % (len(ok), len(videos), os.path.basename(
                    rutas.carpeta_terminado(self.resultado.get("evento", "")))),
                          "ok" if len(ok) == len(videos) else "error")
                self._avisar("Terminado: %d videos con audio a -14 LUFS%s." % (
                    len(ok), " (con lo que editaste en DaVinci)" if self.resultado.get("editado") else ""))
                pts = self.__dict__.pop("_puntajes", None) or {}
                if pts:                                  # (8-dic, mejora 75) el resumen: lo que se ve de cada video
                    bajo = min(pts, key=pts.get)
                    self._avisar("Calidad de imagen: %d de 100%s." % (
                        round(sum(pts.values()) / float(len(pts))),
                        ". Revisa «%s» (%d)" % (bajo, pts[bajo]) if pts[bajo] < 85 else ""),
                        "ok" if pts[bajo] >= 85 else "warn")
                if not getattr(self, "_final_fijo", False):
                    self.chip_videos.show()
                self._abrir_videos()
                # (19-nov) sin IntelliSearch al final: DaVinci queda en el proyecto del video y el indexado lo sacaba
                # de ahi a EVENTOS CINEMA a los 4 s (las caras ya las reconoce la IA propia al analizar)
            else:
                self._sub("Armado en DaVinci · %s" % self.resultado.get("evento", ""), "ok")
                self._avisar("Timelines armadas en DaVinci (sin render).")
            for a in (self.resultado.get("avisos") or [])[:3]:        # lo que el formato vertical no pudo armar
                self._avisar(a, "warn")
            self._editar_al_final()                  # (25-dic) armado sin DaVinci: «Editar en…», y sus archivos, haciéndose solos
            if ok:
                self._preparar_editor()
            if not self.resultado.get("editado") and videos and not self._isla_puesta() and not editores.propio():
                # (25-dic) mandaba pulsar «Editar en DaVinci», que ya no se ve: es «Plantillas», en la barra del Inicio (en Isla,
                # cada video del final lleva su «Editar» a la vista)
                self._avisar("¿Retocar un video? Pulsa «Plantillas».")
            self._chips_editable()                   # (19-nov) solo si el evento quedo terminado (con sus videos)
            if bien:
                self._seguir_cola()                  # (7-dic) el siguiente evento de la cola, si hay
                self._apagar_si_toca()               # (21-dic, mejora 2509) y si no queda nada, apagar si se pidió

        def _poner_apagar(self, si):
            """(21-dic, mejora 2509; la persona apagaba la PC a mano con shutdown y una vez cortó un render) Menú del
            logo > «Apagar la PC al terminar»: vale para ESTE armado (no se guarda: al abrir otra vez está apagado).
            Solo apaga si el armado termina bien y la cola de eventos queda vacía; avisa APAGAR_AVISO_S antes con
            «No apagar» y Windows aún da su minuto (shutdown /t 60; «No apagar» lo cancela con shutdown /a)."""
            if si and rutas.ES_MAC and not getattr(self, "_mac_apaga", False):
                self._pedir_apagar_mac()             # (25-dic) macOS pregunta al ELEGIRLO, con la persona delante
                return
            self._apagar_al_final = bool(si)
            registro.info("Apagar la PC al terminar: %s." % ("pedido" if si else "quitado"))
            self._avisar("La PC se apagará al terminar (si sale bien y no hay más eventos en la cola)." if si else
                         "La PC ya no se apaga al terminar.")

        def _pedir_apagar_mac(self):
            """(25-dic) macOS solo deja apagar la Mac si la persona lo permite: se pregunta ahora, con nuestro aviso antes, y no al abrir
            el programa (salía encima de la ventana, sin saber para qué)."""
            import permisos

            def queda(puede):
                if puede:
                    self._mac_apaga = True
                    self._poner_apagar(True)
                else:
                    registro.info("Apagar la Mac al terminar: macOS no dio el permiso.")
                    self._avisar("Sin ese permiso no puedo apagar la Mac.", "warn")

            def visto(puede, _error):
                if puede:
                    queda(True)
                elif self._popup("Pulsa «Permitir» y la apago al terminar.", ("Continuar", "Ahora no"), "info",
                                 "macOS te va a preguntar", icono="candado", mas="") == 0:
                    qt_kit.correr_en_hilo(self, permisos.pedir_para_apagar, lambda r, e: queda(bool(r) and e is None))
            qt_kit.correr_en_hilo(self, permisos.para_apagar, visto)

        def _apagar_si_toca(self):
            if not getattr(self, "_apagar_al_final", False):
                return
            try:
                if motor.leer_cola():
                    return                               # la cola sigue: se apaga tras el último
            except Exception:
                pass
            self._apagar_al_final = False
            self._apagado_cancelado = False
            registro.info("Apagar la PC al terminar: en %d s." % APAGAR_AVISO_S)
            self._avisar("Todo listo: la PC se apaga en %d s." % APAGAR_AVISO_S, "warn", ("No apagar", self._no_apagar))
            self._aviso_celular("ok", "Terminado: la PC se apaga en %d s." % APAGAR_AVISO_S)
            QTimer.singleShot(APAGAR_AVISO_S * 1000, self._apagar_ya)

        def _no_apagar(self):
            self._apagado_cancelado = True
            self._apagar_al_final = False
            if getattr(self, "_apagando", False):        # Windows ya cuenta su minuto: se cancela
                self._apagando = False
                qt_kit.correr_en_hilo(self, lambda: orden_apagar(False), lambda _r, _e: None, baja=True)
            registro.info("Apagar la PC al terminar: cancelado.")
            self._avisar("La PC no se apaga.")

        def _apagar_ya(self):
            if getattr(self, "_apagado_cancelado", False):
                return
            if self.trabajo is not None or self.copia is not None or self.flujo is not None:
                registro.info("Apagar la PC al terminar: no, hay otro trabajo en marcha.")
                self._avisar("La PC no se apaga: empezó otro trabajo.", "warn")
                return
            self._apagando = True

            def listo(_r, error):
                if error is not None:
                    self._apagando = False
                    self._avisar("No se pudo apagar la PC: %s" % error, "warn")
            registro.info("Apagar la PC al terminar: apagando.")
            qt_kit.correr_en_hilo(self, lambda: orden_apagar(True), listo, baja=True)
            self._avisar("Apagando la PC en 1 minuto…", "warn", ("No apagar", self._no_apagar))

        def _fallo(self, texto):
            if getattr(self, "_reinicio_auto", False):     # (2-dic) lo cortó _revisar_senal: sigue solo, sin error
                self._reinicio_auto = False
                registro.info("Reinicio del armado: sigue en 4 s donde se quedó.")
                QTimer.singleShot(4000, self._continuar_auto)
                return
            self._cerrar_avance("Cancelado" if texto == CANCELADO else "Se detuvo: %s" % texto)
            self._soltar_davinci()
            try:                                         # (8-dic, mejora 51) rojo en la barra de tareas (no al cancelar)
                import barra_tareas
                if texto == CANCELADO:
                    barra_tareas.quitar(self)
                else:
                    self._barra_error = True
                    barra_tareas.poner(self, max(self._prog, 0.05), barra_tareas.ERROR)
            except Exception:
                pass
            activa = next((k for k, e in self.pasos_go.items() if e == "activo"), None)
            if activa:
                self.escena.paso(activa, "error")
            if self.trabajo_qml is not None:           # (1-dic) el escenario termina con la cruz; (5-dic) ANTES de
                # poner el paso en rojo: sin paso activo la escena volvía al muro por debajo del aviso
                self.trabajo_qml.poner_final("error", "Cancelado: lo ya armado sigue en DaVinci" if texto == CANCELADO
                                             else "Se detuvo: %s" % str(texto)[:90])
            vista = self.pasos.activo()
            if vista:
                self.pasos.poner(vista, "error")
            for f in self.versiones.filas.values():
                if f.estado in ("armando", "render"):
                    f.poner("error", "Cancelado" if texto == CANCELADO else "Se detuvo")
            self.versiones.b_cancelar.setEnabled(False)
            self._ultimo_fallo = texto
            self.titulo.setText(TITULO_INICIO)
            if texto == CANCELADO:                     # (1.6.0) lo pidio la persona: no es un error
                self.escena.terminar(False, "aviso")
                self.boton.poner_estado("error", centro="Cancelado")
                self._sub("Cancelado")
                self._estado("Cancelado", "warn")
                if self.trabajo_qml is None:           # (24-dic) la página ya lo dice, en grande
                    self._avisar("Trabajo cancelado. Lo que ya quedó armado sigue en DaVinci.", "warn")
                return
            self.escena.terminar(False, "ok")
            self.boton.poner_estado("error", centro="Error")
            self._sub("No se pudo terminar: %s" % texto, "error")
            self._estado("Error", "error", texto)
            if self.trabajo_qml is None:               # (24-dic) la página ya lo dice, en grande, y el popup lleva «Ver el registro»
                self._avisar("Error: %s" % texto, "error", ("Ver el detalle", self._ver_registro))
            self.b_log.setChecked(True)
            self._error_nuevo()                       # (23-nov) el punto rojo, ya (no a los 3 s)
            self._aviso_sonoro("error")                # (2-dic) «dun dun… por favor, revisa un error», cada 5 min

        def _aviso_sonoro(self, tipo):
            """(2-dic, la persona: «un sonido de error… al máximo… si no se escucha, cada 5 minutos… una voz: por favor,
            revisar un error; y al terminar: proyecto terminado») Suena ya (avisos_sonoros, en su hilo, con el volumen
            del equipo sin silencio y al 30 %). Un error se repite cada 5 min hasta que la persona lo atiende: el
            aviso «Entendido» de la ventana, o un trabajo nuevo."""
            # (2-dic, la persona: «sigue mejorando las notificaciones y avisos y pop-ups de errores… cada 2 minutos
            # hasta que yo vuelva») además del sonido: la notificación de Windows (se ve aunque la ventana esté
            # tapada; tocarla trae la ventana) y el botón de la barra de tareas parpadeando hasta que vuelva
            import avisos_sonoros
            self._callar_avisos()
            avisos_sonoros.sonar(tipo)
            texto = getattr(self, "_ultimo_fallo", "") or "Algunos videos no salieron."
            if tipo != "error":
                hechos = [v for v in ((self.resultado or {}).get("videos") or []) if v[1]]
                n = len(hechos)
                titulo_n, texto_n = "Proyecto terminado", "%s listo%s. Toca para verlo." % (
                    ("%d video%s" % (n, "" if n == 1 else "s")) if n else "Armado en DaVinci", "s" if n != 1 else "")
                video = next((v[2] for v in hechos if len(v) > 2 and v[2] and os.path.isfile(v[2])), None)
                # (22-dic, MEDIDO con medir_fluidez.py trabajo: Windows tarda ~150 ms en poner la notificación y paraba
                # la ventana en plena animación del final) la de «terminado» espera a que el final ya esté quieto; el
                # sonido y la voz salen al momento, como siempre. La de un error no espera
                t_fin = time.monotonic()

                def avisar(imagen=None):
                    # minimizada no hay animación que cuidar: avisa ya
                    falta = 0 if self.isMinimized() or not self.isVisible() else AVISO_TRAS_FINAL_S - (time.monotonic() - t_fin)
                    QTimer.singleShot(max(0, int(falta * 1000)),
                                      lambda: self._notificar_sistema(titulo_n, texto_n, imagen=imagen))
                if video:
                    # (8-dic, mejora 58) con la portada del video (el cuadro más nítido y con luz, ~2 s en su hilo)
                    def portada_aviso():
                        import portada
                        return portada.hacer(video, destino=os.path.join(rutas.DATOS, "portada_aviso.jpg"), ancho=360)
                    qt_kit.correr_en_hilo(self, portada_aviso, lambda r, e: avisar(r if e is None else None), baja=True)
                else:
                    avisar()
                self._aviso_celular("ok")
                return
            self._notificar_sistema("Hubo un error", "%s · Toca para revisarlo." % str(texto)[:180], error=True)
            self._aviso_celular("error", texto)
            t = QTimer(self)
            t.setInterval(avisos_sonoros.REPETIR_ERROR_S * 1000)

            def otra_vez():                        # cada 2 min: sonido, notificación y parpadeo, hasta que vuelva
                avisos_sonoros.sonar("error")
                self._notificar_sistema("Sigue esperando: hubo un error", "%s · Toca para revisarlo." % str(texto)[:160],
                                        error=True)
            t.timeout.connect(otra_vez)
            t.start()
            self._repetir_error = t

            def preguntar():
                if getattr(self, "_repetir_error", None) is not t:
                    return                         # ya lo atendio (o empezo otro trabajo)
                try:
                    pend = motor.leer_pendiente()
                except Exception:
                    pend = None
                botones = (("Continuar",) if pend and pend.get("op") else ()) + ("Ver el registro", "Entendido")
                r = self._popup(str(texto), botones, "error", "Hubo un error", escena={"es": "corte", "mal": True, "sigue": len(botones) > 2})
                self._callar_avisos()
                elegido = botones[r] if 0 <= r < len(botones) else "Entendido"
                if elegido == "Continuar" and pend and self.trabajo is None:
                    op = dict(pend.get("op") or {}, continuar=True)
                    self._arrancar(op, bool(op.get("render", True)),
                                   "Continuando el armado de %s…" % (pend.get("evento") or "tu evento"))
                elif elegido == "Ver el registro":
                    try:
                        self._ver_registro()
                    except Exception:
                        self.b_log.setChecked(True)
            QTimer.singleShot(400, preguntar)

        def _notificar_sistema(self, titulo, texto, error=False, imagen=None):
            """(2-dic) La notificación de Windows (o Mac) con el icono del programa, y el botón de la barra de tareas
            parpadeando hasta que la persona traiga la ventana. Tocar la notificación trae la ventana."""
            try:
                from PySide6.QtWidgets import QSystemTrayIcon
                if getattr(self, "_bandeja", None) is None and QSystemTrayIcon.isSystemTrayAvailable():
                    self._bandeja = QSystemTrayIcon(self.windowIcon(), self)
                    self._bandeja.setToolTip(TITULO_APP)
                    self._bandeja.messageClicked.connect(self._traer_al_frente)
                    self._bandeja.activated.connect(lambda *_: self._traer_al_frente())
                b = getattr(self, "_bandeja", None)
                if b is not None:
                    b.show()
                    if imagen and os.path.isfile(imagen):        # (8-dic, mejora 58) con la portada del video
                        from PySide6.QtGui import QIcon, QPixmap
                        b.showMessage(titulo, texto, QIcon(QPixmap(imagen)), 20000)
                    else:
                        b.showMessage(titulo, texto, QSystemTrayIcon.MessageIcon.Critical if error
                                      else QSystemTrayIcon.MessageIcon.Information, 20000)
            except Exception:
                pass
            try:
                from PySide6.QtWidgets import QApplication
                QApplication.alert(self, 0)            # parpadea hasta que la ventana se active
            except Exception:
                pass

        def _traer_al_frente(self):
            try:
                if self.isMinimized():
                    self.showNormal()
                self.raise_()
                self.activateWindow()
            except Exception:
                pass

        def _callar_avisos(self):
            t = getattr(self, "_repetir_error", None)
            self._repetir_error = None
            if t is not None:
                t.stop()
                t.deleteLater()
            b = getattr(self, "_bandeja", None)
            if b is not None:
                b.hide()                           # la notificación ya se atendió: el icono de la bandeja se va

        def _liberar(self):
            self.trabajo = None
            self._demas_listo = False                    # (3200) al minuto, si la PC queda libre, las tomas de las demás plantillas
            QTimer.singleShot(60000, self._mirar_las_demas)
            self._escenas_terminar()
            self._fin_trabajo_t = time.time()
            if self.windowTitle() != TITULO_APP:         # (15-dic, mejora 1146) sin el % del armado
                self.setWindowTitle(TITULO_APP)
            try:                                         # (8-dic, mejora 51) si falló, el icono queda en rojo
                import barra_tareas
                if not getattr(self, "_barra_error", False):
                    barra_tareas.quitar(self)
            except Exception:
                pass
            if getattr(self, "_preanalisis_tras_trabajo", False):     # (4-dic) lo soltado durante el render
                self._preanalisis_tras_trabajo = False
                if self._en_espera and self.material.get("ok"):
                    QTimer.singleShot(1500, self._preanalizar)
            if getattr(self, "_reloj_eta", None) is not None:
                self._reloj_eta.stop()
            self._chips_editable()
            self._cargar_organizacion()
            for b in self._pastillas(True):
                b.setEnabled(True)
            rutas.PARAR.clear()
            # (5-dic, la persona: «falta el botón de empezar») si el armado falló o se canceló (el evento no quedó
            # terminado), vuelve la sala de espera con «Empezar» para intentarlo otra vez sin cerrar el programa
            try:
                est = motor.leer_estado()
                if not self._en_espera and self._carpetas and \
                        (est.get("terminado") or "") != est.get("evento", "-"):
                    self._en_espera = True
                    self._sub_material()
            except Exception as ex:
                registro.info("No volvió la sala de espera: %s" % ex)
            # (24-dic: con la sala a la vista o mirando otra carpeta, el título ya es de ellas)
            QTimer.singleShot(6000, lambda: self.titulo.setText(TITULO_INICIO) if self.trabajo is None and self.flujo is None
                              and self.copia is None and not self._titulo_sala else None)
            QTimer.singleShot(7000, self._quitar_reserva)      # vuelve el panel de abajo (si la escena no avisa antes)

        def _abrir_videos(self):
            # (2-dic) en un hilo: os.startfile en el hilo de la ventana la paraba mientras abria el Explorador
            carpeta = (self.resultado or {}).get("carpeta") or rutas.SALIDA
            qt_kit.correr_en_hilo(self, lambda: rutas.abrir(carpeta), lambda r, e: None, baja=True)

        # ---- (23-nov) el registro de errores: el icono junto a minimizar
        def _ver_registro(self):
            """Errores, avisos y todo el registro en un popup (vista_registro.VistaRegistro); lo de despues de la
            ultima vez que se miro sale como «Nuevo». Al abrirlo se apaga el punto rojo."""
            import vista_registro
            # (sin «visto» guardado: lo de esta vez que se abrio el programa es lo nuevo)
            visto = self.est.get("registro_visto", "") or self._registro_desde
            self._registro_visto()
            vista = vista_registro.VistaRegistro(self, 0, visto)
            piezas.preguntar(self, "Registro", "", ("Cerrar",), "info", 0, contenido=vista, compacto=True)
            self._registro_visto()                    # lo que llego con el popup abierto tambien se vio

        def _registro_visto(self):
            """Apaga el punto rojo y guarda la hora: lo de despues sera lo «Nuevo»."""
            self.b_registro.marcar(False)
            self.b_registro.setToolTip("Registro de errores")
            self._errores_vistos = registro.errores()
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est["registro_visto"] = self.est["registro_visto"] = time.strftime("%Y-%m-%d %H:%M:%S")
                motor.guardar_estado(est)

        def _revisar_registro(self):
            """Al abrir el programa: ¿hay un error en el registro de despues de la ultima vez que se miro? (en un hilo:
            lee el archivo)."""
            visto = self.est.get("registro_visto", "")

            def ultimo():
                return next((e for e in registro.errores_y_avisos() if e["tipo"] == "error"), None)

            def listo(e, error):
                if error is None and e is not None and "%s %s" % (e["fecha"], e["hora"]) > visto:
                    self.b_registro.marcar(True)
                    self.b_registro.setToolTip("Registro de errores: hay un error nuevo (%s)" % e["titulo"][:90])
            qt_kit.correr_en_hilo(self, ultimo, listo)

        def _error_nuevo(self):
            """Cada 3 s, sin tocar el disco: si el programa anoto un error desde la ultima vez, el punto rojo."""
            n = registro.errores()
            if n > self._errores_vistos and not self.b_registro.marcado():
                self.b_registro.marcar(True)
                self.b_registro.setToolTip("Registro de errores: hay un error nuevo")

        def _mirar_tarjeta(self):
            """(22-dic, mejora 2634; VISTO a las 09:37: Windows reinició la tarjeta al abrirse DaVinci a la vista) Qt pide la
            tarjeta otra vez en ese mismo instante: si aún no hay memoria, dibuja TODO con el procesador (4 núcleos enteros,
            la ventana a tirones) o deja de pintar, hasta cerrar el programa. Cada 3 s, sin tocar nada si todo va bien: la
            ventana se rehace en su sitio (unos 40 ms) y vuelve a la tarjeta."""
            t, ahora = _TARJETA, time.monotonic()
            if not t["perdida"] or ahora < max(t["perdida"] + 3.0, t["proximo"]):
                return
            if not t["mal"]:
                registro.info("La tarjeta de video se reinició y la ventana siguió con ella.")
                t.update(perdida=0.0, veces=0)
                return
            if not _mejora(2634) or not self.isVisible() or self.isMinimized():
                return
            if t["veces"] >= 10:
                registro.info("La tarjeta de video no vuelve: la ventana sigue dibujándose con el procesador (más lenta).")
                t.update(perdida=0.0, veces=0)
                return
            t["veces"] += 1
            t["mal"] = 0.0
            t0 = time.perf_counter()
            self._rehacer_ventana()
            if t["mal"]:
                t["proximo"] = ahora + min(60.0, 4.0 * 2 ** t["veces"])
            else:
                registro.info("La tarjeta de video se reinició y la ventana se quedó sin ella: rehecha en %.0f ms (intento "
                              "%d), otra vez con la tarjeta." % (1000 * (time.perf_counter() - t0), t["veces"]))
                t.update(perdida=0.0, veces=0)

        def _quitar_ancla(self):
            ancla, self._ancla_rhi = getattr(self, "_ancla_rhi", None), None
            if ancla is not None:
                ancla.setParent(None)
                ancla.deleteLater()

        def _rehacer_ventana(self):
            """(mejora 2634) La ventana de Windows de nuevo, con lo que tiene: mismo sitio, medida y orden entre las demás, y
            sin quitarle el foco al programa que la persona usa. Qt pide la tarjeta al crearla."""
            import ctypes
            u = ctypes.windll.user32
            hw = ctypes.c_void_p
            for f, args in ((u.GetWindow, [hw, ctypes.c_uint]), (u.GetForegroundWindow, []),
                            (u.SetForegroundWindow, [hw]), (u.SetFocus, [hw]), (u.GetWindowLongW, [hw, ctypes.c_int]),
                            (u.ShowWindow, [hw, ctypes.c_int]), (u.GetWindowPlacement, [hw, hw]),
                            (u.SetWindowPlacement, [hw, hw]),
                            (u.SetWindowPos, [hw, hw] + [ctypes.c_int] * 4 + [ctypes.c_uint])):
                f.argtypes = args
            u.GetWindow.restype = u.GetForegroundWindow.restype = hw
            delante, maxi, foco = self.isActiveWindow(), self.isMaximized(), u.GetForegroundWindow()
            encima = None if delante else u.GetWindow(int(self.winId()), 3)            # GW_HWNDPREV: la que la tapa
            sitio = (ctypes.c_uint * 11)(44)                                          # WINDOWPLACEMENT
            u.GetWindowPlacement(int(self.winId()), sitio)
            self.setAttribute(Qt.WA_ShowWithoutActivating, not delante)
            self._oye_pantalla = False                                                # la ventana nueva se oye otra vez
            self._quitar_ancla()
            # lo que se dibuja con la tarjeta (las piezas QML) suelta lo suyo antes, como lo avisa Qt al cambiar de ventana
            piezas_gpu = [h for h in self.findChildren(QWidget) if h.inherits("QQuickWidget")]
            for h in piezas_gpu:
                QApplication.sendEvent(h, QEvent(QEvent.Type.WindowAboutToChangeInternal))
            self.hide()
            self.destroy()
            self.create()
            for h in piezas_gpu:
                QApplication.sendEvent(h, QEvent(QEvent.Type.WindowChangeInternal))
            self.show()
            nueva = int(self.winId())
            if maxi:                                                                  # maximizada, y con su medida de antes
                u.ShowWindow(nueva, 3)
                sitio[1], sitio[2] = 0, 8                                             # SW_SHOWNA
                u.SetWindowPlacement(nueva, sitio)
            if encima:
                if u.GetWindowLongW(encima, -20) & 0x8:                               # siempre encima: detrás de todas esas
                    encima = -2                                                       # HWND_NOTOPMOST
                u.SetWindowPos(nueva, encima, 0, 0, 0, 0, 0x1 | 0x2 | 0x10)           # sin mover, medir ni activar
            if not delante:                                                           # el foco, donde lo tenía la persona
                if foco and u.GetForegroundWindow() != foco:
                    u.SetForegroundWindow(foco)
                u.SetFocus(None)                                                      # (y que Qt no se crea la activa)
            self.setAttribute(Qt.WA_ShowWithoutActivating, False)

        def _clasificacion(self):
            if os.path.exists(rutas.CLASIFICACION):
                rutas.abrir(rutas.CLASIFICACION)
            else:
                self._popup("Se crea sola la primera vez que armas un evento.", titulo="Todavía no hay clasificación")

        # ============================================================== ventana sin marco
        BORDE = 7                                    # grueso de las tiras para estirar (BordeVentana)

        def _ver_canciones(self, n):
            """Un estilo de Música (doble clic en Ajustes o su ▶ en Tráilers): sus canciones para oírlas, cambiarlas,
            quitarlas o agregar de «Tu música» o de la PC (1.8.9, vistas_ajustes.CancionesEstilo)."""
            import vistas_ajustes
            import importlib.util
            estilos = self.estilos_musica
            try:
                spec = importlib.util.spec_from_file_location("musica_propia", rutas.codigo("musica_propia.py"))
                mp = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mp)
            except Exception as ex:
                self._popup("No pude leer la música: %s" % ex)
                return
            if n == 0:                                   # Auto: el que le toca al tipo de evento
                quiero = mp.POR_TIPO.get(self.c_tipo.currentData() or "xv", "")
                carpeta = next((e for e in estilos if quiero and quiero in e.upper()), estilos[0] if estilos else None)
                titulo = "Auto: %s" % (carpeta or "").lstrip("0123456789 ").capitalize()
            elif n - 1 < len(estilos):
                carpeta = estilos[n - 1]
                titulo = "Música: %s" % carpeta.lstrip("0123456789 ").capitalize()
            else:
                self._popup("Usa sus propias canciones. Revisa que puedas publicarlas.", titulo="Plantilla", icono="nota")
                return
            if not carpeta:
                return
            lista = vistas_ajustes.CancionesEstilo(carpeta, mp, self)
            try:
                piezas.preguntar(self, titulo, "", ("Listo",), "info", 0, contenido=lista)
            finally:
                vistas_ajustes.callar()

        def _mas_intros(self, clave=None):
            """(9-dic, la persona: «en la página de Horizontal abajo deja un icono de ver más y metes estas intros, y
            la que seleccione le aplicas la intro; esto aplica para todos los horizontales») «Ver más» de la fila
            INTRO: las 10 intros de composición (armado/intro_fotos.py) con su ejemplo en video; «Usar esta intro» la
            deja elegida (intro_tipo: el armado la hace con las 8 fotos del evento en cada video horizontal)."""
            import vistas_ajustes
            try:
                import intro_fotos
                # la de siempre va primera: se compara con las nuevas y se vuelve a ella desde aquí
                lista = [("zoom", "Zoom", "La de siempre: cada foto se aleja suave y los cortes se aceleran hasta "
                          "el video.") + intro_fotos.muestra("zoom")]
                lista += [(c, intro_fotos.ESTILOS[c]["nombre"], intro_fotos.ESTILOS[c]["texto"]) + intro_fotos.muestra(c)
                          for c in intro_fotos.ORDEN if c in self.intros]
            except Exception as ex:
                registro.info("Ver más intros: %s" % ex)
                lista = []
            if len(lista) < 2:
                self._avisar("Las intros nuevas no están en esta instalación.", "warn")
                return
            vista = vistas_ajustes.VistaMasIntros(lista, clave or self._intro_tipo(), en_uso=self._intro_tipo())
            try:
                r = piezas.preguntar(self, "Más intros de fotos",
                                     "",
                                     ("Usar esta intro", "Cerrar"), "info", 0, escape=1, contenido=vista)
            finally:
                vistas_ajustes.callar()
            if r == 0 and vista.clave in self.intros:
                self.seg_intro.botones[self.intros.index(vista.clave)].click()

        FINAL_IGUAL, FINAL_FIESTA = "intro", "fiesta"      # (mejora 2546) = armar_ref._final_composicion

        def _final_tipo(self):
            """(22-dic, mejora 2546) Con qué cierra el tráiler horizontal: «intro» (la composición de la intro), una de
            las composiciones de fotos o «fiesta» (sin fotos: la última toma de la fiesta, como antes)."""
            c = str(self.est.get("final_tipo") or self.FINAL_IGUAL).lower()
            return c if c == self.FINAL_FIESTA or c in self.intros[getattr(self, "intros_base", 99):] else self.FINAL_IGUAL

        def _final_nombre(self):
            """Lo que dice la pastilla «Final» de la página Horizontal; vacío (no se ve) si no hay composiciones."""
            try:
                import intro_fotos
                import mejoras
                if not mejoras.activa(2543) or not mejoras.activa(2546):
                    return ""
                c = self._final_tipo()
                return {self.FINAL_IGUAL: "Como la intro", self.FINAL_FIESTA: "Sin fotos"}.get(c) or \
                    intro_fotos.ESTILOS[c]["nombre"]
            except Exception:
                return ""

        def _mas_finales(self):
            """(22-dic, mejora 2546; la persona: «mejora el final», «un final con fotos y el nombre… o que diga Mis XV»,
            «dame propuestas») «Ver más» del Final: cada composición de fotos con su ejemplo en video; la elegida
            (estado «final_tipo», lo lee armar_ref._final_composicion) cierra los tráilers horizontales automáticos."""
            import vistas_ajustes
            try:
                import intro_fotos
                de_intro = self._intro_tipo() if intro_fotos.es(self._intro_tipo()) else "abanico"
                lista = [(self.FINAL_IGUAL, "Como la intro", "Hace pareja con tu intro: cierra con %s." %
                          intro_fotos.ESTILOS[de_intro]["nombre"]) + intro_fotos.muestra(de_intro)]
                lista += [(c, intro_fotos.ESTILOS[c]["nombre"], intro_fotos.ESTILOS[c]["texto"]) + intro_fotos.muestra(c)
                          for c in intro_fotos.ORDEN if c in self.intros]
                mini = os.path.join(rutas.RECURSOS, "intros_fotos", "final_fiesta.jpg")
                lista.append((self.FINAL_FIESTA, "Sin fotos",
                              "Cierra la última toma de la fiesta, que se funde a negro.", None,
                              mini if os.path.isfile(mini) else None))
            except Exception as ex:
                registro.info("Ver más finales: %s" % ex)
                lista = []
            if len(lista) < 3:
                self._avisar("Los finales con fotos no están en esta instalación.", "warn")
                return
            vista = vistas_ajustes.VistaMasIntros(lista, self._final_tipo(), en_uso=self._final_tipo(),
                                                  sin_video={self.FINAL_FIESTA: "La última toma de tu fiesta"})
            try:
                r = piezas.preguntar(self, "El final del tráiler",
                                     "",
                                     ("Usar este final", "Cerrar"), "info", 0, escape=1, contenido=vista)
            finally:
                vistas_ajustes.callar()
            if r != 0 or vista.clave == self._final_tipo():
                return
            with motor._CANDADO_ESTADO:
                est = motor.leer_estado()
                est["final_tipo"] = self.est["final_tipo"] = "" if vista.clave == self.FINAL_IGUAL else vista.clave
                motor.guardar_estado(est)
            self._ya_se_ve("Listo: el tráiler cierra %s. Se ve al volver a armar." % (
                {self.FINAL_IGUAL: "igual que tu intro", self.FINAL_FIESTA: "con la última toma de la fiesta"}.get(vista.clave)
                or "con «%s»" % self._final_nombre()), "ok")

        def _ver_intro(self, n):
            """Doble clic en un tipo de Intro: las 8 fotos entrando con ese ritmo y su sonido (vistas_ajustes.VistaIntro)."""
            import vistas_ajustes
            ritmos = {"rampa": [5] * 8, "acelera": [9, 7, 6, 5, 4, 4, 3, 2], "frena": [2, 3, 4, 4, 5, 6, 7, 9],
                      "latido": [7, 3, 7, 3, 7, 3, 7, 3], "zoom": [7, 6, 5, 5, 5, 4, 4, 4],
                      "destello": [7, 6, 5, 5, 5, 4, 4, 4], "byn": [9, 7, 6, 5, 4, 4, 3, 2]}  # = build_trailers.INTROS
            tipo = self.intros[n] if 0 <= n < len(self.intros) else "zoom"
            if n >= getattr(self, "intros_base", 99):      # (9-dic) las de composición se ven en «Ver más»
                return self._mas_intros(tipo)
            fotos = []
            try:
                import analizar_material as am
                todas = [i["ruta"] for i in am.leer_ultimo().get("items") or []
                         if i.get("tipo") == "foto" and i.get("ruta") and not i.get("descartar") and os.path.isfile(i["ruta"])]
                if todas:
                    fotos = [todas[int(k * (len(todas) - 1) / 8.0)] for k in range(9)]
            except Exception:
                pass
            if not fotos:
                fondo = os.path.join(rutas.RECURSOS, "fondo_titulo.jpg")
                fotos = [fondo] if os.path.isfile(fondo) else []
            # (1.9.28) Destello suena con el del «zoom» y B/N con el de «acelera» (mismo ritmo: sfx.RAMPAS)
            nombre = "XV_RAMPA%s.wav" % ("" if tipo == "rampa" else "_" + {"destello": "zoom", "byn": "acelera"}.get(
                tipo, tipo).upper())
            # (1.9.0) la del «zoom» lleva un riser con licencia: esta en rutas.AUDIO; si falta, la de siempre (como el armado)
            sfx = next((r for r in (os.path.join(rutas.AUDIO, nombre), os.path.join(rutas.RECURSOS, "sfx", nombre),
                                    os.path.join(rutas.RECURSOS, "sfx", "XV_RAMPA.wav")) if os.path.isfile(r)), None)
            vista = vistas_ajustes.VistaIntro(ritmos.get(tipo, ritmos["zoom"]), fotos, sfx, zoom=(tipo == "zoom"),
                                              estilo=tipo if tipo in ("destello", "byn") else None)
            try:
                piezas.preguntar(self, "Intro: %s" % {"byn": "B/N a color"}.get(tipo, tipo.capitalize()), "", ("Cerrar",), "info", 0,
                                 contenido=vista)
            finally:
                vistas_ajustes.callar()

        def eventFilter(self, obj, ev):
            t = ev.type()
            if t == QEvent.MouseButtonDblClick and obj in getattr(self, "_doble", {}):
                que, n = self._doble[obj]
                QTimer.singleShot(0, lambda: self._ver_canciones(n) if que == "musica" else self._ver_intro(n))
                return True
            if t == QEvent.ContextMenu and isinstance(obj, QLineEdit) and obj.window() is self:
                # (1.6.1) el menu del clic derecho de los cuadros de texto, en español (Qt lo trae en ingles y las
                # traducciones de Qt no van en el programa): Deshacer, Cortar, Copiar, Pegar…
                menu = obj.createStandardContextMenu()
                nombres = {"Undo": "Deshacer", "Redo": "Rehacer", "Cut": "Cortar", "Copy": "Copiar", "Paste": "Pegar",
                           "Delete": "Borrar", "Select All": "Seleccionar todo"}
                for a in menu.actions():
                    base, _, atajo = a.text().partition("\t")
                    es = nombres.get(base.replace("&", ""))
                    if es:
                        a.setText(es + ("\t" + atajo if atajo else ""))
                menu.setAttribute(Qt.WA_DeleteOnClose)
                menu.popup(ev.globalPos())
                return True
            if t == QEvent.Resize and (obj is getattr(self, "boton", None) or obj is getattr(self, "hueco_boton", None)):
                if obj is self.hueco_boton:
                    # (mejora 2201) solo el astrolabio (lo demas ya lo acomoda el resizeEvent de la ventana)
                    QTimer.singleShot(0, self._astro_a_su_lado if _mejora(2201) else self._acomodar)
                else:
                    self._centrar_boton()               # el astrolabio crece o se achica con suavidad: siempre al medio
            return super().eventFilter(obj, ev)

        def _poner_tiras(self):
            """(1.8.9) Las tiras de los bordes en su sitio y encima de todo; maximizada no hay bordes que estirar."""
            for tira in getattr(self, "_tiras", ()):
                tira.colocar(self.BORDE, self.isMaximized())

        def _maximizar(self):
            self.showNormal() if self.isMaximized() else self.showMaximized()

        def _en_barra(self, y):
            """(15-dic, mejora 1171) ¿El punto cae en la barra de arriba? Antes «y < 90» px fijos: a escala 0,42 eso
            entraba en la página (un clic en el Inicio movía la ventana) y a escala 1,3 dejaba fuera el pie de la barra."""
            try:
                fin = self.b_logo.mapTo(self, self.b_logo.rect().bottomLeft()).y() + piezas.px(12)
            except Exception:
                fin = 90
            return y < max(24, fin)

        def mousePressEvent(self, e):
            if e.button() == Qt.LeftButton and self._en_barra(e.position().y()) and self.windowHandle():
                self.windowHandle().startSystemMove()

        def mouseDoubleClickEvent(self, e):
            if self._en_barra(e.position().y()):
                self._maximizar()

        def keyPressEvent(self, e):
            # (15-dic, mejora 1152) Esc durante el armado pregunta si cancelarlo (antes no hacía nada en esa página).
            # Solo llega aquí si nadie la usó: un popup abierto la usa para cerrarse
            if e.key() == Qt.Key_Escape and not e.isAutoRepeat() and self.trabajo is not None \
                    and getattr(self, "popup_abierto", None) is None and _mejora(1152):
                e.accept()
                QTimer.singleShot(0, self._cancelar_por_tecla)
                return
            super().keyPressEvent(e)

        def closeEvent(self, e):
            if self.isVisible():
                self._guardar_sitio()                    # (8-dic, mejora 66) para abrir igual la próxima vez
            vivo = self.trabajo is not None and self.trabajo.isRunning()
            if vivo and getattr(self, "_cerrando", False):
                e.ignore()                               # ya se esta deteniendo: se cierra solo al terminar
                return
            if self.trabajo is not None and not self._si(
                    "Si cierras ahora, el armado se detiene donde va.", "Cerrar", "Seguir trabajando", "aviso",
                    titulo="Todavía está trabajando", escena={"es": "cancela"}):
                e.ignore()
                return
            if vivo:
                # (1.8.0, auditoria) antes se cerraba con el hilo corriendo: el programa se caia («QThread destroyed»)
                # y DaVinci seguia renderizando. Ahora se pide parar (Cancelar detiene el render en DaVinci), se
                # espera al hilo y se cierra; si en 30 s no paro, se guarda y se sale igual
                self._cerrando = True
                rutas.PARAR.set()
                self._sub("Cerrando…")
                self.trabajo.finished.connect(self.close)
                # (2-dic) como «Cancelar»: 3 s para pararse solo y luego se corta (antes hasta 30 s con el programa
                # escondido: al volver a abrirlo salía «El programa ya está abierto» y ninguna ventana)
                QTimer.singleShot(CANCELAR_S * 1000, self._cortar_trabajo)
                QTimer.singleShot(CANCELAR_S * 1000 + 8000, self._cerrar_ya)
                # (29-nov, la persona: «sigue teniendo problemas al cerrar») la ventana se va YA; el armado se
                # detiene por detrás (lo de DaVinci queda bien) y el programa sale solo al terminar (o a los 30 s)
                self._escondida_al_cerrar = True
                self.hide()
                e.ignore()
                return
            # (15-dic, mejora 1019) sin trabajo, cerrar se siente instantáneo y suave: la ventana se funde en 140 ms
            # (setWindowOpacity: lo compone Windows/Mac, no es un efecto de Qt) y luego sigue el cierre de siempre
            # (esconder y apagar lo de atrás). No con la página del armado a la vista (va en su propia ventana nativa)
            if (_mejora(1019) and self.trabajo is None and not getattr(self, "_fundida_al_cerrar", False)
                    and self.isVisible() and not self.isMinimized() and not piezas.quieto()
                    and not self.panel_trabajo.isVisible()):
                self._fundida_al_cerrar = True
                e.ignore()
                a = QVariantAnimation(self, startValue=1.0, endValue=0.0, duration=140,
                                      easingCurve=QEasingCurve(QEasingCurve.InCubic))
                a.valueChanged.connect(lambda v: self.setWindowOpacity(float(v)))
                a.finished.connect(self.close)
                a.start(QVariantAnimation.DeleteWhenStopped)
                return
            try:
                self._guardar()
            except Exception:
                pass
            self._escenas_terminar()                         # (22-dic) los hilos de las escenas de la página de trabajo
            self._cerrando = True                            # (21-dic) se cierra: lo que se corte ya no es un fallo
            pre = getattr(self, "preanalisis", None)
            if pre is not None and pre.isRunning():          # (1.8.2) el analisis previo se corta (lo hecho ya
                rutas.PARAR.set()                            # esta guardado por archivo) y se espera un poco
                if not pre.wait(5000):
                    registro.info("Cierre: el analisis previo no se detuvo en 5 s; salgo igual.")
                    self._apagar_todo()
                    os._exit(0)
            if self.actualizacion and not self._instalando:      # la version nueva ya bajada se instala al cerrar
                self._instalando = True
                self._lanzar_instalacion(reabrir=False)
            try:                                       # (1.6.0) los videos se paran antes de destruirse la ventana
                import animacion
                animacion.detener_todas()
            except Exception:
                pass
            self.hide()                                # (29-nov) se va ya de la pantalla; lo de abajo tarda 1-3 s
            registro.dejar_de_vigilar()                # (4-dic) sin falsos «La ventana se trabó» al cerrar
            self._apagar_todo()
            e.accept()
            QApplication.instance().quit()             # (escondida antes, ya no hay «última ventana» que cerrar)

        def _apagar_todo(self):
            """(29-nov, la persona: «debería cerrar todo, incluso las IA locales, todo lo relacionado al programa»)
            La IA suelta la memoria de video y se cierra lo del programa: apagar.todo (también al salir a la fuerza)."""
            self._cerrando = True                    # (21-dic) lo que se corta ahora no es un fallo (Qué entra al video)
            # (25-dic, VISTO) el que esté escondido AHORA: tras un armado cancelado, o si el vigía lo reabrió, su marca es otra
            desde = rutas.davinci_sin_ventana_desde() or getattr(self, "_davinci_escondido", None)
            if desde and self.trabajo is None:       # (8-dic) el DaVinci escondido que nadie usó: su Quit (hasta 8 s)
                import threading
                h = threading.Thread(target=motor.cerrar_davinci_escondido, args=(desde, registro.info, False),
                                     daemon=True)
                h.start()
                h.join(8)
            try:
                import apagar
                apagar.todo(registro.info)
            except Exception as ex:
                registro.info("Cierre: no se pudo cerrar todo (%s)" % ex)
            registro.fin_normal()            # (4-dic) también antes de os._exit (ahí no corre atexit): no fue caída

        def _cerrar_ya(self):
            """El trabajo no se detuvo en 30 s (DaVinci no contesta): se guarda lo de la ventana y se sale."""
            if self.trabajo is None or not self.trabajo.isRunning():
                return
            registro.info("Cierre: el trabajo no se detuvo; salgo igual.")
            try:
                self.trabajo.matar()                 # (29-nov) el armado va en su propio proceso: no queda suelto
            except Exception:
                pass
            try:
                self._guardar()
            except Exception:
                pass
            self._apagar_todo()
            os._exit(0)

    if rutas.ES_WIN:
        try:
            import ctypes
            # el MISMO ID que llevan los accesos del Inicio y el Escritorio (Instalador.cs: AUMID); si no coinciden,
            # Windows no sabe abrirlo desde un icono anclado: «no puede encontrar cinemaproductions.trailer» (1.6.0)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CinemaProductions.Trailer")
        except Exception:
            pass
    _tiempo("clases definidas")
    if rutas.ES_WIN and os.environ.get("TRAILER_VSYNC") != "1":
        # (1.8.9, la persona: «tiene trabones o tirones, no está nada fluido»; MEDIDO con la ventana real y DaVinci
        # abierto) al presentar cada cuadro la ventana esperaba el refresco de la pantalla y, con la tarjeta ocupada,
        # esperaba DOS: las paginas QML iban a 21-26 cuadros por segundo con ~30 congelones de 35 ms por segundo. Sin
        # esa espera: 56-62 cuadros y casi ninguno. Windows (DWM) sigue componiendo al ritmo de la pantalla.
        from PySide6.QtGui import QSurfaceFormat
        formato = QSurfaceFormat.defaultFormat()
        formato.setSwapInterval(0)
        QSurfaceFormat.setDefaultFormat(formato)
    if rutas.ES_WIN and os.environ.get("TRAILER_RELOJ_FINO") != "0":
        # (1.9.12, MEDIDO con medir_fluidez.py) el reloj de Windows va de 15,6 en 15,6 ms salvo que el programa pida
        # mas fino: los cuadros de 16 ms caian a veces en el latido siguiente (intervalos de 15,6 y 31,2 ms mezclados
        # = tirones en carruseles y brillos, segun que otro programa hubiera abierto). Con 1 ms salen parejos.
        try:
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)
        except Exception:
            pass
        # (1.9.37, la persona: «no importa si no estoy viendo el programa o estoy en otro, las animaciones deben correr
        # sin trabones») Windows 11 FRENA a los programas que quedan detras de otra ventana (EcoQoS: menos CPU) y les
        # IGNORA el reloj de 1 ms (vuelve a 15,6 ms: cuadros de 16 y 31 ms mezclados). Solo este proceso, el de la
        # ventana, pide no frenarse (SetProcessInformation sobre si mismo; los hijos pesados siguen como siempre).
        try:
            import ctypes
            from ctypes import wintypes

            class _Freno(ctypes.Structure):
                _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            k32.SetProcessInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
            freno = _Freno(1, 0x1 | 0x4, 0)        # EXECUTION_SPEED | IGNORE_TIMER_RESOLUTION, ambos apagados
            k32.SetProcessInformation(k32.GetCurrentProcess(), 4, ctypes.byref(freno), ctypes.sizeof(freno))
        except Exception:
            pass
    qapp = QApplication(sys.argv)
    _tiempo("QApplication")
    import threading
    preparar_fuentes = calentar_fuentes()
    if preparar_fuentes:                                    # la lista de fuentes de la PC, ya, en su hilo
        # (1.9.45, la persona: «al iniciar se queda trabado unos segundos»; MEDIDO: preparar las fuentes de reserva
        # («✓») con la ventana YA a la vista la dejaba parada 0,55-0,6 s —el hilo tiene la base de fuentes de Qt y la
        # ventana espera para pintar sus letras—) van en el MISMO hilo, seguidas de la lista, mientras la ventana se
        # arma: lo que espera la ventana ahi no se ve
        def _fuentes():
            preparar_fuentes("I")
            if os.environ.get("TRAILER_RESERVA") != "0":
                preparar_fuentes("✓")
        threading.Thread(target=_fuentes, name="fuentes", daemon=True).start()
    # Mientras esa lista se arma (0,2 s), aqui se hace lo que no necesita letras: cargar el codigo de la escena de
    # Inicio y de las paginas (0,1 s de puro Python). Despues el estilo ya pide fuentes y esperaria igual.
    try:
        import escena_go, linea_dia, piezas, animacion  # noqa: F401
        # (1.9.32) las mascaras de los iconos, leidas en su hilo mientras se arma la ventana
        threading.Thread(target=piezas.precargar_mascaras, name="iconos", daemon=True).start()
    except Exception:
        pass
    _lanzar_fondos()                                        # (mejora 1008) las fotos de fondo, también en su hilo
    _tiempo("modulos de la escena")
    # (1.6.0) Sin portada de Qt tampoco (ni en Windows ni en la Mac): la persona no quiere ningun cuadro al arrancar.
    # Lo de abajo queda por si se vuelve a pedir (PORTADA = True).
    portada = None
    try:
        if nativa or not PORTADA:
            raise RuntimeError("sin portada")
        from PySide6.QtWidgets import QSplashScreen
        import icono_app as ic
        ancho, alto = 440, 250
        pm = QPixmap(ancho, alto)
        pm.fill(QColor("#06131A"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        g = QLinearGradient(0, 0, 0, alto)
        g.setColorAt(0.0, QColor("#0D2630"))
        g.setColorAt(1.0, QColor("#06131A"))
        p.fillRect(0, 0, ancho, alto, QBrush(g))
        p.setPen(QPen(QColor(201, 162, 103, 110), 1))
        p.drawRect(0, 0, ancho - 1, alto - 1)
        p.drawImage(QRectF(ancho / 2 - 52, 52, 104, 104), ic.dibujar(208))
        p.end()
        portada = QSplashScreen(pm)
        portada.show()
        qapp.processEvents()
    except Exception:
        portada = None
    _tiempo("portada visible")
    qapp.setApplicationName(TITULO_APP)
    qapp.setStyle("Fusion")
    # (2-dic, la persona: «sigue saliendo la interfaz vieja… unos segundos y luego vuelve a la nueva… bugs visuales»;
    # VISTO grabando la ventana al abrir: nacía con la escala de fábrica 0,605 y a los ~300 ms se re-escalaba a su
    # tamaño real —0,77 en su pantalla—: la ventana quedaba sin pintar ~100 ms (un cuadro gris) y todo saltaba de
    # sitio) la escala sale ANTES de crear nada, con la misma cuenta que Ventana._tam_inicial y _escalar
    qapp.setStyleSheet(estilo_completo(_escala_al_abrir()))
    _tiempo("estilos")
    candado = QLockFile(os.path.join(rutas.DATOS, "programa.lock"))
    candado.setStaleLockTime(0)
    if not candado.tryLock(200):                           # una sola ventana abierta a la vez
        if _traer_la_abierta(_dueno_candado(candado)):                            # ya esta abierto: esa ventana, al frente y sin cuadros
            _quitar_portada(nativa)
            if portada is not None:
                portada.close()
            return 0
        # (2-dic, la persona: «sigue teniendo problema la interfaz con pop up de ventanas viejas y no salen las nuevas»)
        # el programa de antes sigue vivo SIN ventana: se está cerrando (con un armado, deteniéndolo) o se quedó
        # colgado. Antes salía el cuadro viejo de Windows «El programa ya está abierto» y no se abría nada. Ahora se
        # espera a que termine de cerrarse y, si sigue ahí sin ventana, se cierra ESE (es este mismo programa) y se abre.
        if not _esperar_candado(candado, qapp):
            _quitar_portada(nativa)
            if portada is not None:
                portada.close()
            return 0
    if portada is not None:
        try:
            portada.showMessage("Abriendo %s…" % TITULO_APP, Qt.AlignHCenter | Qt.AlignBottom, QColor(TENUE))
            qapp.processEvents()
        except Exception:
            pass
    rutas.crear_carpetas()
    _avisos_qt_al_registro()
    win = Ventana()
    _tiempo("ventana armada")
    if os.environ.get("TRAILER_PRUEBA_ARRASTRE") and os.environ.get("TRAILER_PRUEBA_VER") != "1":
        win.setWindowOpacity(0.004)                         # (24-dic) la prueba no asoma ni un instante (prueba_arrastre.Guion)
    win.show()
    _tiempo("ventana visible")
    qapp.processEvents()                                   # la ventana ya pintada: ahora si se quita la portada
    _quitar_portada(nativa)
    if portada is not None:
        portada.finish(win)
    _tiempo("primer cuadro pintado")
    if os.environ.get("TRAILER_MEDIR_FLUIDEZ"):            # (1.8.9) herramientas/medir_fluidez.py: huecos y cuadros
        import medir_fluidez
        win._medidor = medir_fluidez.Guion(win, qapp, None, os.environ["TRAILER_MEDIR_FLUIDEZ"])
    if os.environ.get("TRAILER_VER_REPINTADO") == "1":     # (15-dic, mejora 1199) herramientas/ver_repintado.py
        try:
            import ver_repintado
            win._repintado = ver_repintado.Repintado(win, qapp)
        except Exception as ex:
            registro.info("ver_repintado no cargó: %s" % ex)
    if os.environ.get("TRAILER_PRUEBA_ARRASTRE"):          # prueba de punta a punta: suelta una carpeta y mira que arme
        import prueba_arrastre
        win._guion = prueba_arrastre.Guion(win, qapp, os.environ["TRAILER_PRUEBA_ARRASTRE"],
                                           os.environ.get("TRAILER_PRUEBA_SALIDA") or os.path.join(rutas.DATOS, "prueba"))
    codigo = qapp.exec()
    try:                                                    # (29-nov) por si salió por otro camino: todo lo suyo, fuera
        import apagar
        apagar.todo(registro.info)
    except Exception:
        pass
    return codigo


def main():
    args = sys.argv[1:]
    if "--vigia" in args:                                   # (18-nov) el vigia de DaVinci: otro proceso, sin ventana
        import vigia_davinci
        vigia_davinci.principal(int(args[args.index("--vigia") + 1]))
        sys.exit(0)
    if "--trabajo" in args:                                 # (29-nov) el armado en su propio proceso: trabajo_aparte
        import trabajo_aparte
        sys.exit(trabajo_aparte.hijo(args[args.index("--trabajo") + 1]))
    if "--mcp" in args:                                     # (2-dic) MCP por stdio: el puente a la API del programa
        import mcp_puente
        sys.exit(mcp_puente.principal())
    registro.preparar()
    _tiempo("main()")
    if "--tarea" in args:                                   # trabajos del instalador / autoprueba
        import tareas
        i = args.index("--tarea")
        sys.exit(tareas.correr(args[i + 1] if len(args) > i + 1 else "", args[i + 2] if len(args) > i + 2 else None))
    if rutas.CONGELADO:
        try:
            antes = rutas.casa_antes()                      # (24-dic) el disco cambió de letra, o la persona movió la carpeta
            if antes:
                import mudanza
                mudanza.casa_movida(antes, registro.info)
            rutas.apuntar_casa()
        except Exception as ex:
            registro.error("No se pudieron poner al día las rutas de la carpeta: %s" % ex)
        try:
            n = rutas.migrar_datos()
            if n:
                registro.info("Datos de la version anterior traidos: %d" % n)
        except Exception as ex:
            registro.error("No se pudieron traer los datos anteriores: %s" % ex)
    try:                                                    # (1.9.35) plantillas por tipo y numero (una vez)
        import plantilla_ref
        plantilla_ref.renombrar_todas(registro.info)
        import automaticas                                  # (1.9.96) las copias que dejaba renombrar en cada arranque
        automaticas.limpiar_copias(registro.info)
    except Exception as ex:
        registro.info("No se pudieron renombrar las plantillas: %s" % ex)
    if any(a in args for a in ("--todo", "--una-vez", "--seco")):
        cli(args)
    else:
        sys.exit(app())


if __name__ == "__main__":
    main()

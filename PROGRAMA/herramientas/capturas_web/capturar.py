# -*- coding: utf-8 -*-
"""
capturar.py - (3-dic) Las capturas de Tráiler automático para la web (cinemaproductions.shop/trailer), de la ventana REAL
desde el código, con datos aparte (no toca tu material, tus datos ni DaVinci) y SIN fotos de clientes: las de Unsplash de
recursos/inicio_fotos (licencia libre). Cada guion corre en su propio proceso (trailer_xv con un Guion propio en el gancho
de medir_fluidez) y graba la ventana a 1700 px; luego se pasan a webp 1400x971.

  python PROGRAMA/herramientas/capturas_web/capturar.py            todas: inicio, trabajo (analizando + capitulos), ajustes
  python PROGRAMA/herramientas/capturas_web/capturar.py trabajo    solo una
  --web     además las deja en WEB CINEMA PRODUCTIONS/PROGRAMA/web/img (app-inicio, app-analizando, app-capitulos,
            app-ajustes, centro/app-trailer, centro/mini-trailer); luego subir ?v= en los <img> y el zip a Hostinger.

Nunca: portadas de plantillas (son de terceros), «Sin pedir» en la licencia ni el «Falta material» del Inicio vacío.
"""
import os
import sys
import json
import shutil
import tempfile
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(os.path.dirname(AQUI))
FOTOS = os.path.join(PROG, "recursos", "inicio_fotos")
WEB_IMG = os.path.join(os.path.dirname(os.path.dirname(PROG)), "WEB CINEMA PRODUCTIONS", "PROGRAMA", "web", "img")
GUIONES = {"inicio": "guion_inicio", "trabajo": "guion_trabajo", "ajustes": "guion_ajustes"}
# (6-dic) solo si se piden por su nombre (no son para la web): «vertical» prueba la página Vertical («Baraja») con las
# plantillas de fábrica: pasa cartas, marca, cambia de categoría, mide los cuadros y deja vertical_*.png + medida.txt
APARTE = {"vertical": "guion_vertical", "popups": "guion_popups",   # (21-dic) popups: cada tipo de popup
          "horizontal": "guion_horizontal",                         # (21-dic) la página Horizontal (Tráilers, Videos largos)
          "movimiento": "guion_movimiento",     # (24-dic) cada gesto cuadro a cuadro: mov_<gesto>.jpg (CAP_GESTOS=…)
          "licencia": "guion_licencia",         # (24-dic) la prueba gratis y la clave: el anillo, su vuelo y la clave
          "es_boda": "guion_es_boda",         # (29-dic) «¿Es una boda?»: un «Otro» cuya carpeta dice BODA
          "liberar": "guion_liberar",           # (24-dic) «¿Libero 112 GB de C:?»: que pregunte y haga lo que se le contesta
          "atras": "guion_atras",               # (25-dic) «¿Traigo lo que quedó en D:?», de una carpeta donde se dejó a medias la instalación
          "isla_abre": "guion_isla_abre",       # (25-dic) abrir con Isla ya elegida (TRAILER_ESTILO=isla): sin destello de la de siempre
          "isla": "guion_isla",                 # (25-dic) el estilo «Isla»: se pone, se recorre, se suelta un evento y se vuelve al de siempre
          "isla_uso": "guion_isla_uso",         # (25-dic) Isla USADA de principio a fin: cola, cancelar, fallo, final, ya armado, teclado…
          "secciones": "guion_secciones",       # (25-dic) TODAS las secciones, con sus palabras contadas: el antes y el después
          "referencia": "guion_referencia"}     # (24-dic) subir un video de referencia: se ve, queda elegido y se arma
A_LA_WEB = {"inicio": ["app-inicio.webp", "centro/app-trailer.webp"], "analizando": ["app-analizando.webp"],
            "capitulos": ["app-capitulos.webp", "centro/mini-trailer.webp"], "ajustes": ["app-ajustes.webp"]}

LANZAR = r'''
import os, sys
sys.path.insert(0, %(aqui)r)
sys.path.insert(0, os.path.join(%(prog)r, "interfaz"))
import vigila_padre
vigila_padre.con_mi_padre()      # (25-dic) si cortan la captura, su ventana no se queda viva
import %(guion)s as g
sys.modules["medir_fluidez"] = g
if os.environ.get("CAP_PANTALLA") != "1":
    # (24-dic, VISTO con un espía de eventos: mandarla fuera de la pantalla NO basta, algo en Windows la devuelve al centro en un
    # cuarto de segundo, encima de lo que hace la persona; y si su ratón está ahí, ilumina tarjetas) en su sitio, pero transparente
    # (1 de 255: con 0 Windows dejaría de componerla), sin foco y sin recibir el ratón. Las fotos (grab) salen igual
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QWidget
    def _invisible(como):
        def ver(w):
            if w.isWindow() and w.windowType() == Qt.WindowType.Window and not w.isVisible():
                w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
                w.setWindowFlag(Qt.WindowType.WindowTransparentForInput, True)
                w.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
                w.setWindowOpacity(0.004)
            como(w)
        return ver
    QWidget.show, QWidget.showNormal = _invisible(QWidget.show), _invisible(QWidget.showNormal)
sys.argv = [os.path.join(%(prog)r, "interfaz", "trailer_xv.py")]
import trailer_xv
trailer_xv.main()
'''


def material(zona):
    """Un evento de prueba: las 18 fotos de boda de Unsplash con nombre de cámara y 3 videos de 8 s hechos con ellas."""
    m = os.path.join(zona, "material", "Boda Ana y José")
    if os.path.isfile(os.path.join(m, "C0003.MP4")):     # (24-dic) con CAP_MATERIAL_FIJO ya estaba hecho
        return m
    os.makedirs(m, exist_ok=True)
    bodas = sorted(f for f in os.listdir(FOTOS) if f.startswith("boda_"))
    for i, f in enumerate(bodas):
        shutil.copy2(os.path.join(FOTOS, f), os.path.join(m, "DSC_0%d.jpg" % (137 + 37 * i)))
    for k in range(3):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", os.path.join(FOTOS, bodas[k + 2]),
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "8", "-vf",
                        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
                        "zoompan=z='1+0.0008*on':d=200:s=1920x1080:fps=25", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-shortest", os.path.join(m, "C000%d.MP4" % (k + 1))], check=True)
    return m


def correr(nombre, zona, salida):
    datos = os.path.join(zona, "datos_" + nombre)
    os.makedirs(os.path.join(datos, "analisis"), exist_ok=True)
    with open(os.path.join(datos, "analisis", "estado_programa.json"), "w", encoding="utf-8") as f:
        json.dump(dict({"renderizar": False}, **({"plantillas_solo7": True} if nombre in APARTE else {})), f)
    env = dict(os.environ, TRAILER_DATOS=datos, TRAILER_BASE=os.path.join(zona, "trabajo_" + nombre), TRAILER_LIBERAR="0",
               TRAILER_AVISOS="0", TRAILER_VISION_MODELO="ninguno", TRAILER_MEDIR_FLUIDEZ=salida, PYTHONIOENCODING="utf-8",
               # (15-dic, VISTO al medir: con DATOS aparte el programa empezaba a bajar sus IA, ~20 GB, en la carpeta
               # de la captura, con el aviso «Bajando las IA» encima de todo)
               TRAILER_IA_DESCARGA=os.environ.get("TRAILER_IA_DESCARGA", "0"),
               # (15-dic, VISTO) con el material soltado y ya analizado, la Sala abría DaVinci ESCONDIDO y quedaba abierto
               TRAILER_ADELANTAR_DAVINCI="0", TRAILER_DAVINCI_SIN_VENTANA="0",
               RESOLVE_SCRIPT_LIB=os.path.join(zona, "no_hay", "fusionscript"), RESOLVE_SCRIPT_API=os.path.join(zona, "no_hay"),
               TRAILER_SIN_DAVINCI="1")      # (21-dic) sin esto el programa encuentra el DaVinci de siempre por su cuenta
    gestos = os.environ.get("CAP_GESTOS", "")
    if nombre in ("movimiento", "isla", "isla_uso", "secciones") and os.environ.get("CAP_PLANTILLAS") == "1":     # las de la persona (solo su info y su portada)
        ref = os.path.join(PROG, "datos", "plantillas_ref")
        for n in (os.listdir(ref) if os.path.isdir(ref) else []):
            a = os.path.join(datos, "plantillas_ref", n)
            for f in ("info.json", "portada.jpg"):
                if os.path.isfile(os.path.join(ref, n, f)):
                    os.makedirs(a, exist_ok=True)
                    shutil.copy2(os.path.join(ref, n, f), os.path.join(a, f))
    if nombre == "movimiento":                  # (24-dic, VISTO: recién encendido el equipo, Windows daba las animaciones por apagadas)
        env["TRAILER_QUIETO"] = "1" if os.environ.get("CAP_QUIETO") == "1" else "0"
    if nombre in ("inicio", "isla", "isla_uso", "secciones") or (nombre == "movimiento" and (not gestos or "suelta" in gestos or "arrastra" in gestos or "sala" in gestos)):
        env["CAP_MATERIAL"] = material(os.environ.get("CAP_MATERIAL_FIJO") or zona)
    if nombre == "vertical":                    # una de XV años (solo info y portada de una de fábrica) para ver «XV 1»
        de = os.path.join(PROG, "recursos", "plantillas_ref", "BODA 1")
        a = os.path.join(datos, "plantillas_ref", "XV 1")
        if os.path.isfile(os.path.join(de, "info.json")):
            os.makedirs(a, exist_ok=True)
            with open(os.path.join(de, "info.json"), encoding="utf-8") as f:
                info = json.load(f)
            # (otra duración: una de la persona que dura lo mismo que una de fábrica no sale, plantilla_ref.lista)
            info.update(nombre="XV 1", categoria="xv", dur=round(float(info.get("dur") or 20) + 1.5, 3))
            with open(os.path.join(a, "info.json"), "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False)
            if os.path.isfile(os.path.join(de, "portada.jpg")):
                shutil.copy2(os.path.join(de, "portada.jpg"), os.path.join(a, "portada.jpg"))
    if nombre == "referencia":
        sys.path.insert(0, AQUI)
        import guion_referencia
        guion_referencia.preparar_datos(datos)
    codigo = LANZAR % {"aqui": AQUI, "prog": PROG, "guion": dict(GUIONES, **APARTE)[nombre]}
    p = subprocess.Popen([sys.executable, "-c", codigo], env=env)
    apagar = _apagar()
    nacio = apagar._creado(p.pid) or 0.0
    try:
        p.wait(timeout=600 if nombre in ("isla_uso", "popups") else 240)
    finally:
        _recoger(apagar, p, nacio)


def _apagar():
    n = os.path.join(PROG, "nucleo")
    if n not in sys.path:
        sys.path.insert(0, n)
    import apagar
    return apagar


def _recoger(apagar, p, nacio):
    """Lo que abrió esa ventana se va con ella. (24-dic, VISTO: cada captura dejaba un proceso analizando la música de prueba media
    hora, a tope de procesador, y la terminal esperándolo.) Solo descendientes suyos: nacidos después que ella."""
    todos, cola, suyos = apagar._procesos(), [p.pid], []
    while cola:
        x = cola.pop()
        for pid, (padre, _exe) in todos.items():
            if padre == x and pid not in suyos and pid != os.getpid() and (os.name != "nt" or (apagar._creado(pid) or 0.0) >= nacio > 0.0):
                suyos.append(pid)
                cola.append(pid)
    if p.poll() is None:
        p.kill()
    for pid in suyos:
        apagar._terminar(pid)


def main(args):
    nombres = [a for a in args if a in GUIONES or a in APARTE] or list(GUIONES)
    zona = tempfile.mkdtemp(prefix="capturas_web_")
    salida = os.path.join(zona, "capturas")
    os.makedirs(salida)
    for n in nombres:
        correr(n, zona, salida)
    from PIL import Image
    for png in sorted(os.listdir(salida)):
        if not png.endswith(".png") or png.startswith(tuple(APARTE)):       # lo de APARTE queda como salió
            continue
        base = os.path.splitext(png)[0]
        im = Image.open(os.path.join(salida, png)).convert("RGB").resize((1400, 971), Image.LANCZOS)
        im.save(os.path.join(salida, base + ".webp"), "WEBP", quality=84, method=6)
        if "--web" in args:
            for d in A_LA_WEB.get(base, []):
                im.save(os.path.normpath(os.path.join(WEB_IMG, d)), "WEBP", quality=84, method=6)
                print("web:", d)
    print("capturas en", salida)


if __name__ == "__main__":
    main(sys.argv[1:])

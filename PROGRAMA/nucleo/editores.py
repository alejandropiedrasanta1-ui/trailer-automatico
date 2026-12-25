# -*- coding: utf-8 -*-
"""
editores.py - (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también») Qué editor
hay en este equipo (Windows y Mac), cuál conviene y cómo se abre en él un evento ya armado, listo para editar.

    instalados()                      [{"id": "davinci_studio" | "davinci" | "premiere", "nombre", "version", "ruta"}]
    conviene()                        el mejor de los que hay ("" si no hay ninguno)
    preparar(evento)                  hace los archivos de cada video del evento (entrega/exportar_linea) y dice qué cambia
    abrir(evento, editor)             lo abre ahí; devuelve {"listo", "pasos": [lo que le toca a la persona], …}

Cómo entra en cada uno (docs/EDITORES.md):
· DaVinci Studio: solo (su API deja entrar desde fuera). 0 clics más.
· DaVinci gratis: su API no deja entrar desde fuera (y desde la 21.1 tampoco corre Python), pero sí corre un guion en Lua desde
  Espacio de trabajo > Scripts: se le deja uno que trae el evento entero a un proyecto NUEVO.
· Premiere: Archivo > Importar con el .xml (la ruta ya va copiada).
Nunca se toca un proyecto de la persona ni los ajustes de su editor: siempre un proyecto nuevo con el nombre del evento. En el
hilo de la ventana, nada de esto (abre programas y espera): va en Trabajo o qt_kit.correr_en_hilo.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time

import rutas

GUION = "Traer mi evento (TRAILER AUTOMATICO).lua"        # en Espacio de trabajo > Scripts > Utility
GUION_EN = "Bring my event (TRAILER AUTOMATICO).lua"      # (con la ventana en inglés: el menú dice lo mismo que ella)
NOMBRES = {"davinci_studio": "DaVinci Resolve Studio", "davinci": "DaVinci Resolve", "premiere": "Adobe Premiere"}
ORDEN = ("davinci_studio", "davinci", "premiere")
CARPETA_LINEAS, CARPETA_SALIDA = "lineas", "PARA EDITAR"


# --------------------------------------------------------------------------------------------------- qué hay instalado
def instalados():
    """Los editores de este equipo, del que mejor lo aprovecha al que menos."""
    sal = []
    d = _davinci()
    if d:
        sal.append(d)
    sal += _premieres()[:1]
    return sorted(sal, key=lambda e: ORDEN.index(e["id"]))


def conviene(lista=None):
    """El id del mejor editor que hay; '' si no hay ninguno (el video se entrega igual: motor_propio)."""
    lista = instalados() if lista is None else lista
    return lista[0]["id"] if lista else ""


def _davinci(con_version=True):
    if rutas.ES_WIN:
        rutas.buscar_davinci()
        exe = rutas.RESOLVE_APP
        if not os.path.isfile(exe):
            return None
        version = _version_exe(exe) if con_version else ""
    else:
        exe = next((a for a in ("/Applications/DaVinci Resolve/DaVinci Resolve.app", "/Applications/DaVinci Resolve Studio.app",
                                "/Applications/DaVinci Resolve.app", rutas.RESOLVE_APP) if a and os.path.isdir(a)), "")
        if not exe:
            return None
        version = _plist(exe).get("CFBundleShortVersionString") or ""
    studio = es_studio(exe)
    ide = "davinci_studio" if studio else "davinci"
    return {"id": ide, "nombre": NOMBRES[ide], "version": version, "ruta": exe, "seguro": studio is not None}


def es_studio(exe=""):
    """True Studio · False el gratis · None no se sabe (nunca se abrió). Los dos se instalan igual y con el mismo nombre: lo
    dice su propio registro al arrancar («Running DaVinci Resolve Studio v21.2.2…»)."""
    if not rutas.ES_WIN and _plist(exe).get("CFBundleIdentifier", "").endswith("Lite"):
        return False                                   # el gratis de la App Store de Mac
    # se recuerda mientras no se instale otro DaVinci: su registro pesa megas y esto se pregunta al abrir el programa
    recordado = os.path.join(rutas.DATOS, "editor_visto.json")
    try:
        st = os.stat(exe if rutas.ES_WIN else os.path.join(exe, "Contents", "Info.plist"))
        sello = [os.path.normcase(exe), st.st_mtime_ns, st.st_size]
        with open(recordado, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("sello") == sello and isinstance(d.get("studio"), bool):
            return d["studio"]
    except OSError:
        sello = locals().get("sello")
    except ValueError:
        pass
    visto = _segun_registro()
    if visto is not None and sello:
        try:
            os.makedirs(rutas.DATOS, exist_ok=True)
            with open(recordado, "w", encoding="utf-8") as f:
                json.dump({"sello": sello, "studio": visto}, f)
        except OSError:
            pass
    return visto


def _segun_registro():
    visto = None
    for ruta in _registros_davinci():
        for linea in reversed(_cola(ruta).splitlines()):
            m = re.search(r"Running DaVinci Resolve( Studio)? v[\d.]+", linea)
            if m:
                visto = bool(m.group(1))
                break
        if visto is not None:
            break
    return visto


def _registros_davinci():
    if rutas.ES_WIN:
        base = [os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support", "logs")]
    else:
        casa = os.path.expanduser("~/Library")
        dentro = os.path.join("Application Support", "Blackmagic Design", "DaVinci Resolve", "logs")
        base = [os.path.join(casa, dentro)] + [os.path.join(casa, "Containers", "com.blackmagic-design.DaVinciResolve" + n, "Data",
                                                            "Library", dentro) for n in ("Lite", "AppStore", "")]
    for b in base:
        yield from (f for f in [os.path.join(b, "davinci_resolve.log")] if os.path.isfile(f))
        viejos = glob.glob(os.path.join(b, "davinci_resolve.log.*")) + glob.glob(os.path.join(b, "LogArchive", "davinci_resolve*"))
        yield from sorted(viejos, key=os.path.getmtime, reverse=True)[:3]


def _cola(ruta, tope=3 << 20):
    try:
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - tope))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def _premieres():
    """Las Adobe Premiere instaladas, de la más nueva a la más vieja (desde la 26 se llama «Adobe Premiere», sin «Pro»)."""
    vistos, sal = set(), []
    if rutas.ES_WIN:
        exes = _app_paths("Adobe Premiere Pro.exe", "Adobe Premiere.exe")
        for raiz in {os.environ.get("ProgramW6432"), os.environ.get("ProgramFiles")} - {None, ""}:
            for d in glob.glob(os.path.join(raiz, "Adobe", "*Premiere*")):
                exes += [os.path.join(d, n) for n in ("Adobe Premiere Pro.exe", "Adobe Premiere.exe", "Adobe Premiere Pro (Beta).exe",
                                                      "Adobe Premiere (Beta).exe")]
        for e in exes:
            k = os.path.normcase(e)
            if k in vistos or not os.path.isfile(e):
                continue
            vistos.add(k)
            sal.append({"ruta": e, "version": _version_exe(e)})
    else:
        for a in glob.glob("/Applications/Adobe Premiere*/Adobe Premiere*.app") + glob.glob("/Applications/Adobe Premiere*.app"):
            if a not in vistos and "Elements" not in a and "Rush" not in a:
                vistos.add(a)
                sal.append({"ruta": a, "version": str(_plist(a).get("CFBundleShortVersionString") or "")})
    for e in sal:
        e.update(id="premiere", nombre="Adobe Premiere" + (" (Beta)" if "(Beta)" in e["ruta"] else ""), seguro=True)
    return sorted(sal, key=lambda e: ("(Beta)" not in e["ruta"], [int(n) for n in re.findall(r"\d+", e["version"])]), reverse=True)


def _app_paths(*exes):
    sal = []
    try:
        import winreg
        for n in exes:
            for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(raiz, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\%s" % n) as k:
                        sal.append(winreg.QueryValue(k, None).strip('"'))
                except OSError:
                    continue
    except ImportError:
        pass
    return sal


def _version_exe(exe):
    """La versión de un .exe («21.2.2») sin abrir ninguna consola."""
    try:
        import ctypes
        from ctypes import wintypes
        v = ctypes.windll.version
        n = v.GetFileVersionInfoSizeW(exe, None)
        buf = ctypes.create_string_buffer(n)
        if not n or not v.GetFileVersionInfoW(exe, 0, n, buf):
            return ""
        p, t = ctypes.c_void_p(), wintypes.UINT()
        if not v.VerQueryValueW(buf, "\\", ctypes.byref(p), ctypes.byref(t)):
            return ""
        d = ctypes.cast(p, ctypes.POINTER(wintypes.DWORD * 13)).contents
        return "%d.%d.%d" % (d[2] >> 16, d[2] & 0xFFFF, d[3] >> 16)
    except Exception:
        return ""


def _plist(app):
    try:
        import plistlib
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            return plistlib.load(f)
    except Exception:
        return {}


# --------------------------------------------------------------------------------------------------- con qué se arma
# «studio» (el DaVinci Studio de este equipo, como siempre) o «propio» (el motor del programa: armado/davinci_virtual y
# entrega/motor_propio, sin ningún editor). TRAILER_EDITOR=propio|studio manda (pruebas); si no, lo elegido en Ajustes; si
# no, lo que hay. Va en TRAILER_EDITOR desde que abre la ventana: el proceso del armado y los ayudantes lo heredan.
CLAVE = "editor"                                       # en la configuración: "" (lo que haya) · "propio"
SOLO_DAVINCI = ("igualar", "nitidez", "rescate", "cache")   # lo que el motor propio aún no hace: sin DaVinci no sale en Ajustes


# EL INTERRUPTOR de todo lo de armar sin DaVinci Studio. Apagado: el programa es el de siempre (pide DaVinci Studio) y no se ve nada
# nuevo, ni en Ajustes ni en los botones; solo TRAILER_EDITOR=propio lo enciende, para probar. Encendido: lo decide lo que hay.
LISTO = False


def propio():
    """True si aquí se arma sin DaVinci. Barato: se puede preguntar en el hilo de la ventana."""
    return os.environ.get("TRAILER_EDITOR", "").strip().lower() == "propio"


def activo():
    """¿Se enseña lo nuevo (la casilla del editor, «Editar en…»)?"""
    return LISTO or propio()


def modo():
    impuesto = os.environ.get("TRAILER_EDITOR", "").strip().lower()
    if impuesto in ("propio", "studio"):
        return impuesto
    if not LISTO:
        return "studio"
    if os.environ.get("TRAILER_SIN_DAVINCI") == "1":   # las pruebas de «no encuentro DaVinci» siguen como estaban
        return "studio"
    if rutas.leer_config().get(CLAVE) == "propio":
        return "propio"
    return "studio" if hay_studio() else "propio"


def poner_modo(hijo=False):
    """Al abrir el programa, ANTES de cargar motor (motor.py mira TRAILER_EDITOR al final de su archivo). Lo que puso aquí otro
    programa abierto antes (el que se actualiza y abre al nuevo le pasa su entorno) no vale: se decide otra vez. hijo: el
    proceso del armado, que sí hace lo que diga su ventana."""
    if os.environ.get("TRAILER_EDITOR_SOLO") == "1" and not hijo:
        os.environ.pop("TRAILER_EDITOR", None)
    if not os.environ.get("TRAILER_EDITOR", "").strip():
        os.environ["TRAILER_EDITOR_SOLO"] = "1"        # lo decidió el programa, no quien lo abrió
        try:
            os.environ["TRAILER_EDITOR"] = modo()
        except Exception:
            os.environ["TRAILER_EDITOR"] = "studio"    # ante la duda, como siempre
    return os.environ["TRAILER_EDITOR"]


def hay_studio():
    d = _davinci(con_version=False)
    return bool(d and d["id"] == "davinci_studio")


def elegir(nuevo):
    """Lo que la persona elige en Ajustes: "propio" (sin DaVinci) o "studio". Vale desde ya, sin volver a abrir."""
    d = rutas.leer_config()
    d[CLAVE] = "propio" if nuevo == "propio" else ""
    rutas.guardar_config(d)
    os.environ["TRAILER_EDITOR"] = "propio" if nuevo == "propio" or not hay_studio() else "studio"
    os.environ["TRAILER_EDITOR_SOLO"] = "1"
    import davinci_virtual
    import motor
    davinci_virtual.instalar(motor) if propio() else davinci_virtual.quitar(motor)
    return os.environ["TRAILER_EDITOR"]


def corto(e):
    """Cómo se le dice a un editor detectado: «DaVinci Studio 21.2», «DaVinci gratis 21.2», «Premiere 26.5»."""
    if not e:
        return "Sin editor"
    nombre = {"davinci_studio": "DaVinci Studio", "davinci": "DaVinci gratis" if e.get("seguro") else "DaVinci",
              "premiere": "Premiere"}[e["id"]]
    return ("%s %s" % (nombre, ".".join(e.get("version", "").split(".")[:2]))).strip()


# --------------------------------------------------------------------------------------------------- los archivos
def lineas_de(evento):
    """[(etiqueta, ruta)] de las líneas neutras de ese evento (docs/LINEA.md), las cortas primero."""
    d = os.path.join(rutas.DATOS, CARPETA_LINEAS, rutas.limpiar_nombre(evento))
    sal = []
    for r in glob.glob(os.path.join(glob.escape(d), "*.json")):
        try:
            with open(r, encoding="utf-8") as f:
                cuadros = int(json.load(f).get("cuadros") or 0)
        except (OSError, ValueError):
            continue
        sal.append((cuadros, os.path.splitext(os.path.basename(r))[0], r))
    return [(n, r) for _c, n, r in sorted(sal)]


def carpeta(evento):
    """Donde quedan los archivos para editar: por dentro, junto a los proyectos de DaVinci del evento."""
    return os.path.join(rutas.plantillas_evento(evento), CARPETA_SALIDA)


def preparar(evento, editor="", etiquetas=None, log=None):
    """Hace (o rehace, si la línea cambió) los archivos de cada video. editor "": para todos. Devuelve {"videos": [{"etiqueta",
    "davinci", "premiere", "avisos", "faltan"}], "carpeta"}. Tarda unos segundos por video (dibuja los textos)."""
    import exportar_linea
    para = {"premiere": ("premiere",), "davinci": ("davinci",), "davinci_studio": ("davinci",)}.get(editor, ("davinci", "premiere"))
    destino, videos = carpeta(evento), []
    for etiqueta, ruta in lineas_de(evento):
        if etiquetas and etiqueta not in etiquetas:
            continue
        ficha = os.path.join(destino, "%s.%s.json" % (exportar_linea._seguro(etiqueta), "-".join(para)))
        marca = "%s|%d" % (ruta, os.stat(ruta).st_mtime_ns)
        try:
            with open(ficha, encoding="utf-8") as f:
                hecho = json.load(f)
            if hecho.get("marca") == marca and all(os.path.isfile(hecho.get(p) or "") for p in para):
                videos.append(hecho)
                continue
        except (OSError, ValueError):
            pass
        r = exportar_linea.exportar(ruta, destino, para=para, log=log)
        r.update(etiqueta=etiqueta, marca=marca, linea=ruta)
        with open(ficha, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False)
        videos.append(r)
    sal = {"videos": videos, "carpeta": destino, "juntos": ""}
    if "premiere" in para and len(videos) > 1:         # todos en un archivo: en Premiere se importa una sola vez
        juntos = os.path.join(destino, "%s (todos los videos).xml" % exportar_linea._seguro(rutas.limpiar_nombre(evento)))
        if not os.path.isfile(juntos) or any(os.path.getmtime(v["premiere"]) > os.path.getmtime(juntos) for v in videos):
            exportar_linea.xmeml_evento(evento, [v["linea"] for v in videos], juntos)
        sal["juntos"] = juntos
    return sal


# --------------------------------------------------------------------------------------------------- abrir en el editor
def abrir(evento, editor="", etiquetas=None, log=None, lanza=True):
    """Lleva el evento a ese editor (o al que convenga). {"editor", "videos", "carpeta", "listo": ya quedó abierto y no hay
    que hacer nada más, "pasos": [lo que hace la persona, en orden], "plan_b": [los pasos si el menú de DaVinci no lo trae],
    "copiado": la ruta que va en el portapapeles, "menu": cómo se llama ese menú en SU DaVinci}. Cada paso = {"e": la escena que
    lo enseña (qml/EditorPasos.qml), "t": tres o cuatro palabras, "teclas": las que se pulsan}. RuntimeError con una frase para la
    persona si no se puede. lanza=False: todo menos abrir el programa (la ventana lo abre ella con lanzar(), para que salga
    delante)."""
    lista = instalados()
    editor = editor or conviene(lista)
    e = next((x for x in lista if x["id"] == editor), None)
    if e is None:
        raise RuntimeError("No encuentro DaVinci ni Premiere en este equipo.")
    hecho = preparar(evento, editor, etiquetas, log)
    if not hecho["videos"]:
        raise RuntimeError("Ese evento todavía no tiene videos armados.")
    sal = {"editor": e, "videos": hecho["videos"], "carpeta": hecho["carpeta"], "listo": False, "pasos": [], "plan_b": [],
           "copiado": "", "menu": []}
    ctrl = "Ctrl" if rutas.ES_WIN else "⌘"
    if editor == "davinci_studio":
        sal.update(listo=True, proyecto=traer_por_api(evento, hecho["videos"], log, lanza=lanza))
        return sal
    if editor == "davinci":
        estaba, corre = os.path.isfile(os.path.join(_carpeta_guiones(), _nombre_guion())), _corre("resolve")
        dejar_guion(evento, hecho["videos"])
        if corre and not estaba:                       # el menú se arma al abrir: la primera vez hay que reabrirlo
            sal["pasos"].append({"e": "reabre", "t": "Cierra y abre DaVinci"})
        if not (corre and estaba):
            sal["pasos"].append({"e": "proyecto", "t": "Abre un proyecto"})
        sal["pasos"].append({"e": "menu", "t": "Traer mi evento"})
        sal["menu"] = ["Espacio de trabajo", "Scripts"] if idioma_davinci() == "es" else ["Workspace", "Scripts"]
        sal["plan_b"] = [{"e": "teclas", "t": "Importar línea", "teclas": [ctrl, "Mayús" if rutas.ES_WIN else "⇧", "I"]},
                         {"e": "pega", "t": "Pega y abre", "teclas": [ctrl, "V"]}]
        sal["copiado"] = hecho["videos"][0]["davinci"]
    else:
        sal["copiado"] = hecho.get("juntos") or hecho["videos"][0]["premiere"]
        sal["pasos"] = [{"e": "proyecto", "t": "Abre un proyecto"}, {"e": "teclas", "t": "Importar", "teclas": [ctrl, "I"]},
                        {"e": "pega", "t": "Pega y abre", "teclas": [ctrl, "V"]}, {"e": "secuencia", "t": "Doble clic"}]
    if lanza:
        lanzar(e)
    return sal


def lanzar(e):
    """Abre ese editor (uno de instalados()) como si la persona lo abriera: sigue abierto al cerrar el programa."""
    if e["id"] == "premiere" or not _corre("resolve"):
        _lanzar(e["ruta"])


def idioma_davinci():
    """El idioma de SU DaVinci («es», «en»…), para nombrar el menú como él lo ve. "" si no se sabe."""
    if rutas.ES_WIN:
        d = os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Preferences")
    else:
        d = os.path.expanduser("~/Library/Preferences/Blackmagic Design/DaVinci Resolve")
    try:
        with open(os.path.join(d, "config.user.xml"), encoding="utf-8", errors="replace") as f:
            m = re.search(r"<Language>\s*([A-Za-z]{2})", f.read(1 << 20))
        return m.group(1).lower() if m else ""
    except OSError:
        return ""


def _corre(nombre):
    try:
        import psutil
        return any(nombre in str(p.info["name"] or "").lower() for p in psutil.process_iter(["name"]))
    except Exception:
        return False


def _lanzar(ruta):
    if rutas.ES_WIN:                                   # fuera del tope de procesador de quien lo abre, si Windows lo deja
        for suelto in (0x01000000 | 0x00000008, 0x00000008):
            try:
                subprocess.Popen([ruta], cwd=os.path.dirname(ruta), env=rutas.entorno_limpio(), creationflags=suelto)
                return
            except OSError:
                if suelto == 0x00000008:
                    raise
    else:
        subprocess.Popen(["open", "-a", ruta], env=rutas.entorno_limpio())


# ------------------------------------------------------------------------------------------- DaVinci: lo mismo, dos caminos
def _carpeta_guiones():
    """La carpeta de guiones de ESTE usuario (sin permisos de administrador)."""
    if rutas.ES_WIN:
        b = os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support")
    else:
        casa = os.path.expanduser("~/Library")
        tienda = os.path.join(casa, "Containers", "com.blackmagic-design.DaVinciResolveLite", "Data", "Library")
        b = os.path.join(tienda if os.path.isdir(tienda) else casa, "Application Support", "Blackmagic Design", "DaVinci Resolve")
    return os.path.join(b, "Fusion", "Scripts", "Utility")


def dejar_guion(evento, videos):
    """El guion del menú de DaVinci con ESTE evento dentro (el gratis no deja leer archivos desde un guion: todo va en él).
    El menú se arma al abrir DaVinci; con él ya abierto y sin el guion de antes, hay que reabrirlo. Devuelve su ruta."""
    d = _carpeta_guiones()
    os.makedirs(d, exist_ok=True)
    ruta = os.path.join(d, _nombre_guion())
    for otro in {GUION, GUION_EN} - {_nombre_guion()}:     # (si se cambió de idioma, uno solo en el menú)
        try:
            os.remove(os.path.join(d, otro))
        except OSError:
            pass
    with open(ruta + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(guion_lua(evento, videos))
    os.replace(ruta + ".tmp", ruta)
    return ruta


def quitar_guion():
    try:
        os.remove(os.path.join(_carpeta_guiones(), _nombre_guion()))
    except OSError:
        pass


def _nombre_guion():
    try:
        import i18n
        return GUION_EN if i18n.ingles() else GUION
    except Exception:
        return GUION


def _lua(s):
    """Un texto de Python como texto de Lua: [==[…]==], sin escapar nada (rutas con «\\», comillas y emojis)."""
    s = str(s)
    n = 1
    while "]" + "=" * n + "]" in s or s.endswith("]" + "=" * n):
        n += 1
    return "[%s[%s]%s]" % ("=" * n, s, "=" * n)


def _datos(videos):
    """[(nombre, archivo, fps, ancho, alto, [marcas])] de cada video, de su línea neutra."""
    sal = []
    for v in videos:
        with open(v["linea"], encoding="utf-8") as f:
            x = json.load(f)
        sal.append((str(x["nombre"]), v["davinci"], float(x["fps"]), int(x["ancho"]), int(x["alto"])))
    return sal


def _fps_txt(f):
    return ("%.3f" % f).rstrip("0").rstrip(".")


LUA = r"""-- Tráiler automático: trae el evento a un proyecto NUEVO de DaVinci (no toca ninguno de los tuyos).
-- Este archivo lo escribe el programa cada vez que pulsas «Editar en DaVinci».
local EVENTO = @EVENTO@
local VIDEOS = {
@VIDEOS@}
local PROXIES = {
@PROXIES@}
local r = resolve or (app and app.GetResolve and app:GetResolve()) or (fusion and fusion.GetResolve and fusion:GetResolve())
if not r and bmd and bmd.scriptapp then r = bmd.scriptapp("Resolve") end
if not r and Resolve then r = Resolve() end
if not r then print("DaVinci no dejó entrar al guion: usa Archivo > Importar > Línea de tiempo") return end
local pm = r:GetProjectManager()
local function proyecto(nombre)
  local p = pm:GetCurrentProject()
  if p and p:GetName() == nombre then return p end
  return pm:LoadProject(nombre) or pm:CreateProject(nombre)
end
local p = proyecto(EVENTO)
if not p then print("No se pudo crear el proyecto " .. EVENTO) return end
local ya = {}
for i = 1, (p:GetTimelineCount() or 0) do
  local t = p:GetTimelineByIndex(i)
  if t then ya[t:GetName()] = true end
end
local mp, primera = p:GetMediaPool(), nil
for i, v in ipairs(VIDEOS) do
  if (p:GetTimelineCount() or 0) == 0 then
    p:SetSetting("timelineFrameRate", v.fps)
    p:SetSetting("timelineResolutionWidth", v.ancho)
    p:SetSetting("timelineResolutionHeight", v.alto)
  end
  local nombre, n = v.nombre, 2
  while ya[nombre] do nombre = v.nombre .. " (" .. n .. ")"; n = n + 1 end   -- lo que ya editaste no se pisa
  local t = mp:ImportTimelineFromFile(v.archivo, {timelineName = nombre, importSourceClips = true, setProjectSettings = false})
  if t then
    ya[nombre] = true
    if t:GetSetting("timelineResolutionWidth") ~= v.ancho then
      t:SetSetting("useCustomSettings", "1")
      t:SetSetting("timelineResolutionWidth", v.ancho)
      t:SetSetting("timelineResolutionHeight", v.alto)
    end
    primera = primera or t
  else                                            -- (el gratis calla los «print»: se ve en el Media Pool)
    mp:AddSubFolder(mp:GetRootFolder(), "NO ENTRÓ " .. v.nombre .. " (usa Archivo > Importar)")
  end
end
local function enlazar(carpeta)                    -- los proxies ya hechos: editar va ligero, el render sale del original
  for _, c in ipairs(carpeta:GetClipList() or {}) do
    local proxy = PROXIES[c:GetClipProperty("File Path") or ""]
    if proxy then c:LinkProxyMedia(proxy) end
  end
  for _, s in ipairs(carpeta:GetSubFolderList() or {}) do enlazar(s) end
end
if next(PROXIES) then enlazar(mp:GetRootFolder()) end
if primera then p:SetCurrentTimeline(primera) end
pm:SaveProject()
r:OpenPage("edit")
"""


def guion_lua(evento, videos):
    """Sin io, os ni require: es lo que deja correr DaVinci gratis desde la 21.1."""
    filas = "".join("  {nombre = %s, archivo = %s, fps = %s, ancho = %s, alto = %s},\n" % (
        _lua(n), _lua(a), _lua(_fps_txt(f)), _lua(w), _lua(h)) for n, a, f, w, h in _datos(videos))
    px = "".join("  [ %s ] = %s,\n" % (_lua(a), _lua(b)) for a, b in sorted(proxies_de(videos).items()))
    return LUA.replace("@EVENTO@", _lua(nombre_proyecto(evento))).replace("@VIDEOS@", filas).replace("@PROXIES@", px)


def proxies_de(videos):
    """{toma: su proxy} de las tomas de esas líneas que ya lo tienen hecho."""
    try:
        if not rutas.proxies_activos():
            return {}
        import editable
        sal = {}
        for v in videos:
            with open(v["linea"], encoding="utf-8") as f:
                for c in json.load(f).get("clips") or ():
                    r = c.get("ruta") or ""
                    if r and r not in sal and c.get("tipo") == "video":
                        p = editable.ruta_proxy(r)
                        if p and os.path.isfile(p):
                            sal[r] = p
        return sal
    except Exception:
        return {}                                      # sin proxies se edita igual, con las tomas originales


def nombre_proyecto(evento):
    """Aparte del que arma el programa en Studio («<EVENTO>»): el de editar a mano nunca lo pisa."""
    return "%s - EDITAR" % rutas.limpiar_nombre(evento)


def traer_por_api(evento, videos, log=None, resolve=None, lanza=True):
    """Lo mismo que el guion, desde fuera (solo Studio). Abre DaVinci si hace falta. Devuelve el nombre del proyecto."""
    r = resolve or _conectar(lanza=lanza)
    pm = r.GetProjectManager()
    nombre = nombre_proyecto(evento)
    p = pm.GetCurrentProject()
    if p is None or p.GetName() != nombre:
        p = pm.LoadProject(nombre) or pm.CreateProject(nombre)
    if p is None or p.GetName() != nombre:
        raise RuntimeError("DaVinci no dejó crear el proyecto «%s»." % nombre)
    ya = {p.GetTimelineByIndex(i).GetName() for i in range(1, int(p.GetTimelineCount() or 0) + 1)}
    mp, primera, fallos = p.GetMediaPool(), None, []
    for n, archivo, f, w, h in _datos(videos):
        if not p.GetTimelineCount():
            for k, v in (("timelineFrameRate", _fps_txt(f)), ("timelineResolutionWidth", str(w)), ("timelineResolutionHeight", str(h))):
                p.SetSetting(k, v)
        libre, i = n, 2
        while libre in ya:
            libre, i = "%s (%d)" % (n, i), i + 1
        t = mp.ImportTimelineFromFile(archivo, {"timelineName": libre, "importSourceClips": True, "setProjectSettings": False})
        if not t:
            fallos.append(n)
            continue
        ya.add(libre)
        if str(t.GetSetting("timelineResolutionWidth")) != str(w):
            for k, v in (("useCustomSettings", "1"), ("timelineResolutionWidth", str(w)), ("timelineResolutionHeight", str(h))):
                t.SetSetting(k, v)
        primera = primera or t
    if primera is None:
        raise RuntimeError("DaVinci no pudo abrir ninguna línea del evento.")
    proxies = proxies_de(videos)

    def enlazar(carpeta):
        for c in carpeta.GetClipList() or []:
            if (c.GetClipProperty("File Path") or "") in proxies:
                c.LinkProxyMedia(proxies[c.GetClipProperty("File Path")])
        for s in carpeta.GetSubFolderList() or []:
            enlazar(s)
    if proxies:
        enlazar(mp.GetRootFolder())
    p.SetCurrentTimeline(primera)
    pm.SaveProject()
    r.OpenPage("edit")
    if fallos and log:
        log("Aviso: DaVinci no abrió: %s" % ", ".join(fallos))
    return nombre


_API = {}


def _api():
    """La conexión de DaVinci (fusionscript), cargada aparte: armando sin DaVinci, «DaVinciResolveScript» es el de mentira
    (davinci_virtual). Lo mismo que hace motor._dvr para el programa instalado."""
    if "m" not in _API:
        import importlib.machinery
        import importlib.util
        lib = os.environ.get("RESOLVE_SCRIPT_LIB") or rutas.SCRIPT_LIB
        if not os.path.exists(lib):
            lib = rutas.buscar_davinci() or lib
        if not os.path.exists(lib):
            raise RuntimeError("No encuentro DaVinci en este equipo.")
        if rutas.CONGELADO:                            # fusionscript busca python3.dll aquí y sus DLL junto a él
            os.environ.setdefault("PYTHON3HOME", rutas.PROGRAMA)
            if rutas.ES_WIN:
                os.add_dll_directory(os.path.dirname(lib))
        cargador = importlib.machinery.ExtensionFileLoader("fusionscript", lib)
        spec = importlib.util.spec_from_file_location("fusionscript", lib, loader=cargador)
        m = importlib.util.module_from_spec(spec)
        cargador.exec_module(m)
        _API["m"] = m
    return _API["m"]


def _conectar(espera=300, lanza=True):
    """El DaVinci Studio abierto (o lo abre a la vista) ya con un proyecto cargado. RuntimeError si no contesta."""
    api = _api()
    r = api.scriptapp("Resolve")
    if r is not None:
        return r
    if lanza and not _corre("resolve"):
        _lanzar(rutas.RESOLVE_APP)
    t0 = time.time()
    while time.time() - t0 < espera:
        time.sleep(2)
        r = api.scriptapp("Resolve")
        try:
            if r is not None and r.GetProjectManager().GetCurrentProject() is not None:
                return r
        except Exception:
            pass
    raise RuntimeError("DaVinci no contesta. Ábrelo y vuelve a pulsar «Editar».")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for _e in instalados() or [{"nombre": "Ningún editor instalado", "version": "", "ruta": "", "id": ""}]:
        print("%-24s %-10s %-16s %s" % (_e["nombre"], _e["version"], _e["id"], _e["ruta"]))
    print("conviene:", conviene() or "ninguno (el video sale igual)")

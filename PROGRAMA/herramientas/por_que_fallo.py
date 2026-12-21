# -*- coding: utf-8 -*-
"""
por_que_fallo.py - (2-dic) Por qué DaVinci dio «Failed» en un render, en pocas líneas (sin leer registros a mano).

Lee el final del registro de DaVinci (ResolveDebug.txt): cada «Render Error» (tarea N y el timecode) con los errores de
Fusion que lo causaron justo antes (herramienta y motivo, letras que faltan) y una pista de qué hacer. La tarea N se
cruza con «Renderizando N timelines: …» del registro del programa para decir de qué video es; si DaVinci tiene abierta
esa línea, dice qué clips hay en ese timecode (sin cambiar de proyecto ni de línea).

    python PROGRAMA/herramientas/por_que_fallo.py [minutos]      (por defecto, los fallos de las últimas 3 horas)

VISTO el 2-dic: «KFS cannot get Parameter for Fotogramas clave» = un título del pack más corto que su animación;
«Could not find font: Lato: Regular» = una letra que no está en el equipo (packs.arreglar_titulos arregla ambos).
"""
import datetime
import os
import re
import sys

PISTAS = [
    (r"Could not find font", "falta una letra en el equipo: packs.arreglar_titulos la cambia por otro estilo de su "
                             "familia antes del render; o instalarla"),
    (r"KFS cannot get Parameter|KeyStretcher", "título del pack más corto que su animación (KeyStretcher): desde "
                                               "la mejora 2507 packs.utilizable no lo pone en un clip más corto; "
                                               "alargar el rango NO basta"),
    (r"NVENC|codec cannot be initialized|Nvidia codec", "el codificador de la tarjeta no abre: reiniciar DaVinci "
                                                        "(renderizar ya lo hace) y mirar la memoria de video"),
    (r"Media Offline|offline", "un clip sin su archivo: reenlazar (motor.reenlazar)"),
    (r"out of memory|GPU memory|memoria", "memoria de video llena: vision_ia.soltar_gpu / cerrar lo que use la tarjeta"),
]


def _registro_davinci():
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support", "logs",
                            "ResolveDebug.txt")
    return os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/logs/ResolveDebug.txt")


def _cola(ruta, tope=4_000_000):
    with open(ruta, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - tope))
        return f.read().decode("utf-8", "replace").splitlines()


_LINEA = re.compile(r"\|\s*([\w.]+)\s*\|\s*(\w+)\s*\|\s*(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+\s*\|\s*(.*)$")


def _lineas_programa():
    """[(hora, [líneas renderizadas en orden])] de «Renderizando N timelines: A, B» del registro del programa."""
    base = os.environ.get("TRAILER_DATOS") or (
        os.path.expanduser("~/Library/Application Support/TrailerAutomatico") if sys.platform == "darwin"   # (4-dic) Mac
        else os.path.join(os.environ.get("LOCALAPPDATA", ""), "TrailerAutomatico"))
    ruta = os.path.join(base, "registro", "registro.log")
    out = []
    try:
        for l in _cola(ruta, 3_000_000):
            m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d).*Renderizando \d+ timelines: (.*)$", l)
            if m:
                out.append((datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"),
                            [x.strip() for x in m.group(2).split(", ") if x.strip()]))
    except OSError:
        pass
    return out


def _clips_en(nombre_linea, tc):
    """Qué hay en ese timecode de la línea, si DaVinci la tiene en el proyecto abierto (solo mira)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import davinci_abierto
        _r, p, _tl = davinci_abierto.conectar()
    except Exception as ex:
        return ["  (DaVinci: %s)" % ex]
    tl = next((p.GetTimelineByIndex(i) for i in range(1, int(p.GetTimelineCount() or 0) + 1)
               if p.GetTimelineByIndex(i).GetName() == nombre_linea), None)
    if tl is None:
        return ["  (esa línea no está en el proyecto abierto «%s»)" % p.GetName()]
    fps = float(tl.GetSetting("timelineFrameRate") or 24)
    h, m, s, c = (int(x) for x in tc.split(":"))
    cuadro = int(round(((h * 60 + m) * 60 + s) * fps)) + c
    out = []
    for pista in range(1, int(tl.GetTrackCount("video") or 0) + 1):
        for it in tl.GetItemListInTrack("video", pista) or []:
            if it.GetStart() <= cuadro < it.GetEnd():
                comps = it.GetFusionCompNameList() or []
                out.append("  V%d «%s» (cuadro %d de %d%s)" % (pista, it.GetName(), cuadro - it.GetStart(),
                                                              it.GetDuration(), ", con Fusion" if comps else ""))
    return out or ["  (ningún clip en ese timecode)"]


def _sin_render_error(eventos, minutos):
    """(21-dic, VISTO: el VIDEO DRON quedó «Failed» al 95 % y el registro NO tenía «Render Error», solo cientos de
    «KFS cannot get Parameter … at time 110»: la herramienta decía «ningún fallo») Sin «Render Error», los ERROR de
    DaVinci que casan con una pista conocida, agrupados, con su hora y su pista."""
    causas, horas = {}, {}
    for t, quien, nivel, txt in eventos:
        if nivel != "ERROR" or quien == "GPU.SingleBoardMgr" or not any(re.search(p, txt, re.I) for p, _ in PISTAS):
            continue
        clave = re.sub(r"at time \d+", "at time N", txt)[:150]
        causas[clave] = causas.get(clave, 0) + 1
        horas.setdefault(clave, [t, t])[1] = t
    if not causas:
        return "Ningún «Render Error» de DaVinci en los últimos %d min." % minutos
    filas = ["Ningún «Render Error» en los últimos %d min, pero DaVinci anotó errores que hacen fallar un render:" % minutos]
    for c, n in sorted(causas.items(), key=lambda x: -x[1])[:6]:
        a, b = horas[c]
        filas.append("  %4d× %s–%s  %s" % (n, a.strftime("%H:%M:%S"), b.strftime("%H:%M:%S"), c))
    todo = " ".join(causas)
    for p in [p for pat, p in PISTAS if re.search(pat, todo, re.I)][:2]:
        filas.append("  → %s" % p)
    return "\n".join(filas)


def _registros_davinci(desde):
    """(21-dic) DaVinci empieza un ResolveDebug.txt nuevo cada vez que abre, pero guarda los de antes en
    logs/LogArchive/ResolveDebug_N.txt (VISTO: el 1, el más nuevo): los archivados tocados desde `desde`, del más viejo
    al más nuevo, y al final el de ahora. Así un render que falló antes de reabrir DaVinci (el armado lo reinicia al
    fallar) también se explica."""
    actual = _registro_davinci()
    archivo = os.path.join(os.path.dirname(actual), "LogArchive")
    viejos = []
    try:
        for n in os.listdir(archivo):
            if re.match(r"ResolveDebug_\d+\.txt$", n, re.I):
                r = os.path.join(archivo, n)
                if datetime.datetime.fromtimestamp(os.path.getmtime(r)) >= desde:
                    viejos.append(r)
    except OSError:
        pass
    viejos.sort(key=os.path.getmtime)
    return viejos + [actual]


def explicar(minutos=180, ruta=None):
    """Los fallos de render de los últimos `minutos` en el registro de DaVinci (el de ahora y los archivados) o en
    `ruta` (otro ResolveDebug, para pruebas)."""
    desde = datetime.datetime.now() - datetime.timedelta(minutes=minutos)
    lineas, leidos = [], 0
    for r in ([ruta] if ruta else _registros_davinci(desde)):
        try:
            lineas += _cola(r)
            leidos += 1
        except OSError as ex:
            if ruta:
                return "No se pudo leer el registro de DaVinci (%s)" % ex
    if not leidos:
        return "No se pudo leer el registro de DaVinci (%s)" % _registro_davinci()
    eventos = []                              # (hora, quién, nivel, texto)
    for l in lineas:
        m = _LINEA.search(l)
        if not m:
            continue
        try:
            t = datetime.datetime.strptime(m.group(3), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if t >= desde:
            eventos.append((t, m.group(1), m.group(2), m.group(4).strip()))
    fallos = [(i, e) for i, e in enumerate(eventos) if "Render Error" in e[3]]
    if not fallos:
        return _sin_render_error(eventos, minutos)
    renders = _lineas_programa()
    filas = []
    for i, (t, _q, _n, texto) in fallos:
        tarea = re.search(r"(?:tarea de renderizaci\S*|render job|Job)\s*(\d+)", texto, re.I)
        tc = re.search(r"(\d\d:\d\d:\d\d:\d\d)", texto)
        motivo = re.search(r"error string:\s*(.*)$", texto)
        filas.append("%s  Render Error%s%s: %s" % (t.strftime("%H:%M:%S"), " tarea %s" % tarea.group(1) if tarea else "",
                                                   " en %s" % tc.group(1) if tc else "",
                                                   (motivo.group(1) if motivo else texto)[:160]))
        linea = None
        if tarea:
            antes = [r for r in renders if r[0] <= t]
            if antes and int(tarea.group(1)) <= len(antes[-1][1]):
                linea = antes[-1][1][int(tarea.group(1)) - 1]
                filas.append("  video: %s (tarea %s de «Renderizando…» de las %s)" % (
                    linea, tarea.group(1), antes[-1][0].strftime("%H:%M:%S")))
        causas = {}
        for t2, quien, nivel, txt in eventos[max(0, i - 3000):i]:
            if nivel != "ERROR" or quien == "GPU.SingleBoardMgr" or (t - t2).total_seconds() > 60:
                continue
            clave = re.sub(r"at time \d+", "at time N", txt)[:150]
            causas[clave] = causas.get(clave, 0) + 1
        for c, n in sorted(causas.items(), key=lambda x: -x[1])[:6]:
            filas.append("  %4d× %s" % (n, c))
        todo = " ".join(causas) + " " + texto
        pistas = [p for pat, p in PISTAS if re.search(pat, todo, re.I)]
        for p in pistas[:2]:
            filas.append("  → %s" % p)
        if linea and tc:
            filas += _clips_en(linea, tc.group(1))
    return "\n".join(filas)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    otro = args[args.index("--registro") + 1] if "--registro" in args else None      # otro ResolveDebug (pruebas)
    mins = next((int(a) for a in args if a.isdigit()), 180)
    print(explicar(mins, otro))

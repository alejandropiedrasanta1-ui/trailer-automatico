# -*- coding: utf-8 -*-
"""
verificar_pendientes.py - (5-dic, mejora 48, la persona: «aplica todo») Tras un armado real, revisa SOLO lo que se puede
medir de los pendientes (`mapa id=pendientes`) sin abrir DaVinci ni mirar videos a mano:

  - música hasta el final (pendiente «Horizontal 3»): silencio en los últimos segundos de cada video terminado
  - ningún cuadro negro al empezar ni al terminar (regla de entrega)
  - -14 LUFS (con --lufs: mide el video entero, más lento)
  - en el registro: «La ventana se trabó», avisos del vigía (DaVinci sin contestar, armado sin señales), Gemma sin
    respuesta y etapas más lentas que de costumbre
  - copias «.escribiendo» que quedaron junto al material

Uso:  python PROGRAMA/herramientas/verificar_pendientes.py [EVENTO] [--lufs] [--horas 24]
Sin EVENTO: los EVENTO TERMINADO del Escritorio cambiados en las últimas --horas. Solo lee: no cambia nada.
"""
import os
import re
import sys
import glob
import time
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
import rutas  # noqa: E402

COLA_S = 4.0            # segundos del final que se revisan
SILENCIO_DB = -45       # más bajo que esto es silencio
SILENCIO_FINAL_S = 1.5  # silencio al final mayor que esto: la música no llegó
NEGRO_S = 0.08          # un cuadro negro a 24 c/s dura 0,042 s: dos seguidos ya cuentan


def _ff(args, timeout=600):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats"] + args + ["-f", "null", "-"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=getattr(rutas, "SIN_VENTANA", 0))
    return r.stderr or ""


def _duracion(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                       capture_output=True, text=True, creationflags=getattr(rutas, "SIN_VENTANA", 0))
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def revisar_video(ruta, lufs=False):
    """[(bien, texto)] de un video terminado."""
    out, dur = [], _duracion(ruta)
    if dur <= 0:
        return [(False, "no se pudo leer")]
    desde = max(0.0, dur - COLA_S)
    e = _ff(["-ss", "%.2f" % desde, "-i", ruta, "-vn", "-af", "silencedetect=n=%ddB:d=0.3" % SILENCIO_DB])
    inicios = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", e)]
    fin = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", e)]
    if inicios and len(fin) < len(inicios):                  # un silencio que no acaba: llega hasta el final
        callado = COLA_S - inicios[-1]
        out.append((callado <= SILENCIO_FINAL_S, "los últimos %.1f s sin sonido%s" % (
            callado, "" if callado <= SILENCIO_FINAL_S else ": la música no llega al final")))
    else:
        out.append((True, "suena hasta el final"))
    # la regla: ni fundido desde negro al empezar ni hacia negro al terminar. Un negro a media intro (la franja que se
    # abre con el crédito) es del diseño: solo cuenta el que TOCA el primer o el último cuadro
    tramo = min(3.0, dur)
    for nombre, args, toca in (("al empezar", ["-t", "%.2f" % tramo, "-i", ruta], lambda a, b: a <= 0.05),
                               ("al terminar", ["-ss", "%.2f" % max(0, dur - tramo), "-i", ruta],
                                lambda a, b: b >= tramo - 0.1)):
        e = _ff(args + ["-an", "-vf", "format=yuv420p,blackdetect=d=%.2f:pix_th=0.06" % NEGRO_S])
        negros = ["%.2f" % (float(b) - float(a)) for a, b in
                  re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", e) if toca(float(a), float(b))]
        # al terminar, el fundido a negro de la última toma de la fiesta ES la regla de efectos: solo dato
        out.append((not negros or nombre == "al terminar", "negro %s: %s s" % (nombre, ", ".join(negros)) if negros
                    else "sin negro %s" % nombre))
    if lufs:
        e = _ff(["-i", ruta, "-vn", "-af", "ebur128=framelog=quiet"], timeout=1800)
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", e)
        if m:
            v = float(m[-1])
            out.append((abs(v + 14) <= 1.0, "%.1f LUFS (pide -14)" % v))
    return out


def videos(evento, horas):
    esc = rutas._escritorio()
    if evento:
        carpetas = [os.path.join(esc, rutas.PREFIJO_TERMINADO + evento)]
    else:
        lim = time.time() - horas * 3600
        carpetas = [c for c in glob.glob(os.path.join(esc, rutas.PREFIJO_TERMINADO + "*")) if os.path.getmtime(c) >= lim]
    out = []
    for c in carpetas:
        for sub in ("", "*"):                     # (mejora 2506) y dentro de 1 TRAILERS, 2 VERTICALES…
            out += sorted(glob.glob(os.path.join(c, "VIDEO TERMINADO", sub, "*.mov")) +
                          glob.glob(os.path.join(c, "VIDEO TERMINADO", sub, "*.mp4")))
    return out


AVISOS = (("La ventana se trabó", "ventana trabada"), ("VIGIA: DaVinci no contestó", "vigía: DaVinci tardó y volvió"),
          ("sin dar señales", "armado sin señales"), ("DaVinci no contestó en", "DaVinci sin contestar"),
          ("la IA local no contestó", "IA local sin contestar"), ("más lentas que de costumbre", "etapa lenta"),
          (re.compile(r"[Rr]ender.*Failed|Failed \d+ ?%"), "render «Failed»"))


def registro(horas):
    import registro as reg
    lim = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - horas * 3600))
    cuenta = {}
    for p in reg.archivos():
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                for l in f:
                    if l[:19] < lim:
                        continue
                    for clave, nombre in AVISOS:
                        if (clave.search(l) if hasattr(clave, "search") else clave in l):
                            cuenta.setdefault(nombre, []).append(l.strip()[:160])
        except OSError:
            pass
    return cuenta


def escribiendo():
    """Copias «.escribiendo» junto al material del evento de trabajo (metadatos que fallaron)."""
    base = getattr(rutas, "BASE", "")
    return glob.glob(os.path.join(base, "**", "*.escribiendo"), recursive=True) if base and os.path.isdir(base) else []


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    lufs = "--lufs" in sys.argv
    horas = 24.0
    if "--horas" in sys.argv:
        horas = float(sys.argv[sys.argv.index("--horas") + 1])
        args = [a for a in args if a != sys.argv[sys.argv.index("--horas") + 1]]
    malos = 0
    vs = videos(args[0] if args else "", horas)
    print("== Videos terminados (%d)" % len(vs))
    for v in vs:
        res = revisar_video(v, lufs)
        mal = [t for ok, t in res if not ok]
        malos += len(mal)
        print("%s %s%s" % ("MAL" if mal else " ok", os.path.basename(v), (": " + "; ".join(mal)) if mal else ""))
    print("== Registro (últimas %.0f h)" % horas)
    c = registro(horas)
    if not c:
        print(" ok sin trabones, avisos del vigía ni IA sin contestar")
    for nombre, lineas in c.items():
        print("  %s: %d (última: %s)" % (nombre, len(lineas), lineas[-1]))
    e = escribiendo()
    print("== Copias .escribiendo: %d%s" % (len(e), (" (" + ", ".join(os.path.basename(x) for x in e[:3]) + ")") if e else ""))
    return 1 if malos or e else 0


if __name__ == "__main__":
    sys.exit(main())

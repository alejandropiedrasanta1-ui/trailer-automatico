"""(5-dic, la persona: «los videos armados, que con doble clic me deje verlos sin esperar a que terminen»)
Vista previa de una línea ya armada, antes del render.

anotar(tl, nombre): al terminar de armar una línea (con la línea activa y asentada), SOLO LEE de DaVinci qué toma va en
cada momento (la de más arriba que se ve) y el audio, y lo guarda en DATOS/vistas_previas/<etiqueta>.json.
hacer(etq): con ffmpeg, un MP4 liviano (540 de alto, sin color ni títulos: las tomas, sus tiempos y la música), por
debajo de lo normal y con pocos hilos para no frenar el armado. Se guarda y se reusa mientras la línea no cambie."""
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

import rutas

ALTO = 540                     # alto de la vista previa (la horizontal 960x540; la vertical 540x960)
HILOS = 3                      # segmentos a la vez (cada ffmpeg con 2 hilos): el armado sigue primero
FOTOS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".webp")
# BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW; (5-dic) en Mac 0: subprocess no admite creationflags fuera de
# Windows (ValueError) y la vista previa fallaba siempre
BAJA = (0x00004000 | 0x08000000) if os.name == "nt" else 0


def _carpeta():
    c = os.path.join(rutas.DATOS, "vistas_previas")
    os.makedirs(c, exist_ok=True)
    return c


def _seguro(etq):
    return "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in str(etq)).strip() or "linea"


def ruta_json(etq):
    return os.path.join(_carpeta(), _seguro(etq) + ".json")


def ruta_mp4(etq):
    return os.path.join(_carpeta(), _seguro(etq) + ".mp4")


def hay(etq):
    return os.path.isfile(ruta_json(etq))


def _num(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def _items(tl, tipo, fps, st):
    out = []
    for n in range(1, int(tl.GetTrackCount(tipo) or 0) + 1):
        try:
            if tl.GetIsTrackEnabled(tipo, n) is False:
                continue
        except Exception:
            pass
        for it in tl.GetItemListInTrack(tipo, n) or []:
            try:
                mpi = it.GetMediaPoolItem()
                ruta = mpi.GetClipProperty("File Path") if mpi else ""
                if not ruta or not os.path.isfile(ruta):
                    continue
                t0 = (it.GetStart() - st) / fps
                t1 = (it.GetEnd() - st) / fps
                if t1 - t0 < 1.0 / fps:
                    continue
                cfps = _num(mpi.GetClipProperty("FPS"), fps) or fps
                s0 = _num(it.GetSourceStartTime(), 0.0)
                try:
                    sd = (it.GetSourceEndFrame() - it.GetSourceStartFrame()) / cfps
                except Exception:
                    sd = t1 - t0
                if sd <= 0:
                    sd = t1 - t0
                out.append({"pista": n, "t0": round(t0, 3), "t1": round(t1, 3), "ruta": ruta,
                            "src": round(max(0.0, s0), 3), "src_dur": round(sd, 3)})
            except Exception:
                continue
    return out


def anotar(tl, nombre, log=None):
    """Lee la línea (sin tocarla) y guarda su vista previa en JSON. Nunca falla hacia afuera."""
    try:
        fps = _num(tl.GetSetting("timelineFrameRate"), 30.0) or 30.0
        st = int(tl.GetStartFrame() or 0)
        ancho = int(_num(tl.GetSetting("timelineResolutionWidth"), 1920))
        alto = int(_num(tl.GetSetting("timelineResolutionHeight"), 1080))
        total = (int(tl.GetEndFrame() or st) - st) / fps
        datos = {"nombre": nombre, "fps": fps, "ancho": ancho, "alto": alto, "dur": round(total, 3),
                 "video": _items(tl, "video", fps, st), "audio": _items(tl, "audio", fps, st)}
        etq = rutas.etiqueta_de(nombre)
        tmp = ruta_json(etq) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
        os.replace(tmp, ruta_json(etq))
        try:                                     # la línea cambió: el MP4 de antes ya no vale
            os.remove(ruta_mp4(etq))
        except OSError:
            pass
    except Exception as ex:
        if log:
            log("Aviso: no se guardó la vista previa de %s (%s)" % (nombre, ex))


def _tramos(video, dur):
    """La línea en tramos seguidos: en cada uno, la toma de la pista más alta que se ve (o negro)."""
    cortes = sorted({0.0, dur} | {v["t0"] for v in video} | {v["t1"] for v in video})
    tramos = []
    for a, b in zip(cortes, cortes[1:]):
        if b - a < 0.02 or a >= dur:
            continue
        arriba = [v for v in video if v["t0"] <= a + 1e-3 and v["t1"] >= b - 1e-3]
        v = max(arriba, key=lambda x: x["pista"]) if arriba else None
        if tramos and tramos[-1][2] is v:
            tramos[-1] = (tramos[-1][0], b, v)
        else:
            tramos.append((a, b, v))
    return tramos


def _correr(cmd):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=600, creationflags=BAJA)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or b"").decode("utf-8", "replace")[-300:])


def hacer(etq):
    """El MP4 de la vista previa (lo hace si falta). Devuelve su ruta; RuntimeError si no se puede."""
    js, mp4 = ruta_json(etq), ruta_mp4(etq)
    if not os.path.isfile(js):
        raise RuntimeError("esa línea todavía no se armó")
    if os.path.isfile(mp4) and os.path.getmtime(mp4) >= os.path.getmtime(js):
        return mp4
    with open(js, encoding="utf-8") as f:
        d = json.load(f)
    fps = min(30.0, float(d.get("fps") or 30.0))
    vertical = int(d.get("alto") or 1080) > int(d.get("ancho") or 1920)
    w, h = (ALTO, int(ALTO * 16 / 9)) if vertical else (int(ALTO * 16 / 9), ALTO)
    w, h = w - w % 2, h - h % 2
    dur = float(d.get("dur") or 0) or max([v["t1"] for v in d.get("video") or []] or [0])
    tramos = _tramos(d.get("video") or [], dur)
    if not tramos:
        raise RuntimeError("la línea no tiene tomas")
    llenar = "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,fps=%g,format=yuv420p" % (
        w, h, w, h, fps)
    enc = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-threads", "2", "-an"]
    tmpd = tempfile.mkdtemp(prefix="vista_", dir=_carpeta())

    def uno(k):
        a, b, v = tramos[k]
        largo = b - a
        out = os.path.join(tmpd, "%04d.mp4" % k)
        if v is None:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=%dx%d:r=%g" % (w, h, fps),
                   "-t", "%.3f" % largo] + enc + [out]
        elif os.path.splitext(v["ruta"])[1].lower() in FOTOS:
            # la foto se lee UNA vez y se repite ya chica (con -loop 1 se leía en cada cuadro: 20 s por foto de 24 MB)
            vf = llenar.replace(",fps=", ",loop=loop=-1:size=1:start=0,setpts=N/%g/TB,fps=" % fps)
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", v["ruta"], "-vf", vf, "-t", "%.3f" % largo] + enc + [out]
        else:
            vel = (v["src_dur"] / max(0.04, v["t1"] - v["t0"])) or 1.0   # >1 acelerada, <1 cámara lenta
            ini = v["src"] + (a - v["t0"]) * vel
            # si la toma se acaba antes (o el corte cae al final), su último cuadro se queda hasta completar el tramo
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-hwaccel", "auto", "-ss", "%.3f" % max(0.0, ini),
                   "-t", "%.3f" % (largo * vel), "-i", v["ruta"],
                   "-vf", "setpts=PTS*%.5f,%s,tpad=stop_mode=clone:stop_duration=%.3f" % (1.0 / vel, llenar, largo),
                   "-t", "%.3f" % largo] + enc + [out]
        _correr(cmd)
        return out

    try:
        with ThreadPoolExecutor(HILOS) as ex:
            partes = list(ex.map(uno, range(len(tramos))))
        lista = os.path.join(tmpd, "lista.txt")
        with open(lista, "w", encoding="utf-8") as f:
            f.write("".join("file '%s'\n" % p.replace("\\", "/") for p in partes))
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista]
        audio = sorted(d.get("audio") or [], key=lambda x: x["t1"] - x["t0"], reverse=True)[:12]
        filtros = []
        for n, s in enumerate(audio, 1):
            cmd += ["-ss", "%.3f" % s["src"], "-t", "%.3f" % s["src_dur"], "-i", s["ruta"]]
            vel = (s["src_dur"] / max(0.04, s["t1"] - s["t0"])) or 1.0
            tempo = "atempo=%.4f," % vel if 0.5 <= vel <= 2.0 and abs(vel - 1) > 0.01 else ""
            filtros.append("[%d:a]%saresample=48000,adelay=%d:all=1[a%d]" % (n, tempo, int(s["t0"] * 1000), n))
        if audio:
            mezcla = "".join("[a%d]" % n for n in range(1, len(audio) + 1))
            filtros.append("%samix=inputs=%d:normalize=0:duration=longest[aud]" % (mezcla, len(audio)))
            cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[aud]", "-c:a", "aac", "-b:a", "128k"]
        else:
            cmd += ["-map", "0:v"]
        tmp_mp4 = mp4 + ".tmp.mp4"
        # (MEDIDO) unir con «-c copy» se cortaba tras el primer tramo (fotos y videos con parámetros distintos):
        # se recodifica una vez, a 540 es rápido
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-threads", "4",
                "-t", "%.3f" % dur, "-movflags", "+faststart", tmp_mp4]
        _correr(cmd)
        os.replace(tmp_mp4, mp4)
        return mp4
    finally:
        try:
            for x in os.listdir(tmpd):
                os.remove(os.path.join(tmpd, x))
            os.rmdir(tmpd)
        except OSError:
            pass

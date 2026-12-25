"""simular_musica.py - (3-dic, la persona: «mejora las difuminaciones entre canciones») Simula musica_propia.aplicar en
una línea de mentira (sin DaVinci; como DaVinci, lo que se pisa en una misma pista se BORRA y se avisa con «!!»), la pasa a
audio con ffmpeg (los mismos cortes, cruces y fundidos) y mide el hueco de volumen (0,5 s) en cada cambio de canción.
    TRAILER_DATOS=%LOCALAPPDATA%/TrailerAutomatico python PROGRAMA/herramientas/simular_musica.py salida.mp3 [fiesta_min]
El cierre de la boda (mejora 2021): CIERRE=<s>. Otra línea: LINEA=linea.json ([[pista, [[nombre, ini_s, fin_s], ...]], ...]) LARGO=<s> TIPO=xv|boda, fiesta_min 0.
La plantilla de 3 min (molde): MUSICA INTRO 0-14,7; MUSICA 1 «Kollen - Forza» 14-56 y 115-180; MUSICA 2 (cruce)
«Yo te extrañaré» 54-117."""
import os, sys, json, subprocess
import numpy as np
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa
import musica_propia as mp_  # noqa

F = 24
ST = 86400


class Item:
    def __init__(self, nombre, a, b, ruta=None, s0=0, k=1.0):
        self.n, self.a, self.b, self.ruta, self.s0, self.k = nombre, a, b, ruta, s0, k
        self.f = {"FadeIn": 0, "FadeOut": int(F)}

    def GetName(self): return self.n
    def GetStart(self): return self.a
    def GetEnd(self): return self.b
    def GetFades(self): return dict(self.f)
    def SetFades(self, d): self.f.update(d); return True
    def GetProperty(self, k): return None
    def SetProperty(self, k, v): return True


class TL:
    def __init__(self, pistas):
        self.nombres = [n for n, _ in pistas]
        self.items = {i + 1: [Item(nm, ST + int(a * F), ST + int(b * F)) for nm, a, b in cl] for i, (_, cl) in enumerate(pistas)}

    def GetStartFrame(self): return ST
    def GetEndFrame(self): return ST + int(float(os.environ.get('LARGO', '1800')) * F)
    def GetTrackCount(self, t): return len(self.nombres)
    def GetTrackName(self, t, i): return self.nombres[i - 1]
    def GetItemListInTrack(self, t, i): return list(self.items.get(i, []))
    def SetTrackLock(self, *a): return True

    def DeleteClips(self, xs, ripple=False):
        for i in self.items:
            self.items[i] = [x for x in self.items[i] if x not in xs]
        return True


class MPI:
    def __init__(self, r): self.r = r
    def GetClipProperty(self, k): return self.r if k == "File Path" else 24.0 if k == "FPS" else None


class MP:
    def __init__(self, tl): self.tl = tl
    def SetCurrentFolder(self, f): return True
    def ImportMedia(self, rs): return [MPI(r) for r in rs]

    def AppendToTimeline(self, ds):
        d = ds[0]
        x = Item(os.path.basename(d["mediaPoolItem"].r), d["recordFrame"], d["recordFrame"] + (d["endFrame"] - d["startFrame"]),
                 d["mediaPoolItem"].r, d["startFrame"])
        pista = self.tl.items.setdefault(d["trackIndex"], [])
        pisadas = [y for y in pista if y.a < x.b and y.b > x.a]
        if pisadas:
            print("  !! %s pisa %s en la pista %d: DaVinci la borra" % (x.n[:24], ", ".join(y.n[:24] for y in pisadas), d["trackIndex"]))
            for y in pisadas:
                pista.remove(y)
        pista.append(x)
        return [x]


class Carpeta:
    def GetClipList(self): return []


fiesta_min = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
tl = TL(json.loads(Path(os.environ["LINEA"]).read_text(encoding="utf-8"))) if os.environ.get("LINEA") else TL([("MUSICA INTRO", [("01 INTRO.mp3", 0, 15)]),
         ("MUSICA 1", [("04 EPICA A.mp3", 15, 300), ("02 ROMANTICA B.mp3", 900, 1400)]),
         ("MUSICA 2", [("02 ROMANTICA A.mp3", 300, 900), ("03 FIESTA A.mp3", 1400, 1800)]),
         ("MUSICA 3", [])])
n = mp_.aplicar(tl, MP(tl), Carpeta(), F, os.environ.get("TIPO", "boda"), print, None,
                ((int(fiesta_min * 60 * F), "fiesta") + ((int(float(os.environ["CIERRE"]) * F),) if os.environ.get("CIERRE")
                                                          else ())) if fiesta_min > 0 else None)   # (mejora 2021) CIERRE=<s>
puestos = sorted([(x.a, i, x) for i, xs in tl.items.items() for x in xs if x.ruta], key=lambda t: t[0])
print("canciones puestas:", len(puestos))
for a, i, x in puestos:
    print("  pista %d %6.1f-%6.1f s  %-38s desde %.1f  entra %.1f  sale %.1f" % (
        i, (x.a - ST) / F, (x.b - ST) / F, x.n[:38], x.s0 / F, x.f["FadeIn"] / F, x.f["FadeOut"] / F))
# audio: cada pista con su desde, largo, fundidos lineales y su lugar
ins, fil = [], []
for k, (a, i, x) in enumerate(puestos):
    ins += ["-i", x.ruta]
    d = (x.b - x.a) / F
    f = "[%d:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo" % (k, x.s0 / F, x.s0 / F + d)
    f += ",loudnorm=I=-16:TP=-2"     # (en DaVinci la mezcla las nivela por pista)
    if x.f["FadeIn"]:
        f += ",afade=t=in:st=0:d=%.3f" % (x.f["FadeIn"] / F)
    if x.f["FadeOut"]:
        f += ",afade=t=out:st=%.3f:d=%.3f" % (max(0, d - x.f["FadeOut"] / F), x.f["FadeOut"] / F)
    f += ",adelay=%d|%d[s%d]" % (int((x.a - ST) / F * 1000), int((x.a - ST) / F * 1000), k)
    fil.append(f)
fil.append("".join("[s%d]" % k for k in range(len(puestos))) + "amix=inputs=%d:normalize=0:dropout_transition=0[o]" % len(puestos))
sal = sys.argv[1]
r = subprocess.run(["ffmpeg", "-v", "error", "-y"] + ins + ["-filter_complex", ";".join(fil), "-map", "[o]", "-ac", "2",
                    "-ar", "48000", "-b:a", "192k", sal], capture_output=True, text=True)
if r.returncode:
    print(r.stderr[-800:])
    sys.exit(1)
# huecos: volumen (RMS cada 0,1 s) alrededor de cada cambio contra los 10 s de antes
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", sal, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout
x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
w = 4000
rms = 20 * np.log10(np.sqrt((x[:len(x) // w * w].reshape(-1, w) ** 2).mean(1)) + 1e-6)
cambios = sorted({round((a - ST) / F + 0.0, 1) for a, i, x_ in puestos[1:]})
res = []
for c in cambios:
    i0 = int(c * 2)
    antes = np.median(rms[max(0, i0 - 30):max(1, i0 - 10)])
    zona = rms[max(0, i0 - 16):i0 + 6]
    res.append((c, float(antes - zona.min()) if len(zona) else 0.0))
for c, h in res:
    print("cambio %5.1f s (%d:%02d): hueco %.1f dB" % (c, c // 60, c % 60, h))
Path(sal + ".json").write_text(json.dumps({"cambios": res}), encoding="utf-8")

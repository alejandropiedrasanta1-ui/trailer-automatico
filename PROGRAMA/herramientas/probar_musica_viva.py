# -*- coding: utf-8 -*-
"""probar_musica_viva.py - (30-dic, mejoras 3301 y 3302) La música se cruza con el sonido en vivo sin dejar hueco, y los destellos van en el tono de su
canción. Con una línea y unos sonidos de mentira: sin DaVinci, sin tarjeta y sin material. Unos segundos; sale con 1 si algo falla.

    python PROGRAMA/herramientas/probar_musica_viva.py
"""
import os
import sys
import tempfile
import types
import wave

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(PROG, c) for c in ("nucleo", "armado", "herramientas")]
Z = tempfile.mkdtemp(prefix="musica_viva_")
os.environ.update(TRAILER_DATOS=Z, TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1")
import numpy as np                                                    # noqa: E402
import brillo_afinado as ba                                           # noqa: E402
import bt_suelto                                                      # noqa: E402

bt = types.SimpleNamespace(**bt_suelto.cargar())

MAL, F = [], 24


def ver(que, bien):
    print("  %s %s" % ("bien" if bien else "MAL ", que))
    if not bien:
        MAL.append(que)


def guarda(nombre, x):
    r = os.path.join(Z, nombre)
    with wave.open(r, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return r


class Medio:
    def __init__(self, ruta):
        self.ruta = ruta

    def GetClipProperty(self, k):
        return {"FPS": str(F), "File Path": self.ruta}.get(k, "")


class Clip:
    def __init__(self, medio, ini, fin, src=0, vol=0.0):
        self.medio, self.ini, self.fin, self.src, self.p, self.f = medio, ini, fin, src, {"AudioVolume": vol}, {}
    GetStart = lambda self: self.ini
    GetEnd = lambda self: self.fin
    GetName = lambda self: os.path.basename(self.medio.ruta)
    GetMediaPoolItem = lambda self: self.medio
    GetSourceStartFrame = lambda self: self.src
    GetProperty = lambda self, k: self.p.get(k)
    GetFades = lambda self: dict(self.f)

    def SetProperty(self, k, v):
        self.p[k] = v
        return True

    def SetFades(self, f):
        self.f = dict(f)
        return True


class Linea:
    """La línea y el media pool, los dos."""
    def __init__(self, pistas):
        self.pistas = [[n, list(c)] for n, c in pistas]
    GetTrackCount = lambda self, k: len(self.pistas) if k == "audio" else 0
    GetTrackName = lambda self, k, t: self.pistas[t - 1][0]
    GetItemListInTrack = lambda self, k, t: list(self.pistas[t - 1][1])
    GetStartFrame = lambda self: 0
    GetEndFrame = lambda self: 1800 * F
    SetTrackLock = lambda self, *a: True
    ImportMedia = lambda self, rs: [Medio(r) for r in rs]

    def AddTrack(self, *a):
        self.pistas.append(["", []])
        return True

    def SetTrackName(self, k, t, n):
        self.pistas[t - 1][0] = n
        return True

    def DeleteClips(self, cs, _r):
        for p in self.pistas:
            p[1] = [c for c in p[1] if c not in cs]
        return True

    def AppendToTimeline(self, ps):
        out = []
        for p in ps:
            c = Clip(p["mediaPoolItem"], p["recordFrame"], p["recordFrame"] + p["endFrame"] - p["startFrame"], p["startFrame"])
            self.pistas[p["trackIndex"] - 1][1].append(c)
            out.append(c)
        return out


rng = np.random.default_rng(1)
habla = lambda s: 0.3 * rng.standard_normal(int(s * 8000)) * (0.6 + 0.4 * np.sin(np.arange(int(s * 8000)) / 900.0))
nada = lambda s: 0.002 * rng.standard_normal(int(s * 8000))
vivo = guarda("vivo.wav", np.concatenate([nada(2.0), habla(14.0), nada(1.5), habla(10.0), nada(2.5)]))      # callado 2 s, habla, una pausa, habla, callado 2,5 s
cancion = guarda("cancion.wav", nada(1.0))

print("== 3301: la música y el sonido en vivo")
a, b = bt._callado_en_puntas(vivo, 0.0, 30.0)
ver("sabe cuándo empieza y acaba de sonar: calla %.1f s y %.1f s" % (a, b), abs(a - 2.0) <= 0.2 and abs(b - 2.5) <= 0.3)
ver("la pausa de en medio no cuenta", bt._callado_en_puntas(vivo, 1.9, 25.6)[1] < 0.3)
ver("si no se puede leer, como estaba", bt._callado_en_puntas(os.path.join(Z, "no está.wav"), 0, 30) == (0.0, 0.0))


def baja(encendida, db):
    os.environ["TRAILER_MEJORA_3301"] = "1" if encendida else "0"
    li = Linea([("MUSICA", [Clip(Medio(cancion), 0, 100 * F, 0, -3.0)]), ("VOZ", [Clip(Medio(vivo), 40 * F, 70 * F)])])
    bt.bajar_musica(li, li, [(40 * F, 70 * F, {"papel": "vivo"})], F, db)
    bajo = [c for n, cs in li.pistas for c in cs if n == bt.PISTA_MUSICA_BAJA]
    alta = sorted((c for c in li.pistas[0][1]), key=lambda c: c.ini)
    return bajo[0].ini / F, bajo[0].fin / F, alta


ini, fin, alta = baja(False, bt.MUSICA_EN_VIVO)
ver("antes bajaba 0,7 s antes de que entrara: %.1f s" % ini, abs(ini - 39.3) < 0.1)
ini, fin, alta = baja(True, bt.MUSICA_EN_VIVO)
ver("hoy baja cuando se empieza a hablar (%.1f s) y vuelve al acabar (%.1f s)" % (ini, fin), 41.5 <= ini <= 42.1 and 67.6 <= fin <= 69.0)
ver("y la que vuelve entra ANTES de que la baja se vaya: se cruzan", alta[1].ini < fin * F and alta[0].fin > ini * F)
ver("la canción sigue en su punto a los dos lados", all(c.src == c.ini for c in alta))
ini, _f, _a = baja(True, bt.MUSICA_BAJO_VOZ)
ver("bajo una voz encima, el margen de siempre", abs(ini - 39.3) < 0.1)

print("== 3302: los destellos")
ver("en La menor solo suenan notas de La menor", {round(12 * np.log2(f / 440.0)) % 12 for f in ba.notas((9, "menor"))} == {0, 3, 7, 10})
ver("y en Do mayor, las suyas", {(round(12 * np.log2(f / 440.0)) + 9) % 12 for f in ba.notas((0, "mayor"))} == {0, 4, 7, 9})
x, y = ba.hacer((0, "mayor"), 0), ba.hacer((0, "mayor"), 1)
ver("dos seguidos no son iguales, y ninguno satura", not np.allclose(x, y) and abs(float(np.abs(x).max()) - ba.NIVEL) < 1e-6)
b0 = Medio(os.path.join(Z, "XV_BRILLO.wav"))
otra = guarda("otra.wav", nada(1.0))
li = Linea([("MUSICA", [Clip(Medio(cancion), 5 * F, 60 * F), Clip(Medio(otra), 60 * F, 120 * F)]),
            ("SFX MOMENTOS", [Clip(b0, 1 * F, 4 * F, vol=-7.0), Clip(b0, 20 * F, 23 * F), Clip(b0, 30 * F, 33 * F), Clip(b0, 80 * F, 83 * F)])])
n = ba.afinar(li, li, F, {cancion: (5, "menor"), otra: None}.get, None)
hay = sorted(li.pistas[1][1], key=lambda c: c.ini)
ver("tres afinados (el del título, con la canción que entra después) y el de la canción sin tono, el de siempre", n == 3 and hay[3].medio is b0)
ver("mismo sitio y mismo volumen", [c.ini for c in hay] == [1 * F, 20 * F, 30 * F, 80 * F] and hay[0].p["AudioVolume"] == -7.0)
ver("y ninguno repite el archivo del anterior", len({c.GetName() for c in hay[:3]}) == 3 and all(c.GetName().startswith("XV_BRILLO 5m") for c in hay[:3]))
print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL))
sys.exit(1 if MAL else 0)

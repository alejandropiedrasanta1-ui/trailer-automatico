# -*- coding: utf-8 -*-
"""linea_real.py <línea> [desde_s hasta_s]: la línea que el armado dejó DE VERDAD en DaVinci, sin abrir DaVinci.

Lee `<DATOS>/vistas_previas/<línea>.json` (lo escribe `armado/vista_previa.anotar` al terminar cada línea: `30min`,
`45min`, `TRAILER PLANTILLA 4 HORIZONTAL`, `VIDEO DRON`…) y dice:
  · cada pista de audio: clips, segundos, de dónde a dónde suena y con qué archivos (¿la música llega al final?);
  · el reparto de la pista de video 1: foto / video con SU audio / video mudo;
  · los clips de V1 de más de 20 s, con «* A<n>» si su audio suena a la vez o «MUDO»;
  · los AVISOS: música que acaba mucho antes que el video, una foto de más de 45 s.
Con `desde hasta` (segundos): los clips de video de ese tramo, uno por línea.

(22-dic, VISTO en el armado real del XV 13-dic: el plan en seco no cubre la música ni las voces; aquí se vio que el de
45 min acababa su música en el 30:00 y que la prédica iba en trozos mudos.) `<línea>` también puede ser la ruta del
.json. Otra carpeta de datos: TRAILER_DATOS.
"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
FOTO_AVISO_S = 45.0
MUSICA_FALTA_AVISO_S = 20.0


def mmss(t):
    t = round(t, 1)                    # 1799,98 s es 30:00.0, no «29:60.0»
    return "%d:%04.1f" % (int(t // 60), t % 60)


def corto(r):
    b = os.path.basename(r or "?")
    m = re.match(r"(VIDEO HORIZONTAL|VIDEO VERTICAL|DRON|FOTO) (\d+)", b)
    return (m.group(1)[:5] + " " + m.group(2)) if m else b[:40]


def es_foto(r):
    return (r or "").lower().endswith((".jpg", ".jpeg", ".png"))


def es_musica(r):
    """La música de la línea, no los SFX ni las voces: por su carpeta (recursos/musica, DATOS/musica, musica_fiesta,
    musica_automaticas, musica_cristiana) o la de una plantilla (musica.m4a). (23-dic: por el nombre «02 ROMANTICA - …» solo
    se reconocía la cristiana; con «02 ROMANTICA A.mp3» o «Tu música» el aviso de la música corta nunca salía)"""
    return bool(re.search(r"[\\/]musica[^\\/]*([\\/]|\.\w+$)", r or "", re.I))


def cargar(linea):
    if os.path.isfile(linea):
        ruta = linea
    else:
        sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
        import rutas
        carpeta = os.path.join(rutas.DATOS, "vistas_previas")
        ruta = os.path.join(carpeta, linea + ".json")
        if not os.path.isfile(ruta):
            hay = sorted(f[:-5] for f in os.listdir(carpeta) if f.endswith(".json")) if os.path.isdir(carpeta) else []
            raise SystemExit("No está «%s» en %s. Hay: %s" % (linea, carpeta, ", ".join(hay) or "ninguna línea"))
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _suena(c, aud):
    return [x for x in aud if x.get("ruta") == c.get("ruta") and x["t0"] < c["t1"] - 0.5 and x["t1"] > c["t0"] + 0.5]


def reparto(d, a0=0.0, a1=None):
    """{«foto» | «video con su audio» | «video mudo»: segundos} de la pista de video 1 entre a0 y a1."""
    a1 = a1 if a1 is not None else float(d.get("dur") or 0)
    aud = d.get("audio") or []
    tot = {}
    for c in d.get("video") or []:
        if (c.get("pista") or 1) != 1 or c["t1"] <= a0 or c["t0"] >= a1:
            continue
        k = "foto" if es_foto(c.get("ruta")) else ("video con su audio" if _suena(c, aud) else "video mudo")
        tot[k] = tot.get(k, 0.0) + min(c["t1"], a1) - max(c["t0"], a0)
    return tot


def avisos(d):
    """Lo que no debe pasar: la música acaba mucho antes que el video; una foto fija de más de FOTO_AVISO_S."""
    out = []
    dur = float(d.get("dur") or 0)
    mus = [x for x in d.get("audio") or [] if es_musica(x.get("ruta"))]
    if mus:
        fin = max(x["t1"] for x in mus)
        if dur - fin > MUSICA_FALTA_AVISO_S:
            out.append("la música acaba en %s y el video en %s: %.0f s sin música" % (mmss(fin), mmss(dur), dur - fin))
    for c in d.get("video") or []:
        if es_foto(c.get("ruta")) and c["t1"] - c["t0"] > FOTO_AVISO_S:
            out.append("foto fija de %.0f s (%s, V%s, %s)" % (c["t1"] - c["t0"], corto(c.get("ruta")), c.get("pista"),
                                                             mmss(c["t0"])))
    return out


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        print(__doc__)
        return 1
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    d = cargar(sys.argv[1])
    aud = d.get("audio") or []
    vid = d.get("video") or []
    if len(sys.argv) > 3:
        a0, a1 = float(sys.argv[2]), float(sys.argv[3])
        for c in sorted(vid, key=lambda c: (c["t0"], c.get("pista") or 0)):
            if c["t1"] <= a0 or c["t0"] >= a1:
                continue
            print("  V%s %s-%s %6.1f s  src %6.1f %s %s" % (
                c.get("pista"), mmss(c["t0"]), mmss(c["t1"]), c["t1"] - c["t0"], c.get("src") or 0,
                "*" if _suena(c, aud) else " ", corto(c.get("ruta"))))
        print("En V1 del %s al %s: %s" % (mmss(a0), mmss(a1), ", ".join(
            "%s %.0f s" % kv for kv in sorted(reparto(d, a0, a1).items()))))
        return 0
    print("%s: %.1f s, %d clips de video, %d de audio" % (d.get("nombre") or sys.argv[1], d.get("dur") or 0,
                                                          len(vid), len(aud)))
    por = {}
    for x in aud:
        por.setdefault(x.get("pista"), []).append(x)
    for p in sorted(por):
        xs = sorted(por[p], key=lambda x: x["t0"])
        print("A%s: %d clips, %.0f s, del %s al %s | %s" % (
            p, len(xs), sum(x["t1"] - x["t0"] for x in xs), mmss(xs[0]["t0"]), mmss(max(x["t1"] for x in xs)),
            "; ".join(sorted({corto(x.get("ruta")) for x in xs}))[:150]))
    print("V1: " + ", ".join("%s %.0f s" % kv for kv in sorted(reparto(d).items())))
    print("--- video de más de 20 s en V1")
    for c in sorted(vid, key=lambda c: c["t0"]):
        if (c.get("pista") or 1) != 1 or c["t1"] - c["t0"] < 20:
            continue
        s = _suena(c, aud)
        print("  %s-%s %6.1f s src %6.1f %s %s" % (mmss(c["t0"]), mmss(c["t1"]), c["t1"] - c["t0"], c.get("src") or 0,
                                                   ("* A%s" % s[0].get("pista")) if s else "  MUDO", corto(c.get("ruta"))))
    av = avisos(d)
    for a in av:
        print("AVISO: " + a)
    return 2 if av else 0


if __name__ == "__main__":
    sys.exit(main())

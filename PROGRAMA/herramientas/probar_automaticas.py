# -*- coding: utf-8 -*-
"""
probar_automaticas.py - Prueba en seco las plantillas automáticas (AUTOMATICO 1-3 y TRAILER PLANTILLA 4 y 5) para atrapar
errores ANTES de armar (sin DaVinci, sin gastar), y revisa un video ya hecho.

  python PROGRAMA/herramientas/probar_automaticas.py              (= plan)
  python PROGRAMA/herramientas/probar_automaticas.py plan
        cada automática de DATOS: su canción (que llene el tiempo sin repetirse, que marque el ritmo, distinta en cada
        una), sus planos (sin huecos, ninguno muy corto, cada corte en un compás o en un doble corte de medio compás
        después de la subida, un corte al empezar cada frase de 4 compases y en la subida, con variedad) y lo mismo
        al replanear con 8-40 tomas; los captions (frases que caben en 9:16, títulos del pack verticales, sin
        capítulos) y la sombra de los títulos (pegada a las letras, no un óvalo en el centro)
  python PROGRAMA/herramientas/probar_automaticas.py azar [n=400]
        n canciones inventadas (60-190 bpm, 3 y 4 golpes por compás, con y sin subida, 1 y 3 min, con fotos en la
        intro y pocas tomas): las mismas reglas de los planos
  python PROGRAMA/herramientas/probar_automaticas.py video <video.mp4> [<plantilla>]
        el video hecho: formato, cuadros negros, imagen congelada, -14 LUFS, y cada corte en un golpe de la música

Sale con 1 si hay ERRORES (los AVISOS no cuentan). Con TRAILER_DATOS se mira esos datos.
"""
import io
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
import rutas  # noqa: E402,F401  (pone el código en sys.path)
import automaticas as au  # noqa: E402

TOL = 0.035                      # s: un corte «en» un golpe (un cuadro a 30)


class Informe:
    def __init__(self):
        self.errores, self.avisos = [], []

    def error(self, donde, txt):
        self.errores.append("%s: %s" % (donde, txt))

    def aviso(self, donde, txt):
        self.avisos.append("%s: %s" % (donde, txt))


# --------------------------------------------------------------------------------------------- reglas de un plan
def revisar_plan(inf, donde, planos, ritmo, dur, n_tomas=None):
    """Las reglas de los planos de una automática (las mismas que sigue au.planos_al_golpe)."""
    if not planos:
        inf.error(donde, "sin planos")
        return
    if ritmo.get("partes"):
        # (18-dic, mejora 2364) una mezcla (su canción y la fiesta): cada parte con SU ritmo, como au._planear; las
        # reglas del final solo en la última
        partes = ritmo["partes"]
        for k, pa in enumerate(partes):
            a, b = float(pa["desde"]), min(float(pa["hasta"]), dur)
            sub = [dict(q, ini=round(float(q["ini"]) - a, 3), fin=round(float(q["fin"]) - a, 3))
                   for q in planos if a - 1e-3 <= float(q["ini"]) < b - 1e-3]
            if not sub or abs(float(sub[-1]["fin"]) - (b - a)) > 1e-3:
                inf.error(donde, "la parte %d de la mezcla no acaba en un corte (%.2f)" % (k + 1, b))
                continue
            if k < len(partes) - 1:
                sub[-1] = dict(sub[-1], final_fiesta=True, dur=max(float(sub[-1]["dur"]), au.FINAL_S[0]))
            revisar_plan(inf, "%s · parte %d" % (donde, k + 1), sub, pa, b - a,
                         n_tomas if k == len(partes) - 1 else None)
        return
    golpes = sorted(float(g) for g in ritmo.get("golpes") or [])
    subida = ritmo.get("subida")
    if abs(planos[0]["ini"]) > 1e-3:
        inf.error(donde, "el primer plano no empieza en 0 (%.3f)" % planos[0]["ini"])
    if abs(planos[-1]["fin"] - dur) > 1e-3:
        inf.error(donde, "el último plano no llega al final (%.3f de %.1f)" % (planos[-1]["fin"], dur))
    if not planos[-1].get("final_fiesta"):
        inf.error(donde, "el último plano no va marcado «final_fiesta» (la toma de la fiesta que se funde)")
    for a, b in zip(planos, planos[1:]):
        if abs(a["fin"] - b["ini"]) > 1e-3:
            inf.error(donde, "hueco o encime entre %.2f y %.2f" % (a["fin"], b["ini"]))
    for k, p in enumerate(planos):
        if p["dur"] < au.MIN_PLANO_S - 1e-3:
            inf.error(donde, "plano %d de %.2f s (< %.2f)" % (k + 1, p["dur"], au.MIN_PLANO_S))
    ult = planos[-1]["dur"]
    if ult < au.FINAL_S[0] - 0.05:
        inf.error(donde, "el final dura %.2f s (< %.1f): no alcanza a fundirse" % (ult, au.FINAL_S[0]))
    cs = au._compases_limpios([c for c in ritmo.get("compases") or [] if c < dur - 0.2])
    m = sorted(b - a for a, b in zip(cs, cs[1:]))[(len(cs) - 1) // 2] if len(cs) > 1 else 0.0
    if ult > au.FINAL_S[1] * 1.25 + m + 0.05:
        inf.aviso(donde, "el final dura %.2f s (largo)" % ult)
    if n_tomas is not None:
        n_fotos = sum(1 for p in planos if p.get("foto_intro"))
        meta = max(int(n_tomas), au.min_planos(dur <= 90, dur))
        if len(planos) - n_fotos > meta + 2:
            inf.aviso(donde, "%d planos para %d tomas (se repetirían)" % (len(planos) - n_fotos, n_tomas))
    cortes = [p["fin"] for p in planos[:-1] if not p.get("foto_intro")]
    if not cs:
        if golpes:
            fuera = [c for c in cortes if min(abs(c - g) for g in golpes) > TOL]
            if fuera:
                inf.error(donde, "sin compases fiables y %d cortes fuera de golpe: %s" % (
                    len(fuera), ", ".join("%.2f" % c for c in fuera[:6])))
            inf.aviso(donde, "sin compases fiables: cortes golpe a golpe (no por frases)")
        return
    fuertes = au.golpes_fuertes(golpes, cs)
    ancla = 0
    if subida:
        k = min(range(len(cs)), key=lambda i: abs(cs[i] - subida))
        if abs(cs[k] - subida) <= 0.35 * m:
            ancla = k

    def en(lista, t):
        return any(abs(t - x) <= TOL for x in lista)

    medios = []
    for c in cortes:
        if en(cs, c):
            continue
        if en(fuertes, c):
            medios.append(c)
            sig = next((x for x in cs if x > c + 0.1), None)
            if sig is None or not en(cortes, sig):
                inf.error(donde, "medio compás en %.2f sin su pareja en el compás siguiente" % c)
            continue
        inf.error(donde, "corte en %.2f fuera de compás y de medio compás" % c)
    # cada frase empieza con corte (salvo dentro de la intro de fotos y del último plano)
    # el plano del título puede cubrir el inicio de frase de antes de su mínimo (la canción recién empieza)
    ini = max([p["fin"] for p in planos if p.get("foto_intro")] or [au.APERTURA_S[0] - 0.15])
    fin = planos[-1]["ini"]
    todas = [cs[i] for i in range(len(cs)) if (i - ancla) % au.FRASE_COMPASES == 0]
    frases = [f for f in todas if ini + 0.1 < f < fin - 0.1]
    for f in frases:
        if not en(cortes, f):
            p = next(p for p in planos if p["ini"] < f < p["fin"])
            # (pocas tomas) un plano de frases enteras: empieza y termina en un inicio de frase
            if not (en(todas + [ini], p["ini"]) and en(todas + [fin], p["fin"])):
                inf.error(donde, "la frase que empieza en %.2f no tiene corte (plano %.2f-%.2f)" % (f, p["ini"], p["fin"]))
    if subida and ancla and ini + 0.1 < cs[ancla] < fin - 0.1 and not en(cortes, cs[ancla]):
        inf.error(donde, "sin corte en la subida (%.2f)" % cs[ancla])
    largos = [round(p["dur"] / m * 2) / 2 for p in planos[:-1] if not p.get("foto_intro")]
    if len(largos) >= 6 and n_tomas is None:
        comun = max(set(largos), key=largos.count)
        if largos.count(comun) > 0.8 * len(largos):
            inf.aviso(donde, "monótono: %d de %d planos duran %.1f compás" % (largos.count(comun), len(largos), comun))


# --------------------------------------------------------------------------------------------- plan (DATOS)
def _durar(ruta):
    return au._durar(ruta)


def plan():
    import plantilla_ref
    inf = Informe()
    canciones = {}
    for nombre in au.TODAS:
        c = os.path.join(plantilla_ref.carpeta(), nombre)
        pendiente = os.path.isfile(os.path.join(c, au.INFO_NUEVA)) and os.path.isfile(os.path.join(c, au.MUSICA_NUEVA))
        if pendiente:                                # la que se pone al rehacer el proyecto (DaVinci tenía su música)
            inf.aviso(nombre, "hecha al lado (DaVinci tenía abierta su música): se pone al rehacer el proyecto")
        try:
            with open(os.path.join(c, au.INFO_NUEVA if pendiente else "info.json"), encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            inf.aviso(nombre, "no está hecha (se hace al armar)")
            continue
        if not info.get("automatico"):
            inf.aviso(nombre, "es una plantilla de la persona con ese nombre: no se revisa")
            continue
        vertical = bool(info.get("vertical", True))
        dur = float(info.get("dur") or 0)
        if info.get("auto_v") != au.AUTO_V:
            inf.aviso(nombre, "hecha con la versión %s (hoy %s): se rehace al armar" % (info.get("auto_v"), au.AUTO_V))
        musica = os.path.join(c, au.MUSICA_NUEVA if pendiente else "musica.m4a")
        if not os.path.isfile(musica):
            inf.error(nombre, "sin musica.m4a")
        else:
            d = _durar(musica)
            if abs(d - dur) > 0.3:
                inf.error(nombre, "la música dura %.1f s y la plantilla %.1f s" % (d, dur))
        cs = info.get("cancion_s")
        fija = bool(info.get("fija"))            # (8-dic) la canción que pidió la persona: dura lo que ella dure
        pedida = au.MUSICA_FIJA.get(nombre) or au.MUSICA_FIJA_H.get(nombre)      # (8-dic) y la horizontal 5
        if fija and str(pedida or "").upper() != str(info.get("base") or "").upper():
            inf.error(nombre, "va con la canción de «%s» y la persona pidió la de «%s»" % (
                info.get("base"), pedida))
        if nombre in au.MUSICA_FIJA_H and not fija:
            inf.error(nombre, "sin la canción de «%s»" % au.MUSICA_FIJA_H[nombre])
        # (23-dic) decía siempre «no está esa plantilla»: con «Música cristiana» ninguna vertical lleva la canción de una
        # plantilla (así se pidió, 2393) y, si se apagó después de hacerlas, la suya vuelve al armar (automaticas.preparar)
        if vertical and nombre in au.MUSICA_FIJA and not fija and not au._cristiana():
            lleva = ([x for x in str(info.get("base_de") or "").split("|")[:2] if x] or ["otra canción"])[0]
            inf.aviso(nombre, ("hoy lleva «%s»: la canción de «%s» vuelve al armar" % (lleva, pedida))
                      if au._plantilla(pedida) else "sin la canción de «%s» (no está esa plantilla): eligió otra" % pedida)
        if vertical and not fija and cs is not None and float(cs) < au.CANCION_MIN_V:
            inf.error(nombre, "la canción dura %.1f s: se alarga consigo misma (se nota el bucle)" % float(cs))
        r = info.get("ritmo") or {}
        if not r.get("golpes"):
            inf.aviso(nombre, "sin golpes medidos")
        if "acentos" not in r and os.path.isfile(musica) and r.get("golpes"):
            r["acentos"] = au.acentos(musica, r["golpes"])
            r["pulso"] = au.pulso(r["acentos"])
        pul = float(r.get("pulso") or 0)
        if r.get("acentos") and pul < au.PULSO_MIN and not fija:
            inf.aviso(nombre, "su canción casi no marca el ritmo (golpes %.1f < %.1f)" % (pul, au.PULSO_MIN))
        clave = (info.get("base_de") or "").split("|")[:2]
        if len(clave) == 2:                     # la música de una plantilla se llama siempre musica.m4a: con su base
            canciones.setdefault(" · ".join(x for x in clave if x), []).append(nombre)
        revisar_plan(inf, nombre, info.get("planos") or [], r, dur)
        # lo que haría el programa hoy con esa canción (si la plantilla es vieja, así quedará)
        nuevos = au._planear(r, dur, au.CORTE_VERTICAL if vertical else au.CORTE_HORIZONTAL,
                             sum(1 for p in info.get("planos") or [] if p.get("foto_intro")),
                             sum(ord(ch) for ch in nombre))
        revisar_plan(inf, nombre + " (hoy)", nuevos, r, dur)
        info2 = dict(info, planos=nuevos, ritmo=r)
        for n in (8, 12, 16, 20, 25, 30, 40):
            rp = au.replanear(info2, n)
            if rp:
                revisar_plan(inf, "%s (%d tomas)" % (nombre, n), rp, r, dur, n)
        print("%-20s %s  pulso %.1f  %d planos: %s" % (
            nombre, (info.get("base_de") or "").split("|")[1] if info.get("base_de") else "?", pul, len(nuevos),
            " ".join("%.1f" % p["dur"] for p in nuevos)))
    for cancion, quienes in canciones.items():
        verts = [q for q in quienes if q in au.VERTICALES]
        if len(verts) > 1:
            inf.error(", ".join(verts), "la misma canción «%s» en dos verticales" % cancion)
        elif len(quienes) > 1:
            inf.aviso(", ".join(quienes), "la misma canción «%s» en una vertical y la horizontal" % cancion)
    _captions(inf)
    return inf


def _captions(inf):
    """Frases que caben en 9:16, títulos del pack verticales, sin capítulos, y la sombra pegada a las letras."""
    import armar_ref
    import packs
    try:
        with open(os.path.join(rutas.CONFIG_PROG, "perfiles_evento.json"), encoding="utf-8") as f:
            perfiles = json.load(f)
    except (OSError, ValueError, AttributeError) as ex:
        inf.aviso("captions", "sin perfiles_evento.json (%s)" % ex)
        perfiles = {}
    tipos = perfiles.get("tipos", perfiles) if isinstance(perfiles, dict) else {}
    for tipo, p in (tipos.items() if isinstance(tipos, dict) else []):
        frases = (p or {}).get("frases") if isinstance(p, dict) else None
        if not isinstance(frases, dict):
            continue
        for momento, lista in frases.items():
            cortas = [f for f in lista or [] if len(f) <= armar_ref.FRASE_VERTICAL_MAX]
            if lista and len(cortas) < 2:
                inf.aviso("captions %s/%s" % (tipo, momento), "solo %d frase(s) de ≤ %d letras para 9:16" % (
                    len(cortas), armar_ref.FRASE_VERTICAL_MAX))
    titulos = getattr(packs, "TITULOS", {}) or {}
    for t in armar_ref.TITULOS_PACK_VERTICAL:
        if t not in (titulos.get("frase") or []):
            inf.error("captions", "el título vertical «%s» no está entre los de frase del pack" % t)
    src = Path(packs.__file__).read_text(encoding="utf-8")
    if "VeloSombra" not in src or float(getattr(packs, "VELO_SOMBRA", 0)) <= 0:
        inf.error("captions", "la sombra de los títulos del pack no sigue a las letras (óvalo en el centro)")
    bt = Path(rutas.codigo("build_trailers.py")).read_text(encoding="utf-8")
    if not re.search(r"^CAPITULOS_EN_VIDEO\s*=\s*False", bt, re.M):
        inf.aviso("captions", "los capítulos vuelven a salir en el video (CAPITULOS_EN_VIDEO)")


# --------------------------------------------------------------------------------------------- canciones al azar
def azar(n=400, semilla=7):
    inf = Informe()
    rng = random.Random(semilla)
    for k in range(n):
        bpm = rng.uniform(60, 190)
        por = rng.choice((3, 4, 4, 4))
        dur = rng.choice((60.0, 60.0, 180.0))
        vertical = dur < 90
        g = 60.0 / bpm
        t0 = rng.uniform(0.0, 0.6)
        golpes = [round(t0 + i * g + rng.gauss(0, 0.006), 3) for i in range(int((dur - t0) / g) + 1)]
        golpes = [x for x in golpes if 0 <= x < dur]
        compases = golpes[::por]
        if rng.random() < 0.15:                      # un compás de más o de menos (lo mide así la IA a veces)
            i = rng.randrange(2, len(compases) - 2)
            compases = compases[:i] + compases[i + 1:] if rng.random() < 0.5 else sorted(
                compases + [golpes[golpes.index(compases[i]) + 1]])
        raro = ""
        if rng.random() < 0.15:                      # (8-dic) compases que no cuadran (02 ROMANTICA B): golpe a golpe
            compases, i = [], 0
            while i < len(golpes):
                compases.append(golpes[i])
                i += rng.randint(2, 7)
            raro += ", compases sueltos"
        if rng.random() < 0.15:                      # un tramo sin golpes medidos (intro suave, un silencio)
            a = rng.uniform(5.0, dur - 15.0)
            b = a + rng.uniform(2.0, 6.0)
            golpes = [x for x in golpes if not a < x < b]
            compases = [x for x in compases if not a < x < b]
            raro += ", sin golpes %.1f-%.1f" % (a, b)
        subida =rng.choice(compases[len(compases) // 5: len(compases) // 2]) if rng.random() < 0.8 else None
        acentos_ = [round(rng.uniform(1, 12), 2) for _ in golpes]
        fotos = au.INTRO_FOTOS if (not vertical and rng.random() < 0.7) else 0
        corte = au.CORTE_VERTICAL if vertical else au.CORTE_HORIZONTAL
        ritmo = {"golpes": golpes, "compases": compases, "subida": subida, "acentos": acentos_}
        donde = "azar %d (%.0f bpm, %d/4, %.0f s%s%s)" % (k, bpm, por, dur, ", %d fotos" % fotos if fotos else "", raro)
        try:
            planos = au.planos_al_golpe(golpes, compases, subida, dur, corte, fotos, k, acentos_)
        except Exception as ex:
            inf.error(donde, "se cayó: %r" % ex)
            continue
        revisar_plan(inf, donde, planos, ritmo, dur)
        info = {"nombre": "AZAR %d" % k, "vertical": vertical, "dur": dur, "planos": planos, "ritmo": ritmo}
        for n_t in (8, 15, 25):
            try:
                rp = au.replanear(info, n_t)
            except Exception as ex:
                inf.error(donde, "replanear(%d) se cayó: %r" % (n_t, ex))
                continue
            if rp:
                revisar_plan(inf, "%s, %d tomas" % (donde, n_t), rp, ritmo, dur, n_t)
    print("%d canciones inventadas probadas" % n)
    return inf


# --------------------------------------------------------------------------------------------- un video hecho
def _ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats"] + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stderr


def video(ruta, nombre=None):
    inf = Informe()
    base = os.path.basename(ruta)
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                         "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", ruta],
                        capture_output=True, text=True)
    try:
        j = json.loads(pr.stdout)
    except ValueError:
        inf.error(base, "no se puede leer")
        return inf
    dur = float(j["format"]["duration"])
    vs = [s for s in j["streams"] if s.get("codec_type") == "video"]
    if not [s for s in j["streams"] if s.get("codec_type") == "audio"]:
        inf.error(base, "sin audio")
    if vs:
        w, h = int(vs[0]["width"]), int(vs[0]["height"])
        if "VERTICAL" in base.upper() and not h > w:
            inf.error(base, "dice VERTICAL y es %dx%d" % (w, h))
    info = None
    if nombre:
        import plantilla_ref
        try:
            with open(os.path.join(plantilla_ref.carpeta(), nombre, "info.json"), encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            inf.aviso(base, "sin la plantilla «%s» para comparar" % nombre)
    if info and abs(dur - float(info.get("dur") or dur)) > 0.5:
        inf.error(base, "dura %.1f s y la plantilla %.1f s" % (dur, float(info["dur"])))
    negros = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)",
                        _ff(["-i", ruta, "-vf", "blackdetect=d=0.04:pix_th=0.08", "-an", "-f", "null", "-"]))
    for a, b in negros:
        if float(a) < dur - au.FUNDIDO_S - 0.6:      # el fundido a negro del final sí va
            inf.error(base, "cuadro negro %.2f-%.2f" % (float(a), float(b)))
    quietos = re.findall(r"freeze_start: ([\d.]+)[\s\S]*?freeze_duration: ([\d.]+)",
                         _ff(["-i", ruta, "-vf", "scale=320:-2,freezedetect=n=0.002:d=2", "-an", "-f", "null", "-"]))
    for a, d in quietos:
        if float(a) < dur - au.FUNDIDO_S - 1:
            inf.aviso(base, "imagen quieta %.1f s desde %.2f (¿una toma que se acabó o una foto?)" % (float(d), float(a)))
    e = _ff(["-i", ruta, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    i_ = re.findall(r"I:\s+(-?[\d.]+) LUFS", e)
    pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)
    if i_ and abs(float(i_[-1]) + 14.0) > 1.0:
        inf.error(base, "volumen %s LUFS (debe ser -14)" % i_[-1])
    if pk and float(pk[-1]) > -0.5:
        inf.aviso(base, "pico %s dBFS (se puede saturar)" % pk[-1])
    sc = _ff(["-i", ruta, "-vf", "scale=270:-2,select='gt(scene,0.22)',showinfo", "-an", "-f", "null", "-"])
    cortes = [float(x) for x in re.findall(r"pts_time:([\d.]+)", sc)]
    cortos = [(a, b) for a, b in zip(cortes, cortes[1:]) if b - a < 0.3]
    if cortos:
        inf.aviso(base, "%d cambios a < 0,3 s (destellos dentro de una toma o un corte suelto): %s" % (
            len(cortos), ", ".join("%.2f" % a for a, _b in cortos[:6])))
    en_golpe = None
    if info:                                 # (8-dic) los cambios de luz dentro de una toma también cuentan
        r = info.get("ritmo") or {}           # como «cambio»: se quitan los destellos y se mira si los cortes
        golpes = sorted(r.get("golpes") or [])  # siguen al golpe (al azar caería ~1 de cada 4)
        limpios = [c for i, c in enumerate(cortes)
                   if not (i + 1 < len(cortes) and cortes[i + 1] - c < 0.3) and not (i and c - cortes[i - 1] < 0.3)]
        en_golpe = [c for c in limpios if any(abs(c - g) <= 0.07 for g in golpes)]
        if golpes and len(en_golpe) < dur / 8.0:
            inf.aviso(base, "solo %d cambios de imagen en el golpe en %.0f s: los cortes no siguen la música" % (
                len(en_golpe), dur))
    print("%s: %.1f s, %d cambios de imagen%s, %s LUFS" % (
        base, dur, len(cortes), "" if en_golpe is None else " (%d en el golpe)" % len(en_golpe), i_[-1] if i_ else "?"))
    return inf


def main(args):
    modo = args[0] if args else "plan"
    if modo == "plan":
        inf = plan()
    elif modo == "azar":
        inf = azar(int(args[1]) if len(args) > 1 else 400)
    elif modo == "video" and len(args) >= 2:
        inf = video(args[1], args[2] if len(args) > 2 else None)
    else:
        print(__doc__)
        return 2
    for a in inf.avisos:
        print("  AVISO  " + a)
    for e in inf.errores:
        print("  ERROR  " + e)
    print("%d errores, %d avisos" % (len(inf.errores), len(inf.avisos)))
    return 1 if inf.errores else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

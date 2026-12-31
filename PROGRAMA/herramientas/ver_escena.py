# -*- coding: utf-8 -*-
"""ver_escena.py - (22-dic) La página de trabajo con un evento GRABADO, sin abrir el programa, sin DaVinci y sin robar el
foco: las líneas reales del registro pasan por el mismo `_evento_trabajo` de la ventana (sacado de trailer_xv.py con ast),
el mismo progreso.Progreso y los mismos datos_analisis.py / datos_armado.py, y la página (Trabajo.qml con sus escenas) se
dibuja FUERA de la pantalla con el tiempo fijo a 60 cuadros por segundo: dos corridas dan lo mismo.

  python PROGRAMA/herramientas/ver_escena.py grabar <nombre> --dia 2026-12-22 --de 14:16:50 --a 15:50:10
        copia esas líneas y lo que el análisis dejó (material, personas, nombres, cuadros) a datos/pruebas/escenas/<nombre>
  python PROGRAMA/herramientas/ver_escena.py <nombre> --tramos 14:17:40+20,14:43:00+15x2 --video v.mp4
        repite solo esos tramos («desde + segundos», «xN» = N veces más rápido); lo de antes entra de golpe, sin dibujarse
  python PROGRAMA/herramientas/ver_escena.py <nombre> --tramos 14:17:40+20 --fotos 3,8,15   (segundos de lo que se ve)
  Más: --tam 2293x960 (la ventana, en puntos)  --dpr 1.5  --cps 30 (del video)  --ancho 1720 (del video)
       --espera (la tira de la sala de espera del Inicio, en vez de la página)
       --rearmado (volver a armar ese evento, ya analizado: lo de casi siempre; empieza a las 15:55:00 y arma a las 15:55:44)
       --sin 2610,2612 (apaga esas mejoras)  --quieto (menos movimiento)  --lineas <archivo> (otras líneas, «HH:MM:SS texto»)
       --salida <carpeta>  --cada 5 (una foto cada 5 s)
       --coste (lo que cada cuadro le cuesta al hilo de la ventana, en ms de procesador y no de reloj: vale con el equipo
       ocupado y sin turno de la tarjeta. Dice los peores y qué dato llegó en cada uno; para comparar dos versiones de una escena)
  python PROGRAMA/herramientas/ver_escena.py <nombre> --fluidez moviola@14:17:33+7,caras@14:20:21+7 [--pantalla]
        la ventana DE VERDAD con lo grabado, a su paso, medida por medir_fluidez.py (que solo trae un evento inventado: ahí
        estas escenas ni salen). Dos veces: «antes» (la página sin las escenas nuevas) y «ahora», y las compara fase a fase,
        con lo que gasta cada hilo (--como ahora: solo esa).
        Fuera de la vista y sin foco; con --pantalla, delante. El turno de la tarjeta se pide ANTES, aparte: ella no lo pide
        (python PROGRAMA/herramientas/turno_tarjeta.py esperar <quién> 5)

Todo queda en PROGRAMA/datos/pruebas (fuera de git: las fotos son de clientes). No usa la tarjeta más que para dibujar."""
import argparse
import ast
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
PRUEBAS = os.path.join(PROG, "datos", "pruebas", "escenas")
sys.path.insert(0, os.path.join(PROG, "nucleo"))
import rutas                                             # noqa: E402
INSTALADO = rutas.datos_instalado()
_LINEA_REG = re.compile(r"^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})\s+\S+\s{4}(.*)$")


def _seg(hhmmss):
    p = [int(x) for x in hhmmss.split(":")]
    return p[0] * 3600 + p[1] * 60 + (p[2] if len(p) > 2 else 0)


# ------------------------------------------------------------------------------------------------ grabar
def _tam(archivo):
    try:
        return os.path.getsize(archivo)
    except OSError:
        return 0


def grabar(nombre, dia, de, a, datos=INSTALADO):
    """Las líneas del registro de ese rato y una copia de lo que el análisis dejó de ESOS archivos (solo lee `datos`)."""
    destino = os.path.join(PRUEBAS, nombre)
    os.makedirs(destino, exist_ok=True)
    lineas = []
    regs = sorted(glob.glob(os.path.join(datos, "registro", "registro.log*")), reverse=True)     # .3 .2 .1 y el de ahora
    for r in regs:
        with open(r, encoding="utf-8", errors="replace") as f:
            for x in f:
                m = _LINEA_REG.match(x.rstrip("\n"))
                if m and m.group(1) == dia and de <= m.group(2) <= a:
                    lineas.append("%s %s" % (m.group(2), m.group(3).replace("[preanalisis] ", "", 1)))
    with open(os.path.join(destino, "lineas.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    an, aqui = os.path.join(datos, "analisis"), os.path.join(destino, "analisis")
    os.makedirs(aqui, exist_ok=True)
    for j in ("material.json", "personas.json", "nombres.json", "escenas.json", "derivados_voz.json", "ritmo.json",
              "derivados_calidad.json", "caras_altos.json"):
        if os.path.isfile(os.path.join(an, j)):
            shutil.copy2(os.path.join(an, j), os.path.join(aqui, j))
        elif j == "nombres.json":                        # (31-dic: un evento que ya traía sus nombres no cambia ninguno)
            with open(os.path.join(aqui, j), "w", encoding="utf-8") as f:
                f.write("[]")
    # los cuadros de cada toma, con su fecha (dice cuándo la miró la IA): solo los de este evento
    with open(os.path.join(aqui, "material.json"), encoding="utf-8") as f:
        items = json.load(f).get("items") or []
    n = 0
    sys.path[:0] = [os.path.join(PROG, c) for c in ("interfaz", "nucleo", "analisis")]
    import datos_analisis as da
    cambios, cu = da.cambios_de_nombre(an), da._Cuadros(an, True)      # con el nombre y el peso: como los busca la página
    for it in items:
        if it.get("tipo") == "foto":
            continue
        de_antes = da.nombres_de_antes(it["ruta"], cambios)
        for carpeta in cu.suyas([os.path.basename(it["ruta"]), it.get("nombre")] + de_antes + [it.get("nombre_original")], da._tam(it["ruta"])):
            o, d = os.path.join(an, "cuadros", carpeta), os.path.join(aqui, "cuadros", carpeta)
            if not os.path.isdir(d):
                shutil.copytree(o, d, copy_function=shutil.copy2)
                n += len(os.listdir(d))
    # el tipo de evento, por el nombre de su carpeta («D:\BODA 62 - 14 NOV 2026\…»)
    tipo = next((m.group(1).lower() for it in items for m in [re.search(r"\b(boda|bautizo|graduaci[oó]n|cumplea[nñ]os|xv)\b", it["ruta"], re.I)] if m), "")
    ficha = {"dia": dia, "de": de, "a": a, "items": len(items), "tipo": tipo}
    # (24-dic) un ARMADO grabado, entero: qué videos salían (la cuenta del render los nombra), el plan de cada uno (sin él la
    # escena de la línea ni aparece y parecía un fallo de la página) y lo que el programa estimaba ese día
    ren = next((x for x in lineas if " Rendering " in x and re.search(r"^\S+\s+\d+ s  ", x)), "")
    vers = [re.sub(r" (Ready|Rendering|Complete|Failed|Cancelled).*$", "", x).strip() for x in re.sub(r"^\S+\s+\d+ s  ", "", ren).split(" | ")] if ren else []
    if vers:
        ficha["versiones"] = vers
        for clave, archivo in (("estado", "estado_programa.json"), ("tiempos", "tiempos.json")):
            try:
                with open(os.path.join(an, archivo), encoding="utf-8") as f:
                    ficha[clave] = json.load(f)
            except (OSError, ValueError):
                pass
        ficha["evento"] = str((ficha.get("estado") or {}).get("evento") or "")
        os.makedirs(os.path.join(destino, "vistas_previas"), exist_ok=True)
        for x in vers:
            for fin in (".json", ".plan.json"):
                o = os.path.join(datos, "vistas_previas", x + fin)
                if os.path.isfile(o):
                    shutil.copy2(o, os.path.join(destino, "vistas_previas", x + fin))
    with open(os.path.join(destino, "grabacion.json"), "w", encoding="utf-8") as f:
        json.dump(ficha, f, ensure_ascii=False)
    print("%s: %d líneas, %d archivos del evento, %d cuadros" % (destino, len(lineas), len(items), n))
    _arroba(destino, dia, de, an)


def _arroba(destino, dia, de, an):
    """Las líneas «@…», que el registro no guarda (son solo para la página), a la hora en que salieron: las escriben las MISMAS
    funciones del análisis (datos_analisis.anotar…) con lo que quedó guardado de ese evento. -> lineas_nuevas y lineas_caras"""
    import bisect
    os.environ["TRAILER_PAGINA"] = "1"
    import datos_analisis as da
    da.BASE = os.path.join(destino, "analisis")
    with open(os.path.join(da.BASE, "material.json"), encoding="utf-8") as f:
        items = json.load(f)["items"]
    ls = leer_lineas(os.path.join(destino, "lineas.txt"))
    # cómo se llamaba cada archivo a esa hora: se deshacen los cambios de nombre de después
    cuando, por_ruta = None, {}
    with open(os.path.join(da.BASE, "nombres.json"), encoding="utf-8") as f:
        for e in json.load(f):
            if e.get("fecha", "") >= "%s %s" % (dia, de):
                cuando = min(cuando or e["fecha"], e["fecha"])
                por_ruta.update({os.path.normcase(z): x for x, z in e.get("cambios") or ()})
    entonces = []
    for i in items:
        r, n = i["ruta"], i.get("nombre")
        while os.path.normcase(r) in por_ruta:
            r = por_ruta.pop(os.path.normcase(r))
            n = os.path.basename(r)
        # (y con la hora que decía su cámara: la de las de reloj mal puesto la calcula el análisis al clasificar)
        entonces.append(dict(i, nombre=n, ruta=i["ruta"], hora=(i.get("hora_camara") if i.get("reloj") == "dudoso" else None) or i.get("hora")))
    vids = [i for i in entonces if i.get("tipo") != "foto"]
    por, seg_cambio = {i["nombre"]: i for i in vids}, _seg(cuando[11:]) if cuando and cuando[:10] == dia else 1e9
    out, caras_l = [], []

    def pon(s, f, *x, a=out):
        t = []
        f(*x, t.append)
        a.extend((s, y) for y in t)
    vistos, oidos, rev, cs, nt, dia_t, ya_caras = set(), {}, [], [], 1, -99.0, False
    for s, x in ls:
        m = re.match(r"^\s*(\d+)/(\d+)\s+(\S.*?) \| ", x)
        if m and m.group(3) in por and m.group(3) not in vistos:
            vistos.add(m.group(3))
            pon(s, da.anotar, por[m.group(3)])
        m = re.match(r"^\s*oído (\d+)/(\d+)\s+(\S.*?): ", x)
        if m and m.group(3) in por:
            oidos[int(m.group(1))], nt = (s, m.group(3)), int(m.group(2))
        m = re.match(r"^\s*IA revisión (\d+)/(\d+)", x)
        if m and (not rev or int(m.group(2)) >= rev[-1][2]):
            rev.append((int(m.group(1)), s, int(m.group(2))))
        if re.match(r"^\s*personas \d+/\d+|^Personas reconocidas|^Reconociendo a las personas", x) and not ya_caras:
            cs.append(s)                             # (la primera vuelta: luego se miran las capturas para la intro)
            ya_caras = x.startswith("Personas")
        if re.match(r"^(MAQUILLAJE|IGLESIA|FIESTA) ", x) and s - dia_t > 3:
            dia_t = s
            pon(s, da.anotar_dia, [dict(e, hora=i.get("hora")) for e, i in zip(entonces, items)] if s < seg_cambio else items)
    # el oído: los que dijo el registro, a su hora; los demás entre medias, de más largo a más corto (así escucha)
    con = [i for i in vids if i.get("oido") is not None]
    libres = sorted((i["nombre"] for i in con if i["nombre"] not in {n for _s, n in oidos.values()}), key=lambda n: -por[n]["dur"])
    marcas = sorted(oidos)
    for k in range(1, nt + 1) if oidos else ():
        if k in oidos:
            s, n = oidos[k]
        elif libres:
            q = bisect.bisect_left(marcas, k)
            a, b = marcas[max(0, q - 1)], marcas[min(q, len(marcas) - 1)]
            s = oidos[a][0] + (oidos[b][0] - oidos[a][0]) * (k - a) / float(max(1, b - a)) if b > a else oidos[a][0]
            n = libres.pop(0)
        else:
            continue
        pon(s, da.anotar_oido, por[n])
    # cuadro por cuadro: de la más larga a la más corta; cada toma sale cuando ya se miraron sus cuadros
    orden = sorted((i for i in vids if (i.get("ia") or {}).get("instantes")), key=lambda i: -i["dur"])
    total, va, ks = sum(len(i["ia"]["instantes"]) for i in orden), 0, [k for k, _s, _n in rev]
    for i in orden if rev else ():
        va += len(i["ia"]["instantes"])
        pon(rev[min(bisect.bisect_left(ks, va * rev[-1][2] / float(total)), len(rev) - 1)][1], da.anotar_mirada, i)
    # las caras: las huellas y los recortes que dejó (cuadros/_caras)
    try:
        import caras
        # (25-dic, mejora 3071) cada huella en su archivo: la de ahora y, si ese evento no la tiene, la de antes
        f3 = os.path.join(an, "caras_v3.json")
        with open(f3 if os.path.isfile(f3) else os.path.join(an, "caras.json"), encoding="utf-8") as f:
            j = json.load(f)
        version, medias = j.get("version"), j.get("personas") or {}
        huellas = {k: [caras._DeAntes(c, medias) if isinstance(c, dict) else c for c in h] for k, h in j["huellas"].items()}
        cambios, por_h, van = da.cambios_de_nombre(an), {}, []
        de_nombre = {}
        for k in huellas:
            de_nombre.setdefault(k.rsplit("|", 1)[0], []).append((int(k.rsplit("|", 1)[1]), k))
        dst = os.path.join(da.BASE, "cuadros", "_caras")
        os.makedirs(dst, exist_ok=True)
        for i in entonces:
            t = da._tam(i["ruta"])
            k = next((k for n in [os.path.basename(i["ruta"]), i["nombre"]] + da.nombres_de_antes(i["ruta"], cambios) + [i.get("nombre_original")]
                      for z, k in de_nombre.get(n, ()) if not t or abs(z - t) <= da._Cuadros.CERCA), None)
            if k is None:
                continue
            por_h["%s|1" % i["nombre"]] = huellas[k]
            suyas = [da._nombre_recorte(h) for h in huellas[k]]
            for r in suyas:
                if os.path.isfile(os.path.join(an, "cuadros", "_caras", r)):
                    shutil.copy2(os.path.join(an, "cuadros", "_caras", r), os.path.join(dst, r))
            suyas = [r for r in suyas if os.path.isfile(os.path.join(dst, r))]
            if suyas:
                van.append((i["nombre"], {"c": [[r, 100] for r in suyas]}))
        if cs and por_h:
            for q, (n, j) in enumerate(van):
                caras_l.append((cs[0] + (cs[-1] - cs[0]) * q / float(max(1, len(van) - 1)), da._linea("cara", n, j)))
            todas, de_g, _c, nombre = caras._grupos(por_h, version)
            pon(cs[-1] + 1, da.anotar_personas, por_h, todas, de_g, nombre, a=caras_l)
    except (OSError, ValueError, KeyError) as e:
        print("sin caras: %r" % e)
    for archivo, cuales in (("lineas_nuevas.txt", out), ("lineas_caras.txt", caras_l)):
        with open(os.path.join(destino, archivo), "w", encoding="utf-8") as f:
            f.write("".join("%s %s\n" % (time.strftime("%H:%M:%S", time.gmtime(s)), x) for s, x in sorted(cuales, key=lambda y: y[0])))
    cuenta = {}
    for _s, x in out + caras_l:
        cuenta[x.split()[0]] = cuenta.get(x.split()[0], 0) + 1
    print("líneas de la página: %s" % " · ".join("%s %d" % x for x in sorted(cuenta.items())))


# ------------------------------------------------------------------------------------------------ el reloj y las líneas
class Reloj:
    """La hora de lo grabado: lo que mira time.time() dentro de progreso.py, trailer_xv y los módulos de datos."""

    def __init__(self, dia):
        self.cero = time.mktime(time.strptime(dia + " 00:00:00", "%Y-%m-%d %H:%M:%S"))
        self.s = 0.0

    def time(self):
        return self.cero + self.s


class _Tiempo:
    """El módulo time con el reloj de lo grabado (strftime sin hora = la de ahora de lo grabado)."""

    def __init__(self, reloj):
        self._r = reloj

    def __getattr__(self, n):
        return getattr(time, n)

    def time(self):
        return self._r.time()

    def strftime(self, f, t=None):
        return time.strftime(f, time.localtime(self._r.time()) if t is None else t)

    def localtime(self, s=None):
        return time.localtime(self._r.time() if s is None else s)


def leer_lineas(archivo):
    out = []
    with open(archivo, encoding="utf-8") as f:
        for x in f.read().split("\n"):
            m = re.match(r"^(\d{2}:\d{2}:\d{2}) (.*)$", x)
            if m:
                out.append((float(_seg(m.group(1))), m.group(2)))
    return out


def _tipo_de(donde):
    """El tipo del evento grabado (grabacion.json; los primeros no lo traen: eran XV)."""
    try:
        with open(os.path.join(donde, "grabacion.json"), encoding="utf-8") as f:
            return json.load(f).get("tipo") or "xv"
    except OSError:
        return "xv"


def _rutas_de(donde, items, hoy):
    """{nombre: (ruta, tipo)} como lo tiene la ventana: el nombre de ahora y, en vivo, el que llevaba al analizarse."""
    import datos_analisis as da
    cambios = da.cambios_de_nombre(os.path.join(donde, "analisis"))
    return {n: (i["ruta"], i["tipo"]) for i in items if i.get("ruta")
            for n in ([i.get("nombre")] + ([] if hoy else (da.nombres_de_antes(i["ruta"], cambios) or [i.get("nombre_original")])[:1])) if n}


def rearmado(donde, items):
    """Las líneas de volver a armar un evento YA analizado, con los tiempos de uno de verdad (22-dic, 05:40): las dice el
    mismo código del análisis (analizar_material._resumen_log, repaso y repaso_ia, que llaman a datos_analisis.anotar…) con
    lo grabado. «Quién es quién», de las líneas grabadas, con los nombres de hoy."""
    os.environ["TRAILER_PAGINA"] = "1"
    import analizar_material as am
    import datos_analisis as da
    import metadatos
    da.BASE = os.path.join(donde, "analisis")        # (de ahí salen también los nombres de antes: cambios_de_nombre)
    metadatos._TIPO.update(v=_tipo_de(donde), t=time.time() + 86400)      # («novia», dicho como en su evento)
    cero, out = 15 * 3600 + 55 * 60, []

    def a(s):
        return lambda x: out.append((float(cero + s), x))
    vids, hoy = sum(1 for i in items if i.get("tipo") != "foto"), {i.get("nombre_original"): i.get("nombre") for i in items}
    fotos = sum(1 for i in items if i.get("tipo") == "foto" and str(i.get("camara") or "").upper() != am.CAPTURA_CAMARA)     # (como él)
    ya = "Material YA ANALIZADO: %d videos y %d fotos (no se vuelven a analizar): directo a las plantillas." % (vids, fotos)
    gente = [m.group(1) for r in sorted(glob.glob(os.path.join(donde, "lineas*.txt"))) for _s, x in leer_lineas(r)
             for m in [re.match(r"\s*@personas \| (.*)$", x)] if m][-1:]
    for g in gente:
        j = json.loads(g)
        for p in j.get("p") or []:
            p[1] = [[c, hoy.get(n) or n] for c, n in p[1]]
        gente = ["  @personas | " + json.dumps(j, ensure_ascii=False, separators=(",", ":"))]
    a(2)("== Analizando material ==")
    a(2)(ya)
    for s in (4, 13):
        for g in gente:
            a(s)(g)
    am._resumen_log(items, a(7))
    a(8)("DaVinci se abre de fondo mientras se ordena el material.")
    am.repaso({"items": items}, a(8))
    am.repaso_ia({"items": items}, a(8))
    a(11)(ya)
    am._resumen_log(items, a(40))
    a(40)("== Plan previo ==")
    a(44)("== Conectando con DaVinci Resolve ==")
    a(50)("== Armando timelines ==")
    a(75)("== Plantillas: PRUEBA ==")
    return sorted(out, key=lambda x: x[0])


# ------------------------------------------------------------------------------------------------ la ventana simulada
METODOS = ("_evento_trabajo", "_nombre_version", "_miniatura_de", "_mini_pendientes", "_escenas", "_escena_falla",
           "_escenas_linea", "_escenas_empezar", "_escenas_esperar", "_escenas_terminar", "_url_de_ruta", "_refrescar_avance",
           "_versiones_vista", "_poner_eta", "_rutas_vista", "_agregar_version", "_nombres_entrega", "_horas_versiones",
           "_dato_de_paso", "_salio_del_render")
#           (23-dic) sin «_rutas_vista» ninguna tarjeta pasaba de «Armando…»: _versiones_vista fallaba callada en cada línea
CONSTANTES = ("MINI_ADELANTE",)


def _ventana_simulada(tx, extra):
    """Una clase con los métodos de Ventana que alimentan la página, tal como están HOY en trailer_xv.py (Ventana vive
    dentro de app(): no se puede importar)."""
    with open(tx.__file__, encoding="utf-8") as f:
        arbol = ast.parse(f.read())
    app = next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == "app")
    ven = next(n for n in ast.walk(app) if isinstance(n, ast.ClassDef) and n.name == "Ventana")
    cuerpo = [n for n in ven.body if (isinstance(n, ast.FunctionDef) and n.name in METODOS) or
              (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in CONSTANTES for t in n.targets))]
    clase = ast.ClassDef(name="Sacada", bases=[], keywords=[], body=cuerpo, decorator_list=[])
    if hasattr(ven, "type_params"):
        clase.type_params = []
    mod = ast.fix_missing_locations(ast.Module(body=[clase], type_ignores=[]))
    espacio = dict(tx.__dict__)
    espacio.update(extra)
    exec(compile(mod, tx.__file__, "exec"), espacio)
    return espacio["Sacada"]


def main():
    _a_los_rapidos()
    ap = argparse.ArgumentParser(add_help=True, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nombre")
    ap.add_argument("mas", nargs="*")
    ap.add_argument("--dia", default="")
    ap.add_argument("--de", default="00:00:00")
    ap.add_argument("--a", default="23:59:59")
    ap.add_argument("--tramos", default="")
    ap.add_argument("--fotos", default="")
    ap.add_argument("--cada", type=float, default=0.0)
    ap.add_argument("--video", default="")
    ap.add_argument("--tam", default="2293x960")
    ap.add_argument("--dpr", type=float, default=1.5)
    ap.add_argument("--cps", type=int, default=30)
    ap.add_argument("--ancho", type=int, default=1720)
    ap.add_argument("--sin", default="")
    ap.add_argument("--quieto", action="store_true")
    ap.add_argument("--escena", default="", help="solo esa escena de datos_analisis, sin turnos (moviola, dia, caras, mural…)")
    ap.add_argument("--espera", action="store_true", help="la tira de la sala de espera (AnalisisEspera.qml)")
    ap.add_argument("--rearmado", action="store_true", help="volver a armar ese evento, ya analizado (las líneas las dice el análisis)")
    ap.add_argument("--lineas", default="")
    ap.add_argument("--salida", default="")
    ap.add_argument("--coste", action="store_true", help="ms de procesador del hilo de la ventana en cada cuadro")
    ap.add_argument("--evento", default="")
    ap.add_argument("--versiones", default="", help="los videos que se arman, como los llama la ventana: «30min,VERTICAL 1min,AUTOMATICO 1»")
    ap.add_argument("--base", default=INSTALADO)
    ap.add_argument("--recorte", default="", help="x,y,ancho,alto de la ventana (en puntos) para las fotos y el video")
    ap.add_argument("--python", default="", help="código que corre con «v» (ventana), «raiz» y «reloj» en cada foto")
    ap.add_argument("--fluidez", default="", help="escena@HH:MM:SS+segundos,… : la ventana de verdad, medida")
    ap.add_argument("--pantalla", action="store_true", help="con --fluidez: en la pantalla (si no, fuera de la vista)")
    ap.add_argument("--como", default="antes,ahora", help="con --fluidez: qué medir")
    ap.add_argument("--dentro", default="", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.nombre == "grabar":
        if not a.mas or not a.dia:
            ap.error("grabar pide un nombre y el día: grabar <nombre> --dia 2026-12-22 --de 14:16:50 --a 15:50:10")
        return grabar(a.mas[0], a.dia, a.de, a.a, a.base)
    if a.fluidez:
        return _fluidez_dentro(a) if a.dentro else fluidez(a)
    return _repetir(a)


# ------------------------------------------------------------------------------------------------ la fluidez
def _plan(texto):
    """«moviola@14:17:33+7,…» -> [(escena, desde (s del día), cuánto)]"""
    out = []
    for x in texto.split(","):
        escena, resto = x.strip().split("@")
        desde, dura = resto.split("+")
        out.append((escena, float(_seg(desde)), float(dura)))
    return out


def _minis_grabadas(donde, items):
    """Los videos de lo grabado pueden ya no estar en su sitio: la miniatura de esa toma sale del cuadro que guardó el
    análisis. Sin esto, la página de siempre («antes») salía sin la foto de cada toma ni su luz de fondo, que en el programa
    sí lleva: se veía peor y gastaba menos de lo que gasta."""
    import datos_analisis as da
    import miniaturas
    cu, real = da._Cuadros(os.path.join(donde, "analisis"), True), miniaturas.varias
    de = {i["ruta"]: (i.get("nombre_original"), i.get("nombre")) for i in items
          if i.get("ruta") and not os.path.isfile(i["ruta"])}

    def varias(pedidos, *x, **y):
        out = real(pedidos, *x, **y)
        for p in pedidos:
            c = next((c for c in (cu.de(n, float("inf")) for n in de.get(p[0], ()) if n) if c), None) if p else None
            if c:
                out[p[0]] = (min(c, key=lambda q: abs(q[0] - p[2])) if p[2] is not None else c[len(c) * 2 // 5])[1]
        return out
    miniaturas.varias = varias


def _espera_y_cuenta(p, inf, tope):
    """Espera a la ventana de prueba y, DESDE FUERA, apunta cada segundo lo que lleva gastado cada hilo suyo (contarlos
    dentro la paraba 60 ms). Devuelve [(hora, {id: segundos de procesador})]."""
    import psutil
    out, fin = [], time.time() + tope
    while p.poll() is None:
        if time.time() > fin:
            raise subprocess.TimeoutExpired(p.args, tope)
        try:
            with open(os.path.join(inf, "proceso.txt"), encoding="utf-8") as f:
                quien = int(f.read())                    # (el de adentro: un python de entorno lanza otro)
            out.append((time.time(), {h.id: h.user_time + h.system_time for h in psutil.Process(quien).threads()}))
        except (OSError, ValueError, psutil.Error):
            pass
        time.sleep(1.0)
    return out


def _por_hilo(cuentas, inf):
    """{fase: {hilo: % de procesador}} («Qt y la tarjeta»: los hilos que no son de Python)."""
    try:
        with open(os.path.join(inf, "hilos.json"), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return {}

    def van(h, t):                                       # lo gastado a esa hora, entre las dos cuentas de al lado
        a = max((c for c in cuentas if c[0] <= t), key=lambda c: c[0], default=cuentas[0])
        b = min((c for c in cuentas if c[0] >= t), key=lambda c: c[0], default=cuentas[-1])
        x, y = a[1].get(h, 0.0), b[1].get(h, a[1].get(h, 0.0))
        return x + (y - x) * ((t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0.0)
    out = {}
    for (n, t0), (_n, t1) in zip(j["marcas"], j["marcas"][1:]):
        d = out[n] = {}
        for h in {h for t, c in cuentas if t0 - 1.5 <= t <= t1 + 1.5 for h in c}:
            quien = j["quien"].get(str(h), "Qt y la tarjeta")
            d[quien] = d.get(quien, 0.0) + max(0.0, van(h, t1) - van(h, t0)) / max(0.1, t1 - t0) * 100
    return out


def fluidez(a):
    base = os.path.join(PRUEBAS, "_fluidez")
    plan, informes = _plan(a.fluidez), {}
    for como in a.como.split(","):
        datos, inf = os.path.join(base, como, "datos"), os.path.join(base, como)
        shutil.rmtree(inf, ignore_errors=True)
        os.makedirs(os.path.join(datos, "analisis"))
        with open(os.path.join(datos, "analisis", "estado_programa.json"), "w", encoding="utf-8") as f:
            json.dump({"renderizar": False}, f)
        env = dict(os.environ, TRAILER_DATOS=datos, TRAILER_BASE=os.path.join(inf, "trabajo"), TRAILER_MEDIR_FLUIDEZ=inf,
                   TRAILER_MEDIR_FLUIDEZ_RECORRIDO="analisis", TRAILER_VISION_MODELO="ninguno", TRAILER_LIBERAR="0",
                   TRAILER_AVISOS="0", TRAILER_IA_DESCARGA="0", TRAILER_ADELANTAR_DAVINCI="0", TRAILER_DAVINCI_SIN_VENTANA="0",
                   TRAILER_SIN_DAVINCI="1", TRAILER_SITIO="0", TRAILER_PREANALISIS="0", TRAILER_NO_ESCRIBIR_MATERIAL="1",
                   TRAILER_QUIETO="1" if a.quieto else "0", PYTHONIOENCODING="utf-8")
        for n in re.findall(r"\d+", a.sin):
            env["TRAILER_MEJORA_%s" % n] = "0"
        orden = [sys.executable, os.path.abspath(__file__), a.nombre, "--fluidez", a.fluidez, "--dentro", como, "--tam", a.tam]
        orden += ["--rearmado"] if a.rearmado else []
        p, cuentas = subprocess.Popen(orden + (["--pantalla"] if a.pantalla else []), env=env), []
        try:
            cuentas = _espera_y_cuenta(p, inf, 45 + sum(x[2] + 4 for x in plan))
        except subprocess.TimeoutExpired:
            p.kill()                                     # (la ventana de prueba, abierta aquí mismo)
            print("«%s» no terminó a tiempo: se cerró" % como)
        ruta = os.path.join(inf, "fluidez.json")
        if os.path.isfile(ruta):
            with open(ruta, encoding="utf-8") as f:
                informes[como] = json.load(f)
            informes[como]["hilos"] = _por_hilo(cuentas, inf) if cuentas else {}
    print("%-9s %-7s %6s %9s %11s %9s %12s" % ("escena", "", "CPU %", "cuadros/s", "p95 ms", "peor ms", "> 30 ms"))
    for escena, _d, _s in plan:
        for como, j in informes.items():
            fa = next((x for x in j["fases"] if x["fase"] == escena), None)
            if fa is None:
                continue
            q = (fa.get("qml") or {}).get("Trabajo.qml") or [0, 0, 0, 0, 0]
            largos = [x for x in j.get("largos") or [] if x[1] == escena]
            huecos = [h for h in j.get("huecos") or [] if h[1] == escena and h[2] > 30]
            print("%-9s %-7s %6d %9d %11.1f %9.1f %5d cuadros, %d huecos (peor %.0f)" % (
                escena, como, fa["cpu"], q[1], q[3], q[4], len(largos), len(huecos), max([h[2] for h in huecos] or [0])))
            print("%18s%s" % ("", " · ".join("%s %.1f %%" % (n, v) for n, v in sorted(
                (j.get("hilos") or {}).get(escena, {}).items(), key=lambda x: -x[1]) if v >= 0.2)))
    return 0


def _fluidez_dentro(a):
    _a_los_rapidos()                                     # (la ventana de verdad está a la vista: va en ellos)
    donde = a.nombre if os.path.isdir(a.nombre) else os.path.join(PRUEBAS, a.nombre)
    ancho, alto = [int(x) for x in a.tam.split("x")]
    for c in ("herramientas", "interfaz", "nucleo"):
        sys.path.insert(0, os.path.join(PROG, c))
    from PySide6.QtCore import Qt, QThread, QTimer
    from PySide6.QtWidgets import QWidget
    import medir_fluidez as mf
    if not a.pantalla:
        ensena = QWidget.show

        def show(self):
            if self.isWindow():                          # a la derecha de la pantalla principal: su misma escala, sin verse
                self.setAttribute(Qt.WA_ShowWithoutActivating, True)
                self.move(4000, 40)
            return ensena(self)
        QWidget.show = show
    with open(os.path.join(donde, "grabacion.json"), encoding="utf-8") as f:
        cero = time.mktime(time.strptime(json.load(f)["dia"] + " 00:00:00", "%Y-%m-%d %H:%M:%S"))
    with open(os.path.join(donde, "analisis", "material.json"), encoding="utf-8") as f:
        items = json.load(f).get("items") or []
    mapa = _rutas_de(donde, items, a.rearmado)
    if a.rearmado:
        sys.path.insert(0, os.path.join(PROG, "analisis"))
    lineas = rearmado(donde, items) if a.rearmado else sorted((x for r in [os.path.join(donde, "lineas.txt")] + sorted(glob.glob(os.path.join(donde, "lineas_*.txt")))
                     for x in leer_lineas(r)), key=lambda x: x[0])
    lineas = [x for x in lineas if not x[1].startswith("==")]
    va = {"k": 0, "s": 0.0, "t0": 0.0, "fin": 0.0}
    _minis_grabadas(donde, items)
    fase, marcas, quien, inf = mf.Guion._fase, [], {}, os.environ["TRAILER_MEDIR_FLUIDEZ"]
    with open(os.path.join(inf, "proceso.txt"), "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))

    def con_hilos(g, nombre, accion=None):               # cuándo empieza cada fase y cómo se llama cada hilo (_por_hilo)
        import threading
        marcas.append((nombre, time.time()))
        quien.update({h.native_id: h.name for h in threading.enumerate()})
        quien[threading.main_thread().native_id] = "ventana"
        if nombre == "fin":
            with open(os.path.join(inf, "hilos.json"), "w", encoding="utf-8") as f:
                json.dump({"marcas": marcas, "quien": quien}, f, ensure_ascii=False)
        return fase(g, nombre, accion)
    mf.Guion._fase = con_hilos

    def ahora():
        return va["s"] + time.time() - va["t0"]

    def programar(g):
        w = g.w
        import datos_analisis as da
        da.BASE, da.RELOJ = os.path.join(donde, "analisis"), lambda: cero + ahora()
        w._rutas_mat_al_dia = lambda *x, **y: None
        if not a.pantalla:
            w.resize(ancho, alto)
            w.move(4000, 40)

        def pasa(hasta):
            while va["k"] < len(lineas) and lineas[va["k"]][0] <= hasta:
                va["k"] += 1
                w._linea(lineas[va["k"] - 1][1])

        def arranca():
            va.update(s=lineas[0][0], t0=time.time())
            w._rutas_mat = dict(mapa)
            if a.dentro == "antes":
                w._esc_datos = []                        # sin las escenas nuevas: la página de siempre
            empieza, QThread.start = QThread.start, lambda *x, **y: None      # nada se arma: solo la página
            try:
                w._arrancar_vista({"evento": "PRUEBA"}, True, "Medida de fluidez")
            finally:
                QThread.start = empieza
            w._rutas_mat = dict(mapa)

        def salta(escena, s, dura):
            da.FORZAR = escena
            va.update(s=s, t0=time.time(), fin=s + dura + 3.0)
            pasa(s)
        vive = QTimer(w)
        vive.timeout.connect(lambda: pasa(min(ahora(), va["fin"])) if va["fin"] else None)
        vive.start(60)
        g._vive = vive
        pasos, t = [(4.0, "Inicio quieto", None), (1.0, "entra la página", arranca)], 0.0
        for escena, s, dura in _plan(a.fluidez):
            pasos += [(pasos[-1][3] if len(pasos[-1]) > 3 else 2.5, "entra " + escena, lambda e=escena, s=s, d=dura: salta(e, s, d), 3.0),
                      (3.0, escena, None, dura)]
        pasos.append((pasos[-1][3], "fin", g._terminar))
        for p in pasos:
            t += p[0]
            g._a_su_hora(int(t * 1000), lambda n=p[1], f=p[2]: g._fase(n, f))
    mf.Guion._programar_analisis = programar
    import trailer_xv
    sys.argv = sys.argv[:1]
    return trailer_xv.main()


def _a_los_rapidos():
    """Este proceso, sin el ahorro automático de Windows: a lo que no tiene ventana a la vista lo manda a los núcleos lentos, y
    con otras pruebas a la vez están llenos (MEDIDO 23-dic: la misma cuenta, 2,1 s ahí y 0,15 en uno rápido, que estaba libre)."""
    try:
        import ctypes
        from ctypes import wintypes as w

        class Ahorro(ctypes.Structure):
            _fields_ = [("Version", w.ULONG), ("ControlMask", w.ULONG), ("StateMask", w.ULONG)]
        k, q = ctypes.windll.kernel32, Ahorro(1, 1, 0)                     # EXECUTION_SPEED, apagado
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetProcessInformation(ctypes.c_void_p(k.GetCurrentProcess()), 4, ctypes.byref(q), ctypes.sizeof(q))      # ProcessPowerThrottling
    except Exception:
        pass


def _hilos_despiertos():
    """Los hilos de este proceso que van por debajo de lo normal, a lo normal (Windows). Qt carga las imágenes en uno de la
    prioridad más baja (QQuickPixmapReader): VISTO el 23-dic, con el equipo ocupado no le tocaba turno y las capturas salían
    con el centro vacío —sin ondas, ni caras, ni mural—, como si la escena no tuviera datos."""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes as w

        class Hilo(ctypes.Structure):
            _fields_ = [("dwSize", w.DWORD), ("uso", w.DWORD), ("id", w.DWORD), ("proceso", w.DWORD), ("base", w.LONG), ("delta", w.LONG),
                        ("banderas", w.DWORD)]
        k, h, yo = ctypes.windll.kernel32, Hilo(), os.getpid()
        k.CreateToolhelp32Snapshot.restype = k.OpenThread.restype = ctypes.c_void_p
        foto = k.CreateToolhelp32Snapshot(4, 0)
        h.dwSize, sigue = ctypes.sizeof(h), k.Thread32First(ctypes.c_void_p(foto), ctypes.byref(h))
        while sigue:
            if h.proceso == yo:
                t = k.OpenThread(0x60, False, h.id)
                if t and -15 <= k.GetThreadPriority(ctypes.c_void_p(t)) < 0:
                    k.SetThreadPriority(ctypes.c_void_p(t), 0)
                if t:
                    k.CloseHandle(ctypes.c_void_p(t))
            sigue = k.Thread32Next(ctypes.c_void_p(foto), ctypes.byref(h))
        k.CloseHandle(ctypes.c_void_p(foto))
    except Exception:
        pass


def _ciclos():
    """Lo que ha trabajado este hilo, en ciclos (el reloj de procesador de Windows va de 15 en 15 ms: no sirve para un cuadro)."""
    import ctypes
    n = ctypes.c_uint64()
    ctypes.windll.kernel32.QueryThreadCycleTime(ctypes.c_void_p(-2), ctypes.byref(n))
    return n.value


def _ciclos_por_ms():
    mejor = 0.0
    for _ in range(6):
        t, c = time.perf_counter(), _ciclos()
        while time.perf_counter() - t < 0.02:
            pass
        mejor = max(mejor, (_ciclos() - c) / ((time.perf_counter() - t) * 1000.0))
    return mejor or 1.0


def _repetir(a):
    _a_los_rapidos()
    # (22-dic: dos se quedaron abiertos tres horas) un tope que no depende de Qt: 4 min y 6 veces lo que se pide ver
    import faulthandler
    faulthandler.dump_traceback_later(240 + 8 * a.tramos.count("+") + 6 * sum(float(x) for x in re.findall(r"\+([\d.]+)", a.tramos)), exit=True)
    donde = a.nombre if os.path.isdir(a.nombre) else os.path.join(PRUEBAS, a.nombre)
    with open(os.path.join(donde, "grabacion.json"), encoding="utf-8") as f:
        ficha = json.load(f)
    salida = os.path.abspath(a.salida or os.path.join(PROG, "datos", "pruebas", "escenas", "salida"))
    os.makedirs(salida, exist_ok=True)
    # (23-dic) una escena con sus «versiones» lleva su propio estado: en la carpeta de todos, otra prueba a la vez leía el suyo
    datos = os.path.join(donde if ficha.get("versiones") else PRUEBAS, "_datos")
    os.makedirs(os.path.join(datos, "analisis"), exist_ok=True)
    for d in glob.glob(os.path.join(datos, "escenas_*")):      # lo que dejó dibujado una prueba que se cortó a medias
        try:
            if time.time() - os.path.getmtime(d) > 3600:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:                                        # otra prueba a la vez ya la quitó
            pass
    os.environ.update(TRAILER_DATOS=datos, TRAILER_LIBERAR="0", TRAILER_AVISOS="0", TRAILER_IA_DESCARGA="0",
                      TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_QUIETO="1" if a.quieto else "0",
                      QT_SCALE_FACTOR=str(a.dpr), QT_ENABLE_HIGHDPI_SCALING="0")
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false")
    for n in re.findall(r"\d+", a.sin):
        os.environ["TRAILER_MEJORA_%s" % n] = "0"
    for c in ("nucleo", "interfaz", "analisis", "armado", "entrega", "herramientas"):
        sys.path.insert(0, os.path.join(PROG, c))
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # debajo de lo normal
    except Exception:
        pass
    import rutas  # noqa: F401
    from PySide6.QtCore import QElapsedTimer, QEventLoop, Qt, QTimer, QVariantAnimation
    from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter
    from PySide6.QtWidgets import QApplication, QWidget
    import trailer_xv as tx
    import progreso
    import piezas
    import qt_kit
    import barra_qml

    app = QApplication.instance() or QApplication(sys.argv[:1])
    familias = QFontDatabase.families()
    letra = next((x for x in ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI") if x in familias), "")
    if letra:
        app.setFont(QFont(letra))

    # el tiempo de las animaciones: 16 ms por paso, pase lo que pase (el reloj de animaciones de Qt en «tiempo parejo»;
    # QAnimationDriver, lo documentado para dibujar fuera de pantalla, no viene en PySide6). Una animación sonda dice
    # cuánto avanzó de verdad cada paso
    class Paso:
        def __init__(self):
            import ctypes
            import PySide6
            d = ctypes.WinDLL(os.path.join(os.path.dirname(PySide6.__file__), "Qt6Core.dll"))
            inst = getattr(d, "?instance@QUnifiedTimer@@SAPEAV1@XZ")
            inst.restype = ctypes.c_void_p
            self._p = inst()
            parejo = getattr(d, "?setConsistentTiming@QUnifiedTimer@@QEAAX_N@Z")
            parejo.argtypes, parejo.restype = [ctypes.c_void_p, ctypes.c_bool], None
            parejo(self._p, True)
            self._paso = getattr(d, "?updateAnimationTimers@QUnifiedTimer@@QEAAXXZ")
            self._paso.argtypes, self._paso.restype = [ctypes.c_void_p], None
            self.sonda = QVariantAnimation()
            self.sonda.setStartValue(0.0)
            self.sonda.setEndValue(1.0)
            self.sonda.setDuration(2 ** 30)
            self.sonda.start()

        def avanzar(self, ms=5):
            """Un paso; devuelve los segundos que avanzaron las animaciones."""
            antes = self.sonda.currentTime()
            self._paso(self._p)
            app.processEvents(QEventLoop.AllEvents, ms)
            return (self.sonda.currentTime() - antes) / 1000.0

    reloj = Reloj(ficha["dia"])
    falso = _Tiempo(reloj)
    progreso.time = falso
    Sacada = _ventana_simulada(tx, {"Qt": Qt, "QTimer": QTimer, "qt_kit": qt_kit, "barra_qml": barra_qml, "piezas": piezas,
                                    "time": falso, "os": os, "re": re, "TENUE": "#9DB0B6"})

    ancho, alto = [int(x) for x in a.tam.lower().split("x")]
    padre = QWidget()
    padre.setAttribute(Qt.WA_DontShowOnScreen, True)
    padre.setAttribute(Qt.WA_ShowWithoutActivating, True)
    padre.resize(ancho, alto)
    piezas.ESCALA = getattr(piezas, "ESCALA", 0.6)

    with open(os.path.join(donde, "analisis", "material.json"), encoding="utf-8") as f:
        items = json.load(f).get("items") or []
    _minis_grabadas(donde, items)

    class Ventana(Sacada, QWidget):
        def __init__(self):
            QWidget.__init__(self, padre)
            self.trabajo_qml = barra_qml.TrabajoQML(padre, tx.PASOS_VISTA, lambda: None)
            self.pasos, self.versiones = self.trabajo_qml.pasos, self.trabajo_qml.versiones
            self.trabajo, self._funcion_trabajo, self._resto, self._prog = object(), None, None, 0.0
            self._eventos, self._juicio_por, self._clips = None, {}, {}      # (_clips: sin él las tarjetas no cambiaban)
            self._fotos_t, self._fotos_n, self._notas_muro = [], [], {}
            self._rutas_mat = {}
            self._rutas_mat = _rutas_de(donde, items, a.rearmado)
            self.est, self._archivo_etq = {"tipo_evento": _tipo_de(donde)}, {}
            self._funcion_trabajo, self._clips = None, {}

        def isMinimized(self):
            return False

        def _rutas_mat_al_dia(self, espera_ms=0):
            pass

        def _acomodar(self):                         # (23-dic) sin él, la tarjeta del dron se quedaba «En cola» y sin su nombre
            pass

        def _pedir_refresco(self):
            pass

        def _mini_adelantar(self, archivo):
            pass

        def _renombres_a_la_pagina(self):
            try:
                with open(os.path.join(donde, "analisis", "nombres.json"), encoding="utf-8") as f:
                    ult = (json.load(f) or [{}])[-1]
                mapa = {os.path.basename(x): os.path.basename(y) for x, y in ult.get("cambios") or []}
                self._fotos_n = [mapa.get(n, n) for n in self._fotos_n]
                self.trabajo_qml.poner_fotos(self._fotos_t, self._fotos_n, self._notas_muro)
                self.trabajo_qml.raiz.setProperty("renombres", mapa)
            except Exception as ex:
                print("renombres:", ex)

        def _poner_prog(self, f):
            self._prog = max(self._prog, min(0.99, f))
            self.trabajo_qml.poner_progreso(self._prog)
            self._poner_eta(f)                           # (23-dic) «Listo a las… · faltan…», como en la ventana

        def _linea(self, m):
            if a.espera:                                 # como Ventana._linea_preanalisis
                self._escenas_linea(m.strip(), solo="datos_analisis")
                return
            if m.startswith("  @"):                      # como Ventana._linea: solo datos para las escenas
                self._escenas_linea(m.strip())
                if m.startswith(("  @fase ", "  @juez ")) and hasattr(self, "_dato_de_paso"):
                    self._dato_de_paso(m)
                return
            try:
                self._versiones_vista(m)
            except Exception:
                pass
            self._evento_trabajo(m)
            if self._progreso is None:                   # (ya acabó)
                return
            self._progreso.linea(m, reloj.time())
            if re.match(r"^Terminado: \d+ videos? con audio", m) and not a.espera:
                self._el_final()

        def _el_final(self):
            """(23-dic) Lo que hace Ventana._fin con la página cuando todo salió bien: sin esto, el final no se veía nunca aquí."""
            self._progreso.terminar(reloj.time())
            for c, _ in tx.PASOS_VISTA:
                if self.pasos.estado.get(c) in ("pendiente", "activo"):
                    self.pasos.poner(c, "hecho")
            for f in self.versiones.filas.values():
                f.poner("listo", "Listo", 1.0)
            self.versiones.b_cancelar.setEnabled(False)
            self.pasos.poner_detalles(tx._lo_de_cada_paso(self._progreso.estado(reloj.time())))
            self.trabajo_qml.poner_ahora("")
            self.versiones.poner_eta("Terminado a las <b>%s</b>" % falso.strftime("%H:%M"))
            self.trabajo_qml.poner_progreso(1.0)
            self.trabajo_qml.poner_final("ok", "")
            self._progreso = None

    v = Ventana()
    q = v.trabajo_qml.widget
    q.setParent(padre)
    q.move(0, 0)
    padre.show()
    v.trabajo_qml.pagina(True)
    q.resize(ancho, alto)
    raiz = v.trabajo_qml.raiz
    raiz.setProperty("evento", a.evento or ficha.get("evento") or "MIS XV")
    if not ficha.get("versiones"):                       # (una escena de antes no trae el estado de su evento)
        rutas.titulo_videos = lambda: a.evento or "MIS XV"

    # los módulos de datos leen lo GRABADO y con su reloj
    for nombre in ("datos_analisis", "datos_armado"):
        try:
            m = __import__(nombre)
        except ImportError:
            continue
        if hasattr(m, "RELOJ"):
            m.RELOJ = reloj.time
        if hasattr(m, "_prioridad_baja"):            # (con varias pruebas a la vez, un hilo por debajo de lo normal no corría: 100 veces más lento)
            m._prioridad_baja = lambda: None
        if hasattr(m, "BASE"):
            m.BASE = os.path.join(donde, "analisis")
        if nombre == "datos_analisis":
            m.FORZAR = a.escena
            m.SALIDA = os.path.join(datos, "escenas_%d" % os.getpid())      # varias a la vez no se pisan
    import registro
    # (el fallo de una escena va al registro del programa: aquí no hay, y la prueba salía «bien» con la página congelada)
    registro.info = lambda s, *x, **y: print("FALLO", s, flush=True) if str(s).startswith("Escena del") else None

    chofer = Paso()
    # un QML Timer es una pausa: si no corre NINGUNA animación, Qt la mide en tiempo real y aquí no acababa nunca. Una que
    # siempre corre (fuera de la vista) la deja en el tiempo de la página
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent
    late = QQmlComponent(barra_qml.motor_qml())
    late.setData(b"import QtQuick\nItem { NumberAnimation on x { from: 0; to: 1; duration: 60000; loops: Animation.Infinite } }", QUrl())
    late_o = late.create()
    late_o.setParent(padre)
    real = QElapsedTimer()

    espera = [0]                                         # (--coste) lo más caro de lo que llegó mientras se esperaba

    def ocupados():
        return any(getattr(d, "ocupado", lambda: False)() for _n, d in (v.__dict__.get("_esc_datos") or []))

    def asentar(ms=30, tope=4000):
        """Deja que lleguen los hilos (miniaturas, datos) y lo que se junta antes de seguir."""
        real.start()
        while real.elapsed() < ms or (real.elapsed() < tope and ocupados()):
            c0 = _ciclos() if a.coste else 0
            app.processEvents(QEventLoop.AllEvents, 10)
            if a.coste:                                  # (cada dato que llega, por su lado; la espera al otro hilo no cuenta)
                espera[0] = max(espera[0], _ciclos() - c0)
            time.sleep(0.004 if a.coste else 0.001)

    lineas = rearmado(donde, items) if a.rearmado else leer_lineas(a.lineas or os.path.join(donde, "lineas.txt"))
    if not (a.lineas or a.rearmado):                     # las que el registro no guarda (SOLO_PAGINA: «@…»), en lineas_*.txt
        nuevas = [x for r in sorted(glob.glob(os.path.join(donde, "lineas_*.txt"))) for x in leer_lineas(r)]
        lineas = sorted(nuevas + lineas, key=lambda x: x[0])       # la «@toma» va antes que el «n/50» de su segundo
    empieza = lineas[0][0]
    reloj.s = empieza
    n_vid = sum(1 for i in items if i.get("tipo") != "foto")
    tarda = {"analizar": 180, "ia": 5000, "armar": 900, "revisar": 60, "render": 600, "master": 60}
    if a.rearmado:                                       # ya analizado: la cuenta que hace el programa (_estimar_partes)
        import motor
        tarda = motor.estimar_partes(n_vid, n_vid * 0.4, ["1min"], [], True, 0, 0, False, est={})
    # (23-dic) los videos que de verdad se armaban (grabacion.json, «versiones»): con uno solo la página enseñaba «1 MIN»
    # aunque salieran siete, y la hora de fin era la de otro armado
    vers = [x.strip() for x in a.versiones.split(",") if x.strip()] or list(ficha.get("versiones") or ["1min"])
    import motor
    if ficha.get("versiones") and not a.rearmado:        # y lo que el programa estimaba con lo aprendido hasta ese día
        with open(motor.ESTADO, "w", encoding="utf-8") as f:
            json.dump(ficha.get("estado") or {}, f, ensure_ascii=False)
        with open(motor._archivo_tiempos(), "w", encoding="utf-8") as f:
            json.dump(ficha.get("tiempos") or [], f, ensure_ascii=False)
        tarda = motor.estimar_partes(n_vid, float(ficha.get("gb") or n_vid * 0.4), [x for x in vers if re.match(r"\d+min$", x)],
                                     [x[9:] for x in vers if x.startswith("VERTICAL ")], True, n_vid,
                                     sum(1 for x in vers if not re.search(r"\d+min$", x)), est={})
        for x in vers:                                   # (las plantillas se reconocen por su carpeta: rutas.es_plantilla)
            if not re.search(r"\d+min$", x):
                os.makedirs(os.path.join(datos, "plantillas_ref", re.sub(r" HORIZONTAL$", "", x)), exist_ok=True)
    mas = {"tramos": motor.tramos_analisis(tarda)} if hasattr(motor, "tramos_analisis") and ficha.get("versiones") else {}      # (mejora 2820)
    v._progreso = progreso.Progreso(tx.PASOS_VISTA, tx.ETAPAS_VISTA, tarda, vers, reloj.time(), 0 if a.rearmado else n_vid,
                                    duraciones={x: motor.duracion_version(x) for x in vers}, **mas)
    v.versiones.poner_versiones(vers)
    for x in vers:
        v.versiones.poner(x, "cola", "En espera")
    if ficha.get("versiones"):
        v._nombres_entrega(vers)
    if a.espera:
        piezas.ESCALA = max(0.42, min(1.3, min(ancho / 2048.0, alto / 1300.0)))      # como Ventana._escalar
        v._escenas_esperar()
        tira = barra_qml.EsperaQML(padre)
        tira.widget.resize(ancho - 2 * piezas.px(90), piezas.px(tira.ALTO))
        tira.widget.show()
        next(d for n, d in v._escenas() if n == "datos_analisis").poner_tira(tira.entregar)
        q, raiz = tira.widget, tira.raiz
    else:
        v._escenas_empezar({"evento": "PRUEBA"})
    v.trabajo_qml.poner_inicio(reloj.time())
    v._refrescar_avance()
    v.trabajo_qml.entrar()
    # las miniaturas de la muestra (como _fotos_trabajo): de la caché de pruebas o de los videos
    import miniaturas
    vids = [i for i in items if i.get("tipo") != "foto"][::4][:14]
    res = miniaturas.varias([(i["ruta"], i["tipo"], None) for i in vids], hilos=3)
    v._fotos_t = [res[i["ruta"]] for i in vids if i["ruta"] in res]
    v._fotos_n = [i.get("nombre_original") or i["nombre"] for i in vids if i["ruta"] in res]
    v.trabajo_qml.poner_fotos(v._fotos_t, v._fotos_n, {})

    rec = [float(x) for x in a.recorte.split(",")] if a.recorte else None
    fondo = _cielo(int(ancho * a.dpr), int(alto * a.dpr), datos)
    video = {"p": None}
    fotos = sorted(float(x) for x in a.fotos.split(",") if x.strip())
    estado = {"visto": 0.0, "n": 0, "sig": a.cada, "video": 0.0}

    def foto():
        im = q.grabFramebuffer()
        lienzo = QImage(im.size(), QImage.Format_RGB32)
        lienzo.fill(QColor("#0B0D0E"))
        p = QPainter(lienzo)
        if fondo is not None:
            p.drawImage(lienzo.rect(), fondo)
        im.setDevicePixelRatio(1.0)
        p.drawImage(0, 0, im)
        p.end()
        if rec:
            lienzo = lienzo.copy(*[int(x * a.dpr) for x in rec])
        return lienzo

    def cuadro(dt):
        """Ya avanzó dt: si toca, foto o cuadro del video."""
        estado["visto"] += dt
        estado["n"] += 1
        if estado["n"] % 60 == 2:
            _hilos_despiertos()
        toca_video = a.video and estado["visto"] >= estado["video"]
        if toca_video:
            estado["video"] += 1.0 / a.cps
        toca_foto = (fotos and estado["visto"] >= fotos[0]) or (a.cada and estado["visto"] >= estado["sig"])
        if not (toca_video or toca_foto):
            if estado["n"] % (4 if a.video else 10) == 0:      # la textura al día: las imágenes que llegan se suben al dibujar
                q.grabFramebuffer()
            return
        if toca_foto:                            # (23-dic) las imágenes se leen aparte, a su paso de verdad: con el equipo
            asentar(600)                         # ocupado la foto salía con las tarjetas en negro
        im = foto()
        if toca_foto:
            if fotos and estado["visto"] >= fotos[0]:
                fotos.pop(0)
            estado["sig"] += a.cada or 1e9
            ruta = os.path.join(salida, "%s_%05.1f_%s.jpg" % (os.path.basename(donde), estado["visto"],
                                                              time.strftime("%H%M%S", time.localtime(reloj.time()))))
            im.save(ruta, "JPG", 90)
            print("foto", ruta)
            if a.python:
                exec(a.python, {"v": v, "raiz": raiz, "reloj": reloj, "print": print})
        if toca_video:
            if video["p"] is None:
                exe = shutil.which("ffmpeg") or "ffmpeg"
                destino = a.video if os.path.isabs(a.video) else os.path.join(salida, a.video)
                video["ruta"] = destino
                video["p"] = subprocess.Popen(
                    [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s",
                     "%dx%d" % (im.width(), im.height()), "-r", str(a.cps), "-i", "-", "-vf",
                     "scale=%d:-2:flags=area" % a.ancho, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-threads", "4",
                     "-pix_fmt", "yuv420p", "-movflags", "+faststart", destino], stdin=subprocess.PIPE,
                    creationflags=0x08000000 if os.name == "nt" else 0)
            video["p"].stdin.write(bytes(im.constBits()))

    k = 0
    coste, llego, por_ms = [], [], _ciclos_por_ms() if a.coste else 1.0
    if a.coste:
        suelta = barra_qml.Buzon._soltar

        def anota(self):
            llego.extend((self._todo or self._parte or {}).keys())
            suelta(self)
        barra_qml.Buzon._soltar = anota

    def hasta(s, dibujar, veces=1.0):
        """Pasan las líneas hasta el segundo s de lo grabado; dibujando (a su ritmo) o de golpe."""
        nonlocal k
        if not dibujar:
            leidos, manda = 0, lambda ev: v.trabajo_qml.poner_eventos({a: b for a, b in ev.items() if not a.startswith("_")})
            while k < len(lineas) and lineas[k][0] < s:
                reloj.s = lineas[k][0]
                v._linea(lineas[k][1])
                if lineas[k][0] < s - 8:
                    leidos = max([leidos] + [x["n"] for x in (getattr(v, "_eventos", None) or {}).get("avisos") or []])
                k += 1
                if k % 40 == 0:
                    asentar(2)
            reloj.s = s
            ev = getattr(v, "_eventos", None) or {}
            if leidos and ev.get("avisos"):              # (23-dic) los avisos del salto ya se leyeron: salían en fila, minutos después
                quedan, ev["avisos"] = [x for x in ev["avisos"] if x["n"] > leidos], []
                manda(ev)
                asentar(150)
                ev["avisos"] = quedan
                manda(ev)
            v._refrescar_avance()
            _hilos_despiertos()
            asentar(150)
            for _ in range(90):
                chofer.avanzar(2)
            asentar(120)
            return
        cada = 0
        while reloj.s < s:
            c0 = _ciclos() if a.coste else 0
            dt = chofer.avanzar()
            va, espera[0] = _ciclos() - c0 if a.coste else 0, 0
            reloj.s += veces * dt
            hubo = False
            while k < len(lineas) and lineas[k][0] <= reloj.s:
                v._linea(lineas[k][1])
                k += 1
                hubo = True
            cada += 1
            if hubo or cada % 30 == 0:
                v._refrescar_avance()
            if hubo:
                asentar(95)                      # lo que juntan los buzones (80 ms) llega antes del cuadro siguiente
            elif cada % 12 == 0:
                asentar(1)
            if a.coste:                                  # animar y dibujar; y, aparte, lo más caro de lo que llegó en ese momento
                c0 = _ciclos()
                q.grabFramebuffer()
                coste.append((max(va + _ciclos() - c0, espera[0]) / por_ms, reloj.s, sorted(set(llego))))
                llego.clear()
                if estado["n"] % 60 == 2:
                    _hilos_despiertos()
                estado["visto"], estado["n"] = estado["visto"] + dt, estado["n"] + 1
                continue
            cuadro(dt)

    tramos = []
    for t in [x for x in a.tramos.split(",") if x.strip()] or ["%s+20" % time.strftime("%H:%M:%S", time.gmtime(empieza))]:
        m = re.match(r"^(\d{2}:\d{2}:\d{2})\+([\d.]+)(?:x([\d.]+))?$", t.strip())
        if not m:
            raise SystemExit("tramo que no entiendo: %s («14:17:40+20» o «14:43:00+15x2»)" % t)
        tramos.append((float(_seg(m.group(1))), float(m.group(2)), float(m.group(3) or 1)))
    t0 = time.time()
    for ini, seg, veces in tramos:
        hasta(ini, False)
        coste.clear()
        hasta(ini + seg * veces, True, veces)
        if coste:
            ms = sorted(c[0] for c in coste)
            print("coste %s+%g: %d cuadros · mitad %.1f ms · 95 %% %.1f · peor %.1f" % (
                time.strftime("%H:%M:%S", time.gmtime(ini)), seg, len(ms), ms[len(ms) // 2], ms[int(len(ms) * 0.95)], ms[-1]))
            for c, t, que in sorted(coste, reverse=True)[:7]:
                print("   %5.1f ms a las %s.%d  %s" % (c, time.strftime("%H:%M:%S", time.gmtime(t)), int(t * 10) % 10, " ".join(que) or "(sin datos nuevos)"))
    if video["p"] is not None:
        video["p"].stdin.close()
        video["p"].wait()
        print("video", video["ruta"], "%.1f MB" % (_tam(video["ruta"]) / 1e6))
    v._escenas_terminar()
    print("%.0f s de página en %.0f s" % (estado["visto"], time.time() - t0))
    sys.stdout.flush()
    shutil.rmtree(os.path.join(datos, "escenas_%d" % os.getpid()), ignore_errors=True)     # lo que dibujó esta prueba
    if os.name == "nt":                          # os._exit a veces se queda esperando a Qt (VISTO en el equipo): se termina ya
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.TerminateProcess(ctypes.c_void_p(k.GetCurrentProcess()), 0)
    os._exit(0)                                  # los hilos de datos y miniaturas no se esperan


def _cielo(w, h, datos):
    """Un cuadro quieto del cielo de la ventana (recursos/animaciones/cielo.mp4), para que la foto se vea como es."""
    from PySide6.QtGui import QImage
    jpg = os.path.join(datos, "cielo_%dx%d.jpg" % (w, h))
    if not os.path.isfile(jpg):
        for r in glob.glob(os.path.join(PROG, "recursos", "animaciones", "cielo*.mp4"))[:1]:
            subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", r, "-frames:v", "1",
                            "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (w, h, w, h), "-q:v", "3", jpg],
                           creationflags=0x08000000 if os.name == "nt" else 0)
    im = QImage(jpg)
    return None if im.isNull() else im


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    main()

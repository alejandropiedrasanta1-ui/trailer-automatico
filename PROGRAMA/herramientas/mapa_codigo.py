# -*- coding: utf-8 -*-
"""
mapa_codigo.py - Consultar el codigo POR TEMA sin leer archivos enteros (para ahorrar tokens), como en CineCaptions.

  mapa [palabras]     temas que encajan (compacto); mapa id=<tema> da el detalle: lo VIGENTE (lo que vale hoy, 2-dic),
                      archivos, simbolos por archivo con su linea, temas conectados y el TITULO de las 10 notas mas nuevas
  mapa id=<tema> vigente [N ...|palabras]   la(s) regla(s) vigente(s) ENTERA(S) (en «mapa id» salen cortas)
  mapa id=<tema> nota 3 [7 ...]   esa(s) nota(s) entera(s)  ·  notas: todas  ·  buscar <palabras>: las que las dicen
                      ·  historia: los titulos de las notas viejas · titulos: los de todas las reglas
  conexiones [modulo|tema]   que modulos usa y quien lo usa (sacado del codigo) y sus temas; sin nada, los centrales
  donde <nombre>      archivo:lineas, tipo y primera linea del docstring de cada funcion/clase que coincide (sin codigo)
  simbolo <nombre> [desde]   el CODIGO de esa funcion/clase/metodo solamente (Clase.metodo tambien vale)
  modulo <archivo>    que es un archivo: su descripcion y sus funciones/clases con linea
  llamadas <nombre>   quien usa esa funcion/clase (archivo:linea: codigo)
  generar             reescribe el mapa de temas de CLAUDE.md desde docs/mapa.json y avisa de simbolos que ya no existen
  anotar <tema> vigente|nota <texto|@archivo>   escribe en el mapa y regenera (sin scripts): vigente <N> <texto> la
                      cambia · quitar <N …> · simbolos a.b -c.d · en un @archivo, «---» separa varias entradas

Uso:  python PROGRAMA/herramientas/mapa_codigo.py mapa color   |   mapa id=color buscar guardian   |   conexiones vertical
      |   simbolo cdl_para   |   donde texto   |   llamadas armar_todo
"""
import ast
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent             # PROGRAMA (esto esta en PROGRAMA/herramientas)
BASE = RAIZ.parent
MAPA = RAIZ / "docs" / "mapa.json"
CLAUDE = BASE / "CLAUDE.md"
SALTAR = {"datos", "__pycache__", "recursos", "recursos_protegidos", "respaldo_pc", "plugins", "claves_privadas"}  # (1.9.40) el respaldo y los packs no son codigo
INICIO, FIN = "<!-- MAPA:INICIO (lo escribe PROGRAMA/herramientas/mapa_codigo.py generar) -->", "<!-- MAPA:FIN -->"


def _norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")


def _archivos():
    """Los .py del programa SIN entrar en SALTAR (1.9.40: rglob recorria los 47 GB del respaldo antes de descartarlo)."""
    out = []
    for raiz, dirs, archivos in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in SALTAR and not d.startswith(".")]
        out += [Path(raiz) / f for f in archivos if f.endswith(".py")]
    return sorted(out)


def indice():
    """[(nombre_completo, tipo, ruta_relativa, ini, fin, doc1)] de todas las funciones, clases y metodos. (25-dic) Lo leido de cada
    archivo se guarda con su fecha y su tamaño en datos/cache/indice_mapa.json: leer 268 archivos cada vez eran 7-10 s."""
    out = []
    guardado, nuevo, cambio = {}, {}, False
    cache = RAIZ / "datos" / "cache" / "indice_mapa.json"
    try:
        guardado = json.loads(cache.read_text(encoding="utf-8"))
    except Exception:
        pass
    for p in _archivos():
        rel = p.relative_to(BASE).as_posix()
        try:
            s = p.stat()
            marca = [s.st_mtime_ns, s.st_size]
            g = guardado.get(rel)
            if g and g[0] == marca:
                de_este = [tuple(x) for x in g[1]]
            else:
                de_este, cambio = _simbolos_de(p, rel), True
        except Exception:
            continue
        nuevo[rel] = [marca, de_este]
        out += de_este
    if cambio or len(nuevo) != len(guardado):
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache.with_suffix(".%d.tmp" % os.getpid())
            tmp.write_text(json.dumps(nuevo, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, cache)
        except OSError:
            pass
    for p in sorted((RAIZ / "compilar").rglob("*.cs")):          # metodos del instalador C#
        rel = p.relative_to(BASE).as_posix()
        for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            m = re.match(r"\s*(?:public |static |private |override )+[\w<>\[\],]+ (\w+)\(", l)
            if m:
                out.append((m.group(1), "metodo C#", rel, i, i, ""))
    return out


def _simbolos_de(p, rel):
    """Las funciones, clases, metodos y CONSTANTES de un archivo (falla si no se puede leer: se salta)."""
    out = []
    for arbol in (ast.parse(p.read_text(encoding="utf-8")),):
        def visitar(nodos, prefijo):
            for n in nodos:
                if isinstance(n, ast.Assign) and (prefijo == "" or prefijo.endswith(".")):     # CONSTANTES en mayusculas
                    for t in n.targets:
                        if isinstance(t, ast.Name) and t.id.isupper() and len(t.id) > 2:
                            out.append((prefijo + t.id, "constante", rel, n.lineno, n.end_lineno, ""))
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    doc = (ast.get_docstring(n) or "").strip().splitlines()
                    tipo = "clase" if isinstance(n, ast.ClassDef) else ("metodo" if prefijo else "funcion")
                    out.append((prefijo + n.name, tipo, rel, n.lineno, n.end_lineno, doc[0][:110] if doc else ""))
                    if isinstance(n, ast.ClassDef) or prefijo == "":
                        visitar(n.body, prefijo + n.name + ".")
        visitar(arbol.body, "")
    return out


_INDICE = []
_POR = {}                           # (25-dic) nombre o cola («metodo», «clase.metodo») -> sus sitios en el indice: «generar» recorria
                                    # el indice entero 11.800 veces (38 s de 41)
_MODULOS = set()
_NOMBRES = []                       # (21-dic) (nombre normalizado, modulo) de cada simbolo, hecho UNA vez: normalizar
_HALLADO = {}                       # todo el indice en cada busqueda hacia que «generar» tardara minutos; y lo ya
                                    # buscado no se busca otra vez («mapa id=» prueba hasta 4 niveles de apretado)


def _buscar(nombre):
    if not _INDICE:                 # una sola vez: «generar» busca 400 simbolos y rehacerlo cada vez tardaba 3 min
        _INDICE.extend(indice())
        _NOMBRES.extend((_norm(s[0]), Path(s[2]).stem.lower()) for s in _INDICE)
        for i, (k, m) in enumerate(_NOMBRES):
            _MODULOS.add(m)
            while True:                                          # «clase.metodo» se busca entero y por cada cola
                _POR.setdefault(k, []).append(i)
                if "." not in k:
                    break
                k = k.partition(".")[2]
    if nombre in _HALLADO:
        return _HALLADO[nombre]
    # (1.9.2) «modulo.nombre» (vertical.medir, caras._grupos): el de ESE archivo (hay medir() en varios)
    pre, _, resto = nombre.partition(".")
    pre = pre.lower()
    if resto and pre in _MODULOS:
        n = _norm(resto)
        r = [_INDICE[i] for i in _POR.get(n, ()) if _NOMBRES[i][1] == pre] \
            or [s for s, (k, m) in zip(_INDICE, _NOMBRES) if m == pre and n in k]
    else:
        n = _norm(nombre)
        # el nombre tal cual antes que un metodo con ese nombre (medir() del modulo antes que _medir_temblor.medir)
        en = _POR.get(n, ())
        r = [_INDICE[i] for i in en if _NOMBRES[i][0] == n] + [_INDICE[i] for i in en if _NOMBRES[i][0] != n]
        r = r or [s for s, (k, _) in zip(_INDICE, _NOMBRES) if n in k]
    _HALLADO[nombre] = r
    return r


def donde(nombre):
    res = _buscar(nombre)
    if not res:
        return "Nada se llama «%s». Prueba: mapa %s" % (nombre, nombre)
    return "\n".join("%s:%d-%d  %s %s%s" % (r, a, b, t, nom, ("  — " + d) if d else "") for nom, t, r, a, b, d in res[:25])


def simbolo(nombre, desde=0, lineas=160):
    res = _buscar(nombre)
    if not res:
        return donde(nombre)
    nom, t, r, a, b, _ = res[0]
    texto = (BASE / r).read_text(encoding="utf-8").splitlines()
    ini = a - 1 + int(desde)
    fin = min(b, ini + lineas)
    cab = "%s:%d-%d  %s %s" % (r, a, b, t, nom) + ("   (otras coincidencias: %s)" % ", ".join(x[0] for x in res[1:6]) if len(res) > 1 else "")
    cola = "\n… sigue: simbolo %s %d" % (nombre, int(desde) + lineas) if fin < b else ""
    return cab + "\n" + "\n".join("%5d %s" % (i + 1, texto[i]) for i in range(ini, fin)) + cola


def modulo(nombre, *palabras):
    """Que es un archivo y sus funciones/clases con linea. (21-dic) Con palabras, solo las que las llevan en el nombre o
    en el docstring; sin ellas, como mucho FILAS_MODULO (un archivo de 15 mil lineas daba cientos de filas)."""
    p = next((x for x in _archivos() if x.stem.lower() == nombre.lower().replace(".py", "")), None)
    if p is None:
        return "No hay modulo «%s»." % nombre
    arbol = ast.parse(p.read_text(encoding="utf-8"))
    doc = (ast.get_docstring(arbol) or "").strip().splitlines()
    rel = p.relative_to(BASE).as_posix()
    filas = ["%s (%d lineas)" % (rel, len(p.read_text(encoding="utf-8").splitlines()))] + ["  " + l for l in doc[:8]]
    ws = [_norm(w) for w in palabras]
    mias = ["  %5d %s %s%s" % (a, t[:6], nom, ("  — " + d[:80]) if d else "") for nom, t, r, a, b, d in indice()
            if r == rel and all(w in _norm(nom + " " + (d or "")) for w in ws)]
    if len(mias) > FILAS_MODULO:
        mias = mias[:FILAS_MODULO] + ["  … y %d más: «modulo %s <palabras>» o «donde <nombre>»" % (
            len(mias) - FILAS_MODULO, p.stem)]
    return "\n".join(filas + (mias or ["  (nada con %s)" % " ".join(palabras)]))


def llamadas(nombre):
    corto = nombre.split(".")[-1]
    patron = re.compile(r"\b%s\s*\(" % re.escape(corto))
    filas = []
    for p in _archivos():
        for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if patron.search(l) and not re.match(r"\s*(def|class)\s", l):
                filas.append("%s:%d: %s" % (p.relative_to(BASE).as_posix(), i, l.strip()[:120]))
    return "\n".join(filas[:40]) or "Nadie llama a %s." % nombre


def _temas():
    return json.loads(MAPA.read_text(encoding="utf-8"))


# (1.9.2, la persona: «mejora las conexiones») quien usa a quien, sacado del CODIGO (no se escribe a mano): import y
# from (tambien dentro de funciones, como se hace aqui para abrir rapido) y las cargas por nombre del programa
REFERENCIAS = (re.compile(r"_modulo\(\s*[\"'](\w+)[\"']"), re.compile(r"codigo\(\s*[\"'](\w+)\.py[\"']"),
               re.compile(r"spec_from_file_location\(\s*[\"'](\w+)[\"']"),
               re.compile(r"import_module\(\s*[\"'](\w+)[\"']"))
_GRAFO = {}


def grafo():
    """{modulo: (ruta dentro de PROGRAMA, {modulos del programa que usa})}."""
    if _GRAFO:
        return _GRAFO
    archivos = {p.stem: p for p in _archivos()}
    for stem, p in archivos.items():
        texto = p.read_text(encoding="utf-8")
        usa = set()
        try:
            for n in ast.walk(ast.parse(texto)):
                if isinstance(n, ast.Import):
                    usa.update(a.name.split(".")[0] for a in n.names)
                elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                    usa.add(n.module.split(".")[0])
        except SyntaxError:
            pass
        for patron in REFERENCIAS:
            usa.update(patron.findall(texto))
        _GRAFO[stem] = (p.relative_to(RAIZ).as_posix(), {u for u in usa if u in archivos and u != stem})
    return _GRAFO


def conexiones(nombre=""):
    """Un modulo: que modulos usa, quien lo usa (por carpeta) y en que temas sale. Un tema: con que temas comparte
    archivos y que usan sus archivos. Sin nada: los modulos de los que mas depende el programa."""
    g = grafo()
    temas = _temas()
    lo_usan = {s: sorted(o for o, (_r, u) in g.items() if s in u) for s in g}
    carpeta = lambda m: g[m][0].split("/")[0]
    agrupa = lambda ms: "; ".join("%s: %s" % (c, ", ".join(sorted(m for m in ms if carpeta(m) == c)))
                                  for c in sorted({carpeta(m) for m in ms})) or "-"
    if not nombre:
        filas = ["Los modulos de los que mas depende el programa («conexiones <modulo o tema>» da el detalle):"]
        for s in sorted(g, key=lambda s: (-len(lo_usan[s]), s))[:16]:
            filas.append("  %-20s lo usan %2d · usa %2d   %s" % (s, len(lo_usan[s]), len(g[s][1]), g[s][0]))
        return "\n".join(filas)
    t = next((x for x in temas if x["id"] == nombre), None)
    if t is not None:
        mios = set(t.get("archivos", []))
        filas = ["## %s — temas conectados (archivos en comun):" % t["id"]]
        for i, _c in _relacionados(t, temas, 12):
            otros = set(next(x for x in temas if x["id"] == i).get("archivos", []))
            filas.append("  %-16s %s" % (i, ", ".join(Path(a).name for a in sorted(mios & otros))))
        stems = {Path(a).stem for a in mios if a.endswith(".py")}
        filas.append("sus archivos usan: " + agrupa(sorted({u for s in stems if s in g for u in g[s][1]} - stems)))
        return "\n".join(filas)
    s = nombre.lower().replace(".py", "")
    if s not in g:
        return "No hay modulo ni tema «%s». Prueba «conexiones» (sin nada) o «mapa %s»." % (nombre, nombre)
    ts = [x["id"] for x in temas if any(Path(a).stem == s for a in x.get("archivos", []))]
    return "\n".join([g[s][0],
                      "  usa (%d):     %s" % (len(g[s][1]), agrupa(sorted(g[s][1]))),
                      "  lo usan (%d): %s" % (len(lo_usan[s]), agrupa(lo_usan[s])),
                      "  temas:       %s" % (", ".join(ts) or "-")])


TITULO_NOTA = 115                  # (1.9.2) caracteres del titulo de cada nota en «mapa id=»


def _titulo(nota):
    """El comienzo de una nota, cortado en una palabra: lo que se lista en «mapa id=» (la nota entera, a pedido)."""
    t = " ".join(str(nota).split())
    if len(t) <= TITULO_NOTA:
        return t
    corte = t.rfind(" ", 0, TITULO_NOTA)
    return t[:corte if corte > 60 else TITULO_NOTA] + "…"


def _simbolos_por_archivo(t, tope=None):
    """Los simbolos del tema agrupados por archivo, con su linea: «armado/vertical.py: medir 160, camino 252»."""
    SIMBOLOS_POR_ARCHIVO = tope or globals()["SIMBOLOS_POR_ARCHIVO"]
    por, faltan = {}, []
    mios = set(t.get("archivos", []))
    for s in t.get("simbolos", []):
        r = _buscar(s)
        if not r:
            faltan.append(s)
            continue
        r = [x for x in r if x[2] in mios] or r        # con el mismo nombre en varios archivos: el del tema
        ruta = r[0][2].replace("PROGRAMA/", "", 1)
        por.setdefault(ruta, []).append("%s %d" % (r[0][0], r[0][3]))
    filas = ["  %s: %s%s" % (ruta, ", ".join(xs[:SIMBOLOS_POR_ARCHIVO]),
                             " (+%d: «modulo %s»)" % (len(xs) - SIMBOLOS_POR_ARCHIVO, ruta.split("/")[-1])
                             if len(xs) > SIMBOLOS_POR_ARCHIVO else "") for ruta, xs in por.items()]
    if faltan:
        filas.append("  (NO ENCONTRADOS: %s)" % ", ".join(faltan))
    return filas


def _relacionados(t, temas, n=6):
    """Los temas que comparten archivos con este, de mas a menos: [(id, cuantos)]."""
    mios = set(t.get("archivos", []))
    out = [(len(mios & set(x.get("archivos", []))), x["id"]) for x in temas if x["id"] != t["id"]]
    return [(i, c) for c, i in sorted(out, key=lambda z: (-z[0], z[1])) if c][:n]


NOTAS_RECIENTES = 10               # (2-dic) «mapa id=» lista solo las ultimas; las viejas con «historia»


VIGENTE_CORTO = 230               # caracteres de cada regla vigente en «mapa id=X»
SIMBOLOS_POR_ARCHIVO = 14          # los demas: «modulo <archivo>»
# (21-dic, la persona: «un plan para ahorrar tokens, que no relea el proyecto nunca… aplica todo») TOPE de «mapa id=X»:
# «pendientes» daba 26.742 caracteres y «armado» 15.396. Si la vista pasa del tope se aprieta sola, nivel a nivel
# (regla mas corta, menos simbolos por archivo, menos notas) hasta dejar cada regla en su TITULO. Nunca esconde una
# regla: la entera sigue en «vigente N». «generar» avisa de los temas que ni asi caben (hay que cerrar o podar).
TOPE = 4000
NIVELES = ((VIGENTE_CORTO, SIMBOLOS_POR_ARCHIVO, NOTAS_RECIENTES), (160, 10, 8), (110, 7, 5), (0, 5, 4))
TITULO_REGLA = 72                  # caracteres del titulo de una regla en el nivel mas apretado (ancho 0)
FILAS_MODULO = 150                 # «modulo build_trailers» daba cientos de filas: el resto, con palabras


def _corta(v, ancho=VIGENTE_CORTO):
    v = " ".join(v.split())
    if not ancho:                                # solo el titulo: lo que va en negrita al empezar la regla
        fin = v.find("**", 2) if v.startswith("**") else -1
        v = v[2:fin] if fin > 2 else v
        return v if len(v) <= TITULO_REGLA else v[:TITULO_REGLA].rsplit(" ", 1)[0] + "…"
    return v if len(v) <= ancho else v[:ancho].rsplit(" ", 1)[0] + " …"


def mapa(*palabras, id=None, notas=None, buscar=None, historia=False, vigente=None, titulos=False):
    """(1.9.2, la persona: «crea el mapa para ahorrar tokens sin que se relea todo, mejora las conexiones») «mapa
    id=<tema>» da el resumen, los archivos, los simbolos por archivo, los temas conectados y SOLO el titulo de cada
    nota numerada (antes imprimia las notas enteras: «tiempos» eran ~6.800 tokens). notas = [numeros] o "todas" la(s)
    imprime enteras; buscar = palabras: las notas del tema que las tienen, enteras."""
    temas = _temas()
    if id:
        t = next((x for x in temas if x["id"] == id), None)
        if t is None:
            return "No hay tema «%s». Temas: %s" % (id, ", ".join(x["id"] for x in temas))
        todas = t.get("notas", [])
        if notas == "todas":
            return "\n".join("%d. %s" % (i, n) for i, n in enumerate(todas, 1))
        if notas:
            return "\n".join("%d. %s" % (k, todas[k - 1]) if 1 <= k <= len(todas) else "%d. (no hay: son %d)" % (
                k, len(todas)) for k in notas)
        if buscar:
            ws = [_norm(w) for w in buscar]
            hay = [(i, n) for i, n in enumerate(todas, 1) if all(w in _norm(n) for w in ws)]
            return "\n".join("%d. %s" % x for x in hay) or "Ninguna nota de «%s» dice %s." % (id, " ".join(buscar))
        if titulos:                              # (22-dic) los de todas las reglas vigentes, a pedido
            return "\n".join("  %d. %s" % (i, _corta(v, 0)) for i, v in enumerate(t.get("vigente") or [], 1)) or "Sin reglas."
        if historia:                             # (2-dic) los titulos de las notas viejas, a pedido
            viejas = todas[:max(0, len(todas) - NIVELES[-1][2])]     # todas menos las que SIEMPRE salen en «mapa id=»
            return "\n".join("  %d. %s" % (i, _titulo(n)) for i, n in enumerate(viejas, 1)) or "No hay notas viejas."
        if vigente is not None:                  # (2-dic) la(s) regla(s) vigente(s) ENTERA(S): por numero o palabra
            vs = list(enumerate(t.get("vigente") or [], 1))
            nums = [int(x) for x in vigente if x.isdigit()]
            pal = [_norm(x) for x in vigente if not x.isdigit()]
            vs = [(i, v) for i, v in vs if (not nums or i in nums) and all(w in _norm(v) for w in pal)]
            return "\n".join("%d. %s" % x for x in vs) or "Ninguna regla vigente de «%s» con eso." % id
        rel = _relacionados(t, temas)
        vig = t.get("vigente") or []

        def vista(ancho, por_archivo, n_notas, salta=0):
            filas = ["## %s — %s" % (t["id"], t["resumen"])]
            if vig:                                  # (2-dic) lo que vale HOY, primero: casi siempre basta con esto
                # (2-dic, la persona: «ahorra tokens y mejora todo para no gastar tokens o relectura») CORTA: cada
                # regla en una linea; entera con «mapa id=X vigente N» o «vigente <palabras>».
                filas.append("VIGENTE (%s; entera: «mapa id=%s vigente N» o «vigente <palabras>»%s):" % (
                    "corto" if ancho else "%d reglas, solo su título" % len(vig), t["id"],
                    "; aquí las %d más nuevas, todos los títulos: «mapa id=%s titulos»" % (len(vig) - salta, t["id"])
                    if salta else ""))
                filas += ["  %d. %s" % (i, _corta(v, ancho)) for i, v in enumerate(vig, 1) if i > salta]
            filas.append("archivos: " + ", ".join(a.replace("PROGRAMA/", "", 1) for a in t["archivos"]))
            filas += _simbolos_por_archivo(t, por_archivo)
            if rel:
                filas.append("conectado con: " + ", ".join("%s (%d)" % x for x in rel))
            desde = max(0, len(todas) - n_notas)
            filas.append("notas (%d; entera: «mapa id=%s nota N», todas: «notas», por palabra: «buscar <palabras>»%s):" % (
                len(todas), t["id"], (", las más viejas: «historia»") if desde else ""))
            filas += ["  %d. %s" % (i, _titulo(n)) for i, n in enumerate(todas, 1) if i > desde]
            return "\n".join(filas)

        for nivel in NIVELES:                        # (21-dic) el primer nivel que cabe en el TOPE; si ninguno, el ultimo
            texto = vista(*nivel)
            if len(texto) <= TOPE:
                break
        # (22-dic) «pendientes» (108 reglas) daba 6.557 solo de títulos en CADA consulta: si ni así cabe, los más nuevos
        salta = 0
        while (len(texto) > TOPE * 1.25 or salta) and len(texto) > TOPE and salta < len(vig) - 10:
            salta += 5
            texto = vista(*NIVELES[-1], salta=salta)
        return texto
    if not palabras:
        return "\n".join("%-18s %s" % (t["id"], t["resumen"]) for t in temas)
    ws = [_norm(w) for w in palabras]
    puntos = []
    for t in temas:
        texto = _norm(" ".join([t["id"], t["resumen"], t.get("detalle", ""), " ".join(t.get("claves", [])),
                                " ".join(t.get("simbolos", []))]))         # (1.9.2) detalle: el resumen largo de antes
        p = sum(texto.count(w) for w in ws)
        if p:
            puntos.append((p, t))
    puntos.sort(key=lambda x: -x[0])
    return "\n".join("%-18s %s  [%s]" % (t["id"], t["resumen"], ", ".join(t["archivos"][:3])) for _, t in puntos[:6]) \
        or "Ningun tema. Lista: mapa"


def generar():
    temas = _temas()
    avisos = []
    for t in temas:
        for a in t["archivos"]:
            if not (BASE / a).exists():
                avisos.append("%s: no existe el archivo %s" % (t["id"], a))
        for s in t.get("simbolos", []):
            if not _buscar(s):
                avisos.append("%s: no existe el simbolo %s" % (t["id"], s))
    # (21-dic) los temas que ni apretados caben en el TOPE: se avisa hasta que se cierren o se poden sus reglas
    avisos += ["%s: «mapa id=%s» da %d caracteres (tope %d): cerrar lo resuelto o podar sus reglas vigentes" % (
        i, i, c, TOPE) for c, i in sorted(((len(mapa(id=t["id"])), t["id"]) for t in temas), reverse=True)
        if c > TOPE * 1.25]                          # un cuarto de margen: por unas letras no se da la lata
    # (21-dic) en CLAUDE.md solo los NOMBRES de los temas (eran ~4.400 caracteres en cada sesion); con su descripcion:
    # «mapa» sin palabras, o «mapa <palabras>» para el que toca
    bloque = [INICIO, " · ".join("`%s`" % t["id"] for t in temas), FIN]
    texto = CLAUDE.read_text(encoding="utf-8")
    i, j = texto.find(INICIO), texto.find(FIN)
    if i >= 0 and j > i:
        texto = texto[:i] + "\n".join(bloque) + texto[j + len(FIN):]
        with open(CLAUDE, "r+", encoding="utf-8", newline="") as f:     # r+: CLAUDE.md esta oculto (Windows no deja
            f.write(texto)                                               # abrirlo con "w")
            f.truncate()
    return "Mapa de CLAUDE.md: %d temas.%s" % (len(temas), ("\nAVISOS:\n" + "\n".join(avisos)) if avisos else " Todo existe.")


def _textos_de(trozos):
    """El texto de una orden «anotar»: las palabras tal cual o, si es @archivo (UTF-8), su contenido; en un archivo,
    una línea «---» separa varias entradas (así van varias notas de una vez, con acentos y comillas sin pelear con
    la consola)."""
    if len(trozos) == 1 and trozos[0].startswith("@"):
        crudo = Path(trozos[0][1:]).read_text(encoding="utf-8-sig")
        return [" ".join(p.split()) for p in re.split(r"(?m)^\s*---\s*$", crudo) if p.strip()]
    return [" ".join(" ".join(trozos).split())] if trozos else []


@__import__("contextlib").contextmanager
def _de_a_uno():
    """(22-dic) Varias sesiones anotan a la vez en el mismo mapa.json: pasa una y la otra espera (antes, la segunda
    guardaba lo que había leído y borraba lo de la primera). Un candado de más de 60 s es de una que se cayó."""
    import os
    import time
    ruta, t0 = RAIZ / "datos" / "mapa.candado", time.time()     # (con BASE dejaba una carpeta en la raíz)
    ruta.parent.mkdir(exist_ok=True)
    while True:
        try:
            fd = os.open(ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except OSError:
            try:
                if time.time() - ruta.stat().st_mtime > 60:
                    ruta.unlink()
            except OSError:
                pass
            if time.time() - t0 > 90:
                raise SystemExit("El mapa lo está escribiendo otra sesión: no se anotó, repetir.")
            time.sleep(0.2)
    try:
        yield
    finally:
        os.close(fd)
        ruta.unlink(missing_ok=True)


def anotar(tema, que, *resto):
    """(9-dic, la persona: «actualiza y ahorra tokens para el mapa y no relea el proyecto») Escribe en docs/mapa.json
    sin hacer un script cada vez, respetando su formato, y regenera CLAUDE.md:
      anotar <tema> vigente <texto|@archivo>        regla nueva        ·  anotar <tema> vigente <N> <texto|@archivo>  la cambia
      anotar <tema> nota <texto|@archivo>           nota nueva (lo primero que dice es su título)
      anotar <tema> quitar <N> [N ...]              quita esas reglas vigentes (un pendiente que se cerró)
      anotar <tema> simbolos a.b -c.d …             símbolos nuevos del tema (modulo.nombre); con «-» delante, el que se quita
      anotar <tema> resumen <texto>                 la línea del tema en el mapa de CLAUDE.md"""
    crudo = MAPA.read_bytes().decode("utf-8")
    salto = "\r\n" if "\r\n" in crudo else "\n"
    final = salto if crudo.endswith("\n") else ""
    temas = json.loads(crudo)
    t = next((x for x in temas if x["id"] == tema), None)
    if t is None:
        return "No hay tema «%s». Temas: %s" % (tema, ", ".join(x["id"] for x in temas))
    resto = list(resto)
    if que == "vigente":
        n = int(resto.pop(0)) if resto and resto[0].isdigit() else None
        textos = _textos_de(resto)
        if not textos:
            return "Falta el texto."
        if n is not None:
            if not 1 <= n <= len(t["vigente"]):
                return "%s tiene %d reglas vigentes." % (tema, len(t["vigente"]))
            t["vigente"][n - 1] = textos[0]
            hecho = "regla %d cambiada" % n
        else:
            t.setdefault("vigente", []).extend(textos)
            hecho = "%d regla(s) nueva(s) (la última es la %d)" % (len(textos), len(t["vigente"]))
    elif que == "nota":
        textos = _textos_de(resto)
        if not textos:
            return "Falta el texto."
        t.setdefault("notas", []).extend(textos)
        hecho = "%d nota(s) nueva(s)" % len(textos)
    elif que == "quitar":
        nums = sorted({int(x) for x in resto if x.isdigit()}, reverse=True)
        if not nums or nums[0] > len(t["vigente"]):
            return "%s tiene %d reglas vigentes." % (tema, len(t["vigente"]))
        for n in nums:
            del t["vigente"][n - 1]
        hecho = "%d regla(s) quitada(s)" % len(nums)
    elif que == "resumen":                           # la línea del tema en CLAUDE.md
        textos = _textos_de(resto)
        if not textos:
            return "Falta el texto."
        t["resumen"] = textos[0]
        hecho = "resumen cambiado"
    elif que == "simbolos":
        fuera = {s[1:] for s in resto if s.startswith("-")}      # (25-dic) el de una función que ya no existe
        antes = t.setdefault("simbolos", [])
        t["simbolos"] = [s for s in antes if s not in fuera]
        nuevos = [s for s in resto if not s.startswith("-") and s not in t["simbolos"]]
        hecho = "%d símbolo(s) nuevo(s), %d quitado(s)" % (len(nuevos), len(antes) - len(t["simbolos"]))
        t["simbolos"].extend(nuevos)
    else:
        return anotar.__doc__
    with open(MAPA, "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(temas, ensure_ascii=False, indent=1).replace("\n", salto) + final)
    return "%s: %s. %s" % (tema, hecho, generar())


def main(args):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not args:
        print(__doc__)
        return
    orden, resto = args[0], args[1:]
    if orden == "mapa":
        ids = [a[3:] for a in resto if a.startswith("id=")]
        otras = [a for a in resto if not a.startswith("id=")]
        if ids and otras and otras[0] in ("nota", "notas", "buscar", "historia", "vigente", "titulos"):
            if otras[0] == "vigente":
                print(mapa(id=ids[0], vigente=otras[1:]))
            elif otras[0] == "historia":
                print(mapa(id=ids[0], historia=True))
            elif otras[0] == "titulos":
                print(mapa(id=ids[0], titulos=True))
            elif otras[0] == "buscar":
                print(mapa(id=ids[0], buscar=otras[1:]))
            elif otras[0] == "notas" or len(otras) == 1:
                print(mapa(id=ids[0], notas="todas"))
            else:
                print(mapa(id=ids[0], notas=[int(x) for x in otras[1:] if x.isdigit()]))
        else:
            print(mapa(*otras, id=ids[0] if ids else None))
    elif orden == "conexiones":
        print(conexiones(resto[0] if resto else ""))
    elif orden == "donde":
        print(donde(" ".join(resto)))
    elif orden == "simbolo":
        print(simbolo(resto[0], resto[1] if len(resto) > 1 else 0))
    elif orden == "modulo":
        print(modulo(*resto))
    elif orden == "llamadas":
        print(llamadas(resto[0]))
    elif orden == "generar":
        print(generar())
    elif orden == "anotar":
        if len(resto) < 2:
            print(anotar.__doc__)
        else:
            with _de_a_uno():
                print(anotar(*resto))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

# -*- coding: utf-8 -*-
"""fotos_ia.py - La IA grande mira cada foto UNA vez y dice qué pasa, quién sale y por qué sirve (29-dic, mejora 3240).

Con más de analizar_material.MAX_FOTOS_IA fotos la IA grande no miraba ninguna, y la frase salía de Florence-2, que se equivoca en
lo que PASA («una mujer da un discurso» es la novia arreglándose). MEDIDO en 48 fotos de la boda 62, a ojo: publicado 24 bien, 15
pobres y 9 falsas; con las reglas de la 3230, 27, 17 y 4; la 12B a 448 px, viendo al lado una foto de los novios, 36, 7 y 5 (con 896 px
sale PEOR: 30, 8 y 10). Y en otras 48 NUEVAS (29-dic): publicado 23, 21 y 4; con esa foto al lado, 35, 9 y 4; recortada, 37, 8 y 3; y con
la ropa de los novios dicha en palabras —la de ahora—, 40, 5 y 3. MEDIDO: 654 fotos distintas en 22 min, dos a la vez, y la segunda pasada, 0.

    mirar(items)     lo que falta, y solo eso. En la sala de espera o con el evento ya terminado (motor.plan_adelantado), nunca con la
                     persona esperando un armado. De una ráfaga se mira la mejor y las demás heredan. Guarda a cada rato
    aplicar(items)   pone lo dicho en it["der"]["foto_ia"] (es un «hermano» de derivados.py: sale igual en cada pasada)
    lineas(it)       el grupo «LO QUE VIO LA IA» de los metadatos

Queda en ANALISIS/fotos_ia.json por «nombre|tamaño» y viaja con el material (boveda.CACHES_MEDIDAS). La frase la usa
metadatos.frase_de; en la bendición de la familia manda el capítulo (metadatos._frase_de_la_ia). Los VIDEOS no: medido, describirlos
otra vez sale peor. Solo bodas: en los demás eventos la pregunta está sin medir."""
import json
import os
import threading
import time

import rutas

V = 1
LADO, LADO_REF = 448, 512
A_LA_VEZ = 2
GUARDAR_S = 20.0
FALLOS_SEGUIDOS = 4            # sin contestar tantas veces seguidas: la IA no está para esto ahora; la próxima vez sigue
_mejora = rutas.mejora

LUGAR = {"MAQUILLAJE": "los preparativos, antes de la ceremonia", "IGLESIA": "la ceremonia en la iglesia", "FIESTA": "la fiesta"}
OBJETOS = {"ramo": "ramo", "anillo": "anillo", "corona": "corona", "zapatos": "zapatos", "cojin": "cojín", "velo": "velo",
           "microfono": "micrófono", "vela": "vela", "copa": "copa", "botella": "botella", "regalo": "regalo", "sombrero": "sombrero",
           "auto": "auto", "instrumento": "instrumento", "nino": "niño", "celular": "celular", "pastel": "pastel", "cura": "sacerdote"}
GESTOS = ("alegría", "ternura", "llanto", "seriedad", "concentración", "sorpresa", "ninguno")
PLANOS = {"detalle": "plano detalle", "primer plano": "primer plano", "medio": "plano medio", "entero": "plano entero",
          "general": "plano general"}
_T = {"type": "string"}
FORMATO = {"type": "object", "required": ["que_pasa", "quienes", "detalle", "gesto", "por_que", "nota", "plano", "mira_camara", "objetos"],
           "properties": {"que_pasa": _T, "quienes": _T, "detalle": _T, "gesto": {"type": "string", "enum": list(GESTOS)}, "por_que": _T,
                          "nota": {"type": "integer"}, "plano": {"type": "string", "enum": list(PLANOS)},
                          "mira_camara": {"type": "boolean"},
                          "objetos": {"type": "array", "items": {"type": "string", "enum": list(OBJETOS)}}}}
# (la pregunta medida, palabra por palabra: cambiarla obliga a contar otra muestra a ojo. Con la foto de los novios al lado, en 1 de cada 12
# describía ESA —«un hombre de traje azul y una mujer de vestido blanco caminan sonriendo» eran siete padrinos posando—: por eso va en palabras)
PROMPT = (
    "Es una foto de UNA boda: se tomó a las %(hora)s, en %(momento)s.%(caras)s Ese día la novia va así: %(novia)s. Y el novio: %(novio)s.\n"
    "Mira la imagen y di lo que de verdad se ve. Llama «la novia» o «el novio» SOLO a quien vaya así vestido (en los preparativos ella puede "
    "no llevar aún el vestido); a los demás, por lo que se ve: «una mujer de vestido azul», «un hombre mayor», «una niña». No digas "
    "parentescos ni adivines lo que no se ve.\n"
    "Responde SOLO un JSON:\n"
    "\"que_pasa\": la acción principal, una frase en español de 7 a 16 palabras: quién hace qué, a quién y con qué;\n"
    "\"quienes\": quién sale y cómo va vestido, hasta 20 palabras;\n"
    "\"detalle\": un objeto, adorno o texto escrito que ayude a reconocer la foto, hasta 10 palabras; \"\" si no hay;\n"
    "\"gesto\": lo que expresan las caras que se ven, o \"ninguno\";\n"
    "\"por_que\": por qué esta foto sirve o no para el video del evento, 4 a 10 palabras (momento, caras, luz, foco, qué estorba);\n"
    "\"nota\": de 1 a 10, qué tan buena es para el video;\n"
    "\"plano\": cuánto cuerpo se ve de la persona principal: detalle (cosas o una parte), primer plano (cara), medio (hasta la "
    "cintura o los muslos), entero (de pies a cabeza) o general (el lugar manda);\n"
    "\"mira_camara\": true solo si la persona principal mira de frente a la cámara;\n"
    "\"objetos\": de la lista, SOLO los que se ven con claridad.")


PREGUNTA_ROPA = ("Es la foto de una novia y un novio. Di cómo va vestido cada uno, para reconocerlo en otras fotos: la ropa con su color y lo que "
                 "lleva en la cabeza y el cuello. Sin decir qué hacen ni dónde están. Responde SOLO un JSON: \"novia\" y \"novio\", hasta 14 "
                 "palabras cada uno, en español.")
FORMATO_ROPA = {"type": "object", "required": ["novia", "novio"], "properties": {"novia": _T, "novio": _T}}


# ------------------------------------------------------------------------------------------------------------- lo guardado

def _clave(it):
    try:
        return "%s|%d" % (os.path.basename(it["ruta"]), os.path.getsize(it["ruta"]))
    except (OSError, KeyError, TypeError):
        return None


class Libreta:
    """Un .json de ANALISIS con una entrada por foto («nombre|tamaño»): {"v", "fotos": {...}}. (También la de miradas_ia.)"""

    def __init__(self, archivo):
        self.archivo, self.mt, self.datos = archivo, None, {}

    def ruta(self):
        return os.path.join(rutas.ANALISIS, self.archivo)

    def leer(self):
        """Se relee solo si el archivo cambió."""
        try:
            st = os.stat(self.ruta())
        except OSError:
            return {}
        if self.mt != (st.st_mtime_ns, st.st_size):
            try:
                with open(self.ruta(), encoding="utf-8") as f:
                    j = json.load(f)
                self.datos = (j.get("fotos") or {}) if isinstance(j, dict) else {}
            except Exception:
                self.datos = {}
            self.mt = (st.st_mtime_ns, st.st_size)
        return self.datos

    def sumar(self, nuevas):
        """Lo nuevo encima de lo que hay AHORA en el archivo (otro proceso pudo recuperar algo de la bóveda mientras tanto)."""
        if not nuevas:
            return
        datos = dict(self.leer())
        datos.update(nuevas)
        os.makedirs(os.path.dirname(self.ruta()), exist_ok=True)
        tmp = "%s.%d.tmp" % (self.ruta(), os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "fotos": datos}, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, self.ruta())
        self.mt = None


LIBRETA = Libreta("fotos_ia.json")
_leer, _guardar = LIBRETA.leer, LIBRETA.sumar


def _der(it):
    return it.get("der") if isinstance(it.get("der"), dict) else {}


def _boda():
    import metadatos
    return str(metadatos._tipo_evento() or "").lower() == "boda"


# --------------------------------------------------------------------------------------------------------------- qué falta
def grupos(items):
    """[[foto, ...]]: cada foto distinta, con las de su ráfaga detrás de la mejor; las descartadas, al final."""
    por, out = {}, []
    for it in sorted((i for i in items if i.get("tipo") == "foto" and not i.get("error")), key=lambda i: str(i.get("hora") or "")):
        raf = _der(it).get("rafaga")
        if raf is None:
            out.append([it])
        elif raf in por:
            por[raf].append(it)
        else:
            por[raf] = [it]
            out.append(por[raf])
    for g in out:
        g.sort(key=lambda i: (bool(i.get("descartar")), not _der(i).get("mejor_de_rafaga")))
    out.sort(key=lambda g: bool(g[0].get("descartar")))
    return out


def faltan(items):
    """[(clave, foto)] de las que nadie ha mirado. Una ráfaga con una ya mirada no falta; la que la IA vio en el análisis
    (con pocas fotos las mira todas: ia["escena"]), tampoco."""
    datos, out = _leer(), []
    for g in grupos(items):
        ks = [_clave(i) for i in g]
        if any((datos.get(k) or {}).get("v") == V for k in ks) or any((i.get("ia") or {}).get("escena") for i in g):
            continue
        k, it = next(((k, i) for k, i in zip(ks, g) if k), (None, None))
        if k:
            out.append((k, it))
    return out


# --------------------------------------------------------------------------------------------------------------- la pregunta
def _caras(it):
    p = _der(it).get("pareja") or []
    if set(p) >= {"novia", "novio"}:
        return " Por las caras se sabe que salen la novia y el novio."
    if p:
        return " Por las caras se sabe que sale %s." % ("la novia" if "novia" in p else "el novio")
    return " Las caras de los novios no se reconocen en ella: si alguno sale, está de espaldas o tapado."


def _limpia(t, largo):
    return " ".join(str(t or "").replace("|", "/").split()).strip(" .«»\"")[:largo]


def lo_dicho(d):
    """Lo que se guarda de su respuesta (claves cortas: son cientos por evento)."""
    q = _limpia(d.get("que_pasa"), 170)
    if len(q.split()) < 3:
        return {"v": V, "nada": 1}
    out = {"v": V, "q": q[:1].upper() + q[1:], "quienes": _limpia(d.get("quienes"), 180), "detalle": _limpia(d.get("detalle"), 90),
           "gesto": d.get("gesto") if d.get("gesto") in GESTOS[:-1] else "", "porque": _limpia(d.get("por_que"), 110),
           "plano": d.get("plano") if d.get("plano") in PLANOS else "",
           "obj": [o for o in dict.fromkeys(d.get("objetos") or []) if o in OBJETOS]}
    if isinstance(d.get("nota"), int) and 1 <= d["nota"] <= 10:
        out["nota"] = d["nota"]
    return {k: v for k, v in out.items() if v not in ("", [], None)}


def preguntar(it, ropa, base=None, log=None):
    """Lo que la IA dice de esa foto (lo_dicho), None si contestó algo roto dos veces y False si no contestó. ropa: ropa_de."""
    import vision_ia
    nombre = vision_ia.MODELO_GEMMA if base else vision_ia.modelo(log)
    foto = vision_ia._foto(it["ruta"], LADO)
    if not foto:
        return None                                      # no abre: no se intenta cada vez
    if not nombre:
        return False
    texto = PROMPT % dict(ropa, hora=str(it.get("hora") or "")[11:16], momento=LUGAR.get(it.get("momento"), "el evento"), caras=_caras(it))
    for n in (260, 420):                                 # (si se cortó a mitad del JSON, otra vez con más sitio)
        cuerpo = {"model": nombre, "stream": False, "format": FORMATO, "keep_alive": "10m",
                  "options": {"temperature": 0, "num_predict": n, "num_ctx": vision_ia.NUM_CTX},
                  "messages": [{"role": "user", "content": texto, "images": [foto]}]}
        try:
            r = vision_ia._pedir_uno("/api/chat", cuerpo, timeout=120.0, base=base) if base else \
                vision_ia._pedir("/api/chat", cuerpo, timeout=120.0)
            d = json.loads(r["message"]["content"])
            if isinstance(d, dict):
                return lo_dicho(d)
        except (OSError, TimeoutError):
            return False
        except Exception:
            continue
    return None


def referencia(it, items):
    """La foto de los dos, recortada a sus caras y su torso, para decir cómo van vestidos. Sin las dos caras, entera."""
    import vision_ia
    try:
        import base64
        import io
        import miradas_ia
        from PIL import Image, ImageOps
        dos = miradas_ia._los_dos(items)
        cs = {c[4]: c for c in miradas_ia._caras_de(it, dos)}
        a, b = cs["novia"], cs["novio"]
        with Image.open(it["ruta"]) as im0:
            im = ImageOps.exif_transpose(im0).convert("RGB")
        w, h = im.size
        alto = max(a[3], b[3])
        lado = 1.1 * alto * h / w
        caja = (min(a[0], b[0]) - lado, min(a[1], b[1]) - 0.8 * alto, max(a[0] + a[2], b[0] + b[2]) + lado, max(a[1], b[1]) + 4.0 * alto)
        im = im.crop((int(max(0, caja[0]) * w), int(max(0, caja[1]) * h), int(min(1, caja[2]) * w), int(min(1, caja[3]) * h)))
        im.thumbnail((LADO_REF, LADO_REF))
        s = io.BytesIO()
        im.save(s, "JPEG", quality=88)
        return base64.b64encode(s.getvalue()).decode()
    except Exception:
        return vision_ia._foto(it["ruta"], LADO_REF)


def ropa_de(it, items, log=None):
    """{"novia", "novio"}: cómo van vestidos ese día, dicho por la IA al ver la foto clara de los dos; None si no contestó."""
    import vision_ia
    cuerpo = {"model": vision_ia.modelo(log), "stream": False, "format": FORMATO_ROPA, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 160, "num_ctx": vision_ia.NUM_CTX},
              "messages": [{"role": "user", "content": PREGUNTA_ROPA, "images": [referencia(it, items)]}]}
    try:
        d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=120.0)["message"]["content"])
        d = {q: _limpia(d.get(q), 120).replace("%", "") for q in ("novia", "novio")}
        return d if all(d.values()) else None
    except Exception:
        return None


def _lista(log):
    """¿Está la IA grande encendida y en la tarjeta?"""
    import vision_ia
    return bool(vision_ia.solo_grande() and vision_ia.modelo(log) and vision_ia.grande() and vision_ia.en_gpu())


def mirar(items, log=print, avance=None, tope_s=None):
    """Pregunta por las fotos que nadie ha mirado y lo guarda. Devuelve cuántas miró (0 = no faltaba ninguna, o ahora no se puede).
    Si la persona empieza algo, rutas.revisar_parada lo corta y lo dicho hasta ahí queda."""
    if not _mejora(3240) or not items or not _boda():
        return 0
    pend = faltan(items)
    if not pend:
        return 0
    import quien_es
    juntos = quien_es.referencias(items)[0]
    if not juntos or not _lista(log):                    # sin una foto clara de los novios los confunde: sigue la frase de reglas
        return 0
    ropa = ropa_de(juntos, items, log=log)
    if not ropa:
        return 0
    from concurrent.futures import ThreadPoolExecutor
    t0 = guardado = time.time()
    nuevas, cand, cuenta = {}, threading.Lock(), {"n": 0, "mal": 0}
    parar = threading.Event()

    def una(par):
        if parar.is_set():
            return
        k, it = par
        d = preguntar(it, ropa, log=log)
        with cand:
            if d is False:
                cuenta["mal"] += 1
                if cuenta["mal"] >= FALLOS_SEGUIDOS:
                    parar.set()
                return
            cuenta["mal"] = 0
            cuenta["n"] += 1
            nuevas[k] = d or {"v": V, "nada": 1}
    ex = ThreadPoolExecutor(A_LA_VEZ)
    try:
        hechas = [ex.submit(una, p) for p in pend]
        for j, f in enumerate(hechas):
            while not f.done():                          # la parada se mira aunque la IA esté pensando
                rutas.revisar_parada()
                try:
                    f.result(timeout=0.5)
                except TimeoutError:
                    pass
            f.result()
            if time.time() - guardado >= GUARDAR_S:
                guardado = time.time()
                with cand:
                    listas = dict(nuevas)
                _guardar(listas)
            if avance:
                avance(int(100 * (j + 1) / len(pend)), "fotos")
            if parar.is_set() or (tope_s and time.time() - t0 > tope_s):
                break
    finally:
        parar.set()
        ex.shutdown(wait=True, cancel_futures=True)
        _guardar(nuevas)
        if log and cuenta["n"]:
            log("La IA grande describió %d de las %d fotos que faltaban, en %.0f s (%.1f s cada una)." % (
                cuenta["n"], len(pend), time.time() - t0, (time.time() - t0) / cuenta["n"]))
    return cuenta["n"]


# ------------------------------------------------------------------------------------------- en los datos de cada foto
def aplicar(items, log=None):
    """it["der"]["foto_ia"] = lo dicho de ella o, en una ráfaga, de la que se miró («de»)."""
    n = 0
    datos = _leer() if _mejora(3240) else {}
    if not datos:
        return {}
    for g in grupos(items):
        dichos = [(datos.get(_clave(i) or "") or {}) for i in g]
        suyo = next((d for d in dichos if d.get("q")), None)
        for it, d in zip(g, dichos):
            d = d if d.get("q") else suyo
            if d:
                it.setdefault("der", {})["foto_ia"] = {k: v for k, v in d.items() if k != "v"}
                n += 1
    return {"foto_ia": n} if n else {}


def de(it):
    """Lo que la IA dijo de esa foto, o {}."""
    d = _der(it).get("foto_ia")
    return d if isinstance(d, dict) and it.get("tipo") == "foto" and _mejora(3240) else {}


PUESTO = ("zapatos", "velo", "corona", "anillo")            # lo lleva alguien en media boda: para buscarlo solo sirve de cerca


def objetos(it, para_buscar=False):
    d = de(it)
    return [OBJETOS[o] for o in d.get("obj") or [] if o in OBJETOS and not (
        para_buscar and o in PUESTO and d.get("plano") not in ("detalle", "primer plano"))]


def lineas(it):
    d = de(it or {})
    if not d:
        return []
    partes = [("sale: " + d["quienes"]) if d.get("quienes") else "", ("objetos: " + ", ".join(objetos(it))) if d.get("obj") else "",
              ("detalle: " + d["detalle"]) if d.get("detalle") else "", PLANOS.get(d.get("plano"), ""),
              ("gesto: " + d["gesto"]) if d.get("gesto") else "", ("para el video: " + d["porque"]) if d.get("porque") else ""]
    texto = " · ".join(p for p in partes if p)
    return [("LO QUE VIO LA IA", texto)] if texto else []


COLUMNAS = ("quiénes (IA)", "objetos (IA)", "plano (IA)", "gesto (IA)", "por qué (IA)", "quién mira a quién")


def columnas(it):
    """Las de TOMAS.csv, en el orden de COLUMNAS."""
    d = de(it)
    import miradas_ia
    return [d.get("quienes") or "", ", ".join(objetos(it)), d.get("plano") or "", d.get("gesto") or "", d.get("porque") or "",
            miradas_ia.frase(it)]

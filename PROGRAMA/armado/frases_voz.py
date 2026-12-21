# -*- coding: utf-8 -*-
"""
frases_voz.py - Que cada voz original que suena en el video sea una FRASE ENTERA y diga ALGO.

(2-dic, la persona: «la voz se corta y no dice nada importante») MEDIDO en el XV 21-nov (NATALIA RAMIREZ):
  - las «oraciones» guardadas son los SEGMENTOS de Whisper, no frases: «…padre hijo y espíritu | santo descienda…»,
    «Entonces | lo robaron»: cortar en su borde corta a media idea;
  - la toma empieza con la persona ya hablando (0,0 s: «te sostenga y te bendiga…») o acaba con la camara
    apagandose a media palabra: ese trozo nunca empieza o acaba en una frase;
  - charla suelta («¿Qué hacemos de Albert? Eh, ¿cuál es?», «Si gustan… el estacionamiento») pasaba como DISCURSO;
  - en 15/30 el sonido natural (ambiente con_habla) ponia el audio del plano, cortado al ritmo, con lo que fuera.
Aqui: los segmentos se juntan en frases (punto, «?», «!»; o la siguiente empieza con mayuscula / tras una pausa, y la
de antes no acaba en «y», «de», «que»…), se marca si la frase empieza y acaba de verdad dentro de la toma, y se mide si
dice algo (palabras de un momento importante, sin muletillas). Funciona con la cache de voces que ya existe (no hace
falta volver a transcribir).
"""
import re
import unicodedata

INICIO_TOMA_S = 0.35        # una frase que empieza antes de esto ya venia hablandose cuando se encendio la camara
FIN_TOMA_S = 0.30           # y la que acaba a menos de esto del final, sin punto, se corto al apagarla
PAUSA_FRASE_S = 0.8         # sin puntuacion ni mayusculas, una pausa asi separa dos frases
IMPORTA_MIN = 0.5           # (0-1) desde aqui lo que dice tiene sentido para el video
LARGO_MAX_S = 14.0          # una frase suelta (votos, «los declaro») como mucho; mas larga no se usa entera

# palabras que no pueden cerrar una frase (si acaba en ellas, la idea sigue)
CONECTORES = {
    "y", "e", "o", "u", "ni", "que", "de", "del", "a", "al", "en", "con", "por", "para", "sin", "sobre", "entre",
    "hasta", "desde", "el", "la", "los", "las", "lo", "un", "una", "unos", "unas", "su", "sus", "mi", "mis", "tu",
    "tus", "nuestro", "nuestra", "se", "le", "les", "me", "te", "nos", "porque", "pero", "como", "cuando", "donde",
    "si", "muy", "tan", "este", "esta", "estos", "estas", "ese", "esa", "cual", "quien", "es", "son", "fue",
    "va", "vamos", "hay", "ha", "han", "he", "entonces", "pues"}
# lo que se dice sin decir nada
MULETILLAS = {"eh", "ah", "em", "mm", "pues", "oye", "mira", "aja", "ok", "okay", "si", "no", "ya", "bueno", "osea",
              "ay", "oh", "ey", "hey"}
# palabras de lo que importa en un evento: emocion, fe, la persona festejada, la familia, el brindis, los votos
IMPORTANTES = (
    "gracias", "agradec", "familia", "orgullos", "siempre", "corazon", "felic", "juntos", "amor", "amo",
    "querid", "vida", "dios", "senor", "cristo", "jesus", "bendi", "oracion", "oremos", "amen", "gloria", "espiritu",
    "hija", "hijo", "papa", "mama", "padre", "madre", "padres", "padrin", "madrin", "abuel", "herman", "sueno", "nunca",
    "mejor", "hermos", "lindo", "lind", "precios", "feliz", "quince", "quincean", "xv", "princesa", "cumple",
    "novi", "espos", "matrimonio", "boda", "promet", "acepto", "fiel", "salud", "brind", "copas", "especial",
    "celebr", "bienvenid", "acompan", "esperad", "importante", "momento", "recuerd", "deseo", "dese", "futuro",
    "camino", "cuid", "proteg", "orgullo", "logr", "graduad", "bautiz", "sacramento", "altar", "anillo", "beso",
    "baile", "vals", "aplauso", "honor", "emocion", "alegr", "llor", "valor", "ensen", "crec", "nacist", "naciste")
MIN_PALABRAS = 4
IMPORTANTES_MIN = 2         # un discurso o charla necesita al menos 2 palabras de lo importante (votos, brindis y
#                             pastor, con 1)
HABLA_CHARLA = 0.7          # (0-1 del oido) desde aqui en un tramo se oye a alguien hablar
NOMBRES = set()             # el nombre de la persona festejada (lo pone build_trailers): decirlo tambien importa

# (21-dic, mejora 2439; MEDIDO en la boda 19-dic: 2 de las 3 frases transcritas «empezaban a media oración» y el evento
# dio 0 voces clave) dónde EMPIEZA de verdad una frase lo dice el audio (analisis/derivados_voz.medir busca el silencio
# de antes): con eso una frase que la transcripción cortó se adelanta hasta su pausa en vez de descartarse
PAUSA_INICIO_TOMA_S = 0.8   # al principio de la toma: tanto silencio antes de la primera palabra = empieza ahí
RETRO_MAX_S = 6.0           # hacia atrás, como mucho esto (más lejos ya es otra frase)

# (21-dic, mejora 2443) palabras que suben una frase SEGÚN EL TIPO DE EVENTO (lo de siempre sigue en IMPORTANTES).
# Prefijos (como IMPORTANTES) y, las cortas, palabras exactas (EXACTAS_EVENTO: «paz», «fe» no pueden ser prefijo).
# MEDIDO en la boda 19-dic: «…y que no falte lo necesario en nuestro hogar» y «Líbranos de todos los males, Señor, y
# concede la paz… por tu misericordia» valían 0 (una sola palabra de IMPORTANTES): con «hogar», «paz» y
# «misericordia» valen 1,0
CLAVES_EVENTO = {
    "boda": ("declar", "marido", "alianza", "hogar", "votos", "promes", "enfermedad", "prosperidad", "adversidad",
             "testig", "elijo", "escojo", "recibo", "etern", "unidos", "union", "misericordia", "fidelidad",
             "compromis", "sagrad", "evangelio", "santific"),
    "xv": ("quincean", "senorita", "chambelan", "corona", "zapatilla", "muneca", "juventud", "etapa", "ninez",
           "misericordia", "sagrad"),
    "bautizo": ("ahijad", "cristian", "renunci", "pecado", "sagrad", "misericordia", "bautism", "criatura", "angel"),
    "graduacion": ("titulo", "diploma", "esfuerzo", "meta", "carrera", "estudi", "generacion", "promocion", "triunf",
                   "exito", "licenciad", "ingenier", "maestr", "profesion", "sacrific"),
    "cumpleanos": ("pastel", "velas", "regalo", "sorpresa", "mananitas", "festej"),
}
EXACTAS_EVENTO = {
    "boda": {"paz", "fe", "une", "unen"},
    "xv": {"paz", "fe", "nina"},
    "bautizo": {"paz", "fe", "agua", "luz", "vela", "creo"},
    "graduacion": {"logro"},
    "cumpleanos": {"vela"},
}
# fórmulas enteras (sobre el texto sin acentos): (patrón, puntos, cómo se llama). Los puntos son para ordenar frases
# (derivados_voz: der["voz_puntos"]); una fórmula de 3 puntos es «la» frase del evento
FORMULAS_EVENTO = {
    "boda": ((r"\b(si,? )?(la |lo |te )?acepto\b", 3, "acepto"), (r"\blos declaro\b", 3, "los declaro"),
             (r"\bmarido y mujer\b|\besposo y esposa\b", 3, "marido y mujer"),
             (r"\bpuede[ns]? besar\b", 3, "puede besar a la novia"),
             (r"\bte (recibo|tomo|acepto|elijo|escojo) (a ti|como)\b", 3, "te recibo"),
             (r"\ben la salud\b|\ben la (enfermedad|prosperidad|adversidad)\b", 2, "en la salud y en la enfermedad"),
             (r"\btodos los dias de (mi|nuestra) vida\b|\bhasta que la muerte\b", 2, "todos los días de mi vida"),
             (r"\b(recibe|te entrego) est[ae] (anillo|alianza|argolla)\b", 2, "el anillo"),
             (r"\blo que dios (ha unido|unio)\b", 2, "lo que Dios ha unido"),
             (r"\bte (prometo|amo)\b", 2, "te prometo"), (r"\bbrind(emos|is|o por)\b|\bsalud\b", 2, "brindis"),
             (r"\b(vivan|que vivan) los novios\b", 2, "vivan los novios"),
             (r"\b(muchas )?gracias\b", 1, "gracias")),
    "xv": ((r"\bmis (quince|xv)\b|\bquince anos\b", 3, "mis quince años"),
           (r"\bbrind(emos|is|o por)\b|\bsalud\b", 2, "brindis"),
           (r"\b(ultima|ultimo) (muneca|juguete)\b|\bcambio de zapatilla", 2, "última muñeca"),
           (r"\bfeliz cumpleanos\b|\bfelicidades\b", 2, "felicidades"),
           (r"\b(mi|nuestra) (hija|princesa|nina)\b", 2, "mi hija"), (r"\b(muchas )?gracias\b", 1, "gracias")),
    "bautizo": ((r"\byo te bautizo\b", 3, "yo te bautizo"),
                (r"\ben el nombre del padre\b", 2, "en el nombre del Padre"),
                (r"\b(renuncian|renuncio|si,? creo|creen en)\b", 2, "renuncias y credo"),
                (r"\b(muchas )?gracias\b", 1, "gracias")),
    "graduacion": ((r"\b(les|los|te) (entrego|otorgo|confiero)\b|\bse le otorga\b", 3, "entrega del título"),
                   (r"\b(lo|la) logr(e|aste|amos|aron)\b", 2, "lo logramos"),
                   (r"\bfelicidades\b|\bfelicitaciones\b", 2, "felicidades"),
                   (r"\b(muchas )?gracias\b", 1, "gracias")),
    "cumpleanos": ((r"\bfeliz cumpleanos\b|\blas mananitas\b", 3, "feliz cumpleaños"),
                   (r"\bpide (un|tu) deseo\b", 2, "pide un deseo"),
                   (r"\bbrind(emos|is|o por)\b|\bsalud\b", 2, "brindis"), (r"\b(muchas )?gracias\b", 1, "gracias")),
}
EVENTO = {"tipo": None, "puesto": False, "t": -1e9}   # el tipo de evento (poner_evento o el estado del programa)


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def poner_evento(tipo):
    """(21-dic, mejora 2443) El tipo de evento (xv, boda, bautizo, graduacion, cumpleanos) para sus palabras clave.
    Con None se vuelve a leer del estado del programa."""
    EVENTO["tipo"] = str(tipo or "").lower() or None
    EVENTO["puesto"] = EVENTO["tipo"] is not None
    EVENTO["t"] = -1e9


def tipo_evento():
    """El tipo de evento: el que se puso (poner_evento) o el del estado del programa (rutas.ESTADO, releído como
    mucho cada 10 s: la ventana vive entre un evento y otro); None si no se sabe."""
    if EVENTO["puesto"]:
        return EVENTO["tipo"]
    import time
    ahora = time.monotonic()
    if ahora - EVENTO["t"] > 10.0:
        EVENTO["t"] = ahora
        try:
            import json
            import rutas
            with open(rutas.ESTADO, encoding="utf-8") as f:
                EVENTO["tipo"] = str(json.load(f).get("tipo_evento") or "").lower() or None
        except Exception:
            EVENTO["tipo"] = None
    return EVENTO["tipo"]


def _clave_evento(w, tipo):
    return w.startswith(CLAVES_EVENTO.get(tipo, ())) or w in EXACTAS_EVENTO.get(tipo, ())


def puntos(texto, tipo=None):
    """(21-dic, mejora 2443) (puntos, [fórmulas y palabras]) de lo que una frase dice PARA ESTE tipo de evento: cada
    fórmula entera («sí, acepto», «los declaro», «brindemos») sus puntos y cada palabra clave distinta, medio punto
    (2 como mucho). Solo ordena frases: no decide qué entra."""
    tipo = str(tipo or tipo_evento() or "").lower()
    n = _normal(texto)
    total, que = 0.0, []
    for patron, pts, nombre in FORMULAS_EVENTO.get(tipo, ()):
        if re.search(patron, n):
            total += pts
            que.append(nombre)
    sueltas = []
    for w in _palabras(texto):
        if len(w) >= 2 and _clave_evento(w, tipo) and w not in sueltas and w != "si":
            sueltas.append(w)
    total += min(2.0, 0.5 * len(sueltas))
    return round(total, 1), que + sueltas[:4]


def nombres_en(texto, nombres=None):
    """(21-dic, mejora 2444) Los nombres del evento que se dicen en una frase, en orden y sin repetir (nombres: los
    que se buscan, ya sin acentos; sin ellos, los de poner_nombres)."""
    buscados = set(nombres) if nombres is not None else NOMBRES
    out = []
    for w in _palabras(texto):
        if w in buscados and w not in out:
            out.append(w)
    return out


def poner_nombres(texto):
    """Las palabras del nombre del evento («NATALIA RAMIREZ», «ANA Y LUIS») cuentan como importantes."""
    NOMBRES.clear()
    NOMBRES.update(w for w in _palabras(texto) if len(w) >= 3 and not w.isdigit() and w not in CONECTORES)


def arranques_de(item):
    """(21-dic, mejora 2439) Lo que el audio dice de dónde EMPIEZA cada frase de la toma: [[t_transcrito, t_real,
    pausa_s, estado]] (estado: «pausa» hay silencio justo antes · «atras» venía hablando: la frase empieza en t_real ·
    «toma» la cámara se encendió con la persona ya hablando · «seguido»/«ruido» no se ve). Lo deja
    derivados_voz.aplicar en it["der"]["voz_ini"]; si aún no pasó por ahí, se lee de su caché. None si no hay nada
    medido o el interruptor está apagado (y todo queda como antes)."""
    if not isinstance(item, dict) or not _mejora(2439):
        return None
    d = (item.get("der") or {}).get("voz_ini")
    if d is None:
        try:
            import derivados_voz
            d = derivados_voz.arranques(item)
        except Exception:
            d = None
    return d or None


def _normal(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


def _palabras(texto):
    return re.findall(r"\w+", _normal(texto))


def _acaba_frase(texto):
    return bool(re.search(r"[.!?…»\"]\s*$", str(texto or "").strip()))


def _empieza_mayus(texto):
    t = str(texto or "").lstrip(" \"'«-—(")
    if t[:1] in ("¿", "¡"):
        return True
    m = re.search(r"[^\W\d_]", t)
    return bool(m) and m.group(0).isupper() and m.start() == 0


def _arrancar(us, arranques, con_mayus):
    """(21-dic, mejora 2439) «La frase empieza donde empieza»: las frases de us que no empezaban de verdad (ok_ini
    False) se miran con lo medido en el audio (arranques_de). Tres casos:
      - «atras»: la persona venía hablando y la transcripción no lo trae (Whisper cortó): la frase se ADELANTA hasta
        el silencio anterior (t_real), si no pisa la frase transcrita de antes ni pasa de RETRO_MAX_S;
      - «pausa» al principio de la toma: la transcripción la puso en 0,0 s pero antes de la primera palabra hay
        PAUSA_INICIO_TOMA_S o más de silencio: empieza ahí de verdad (no venía hablando al encender la cámara);
      - «pausa» con el texto en minúscula: vale si el silencio es de frase (PAUSA_FRASE_S) y no arranca con «y/que…».
    «toma», «seguido» y «ruido» no cambian nada: sigue sin empezar (mejor sin voz que cortada)."""
    for k, u in enumerate(us):
        if u[4]:
            continue
        m = None
        for x in arranques:
            try:
                if abs(float(x[0]) - u[0]) <= 0.06:
                    m = (float(x[1]), float(x[2]), str(x[3]))
                    break
            except (TypeError, ValueError, IndexError):
                continue
        if m is None:
            continue
        t_real, pausa, estado = m
        primera = (_palabras(u[3]) or [""])[0]
        minus = con_mayus and not _empieza_mayus(u[3])
        if t_real - pausa <= 0.06 and pausa < PAUSA_INICIO_TOMA_S:
            continue                             # el silencio del arranque de la cámara, y corto: no prueba nada
        if t_real >= u[1] - 0.3:
            continue                             # el audio no cuadra con esta frase
        if estado == "atras":
            antes = us[k - 1][1] if k else None
            if t_real < INICIO_TOMA_S or u[0] - t_real > RETRO_MAX_S or (antes is not None and t_real < antes - 0.05):
                continue
            u[0], u[4] = round(t_real, 2), True
        elif estado == "pausa":
            if minus and (pausa < PAUSA_FRASE_S or primera in CONECTORES):
                continue
            if u[0] < INICIO_TOMA_S and pausa < PAUSA_INICIO_TOMA_S:
                continue
            u[0], u[4] = round(max(u[0], t_real), 2), True


def unidades(oraciones, dur=None, arranques=None):
    """Junta los segmentos guardados [[ini, fin, n, texto(, ...)]] en FRASES: [[ini, fin, n, texto, ok_ini, ok_fin]].
    ok_ini: empieza de verdad (no a media frase ni con la camara ya grabando a alguien hablando); ok_fin: acaba de
    verdad (punto, pausa o mayuscula despues, sin «y/de/que…» colgando, y no cortada por el final de la toma).
    Segmentos sin texto (cache muy vieja): cada uno es una frase y se da por buena.
    (21-dic, mejora 2439) arranques (arranques_de(item)): lo medido en el audio corrige el inicio (_arrancar)."""
    segs = [o for o in oraciones or [] if len(o) >= 3]
    if not segs:
        return []
    if any(len(o) < 4 or not str(o[3]).strip() for o in segs):
        return [[float(o[0]), float(o[1]), int(o[2]), str(o[3]) if len(o) > 3 else "", True, True] for o in segs]
    # ¿la transcripcion trae mayusculas? (la de DaVinci a veces llega toda en minusculas: ahi no dicen nada). Si las
    # trae, una frase que empieza en minuscula es la continuacion de otra que no se oyo (o que la toma no alcanzo)
    con_mayus = any(re.search(r"[A-ZÁÉÍÓÚÑ]", str(o[3])) for o in segs)
    grupos, actual = [], [segs[0]]
    for prev, sig in zip(segs, segs[1:]):
        ult = (_palabras(prev[3]) or [""])[-1]
        pausa = float(sig[0]) - float(prev[1])
        corte = _acaba_frase(prev[3]) or (ult not in CONECTORES and (
            (con_mayus and _empieza_mayus(sig[3])) or pausa >= PAUSA_FRASE_S))
        if corte:
            grupos.append(actual)
            actual = [sig]
        else:
            actual.append(sig)
    grupos.append(actual)
    out = []
    for k, g in enumerate(grupos):
        a, b = float(g[0][0]), float(g[-1][1])
        texto = " ".join(str(o[3]).strip() for o in g).strip()
        ult = (_palabras(texto) or [""])[-1]
        ok_ini = a >= INICIO_TOMA_S and not (con_mayus and not _empieza_mayus(g[0][3]))
        ok_fin = ult not in CONECTORES and (_acaba_frase(texto) or not (dur and b >= float(dur) - FIN_TOMA_S))
        out.append([a, b, sum(int(o[2]) for o in g), texto, ok_ini, ok_fin])
    if arranques:
        try:
            _arrancar(out, arranques, con_mayus)
        except Exception:
            pass
    return out


def importa(texto, tipo=None):
    """(0-1) cuanto dice lo que se dice: palabras de un momento importante por cada ~12 palabras, sin muletillas ni
    repeticiones («no, no, no»), sin charla de preguntas sueltas. VOTOS/DECLARACION/BRINDIS/PASTOR, con una basta."""
    pal = _palabras(texto)
    n = len(pal)
    if n < MIN_PALABRAS:
        return 0.0
    imp = sum(1 for w in pal if (len(w) >= 2 and w.startswith(IMPORTANTES)) or w in NOMBRES)
    if _mejora(2443):                            # (21-dic) las palabras clave de ESTE tipo de evento también cuentan
        ev = tipo_evento()
        if ev:
            imp += sum(1 for w in pal if len(w) >= 2 and w != "si" and _clave_evento(w, ev)
                       and not w.startswith(IMPORTANTES) and w not in NOMBRES)
    rell = sum(1 for w in pal if w in MULETILLAS) / float(n)
    distintas = len(set(pal)) / float(n)
    preguntas = str(texto).count("?")
    if distintas < 0.5 or rell >= 0.35 or imp == 0:
        return 0.0
    cuatro = [" ".join(pal[k:k + 4]) for k in range(n - 3)]
    if len(cuatro) != len(set(cuatro)):
        return 0.0                               # una linea que se repite: letra de cancion o coro, no un discurso
    if preguntas >= 2 and imp < 2:
        return 0.0                               # «¿Vamos a ver? Sí. ¿Aquí?»: charla
    if tipo in ("VOTOS", "DECLARACION", "BRINDIS", "PASTOR"):
        return round(min(1.0, 0.6 + 0.2 * imp) * (1.0 - rell), 3)
    if imp < IMPORTANTES_MIN:
        return 0.0                               # (2-dic, «no pongas conversaciones sin sentido») una sola palabra
        #                                          suelta («un fuerte aplauso…», «lo logré») no hace un discurso
    return round(min(1.0, imp / max(1.0, n / 12.0)) * (1.0 - min(1.0, rell * 2.0)), 3)


def unidades_de(item):
    """Todas las frases que se transcribieron de una toma (pasajes y cortos), en orden."""
    out = []
    arr = arranques_de(item)                     # (21-dic, mejora 2439) dónde empieza cada frase, por el audio
    for grupo in (item.get("pasajes") or [], item.get("cortos") or []):
        for pa in grupo:
            for u in unidades(pa.get("oraciones") or [], item.get("dur"), arr):
                out.append(u + [pa.get("tipo")])
    out.sort(key=lambda u: u[0])
    return out


def frase_entera(item, ini, fin, texto="", tipo=None):
    """Una frase suelta (frases clave de escenas_ia) llevada a su FRASE ENTERA: (ini, fin, texto) o None si no se
    puede (empieza o acaba a media frase, es mas larga que LARGO_MAX_S o no dice nada)."""
    us = [u for u in unidades_de(item) if u[0] < fin - 0.05 and u[1] > ini + 0.05]
    if us:
        a, b = us[0], us[-1]
        if not (a[4] and b[5]) or b[1] - a[0] > LARGO_MAX_S:
            return None
        t = " ".join(u[3] for u in us)
        return (a[0], b[1], t) if importa(t, tipo) >= IMPORTA_MIN else None
    # sin la frase guardada: solo si no la corto la toma y no queda colgando
    if ini < INICIO_TOMA_S or (item.get("dur") and fin >= float(item["dur"]) - FIN_TOMA_S and not _acaba_frase(texto)):
        return None
    if (_palabras(texto) or [""])[-1] in CONECTORES:
        return None
    return (ini, fin, texto) if importa(texto, tipo) >= IMPORTA_MIN else None


def habla_entera(item, ini_s, dur_s):
    """¿En el tramo [ini_s, ini_s + dur_s] de la toma se dice una frase ENTERA con sentido, sin que el corte del
    plano parta otra? (para el sonido natural de 15/30: ambiente con_habla)"""
    fin_s = ini_s + dur_s
    us = unidades_de(item)
    if not us:
        return False
    if any(u[0] + 0.05 < x < u[1] - 0.05 for u in us for x in (ini_s, fin_s)):
        return False                             # el borde del plano cae a media frase
    dentro = [u for u in us if u[0] >= ini_s - 0.05 and u[1] <= fin_s + 0.05]
    return any(u[4] and u[5] and importa(u[3], u[6]) >= IMPORTA_MIN for u in dentro)


def charla_en(item, ini_s, fin_s, fuerza=0.0):
    """(2-dic, la persona: «no pongas conversaciones sin sentido») ¿En [ini_s, fin_s] de la toma se oye a alguien
    hablar sin decir nada, o a media frase? Para los sonidos reales (aplausos, risas) que suenan solos: si alguien
    platica encima, ese tramo no va. Con transcripcion: cualquier frase que toque el tramo y no quede entera dentro o no
    diga nada. Sin frases guardadas que lo cubran: el oido oye habla (>= HABLA_CHARLA) mas fuerte que el aplauso o la
    risa (fuerza)."""
    buenas = False
    for u in unidades_de(item):
        if u[1] <= ini_s + 0.05 or u[0] >= fin_s - 0.05:
            continue
        dentro = u[0] >= ini_s - 0.05 and u[1] <= fin_s + 0.05
        if not dentro or not (u[4] and u[5]) or importa(u[3], u[6]) < IMPORTA_MIN:
            return True
        buenas = True
    if buenas:
        return False
    o = item.get("oido") or {}
    paso, ven = float(o.get("paso") or 0.0), float(o.get("ventana") or 0.0)
    if not paso:
        return False
    habla = [v for k, v in enumerate(o.get("habla") or []) if k * paso < fin_s and k * paso + ven > ini_s]
    return bool(habla) and max(habla) >= HABLA_CHARLA and max(habla) >= fuerza


def charla_tramos(item, ini_s, fin_s, margen=0.15, permitido=None):
    """(2-dic, la persona: «no pongas conversaciones sin sentido», en los momentos en vivo) Los tramos [(a, b)] de
    [ini_s, fin_s] donde se dice algo sin sentido o una frase que el borde del tramo parte: ahi el audio en vivo se
    calla (y vuelve la musica). Solo con transcripcion (el oido, con ventanas de 8 s, partiria de mas)."""
    # en vivo se juzga el discurso ENTERO (el anuncio del maestro de ceremonias: «Y es el ingreso de la quinceañera»
    # sola no dice mucho, dentro de su anuncio si); la frase partida por el borde, siempre fuera
    # (2-dic, REGLA de la persona: «solo voz si alguien está dando una prédica, no conversaciones») permitido(pasaje):
    # lo que no pasa (charla, el fotógrafo guiando) se calla entero, tenga sentido o no; los «cortos», siempre
    malas = []
    arr = arranques_de(item)                     # (21-dic, mejora 2439)
    for es_corto, grupo in ((False, item.get("pasajes") or []), (True, item.get("cortos") or [])):
        for pa in grupo:
            us = unidades(pa.get("oraciones") or [], item.get("dur"), arr)
            vale = importa(" ".join(u[3] for u in us), pa.get("tipo")) >= IMPORTA_MIN
            if permitido is not None and (es_corto or not permitido(pa)):
                vale = False
            for u in us:
                if u[1] <= ini_s + 0.05 or u[0] >= fin_s - 0.05:
                    continue
                entera = u[0] >= ini_s - 0.05 and u[1] <= fin_s + 0.05
                if not (entera and u[4] and u[5] and vale):
                    malas.append(u)
    malas.sort(key=lambda u: u[0])
    malos = []
    for u in malas:
        a, b = max(ini_s, u[0] - margen), min(fin_s, u[1] + margen)
        if malos and a <= malos[-1][1]:
            malos[-1] = (malos[-1][0], max(malos[-1][1], b))
        else:
            malos.append((a, b))
    return malos

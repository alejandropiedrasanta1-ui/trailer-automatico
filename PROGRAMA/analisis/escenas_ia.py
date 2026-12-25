# -*- coding: utf-8 -*-
"""
escenas_ia.py - Lo que DaVinci Resolve Studio sabe de cada toma, para que el armado "entienda" las escenas.

Usa las IA de Resolve que SI devuelven datos al script (probado en Resolve Studio 21.2):
  - Clasificacion de audio (MediaPoolItem.PerformAudioClassification): deja el metadato Category / Subcategory
    (dialogo, musica, efecto...).
  - Transcripcion (TranscribeAudio + GetTranscription): frases y palabras con su tiempo, en espanol.
Con eso encuentra los momentos clave: VOTOS ("si, acepto", "te prometo"), DECLARACION ("los declaro marido y mujer",
"puede besar a la novia"), AMOR ("te amo"), XV ("mis quince"), BRINDIS ("salud") y DISCURSOS. Los marca en el media
pool (marcador lavanda con la frase) y los entrega al armado: voz sobre la musica y camara lenta en esos instantes.

IntelliSearch NO devuelve nada al script (solo sirve para buscar a mano en Resolve): va al final (indexar.py).
OJO: la transcripcion y la clasificacion solo funcionan con la pagina MEDIOS abierta (en Entrega devuelven False);
este modulo la abre y al terminar vuelve a la pagina que estaba.
Cache: datos/analisis/escenas.json (clave nombre|tamano): no se transcribe dos veces.
"""
import os
import re
import json
import threading
import time
import unicodedata

import rutas

CACHE = os.path.join(rutas.ANALISIS, "escenas.json")
VERSION = 4               # 2: votos mal oidos ("en la salud...") y sin discursos repetitivos; 3: pasajes de habla;
#                           4: quien habla en cada pasaje (la transcripcion de Resolve 21 trae el hablante)
# Las PERSONAS que reconoce Resolve Studio (IntelliSearch con caras): al analizar un clip o una foto deja en su
# metadato «People» las caras que aparecen ("Rostro 3, Rostro 6"...), las mismas de un archivo a otro. Con eso se
# sabe quien es la persona festejada (la cara que sale en mas fotos), que tomas no tienen a nadie de frente (el piso,
# espaldas, detalles) y en cuales sale ella. Cache: datos/analisis/personas.json (clave nombre|tamano).
PERSONAS = os.path.join(rutas.ANALISIS, "personas.json")
PROTAS_POR_TIPO = {"boda": 2}       # cuantas personas son "la protagonista" (en una boda, los dos)
PROTA_MINIMO = 0.08                 # debe salir al menos en esta parte de lo analizado para contar como protagonista
COLOR_MARCADOR = "Lavender"

# lo que el modelo "oye" en musica o ruido (alucinaciones tipicas de los transcriptores): se descarta
ALUCINACIONES = ("suscrib", "gracias por ver", "subtitul", "amara.org", "www", ".com", "dale like", "like y",
                 "comparte", "proximo video", "nos vemos en", "musica", "aplausos", "risas", "gracias por su atencion",
                 "hasta la proxima", "canal", "transcripcion", "♪", "antarctica films")
# (22-dic) y frases enteras que Whisper se inventa en una iglesia con eco (solo si son TODO lo que dice)
ALUCINACION_ENTERA = re.compile(r"\W*la iglesia de \w+( \w+)? de los santos de los ultimos dias\W*")
PATRONES = {
    # los votos se oyen mal a veces ("en la salud de la febrera" = "en la salud y en la enfermedad"): por eso
    # tambien cuentan los pedazos sueltos de la formula
    "VOTOS": [r"\b(si,? )?acepto\b", r"\bte (acepto|recibo|tomo) (a ti|como)\b", r"\b(te )?prometo\b",
              r"\ben la salud\b", r"\ben la (enfermedad|prosperidad|adversidad)\b", r"\btodos los dias de mi vida\b",
              r"\bhasta que la muerte\b", r"\bserte fiel\b", r"\bte sere fiel\b", r"\brespetarte\b",
              # (7-dic, VISTO en la boda 27-nov: «Hoy, frente a todos nuestros seres queridos, te digo, te elijo…»
              # —los votos propios, en el celular— salía DISCURSO de 9 s y no iba en vivo)
              r"\bte (elijo|escojo)\b", r"\bfrente a (todos )?nuestr[oa]s (seres queridos|familias)\b",
              r"\bel resto de mi vida\b",
              # (25-dic, VISTO en la boda 62: con Whisper no se entendían y ahora sí) los anillos y las arras
              r"\brecib[eo] (este anillo|esta alianza|estas arras)\b", r"\b(simbolo|signo|senal) de mi amor\b"],
    "DECLARACION": [r"\blos declaro\b", r"\bmarido y mujer\b", r"\besposo y esposa\b", r"\bpuede besar\b",
                    r"\bbesar a la novia\b", r"\bya pueden\b.*\bbes"],
    "AMOR": [r"\bte amo\b", r"\bte quiero\b", r"\bpara siempre\b", r"\bel amor de mi vida\b"],
    "XV": [r"\bquince\b", r"\bmis xv\b", r"\bfeliz cumpleanos\b", r"\bprincesa\b", r"\bfelicidades\b"],
    # «¡Salud!» es un brindis; «en salud perfecta», «mucha salud» o «la salud y el trabajo», un deseo (25-dic, VISTO: una
    # oración entera por los novios salía BRINDIS)
    "BRINDIS": [r"(?<!\ben )(?<!\bla )(?<!\bmucha )(?<!\bbuena )(?<!\bde )(?<!\bcon )(?<!\btengan )\bsalud\b", r"\bbrindis\b", r"\bbrindemos\b", r"\blevantemos (las|nuestras) copas\b"],
}
PESO_TIPO = {"VOTOS": 1.0, "DECLARACION": 0.95, "AMOR": 0.85, "XV": 0.8, "BRINDIS": 0.7, "DISCURSO": 0.55}
EMOCION = ("gracias", "familia", "orgullos", "siempre", "corazon", "felices", "juntos", "amor", "vida", "dios",
           "bendicion", "hija", "hijo", "papa", "mama", "sueno", "nunca", "mejor", "hermos", "lindo", "feliz")
CLASES_DIALOGO = ("dialog", "dialogo", "speech", "voz", "habla")
# pasajes de habla de corrido (para la voz original de los videos largos)
FE = ("dios", "senor", "cristo", "jesus", "bendi", "oracion", "oremos", "amen", "biblia", "iglesia", "gloria",
      "espiritu", "pastor", "salmo", "proverbio", "evangelio")
PAUSA_PASAJE = 1.6          # s de silencio que aun es el mismo pasaje (respira, aplausos cortos)
PASAJE_MIN_S = 5.0          # s minimos hablando de corrido
PASAJE_MIN_PALABRAS = 12
PESO_PASAJE = {"BRINDIS": 1.0, "VOTOS": 1.0, "PASTOR": 0.9, "DISCURSO": 0.8}


def _normal(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


def _tc_seg(tc, fps):
    """'HH:MM:SS:FF' (o ';FF') -> segundos."""
    m = re.match(r"(\d+):(\d+):(\d+)[:;.](\d+)", str(tc or ""))
    if not m:
        return None
    h, mi, s, f = map(int, m.groups())
    base = int(round(fps)) or 24
    return h * 3600 + mi * 60 + s + f / float(base)


def es_alucinacion(texto):
    n = _normal(texto)
    if not n or re.fullmatch(r"[\W_]+", n):
        return True
    if n.startswith(("[", "(")) and n.endswith(("]", ")")) or ALUCINACION_ENTERA.fullmatch(n):
        return True
    return any(a in n for a in ALUCINACIONES)


def tipo_de(texto):
    n = _normal(texto)
    for tipo, pats in PATRONES.items():
        if any(re.search(p, n) for p in pats):
            return tipo
    palabras = re.findall(r"\w+", n)
    distintas = len(set(palabras)) / float(len(palabras) or 1)      # "¡que lindo! ¡que lindo!..." no es un discurso
    if len(palabras) >= 8 and distintas >= 0.7 and sum(1 for w in palabras if w.startswith(EMOCION)) >= 2:
        return "DISCURSO"
    return None


def _limpio(texto):
    """Sin los '(...)' que pone la transcripcion en las pausas y sin espacios dobles."""
    return re.sub(r"\s+", " ", re.sub(r"\(\s*\.\.\.\s*\)", " ", texto or "")).strip(" ,")


def frases_de(transcripcion, inicio_tc, fps, dur):
    """De la transcripcion de Resolve a [{ini, fin, texto, tipo, puntaje}] en segundos desde el inicio del clip.
    Recorta las frases largas a la parte importante con las palabras (8 s como mucho)."""
    out, previo = [], None
    for seg in (transcripcion or {}).get("segments") or []:
        texto = _limpio(seg.get("text"))
        if es_alucinacion(texto) or _normal(texto) == previo:
            continue
        previo = _normal(texto)
        a, b = _tc_seg(seg.get("start"), fps), _tc_seg(seg.get("end"), fps)
        if a is None or b is None:
            continue
        if inicio_tc and a >= inicio_tc - 1:            # tiempos en el codigo de tiempo de la camara
            a, b = a - inicio_tc, b - inicio_tc
        a, b = max(0.0, a), min(dur or b, b)
        if b - a < 0.6:
            continue
        tipo = tipo_de(texto)
        if tipo is None:
            continue
        palabras = []
        for w in seg.get("words") or []:
            wa, wb = _tc_seg(w.get("start"), fps), _tc_seg(w.get("end"), fps)
            if wa is not None and wb is not None:
                if inicio_tc and wa >= inicio_tc - 1:
                    wa, wb = wa - inicio_tc, wb - inicio_tc
                palabras.append((wa, wb, w.get("text") or ""))
        if b - a > 8.0 and palabras:                     # la frase larga: la ventana de 8 s con la parte clave
            claves = [k for k, (_, _, w) in enumerate(palabras) if tipo_de(w) == tipo] or [0]
            k0 = claves[0]
            # (2-dic, «la voz se corta y no dice nada importante») desde el principio de SU frase (la palabra despues
            # del ultimo punto antes de la clave; antes 4 palabras antes: a media idea) hasta su punto, 12 s como mucho
            k_ini = max([k + 1 for k in range(k0) if re.search(r"[.!?…]$", palabras[k][2].strip())] or [0])
            a = palabras[k_ini][0]
            k_fin = next((k for k in range(k0, len(palabras)) if re.search(r"[.!?…]$", palabras[k][2].strip())),
                         len(palabras) - 1)
            if palabras[k_fin][1] - a <= 12.0:
                b = palabras[k_fin][1]
                texto = " ".join(w for _wa, _wb, w in palabras[k_ini:k_fin + 1]).strip() or texto
                dur_f = b - a
                out.append({"ini": round(a, 2), "fin": round(b, 2), "texto": texto[:160], "tipo": tipo,
                            "puntaje": round(PESO_TIPO[tipo] * (1.0 - min(1.0, abs(dur_f - 4.0) / 6.0) * 0.5), 3)})
                continue
            # (2-dic, «la voz se corta lo que dice») el fin, en el final de una palabra (antes a + 8 s justos: a media
            # palabra)
            hasta = palabras[min(len(palabras) - 1, k0 + 10)][1]
            enteras = [wb for wa, wb, _w in palabras if wa >= a - 0.01 and wb <= min(a + 8.0, hasta) + 0.01]
            b = enteras[-1] if enteras else hasta
            texto = " ".join(w for wa, wb, w in palabras if a - 0.01 <= wa and wb <= b + 0.01).strip() or texto
        dur_f = b - a
        ideal = 1.0 - min(1.0, abs(dur_f - 4.0) / 6.0) * 0.5
        out.append({"ini": round(a, 2), "fin": round(b, 2), "texto": texto[:160], "tipo": tipo,
                    "puntaje": round(PESO_TIPO[tipo] * ideal, 3)})
    return out


CORTO_MIN_S = 2.5           # (29-nov) «cortos»: habla seguida que no llega a pasaje; solo para el minimo garantizado
CORTO_MIN_PALABRAS = 6


def cortos_de(transcripcion, inicio_tc, fps, dur, pasajes):
    """Lo hablado de corrido que NO llega a pasaje (>= CORTO_MIN_S y CORTO_MIN_PALABRAS): el respaldo de la voz original
    cuando el interruptor esta encendido y no hay discursos (build_trailers.elegir_voces, VOZ_MINIMO)."""
    return [c for c in pasajes_de(transcripcion, inicio_tc, fps, dur, CORTO_MIN_S, CORTO_MIN_PALABRAS)
            if not any(c["ini"] < p["fin"] and c["fin"] > p["ini"] for p in pasajes)]


def _partir_en_frases(seg, inicio_tc, fps, a, b):
    """[(ini, fin, texto)] de cada frase (hasta un punto, «?» o «!») de un segmento, con el tiempo de sus palabras;
    None si el segmento no trae palabras o es una sola frase."""
    pal = []
    for w in seg.get("words") or []:
        wa, wb = _tc_seg(w.get("start"), fps), _tc_seg(w.get("end"), fps)
        if wa is None or wb is None:
            return None
        if inicio_tc and wa >= inicio_tc - 1:
            wa, wb = wa - inicio_tc, wb - inicio_tc
        pal.append((max(a, wa), min(b, wb), str(w.get("text") or "").strip()))
    if len(pal) < 2:
        return None
    partes, actual = [], []
    for k, w in enumerate(pal):
        actual.append(w)
        if re.search(r"[.!?…]$", w[2]) and k < len(pal) - 1:
            partes.append(actual)
            actual = []
    if actual:
        partes.append(actual)
    if len(partes) < 2:
        return None
    return [(p[0][0], p[-1][1], " ".join(x[2] for x in p)) for p in partes if p[-1][1] > p[0][0]]


VARIEDAD_TRAMO = 40         # (mejora 2944) palabras de cada tramo al mirar si un pasaje se repite


def _variedad(palabras):
    """(24-dic, mejora 2944) Qué parte de las palabras son distintas (0-1), mirando de 40 en 40. Contadas todas juntas,
    cualquier discurso largo «se repite» («Señor Jesús», «Padre Celestial»…) y se tiraba como si fuera un estribillo:
    MEDIDO en la boda 62, el más largo (193 s de un familiar) no entraba y otro de 73 s quedaba en la raya. Por tramos, los
    40 discursos de todos los eventos dan de 0,65 a 0,87, y un estribillo, una letanía o un bucle, 0,30 o menos."""
    n, t = len(palabras), VARIEDAD_TRAMO
    if n <= t or not _mejora(2944):
        return len(set(palabras)) / float(n or 1)
    v = [len(set(palabras[k:k + t])) / float(t) for k in range(0, n - t + 1, 10)]
    return sum(v) / len(v)


VOZ_TRAMO_PAL = 12          # (mejora 2942) otra voz con menos palabras seguidas (un «amén», un «¡eso!») no parte el pasaje


def _por_voz(oraciones):
    """(24-dic, mejora 2942) Las oraciones seguidas de un pasaje, partidas donde de verdad cambia quien habla: [[...], ...].
    Juntas, el pasaje era «de dos» y se tiraba ENTERO: VISTO en el XV del 19-dic, la carta del papá (87 s) se perdía porque
    detrás, sin pausa, el animador da las gracias."""
    if not _mejora(2942):
        return [oraciones]
    tiras = []                                   # [voz, oraciones, palabras]
    for o in oraciones:
        if tiras and tiras[-1][0] == o[4]:
            tiras[-1][1].append(o)
            tiras[-1][2] += o[2]
        else:
            tiras.append([o[4], [o], o[2]])
    while len(tiras) > 1:                        # la más corta, con su vecina más larga
        k = min(range(len(tiras)), key=lambda i: tiras[i][2])
        if tiras[k][2] >= VOZ_TRAMO_PAL:
            break
        v = max((i for i in (k - 1, k + 1) if 0 <= i < len(tiras)), key=lambda i: tiras[i][2])
        a, b = min(k, v), max(k, v)
        tiras[a:b + 1] = [[tiras[v][0], tiras[a][1] + tiras[b][1], tiras[a][2] + tiras[b][2]]]
        for i in (a, a - 1):                     # y las que quedan juntas de la misma voz son una
            if 0 <= i < len(tiras) - 1 and tiras[i][0] == tiras[i + 1][0]:
                tiras[i:i + 2] = [[tiras[i][0], tiras[i][1] + tiras[i + 1][1], tiras[i][2] + tiras[i + 1][2]]]
    return [t[1] for t in tiras]


PAUSA_MISMA_VOZ = 12.0      # (mejora 3054) hasta aquí puede callar quien habla (se emociona, le aplauden) sin que acabe su
PAUSA_CORTA = 3.0           # discurso, si en conjunto habla la mayor parte del rato; una pausa corta no pide nada
HABLA_MIN_PARTE = 0.55


def _sin_partir(grupos):
    """(25-dic, mejora 3054) Las oraciones de la MISMA persona con una pausa en medio son un solo discurso. Con Cohere cada
    palabra cae en su sitio y se ve cuánto calla quien habla; Whisper estiraba las palabras sobre el silencio y no se notaba.
    VISTO en la boda 62: el papá se queda sin voz 11 s, dice «No tengo palabras» y sigue: salía en dos trozos y sin esa frase.
    Se junta primero lo más cercano. El animador, que habla un poco y calla mucho, no llega a la parte que se pide."""
    if not _mejora(3054):
        return grupos
    grupos = [list(g) for g in grupos]

    def voz(g):
        n = {}
        for o in g:
            n[o[4]] = n.get(o[4], 0) + o[2]
        return max(n, key=n.get)
    while True:
        k_mejor, menor = None, PAUSA_MISMA_VOZ
        for k in range(len(grupos) - 1):
            a, b = grupos[k], grupos[k + 1]
            hueco = b[0][0] - a[-1][1]
            if hueco > menor or not voz(a) or voz(a) != voz(b):
                continue
            dicho = sum(o[1] - o[0] for o in a + b)
            if hueco <= PAUSA_CORTA or dicho >= HABLA_MIN_PARTE * (b[-1][1] - a[0][0]):
                k_mejor, menor = k, hueco
        if k_mejor is None:
            return grupos
        grupos[k_mejor:k_mejor + 2] = [grupos[k_mejor] + grupos[k_mejor + 1]]


def pasajes_de(transcripcion, inicio_tc, fps, dur, min_s=PASAJE_MIN_S, min_pal=PASAJE_MIN_PALABRAS):
    """Los tramos donde alguien HABLA DE CORRIDO (la palabra del pastor, un brindis, un discurso), no frases sueltas ni
    voces del publico: oraciones seguidas (pausas de hasta PAUSA_PASAJE s) que juntas duran al menos PASAJE_MIN_S y
    traen PASAJE_MIN_PALABRAS palabras a ritmo de habla. Devuelve [{ini, fin, texto, tipo, puntaje, oraciones}] con
    `oraciones` = [[ini, fin, n_palabras]] para recortar el pasaje en limites de oracion (nunca a media palabra)."""
    oraciones, previo = [], None
    for seg in (transcripcion or {}).get("segments") or []:
        texto = _limpio(seg.get("text"))
        if es_alucinacion(texto) or _normal(texto) == previo:
            continue
        previo = _normal(texto)
        a, b = _tc_seg(seg.get("start"), fps), _tc_seg(seg.get("end"), fps)
        if a is None or b is None:
            continue
        if inicio_tc and a >= inicio_tc - 1:
            a, b = a - inicio_tc, b - inicio_tc
        a, b = max(0.0, a), min(dur or b, b)
        n = len(re.findall(r"\w+", _normal(texto)))
        if b - a < 0.4 or n < 1:
            continue
        # (2-dic, la persona: «la voz se corta y no dice nada importante») un segmento de Whisper trae a veces dos
        # frases («…ahora y siempre a mí. Que Dios Padre te bendiga…»): con las palabras y su tiempo se parte en cada
        # punto, para que la voz pueda empezar en la frase que empieza de verdad (armado/frases_voz.py junta lo demas)
        partes = _partir_en_frases(seg, inicio_tc, fps, a, b)
        for pa_, pb_, pt_ in partes or [(a, b, texto)]:
            pn = len(re.findall(r"\w+", _normal(pt_)))
            if pn:
                oraciones.append((pa_, pb_, pn, pt_, str(seg.get("speaker") or ""), bool(seg.get("eco"))))
    grupos = []
    for o in oraciones:
        if grupos and o[0] - grupos[-1][-1][1] <= PAUSA_PASAJE:
            grupos[-1].append(o)
        else:
            grupos.append([o])
    grupos = _sin_partir([q for g in grupos for q in _por_voz(g)])
    out = []
    for g in grupos:
        a, b = g[0][0], g[-1][1]
        texto = " ".join(o[3] for o in g)
        normal = _normal(texto)
        palabras = re.findall(r"\w+", normal)
        if b - a < min_s or len(palabras) < min_pal:
            continue
        ritmo = len(palabras) / (b - a)
        distintas = _variedad(palabras)
        if not 1.0 <= ritmo <= 4.5 or distintas < 0.45:      # muy lento = palabras sueltas; muy repetido = un coro
            continue
        fe = sum(1 for w in palabras if w.startswith(FE))
        emo = sum(1 for w in palabras if w.startswith(EMOCION))
        if any(re.search(p, normal) for p in PATRONES["BRINDIS"]):
            tipo = "BRINDIS"
        elif any(re.search(p, normal) for p in PATRONES["VOTOS"] + PATRONES["DECLARACION"]):
            tipo = "VOTOS"
        elif fe >= 2:
            tipo = "PASTOR"
        else:
            tipo = "DISCURSO"
        puntaje = PESO_PASAJE[tipo] * min(1.0, (b - a) / 20.0) ** 0.5 * (0.6 + 0.4 * min(1.0, (fe + emo) / 6.0))
        # quien habla (lo dice la transcripcion de Resolve): el pasaje es de quien mas habla en el; "pureza" = que
        # parte del pasaje es suya. Un discurso es de una persona; muchas voces mezcladas es el publico.
        por_voz = {}
        for o in g:                              # (2942) por palabras: una frase con un hueco en medio «dura» de más
            por_voz[o[4]] = por_voz.get(o[4], 0.0) + (o[2] if _mejora(2942) else o[1] - o[0])
        hablante = max(por_voz, key=lambda k: por_voz[k])
        pureza = por_voz[hablante] / max(0.1, sum(por_voz.values()))
        if hablante and pureza < 0.55:
            continue
        # (22-dic, mejora 2577) qué parte del pasaje es voz con eco o lejana (la que el filtro de voz no oía)
        eco = sum(o[1] - o[0] for o in g if o[5]) / max(0.1, sum(o[1] - o[0] for o in g))
        if eco >= 0.5:
            puntaje *= ECO_PESO
        out.append({"ini": round(a, 2), "fin": round(b, 2), "texto": texto[:400], "tipo": tipo, "palabras": len(palabras),
                    "claves": fe + emo, "puntaje": round(puntaje, 3), "hablante": hablante, "pureza": round(pureza, 2),
                    # (1.8.7) con el texto de cada oracion: la IA editora (guion_voz) lee el trozo exacto que sonara
                    # (25-dic) hasta 400 letras: Cohere no corta las frases largas y con 200 se quedaban sin su final
                    "oraciones": [[round(o[0], 2), round(o[1], 2), o[2], o[3][:400]] for o in g]})
        if eco:
            out[-1]["eco"] = round(eco, 2)
    return out


def _clave(ruta):
    return "%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta))


# (18-nov, la persona: «que ya venga incrustado... una carpeta dentro de mis fotos y videos, no tocar, y ahí vayan los
# datos necesarios») Lo que DaVinci tarda en sacar (personas: 21 min; voces: la transcripcion) viaja tambien con el
# material, en la carpeta oculta «.trailer» de cada carpeta del evento (junto a la ficha del analisis): con la cache
# del programa borrada, o en otra PC, se recupera de ahi y DaVinci no vuelve a analizar.
FICHA_DIR = ".trailer"


def _raices():
    try:
        return [r for r in rutas.fuentes() if os.path.isdir(r)]
    except Exception:
        return []


def _leer_viajero(nombre):
    """Lo guardado con el material (todas las carpetas del evento juntas): {clave nombre|tamaño: datos}."""
    out = {}
    arriba = []                                  # (18-nov) tambien en las carpetas de arriba: se pueden soltar subcarpetas
    for raiz in _raices():
        d = os.path.abspath(raiz)
        for _ in range(4):
            if d not in arriba:
                arriba.append(d)
            sup = os.path.dirname(d)
            if not sup or sup == d or len(sup) <= 3:
                break
            d = sup
    for raiz in arriba:
        try:
            with open(os.path.join(raiz, FICHA_DIR, nombre), encoding="utf-8") as f:
                j = json.load(f)
            if isinstance(j, dict) and j.get("version") == VERSION and isinstance(j.get("datos"), dict):
                out.update(j["datos"])
        except Exception:
            pass
    return out


def _guardar_viajero(nombre, datos):
    """Cada carpeta del evento se lleva lo de SUS archivos. Si el disco no deja escribir, el programa sigue con su cache."""
    # (15-dic) las pruebas (storyboard, probar_en_seco) no escriben nada en el material: solo en la cache de DATOS
    if os.environ.get("TRAILER_NO_ESCRIBIR_MATERIAL") == "1":
        return
    for raiz in _raices():
        try:
            suyas = set()
            for r, dirs, fs in os.walk(raiz):
                dirs[:] = [d for d in dirs if not d.startswith((".", "$"))]
                for f in fs:
                    try:
                        suyas.add("%s|%d" % (f, os.path.getsize(os.path.join(r, f))))
                    except OSError:
                        pass
            mios = {k: v for k, v in datos.items() if k in suyas}
            if not mios:
                continue
            d = os.path.join(raiz, FICHA_DIR)
            os.makedirs(d, exist_ok=True)
            destino = os.path.join(d, nombre)
            with open(destino + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"version": VERSION, "datos": mios}, f, ensure_ascii=False)
            os.replace(destino + ".tmp", destino)
            if os.name == "nt":
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(d, 2)      # oculta
        except Exception:
            pass


def leer_cache():
    viajero = _leer_viajero("voces.json")
    try:
        with open(CACHE, encoding="utf-8") as f:
            j = json.load(f)
        return dict(viajero, **(j.get("clips", {}) if j.get("version") == VERSION else {}))
    except Exception:
        return viajero


def _guardar_cache(clips):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"version": VERSION, "clips": clips}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CACHE)
    _guardar_viajero("voces.json", clips)


def _esperar_transcripcion(project, clip, limite):
    fin = time.time() + limite
    while time.time() < fin:
        tr = clip.GetTranscription() or {}
        if tr.get("segments"):
            return tr
        st = (project.GetTranscribeAudioStatus() or {}).get("JobStatus", "")
        if st in ("Complete", "Completed", "Failed", "Cancelled", "Error"):
            return clip.GetTranscription() or {}
        time.sleep(1.0)
    return clip.GetTranscription() or {}


TRANSCRIBIR_LARGA_S = 45.0      # s: una toma de fiesta «Music» asi de larga se transcribe igual (ahi van los discursos)


MUDA_DB = -70.0               # como build_trailers.MUDA_DB


def toma_muda(it):
    """(8-dic, boda del 27-nov: 89 % del video en silencio digital y Whisper iba a abrir 155 tomas para no oir nada)
    ¿La toma no grabo sonido? Sin pista, o todo su audio medido por debajo de MUDA_DB (igual que build_trailers)."""
    if it.get("audio_pista") is False:
        return True
    niv = [x for x in (it.get("audio") or []) if isinstance(x, (int, float))]
    return bool(niv) and max(niv) <= MUDA_DB


def vale_transcribir(cat, sub, it):
    """¿Se transcribe esta toma? cat/sub = Category/Subcategory de DaVinci ya normalizadas.
    (27-nov, la persona: «el video de 30 no tiene audio original»; MEDIDO en el XV 21-nov: 18 tomas de la fiesta,
    29 min, todas «Music» porque suena el DJ de fondo -> ninguna se transcribio y en 30 min entro UNA voz de 22 s.)
    En la fiesta casi todo suena con musica: el brindis y las palabras de los papas tambien. Por eso «Music» ya no
    descarta si DaVinci oyo dialogo ademas («Music / Dialogue») o si la toma es larga (los discursos se graban de
    corrido). La letra de las canciones la sigue quitando elegir_voces (DISCURSO de fiesta con < 2 claves)."""
    if toma_muda(it):                           # (8-dic) no grabo sonido: no hay voz que escribir
        return False
    if any(x in cat for x in CLASES_DIALOGO) or any(x in sub for x in CLASES_DIALOGO):
        return True
    if not cat or it.get("momento") == "IGLESIA":
        return True
    if it.get("momento") == "FIESTA":
        return "music" not in cat or float(it.get("dur") or 0.0) >= TRANSCRIBIR_LARGA_S
    return False


# (8-dic, VISTO en la boda del 27-nov, 170 videos: el armado 22 min parado en «Escuchando 170 videos» sin escribir nada
# y sin caja negra; la segunda llamada de prueba TUMBO DaVinci, con su volcado) DaVinci SIN VENTANA (-nogui, desde el
# 8-dic siempre que el programa lo abre) no tiene su IA de audio: PerformAudioClassification devuelve True al momento
# sin poner «Category» (MEDIDO: las 35 tomas del armado de las 10:28 quedaron sin categoria), se queda colgada o lo
# tumba; y como sus llamadas no sueltan el candado de Python, se paran TODOS los hilos (el latido y la caja negra
# tambien). Sin ventana no se le pide ni clasificar ni transcribir: la categoria sale del oido del programa (habla y
# musica por ventanas, con los mismos umbrales que elegir_voces) y la voz, solo de Whisper.
OIDO_HABLA = 0.6              # como build_trailers.OIDO_HABLA / OIDO_MUSICA
OIDO_MUSICA = 0.35
OIDO_MUSICA_PARTE = 0.5       # la mitad de las ventanas con musica = «Music»


# (22-dic, mejora 2577) dónde se habla según el oído: desde HABLA_ALTO, y se alarga mientras siga en HABLA_BAJO
HABLA_ALTO, HABLA_BAJO, HABLA_JUNTA_S = 0.45, 0.30, 8.0
ECO_PESO = 0.85               # una voz con eco vale un poco menos: si hay otra igual de buena y limpia, gana la limpia


def tramos_de_habla(it):
    """(mejora 2577) [[ini, fin]] en segundos donde el oído del programa oye hablar en la toma; [] si no lo sabe.
    Con eso Whisper vuelve a oír lo que su filtro de voz se saltó (el sacerdote por las bocinas, la bendición con eco)."""
    o = it.get("oido") or {}
    h, paso, ven = o.get("habla") or [], float(o.get("paso") or 0.0), float(o.get("ventana") or 0.0)
    if not h or paso <= 0 or not _mejora(2577):
        return []
    out, k = [], 0
    while k < len(h):
        if h[k] < HABLA_BAJO:
            k += 1
            continue
        j = k
        while j + 1 < len(h) and h[j + 1] >= HABLA_BAJO:
            j += 1
        if max(h[k:j + 1]) >= HABLA_ALTO:
            a, b = k * paso, min(float(it.get("dur") or 1e9), j * paso + ven)
            if out and a - out[-1][1] <= HABLA_JUNTA_S:
                out[-1][1] = b
            elif b > a:
                out.append([a, b])
        k = j + 1
    return out


def davinci_sin_ventana():
    try:
        return bool(rutas.davinci_sin_ventana_marcado()) and os.environ.get("TRAILER_DAVINCI_SIN_VENTANA", "1") != "0"
    except Exception:
        return False


def categoria_propia(it):
    """(categoria, subcategoria) como las de DaVinci («Music», «Dialogue», «Effect») pero del oido del programa; ("", "")
    si la toma no tiene oido (entonces vale_transcribir la deja pasar y decide Whisper)."""
    o = it.get("oido") or {}
    habla, mus = o.get("habla") or [], o.get("musica") or []
    n = max(len(habla), len(mus))
    if not n:
        return "", ""
    con_musica = sum(1 for x in mus if x >= OIDO_MUSICA)
    con_habla = sum(1 for k in range(len(habla)) if habla[k] >= OIDO_HABLA and (mus[k] if k < len(mus) else 0.0) < OIDO_MUSICA)
    if con_musica >= max(1.0, n * OIDO_MUSICA_PARTE):
        return "Music", "Dialogue" if con_habla else ""
    if con_habla:
        return "Dialogue", ""
    return "Effect", ""


def _falta_transcribir(datos, it):
    """Una toma ya en la cache que la regla de ahora SI transcribiria y nunca se transcribio (la cache de antes del
    27-nov no trae «tr»: ahi solo se quedaron sin transcribir las «Music» de la fiesta)."""
    cat, sub = _normal(datos.get("categoria")), _normal(datos.get("subcategoria"))
    if datos.get("tr") == 1 and not (datos.get("frases") or datos.get("pasajes") or datos.get("cortos")) \
            and datos.get("motor") != "whisper":
        # (30-nov, la persona: «el video de voz original sale muy poco, debe haber más tomas con audio útil». MEDIDO
        # en la boda 14-nov: Whisper oye 345 s de habla en 15 tomas —el maestro de ceremonias 83 s, el pastor 49 s—
        # pero la transcripcion vieja de DaVinci habia dejado 95 de 96 «transcritas» SIN nada y no se repetian)
        # vacia y no fue Whisper: se vuelve a escuchar una vez con Whisper (en la GPU, segundos por toma)
        try:
            import voz_local
            if voz_local.disponible():
                return vale_transcribir(cat, sub, it)
        except Exception:
            pass
    if datos.get("tr") == 1 or datos.get("frases") or datos.get("pasajes"):
        # (29-nov) ya transcrita, pero la cache de antes no guardo los «cortos»: se repasa una vez (DaVinci conserva la
        # transcripcion en el clip: no vuelve a transcribir)
        return "cortos" not in datos and vale_transcribir(cat, sub, it)
    if "tr" not in datos and not ("music" in cat and it.get("momento") == "FIESTA"
                                  or any(x in sub for x in CLASES_DIALOGO)):
        return False
    return bool(cat) and vale_transcribir(cat, sub, it)


# (4-dic, la persona: «optimiza todos los pasos para que no pierdan el tiempo»; MEDIDO en la boda de hoy: Whisper
# escuchó 42 videos UNO TRAS OTRO (133 s) recién después de que DaVinci cargara el media pool y sus metadatos (68 s con
# la tarjeta casi libre). Ahora las tomas que seguro se escuchan (iglesia, fiesta larga, o ya clasificadas por DaVinci
# como habladas) las escucha Whisper en un hilo MIENTRAS DaVinci carga; `entender` toma lo ya oído y espera solo lo que
# esté sonando. TRAILER_VOCES_ANTES=0 lo apaga.
_PREVIA = {"hilo": None, "cola": [], "hechas": {}, "haciendo": None, "parar": False}
_previa_cv = threading.Condition()


def adelantar_voces(items, log=print):
    """Empieza a escuchar con Whisper, de fondo, las tomas que `entender` seguro va a transcribir. Devuelve cuántas."""
    if os.environ.get("TRAILER_VOCES_ANTES") == "0":
        return 0
    try:
        import voz_local
        if not voz_local.disponible():
            return 0
    except Exception:
        return 0
    cache, cola = leer_cache(), []
    for it in items:
        if it.get("tipo") != "video" or not it.get("audio_pista", True) or it.get("descartar"):
            continue
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        d = cache.get(k)
        if d is None:                            # sin clasificar aún: solo lo que se transcribe sea cual sea su clase
            seguro = not toma_muda(it) and (it.get("momento") == "IGLESIA" or (
                it.get("momento") == "FIESTA" and float(it.get("dur") or 0.0) >= TRANSCRIBIR_LARGA_S))
        else:
            seguro = _falta_transcribir(d, it) and vale_transcribir(_normal(d.get("categoria")),
                                                                    _normal(d.get("subcategoria")), it)
        if seguro:
            cola.append((it["ruta"], it))
    if not cola:
        return 0
    _parar_previas()
    n = len(cola)
    with _previa_cv:
        _PREVIA.update(cola=list(cola), hechas={}, haciendo=None, parar=False)
    log("Voz: Whisper escucha %d videos mientras DaVinci carga el material." % n)
    h = threading.Thread(target=_trabajar_previas, args=(log,), name="voces_antes", daemon=True)
    _PREVIA["hilo"] = h
    h.start()
    return n


def _trabajar_previas(log):
    import voz_local
    veces = 5.0 if getattr(voz_local, "SOLO_CPU", False) else 2.0
    while True:
        with _previa_cv:
            if _PREVIA["parar"] or not _PREVIA["cola"]:
                _PREVIA["haciendo"] = None
                _previa_cv.notify_all()
                return
            ruta, it = _PREVIA["cola"].pop(0)
            _PREVIA["haciendo"] = ruta
        try:
            c = voz_local.crudo(ruta, log, limite_s=max(120.0, float(it.get("dur") or 60) * veces),
                                habla=tramos_de_habla(it), oido=it.get("oido"))
        except Exception:
            c = None
        with _previa_cv:
            _PREVIA["hechas"][ruta] = c
            _PREVIA["haciendo"] = None
            _previa_cv.notify_all()


def _tomar_previa(ruta, limite_s=900.0):
    """(lo oído, True) si Whisper ya escuchó esta toma de fondo (si la está escuchando, se espera a que termine, como
    mucho limite_s: 8-dic, VISTO 20 min parado esperando al hilo de fondo trabado); (None, False) si no estaba
    adelantada, aún esperaba turno o no terminó a tiempo (entonces la escucha quien pregunta)."""
    t0 = time.time()
    with _previa_cv:
        if ruta in _PREVIA["hechas"]:
            return _PREVIA["hechas"].pop(ruta), True
        for x in _PREVIA["cola"]:
            if x[0] == ruta:
                _PREVIA["cola"].remove(x)
                return None, False
        while _PREVIA["haciendo"] == ruta:
            if time.time() - t0 > limite_s:
                return None, False
            _previa_cv.wait(1.0)
        if ruta in _PREVIA["hechas"]:
            return _PREVIA["hechas"].pop(ruta), True
    return None, False


def _parar_previas():
    """Corta lo que quede por escuchar de fondo y espera a la que suena (antes de soltar la tarjeta)."""
    h = _PREVIA.get("hilo")
    with _previa_cv:
        _PREVIA["parar"] = True
        _PREVIA["cola"] = []
        _previa_cv.notify_all()
    if h is not None and h.is_alive():
        h.join(660)
    _PREVIA["hilo"] = None


def _voz_local(it, fps, log):
    """(30-nov) La transcripcion con Whisper de CineCaptions (voz_local) o None (sin el, o si fallo)."""
    try:
        import voz_local
        if not voz_local.disponible():
            return None
        c, hecha = _tomar_previa(it["ruta"], max(120.0, float(it.get("dur") or 60) * 5.0) + 300.0)
        if hecha:                                # (4-dic) ya la escuchó de fondo mientras DaVinci cargaba
            tr = voz_local.a_resolve(c, fps)
            return tr if tr is not None and "segments" in tr else None
        # (30-nov, revision) en el procesador (modo liviano, tarjeta chica) Whisper va mas lento: 2x lo que dura la toma
        # no alcanzaba y se apagaba y recargaba en cada toma
        veces = 5.0 if getattr(voz_local, "SOLO_CPU", False) else 2.0
        tr = voz_local.transcripcion(it["ruta"], fps, log, limite_s=max(120.0, float(it.get("dur") or 60) * veces),
                                     habla=tramos_de_habla(it), oido=it.get("oido"))
        return tr if tr is not None and "segments" in tr else None
    except Exception:
        return None


def _con_voz(datos, tr, ini_tc, fps, it):
    """Lo que se dice en la toma (tr: como la transcripción de Resolve), a «datos»: lo que se guarda en la caché."""
    dur = it.get("dur", 0)
    datos["frases"] = frases_de(tr, ini_tc, fps, dur)
    datos["pasajes"] = pasajes_de(tr, ini_tc, fps, dur)
    datos["cortos"] = cortos_de(tr, ini_tc, fps, dur, datos["pasajes"])
    datos["tr"] = 1
    if tr.get("idioma"):                         # (mejora 2451) en qué idioma se habla («es», «en»…)
        datos["idioma"] = tr["idioma"]


def _decir_voz(it, datos, log):
    """Lo que se oyó en la toma, en una línea: el registro la guarda y la página del armado la enseña con su imagen."""
    if datos["pasajes"]:
        log("  %s: %s" % (it["nombre"], " | ".join("%s %.0f s «%s»" % (f["tipo"], f["fin"] - f["ini"], f["texto"][:40])
                                                   for f in datos["pasajes"][:2])))
    elif datos["frases"]:
        log("  %s: %s" % (it["nombre"], " | ".join("%s «%s»" % (f["tipo"], f["texto"][:50])
                                                   for f in datos["frases"][:2])))


def _voz_a_la_pagina(it, datos, log):
    """(23-dic, mejora 2822) Lo que se dijo en la toma, con su segundo, para la escena de las voces (datos_analisis.anotar_voz).
    Sin una ventana que lo pida (TRAILER_PAGINA), nada; nunca frena ni hace caer el análisis."""
    if os.environ.get("TRAILER_PAGINA") == "1":
        try:
            import datos_analisis
            datos_analisis.anotar_voz(it, datos, log)
        except Exception:
            pass


ESCUCHA_CADA_S = 1.0      # (mejora 2622) «escucha n/total | toma», para la página: como mucho una por segundo


def _dice_escucha(log, dicha, n, total, it):
    """(22-dic, mejora 2622) La toma que se escucha, solo para la página del armado: una por segundo como mucho y nunca una
    muda, que pasa al instante (VISTO: 3 en el mismo segundo; con 200 videos, ráfagas). dicha: [cuándo fue la última]."""
    try:
        if _mejora(2622) and time.monotonic() - dicha[0] >= ESCUCHA_CADA_S and not toma_muda(it):
            dicha[0] = time.monotonic()
            log("escucha %d/%d | %s" % (n, total, it["nombre"]))
    except Exception:
        pass


ANTES_LIBRE_GB = 4.0      # (mejora 2576) memoria de video libre para escuchar antes de armar; con menos, al armar


SIN_VOZ_MAX = 0.30        # (mejora 2838) si el oído no llega a esto en NINGÚN momento de la toma, ahí no habla nadie
SONIDO_A_LA_VEZ = 3       # sonidos que se sacan a la vez (3 a la vez: 0,25 s por toma; de uno en uno, 3-4 s)
ESPERAN = 40              # tomas oídas que pueden esperar a «quién habla»: tarda en cargar y Whisper no debe pararse por él
SONIDO_DELANTE = 5        # y cuántos esperan listos: son archivos temporales de 4 MB por minuto


def sin_voz(it):
    """(23-dic, mejora 2838) ¿El oído del programa ya sabe que en la toma no habla nadie? MEDIDO en la boda 62: 30 de las
    122 tomas no llegan a SIN_VOZ_MAX y Whisper no había escrito nada en ninguna. Sin oído, no se sabe: se escucha."""
    h = [x for x in ((it.get("oido") or {}).get("habla") or []) if isinstance(x, (int, float))]
    return bool(h) and max(h) < SIN_VOZ_MAX


def _escuchar_en_cadena(cola, hecha, log, a_la_vista, dicha):
    """(23-dic, mejora 2838; MEDIDO en la boda 62: 118 tomas en 310 s, con la tarjeta parada mientras se sacaba el sonido
    de cada video, y dos veces: para Whisper y para «quién habla») lo mismo, en cadena: el sonido se saca una vez y por
    delante, SONIDO_A_LA_VEZ a la vez; Whisper va seguido (dos o
    tres a la vez no ganan: MEDIDO, se turnan la tarjeta y el total sale igual); «quién habla» va a su lado; y donde el oído
    sabe que no habla nadie no se escucha. hecha(n, k, it, datos) guarda cada una según acaba. Lo que no conteste queda para el armado."""
    import shutil
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    import voz_local
    carpeta = tempfile.mkdtemp(prefix="trailer_voces_")
    saca = ThreadPoolExecutor(SONIDO_A_LA_VEZ, thread_name_prefix="voces_sonido")
    quien = ThreadPoolExecutor(1, thread_name_prefix="voces_quien")
    oye = ThreadPoolExecutor(1, thread_name_prefix="voces_whisper")
    listos, espera = {}, []

    def sonido(n, it):
        if rutas.PARAR.is_set():
            return None
        f = os.path.join(carpeta, "%d.f32" % n)
        return f if voz_local.sacar_audio(it["ruta"], f) else None

    def borra(f):
        try:
            if f:
                os.remove(f)
        except OSError:
            pass

    def oir(n, it):
        """(lo oído, quién habla, su sonido) de una toma."""
        f = listos[n].result()
        if rutas.PARAR.is_set():
            return None, None, f
        c = voz_local.crudo(it["ruta"], None, limite_s=max(120.0, float(it.get("dur") or 60) * 2.0),
                            habla=tramos_de_habla(it), audio=f, voces=False,
                            oido=it.get("oido"))
        return c, c and quien.submit(voz_local.quien_habla, it["ruta"], c["segmentos"], log, f), f

    def cierra(hasta=0):
        """Guarda en orden lo que ya está; se espera si hay más de «hasta» tomas por delante."""
        while espera and (len(espera) > hasta or espera[0][-1].done()):
            n, k, it, datos, oido = espera.pop(0)
            try:
                c, voces, f = oido.result()
            except rutas.Detenido:
                raise
            except Exception:                    # (como _voz_local, de una en una) esa queda para el armado; las demás siguen
                c = voces = f = None
            rutas.revisar_parada()
            if c is None:                        # Whisper no contestó: esta queda para el armado
                borra(f)
                continue
            c["voces"] = voces.result()
            borra(f)
            fps = float(it.get("fps") or 30)
            try:                                 # (COMPROBADO: una transcripción rota tumbaba las voces de todas: 6 de 24 guardadas)
                tr = voz_local.a_resolve(c, fps)
                _con_voz(datos, tr, 0.0, fps, it)
            except Exception:
                continue
            datos["motor"] = "whisper"
            hecha(n, k, it, datos)
    oyen = [n for n, (k, it) in enumerate(cola, 1) if not toma_muda(it) and not sin_voz(it)]
    try:
        for n, (k, it) in enumerate(cola, 1):
            rutas.revisar_parada()
            datos = {"categoria": "", "subcategoria": "", "frases": [], "pasajes": [], "cat_de": "oido", "tr": 0}
            datos["categoria"], datos["subcategoria"] = categoria_propia(it)
            if n not in oyen:
                if not toma_muda(it):            # como si Whisper la hubiera oído sin escribir nada
                    datos.update(tr=1, cortos=[], motor="whisper", sin_voz=1)
                hecha(n, k, it, datos)
                continue
            if a_la_vista:
                _dice_escucha(log, dicha, n, len(cola), it)
            p = oyen.index(n)
            for m in oyen[p:p + SONIDO_DELANTE]:
                if m not in listos:
                    listos[m] = saca.submit(sonido, m, cola[m - 1][1])
            espera.append((n, k, it, datos, oye.submit(oir, n, it)))
            cierra(ESPERAN)
        cierra()
        rutas.revisar_parada()
    finally:
        oye.shutdown(wait=True, cancel_futures=True)
        saca.shutdown(wait=True, cancel_futures=True)
        quien.shutdown(wait=True, cancel_futures=True)
        shutil.rmtree(carpeta, ignore_errors=True)


def escuchar_antes(items, log=print, avance=None, a_la_vista=False):
    """(22-dic, mejora 2576) Las voces ANTES que el plan, en el proceso aparte de la sala de espera (motor.plan_adelantado):
    lo mismo que hace `entender` con DaVinci sin ventana y a la misma caché, así que al armar ya no falta nada. MEDIDO en
    el armado real del XV 19-dic (DaVinci no dio la categoría de ninguna de las 45 tomas y Whisper las escuchó todas):
    202 s con DaVinci abierto, y después el plan se rehacía con las voces y el juez volvía a mirar otros 76 s; aquí, 43 s.
    Toma a toma: si la persona empieza, Whisper se corta y lo oído queda guardado. a_la_vista: la página está delante
    y se le dice qué toma se escucha (2622). Devuelve cuántas tomas quedaron hechas, o None si no toca (apagada, sin
    Whisper, en el procesador o con la tarjeta ocupada): entonces se escucha al armar."""
    if not _mejora(2576) or os.environ.get("TRAILER_VOCES_ANTES") == "0":
        return None
    import voz_local
    if voz_local.SOLO_CPU or not voz_local.disponible():
        return None
    cache, cola = leer_cache(), []
    for it in items:
        if it.get("tipo") != "video" or not it.get("audio_pista", True) or it.get("descartar"):
            continue
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        if k not in cache or _falta_transcribir(cache[k], it):
            cola.append((k, it))
    if not cola:
        return 0
    import vision_ia
    voz_local._hacer_sitio()
    m = vision_ia.memoria_video()
    if m is None or m[1] - m[0] < ANTES_LIBRE_GB:
        log("Voces: la tarjeta está ocupada; se escuchan al armar.")
        return None
    log("Voces: Whisper escucha %d tomas antes de hacer el plan." % len(cola))
    t0, hechas, acabo, dicha = time.time(), 0, threading.Event(), [-ESCUCHA_CADA_S]

    def corta():                                 # la persona empezó: Whisper no termina la toma, suelta la tarjeta ya
        while not acabo.wait(0.5):               # (y si aún estaba cargando, en cuanto cargue)
            if rutas.PARAR.is_set():
                voz_local.apagar(ya=True)
    threading.Thread(target=corta, name="voces_corta", daemon=True).start()
    ia_local = None
    try:                                         # quién habla: su motor, encendido durante toda la vuelta
        import ia_local
        ia_local.usar()
    except Exception:
        ia_local = None
    def hecha(n, k, it, datos):
        nonlocal hechas
        cache[k] = datos
        hechas += 1
        _voz_a_la_pagina(it, datos, log)
        _decir_voz(it, datos, log)
        if avance:
            avance(int(100 * n / len(cola)), "voces %d/%d" % (n, len(cola)))
        if hechas % 10 == 0:
            _guardar_cache(cache)
            if a_la_vista:
                log("  %d/%d escuchados (%.0f s)" % (n, len(cola), time.time() - t0))
    en_cadena = _mejora(2838)
    try:
        if en_cadena:
            _escuchar_en_cadena(cola, hecha, log, a_la_vista, dicha)
        for n, (k, it) in enumerate([] if en_cadena else cola, 1):
            rutas.revisar_parada()
            if a_la_vista:
                _dice_escucha(log, dicha, n, len(cola), it)
            datos = {"categoria": "", "subcategoria": "", "frases": [], "pasajes": [], "cat_de": "oido", "tr": 0}
            datos["categoria"], datos["subcategoria"] = categoria_propia(it)
            if not toma_muda(it):
                fps = float(it.get("fps") or 30)
                tr = _voz_local(it, fps, None)
                rutas.revisar_parada()
                if tr is None:                   # Whisper no contestó: esta queda para el armado
                    continue
                datos["motor"] = "whisper"
                _con_voz(datos, tr, 0.0, fps, it)
            hecha(n, k, it, datos)
    finally:
        acabo.set()
        if hechas:
            _guardar_cache(cache)
        if ia_local is not None:
            try:
                ia_local.soltar()
            except Exception:
                pass
        voz_local.apagar()
    voz_local.repaso(log)
    log("Voces: %d de %d tomas escuchadas en %.0f s%s." % (hechas, len(cola), time.time() - t0, (
        ": al armar ya no hay que esperarlas" if hechas == len(cola) else "; las que faltan, al armar")))
    return hechas


def entender(resolve, project, pares, log=print, transcribir=True):
    """pares: [(MediaPoolItem, item del analisis)] de los videos con audio. Devuelve {clave: {categoria, frases}}
    y deja las frases clave como marcadores en el media pool. Lo ya hecho sale de la cache."""
    cache = leer_cache()
    pendientes = []
    for c, it in pares:
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        if k not in cache or transcribir and _falta_transcribir(cache[k], it):
            pendientes.append((k, c, it))
    if pendientes:
        pagina = None
        try:
            pagina = resolve.GetCurrentPage()
            if pagina != "media":
                resolve.OpenPage("media")         # en Entrega la transcripcion devuelve False
                time.sleep(1.0)
        except Exception:
            pass
        sin_ventana = davinci_sin_ventana()
        if sin_ventana:
            log("Escuchando %d videos: el sonido lo clasifica el oído del programa y la voz la escribe Whisper "
                "(DaVinci va sin ventana y ahí su IA de audio no funciona)." % len(pendientes))
        else:
            log("Escuchando %d videos con la IA de DaVinci (clasificación y transcripción)…" % len(pendientes))
        t0 = time.time()
        # (4-dic, revisión con agentes; MEDIDO: «Escuchando 42 videos» 133 s, y quién habla —pyannote, hablantes.py—
        # arrancaba y cargaba su motor en CADA video: 27 s con arranque y carga contra 11 s de trabajo) el motor de las
        # IAs locales queda encendido durante todo el bucle y se suelta al final
        ia_local = None
        try:
            import ia_local
            ia_local.usar()
        except Exception:
            ia_local = None
        sin_voz, dicha = 0, [-ESCUCHA_CADA_S]
        try:
            for n, (k, c, it) in enumerate(pendientes, 1):
                _dice_escucha(log, dicha, n, len(pendientes), it)
                datos = {"categoria": "", "subcategoria": "", "frases": [], "pasajes": []}
                try:
                    if sin_ventana:
                        datos["categoria"], datos["subcategoria"] = categoria_propia(it)
                        datos["cat_de"] = "oido"
                    else:
                        meta = c.GetMetadata() or {}
                        if not meta.get("Category") and c.PerformAudioClassification():
                            meta = c.GetMetadata() or {}
                        datos["categoria"] = meta.get("Category", "") or ""
                        datos["subcategoria"] = meta.get("Subcategory", "") or ""
                except Exception:
                    pass
                cat = _normal(datos["categoria"])
                vale = transcribir and vale_transcribir(cat, _normal(datos["subcategoria"]), it)
                datos["tr"] = 0                  # 1 = ya se transcribio (haya voz o no): no se repite
                if vale:
                    try:
                        fps = float(c.GetClipProperty("FPS") or it.get("fps") or 30)
                        # (30-nov) primero Whisper large-v3-turbo de CineCaptions en la GPU (voz_local: tiempos desde
                        # 0, palabra por palabra); si no esta o falla, la transcripcion de DaVinci como antes
                        tr = _voz_local(it, fps, log)
                        if tr is not None:
                            ini_tc = 0.0
                            datos["motor"] = "whisper"
                        elif sin_ventana:        # sin Whisper y sin ventana: no se guarda (queda para otra vez) ni se cuelga
                            sin_voz += 1
                            continue
                        else:
                            tr = c.GetTranscription() or {}
                            if not tr.get("segments") and c.TranscribeAudio():
                                tr = _esperar_transcripcion(project, c, max(30.0, it.get("dur", 30) * 1.5))
                            ini_tc = _tc_seg(c.GetClipProperty("Start TC"), fps) or 0.0
                        _con_voz(datos, tr, ini_tc, fps, it)
                    except Exception as ex:
                        log("  %s: no se pudo transcribir (%s)" % (it["nombre"], ex))
                cache[k] = datos
                _decir_voz(it, datos, log)
                if n % 10 == 0:
                    _guardar_cache(cache)
                    log("  %d/%d escuchados (%.0f s)" % (n, len(pendientes), time.time() - t0))
            if sin_voz:
                log("Aviso: %d tomas quedaron sin escribir su voz (Whisper no contestó y DaVinci va sin ventana): "
                    "se intenta otra vez en el próximo armado." % sin_voz)
        finally:
            if ia_local is not None:
                try:
                    ia_local.soltar()
                except Exception:
                    pass
            _guardar_cache(cache)
            try:
                _parar_previas()                   # lo que quedara de fondo
                import voz_local
                voz_local.apagar()                 # suelta la GPU antes de que DaVinci arme
                voz_local.repaso(log)
            except Exception:
                pass
            try:
                if pagina and pagina != "media":
                    resolve.OpenPage(pagina)
            except Exception:
                pass
    if _PREVIA.get("hilo") is not None:          # (4-dic) nada que escuchar aquí: el de fondo se corta y suelta la tarjeta
        try:
            _parar_previas()
            import voz_local
            voz_local.apagar()
        except Exception:
            pass
    # marcadores lavanda con la frase (para verlos en Resolve), sin repetir
    puestos = 0
    for c, it in pares:
        try:
            datos = cache.get(_clave(it["ruta"])) or {}
        except OSError:
            continue
        if not datos.get("frases"):
            continue
        try:
            fps = float(c.GetClipProperty("FPS") or it.get("fps") or 30)
            for f, m in (c.GetMarkers() or {}).items():          # los «VOZ» de antes se rehacen (reglas nuevas)
                if str(m.get("name", "")).startswith("VOZ ·"):
                    c.DeleteMarkerAtFrame(int(f))
            ya = {int(f) for f in (c.GetMarkers() or {})}
            for fr in datos["frases"]:
                cuadro = int(round(fr["ini"] * fps))
                if cuadro in ya:
                    continue
                if c.AddMarker(cuadro, COLOR_MARCADOR, "VOZ · %s" % fr["tipo"], fr["texto"],
                               max(1, int(round((fr["fin"] - fr["ini"]) * fps)))):
                    puestos += 1
        except Exception:
            pass
    if puestos:
        log("  %d frases clave marcadas en el media pool (marcadores lavanda «VOZ»)." % puestos)
    return cache


def leer_personas():
    viajero = _leer_viajero("personas.json")     # (18-nov) lo que viaja con el material; lo del programa manda
    try:
        with open(PERSONAS, encoding="utf-8") as f:
            j = json.load(f)
        return dict(viajero, **j) if isinstance(j, dict) else viajero
    except Exception:
        return viajero


def _guardar_personas(cache):
    os.makedirs(os.path.dirname(PERSONAS), exist_ok=True)
    with open(PERSONAS + ".tmp", "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    os.replace(PERSONAS + ".tmp", PERSONAS)
    _guardar_viajero("personas.json", cache)


HECHOS_INTELLISEARCH = os.path.join(rutas.ANALISIS, "intellisearch.json")   # lo que ya analizo indexar.py en segundo plano
VIDEOS_LIMITE_S = 600.0             # s que como mucho se dedican a reconocer VIDEOS en un armado (el resto, despues)


def _pantalla_despierta(si):
    """Mientras DaVinci analiza, que no se apague la pantalla ni se suspenda la PC. Con la pantalla apagada Resolve
    entra en su «modo de suspension» y el analisis se queda parado (visto el 2026-11-14: el respaldo automatico del
    proyecto se atasco al 7 % detras del cuadro de IntelliSearch y hubo que cerrar DaVinci). Devuelve lo que haya
    que cerrar despues (el proceso caffeinate en la Mac)."""
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | (0x00000002 if si else 0))
        elif si and os.uname().sysname == "Darwin":
            import subprocess
            return subprocess.Popen(["caffeinate", "-d", "-i", "-w", str(os.getpid())])
    except Exception:
        pass
    return None


def _con_limite(fn, limite_s):
    """fn() en un hilo aparte, esperando como mucho limite_s: TimeoutError si DaVinci no contesta."""
    import threading
    res = {}

    def correr():
        try:
            res["v"] = fn()
        except Exception as ex:
            res["e"] = ex
    h = threading.Thread(target=correr, daemon=True)
    h.start()
    h.join(limite_s)
    if h.is_alive():
        raise TimeoutError("DaVinci no contesto en %.0f s" % limite_s)
    if "e" in res:
        raise res["e"]
    return res.get("v")


def _por_carpeta(raiz, pendientes):
    """[(Folder, [pendientes de esa carpeta])]: las fotos primero y luego los videos, las carpetas mas cortas antes.
    La llamada analiza la carpeta entera (lo que ya estaba hecho no importa); un pendiente solo va archivo por archivo."""
    de = {}                                      # id del clip -> su carpeta

    def andar(f):
        for c in f.GetClipList() or []:
            de[c.GetUniqueId()] = f
        for s in f.GetSubFolderList() or []:
            andar(s)
    andar(raiz)
    grupos = {}
    for p in pendientes:
        f = de.get(p[3].GetUniqueId())
        if f is not None:
            grupos.setdefault((p[0], f.GetUniqueId()), (f, []))[1].append(p)
    lotes = [v for _, v in sorted(grupos.items(), key=lambda kv: (kv[0][0], sum(g[1] for g in kv[1][1])))]
    return [l for l in lotes if len(l[1]) > 1]


def reconocer(pares, log=print, limite_s=VIDEOS_LIMITE_S, renderizando=None, raiz=None):
    """pares: [(MediaPoolItem, item del analisis)] de fotos y videos. Pasa por IntelliSearch con caras (modo rapido)
    lo que aun no se analizo y lee las personas de cada uno.
    - Primero las fotos (0,7 s cada una): son las que dicen quien es la persona festejada.
    - Luego los videos, los CORTOS primero y durante limite_s como mucho: en los cortos es donde se esconden las
      tomas accidentales, y se clasifican muchos por minuto. Un video largo (la ceremonia entera) tarda minutos y casi
      seguro trae a la festejada: si no da tiempo, queda sin dato (neutro) y lo analiza despues indexar.py.
    - Lo que ya analizo indexar.py en segundo plano no se repite: solo se lee.
    Se guarda cada poco: si se corta, sigue donde iba. Devuelve la cache {clave: [caras]}."""
    cache = leer_personas()
    try:
        with open(HECHOS_INTELLISEARCH, encoding="utf-8") as f:
            hechos = set(json.load(f))
    except Exception:
        hechos = set()

    def personas_de(c):
        return [x.strip() for x in str(c.GetMetadata("People") or "").split(",") if x.strip()]
    pendientes = []
    for c, it in pares:
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        if k in cache:
            continue
        try:
            ya = personas_de(c)
        except Exception:
            ya = []
        if ya or k in hechos:                    # ya lo analizo alguien: solo se lee
            cache[k] = ya
            continue
        pendientes.append((0 if it["tipo"] == "foto" else 1, float(it.get("dur") or 0), k, c, it))
    if not pendientes:
        _guardar_personas(cache)
        return cache
    pendientes.sort(key=lambda t: t[:3])
    n_fotos = sum(1 for p in pendientes if p[0] == 0)
    log("Reconociendo a las personas con la IA de DaVinci: %d fotos y %d videos (solo la primera vez)…"
        % (n_fotos, len(pendientes) - n_fotos))
    t0, t_videos, hechos_n = time.time(), None, 0
    despierta = _pantalla_despierta(True)
    # (1.6.1, 17-nov) POR CARPETA: cada llamada a AnalyzeForIntellisearch cuesta ~11 s fijos (XV 8-nov: 12 s por foto,
    # 420 archivos = 80 min). Folder.AnalyzeForIntellisearch hace la carpeta entera de una vez: 0,83 s por foto (medido).
    # Lo que no quede resuelto por carpeta sigue despues archivo por archivo, como antes.
    try:
        lotes = _por_carpeta(raiz, pendientes) if raiz is not None else []
    except Exception as ex:
        log("  (por carpeta no se pudo: %s; sigo archivo por archivo)" % ex)
        lotes = []
    trabado = False
    try:
        for carpeta, grupo in lotes:
            es_video = grupo[0][0]
            if es_video and t_videos is None:
                t_videos = time.time()
            if (renderizando and renderizando()) or (es_video and time.time() - t_videos > limite_s):
                break
            dur = sum(g[1] for g in grupo)
            try:
                if not _con_limite(lambda: carpeta.AnalyzeForIntellisearch(True, False), 120.0 + 3.0 * len(grupo) + 0.6 * dur):
                    continue                     # DaVinci dijo que no: esos van despues uno por uno
            except TimeoutError:
                log("  DaVinci se quedó trabado reconociendo la carpeta %s: sigo sin las caras de lo que falta (cierra la "
                    "ventana «Analizar para IntelliSearch» de DaVinci si quedó abierta)." % carpeta.GetName())
                trabado = True
                break
            except Exception as ex:
                log("  carpeta %s: no se pudo reconocer (%s)" % (carpeta.GetName(), ex))
                continue
            for _, _, k, c, it in grupo:
                try:
                    cache[k] = personas_de(c)
                    hechos_n += 1
                except Exception:
                    pass
            _guardar_personas(cache)
            log("  %d/%d reconocidos (%.0f s)" % (hechos_n, len(pendientes), time.time() - t0))
        pendientes = [] if trabado else [p for p in pendientes if p[2] not in cache]
        for n, (es_video, _, k, c, it) in enumerate(pendientes, 1):
            if es_video and t_videos is None:
                t_videos = time.time()
            if renderizando and renderizando():
                break
            if es_video and time.time() - t_videos > limite_s:
                log("  %d videos largos se reconocen después, en segundo plano." % (len(pendientes) - n + 1))
                break
            try:
                # (1.5.7) con limite: el 2026-11-16 DaVinci se trabo en «Indice de archivos - Inicializando...» con 3
                # videos y el armado espero para siempre (ni su «Cancelar» respondia). Si no termina, se sigue sin las
                # caras de lo que falta (quedan neutras) y se avisa.
                if not _con_limite(lambda: c.AnalyzeForIntellisearch(True, False),
                                   90.0 + 0.6 * float(it.get("dur") or 0)):
                    continue
                cache[k] = personas_de(c)
                hechos_n += 1
            except TimeoutError:
                log("  DaVinci se quedó trabado reconociendo %s: sigo sin las caras de lo que falta (cierra la ventana "
                    "«Analizar para IntelliSearch» de DaVinci si quedó abierta)." % it["nombre"])
                break
            except Exception as ex:
                log("  %s: no se pudo reconocer (%s)" % (it["nombre"], ex))
            if n % 25 == 0:
                _guardar_personas(cache)
                log("  %d/%d reconocidos (%.0f s)" % (n, len(pendientes), time.time() - t0))
    finally:
        _guardar_personas(cache)                 # (en Windows el pedido de pantalla lo suelta motor.SinDormir al terminar)
        if despierta is not None:
            try:
                despierta.terminate()
            except Exception:
                pass
    log("  personas reconocidas en %d archivos (%.0f s)." % (hechos_n, time.time() - t0))
    return cache


def aplicar_personas(items, cache=None, tipo="xv"):
    """Pega las personas a los items: it['caras'] = [...] (None si aun no se analizo) e it['prota'] (sale la persona
    festejada). La protagonista es la cara que sale en mas fotos y videos (en una boda, las dos primeras).
    Devuelve (protagonistas, huella): la huella cambia cuando cambia lo que se sabe (para volver a planificar)."""
    cache = leer_personas() if cache is None else cache
    cuenta, analizados = {}, 0
    for it in items:
        try:
            caras = cache.get(_clave(it["ruta"]))
        except OSError:
            caras = None
        it["caras"] = caras
        if caras is None:
            continue
        analizados += 1
        for c in set(caras):
            cuenta[c] = cuenta.get(c, 0) + 1
    orden = sorted(cuenta, key=lambda c: -cuenta[c])
    protas = [c for c in orden[:PROTAS_POR_TIPO.get(tipo, 1)] if cuenta[c] >= max(3, PROTA_MINIMO * analizados)]
    try:                                         # (8-dic, mejora 37) el alto de la cara: primeros planos
        import caras as _caras
        altos = _caras.leer_altos()
    except Exception:
        altos = {}
    con_velo = _mejora(1462)
    for it in items:
        it["prota"] = None if it.get("caras") is None else any(c in protas for c in it["caras"])
        if con_velo and it["prota"] is False and _ella_sin_cara(it):
            it["prota"] = True
        try:
            it["cara_alto"] = altos.get(_clave(it["ruta"]))
        except OSError:
            it["cara_alto"] = None
    # (5-dic, mejora 28) LA GENTE CERCANA: las caras que más salen JUNTO a la protagonista (papás, padrinos, hermanos;
    # en una boda, los papás de los dos) sin ser ella. El armado les da un poco más de peso para que cada una salga
    # al menos en algún plano (antes, si no eran las más vistas, podían no salir nunca)
    juntos = {}
    for it in items:
        if it.get("prota") and it.get("caras"):
            for c in set(it["caras"]):
                if c not in protas:
                    juntos[c] = juntos.get(c, 0) + 1
    cercanos = [c for c in sorted(juntos, key=lambda c: -juntos[c])[:CERCANOS] if juntos[c] >= CERCANO_MIN]
    for it in items:
        it["cercano"] = bool(it.get("caras")) and any(c in cercanos for c in it["caras"])
    return protas, (analizados, tuple(protas), tuple(cercanos))


# (15-dic, mejora 1462 de las 1000: «el velo no la vuelve desconocida») una toma en que la cara de ella no se reconoce
# (de espaldas con el velo, de perfil, mirando su vestido) es de ella si lo dicen DOS: la 12B («quien» novia, novios o
# festejada) y CLIP (festejada >= 0,8 en al menos la mitad de sus cuadros). MEDIDO en la boda 14-nov, con la 1459: tomas
# de la novia con prota 10/12 -> 12/12 (053 mira su vestido, 082 de espaldas con el velo), de los novios 9/11 -> 10/11
# (073, las manos con los anillos); objeto, lugar, invitados igual (el vestido colgado tiene CLIP 1,0 pero la 12B dice
# «objeto»). Las fotos no tienen «quien» de la 12B: quedan como estaban.
ELLA_QUIEN = ("novia", "novios", "festejada")
ELLA_CLIP = 0.8
ELLA_PARTE = 0.5


def _ella_sin_cara(it):
    det = (it.get("ia") or {}).get("detalle") or {}
    if det.get("ia") != "12B" or det.get("quien") not in ELLA_QUIEN:
        return False
    f = (it.get("ia_tomas") or {}).get("festejada") or []
    return bool(f) and sum(1 for x in f if x >= ELLA_CLIP) >= ELLA_PARTE * len(f)


CERCANOS = 4           # caras de la gente cercana (las que más salen con la protagonista)
CERCANO_MIN = 3        # en al menos tantos archivos junto a ella


def _clase_de_voz(texto):
    """(22-dic, mejora 2573) (clase, peso) de lo que se dice (armado/frases_voz.valor), o (None, 1.0) sin ella."""
    if not _mejora(2573):
        return None, 1.0
    try:
        import frases_voz
        return frases_voz.valor(texto)
    except Exception:
        return None, 1.0


VOTOS_PUNTAJE = 1.0    # (22-dic, mejora 2573) unos votos no valen menos por ser cortos («¿aceptas este anillo…?», 10 s)
FE_MIN = 2             # palabras de fe para que un pasaje sea del pastor


def _de_fe(normal):
    """Cuántas palabras de fe hay de verdad: «señoras y señores», «su señor padre» o «el señor Pérez» no son el Señor."""
    n = re.sub(r"\b(senoras? y senor(es|as)?|(su|tu|mi|el|la|al|del|los|las) senor(a|es|as)? "
               r"(?!(jesus|dios|todopoderoso|es|te|nos|les|los|le|me|que|y|en|con|por|para|ha|sea)\b)\w+|senorita\w*)", " ", normal)
    return sum(1 for w in re.findall(r"\w+", n) if w.startswith(FE))


def _retipo(pa):
    """(7-dic) Un pasaje DISCURSO o PASTOR cuyo texto tiene la fórmula de los votos o la declaración es VOTOS (el caché
    guarda el tipo de cuando se escuchó: los patrones nuevos no lo cambiaban sin volver a transcribir).
    (22-dic, mejora 2573; MEDIDO con las 140 frases largas de los eventos guardados) además, sin volver a escuchar nada:
      - los votos con «salud» dentro («en tiempo de enfermedad y salud») salían BRINDIS y los anillos y el «¿acepta por
        esposo…?», DISCURSO: son VOTOS, y no valen menos por cortos;
      - el maestro de ceremonias salía PASTOR por decir «señoras y señores» o «su señor padre» y BRINDIS por «brindemos
        un fuerte aplauso»: DISCURSO (el aviso sigue, pero no como prédica);
      - el puntaje pesa lo que se dice (frases_voz.VALOR_CLASE): votos, familia y brindis ganan a la charla."""
    if not isinstance(pa, dict) or "clase" in pa:            # «clase»: ya pasó por aquí
        return pa
    entero = " ".join(str(o[3]) for o in pa.get("oraciones") or [] if len(o) > 3).strip() or str(pa.get("texto") or "")
    k, peso = _clase_de_voz(entero)
    if k is None:
        if pa.get("tipo") not in ("DISCURSO", "PASTOR"):
            return pa
        normal = _normal(pa.get("texto") or "")
        if any(re.search(p, normal) for p in PATRONES["VOTOS"] + PATRONES["DECLARACION"]) and not any(
                re.search(p, normal) for p in PATRONES["BRINDIS"]):
            return dict(pa, tipo="VOTOS")
        return pa
    normal, tipo = _normal(entero), pa.get("tipo")
    if tipo in ("DISCURSO", "PASTOR", "BRINDIS"):
        if k == "votos":
            tipo = "VOTOS"
        elif tipo == "BRINDIS" and k != "brindis" and not re.search(r"\bsalud\b|\bcopas?\b|\bbrindis\b", normal):
            tipo = "DISCURSO"                    # «brindemos otro fuerte aplauso»
        elif tipo == "PASTOR" and _de_fe(normal) < FE_MIN:
            tipo = "DISCURSO"
    puntaje = float(pa.get("puntaje") or 0.0)
    if tipo == "VOTOS":
        puntaje, peso = max(puntaje, VOTOS_PUNTAJE), max(peso, 1.7)
    return dict(pa, tipo=tipo, clase=k, puntaje=round(puntaje * peso, 3))


# (15-dic, mejoras 1475 y 1484 de las 1000) lo que se oye pero no va de voz original, decidido al pegar lo escuchado (lo
# guardado no cambia: se apaga con su interruptor y vuelve todo):
# 1475 una canción no es habla: en la FIESTA, una frase AMOR, XV o DISCURSO donde el oído (AudioSet) oye sobre todo
#      música en su tramo («musica» >= CANCION_MUSICA y por encima de «habla») es la letra de lo que pone el DJ («te
#      amo», «para siempre»). VOTOS, DECLARACION y BRINDIS no se tocan; en la ceremonia tampoco (el maestro de
#      ceremonias habla sobre la música: «damas y caballeros…» con música 0,59 en la boda 14-nov).
# 1484 groserías e insultos: esa frase, pasaje o corto no va de voz (una palabra no se puede cortar de una frase).
CANCION_MUSICA = 0.6
CANCION_TIPOS = ("AMOR", "XV", "DISCURSO")
GROSERIAS = re.compile(r"\b(put[oa]s?|hijueput\w*|pendej\w*|mierd\w*|cabron(es|as?)?|vergas?|ching\w*|joder|"
                       r"culer[oa]s?|maric(a|as|on|ones)|malparid\w*|cerotes?|pinches?)\b")


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _musica_en(it, a, b):
    """(música, habla) medias del oído (ventanas de 8 s cada 4 s) en el tramo a-b de la toma, o None."""
    o = it.get("oido") or {}
    paso, ven, mus, hab = o.get("paso"), o.get("ventana"), o.get("musica") or [], o.get("habla") or []
    js = [j for j in range(len(mus)) if j * paso < b and j * paso + ven > a] if paso and ven else []
    if not js:
        return None
    return sum(mus[j] for j in js) / len(js), sum(hab[j] for j in js if j < len(hab)) / len(js)


def sirve_de_voz(it, x):
    """(mejoras 1475 y 1484) False si la frase / pasaje / corto x de la toma it es la letra de una canción en la fiesta o
    trae groserías; (2577) y fuera de la iglesia, si solo se oye lejos o con eco y es un aviso o una charla: eso se
    rescata por el sacerdote y los discursos, no por el animador."""
    if not isinstance(x, dict):
        return True
    if x.get("eco", 0) >= 0.5 and x.get("clase") in ("aviso", "charla") and it.get("momento") != "IGLESIA":
        return False
    if _mejora(1484) and GROSERIAS.search(_normal(x.get("texto") or "")):
        return False
    if _mejora(1475) and it.get("momento") == "FIESTA" and x.get("tipo") in CANCION_TIPOS:
        mh = _musica_en(it, float(x.get("ini") or 0.0), float(x.get("fin") or 0.0))
        if mh and mh[0] >= CANCION_MUSICA and mh[0] > mh[1]:
            return False
    return True


def aplicar(items, cache=None):
    """Pega lo que entendio Resolve a los items del analisis: it['frases'], it['pasajes'], it['categoria_audio']."""
    cache = leer_cache() if cache is None else cache
    n = 0
    for it in items:
        if it["tipo"] == "foto":
            continue
        try:
            d = cache.get(_clave(it["ruta"]))
        except OSError:
            d = None
        if d:
            it["frases"] = [x for x in d.get("frases") or [] if sirve_de_voz(it, x)]
            # (7-dic) lo ya escuchado se vuelve a mirar con los patrones de hoy: un DISCURSO que son votos, VOTOS
            it["pasajes"] = [pa for pa in (_retipo(x) for x in d.get("pasajes") or []) if sirve_de_voz(it, pa)]
            # (22-dic, mejora 2573) los cortos también: «señoras y señores, vengan» salía PASTOR y entraba en el de 30 min
            cortos = d.get("cortos") or []
            it["cortos"] = [x for x in ([_retipo(y) for y in cortos] if _mejora(2573) else cortos) if sirve_de_voz(it, x)]
            it["categoria_audio"] = d.get("categoria", "")
            it["transcrita"] = d.get("tr") == 1     # (2-dic) se escucho (aunque no dijera nada que valga)
            if d.get("idioma"):                     # (mejora 2451) solo si Whisper lo oyó (las de antes no lo traen)
                it["idioma_voz"] = d["idioma"]
            n += len(it["frases"]) + 1000 * len(it["pasajes"]) + 37 * len(it["cortos"])
    return n

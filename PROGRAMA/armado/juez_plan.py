# -*- coding: utf-8 -*-
"""juez_plan.py - El JUEZ del plan: la segunda revisión de cada plano ANTES de armar y de renderizar (22-dic, mejora 2522).

La persona, tras ver el 30 min del XV 13-dic (minuto 28: fogata a oscuras, desenfoques, la cámara al piso): «mejora las
IA de análisis más profundo para que no se les pase», «si es necesario una segunda revisión antes de renderizar hazlo con
otras IA de juez para que no se le pasen tomas malas».

MEDIDO en ese armado (con los mapas de la vista que el propio armado escribió en el registro): 252 de los 1.204 s de
video del 30 min (21 %) caían en lo que la vista marcaba malo y 19 planos SEGUIDOS (26:42-29:25) tenían la mitad o más
mala. La fiesta al ritmo se llena con los tramos de los momentos EN VIVO (Planificador._tramos_vivo: perdonan casi todo
lo que la vista marca y unen huecos malos de hasta 8 s) y sus repasos (_toca_malo, nota_plan._malo) solo miraban los
instantes de la IA grande: el registro dijo «2 se quedan» y nota 86/100.

Con el plan ya hecho y antes de marcar los efectos, cada plano de video se juzga otra vez sobre los segundos que de
verdad se ven (nota_plan.ventana) con CUATRO jueces que no se copian:
  1. LA VISTA             las medidas de cada medio segundo (enfoque, movimiento, luz, piso): Planificador.vista
  2. CUADRO A CUADRO      los instantes de la IA grande (Planificador.malo_ia)
  3. DE PRINCIPIO A FIN   los cuadros de la IA grande de principio a fin (ia.detalle.cuadros): dos cuadros malos
                          SEGUIDOS = todo lo de en medio es malo (la vista solo quitaba ±1 s de cada uno: VISTO en la
                          032 del XV, «borrosa» del 17,8 al 51,5 y la revisión la ofrecía del 27,5 al 39)
  4. CLIP                 si en el plano se ve gente (ia_tomas.gente): solo vota, nunca decide solo
y, para lo que queda en duda (un solo juez dudando), un cuadro FRESCO del trozo exacto con la vista ligera (CLIP + caras:
techo, piso, de cabeza) si está a mano (TRAILER_JUEZ_CUADROS=0 lo apaga).

Un plano malo que NO va en vivo se cambia, en este orden: otro trozo limpio de su momento (de su toma o de otra, lo más
cerca en la hora, nunca la de al lado) -> el plano de antes o el de después DURA MÁS (un corte menos) -> una foto de ese
momento (solo donde la versión lleva fotos) -> se queda, con AVISO y contado en la nota del plan (pieza["juez"]).
Lo que va EN VIVO (un vals, un discurso: entero y con su sonido) solo se cuenta.

No importa build_trailers (se ejecuta suelto): recibe sus globales en `g`.
"""
import bisect
import collections
import functools
import math
import os
import re
import sys

PASO = 0.5                    # s de cada casilla del mapa de la vista (build_trailers.PASO_CALIDAD)
PARTE_MALA = 0.5              # con esta parte del plano en lo malo de un juez, ese juez lo da por malo
PARTE_DURA = 0.3              # ...o con esta en lo que no admite duda (al piso, grabada sin querer, acomodando)
PARTE_DUDA = 0.2              # con esta el juez DUDA: hacen falta dos que duden (o el cuadro fresco) para cambiarlo
GENTE_MIN = 0.3               # CLIP: con menos que esto de media, en el plano no se ve gente
CUADRO_S = 1.0                # alrededor de un cuadro malo suelto de principio a fin (build_trailers.DETALLE_CUADRO_S)
MEDIDAS = ("desenfocada", "movida", "oscura", "luces reventadas", "ladeada", "grabada sin querer")   # lo que la vista MIDE
# (22-dic, VISTO en cuadros del XV 13-dic: de 5 planos del final de fiesta de 15 min que la medida sola daba por malos
# —«grabada sin querer», «movida»—, 3 eran el baile bien grabado —la 028 a los 10,9 y 16,9 s, la 027 al 1,5— y solo 1
# era malo de verdad —la 024 a los 20,5 s, de lado al techo, que también lo dice la IA—; en las plantillas 4 y 5, 4 de
# 7. Y la nitidez de un cuadro fresco no los separa: el barrido de la 020 mide 1,3 veces la nitidez de su toma por las
# luces de la cortina) lo que la vista MIDE no decide solo: es una duda. Tampoco «borrosa» ni «espaldas» de la IA sola.
BLANDOS = ("desenfocada", "de espaldas")
CONFIRMA = 0.4                # un tramo malo de la IA de principio a fin con esta parte mala también para la medida, entero
CRECE_MAX_S = 8.0             # lo más que dura un plano que crece para tapar al malo (build_trailers.FIESTA_PLANO_MAX_S)
FRESCOS_MAX = 60              # cuadros frescos por versión, como mucho
JUEZ_CUADROS_MAX = 900        # (2525) cuadros NUEVOS que el juez de cuadros mira por versión (los ya mirados, de memoria)
JUEZ_PLANO_MAX = 5            # cuadros de un mismo plano, como mucho (uno cada ~3,5 s; dos en los cortos)
JUEZ_TOMA_MAX = 4             # recambios de una misma toma que el juez rechaza antes de dejar de probar en ella
JUEZ_VECINO_S = 0.4           # el cuadro flojo suelto se confirma con uno antes y otro después, a esta distancia
JUEZ_IGUAL_S = 0.2            # (2549) un cuadro ya mirado a esta distancia o menos vale por el que se pide
YA_VISTO_S, YA_VISTO_NOTA = 3.05, 8     # (2777) entre dos cuadros con esta nota o más, así de cerca, no se mira otra vez
JUEZ_REJILLA_S = 2.0          # (2810) los cuadros de un plano de más de 7 s caen en estos segundos de su TOMA (…, 4, 6, 8…)…
JUEZ_LARGO_S, JUEZ_LARGO_MAX = 2.8, 7      # …uno cada tanto y tantos como mucho: se aprovechan, y así no cuesta mirar más
JUEZ_PEGADO_S = 0.5           # …y lo ya mirado a esto o menos de uno de ellos vale por él
# (2812) lo que el juez rechazó en la boda 62 según la nota que la misma IA le puso al cuadro al analizar (1.120 cuadros)
PREVIA = {10: 0.0, 9: 0.02, 8: 0.1, 7: 0.26, 6: 0.7, 5: 0.8, 4: 0.3, 3: 0.55, 2: 0.7, 1: 0.7}
PREVIA_SIN, PREVIA_PESA, PREVIA_NO = 0.28, 0.35, 0.6     # sin nota; lo que pesa al ordenar; con más, solo si no hay otro
RIESGO_CERCA_S = 1.05         # (2812) lo que el juez vio a esto o menos dice qué se puede esperar de un segundo
# (23-dic, mejora 2810; MEDIDO con las respuestas del juez en tres eventos: entre dos 8 a 2 s o menos uno del otro rechaza el
# 2,4 % de 2.225 cuadros —lo que cambia de opinión ante el mismo—; a 3 s, el 3,9; a más, 8 de 76) con menos cuadros mirados los
# huecos serían más anchos: los dos hermosos, a esto como mucho
YA_VISTO_HUECO_S = 2.05
# (VISTO en la boda 62 ya entregada: el novio de espaldas tapando a la novia, H095 de 4,5 a 6,4 s; nadie lo miró, eran todos «8 ≈») los
# que se apuntan con esa regla llevan esta marca; los de antes no valen: se deciden otra vez (_leer_memoria)
YA_VISTO_VALE = 2
YA_VISTO = "≈ "               # …y así empieza en la memoria lo que se dio por visto (qué se ve: lo del cuadro de al lado)
VUELVE_TRAS = 3               # (2607) el recambio no sale de una toma que ya se ve a tantos planos o menos, si hay otra
DUDA_NOTA = 6                 # (2602) si el peor de los dos cuadros de un plano pasa pero no de esta nota…
DUDA_EN = 0.85                # …se mira también este punto del plano: su final
SUELTO_BUENA = 7              # (2602) un cuadro malo entre dos con esta nota o más está suelto: se mira otra vez
EN_ESPERA = [False]           # (2547) True mientras el juez revisa en la sala de espera: ahí el tiempo es gratis y cada
#                             cuadro se mira de verdad (MEDIDO: con los pegados, el plan del armado salía otro y pedía
#                             178 cuadros nuevos; mirándolos todos y dando otra vuelta, ninguno)
JUEZ_DICE_S = 60              # (2557) en el armado, cada cuánto dice el juez por dónde va
JUEZ_EN_FILA = 2              # (2548) cuadros sacándose del video por cada pregunta que la tarjeta atiende a la vez
SOLO_MIRA = [False]           # (2813) True: el repaso solo mira los planos elegidos, sin buscarles recambio
AVANCE = [None]               # (2547) f(mirados, de) mientras el juez mira cuadros juntos (motor._juez_adelantado)
FALTAN, SIN_MIRAR = set(), {}        # (2601) los videos que el juez no encontró en su sitio, y los cuadros que pidió y no
#                             pudo mirar, con su porqué ("video": falta · "cuadro": no salió · "ia": no contestó)
MEMORIA = "juez_cuadros.json"  # en DATOS/analisis: lo que el juez ya miró no se vuelve a mirar
_MEM = {"cuadros": None, "nueva": False}
REC_IGUAL = 0.05              # (2600) dos recortes de una toma con el centro así de cerca (parte del lado) son el mismo
REC_MANDA_S = 0.5             # (2600) a esta distancia de un recorte ya mirado, lo que se supo de la toma entera no cuenta
_CAMS = {}                    # (2600) {(toma, desde, largo): centro de su franja 9:16} de lo medido en este proceso
REVIVE_S = 95.0               # (2601) lo más que espera el juez a que acabe la pausa de la IA (vision_ia.CORTE_S)
# (25-dic, mejora 2957) la pausa dura 90 s de reloj y lo que se pedía en ellos se daba por no contestado: en un equipo rápido eran
# cientos de cuadros, en uno lento diez, y la segunda vez en el mismo video ya no se volvía a preguntar. Ahora TODO lo que cayó en
# una pausa se pregunta otra vez cuando acaba, y se espera de nuevo mientras entre una y otra haya contestado algo: si no contesta
# nada, no va a volver. Lo que se espere de más, si cabe en el 15 % de lo que suele durar un armado (vertical.puede_alargar)
REVIVE_VECES = 4
FLOJO_NOTA = 6                # (2603) un plano en el que ningún cuadro pasa de esta nota es flojo: pasa, pero no gusta
FLOJO_GANA = 1.0              # (2603) lo que tiene que subir la nota media para que valga la pena cambiarlo
FLOJO_SIN_ELLA = 7.0          # (2603) en el 9:16, una franja que enseña a otra gente con menos de esta media es floja
FLOJOS_MAX = 14               # (2603) planos flojos que se intentan mejorar por versión, los peores primero…
FLOJOS_CUADROS = 80           # …y cuadros nuevos que el juez mira para eso, como mucho
NOTA_PESA = 0.05              # (2603) cuánto pesa cada punto de nota ya sabida al ordenar los recambios
DICE = [None]                 # (2621) el registro de fuera cuando el juez mira en su proceso aparte (ahí self.log calla)
DICE_CADA_S = 1.0             # (2621) una línea por segundo como mucho: más no se alcanzan a leer
_DICHO = {"t": 0.0, "cola": None, "n": 0, "otros": []}


def _a_la_pagina(a=None, t=None, d=None, i=0, de=0):
    """(mejora 2621, para la página del armado) «juez cuadro | {…}»: lo que el juez acaba de mirar, con el JPG que miró
    (vistas_previas/juez/<n>.jpg). Una línea por segundo como mucho: de las de ese segundo, la que rechaza y, si no
    hay, la más nueva. Sin argumentos: dice la que quedara. Solo con DICE puesto (motor._juez_adelantado)."""
    log = DICE[0]
    if log is None or not _activa(2621):
        return
    try:
        import json
        import time
        import rutas
        import vision_ia
        if d:
            nota, motivo = vision_ia.leer_juez(d)
            if nota is not None:
                malo = nota <= vision_ia.JUEZ_NOTA_MALA
                # (23-dic, mejora 2825) los del mismo segundo que no se enseñan van en «o» [toma, segundo, nota, motivo]:
                # así la página cuenta TODO lo que miró y lo que dejó fuera, y no una muestra
                if _activa(2825):
                    if _DICHO["cola"] is None or malo or not _DICHO["cola"][0]:
                        x = _DICHO["cola"][1] if _DICHO["cola"] else None
                        otro = [x["a"], x["t"], x["n"], x["v"]] if x else None
                    else:
                        otro = [os.path.basename(a), t, nota, motivo]
                    if otro:
                        _DICHO["otros"].append(otro)
                if _DICHO["cola"] is None or malo or not _DICHO["cola"][0]:
                    _DICHO["cola"] = (malo, {"a": os.path.basename(a), "t": t, "n": nota, "v": motivo,
                                             "q": str(d.get("que_se_ve") or "")[:90], "i": i, "de": de}, d.get("_jpg"))
        if _DICHO["cola"] is None or (d is not None and time.time() - _DICHO["t"] < DICE_CADA_S):
            return
        x, jpg = _DICHO["cola"][1:]
        _DICHO["cola"], _DICHO["t"] = None, time.time()
        if _DICHO["otros"]:
            x["o"], _DICHO["otros"] = _DICHO["otros"][:24], _DICHO["otros"][24:]
        if jpg:
            carpeta = os.path.join(rutas.DATOS, "vistas_previas", "juez")
            os.makedirs(carpeta, exist_ok=True)
            if not _DICHO["n"]:                      # lo de la vez pasada: solo los cuadros que escribe esto
                for f in os.listdir(carpeta):
                    if f.endswith(".jpg") and f[:-4].isdigit():
                        os.remove(os.path.join(carpeta, f))
            _DICHO["n"] += 1
            x["j"] = os.path.join(carpeta, "%d.jpg" % _DICHO["n"])
            with open(x["j"], "wb") as f:
                f.write(jpg)
        log("juez cuadro | " + json.dumps(x, ensure_ascii=False))
    except Exception:
        pass


def cambia(log, linea, s, it, t, motivo, it2=None, t2=None, como="queda"):
    """(mejora 2621, para la página del armado) «juez cambia | {…}»: el plano del segundo s de la línea que el juez da
    por malo: a/t = la toma y el segundo que salen, v = por qué, b/u = los que entran y c = cómo (trozo · toma · crece ·
    foto · corrido · dron · mejor · queda)."""
    if not log or not _activa(2621):
        return
    try:
        import json
        x = {"l": str(linea or ""), "s": round(float(s), 1), "a": os.path.basename((it or {}).get("ruta") or ""),
             "t": round(float(t or 0.0), 1), "v": str(motivo or ""), "c": como}
        if it2:
            x.update(b=os.path.basename(it2.get("ruta") or ""), u=round(float(t2 or 0.0), 1))
        log("juez cambia | " + json.dumps(x, ensure_ascii=False))
    except Exception:
        pass


def _tiempos_juez(a, l):
    """Los segundos de un trozo que mira el juez de cuadros: dos (al 35 y al 70 %, como se midió) y, en un plano
    largo, uno cada ~3,5 s (JUEZ_PLANO_MAX como mucho)."""
    if l <= 7.0:
        return (a + l * 0.35, a + l * 0.7)
    n = min(JUEZ_PLANO_MAX, int(round(l / 3.5)))
    if _activa(2810):
        return _en_rejilla(a, l, max(n, min(JUEZ_LARGO_MAX, int(round(l / JUEZ_LARGO_S)))))
    return tuple(a + l * (i + 0.5) / n for i in range(n))


def _solo_se_revisa():
    """(23-dic, mejora 2813) ¿Este plan es solo para que el juez mire (la revisión de antes de armar)? Entonces no se pide otra
    vuelta por lo malo que quede (build_trailers.segunda_vuelta): la revisión ya repite el plan entero con lo que vio, y lo que
    mirara esa otra vuelta era para un plan que no se arma. Las plantillas sí la dan (armar_ref._elegir_con_el_juez): son pocos
    planos y es ahí donde el video se reparte de otra manera."""
    return SOLO_MIRA[0] or (EN_ESPERA[0] and _activa(2813))


def _cada_tanto(a, l):
    """Los segundos con que se busca DÓNDE está lo malo de un plano (PARTIR_MIRA_S). (2810) Los de la rejilla de su toma."""
    if not _activa(2810):
        return [round(a + PARTIR_MIRA_S * (i + 0.5), 1) for i in range(int(l / PARTIR_MIRA_S))]
    k0, k1 = int(math.ceil((a + 0.15) / PARTIR_MIRA_S)), int(math.floor((a + l - 0.15) / PARTIR_MIRA_S))
    return [round(k * PARTIR_MIRA_S, 1) for k in range(k0, k1 + 1)]


def _en_rejilla(a, l, n):
    """(23-dic, mejora 2810; MEDIDO en la boda 62: 2.943 de los 3.717 cuadros que pedía la revisión estaban a un segundo o
    menos de otro ya mirado: de una vuelta a otra, el corte se corre unas décimas) Los n segundos de un plano LARGO, llevados al
    más cercano de la rejilla de su toma (JUEZ_REJILLA_S). MEDIDO en 12.000 trozos al azar de cuatro eventos, con el corte
    corrido cuatro veces: caza algo más de lo malo (515 de 537 frente a 493) con un tercio menos de cuadros. En los de 7 s o menos, no: mover el cuadro medio
    segundo dejaba pasar un 3 % más; ahí solo se aprovecha lo que ya está mirado al lado (_pegado)."""
    quedan = [k * JUEZ_REJILLA_S for k in range(int(math.ceil((a + 0.15) / JUEZ_REJILLA_S)),
                                                int(math.floor((a + l - 0.15) / JUEZ_REJILLA_S)) + 1)]
    out, n = [], min(n, len(quedan))
    for t in (a + l * (i + 0.5) / n for i in range(n)):
        x = min(quedan, key=lambda h: abs(h - t))        # (a más de 7 s le caben siempre al menos tantos como pide)
        quedan.remove(x)
        out.append(x)
    return tuple(sorted(out))


def _memoria():
    """{clave del cuadro: [nota, motivo, qué se ve]} lo que el juez de cuadros ya miró (de esta pregunta y este lado)."""
    if _MEM["cuadros"] is None:
        _MEM["cuadros"] = _leer_memoria()
    return _MEM["cuadros"]


_INDICE = {"mem": None, "foto": {}, "que": {}, "por": {}, "rec": {}}
NADA = []                     # las notas de una toma que no tiene ninguna: siempre esta lista, que no se toca


def _la_misma(a, b):
    """¿Es la misma lista del índice (o las dos vacías)? Entonces lo calculado con ella vale."""
    return a is b or not (a or b)


def _nota_de(k, v):
    """De un cuadro de la memoria: ((es un recorte, toma), dato para el índice), o None si no es una nota."""
    p = k.rsplit("|", 1)
    try:
        if isinstance(v[0], (int, float)):
            dato = (float(p[1]), v[0], v[1])
            if k.startswith("rec"):                  # «recx0.34|toma»: (eje, centro, dato, quién es lo principal)
                pre, _, de = p[0].partition("|")
                return (True, de), (pre[3], float(pre[4:]), dato, v[3] if len(v) > 3 else "")
            return (False, p[0]), dato
    except Exception:
        pass
    return None


def _indice_al_dia(mem):
    """(25-dic, MEDIDO en la boda 62: rehacer el índice entero por cada cuadro que el juez apunta eran 11 ms, y con él se
    tiraba todo lo ya contestado de TODAS las tomas) ({toma: [(segundo, nota, motivo)]}, {toma: [(eje, centro, dato, quién)]}) de la
    memoria del juez, como si se leyera entera ahora: la lista de una toma solo es otra si cambió algo suyo, así que quien guarda algo
    calculado con ella sabe si aún vale con mirar si es la misma. Las listas no se tocan: se hacen otras."""
    i = _INDICE
    if i["mem"] is not mem:                          # otra memoria (recién leída, o junta con la del disco): entera
        i.update(mem=mem, foto=dict(mem), que={}, por={}, rec={})
        for k, v in mem.items():
            n = _nota_de(k, v)
            if n is not None:
                i["que"][k] = n[0]
                (i["rec"] if n[0][0] else i["por"]).setdefault(n[0][1], []).append(n[1])
        return i["por"], i["rec"]
    foto, que, crecen, rehacer = i["foto"], i["que"], {}, set()
    for k, v in mem.items():
        if foto.get(k) is v:
            continue
        n = _nota_de(k, v)
        if k in foto:                                # el mismo cuadro, mirado otra vez: en su sitio de la lista
            rehacer |= {q for q in (que.pop(k, None), n and n[0]) if q}
        elif n is not None:
            crecen.setdefault(n[0], []).append(n[1])
        if n is not None:
            que[k] = n[0]
        foto[k] = v
    if len(foto) != len(mem):                        # y los que ya no están (_mudar)
        for k in [k for k in foto if k not in mem]:
            del foto[k]
            q = que.pop(k, None)
            if q:
                rehacer.add(q)
    for q, los in crecen.items():
        if q not in rehacer:                         # lo que se apunta va al final de la memoria: al final de su lista
            d = i["rec"] if q[0] else i["por"]
            d[q[1]] = d.get(q[1], []) + los
    if rehacer:
        otras = {q: [] for q in rehacer}
        for k, v in mem.items():
            q = que.get(k)
            if q in otras:
                otras[q].append(_nota_de(k, v)[1])
        for q, los in otras.items():
            d = i["rec"] if q[0] else i["por"]
            if los:
                d[q[1]] = los
            else:
                d.pop(q[1], None)
    return i["por"], i["rec"]


_SELLOS = {}


def _sellos(que, d, de_quien):
    """(25-dic) {de quién: marca} de un diccionario que crece: la marca de cada uno es otra cuando cambia o entra algo suyo."""
    s = _SELLOS.setdefault(que, {"de": None, "n": -1, "foto": {}, "marca": {}})
    if s["de"] is not d or s["n"] != len(d):
        if s["de"] is not d:
            s.update(de=d, foto={}, marca={})
        foto = s["foto"]
        for k in [k for k in foto if k not in d]:
            del foto[k]
            s["marca"][de_quien(k)] = object()
        for k, v in list(d.items()):
            if k not in foto or foto[k] is not v:
                foto[k] = v
                s["marca"][de_quien(k)] = object()
        s["n"] = len(d)
    return s["marca"]


def mirados():
    """Cuántos cuadros de la memoria MIRÓ el juez: sin lo medido, lo de la vista ligera ni lo dado por visto (2777); y fotos.
    (2920) Durante la revisión de antes de armar, sin las fotos: se miran cuando el plan ya casi no cambia y no lo cambian, y
    contadas pedían una vuelta entera de más (motor._juez_adelantado, JUEZ_BASTA)."""
    fotos = 0 if EN_ESPERA[0] and _activa(2920) else len(_fotos_vistas())
    return fotos + sum(1 for k, v in _memoria().items() if not str(k).startswith(("mov|", "vl"))
                       and not (len(v) > 2 and str(v[2]).startswith(YA_VISTO)))


# (24-dic, mejora 2888; VISTO plano a plano en el de 30 min de la boda 62: de sus 70 fotos, una docena tenía la espalda de
# alguien tapando media imagen —F371, F372, F577: 4, 7 y 12 s—, unos altavoces con una nuca, una movida) el juez solo miraba
# los videos. Las fotos que el plan elige se miran con la misma pregunta, una sola vez en la vida de cada una; las malas no
# entran en el plan siguiente (Planificador._foto_mala). En su archivo: el índice de los cuadros recorre todas sus claves
FOTOS_MEM = "juez_fotos.json"
FOTOS_MAX = 160                                  # fotos nuevas por plan, como mucho
FOTO_FUERA = ("algo delante", "cortada o de espaldas")      # con esto no entra ni con buena nota: hay cientos donde elegir
_FOTOS = {"d": None, "nueva": False}


def _leer_fotos():
    try:
        import json
        import rutas
        import vision_ia
        with open(os.path.join(rutas.ANALISIS, FOTOS_MEM), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("version") == vision_ia.JUEZ_VERSION:
            return dict(d.get("fotos") or {})
    except Exception:
        pass
    return {}


def _fotos_vistas():
    """{clave de la foto: [nota, motivo, qué se ve]} de lo que el juez ya miró."""
    if _FOTOS["d"] is None:
        _FOTOS["d"] = _leer_fotos()
    return _FOTOS["d"]


def _clave_foto(it):
    """Lo que no cambia aunque el programa la renombre o le escriba sus datos: cómo se ve y cuándo se hizo."""
    return "%s|%s" % (it.get("dhash") or "", it.get("hora_camara") or it.get("nombre_original")
                      or os.path.basename(it.get("ruta") or ""))


# (24-dic, mejora 2920; VISTO plano a plano en el de 30 min ya renderizado de la boda 62: de sus 16 planos malos, 10 eran FOTOS
# y el juez les había puesto de 6 a 10) la miraba ENTERA y el video enseña otra cosa: un 16:9 que pierde arriba y abajo y que
# además empieza más cerca (el Dynamic Zoom de DaVinci, de 1,25 a 1). La novia de la F356, con un 8, salía sin cabeza. Ahora el
# juez ve lo que se va a ver al empezar, que es lo más cerrado; su nota va aparte (FOTO_VISTA delante de la clave): en la intro
# la foto sale entera y ahí vale la de siempre
FOTO_ZOOM = 1.25
FOTO_VISTA = "16:9|"
FOTO_VISTA_CABE = "16:9c|"                       # (25-dic, mejora 2959) y con el encuadre y el movimiento de foto_cabe
FOTO_CARA_ZOOM = 1.12                            # la cara que manda, medida por el análisis: a medio camino del zoom...
FOTO_CARA_FUERA = 0.25                           # ...con esta parte o más (con su frente) fuera del cuadro, sale cortada


def _ventana_foto(it, zoom=FOTO_ZOOM):
    """(mejora 2920) Lo que enseña de esa foto un video horizontal con ese zoom: (x0, y0, x1, y1) de 0 a 1. Llena el 16:9,
    corrida lo que la corre el armado para no cortar cabezas (derivados_fotos.ventana_169). None, una foto de pie: entra entera."""
    if not it.get("horizontal", True) or not _activa(2920):
        return None
    if _activa(2959):
        try:
            import foto_cabe
            p = foto_cabe.plan(it)
            return None if p["entera"] else p["cerrada"]
        except Exception:
            return None
    try:
        import derivados_fotos
        w, h = derivados_fotos._forma(it)
        f = (w / float(h)) / (16.0 / 9.0)
        ancho, alto = min(1.0, 1.0 / f), min(1.0, f)
        # el armado la corre en la pantalla, ya acercada: en la foto es ese corrimiento entre el zoom. COMPROBADO contra el video
        # ya renderizado de la boda 62: 26 fotos con su zoom (1,25 al empezar, 1,12 a la mitad, 1 al final) y 18 con su altura
        zoom = max(1.0, zoom)
        x, y, z = 0.5, 0.5 + (derivados_fotos.ventana_169(it) or 0.0) / zoom, 0.5 / zoom
        return x - z * ancho, max(0.0, y - z * alto), x + z * ancho, min(1.0, y + z * alto)
    except Exception:
        return None


def _foto_como_se_ve(it, lado):
    """(mejora 2920) El JPEG en base64 de la foto tal como empieza en el video (_ventana_foto); entera, si no se recorta."""
    v = _ventana_foto(it)
    if v is None:
        import vision_ia
        return vision_ia._foto(it["ruta"], lado)
    try:
        import base64
        import io
        from PIL import Image, ImageOps
        with Image.open(it["ruta"]) as im0:
            im0.draft("RGB", (lado * 2, lado * 2))
            im = ImageOps.exif_transpose(im0).convert("RGB")
        w, h = im.size
        im = im.crop((int(v[0] * w), int(v[1] * h), int(v[2] * w), int(v[3] * h)))
        im.thumbnail((lado, lado))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=88)
        return base64.b64encode(b.getvalue()).decode()
    except Exception:
        return None


def _clave_vista(it):
    """La clave de la foto en la memoria del juez tal como sale en un video horizontal (2920); la de siempre si entra entera."""
    return ((FOTO_VISTA_CABE if _activa(2959) else FOTO_VISTA) if _ventana_foto(it) is not None else "") + _clave_foto(it)


def _lo_visto(it):
    """Lo que el juez dijo de esa foto tal como sale en un video horizontal, o None. (2959) La que ya pasaba con el recorte de antes,
    que enseñaba menos, no se vuelve a mirar; la que no pasaba, sí: casi siempre era por lo que le cortaba."""
    vistas = _fotos_vistas()
    v = vistas.get(_clave_vista(it))
    if v is None and _activa(2959):
        v = vistas.get(FOTO_VISTA + _clave_foto(it))
        v = v if v and v[0] > FOTO_FLOJA and v[1] not in FOTO_FUERA else None
    return v


def _cara_fuera(it):
    """(mejora 2920) ¿El borde de lo que se ve le parte la cara a quien manda en la foto (la más grande que midió el análisis)? Sin
    IA. MEDIDO en 130 fotos con verdad a ojo: señala 7 de las 20 malas y 2 de las 66 buenas."""
    v = _ventana_foto(it, FOTO_CARA_ZOOM)
    if v is None:
        return False
    try:
        import derivados_fotos as df
        cajas = df._cajas(it, df._leer_cache().get(df._clave(it)))[0]
        if not cajas:
            return False
        x, y, w, h = max(cajas, key=lambda c: c[3])[:4]
        y, h = y - 0.25 * h, 1.25 * h                # con la frente: la caja de la cara empieza en las cejas
        dentro = max(0.0, min(x + w, v[2]) - max(x, v[0])) * max(0.0, min(y + h, v[3]) - max(y, v[1]))
        return w * h > 0 and 1.0 - dentro / (w * h) >= FOTO_CARA_FUERA
    except Exception:
        return False


def foto_mala(it, en_video=False):
    """(mejora 2888) Por qué el juez no quiere esa foto, o None (también si no la ha mirado). en_video (2920): tal como se ve en
    un video horizontal; si aún no la miró así, vale lo que dijo de la foto entera. Sin en_video, solo lo de la foto entera: es lo
    que deja fuera del reparto desde el principio, y MEDIDO en seis planes de 30 min: contando ahí lo visto recortado quedaban menos
    fotos de relleno, el plan repetía video y su nota bajaba 2 puntos (de 95,3 a 93,2)."""
    if not _activa(2888):
        return None
    vistas = _fotos_vistas()
    v = vistas.get(_clave_foto(it))
    if en_video and _activa(2920):
        if _cara_fuera(it):
            return "cortada o de espaldas"
        v = _lo_visto(it) or v
    if not v:
        return None
    import vision_ia
    return v[1] if v[0] <= vision_ia.JUEZ_NOTA_MALA or v[1] in FOTO_FUERA else None


def _guardar_fotos():
    if not _FOTOS["nueva"]:
        return
    try:
        import json
        import rutas
        import vision_ia
        todo = _leer_fotos()                     # lo que otro proceso haya guardado mientras tanto
        todo.update(_FOTOS["d"] or {})
        ruta = os.path.join(rutas.ANALISIS, FOTOS_MEM)
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"version": vision_ia.JUEZ_VERSION, "fotos": todo}, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
        _FOTOS.update(d=todo, nueva=False)
    except Exception:
        pass


def sabe():
    """Cuánto recuerda el juez, de videos y de fotos: si no crece, el plan no puede cambiar (motor._juez_adelantado)."""
    return len(_memoria()) + len(_fotos_vistas())


def _leer_memoria():
    try:
        import json
        import rutas
        import vision_ia
        with open(os.path.join(rutas.ANALISIS, MEMORIA), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("version") == vision_ia.JUEZ_VERSION and d.get("lado") == vision_ia.JUEZ_LADO:
            vieja = _activa(2810)
            return {_clave_sin_nombre(k): v for k, v in (d.get("cuadros") or {}).items()
                    if not (vieja and len(v) > 2 and str(v[2]).startswith(YA_VISTO) and YA_VISTO_VALE not in v[4:])}
    except Exception:
        pass
    return {}


def _clave_sin_nombre(k):
    """(22-dic) Las claves de antes llevaban el NOMBRE del archivo, y el programa lo cambia al armar (le pone lo que se
    ve mal de la toma): lo mirado se perdía con el renombre. Ahora la toma es su peso en bytes («#peso»)."""
    p = k.split("|")
    pre = []
    if p and (p[0] == "mov" or p[0].startswith("vl")):
        pre, p = [p[0]], p[1:]
    if len(p) >= 3 and p[0][:1] not in ("#", "@") and p[1].isdigit() and p[1] != "0":
        p = ["#" + p[1]] + p[2:]
    return "|".join(pre + p)


PESO_CAMBIA = 4096      # bytes que puede cambiar el peso de una toma cuando el programa le reescribe sus datos


def _mudar(peso, ident):
    """(22-dic, mejora 2530; MEDIDO en el armado real del XV 13-dic: el juez volvió a mirar 571 cuadros —8 min— que ya
    tenía mirados: la toma se guardaba con su PESO y el programa, al armar, le reescribe sus datos por dentro: 30 de 39
    archivos pesaban entre 2 y 372 bytes distinto) Lo guardado con el peso de una toma («#peso», el de ahora o uno a
    menos de PESO_CAMBIA bytes) pasa a su nombre de cámara («@nombre~duración»), que no cambia nunca."""
    mem = _memoria()
    if _MEM.get("pesos") is None:
        _MEM["pesos"] = {int(x[1:]) for k in mem for x in k.split("|")[:3] if x[:1] == "#" and x[1:].isdigit()}
    cerca = {"#%d" % p for p in _MEM["pesos"] if abs(p - peso) <= PESO_CAMBIA}
    if "#%d" % peso in cerca and _activa(2880):      # (varias de la misma cámara duran, y pesan, lo mismo) con su peso justo: solo eso
        cerca = {"#%d" % peso}
    if not cerca:
        return 0
    n = 0
    for k in [k for k in mem if "#" in k]:
        p = k.split("|")
        j = next((j for j in (0, 1, 2) if j < len(p) and p[j] in cerca), None)     # («mov|pie|toma|…», 2608)
        if j is None:
            continue
        p[j] = ident
        mem.setdefault("|".join(p), mem[k])
        del mem[k]
        _MEM.setdefault("mudadas", set()).add(k)
        n += 1
    _MEM["pesos"] -= {int(x[1:]) for x in cerca}
    if n:
        _MEM["nueva"] = True
    return n


# (23-dic, mejora 2880; COMPROBADO con la memoria de la persona: la C0002 de 10 s de la boda 19 —el cambio de anillos— llevaba lo que
# el juez vio en la C0002 de 10 s de la boda 62, «una mujer preparando un vestido», y quedaba fuera por «preparativos a otra hora»)
# «@nombre~duración» no basta: esa cámara vuelve a C0001 en cada tarjeta y corta cada medio segundo (MEDIDO: 39 de 39 tomas); de una
# boda a otra coinciden 1 o 2. Lo recordado es de la toma que lo tuvo primero; la de otro día lleva además la hora de su cámara
DUENOS = "juez_de_quien.json"
OTRO_DIA_S = 36 * 3600.0           # menos es la misma toma con la hora corregida (la zona horaria, la del nombre del archivo)
DUENOS_EVENTOS, DUENOS_MAX = 40, 20000
YA_MIRADO = (5, 0.1)               # tomas (y parte de ellas) que el juez recuerda de un evento que ya miró; uno nuevo coincide en 1 o 2
_DUENOS = {"d": None, "nueva": False}
_IDENT = re.compile(r"(@.*~\d+)(?:~g\d+|~\d{10})*$")


def _ident(it):
    """«@c0002.mp4~100»: el nombre de cámara de la toma y su duración en décimas, o "" si no se sabe su nombre. (mejora 2880) En la
    sala de espera el programa aún no la ha renombrado: el de cámara es el suyo. Antes se apuntaba por su peso, y al armar
    _mudar le daba a una lo de todas las que pesan parecido (COMPROBADO con los pesos de la boda 62: 15 de 132 tomas perdían lo
    ya mirado y se miraban otra vez, y 5 llevaban lo de otra)."""
    nom = it.get("nombre_original")
    if not nom and _activa(2880):
        try:
            import analizar_material
            nom = analizar_material._original_util(it.get("nombre") or os.path.basename(it.get("ruta") or ""))
        except Exception:
            nom = None
    nom = str(nom or "").strip().lower().replace("|", "_")
    return "@%s~%d" % (nom, int(round(float(it.get("dur") or 0.0) * 10))) if nom else ""


def _duenos():
    """{ident: la hora de la cámara de la toma que lo tuvo primero}."""
    if _DUENOS["d"] is None:
        import json
        import rutas
        try:
            with open(os.path.join(rutas.ANALISIS, DUENOS), encoding="utf-8") as f:
                _DUENOS["d"] = dict(json.load(f)["d"])
        except Exception:
            _DUENOS["d"] = _duenos_de_antes()
            _DUENOS["nueva"] = bool(_DUENOS["d"])
    return _DUENOS["d"]


def _duenos_de_antes():
    """La primera vez: de quién es lo que el juez ya recuerda: del evento de ahora, si es uno que ya miró, y lo demás de los de antes
    que guarda la bóveda (el más nuevo manda). MEDIDO: 0,6 s con 9 eventos, una sola vez."""
    hay, d, evs = {m.group(1) for k in _memoria() for p in k.split("|")[:3] for m in [_IDENT.match(p)] if m}, {}, []
    try:
        import json
        import rutas
        with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
            suyas = {_ident(v): str(v.get("hora_camara") or v.get("hora") or "")[:19] for v in json.load(f).get("items") or []
                     if v.get("tipo") != "foto"}
        mias = {i: h for i, h in suyas.items() if i in hay and h}
        if len(mias) >= max(YA_MIRADO[0], YA_MIRADO[1] * len(suyas)):
            d.update(mias)
    except Exception:
        pass
    try:
        import boveda
        for base in boveda._bases() if hay else ():
            for ev in os.listdir(base) if os.path.isdir(base) else ():
                p = os.path.join(boveda.dentro(os.path.join(base, ev)), "analisis.json.gz")
                if os.path.isfile(p):
                    evs.append((os.path.getmtime(p), p))
        for _t, p in sorted(evs, reverse=True)[:DUENOS_EVENTOS]:
            for v in (boveda._leer_gz(p).get("cache") or {}).values():
                i = _ident(v) if isinstance(v, dict) and v.get("hora") else ""
                if i in hay:
                    d.setdefault(i, str(v["hora"])[:19])
    except Exception:
        pass
    return d


def _de_quien(ident, it):
    """(mejora 2880) El ident de esa toma: el de siempre o, si ese es de una grabada otro día, con la hora de su cámara."""
    import datetime
    h = str(it.get("hora_camara") or it.get("hora") or "")[:19]
    if not h or not _activa(2880):
        return ident
    d = _duenos()
    if ident not in d:
        d[ident], _DUENOS["nueva"] = h, True
        return ident
    try:
        lejos = abs((datetime.datetime.fromisoformat(h) - datetime.datetime.fromisoformat(d[ident])).total_seconds())
    except (TypeError, ValueError):
        return ident
    return "%s~%s" % (ident, re.sub(r"\D", "", h)[2:12]) if lejos > OTRO_DIA_S else ident


def _guardar_duenos():
    if not _DUENOS["nueva"]:
        return
    try:
        import json
        import rutas
        ruta = os.path.join(rutas.ANALISIS, DUENOS)
        try:
            with open(ruta, encoding="utf-8") as f:
                todo = dict(json.load(f)["d"])
        except Exception:
            todo = {}
        for k, v in (_DUENOS["d"] or {}).items():
            todo.setdefault(k, v)
        tmp = "%s.%d.tmp" % (ruta, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "d": dict(list(todo.items())[-DUENOS_MAX:])}, f, ensure_ascii=False)
        os.replace(tmp, ruta)
        _DUENOS.update(d=todo, nueva=False)
    except Exception:
        pass


def _guardar_memoria():
    """Lo mirado en esta pasada, al disco (sumado a lo que otro proceso haya guardado mientras tanto)."""
    _guardar_duenos()
    if not _MEM["nueva"]:
        return
    try:
        import json
        import rutas
        import vision_ia
        todo = _leer_memoria()
        for k in _MEM.get("mudadas") or ():      # (2530) lo que pasó del peso al nombre de cámara no vuelve
            todo.pop(k, None)
        todo.update(_MEM["cuadros"] or {})
        _MEM["cuadros"] = todo
        ruta = os.path.join(rutas.ANALISIS, MEMORIA)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"version": vision_ia.JUEZ_VERSION, "lado": vision_ia.JUEZ_LADO, "cuadros": todo}, f,
                      ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
        _MEM["nueva"] = False
    except Exception:
        pass
DRON_12B = ("borrosa", "barrida", "oscura", "tapada")     # al dron no se le pide gente ni que no mire hacia abajo
MOTIVO_12B = {"borrosa": "desenfocada", "barrida": "movida", "oscura": "oscura", "tapada": "al piso o sin gente",
              "piso": "al piso o sin gente", "techo": "al piso o sin gente", "espaldas": "de espaldas",
              "sin_sujeto": "al piso o sin gente"}
MOTIVO_INST = {"sin_cabeza": "gente de espaldas o sin cabeza", "piso": "al piso o sin gente", "techo": "al piso o sin gente",
               "de_cabeza": "de cabeza", "sin_cara": "sin ninguna cara", "estorbo": "algo delante"}
FRESCO_MALO = ("techo", "piso", "de_cabeza")
# (22-dic, mejora 2524) lo que la IA GRANDE dice de un cuadro fresco y vale para tirar un trozo dudoso. Ni «sin_cara»
# ni «sin_cabeza»: en el baile visto de lejos o de espaldas se equivoca (mejora 2521)
GRANDE_MALO = ("techo", "piso", "pared", "tapado", "equipo", "nada", "de_cabeza", "estorbo")
# (22-dic, mejora 2536; VISTO en el tráiler del XV 13-dic: el juez de cuadros da un 4 «floja» a la pista de baile
# entera —la 026— y así el plano con alguien cruzando delante no tenía recambio) lo que NO estorba: con la nota justo
# en la raya vale de recambio de un plano malo sin vuelta
MOTIVOS_LEVES = ("floja", "cortada o de espaldas")
PERDON_IA_S, PERDON_LADO_S, PERDON_PARTE = 1.6, 8.0, (3, 0.6)      # (mejora 2800) _Fresco._perdona
SIN_MOTORES = [False]              # (2887) planes que no se van a armar ahora: el juez, solo con lo que recuerda
EN_LARGO = [False]                 # (2800) el plan de ahora es un video largo (Planificador.poner_cara_larga)
LARGO_S = 200.0                    # y una línea ya armada, si dura más que esto (vara)


class vara(object):
    """(23-dic, mejora 2800) Juzga con la vara de ESE video y al salir deja la que había. MEDIDO en el de 30 min de la boda 62: la
    revisión de antes del render lo miraba con la del último que se planeó —una plantilla corta— y daba por malos 14 planos;
    con la suya, 5: los otros 9 son 4 sueltos que el plan ya había perdonado."""
    def __init__(self, largo):
        self.largo = bool(largo)

    def __enter__(self):
        self.antes, EN_LARGO[0] = EN_LARGO[0], self.largo

    def __exit__(self, *_a):
        EN_LARGO[0] = self.antes
JUECES = ("la vista", "la IA cuadro a cuadro", "la IA de principio a fin", "CLIP", "un cuadro fresco",
          "el movimiento entre cuadros")
# (22-dic, mejora 2524; MEDIDO en el XV 13-dic con los 97 planos de las PLANTILLA 4 y 5, mirados en cuadros: los dos
# únicos barridos —la 027 a los 36,1 s, la cámara yéndose al techo, y la 020 a los 9 s— dan el cuadro ENTERO
# corriéndose en el 100 % de sus cuadros y 25,6-27,0 de cambio de un cuadro al otro; el que más de los buenos, 64 % y
# 18,0; el baile bien grabado que la medida da por «grabada sin querer», 0-14 % y 7-12) Un BARRIDO: casi todos los
# cuadros del trozo se corren enteros y además cambian mucho. Sin motor: ffmpeg y cuentas, en el procesador.
MOV_FPS = 15                 # cuadros por segundo que se miran (chicos y en gris)
MOV_SALTO = 0.012            # del cuadro que se corre en 1/15 s (18 % del cuadro por segundo): la cámara se va
MOV_PARTE = 0.8              # con esta parte de los cuadros corriéndose…
MOV_DIF = 21.0               # …y este cambio (de 255) de un cuadro al siguiente, es un barrido
MOV_MAX_S = 8.0              # de un trozo se miran, como mucho, estos segundos
MOV_MAX = 40                 # trozos por versión, como mucho


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _cuadros_12b(it):
    """[(segundo, etiqueta)] los cuadros que la IA grande miró de principio a fin (los que
    derivados_personas.lugar_con_gente rescata —mejora 2520— ya van como «bien»); [] si no la vio la 12B."""
    det = ((it.get("ia") or {}).get("detalle") or {})
    try:
        cs = __import__("derivados_personas").lugar_con_gente(it)[0]
    except Exception:
        cs = [c for c in det.get("cuadros") or () if isinstance(c, (list, tuple)) and len(c) == 2]
    try:
        cs = sorted((float(c[0]), str(c[1])) for c in cs if len(c) >= 2)
    except (TypeError, ValueError):
        return []
    if det.get("ia") not in (None, "12B") or len(cs) < 2:
        return []
    return cs


def tramos_12b(it):
    """[(a, b, motivo)] lo que la IA grande vio malo DE PRINCIPIO A FIN: ± CUADRO_S de cada cuadro malo y, entre dos
    cuadros malos seguidos, todo lo de en medio (un cuadro malo en la punta llega hasta esa punta)."""
    cs = _cuadros_12b(it)
    if not cs:
        return []
    dron = it.get("tipo") == "dron"
    dur = float(it.get("dur") or 0.0)

    def malo(e):
        return e != "bien" and (not dron or e in DRON_12B)
    out = []
    for i, (t, e) in enumerate(cs):
        if not malo(e):
            continue
        a, b = t - CUADRO_S, t + CUADRO_S
        if i + 1 < len(cs) and malo(cs[i + 1][1]):
            b = max(b, cs[i + 1][0])
        if i == 0:
            a = 0.0
        if i == len(cs) - 1 and dur > 0:
            b = max(b, dur)
        out.append((max(0.0, a), b, MOTIVO_12B.get(e, "al piso o sin gente")))
    return out


def casillas(plan, it):
    """(vista, cuadro a cuadro, de principio a fin): por cada medio segundo de la toma, el motivo por el que ese juez lo
    da por malo o «» si le parece bien. Una vez por toma y plan."""
    cache = plan.__dict__.setdefault("_juez_casillas", {})
    r = cache.get(it["ruta"])
    if r is not None:
        return r
    plan.vista(it)
    mapa = list(plan._mapas.get(it["ruta"]) or [])
    n = max(len(mapa), int(math.ceil(float(it.get("dur") or 0.0) / PASO)))
    vista = mapa + [""] * (n - len(mapa))
    inst = [""] * n
    dron = it.get("tipo") == "dron"
    for x in ((it.get("ia") or {}).get("instantes") or []):
        try:
            if len(x) > 2 and plan.malo_ia(it, x, dron):
                m = MOTIVO_INST.get(x[3] if len(x) > 3 else "", "cuadro malo")
                for i in range(max(0, int((float(x[0]) - 0.5) / PASO)), min(n, int(math.ceil((float(x[0]) + 0.5) / PASO)))):
                    inst[i] = m
        except (TypeError, ValueError, IndexError):
            continue
    fin = [""] * n
    for a, b, m in tramos_12b(it):
        for i in range(max(0, int(a / PASO)), min(n, int(math.ceil(b / PASO)))):
            fin[i] = m
    cache[it["ruta"]] = (vista, inst, fin)
    return cache[it["ruta"]]


def desmentidos(plan, it):
    """(22-dic, mejora 2524; VISTO en la PLANTILLA 4 del XV 13-dic: la 020 a los 6,3 s, la espalda de un señor tapando
    el cuadro; la IA cuadro a cuadro dijo «sin_cabeza» a los 7,5 s y la toma vista de principio a fin lo desmintió
    —mejora 2521, que acierta en 18 de 24—) Las casillas con un cuadro que la IA dio por malo y el plan NO da por malo
    (cabeza_falsa, piso_falso): ni seguro ni duda —en el baile de noche coincide con la medida que también falla—,
    pero el juez mira ese trozo en cuadros FRESCOS (veredicto → "mirar") y no lo da por «limpio» para un recambio."""
    cache = plan.__dict__.setdefault("_juez_desmentidos", {})
    r = cache.get(it["ruta"])
    if r is not None:
        return r
    r = set()
    # build_trailers se carga a veces suelto (no está en sys.modules): la regla cruda, de donde la toma malo_ia
    crudo = (getattr(getattr(plan.malo_ia, "__func__", plan.malo_ia), "__globals__", None) or {}).get("_cuadro_malo") \
        or getattr(sys.modules.get(type(plan).__module__), "_cuadro_malo", None)
    n = len(casillas(plan, it)[0])
    dron = it.get("tipo") == "dron"
    for x in ((it.get("ia") or {}).get("instantes") or []) if crudo else ():
        try:
            if len(x) > 2 and crudo(x, dron) and not plan.malo_ia(it, x, dron):
                r.update(range(max(0, int((float(x[0]) - 0.5) / PASO)), min(n, int(math.ceil((float(x[0]) + 0.5) / PASO)))))
        except (TypeError, ValueError, IndexError):
            continue
    cache[it["ruta"]] = r
    return r


def confirmados(plan, it):
    """Los medios segundos (índices, en orden) que DOS jueces de verdad distintos dan por malos: la MEDIDA de la vista
    (enfoque, temblor, luz: lo que no le viene de la IA) y la IA grande de principio a fin. Un tramo seguido de la IA
    con CONFIRMA o más de sus medios segundos malos también para la medida va ENTERO (los ±CUADRO_S de cada cuadro
    malo no cuentan: ahí la vista repite lo que dijo la IA). Es lo que un momento en vivo tapa además de lo de
    siempre (build_trailers.Planificador._tapar_vivo): la IA sola —«espaldas», «borrosa»— no tapa una ceremonia."""
    cache = plan.__dict__.setdefault("_juez_confirmados", {})
    r = cache.get(it["ruta"])
    if r is not None:
        return r
    vista, _inst, fin = casillas(plan, it)
    n = len(vista)
    dron = it.get("tipo") == "dron"
    det = set()
    for t, e in _cuadros_12b(it):
        if e != "bien" and (not dron or e in DRON_12B):
            det.update(range(max(0, int((t - CUADRO_S) / PASO)), min(n, int(math.ceil((t + CUADRO_S) / PASO)))))
    propia = [vista[i] in MEDIDAS and i not in det for i in range(n)]
    out = set()
    i = 0
    while i < n:
        if not fin[i]:
            i += 1
            continue
        j = i
        while j < n and fin[j]:
            j += 1
        libres = [k for k in range(i, j) if k not in det]
        if libres and sum(1 for k in libres if propia[k]) >= CONFIRMA * len(libres):
            out.update(range(i, j))
        else:
            out.update(k for k in libres if propia[k])
        i = j
    cache[it["ruta"]] = sorted(out)
    return cache[it["ruta"]]


def _firme(vista, inst, fin, conf, i):
    """¿Ese medio segundo es malo SIN duda? Lo dice la IA cuadro a cuadro, la de principio a fin con algo que no es
    «borrosa» ni «espaldas», la vista con algo que no mide ella (la cabina, una punta mala, la toma mala entera) o la
    medida CONFIRMADA por la IA (confirmados)."""
    return bool((i < len(inst) and inst[i]) or (i < len(fin) and fin[i] and fin[i] not in BLANDOS)
                or (i < len(vista) and vista[i] and vista[i] not in MEDIDAS and vista[i] not in BLANDOS) or i in conf)


def segundos_malos(plan, it):
    """Los segundos (el centro de cada medio segundo) malos SIN duda (_firme): lo que la fiesta al ritmo evita además
    de los instantes de la IA (build_trailers._malos_fiesta). Lo que solo dice la medida —el baile de noche, cámara en
    mano, sale «movida» o «grabada sin querer» y está bien— no se evita."""
    vista, inst, fin = casillas(plan, it)
    conf = set(confirmados(plan, it))
    return [(i + 0.5) * PASO for i in range(len(vista)) if _firme(vista, inst, fin, conf, i)]


def _gente(it, a, l):
    """La media de «se ve gente» de CLIP (0-1) en [a, a + l]; None si no se midió o es un dron."""
    if it.get("tipo") == "dron":
        return None
    tm = it.get("ia_tomas") or {}
    try:
        paso = float(tm.get("paso") or 2.0)
        g = [float(x) for x in tm.get("gente") or ()]
    except (TypeError, ValueError):
        return None
    if not g or paso <= 0:
        return None
    i0 = min(len(g) - 1, max(0, int(a / paso)))
    i1 = max(i0 + 1, min(len(g), int(math.ceil((a + l) / paso))))
    return sum(g[i0:i1]) / float(i1 - i0)


def _comun(ms):
    return collections.Counter(ms).most_common(1)[0][0] if ms else ""


def veredicto(plan, it, a, l, tapado=None):
    """Lo que dicen los jueces del trozo [a, a + l] de la toma: {"malo": bool, "limpio": bool, "seguros": [(juez,
    motivo)], "dudas": [(juez, motivo)], "parte": 0-1 del trozo que algún juez da por malo, "firme": 0-1 del trozo
    malo SIN duda (_firme)}. Malo = un juez seguro o dos que dudan; limpio = ninguno dice nada. La MEDIDA de la vista
    sola (y «borrosa» o «espaldas» de la IA sola) solo duda. `tapado` = [(a, b)] segundos de la toma que no se ven
    (un momento en vivo con tomas de apoyo encima): no se juzgan."""
    vista, inst, fin = casillas(plan, it)
    conf = set(confirmados(plan, it))
    i0 = max(0, int(a / PASO + 1e-6))
    i1 = max(i0 + 1, int(math.ceil((a + l) / PASO - 1e-6)))
    ver = [i for i in range(i0, i1)
           if not any(x <= (i + 0.5) * PASO < y for x, y in tapado or ())]
    if not ver:
        return {"malo": False, "limpio": True, "seguros": [], "dudas": [], "parte": 0.0, "firme": 0.0, "mirar": False}
    n = float(len(ver))
    ver = [i for i in ver if i < len(vista)]
    cv = [vista[i] for i in ver if vista[i]]
    # lo que la vista dice POR SU CUENTA y no es una medida (la cabina, una punta mala, la toma mala entera)
    co = [vista[i] for i in ver if vista[i] and vista[i] not in MEDIDAS and vista[i] not in BLANDOS
          and not inst[i] and not fin[i]]
    cc = [vista[i] or fin[i] for i in ver if i in conf]           # la medida y la IA de principio a fin, las dos
    ccd = [m for m in cc if m not in BLANDOS]
    ci = [inst[i] for i in ver if inst[i]]
    cf = [fin[i] for i in ver if fin[i]]
    cfd = [m for m in cf if m not in BLANDOS]
    seguros, dudas = [], []
    # (22-dic, VISTO en cuadros: la 017 —la quinceañera hablando— a los 10,2 s, «desenfocada» para la medida y para la
    # IA en un tercio del trozo, se ve bien; la fogata del minuto 28, «desenfocada» para las dos de punta a punta, no)
    # «desenfocada» o «de espaldas», aunque lo digan las dos, solo es seguro si es MEDIO trozo; lo demás, un tercio
    confirmado = len(ccd) / n >= PARTE_DURA or len(cc) / n >= PARTE_MALA
    if confirmado:
        seguros.append(("la vista y la IA de principio a fin", _comun(ccd or cc)))
    if len(co) / n >= PARTE_DURA:
        seguros.append((JUECES[0], _comun(co)))
    elif len(cv) / n >= PARTE_DUDA and not confirmado:
        dudas.append((JUECES[0], _comun(cv)))
    if ci:
        seguros.append((JUECES[1], _comun(ci)))
    if len(cfd) / n >= PARTE_MALA:
        seguros.append((JUECES[2], _comun(cfd)))
    elif len(cf) / n >= PARTE_DUDA and not confirmado:
        mf = _comun(cf)                  # la misma «desenfocada» que ya duda la vista es UNA duda, no dos
        if not (mf in BLANDOS and any(j == JUECES[0] and m in BLANDOS for j, m in dudas)):
            dudas.append((JUECES[2], mf))
    g = _gente(it, a, l)
    if g is not None and g < GENTE_MIN:
        dudas.append((JUECES[3], "sin gente"))
    parte = sum(1 for i in ver if vista[i] or inst[i] or fin[i]) / n
    firme = sum(1 for i in ver if _firme(vista, inst, fin, conf if confirmado else (), i)) / n
    # limpio (lo que se pide a un trozo de recambio): ni la vista ni la IA dicen nada; CLIP solo no lo tumba (un
    # detalle sin gente —el pastel, la mesa— es un plano bueno)
    desm = desmentidos(plan, it)
    mirar = bool(desm) and any(i in desm and not inst[i] for i in ver)
    return {"malo": bool(seguros) or len(dudas) >= 2, "limpio": not seguros and parte <= 0.0 and not mirar,
            "seguros": seguros, "dudas": dudas, "parte": parte, "firme": firme, "mirar": mirar}


def _texto(v):
    por = v["seguros"] or v["dudas"]
    return "%s (%s)" % (por[0][1], " y ".join(j for j, _m in por)) if por else ""


def movimiento(it, a, l):
    """(parte de los cuadros del trozo [a, a + l] en que el cuadro ENTERO se corre, cambio mediano de un cuadro al
    siguiente, de 255) mirando cuadros FRESCOS de la toma, chicos y en gris (correlación de fase entre cada dos
    seguidos); None si no se pudo. Sin motor: ffmpeg y cuentas en el procesador (1-2 s por trozo)."""
    try:
        import subprocess
        import numpy as np
        import rutas
        w, h = (90, 160) if float(it.get("alto") or 0.0) > float(it.get("ancho") or 1.0) else (160, 90)
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % max(0.0, float(a)),
                            "-t", "%.2f" % max(0.3, min(float(l), MOV_MAX_S)), "-i", it["ruta"], "-an",
                            "-vf", "fps=%d,scale=%d:%d,format=gray" % (MOV_FPS, w, h), "-f", "rawvideo", "-"],
                           capture_output=True, timeout=120, creationflags=getattr(rutas, "SIN_VENTANA", 0))
        d = np.frombuffer(r.stdout or b"", dtype=np.uint8)
        k = d.size // (w * h)
        if k < 4:
            return None
        cs = d[:k * w * h].reshape(k, h, w).astype(np.float32)
        vent = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
        fs = [np.fft.rfft2((c - c.mean()) * vent) for c in cs]
        saltos, difs = [], []
        for i in range(k - 1):
            x = fs[i] * np.conj(fs[i + 1])
            x /= np.abs(x) + 1e-6
            c = np.fft.irfft2(x, s=(h, w))
            dy, dx = divmod(int(np.argmax(c)), w)
            dy = dy - h if dy > h // 2 else dy
            dx = dx - w if dx > w // 2 else dx
            saltos.append(math.hypot(dx / float(w), dy / float(h)))
            difs.append(float(np.abs(cs[i + 1] - cs[i]).mean()))
        return (sum(1 for s in saltos if s >= MOV_SALTO) / float(len(saltos)), float(np.median(difs)))
    except Exception:
        return None


# (23-dic, mejora 2648; VISTO en el XV 19-dic: la toma más bonita del evento —la cámara gira alrededor de la festejada
# con su ramo, ella sonríe a la cámara, nítida— no salía en NINGUNA plantilla: el fondo corre 6 px por cuadro y contaba
# como «la cámara barre y no se ve nada») un giro alrededor de alguien es un paneo parejo, sin temblor y nítido en el que
# una cara sonríe a la cámara (ia_tomas.emo). MEDIDO en 131 tomas de tres eventos: solo ese trozo cumple todo
GIRO_PX = (4.5, 8.5)         # px por cuadro (build_trailers.BARRIDO_MAX) de un giro; más rápido ya no se ve nada
GIRO_TEMBLOR = 0.6
GIRO_PAREJO = 0.93           # el movimiento de 2,5 s, siempre hacia el mismo lado (1 = idéntico)
GIRO_EMO = 0.6               # la sonrisa que CLIP ve en el cuadro más cercano (cada 2 s)
GIRO_NITIDO = 0.55           # de lo más nítido (el 20 %) de su propia toma
GIRO_MIN = 4                 # medios segundos seguidos
_GIROS = {}


def giro_con_ella(it):
    """{medio segundo} de la toma en que la cámara gira alrededor de alguien que le sonríe (mejora 2648)."""
    if not _activa(2648) or (it or {}).get("tipo") != "video":
        return frozenset()
    vi, t, tem = it.get("vista") or {}, it.get("ia_tomas") or {}, it.get("temblor") or []
    pan, nit, emo, paso = vi.get("pan") or [], vi.get("nit") or [], t.get("emo") or [], float(t.get("paso") or 0.0)
    clave = (it.get("ruta"), len(pan), len(emo))
    if clave in _GIROS:
        return _GIROS[clave]
    ok, out = [], set()
    n = min(len(pan), len(nit)) if emo and paso > 0 else 0
    corte = GIRO_NITIDO * sorted(nit)[int(len(nit) * 0.8)] if n else 0.0
    for i in range(n):
        w = [math.hypot(q[0], q[1]) for q in pan[max(0, i - 2):i + 3]]
        k = min(len(emo) - 1, int(i * 0.5 / paso + 0.5))
        ok.append(GIRO_PX[0] < math.hypot(pan[i][0], pan[i][1]) <= GIRO_PX[1]
                  and (tem[i] if i < len(tem) else 0.0) <= GIRO_TEMBLOR and nit[i] >= corte
                  and (emo[k] or 0.0) >= GIRO_EMO
                  and math.hypot(sum(q[0] for q in pan[max(0, i - 2):i + 3]),
                                 sum(q[1] for q in pan[max(0, i - 2):i + 3])) >= GIRO_PAREJO * sum(w))
    i = 0
    while i < n:
        j = i
        while j < n and ok[j]:
            j += 1
        if j - i >= GIRO_MIN:
            out.update(range(i, j))
        i = max(j, i + 1)
    _GIROS[clave] = frozenset(out)
    return _GIROS[clave]


# (23-dic, mejora 2653; MEDIDO en el de 45 min del XV 19-dic: las fotos con la familia en el altar, 20 min de cámara en
# trípode, daban 25 trozos de 25 s y dentro iba la gente que entra y sale pegada al lente: hombros, espaldas y sacos
# tapándola. La IA mira un cuadro cada 6 s y se le escapan) con la cámara quieta y la luz fija, quien cruza OSCURECE de
# golpe unas zonas de la rejilla de color (vista.capa) que un rato antes y después son las mismas. MEDIDO: los 48 cruces
# que marca en esa toma lo son, los 48; con luces de fiesta o cámara en mano el color cambia solo y no se mira
CRUCE_QUIETA = (0.08, 0.05, 3.0)     # lo de en medio de la toma: px que barre, temblor y lo que cambia el color (0-255)
CRUCE_CAMBIA, CRUCE_BAJA = 35, 20    # lo que cambia el color de una zona, y lo que se oscurece, cuando alguien la tapa
CRUCE_ZONAS = (2, 3)                 # zonas (de 12) tapadas: con la festejada detrás; sin ella (quien pasa es lo que se ve)
CRUCE_LADO = 20                      # medios segundos a cada lado contra los que se compara
CRUCE_JUNTA = 4                      # dos cruces a tantos medios segundos o menos son el mismo ir y venir
_CRUCES = {}


def pasan_delante(it):
    """{medio segundo} de la toma en que alguien cruza o se planta delante de una cámara quieta (mejora 2653)."""
    if not _activa(2653) or (it or {}).get("tipo") != "video":
        return frozenset()
    vi, t, tem = it.get("vista") or {}, it.get("ia_tomas") or {}, it.get("temblor") or []
    capa, pan = vi.get("capa") or [], vi.get("pan") or []
    clave = (it.get("ruta"), len(capa), len(pan))
    if clave in _CRUCES:
        return _CRUCES[clave]
    out = set()
    try:
        if len(capa) >= 2 * CRUCE_LADO and pan and tem:
            import numpy as np
            if np.median([math.hypot(q[0], q[1]) for q in pan]) <= CRUCE_QUIETA[0] and np.median(tem) <= CRUCE_QUIETA[1]:
                c = np.frombuffer(bytes.fromhex("".join(capa)), dtype=np.uint8).astype(np.float32).reshape(len(capa), -1, 3)
                # (23-dic, MEDIDO: 1 s de cada plan) los de en medio, todos juntos; las puntas, con lo que tienen al lado
                fondo, fin = np.empty_like(c), max(CRUCE_LADO, len(c) - CRUCE_LADO)
                if fin > CRUCE_LADO:
                    fondo[CRUCE_LADO:fin] = np.median(
                        np.lib.stride_tricks.sliding_window_view(c, 2 * CRUCE_LADO + 1, axis=0), axis=-1)
                for k in [*range(CRUCE_LADO), *range(fin, len(c))]:
                    fondo[k] = np.median(c[max(0, k - CRUCE_LADO):k + CRUCE_LADO + 1], axis=0)
                cambia = np.abs(c - fondo).max(axis=2)
                if np.median(cambia) <= CRUCE_QUIETA[2]:
                    tapa = ((cambia > CRUCE_CAMBIA) & (fondo.mean(axis=2) - c.mean(axis=2) > CRUCE_BAJA)).sum(axis=1)
                    ella, paso = t.get("festejada") or [], float(t.get("paso") or 0.0)
                    for k in range(len(c)):
                        if tapa[k] < CRUCE_ZONAS[0]:
                            continue
                        cerca = [x or 0.0 for x in ella[max(0, int((k * PASO - 10.0) / paso)):int((k * PASO + 10.0) / paso) + 1]] \
                            if paso > 0 else []
                        if tapa[k] >= CRUCE_ZONAS[0 if cerca and np.median(cerca) >= 0.5 else 1]:
                            out.add(k)
                    orden = sorted(out)
                    for a, b in zip(orden, orden[1:]):
                        if b - a <= CRUCE_JUNTA:
                            out.update(range(a, b))
    except Exception:
        out = set()
    _CRUCES[clave] = frozenset(out)
    return _CRUCES[clave]


# (23-dic, mejora 2654; VISTO en el de 45 min del XV 19-dic: 8 planos que el juez ya tenía por malos volvían a entrar —un
# señor de espaldas tapando su entrada, 17 s— y al final «no había con qué cambiarlos», con minutos limpios de sobra en
# otra parte del día) lo que el juez ya vio malo es malo ANTES de planear: no cuenta para el reparto del tiempo ni se elige
SABIDO_LADO_S = 1.5           # hasta dónde llega un cuadro malo a cada lado: esto o, si es menos, medio camino al bueno
SABIDO_JUNTA_S = 8.0          # dos cuadros malos seguidos así de cerca: lo de en medio, también
# (VISTO ahí mismo: quitado lo mirado de esa entrada, el plan elegía otros 17 s de la misma toma, con el mismo señor
# delante) si en SABIDO_RATO_S a cada lado casi todo lo mirado es malo, lo que no se ha mirado de ese rato tampoco se elige,
# salvo lo pegado a un cuadro bueno
SABIDO_RATO_S, SABIDO_RATO, SABIDO_BUENO_S = 45.0, (5, 0.8), 2.0
# (VISTO en los AUTOMATICO del mismo XV: el juez miró 7 veces el mismo segundo y medio del salón vacío, y por eso caían
# también las telas y las flores del techo, lo mejor de esa toma) los cuadros de así de cerca son UN solo momento mirado
SABIDO_GRUPO_S = 3.0
FAMA_LADO_S, FAMA_MIN = 20.0, 3      # las notas que cuentan para un trozo: las suyas y las de así de cerca; mínimo tantas
FAMA_BIEN, FAMA_PASO, FAMA_TOPES = 8.0, 0.1, (0.5, 1.05)       # lo que pesa cada punto de esa media por debajo de FAMA_BIEN
VIVO_MIRADOS, VIVO_MEDIA = 5, 5.0    # un rato en vivo con tantos cuadros mirados y menos de esta media, fuera
_SABE = {}


def _sabido(it, vertical=False):
    """(mejora 2654) ([segundos], [notas]) en orden: lo que el juez de cuadros recuerda de la toma TAL COMO SE VE en esa
    línea. De una toma de pie en 16:9, sus recortes (de varias alturas, la mejor nota); de una horizontal en 9:16, nada:
    cada trozo enseña su franja. No mira nada nuevo."""
    cuantos = len(_memoria())
    c = _SABE.get((bool(vertical), EN_LARGO[0]))
    if c is None or c[0] != cuantos:                 # la memoria creció (el juez miró más): de nuevo, lo de las tomas que cambiaron
        antes, c = c, (cuantos, _Fresco(None, True), {}, {})
        _SABE[(bool(vertical), EN_LARGO[0])] = c
        if antes is not None and antes[1]._indice is not None:
            c[1].pesos.update(antes[1].pesos)
            c[1]._reindexa(_memoria())
            for ruta in antes[2]:
                toma = antes[1].pesos.get(ruta)
                if toma is not None and all(_la_misma(antes[1]._indice[j].get(toma), c[1]._indice[j].get(toma)) for j in (1, 2)):
                    c[2][ruta] = antes[2][ruta]
                    if ruta in antes[3]:
                        c[3][ruta] = antes[3][ruta]
    _n, fr, hecho, _ratos = c
    ruta = it["ruta"]
    if ruta not in hecho:
        vistos = {}
        entera = fr._de_memoria(it)
        if bool(it.get("horizontal", True)) != bool(vertical):
            vistos = {t: nota for t, nota, _m in entera}
        elif not vertical:
            for eje, _c, (t, nota, _m), _q in fr._indice[2].get(fr._toma(it), ()):
                if eje == "y":
                    vistos[t] = max(vistos.get(t, 0), nota)
        ts = sorted(vistos)
        hecho[ruta] = (ts, [vistos[t] for t in ts])
    return hecho[ruta]


def _sabido_ratos(it, vertical=False):
    """(mejora 2654) Lo de _sabido por momentos distintos: los cuadros de hasta SABIDO_GRUPO_S seguidos, uno solo (su
    segundo medio y su nota de en medio)."""
    ts, notas = _sabido(it, vertical)
    # (23-dic, MEDIDO: un tercio de lo que tardaba el plan de 1 min y nueve décimos del de 45: puntaje lo pregunta por cada
    # trozo que prueba) una vez por toma: se guarda con _sabido y se tira con él, en cuanto el juez apunta un cuadro más
    hecho = _SABE[(bool(vertical), EN_LARGO[0])][3]
    r = hecho.get(it["ruta"])
    if r is None:
        grupos = []
        for t, n in zip(ts, notas):
            if grupos and t - grupos[-1][0][0] <= SABIDO_GRUPO_S:
                grupos[-1].append((t, n))
            else:
                grupos.append([(t, n)])
        r = hecho[it["ruta"]] = ([sum(t for t, _n in g) / len(g) for g in grupos],
                                 [sorted(n for _t, n in g)[(len(g) - 1) // 2] for g in grupos])
    return r


def malos_sabidos(it, vertical=False):
    """{medio segundo} de la toma que el juez de cuadros ya vio malo (mejora 2654)."""
    if not _activa(2654) or (it or {}).get("tipo") != "video" or not it.get("ruta"):
        return frozenset()
    out = set()
    try:
        import vision_ia
        mala = vision_ia.JUEZ_NOTA_MALA
        ts, notas = _sabido(it, vertical)
        for i, t in enumerate(ts):
            if notas[i] > mala:
                continue
            x0, x1 = t - SABIDO_LADO_S, t + SABIDO_LADO_S
            if i:
                u = ts[i - 1]
                x0 = max(x0, (u + t) / 2.0) if notas[i - 1] > mala else u if t - u <= SABIDO_JUNTA_S else x0
            if i + 1 < len(ts):
                u = ts[i + 1]
                x1 = min(x1, (u + t) / 2.0) if notas[i + 1] > mala else u if u - t <= SABIDO_JUNTA_S else x1
            k0 = max(0, int(x0 / PASO + 1e-6))
            out.update(range(k0, max(k0 + 1, int(math.ceil(x1 / PASO - 1e-6)))))
        tg, ng = _sabido_ratos(it, vertical)
        if len(out) and len(tg) >= SABIDO_RATO[0]:
            malas = [0]
            for n in ng:
                malas.append(malas[-1] + (n <= mala))
            for k in range(int(float(it.get("dur") or 0.0) / PASO)):
                t = (k + 0.5) * PASO
                i0, i1 = bisect.bisect_left(tg, t - SABIDO_RATO_S), bisect.bisect_right(tg, t + SABIDO_RATO_S)
                if k in out or i1 - i0 < SABIDO_RATO[0] or malas[i1] - malas[i0] < SABIDO_RATO[1] * (i1 - i0):
                    continue
                j0, j1 = bisect.bisect_left(ts, t - SABIDO_BUENO_S), bisect.bisect_right(ts, t + SABIDO_BUENO_S)
                if not any(n > mala for n in notas[j0:j1]):
                    out.add(k)
    except Exception:
        return frozenset()
    return frozenset(out)


def perdonados(it, vertical=False):
    """(mejora 2800) {medio segundo} que en un largo entra y con la vara de siempre no."""
    largo = EN_LARGO[0]
    try:
        EN_LARGO[0] = False
        siempre = malos_sabidos(it, vertical)
        EN_LARGO[0] = True
        return siempre - malos_sabidos(it, vertical)
    finally:
        EN_LARGO[0] = largo


def fama(it, a, l, vertical=False):
    """(mejora 2654) Lo que pesa el trozo por las notas que el juez ya puso ahí mismo y cerca (FAMA_LADO_S): 1 si no las
    hay o son buenas; menos, hasta la mitad, en una toma que siempre le ha parecido floja."""
    if (it or {}).get("tipo") != "video" or not it.get("ruta") or not _activa(2654):
        return 1.0
    try:
        ts, notas = _sabido_ratos(it, vertical)
        i0, i1 = bisect.bisect_left(ts, a - FAMA_LADO_S), bisect.bisect_right(ts, a + l + FAMA_LADO_S)
        if i1 - i0 < FAMA_MIN:
            return 1.0
        return min(FAMA_TOPES[1], max(FAMA_TOPES[0], 1.0 - FAMA_PASO * (FAMA_BIEN - sum(notas[i0:i1]) / float(i1 - i0))))
    except Exception:
        return 1.0


def mal_en_vivo(it, a, l, vertical=False):
    """(mejora 2654) ¿El juez ya miró ese rato y casi todo le pareció malo?"""
    if (it or {}).get("tipo") != "video" or not it.get("ruta") or not _activa(2654):
        return False
    try:
        ts, notas = _sabido_ratos(it, vertical)
        suyas = notas[bisect.bisect_left(ts, a):bisect.bisect_right(ts, a + l)]
        return len(suyas) >= VIVO_MIRADOS and sum(suyas) / float(len(suyas)) < VIVO_MEDIA
    except Exception:
        return False


def gira_con_ella(it, a, l):
    """¿Casi todo el trozo [a, a + l] es un giro alrededor de ella? (mejora 2648)"""
    g = giro_con_ella(it)
    ks = range(int(a / 0.5), max(int(a / 0.5) + 1, int(math.ceil((a + l) / 0.5))))
    return bool(g) and sum(1 for k in ks if k in g) >= 0.75 * len(ks)


def barrido(it, a, l):
    """¿El trozo es un BARRIDO (la cámara yéndose: al techo, al piso, de un lado al otro)? (movimiento)"""
    m = movimiento(it, a, l)
    return bool(m and m[0] >= MOV_PARTE and m[1] >= MOV_DIF)


def cerrar_clip():
    """(22-dic, mejora 2557; VISTO en el armado del XV 19-dic: lo abrió el encuadre 9:16 y, sin nadie que lo soltara,
    siguió con 3,9 GB de la tarjeta mientras el juez miraba) El motor de CLIP de ESTE proceso, si nadie lo está usando,
    se apaga; se vuelve a abrir solo cuando alguien le pregunte."""
    try:
        import sys
        ia = sys.modules.get("ia_tomas")             # sin importar, este proceso no lo abrió
        if ia is not None and _activa(2557) and ia._m.get("proc") is not None and not ia._usos["n"]:
            ia.apagar()
            ia._m["probado"] = 0.0                   # (si no, el siguiente que lo pida espera 2 min)
    except Exception:
        pass


class _Fresco:
    """El quinto juez, para lo dudoso: cuadros FRESCOS del trozo exacto. 1) el MOVIMIENTO entre cuadros seguidos (un
    barrido: sin motor, también en seco); 2) dos cuadros vistos por la vista ligera (CLIP + caras) y, (22-dic, mejora
    2524, la persona: «una segunda revisión antes de renderizar… con otras IA de juez») si cabe en la tarjeta, por la
    IA GRANDE (vision_ia.modelo: Gemma; se descarga antes del render, vision_ia.soltar_gpu). Se enciende con el
    primer plano dudoso y se suelta al acabar la versión; sin él, lo dudoso se queda como está."""

    def __init__(self, log=None, solo_memoria=False):
        # (22-dic, mejora 2527; MEDIDO en seco en la Horizontal 1 del XV 13-dic: 27 min, porque antes de elegir una
        # plantilla se planean las 4 duraciones del programa —armar_ref._planes_de— y el juez las repasaba todas con
        # sus motores, más la plantilla) solo_memoria: un plan que no se arma (el previo, el adelantado, la ventana)
        # no enciende ningún motor ni saca cuadros: lo medido y lo que el juez ya recuerda
        self.solo_memoria = bool(solo_memoria or SIN_MOTORES[0]) and _activa(2527)
        self.log, self.n, self.listo, self.vl = log, 0, None, None
        self.mov, self.grande, self.n_grande, self.barridos = 0, None, 0, 0
        self.n_juez, self.n_mem, self.t_juez, self.pesos = 0, 0, 0.0, {}
        self.malas, self.rechazos, self.nuevos = {}, collections.Counter(), set()
        self.fotos = {}                              # (2548) cuadros ya sacados para la vista ligera (_dudas_de_fondo)
        self.ps, self.midio = None, False            # (2600) quién es la festejada, y si se midió algún recorte
        self.pies = None                             # (2608) {toma: [(desde, largo, centro)]} de las tomas de pie
        self.tuvo_grande, self.revivida, self.perdidos = False, False, 0     # (2601)
        self.revividas, self.al_revivir, self.contestado = 0, 0, 0       # (2957) cuántas veces, y lo que llevaba contestado
        self.estan, self.pedidos = {}, 0             # (2601) {ruta: ¿está el video en su sitio?}; lo preguntado a la IA
        self.sin_mov = set()                         # (2601) los trozos que no dieron medida de movimiento
        self.notas = {}                              # (2777) {ruta: [(segundo, nota, qué se ve)]} de la IA al analizar
        self._valen = {}                             # (24-dic) vale_de_recambio y lo demás ya contestado de cada trozo (_contestado)
        self._indice, self._vistas = None, {}        # (25-dic) el índice de la memoria; las tomas ya con su recorte
        self.iguales = (None, {})                    # (25-dic) _iguales_ya
        self.fino = False                            # (2714) 1 y 3 min: ni un cuadro con la nota de la raya
        import rutas
        este = getattr(rutas, "_armado_id", None)
        if _DICHO.get("armado", 0) != este:          # otro armado en este mismo proceso: lo que faltaba, de cero
            _DICHO["armado"], _DICHO["faltan"] = este, False
            FALTAN.clear()
            SIN_MIRAR.clear()

    # (22-dic, mejora 2600; VISTO corte por corte en el XV 19-dic: 9 de los 30 planos del VERTICAL de 1 min salieron
    # malos —la festejada fuera, una espalda, la pista vacía— y el juez les tenía puesto un 8 o un 9, porque miraba la
    # toma ENTERA y el vertical enseña el 31,6 % de su ancho; y en la Horizontal 1, dos veces la quinceañera SIN CABEZA:
    # una toma de pie llenando el 16:9) Cómo se ve en ESTA línea lo que no es de su forma: "v" (9:16: la franja de
    # vertical.py), "h" (plantilla 16:9 que llena el cuadro con el centro de una toma de pie) o None (la toma entera)
    linea = None
    items, tipo = (), "xv"

    def se_ve(self, vertical, items=(), tipo="xv"):
        """(mejora 2600) Dice al juez en qué línea va lo que mira: vertical=True, 9:16; False, una plantilla 16:9 que
        llena el cuadro. items y tipo: las tomas del evento y qué es (para saber quién es la festejada)."""
        self.linea, self.items, self.tipo = "v" if vertical else "h", items or (), tipo or "xv"
        self.sabidas = {}                            # las franjas ya medidas por un armado, para cuando no se puede medir

    def _como_se_ve(self, it, a, l, medir=True):
        """(mejora 2600) La toma tal como se va a ver en esta línea: ella misma o, si se recorta, una copia con
        "_recorte" = (eje, parte que se ve, centro). medir=False: solo si ese recorte ya se sabe (se pregunta miles de
        veces). El dron va entero: un paisaje aguanta el recorte."""
        if self.linea is None or not it or it.get("tipo") != "video" or not it.get("ruta") or "_recorte" in it:
            return it
        try:
            if bool(it.get("horizontal", True)) != (self.linea == "v") or not _activa(2600):
                return it                            # ya es de la forma de la línea
            w, h = float(it.get("ancho") or 1920), float(it.get("alto") or 1080)
            parte = (9.0 / 16.0) * min(w, h) / max(1.0, max(w, h))       # lo que se ve de su lado largo
            if parte > 0.9:
                return it
            if self.linea == "h":                    # (2608) a la altura de la cara; sin saberla, el centro
                c = self._pie(it, a, l, medir)
                return dict(it, _recorte=("y", parte, 0.5 if c is None else c))
            k = (self._toma(it), round(a, 2), round(l, 2))
            if k not in _CAMS and medir:
                self._medir_franjas([(it, a, l)])
            c = _CAMS.get(k)
            if c is None and not self._con_motores():
                # (23-dic; VISTO en el XV 19-dic: el plan en seco no sabía que la franja de la 005 enseña el techo ni que
                # en la de la 008 el cura lo tapa todo, y el armado sí) sin motores no se mide, pero lo que un armado ya
                # midió para ese trozo (vertical.json) vale igual: el plan en seco es el que se arma
                if k not in self.sabidas:
                    self.sabidas[k] = _franja_guardada(it, a, l)
                c = self.sabidas[k]
            if c is None:
                return it
            v = self._vistas.get((id(it), c))        # (25-dic) la misma toma con el mismo recorte: la misma copia
            if v is None or v[0] is not it:
                v = self._vistas[(id(it), c)] = (it, dict(it, _recorte=("x", parte, c)))
            return v[1]
        except Exception:
            return it

    def _medir_franjas(self, trozos):
        """(mejora 2600) El centro de la franja 9:16 de cada trozo [(it, a, l)], medido como lo mide el armado al poner
        la línea (vertical.medir: queda en analisis/vertical.json y el armado ya no lo repite: 0,4 s de procesador)."""
        if not self._con_motores():
            return
        faltan = {}
        for it, a, l in trozos:
            k = (self._toma(it), round(a, 2), round(l, 2))
            if k not in _CAMS and self._esta(it["ruta"]):
                faltan[k] = (it, a, l)
        if not faltan:
            return
        import concurrent.futures
        import vertical
        self._quien_es()

        def uno(x):
            it, a, l = x
            fr = vertical.franja(float(it.get("ancho") or 1920), float(it.get("alto") or 1080), 1080, 1920)
            try:
                return vertical.centro_medio(vertical.camino(vertical.medir(it, a, l, self.ps, self.tipo), fr, l,
                                                             mover=False))
            except Exception:
                return 0.5                           # sin nada que mirar, el armado la deja al centro
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            for k, c in zip(faltan, ex.map(uno, faltan.values())):
                _CAMS[k] = round(float(c), 2)
        self.midio = True

    def _quien_es(self, con_ia=True):
        """Lo ya medido de las franjas (vertical.json) y las huellas de la festejada, una vez por revisión. con_ia=False:
        solo se van a mirar caras, no se enciende nada."""
        if self.ps is not None:
            return
        import vertical
        with vertical._candado:                      # lo que otro haya medido y guardado mientras tanto, y lo de aquí
            mias = dict(vertical._cache)             # (el último plano lo mide OjoLento, antes y sin guardarlo)
            vertical._cache.clear()
            vertical._leer().update(mias)
            _FRANJAS["n"] = -1                       # (el orden pudo cambiar)
        if con_ia:
            vertical.preparar(log=self.log)
        self.ps = vertical.protas(list(self.items), self.tipo)

    def _pie(self, it, a, l, medir=True):
        """(mejora 2608) El centro (de arriba abajo) de lo que se ve de ese trozo de una toma de pie en una línea
        horizontal: el que ya se midió o, con medir y motores, el de ahora. None si no se sabe."""
        if not _activa(2608):
            return 0.5
        if medir:
            self._medir_de_pie([(it, a, l)])         # si ya se sabe, nada
        return min(self._pies_sabidos(it, a, l), default=(0.0, None))[1]

    def _pies_sabidos(self, it, a, l):
        """(mejora 2608) [(cuánto se aparta, centro, con la IA grande)] de los trozos medidos de esa toma (en la memoria
        del juez, «mov|pie|toma|desde|largo») que valen para este: uno casi igual (PIE_IGUAL_S) o uno que lo contiene,
        que la cámara lenta usa la mitad del centro."""
        if self.pies is None:
            self.pies = {}
            for k, v in list(_memoria().items()):
                if k.startswith("mov|pie|"):
                    p = k.split("|")
                    self.pies.setdefault("|".join(p[2:-2]), {})[(float(p[-2]), float(p[-1]))] = (float(v[0]), len(v) < 2)
        out = []
        for (x, y), (c, ia) in (self.pies.get(self._toma(it)) or {}).items():
            d = abs(x - a) + abs(x + y - a - l)
            if d <= PIE_IGUAL_S or (x <= a + 0.1 and x + y >= a + l - 0.1 and y <= 2.5 * l + 1.0):
                out.append((d, c, ia))
        return out

    def _medir_de_pie(self, trozos):
        """(mejora 2608) Mide y recuerda la altura de lo que falte de esos trozos [(it, a, l)]: las cabezas que ve la IA
        grande (_ver_cabezas) o, sin ella, las caras (vertical.medir); esto último se repite el día que la haya."""
        if not self._con_motores() or not _activa(2608):
            return
        van = [(it, a, l) for it, a, l in trozos if l > 0 and it.get("tipo") == "video" and not it.get("horizontal", True)
               and not it.get("ladeada") and not it.get("girar") and "_recorte" not in it and self._esta(it["ruta"])]
        van = [x for x in van if not any(d <= PIE_IGUAL_S and ia for d, _c, ia in self._pies_sabidos(*x))]
        if not van:
            return
        con_ia = bool(self._abrir() and self.grande)
        if not con_ia:
            van = [x for x in van if not any(d <= PIE_IGUAL_S for d, _c, _ia in self._pies_sabidos(*x))]
        if not van:
            return
        import concurrent.futures
        import vision_ia
        cuadros = {}

        def cabezas(it, a, l):
            """{clave en la memoria: segundo} de los cuadros de ese trozo en que se buscan las cabezas."""
            return {"mov|cab|%s|%.1f" % (self._toma(it), t): t for t in _tiempos_de_pie(a, l)}
        if con_ia:
            for x in van:
                cuadros.update({k: (x[0]["ruta"], t, self.tipo) for k, t in cabezas(*x).items() if k not in _memoria()})
            with concurrent.futures.ThreadPoolExecutor(max_workers=int(getattr(vision_ia, "PARALELO", 4))) as ex:
                for k, r in zip(cuadros, ex.map(lambda z: _ver_cabezas(*z), cuadros.values())):
                    if r is not None:
                        _memoria()[k], _MEM["nueva"] = r, True

        def uno(x):
            it, a, l = x
            w, h = float(it.get("ancho") or 1920), float(it.get("alto") or 1080)
            parte = (9.0 / 16.0) * min(w, h) / max(1.0, w, h)
            vistos = [_memoria().get(k) for k in cabezas(it, a, l)]
            if all(v is not None for v in vistos):
                filas = [[_cabe(q[0] - 0.01, q[1] + 0.01, parte) for q in v if q[1] - q[0] >= PIE_CABEZA_MIN]
                         for v in vistos]
                return altura_de_pie([(f[0] if f else None, f[1:]) for f in filas], parte), True
            try:
                import vertical
                n = max(1, min(3, int(round(l / 2.0))))
                ms = [vertical.medir(it, a + l * k / n, l / n, self.ps, self.tipo, ia=False) for k in range(n)]
                return altura_de_pie(_cabezas_de_caras(ms, parte), parte, PIE_VISTA_CARAS), False
            except Exception:
                return 0.5, False
        if not all(k in _memoria() for x in van for k in cabezas(*x)):
            self._quien_es(con_ia=False)             # a alguno le faltan cabezas: ese, por las caras
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for (it, a, l), (c, ia) in zip(van, ex.map(uno, van)):
                toma, c = self._toma(it), round(c, 2)
                self.pies.setdefault(toma, {})[(round(a, 2), round(l, 2))] = (c, ia)
                _memoria()["mov|pie|%s|%.2f|%.2f" % (toma, a, l)] = [c] if ia else [c, "caras"]
                _MEM["nueva"] = True
        self.midio = True

    def guardar_medidas(self):
        """La memoria del juez y las franjas medidas, al disco: el armado las encuentra hechas."""
        _guardar_memoria()
        if self.midio:
            try:
                import vertical
                vertical.guardar()
            except Exception:
                pass

    def _con_motores(self):
        """¿Puede el juez medir y encender motores? En seco (sin tarjeta) no; con TRAILER_JUEZ_CUADROS=1, sí."""
        ver = os.environ.get("TRAILER_JUEZ_CUADROS")
        return not (self.solo_memoria or ver == "0"
                    or (os.environ.get("TRAILER_NO_ESCRIBIR_MATERIAL") == "1" and ver != "1"))

    @property
    def todo(self):
        """¿El juez de cuadros (2525) mira TODOS los planos y no solo lo dudoso? (sin tarjeta, lo que recuerda)"""
        try:
            import mejoras
            return bool(mejoras.activa(2525)) and os.environ.get("TRAILER_JUEZ_CUADROS") != "0"
        except Exception:
            return False

    def _esta(self, ruta):
        """(22-dic, mejora 2601; VISTO: la persona movió la carpeta de los videos y el juez «revisó 1.084 cuadros» sin
        haber visto ninguno: el que no salía contaba como mirado, y además creía que la IA había dejado de contestar) ¿Está
        el video en su sitio? El que no, a FALTAN: ni se le pide nada ni se enciende la IA por él."""
        if ruta not in self.estan:
            self.estan[ruta] = os.path.exists(ruta)
            (FALTAN.discard if self.estan[ruta] else FALTAN.add)(ruta)       # si lo devolvieron a su sitio, ya no falta
        return self.estan[ruta]

    def _nota_cuadro(self, it, t, justo=False):
        """(nota, motivo) del juez de cuadros para el segundo t de la toma: de su memoria o, si hay tarjeta,
        mirándolo ahora (y a la memoria). None si no se pudo. justo=True: ESE cuadro, no uno pegado (_pegado)."""
        mem = _memoria()
        k = self._clave(it, t)
        if k in mem:
            if k not in self.nuevos:
                self.n_mem += 1
            return self._perdonado(it, t, (mem[k][0], mem[k][1])) if mem[k][0] == 4 else (mem[k][0], mem[k][1])
        r = None if justo else self._pegado(it, t) or self._ya_visto(it, t, k)
        if r is not None:
            self.n_mem += 1
            return r
        if self.pedidos >= JUEZ_CUADROS_MAX or not self._con_motores():
            return None
        if not self._esta(it["ruta"]):
            SIN_MIRAR[k] = "video"
            return None
        if not self._abrir() or not self.grande:
            return None
        import time
        t0 = time.time()
        import vision_ia
        d = self._mirar(it["ruta"], t, it.get("_recorte"))
        for _vez in range(vision_ia.CORTE_FALLOS):       # (2957) la IA no contestó: ese cuadro otra vez, y si está en pausa, cuando acabe
            if d is None or d or not _activa(2957) or (vision_ia.en_pausa() > 0 and not self._revive(1)):
                break
            d = self._mirar(it["ruta"], t, it.get("_recorte"))
        self.t_juez += time.time() - t0
        return self._anota(k, d, it.get("_recorte"))

    def _pegado(self, it, t):
        """(22-dic, mejora 2549; MEDIDO en los 2.119 cuadros que el juez tiene mirados del XV 13-dic: dos cuadros de una
        toma a 0,1 s dan el mismo veredicto el 85 % de las veces y a 0,2 s también el 85 %: es el pulso del propio juez,
        no la escena; y de los cuadros que un armado vuelve a pedir porque el corte se corrió una décima, 2 de cada 3
        tienen uno así) (nota, motivo) del cuadro YA MIRADO más cercano, a JUEZ_IGUAL_S o menos (de dos iguales de
        cerca, el peor); None si no hay."""
        # (23-dic, mejora 2810) también en la espera: el armado encuentra lo mismo que ella. Y lo mirado antes de que hubiera
        # rejilla vale por el segundo de ella que tenga cerca: un evento ya visto no se vuelve a mirar
        if (EN_ESPERA[0] and not _activa(2810)) or not _activa(2549):
            return None
        hasta = self.pega_s if _activa(2810) and abs(t / JUEZ_REJILLA_S - round(t / JUEZ_REJILLA_S)) < 1e-3 else JUEZ_IGUAL_S
        mejor = None
        for x, nota, motivo in self._de_memoria(it, True):
            d = round(abs(x - t), 2)
            if d <= hasta and (mejor is None or (d, nota) < mejor[:2]):
                mejor = (d, nota, motivo)
        return (mejor[1], mejor[2]) if mejor is not None else None

    def _ya_visto(self, it, t, k):
        """(23-dic, mejora 2777; la persona: «sigue mejorando… su rendimiento de análisis y juez». MEDIDO en la boda 62, los
        1.551 cuadros que el juez miró en 23 min, en su orden: 577 —el 37 %— caían entre dos cuadros con 8 o más de la
        misma IA grande, vistos por ella al analizar con su pregunta de editor (ia.instantes_dicho, uno cada 3 s) o por el
        propio juez; de esos solo rechazó 21 y, mirados a ojo, los 21 eran buenos: la pareja cortando el pastel, la salida
        de la iglesia) Ese cuadro no se vuelve a mirar: vale la menor de las dos notas y queda en la memoria con la marca
        YA_VISTO. Solo de la toma entera (un recorte enseña otra cosa). -> (nota, «») o None si hay que mirarlo."""
        if (it or {}).get("_recorte") or it.get("tipo") != "video" or not _activa(2777):
            return None
        try:
            suyas = self._al_analizar(it)
            cerca = [m for m in suyas if abs(m[0] - t) <= YA_VISTO_S]
            cerca += [(x, 0 if m == "cortada o de espaldas" else n, "") for x, n, m in self._de_memoria(it)
                      if abs(x - t) <= YA_VISTO_S]
            antes = [m for m in cerca if m[0] <= t]
            despues = [m for m in cerca if m[0] >= t]
            if not antes or not despues:
                return None
            # el más cercano de cada lado; si dos caen en el mismo segundo, manda el peor
            a, b = min(antes, key=lambda m: (t - m[0], m[1])), min(despues, key=lambda m: (m[0] - t, m[1]))
            nota = min(a[1], b[1])
            if nota < YA_VISTO_NOTA or (b[0] - a[0] > YA_VISTO_HUECO_S and _activa(2810)):
                return None
            ve = (a if t - a[0] <= b[0] - t else b)[2] or a[2] or b[2]
            mem = _memoria()
            mem[k] = [nota, "", (YA_VISTO + ve)[:90], ""] + ([YA_VISTO_VALE] if _activa(2810) else [])
            _MEM["nueva"] = True
            ind = self._indice
            if ind is not None and ind[0] == len(mem) - 1:       # el índice crece con él: no se rehace por cada cuadro
                toma = self._toma(it)
                antes = ind[1].get(toma)
                ind[1][toma] = list(antes or ()) + [(float(t), nota, "")]        # (otra lista: la de antes la usan más)
                if antes is not None and ind[3].get(("perdona", toma)) is antes:     # lo que _perdona dejó tal cual, también al día
                    ind[3][("perdona", toma)] = ind[1][toma]
                self._indice = (len(mem),) + tuple(ind[1:])
            return nota, ""
        except Exception:
            return None

    def _al_analizar(self, it):
        """[(segundo, nota, qué se ve)] lo que la misma IA grande le puso a la toma al analizar (ia.instantes_dicho)."""
        ruta = it["ruta"]
        if ruta not in self.notas:
            ia = it.get("ia") or {}
            dicho = ia.get("instantes_dicho") or {} if ia.get("instantes_con") == "gemma-4-12b" else {}
            self.notas[ruta] = [(float(x), int(v[0]), str(v[1] or "")) for x, v in dicho.items() if v and v[0]]
        return self.notas[ruta]

    def previa(self, it, a, l):
        """(23-dic, mejora 2812) De 0 a 1, lo que se espera que el juez rechace ese trozo, sin preguntarle: por lo que ya
        miró a RIESGO_CERCA_S o menos o, si no, por la nota de la IA al analizar. 0 con la mejora apagada."""
        if not (it or {}).get("ruta") or l <= 0 or it.get("tipo") != "video" or not self.todo or not _activa(2812):
            return 0.0
        try:
            it = self._como_se_ve(it, a, l, False)
            return max([self._riesgo(it, t) for t in _tiempos_juez(a, l)])
        except Exception:
            return 0.0

    def _riesgo(self, it, t):
        """(2812) De 0 a 1, lo que se espera que el juez rechace ese segundo de la toma (como se ve)."""
        try:
            import vision_ia
            m = min((x for x in self._de_memoria(it) if abs(x[0] - t) <= RIESGO_CERCA_S), key=lambda x: abs(x[0] - t), default=None)
            if m is not None:
                return 0.8 if m[1] <= vision_ia.JUEZ_NOTA_MALA else 0.15 if m[1] <= DUDA_NOTA else 0.03
            m = min((x for x in self._al_analizar(it) if abs(x[0] - t) <= YA_VISTO_S), key=lambda x: abs(x[0] - t), default=None)
            return PREVIA.get(m[1], PREVIA_SIN) if m is not None and not it.get("_recorte") else PREVIA_SIN
        except Exception:
            return PREVIA_SIN

    def _clave(self, it, t):
        r = it.get("_recorte")                       # (2600) «recx0.34|toma|segundo»: la franja de la toma que se ve
        return "%s%s|%.1f" % ("rec%s%.2f|" % (r[0], r[2]) if r else "", self._toma(it), t)

    def _toma(self, it):
        """La toma en la memoria del juez: su nombre de cámara y su duración (mejora 2530: ni el nombre que le pone el
        programa ni su peso aguantan un armado); sin nombre de cámara, su peso; sin peso, su nombre de ahora."""
        ruta = it["ruta"]
        if ruta in self.pesos:
            return self.pesos[ruta]
        try:
            import vertical
            peso = vertical.peso(ruta)               # (25-dic) como mucho cada 20 s: cada revisión nueva se lo preguntaba al disco
        except Exception:
            peso = 0
        ident = _ident(it) if _activa(2530) else ""
        if ident:
            ident = _de_quien(ident, it)
            if peso:
                try:
                    _mudar(peso, ident)
                except Exception:
                    pass
        elif peso:
            ident = "#%d" % peso
        else:
            ident = "%s|0" % os.path.basename(ruta).lower()
        g = int(it.get("girar") or 0)
        if g and _activa(2776):
            # (23-dic, mejora 2776) la toma grabada de cabeza o de lado sale derecha en el video: el juez también la ve así (la
            # miraba de cabeza y la suspendía); lo que dijo de ella sin enderezar no vale
            try:
                import orientacion
                orientacion.apuntar(ruta, it.get("rotacion") or g, it.get("dur"), g)
                ident += "~g%d" % g
            except Exception:
                pass
        self.pesos[ruta] = ident
        return ident

    def _mirar(self, ruta, t, rec=None):
        """El JSON del juez de cuadros para un cuadro FRESCO de la toma (None si no se pudo sacar; {} si la IA no contestó).
        No toca nada de la clase: vale desde varios hilos a la vez (mirar_juntos). Con «Cancelar», nada. rec: (2600) el
        recorte que se ve de la toma (eje, parte, centro); None, entera."""
        try:
            import base64
            import io
            import orientacion
            import rutas
            if rutas.PARAR.is_set():
                return None
            import time
            import vision_ia
            if time.time() < vision_ia._corte["hasta"]:
                return {}                            # (2601) la IA está en pausa: ni se saca el cuadro del video
            from PIL import Image
            # (2550) al tamaño que la IA grande ve de verdad (antes salía a 640 y ella lo estiraba). JUEZ_LADO no se toca:
            # es la marca de la memoria y lo ya mirado sigue valiendo
            fino = vision_ia.LADO_FINO if _activa(2550) else 0
            lado = fino or vision_ia.JUEZ_LADO
            # (2600) la toma sale más grande para que su recorte llegue a la IA con el tamaño de siempre
            img = orientacion._cuadro(ruta, t, int(round(lado / math.sqrt(rec[1]))) if rec else fino or None)
            if img is None:
                return None
            im = Image.fromarray(img)
            if rec:
                eje, parte, centro = rec
                n = im.size[0 if eje == "x" else 1]
                x0 = int(round(max(0.0, min(1.0 - parte, centro - parte / 2.0)) * n))
                x1 = min(n, x0 + int(round(parte * n)))
                im = im.crop((x0, 0, x1, im.size[1]) if eje == "x" else (0, x0, im.size[0], x1))
            im.thumbnail((lado, lado))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=88)
            d = vision_ia.juez_cuadro(self.grande, base64.b64encode(b.getvalue()).decode(), crudo=True)
            if d and DICE[0] is not None:
                d["_jpg"] = b.getvalue()             # (2621) el cuadro que miró, para la página del armado
            return d
        except Exception:
            return None

    def _con_cabeza(self, k, rec):
        """(mejora 2608) ¿Se ve la cabeza de la persona principal en ese cuadro («recy<altura>|toma|segundo») de una toma
        de pie ya recortada? Por lo medido de la toma a un segundo o menos (_ver_cabezas); sin medir, no se sabe: False."""
        if not rec or not _activa(2608):
            return False
        toma, t = k.split("|", 1)[1].rsplit("|", 1)
        cerca = [(abs(q), _memoria().get("mov|cab|%s|%.1f" % (toma, float(t) + q / 10.0))) for q in range(-10, 11)]
        vista = min((x for x in cerca if x[1] is not None), key=lambda x: x[0], default=(0, None))[1]
        return bool(vista) and _se_ve_en(vista[0][0], vista[0][1], rec[2], rec[1])

    def _anota(self, k, d, rec=None):
        """La respuesta del juez para el cuadro k, a la memoria → (nota, motivo) o None (no se pudo mirar: no cuenta)."""
        import vision_ia
        self.pedidos += 0 if d is None else 1        # conteste o no: el tope de la versión (JUEZ_CUADROS_MAX)
        nota, motivo = vision_ia.leer_juez(d) if d else (None, "")
        if nota is None:
            SIN_MIRAR[k] = "cuadro" if d is None else "ia"
            return None
        SIN_MIRAR.pop(k, None)
        self.contestado += 1
        self.n_juez += 1
        self.n_grande += 1
        # (2600; VISTO en la PLANTILLA 4 del XV 19-dic: la toma de pie 010 llenando el 16:9 era la quinceañera SIN CABEZA y
        # el juez le ponía un 6, «festejada bailando de espaldas») de una toma de pie solo se ve un tercio de su alto: si
        # ahí sale gente y no se le ve la cara (lo dice con la 2606), se quedó fuera del cuadro. (2608) Salvo que su cabeza
        # esté dentro, medida: entonces está de perfil o de espaldas, y vale lo que diga el juez, como en cualquier toma
        if k.startswith("recy") and d.get("cara_visible") is False and d.get("sujeto") not in ("lugar", "detalle") \
                and not self._con_cabeza(k, rec):
            nota, motivo = min(nota, vision_ia.JUEZ_NOTA_MALA), "cortada o de espaldas"
        _memoria()[k] = [nota, motivo, str(d.get("que_se_ve") or "")[:90], str(d.get("sujeto") or "")[:12]]
        self.nuevos.add(k)
        _MEM["nueva"] = True
        return nota, motivo

    def mirar_juntos(self, cuadros, justo=False):
        """(22-dic, mejora 2527; la persona: «más optimizadas, más rápidas»; MEDIDO en la Horizontal 1 del XV 13-dic:
        256 cuadros de uno en uno, 8,5 min —2 s por cuadro— con el servidor de la IA grande atendiendo UNA pregunta
        de las 4 que puede a la vez) Los cuadros [(it, t)] que el juez aún no tiene en su memoria, mirados de
        vision_ia.PARALELO en PARALELO; quedan en la memoria, de donde los lee _nota_cuadro. Cada tanda grande se
        guarda al disco: lo mirado no se pierde si el armado se corta."""
        if not self.todo or not _activa(2527) or not self._con_motores():
            return
        mem, faltan, puestos = _memoria(), [], set()
        for it, t in cuadros:
            if not (it or {}).get("ruta"):
                continue
            k = self._clave(it, round(t, 1))
            if k not in mem and k not in puestos and (justo or (self._pegado(it, round(t, 1)) is None
                                                                and self._ya_visto(it, round(t, 1), k) is None)):
                puestos.add(k)
                if self._esta(it["ruta"]):
                    faltan.append((k, it["ruta"], round(t, 1), it.get("_recorte")))
                else:
                    SIN_MIRAR[k] = "video"
        faltan = faltan[:max(0, JUEZ_CUADROS_MAX - self.pedidos)]
        if len(faltan) < 2 or not self._abrir() or not self.grande:
            return
        try:
            import concurrent.futures
            import time
            import vision_ia
            t0 = dicho = time.time()
            # (22-dic, mejora 2548; MEDIDO: sacar un cuadro de 4K del disco son 0,65 s de procesador, y con tantos hilos
            # como preguntas a la vez la tarjeta los esperaba) el doble de hilos: siempre hay cuadros listos en la fila
            hilos = int(getattr(vision_ia, "PARALELO", 4)) * (JUEZ_EN_FILA if _activa(2548) else 1)
            res, vistos = [], 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(8, hilos))) as ex:
                for d in ex.map(lambda f: self._mirar(*f[1:]), faltan):
                    res.append(d)
                    f = faltan[len(res) - 1]
                    vistos += 1 if d else 0          # (2601) lo que no se pudo mirar no cuenta, tampoco en el total
                    de = len(faltan) - len(res) + vistos
                    if d:
                        _a_la_pagina(f[1], f[2], d, vistos, de)              # (2621)
                    if AVANCE[0] is not None:
                        if d:
                            AVANCE[0](vistos, de)
                    elif self.log and time.time() - dicho >= JUEZ_DICE_S and vistos < de:
                        dicho = time.time()          # (2557) minutos sin una línea: parecía parado
                        self.log("  el juez va por el cuadro %d de %d (%.1f s cada uno)." % (
                            vistos, de, (dicho - t0) / max(1, vistos)))
            _a_la_pagina()
            for f, d in zip(faltan, res):
                self._anota(f[0], d, f[3])
            sin = [f for f, d in zip(faltan, res) if d is not None and not d]     # None: no salió del video
            while sin and self._revive(len(sin)):    # (2601) la IA se cayó a media tanda: lo que falte, otra vez
                with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(8, hilos))) as ex:
                    res = list(ex.map(lambda f: self._mirar(*f[1:]), sin))
                for f, d in zip(sin, res):
                    self._anota(f[0], d, f[3])
                sin = [f for f, d in zip(sin, res) if d is not None and not d]
            self.t_juez += time.time() - t0
            if len(faltan) >= 8:
                _guardar_memoria()
        except Exception:
            pass
        import rutas
        if rutas.PARAR.is_set():                     # «Cancelar» (o «Empezar», si miraba en la espera): lo mirado, al disco
            _guardar_memoria()
            rutas.revisar_parada()

    def mirar_fotos(self, fotos):
        """(mejora 2888) Las fotos del plan que el juez aún no conoce, de vision_ia.PARALELO en PARALELO."""
        if not self.todo or not _activa(2888) or not self._con_motores():
            return
        try:
            import base64
            import concurrent.futures
            import rutas
            import vision_ia
            faltan = {}
            if _activa(2959):
                import foto_cabe
                foto_cabe.medir(fotos, self.log)
            for it in fotos:                         # (2920) como se va a ver, no entera
                if it.get("ruta") and _lo_visto(it) is None and not _cara_fuera(it):
                    faltan.setdefault(_clave_vista(it), it)
            faltan = list(faltan.items())[:FOTOS_MAX]
            if not faltan or not self._abrir() or not self.grande:
                return
            lado = vision_ia.LADO_FINO if _activa(2550) else vision_ia.JUEZ_LADO

            def mira(f):
                if rutas.PARAR.is_set():
                    return None
                img = _foto_como_se_ve(f[1], lado)
                d = vision_ia.juez_cuadro(self.grande, img, crudo=True) if img else None
                if d and DICE[0] is not None:
                    d["_jpg"] = base64.b64decode(img)
                return d
            de = len(faltan)
            while faltan:
                sin = []
                with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(getattr(vision_ia, "PARALELO", 4)))) as ex:
                    for n, ((k, it), d) in enumerate(zip(faltan, ex.map(mira, faltan))):
                        nota, motivo = vision_ia.leer_juez(d) if d else (None, "")
                        if nota is None:
                            sin += [(k, it)] if d is not None and not d else []      # {}: la IA no contestó
                            continue
                        self.contestado += 1
                        _fotos_vistas()[k] = [nota, motivo, str(d.get("que_se_ve") or "")[:90]] + _marcas_foto(d)
                        _FOTOS["nueva"] = True
                        _a_la_pagina(it["ruta"], 0.0, d, n + 1, de)
                        if AVANCE[0] is not None:
                            AVANCE[0](n + 1, de)
                faltan = sin if sin and _activa(2957) and self._revive(len(sin)) else []
            _a_la_pagina()
        except Exception:
            pass
        _guardar_fotos()

    def _revive(self, cuantos):
        """(22-dic, mejora 2601; VISTO en el armado del XV 19-dic: la IA grande dejó de contestar a media revisión y 7 de
        los 37 planos de la Horizontal 1 pasaron sin que NADIE los mirara —uno con una espalda tapando medio cuadro, otro
        de espaldas a oscuras— y sin una línea que lo dijera) Se espera a que acabe su pausa y se enciende otra vez. Una vez por
        versión y, con la mejora 2957, otra mientras haya contestado algo entre medias (REVIVE_VECES). True si volvió."""
        import time
        import rutas
        if not self.tuvo_grande or rutas.PARAR.is_set() or not _activa(2601):
            return False
        # (2957) otra vez en el mismo video, solo si desde la última contestó algo y lo que se espera de más cabe en el 15 %
        if self.revivida and not (_activa(2957) and self.revividas < REVIVE_VECES and self.contestado > self.al_revivir):
            return False
        try:
            import vision_ia
            espera = min(REVIVE_S, vision_ia.en_pausa())
            if self.revivida:
                import vertical
                if not vertical.puede_alargar(espera):
                    return False
            self.revivida, self.revividas, self.al_revivir = True, self.revividas + 1, self.contestado
            if self.log:
                self.log("  el juez: la IA dejó de contestar en %s; %s y los mira otra vez." % (
                    _n(cuantos, "cuadro", "cuadros"), "espero %.0f s" % espera if espera >= 1 else "la enciendo"))
            fin = time.time() + espera + (0.5 if espera else 0.0)
            while time.time() < fin and not rutas.PARAR.is_set():
                time.sleep(0.25)
            self.listo = self.grande = None
            return bool(not rutas.PARAR.is_set() and self._abrir() and self.grande)
        except Exception:
            return False

    def otra_vez(self, trozos):
        """(22-dic, mejora 2602; MEDIDO en 174 cuadros mirados dos veces: la IA grande repite la nota en 93 de cada 100 y
        en 5 cambia de «pasa» a «malo» ante el MISMO cuadro; VISTO en el de 1 min del XV 19-dic: el cierre con el pastel,
        cinco cuadros de 9 y uno de 4, salió en una pasada y en la otra se cayó y entró la pista casi vacía) De cada
        trozo [(it, segundos)] mirado seguido, el cuadro MALO suelto —los de al lado, SUELTO_BUENA o más; hasta uno de
        cada cuatro— se mira otra vez a una décima: si ahí pasa, era la IA dudando y vale esa nota; si no, es malo de
        verdad. Solo lo recién mirado: un evento ya visto no enciende nada. Devuelve cuántos eran duda."""
        if not _activa(2602) or not self._con_motores():
            return 0
        import vision_ia
        mala, mem, dudas, n = vision_ia.JUEZ_NOTA_MALA, _memoria(), [], 0
        for it, ts in trozos:
            ns = [(mem.get(self._clave(it, t)) or self._pegado(it, t) or (None,))[0] for t in ts]
            malos = [i for i, x in enumerate(ns) if x is not None and x <= mala]
            if len(ts) < 3 or len(malos) > max(1, len(ts) // 4):
                continue
            for i in malos:
                if self._clave(it, ts[i]) in self.nuevos and all((ns[j] or 0) >= SUELTO_BUENA for j in (i - 1, i + 1)
                                                                 if 0 <= j < len(ts)):
                    dudas.append((it, ts[i], round(ts[i] + (0.1 if i + 1 < len(ts) else -0.1), 1)))
        self.mirar_juntos([(it, t2) for it, _t, t2 in dudas], justo=True)
        for it, t, t2 in dudas:
            r = self._nota_cuadro(it, t2, justo=True)
            if r and r[0] > mala:
                mem[self._clave(it, t)] = list(mem[self._clave(it, t2)])
                _MEM["nueva"], self._indice, n, self._valen = True, None, n + 1, {}
        return n

    def visto(self, it, a, l):
        """(mejora 2601) ¿El juez de cuadros miró algo de este trozo (como se ve en esta línea)?"""
        it = self._como_se_ve(it, a, l, False)
        return any(a - 0.05 <= x[0] <= a + l + 0.05 for x in self._de_memoria(it, bool(it.get("_recorte"))))

    def adelantar(self, trozos, dudosos=()):
        """(mejora 2527) Antes del recorrido: los cuadros de todos los trozos [(it, a, l)] del plan, de una vez.
        dudosos: (2548) los trozos con UNA duda (hay_duda): lo que se les mide aparte, a la vez en otros hilos."""
        self._medir_gente(trozos, True)              # (3163) si a la gente que manda se le ve la cabeza; lo primero, con la tarjeta aún libre
        if self.linea == "v" and _activa(2600):      # (2600) las franjas de todos, a la vez
            try:
                self._medir_franjas([(it, a, l) for it, a, l in trozos
                                     if l > 0 and it.get("tipo") == "video" and it.get("horizontal", True)])
            except Exception:
                pass
        elif self.linea == "h" and _activa(2600):    # (2608) y, en una horizontal, la altura de las tomas de pie
            try:
                self._medir_de_pie(trozos)
            except Exception:
                pass
            self._medir_gente(trozos)                # (3163) las de pie, ya a su altura: lo que de verdad se va a ver
        trozos = [(self._como_se_ve(it, a, l), a, l) for it, a, l in trozos]
        juntar, soltar = self._dudas_de_fondo(dudosos)
        try:
            if SOLO_MIRA[0]:
                # (2813) el cuadro del que más se duda, primero: al plano que ya cae con ese no se le miran los demás
                import vision_ia
                primero = [(it, max(_tiempos_juez(a, l), key=lambda t: self._riesgo(it, t))) for it, a, l in trozos if l > 0]
                self.mirar_juntos(primero)
                mem = _memoria()
                pasan = {(id(it), t) for it, t in primero
                         if (mem.get(self._clave(it, round(t, 1))) or self._pegado(it, round(t, 1)) or (9,))[0] > vision_ia.JUEZ_NOTA_MALA}
                trozos = [x for x, (it, t) in zip([x for x in trozos if x[2] > 0], primero) if (id(it), t) in pasan]
            self.mirar_juntos([(it, t) for it, a, l in trozos if l > 0 for t in _tiempos_juez(a, l)])
            self.mirar_juntos([(it, t) for it, t in ((it, self._en_duda(it, a, l)) for it, a, l in trozos)
                               if t is not None])        # (2602) y el final de los que dejaron duda, a la vez
            juntar()
        finally:
            soltar()

    def _dudas_de_fondo(self, dudosos):
        """(22-dic, mejora 2548; MEDIDO en el XV 13-dic: a cada plano dudoso se le mide el movimiento —1,2 s de
        procesador— y se le saca un cuadro para la vista ligera —0,6 s—, de uno en uno: 30-40 s por video largo) Las dos
        cosas en otros hilos mientras la tarjeta mira los cuadros del juez: el movimiento, a la memoria, y el cuadro, a
        self.fotos, de donde los toman barrido y _vista_cuadro. (juntar, soltar): guarda lo hecho / suelta los hilos."""
        def nada():
            return None
        if self.solo_memoria or not _activa(2527) or not _activa(2548):
            return nada, nada
        dudosos = [x for x in dudosos if (x[0] or {}).get("ruta") and self._esta(x[0]["ruta"])]
        if not dudosos or not self._abrir():
            return nada, nada
        try:
            import concurrent.futures
            import orientacion
            mem, mov, fotos = _memoria(), {}, []
            for it, a, l in dudosos:
                k = self._clave_mov(it, a, l)
                if k not in mem and k not in mov and k not in self.sin_mov and self.mov + len(mov) < MOV_MAX:
                    mov[k] = (it, a, l)
                x = (it["ruta"], round(a + l * 0.35, 1))
                if self.vl is not None and self._clave_vista(it, x[1]) not in mem and x not in fotos \
                        and self.n + len(fotos) < FRESCOS_MAX:
                    fotos.append(x)
            if len(mov) + len(fotos) < 2:
                return nada, nada
            ex = concurrent.futures.ThreadPoolExecutor(max_workers=4)
            de_mov = {k: ex.submit(movimiento, *x) for k, x in mov.items()}
            de_foto = {x: ex.submit(orientacion._cuadro, *x) for x in fotos}
        except Exception:
            return nada, nada

        def juntar():
            for k, f in de_mov.items():
                m = f.result()
                self.mov += 1
                if m:
                    _memoria()[k] = list(m)
                    _MEM["nueva"] = True
                else:                                # sin medida no se guarda nada: otra vez, en otro video
                    self.sin_mov.add(k)
            for x, f in de_foto.items():
                self.fotos[x] = f.result()

        def soltar():
            ex.shutdown(wait=False, cancel_futures=True)
        return juntar, soltar

    def juez(self, it, a, l, candidato=False):
        """El motivo si el juez de cuadros da por malo el trozo; «» si pasa. (22-dic, mejora 2537; VISTO en el de 30
        min del XV 13-dic: el plano 016@109,5-135 s pasaba en seco con 40 cuadros de 3 —«algo delante»— en la memoria
        del juez, porque ninguno caía en los 5 segundos de muestra) Además de los segundos de muestra (_juez_muestra)
        vale TODO lo que el juez ya miró de esa toma: un cuadro claramente malo de su memoria dentro del trozo (mancha)
        lo da por malo, sea un plano del plan o un recambio. No mira nada nuevo."""
        crudo, it = it, self._como_se_ve(it, a, l)
        m = self._franja_sin_nadie(crudo, a, l) or self._cabeza_fuera(crudo, it, a, l)
        if m:                                        # (2806 y 2857) sin gastar una mirada del juez
            return m
        m = self._juez_muestra(it, a, l, candidato) or self._no_cuadra(crudo)
        if not m and self.suave:
            m = self.flojo(it, a, l)
            if m and candidato:
                self.rechazos[(it or {}).get("ruta")] += 1
        if not m and candidato:                      # (3163) un recambio que gustó: ¿se les ve la cabeza?
            self._medir_gente([(crudo, a, l)])
            m = self._sin_cabeza(crudo, it, a, l)
            if m:
                self.rechazos[(it or {}).get("ruta")] += 1
        if m or not self.estricto or not _activa(2537):
            return m
        ruta = (it or {}).get("ruta")
        if not ruta or l <= 0 or not self.todo:
            return ""
        m = self.mancha(it, a, l) or self.cubierto(it, a, l)
        if m:
            self.malas.setdefault(ruta, []).append((a, a + l, m))
            if candidato:
                self.rechazos[ruta] += 1
        return m

    def _cabeza_fuera(self, crudo, it, a, l):
        """(23-dic, mejora 2857; VISTO en la Horizontal 2 de la boda 62 ya renderizada: 4 s de la novia con su ramo, primero en la orilla
        y al final solo la corona. El juez miró dos cuadros y le gustaron; la IA ya había dicho, segundo a segundo, dónde tenía la
        cabeza) El motivo si una toma de pie en una línea horizontal le enseña la cabeza entera menos de PIE_ENTERA de lo medido en
        ese trozo; «» si se ve bien o no se sabe. No mide nada: _medir_de_pie ya lo dejó en la memoria."""
        r = (it or {}).get("_recorte")
        if not r:
            return self._sin_cabeza(crudo, it, a, l)
        if self.linea != "h" or r[0] != "y" or l <= 0 or not _activa(2857):
            return self._sin_cabeza(crudo, it, a, l)
        mem, toma, ve, n = _memoria(), self._toma(crudo), 0.0, 0
        for k in range(int(math.ceil((a + 0.05) * 2)), int(math.floor((a + l - 0.05) * 2)) + 1):
            v = mem.get("mov|cab|%s|%.1f" % (toma, k / 2.0))
            if not v or not isinstance(v[0], (list, tuple)) or len(v[0]) < 4:
                continue
            h0, h1, x0, x1 = (float(q) for q in v[0][:4])
            n += 1
            if _se_ve_en(h0, h1, r[2], r[1]):        # (en la orilla de la toma sale a medias)
                ve += 0.5 if x0 <= PIE_ORILLA or x1 >= 1.0 - PIE_ORILLA else 1.0
        return "cortada o de espaldas" if n >= 2 and ve < PIE_ENTERA * n else self._sin_cabeza(crudo, it, a, l)

    def _medir_gente(self, trozos, soltar=False):
        """(27-dic, mejora 3163) Mide y recuerda, donde haga falta, si a la gente que manda se le ve la cabeza (cabezas.cuadros: «mov|gen|toma|segundo» →
        [cuánta no la enseña, lo presente que hay alguien]), solo en lo que el plan elige y en la imagen que se va a VER: la toma entera o, de una de pie en una
        línea horizontal, el trozo que enseña a su altura («mov|gen|toma|altura|segundo»; esa, después de _medir_de_pie). soltar: deja la tarjeta al acabar."""
        if not _activa(3163) or not self._con_motores():
            return
        try:
            import concurrent.futures
            import cabezas
            import orientacion
            faltan, mem = {}, _memoria()
            for it, a, l in trozos:
                if l <= 0 or not it or it.get("tipo") != "video" or not it.get("ruta") or it.get("ladeada") or it.get("girar") or not self._esta(it["ruta"]):
                    continue
                r = self._visto_de(it if "_recorte" in it else self._como_se_ve(it, a, l, False))
                if r is None or (r and soltar):      # (con soltar, antes de saber a qué altura va cada toma de pie)
                    continue
                for t in _tiempos_de_gente(a, l):
                    k = self._clave_gente(it, r, t)
                    if k not in mem:
                        faltan[k] = (it["ruta"], t, r)
            if not faltan or not cabezas.disponible(3163):
                return

            def cuadro(x):
                im = orientacion._cuadro(x[0], x[1], PIE_LADO if not x[2] else 2 * PIE_LADO)
                if im is None or not x[2]:
                    return im
                h = im.shape[0]                      # de pie: solo la franja que se ve
                return im[max(0, int((x[2][2] - x[2][1] / 2.0) * h)):min(h, int(math.ceil((x[2][2] + x[2][1] / 2.0) * h)))].copy()
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
                van = [(k, im) for k, im in zip(faltan, ex.map(cuadro, faltan.values())) if im is not None]
            for (k, _im), v in zip(van, cabezas.cuadros([im for _k, im in van], self.log)):
                if v is not None:
                    mem[k], _MEM["nueva"] = v, True
            if soltar and self.grande is None:       # la IA grande aún no está: que encuentre el sitio libre
                cabezas.soltar()
        except Exception:
            pass

    def _visto_de(self, it):
        """() si esa toma se ve entera en esta línea; su recorte («y», parte, altura) si es una de pie que llena una horizontal; None si no se mide (la franja de una
        vertical la mira vertical.quien_falta)."""
        r = (it or {}).get("_recorte")
        if r:
            return tuple(r) if r[0] == "y" and self.linea == "h" else None
        return None if self.linea is not None and bool((it or {}).get("horizontal", True)) == (self.linea == "v") else ()

    def _clave_gente(self, it, r, t):
        return "mov|gen|%s|%s%.1f" % (self._toma(it), "%.2f|" % r[2] if r else "", t)

    def _sin_cabeza(self, crudo, it, a, l):
        """(27-dic, mejora 3163; VISTO en la Horizontal 2 de la boda 62, 1:04: el papá y la novia entrando a la iglesia, del cuello para abajo, y a los 20 s la
        cámara cruzando una pared con un muchacho cortado en la orilla: así se grabó, y a la IA grande le gustaba) El motivo si en GENTE_PARTE del trozo la gente
        que manda no enseña la cabeza, o si la cámara pasa de una persona a otra por donde no hay nadie. «» si se ve bien, si nadie es grande, si lo que se
        mira es un detalle o el lugar, o si no se sabe. No mide nada: _medir_gente ya lo dejó en la memoria."""
        r = self._visto_de(it)
        if l <= 0 or not crudo or crudo.get("tipo") != "video" or not _activa(3163) or r is None:
            return ""
        mem, vs = _memoria(), []
        for t in (k / 2.0 for k in range(int(math.ceil((a + 0.05) * 2)), int(math.floor((a + l - 0.05) * 2)) + 1)):
            v = mem.get(self._clave_gente(crudo, r, t))
            if v and len(v) == 2:
                vs.append((t, float(v[0]), float(v[1])))
        if len(vs) < 2:
            return ""
        import textos_movimiento
        if not textos_movimiento._hay_gente(crudo):  # (las joyas, el ramo: una mano que pasa no es gente a la que le falte la cabeza)
            return ""
        if sum(1 for _t, f, _p in vs if f >= GENTE_FUERA) >= GENTE_PARTE * len(vs):
            suyos = self._sujetos(it, a, l)
            cosa = sum(1 for s in suyos if s in ("detalle", "lugar"))
            return "" if suyos and 2 * cosa > len(suyos) else "sin cabeza"
        vacios = [k for k, (_t, _f, p) in enumerate(vs) if p < GENTE_NADIE]
        # alguien grande al principio o al final, y en medio nadie: la cámara iba de uno a otro
        return "sin nadie" if len(vs) >= 3 and len(vacios) >= GENTE_VACIO * len(vs) and any(0 < k < len(vs) - 1 for k in vacios) and (vs[0][1] >= 0 or vs[-1][1] >= 0) else ""

    def _sujetos(self, it, a, l):
        """[«festejada», «detalle», «lugar»…] lo que el juez de cuadros dijo que se mira en cada cuadro que ya vio de ese trozo."""
        vs = [_memoria().get(self._clave(it, k / 10.0)) for k in range(int((a - 0.6) * 10), int((a + l + 0.6) * 10) + 1)]
        return [str(v[3]) for v in vs if v and len(v) > 3 and v[3]]

    def vale_de_recambio(self, plan, w, x, l):
        """¿Se puede proponer ese trozo como recambio, con lo que YA se sabe de él? No mira nada nuevo. (24-dic, MEDIDO: un plan
        vertical preguntaba 160.000 veces, seis o más por los mismos trozos: cada recambio que el juez rechaza vuelve a recorrer
        todas las tomas) Se recuerda mientras no crezca lo que se sabe: la memoria del juez, las franjas medidas o la vara."""
        ya, k = self._contestado(plan, w), (round(x, 4), round(l, 4))
        r = ya.get(k)
        if r is None:
            # (2537) lo que el juez de cuadros ya tiene por malo en su memoria ni se propone: antes se proponía el limpio más
            # cercano, el juez lo rechazaba y esa toma ya no se volvía a probar para este plano. (2806, 2808) ni donde ya se
            # sabe que no salen, o lo que no es de su hora
            r = ya[k] = bool(
                veredicto(plan, w, x, l)["limpio"]
                and not (_activa(2537) and (self.mancha(w, x, l) or self.cubierto(w, x, l)))
                and not (self._franja_sin_nadie(w, x, l) or self._no_cuadra(w) or self._sin_cabeza(w, w, x, l)))
        return r

    def _franja_sin_nadie(self, it, a, l):
        """(23-dic, mejora 2806) El motivo si la franja 9:16 de ese trozo, ya medida, no enseña a los novios o a la festejada
        (vertical.quien_falta), en 1 y 3 min; «» si sale, si no se ha medido o si es un detalle o el lugar. No mide nada."""
        if self.linea != "v" or not self.fino or not it or it.get("tipo") != "video" or not it.get("horizontal", True) \
                or l <= 0 or not _activa(2806):
            return ""
        try:
            import vertical
            m = vertical.sabida(it, a, l)
            if m is None:
                return ""
            fr = vertical.franja(float(it.get("ancho") or 1920), float(it.get("alto") or 1080), 1080, 1920)
            r = self._como_se_ve(it, a, l, False).get("_recorte")
            c = r[2] if r else vertical.centro_medio(vertical.camino(m, fr, l, mover=False))
            que = vertical.quien_falta(it, a, l, m, fr, c)
            if que == "no salen":
                self._de_memoria(dict(it, _recorte=r or ("x", fr, c)), True)
                q = [x for t, x in self._indice[3][(self._toma(it), "x", r[2] if r else c)][2] if a - 0.05 <= t <= a + l + 0.05]
                if q and 2 * sum(1 for x in q if x in ("detalle", "lugar")) >= len(q):
                    return ""
            if not que:
                return ""
            return "la cara asoma por abajo" if que == "abajo" else \
                "no salen los novios" if self.tipo == "boda" else "no sale quien importa"
        except Exception:
            return ""

    def a_ciegas(self, it, a, l):
        """(mejora 2806) ¿Un trozo que nadie ha medido donde CLIP no la ve? Al ordenar el día, tras el juez, no se cambia por él."""
        if self.linea != "v" or not self.fino or it.get("tipo") != "video" or not it.get("horizontal", True) or not _activa(2806):
            return False
        import vertical
        ve = vertical.ella_clip(it, a, l)
        return ve is not None and ve < vertical.NADIE_CLIP and vertical.sabida(it, a, l) is None

    def _no_cuadra(self, it):
        """(23-dic, mejora 2808) El motivo si lo que el juez dijo que se ve en esa toma son preparativos y su hora es la de la
        ceremonia o la fiesta (dice_preparativos), en 1 y 3 min."""
        return "preparativos a otra hora" if self.fino and _activa(2808) and dice_preparativos(it, self._toma(it)) else ""

    pega_s = JUEZ_PEGADO_S
    suave = False           # (2603) True: además de lo malo, lo flojo (para quien solo cambia si hay algo mejor)

    def _suyos(self, it, a, l):
        """[(nota, motivo, segundo)] lo que la memoria del juez de cuadros sabe del trozo, tal como se ve en esta línea."""
        it = self._como_se_ve(it, a, l, False)
        return [(n, str(m or ""), t) for t, n, m in self._de_memoria(it, bool(it.get("_recorte")))
                if a - 0.05 <= t <= a + l + 0.05]

    def media(self, it, a, l):
        """(mejora 2603) La nota media que el juez de cuadros le puso al trozo; None si no miró nada de él. Una espalda sin
        cara cuenta como mucho FLOJO_NOTA (MEDIDO en 120 planos entregados: el juez le pone un 8 al vestido bonito visto
        por detrás; de 10 planos de espaldas en sus dos cuadros con 7 o más de media, solo 3 eran buenos, y contra un 8
        no había recambio que ganara)."""
        ns = [min(n, FLOJO_NOTA) if m == "cortada o de espaldas" else n for n, m, _t in self._suyos(it, a, l)]
        return sum(ns) / float(len(ns)) if ns else None

    def flojo(self, it, a, l):
        """(22-dic, mejora 2603; MEDIDO a ojo en 139 planos de 4 videos entregados y en 203 cuadros con verdad: con «4 o
        menos» el juez caza 90 de 133 cuadros malos; los que se le van son sobre todo gente DE ESPALDAS, que él mismo
        dice que está de espaldas y le pone un 6 o un 8. Y en 120 planos, mirando dos cuadros: de espaldas en LOS DOS
        señala 16 de 21 malos y 5 de 67 buenos; con uno basta, los mismos 16 y 12 buenos) El motivo si el trozo pasa
        pero es flojo: en más de la mitad de sus cuadros la gente está de espaldas y sin cara, o ninguno pasa de
        FLOJO_NOTA; «» si no. No mira nada nuevo.
        No obliga: quien lo pregunta solo lo cambia si hay algo mejor (una espalda de lejos en el vals puede valer)."""
        if not (it or {}).get("ruta") or l <= 0 or not self.todo or not _activa(2603):
            return ""
        try:
            ns = self._suyos(it, a, l)
            if not ns:
                return ""
            if 2 * sum(1 for _n1, m, _t in ns if m == "cortada o de espaldas") > len(ns):
                return "de espaldas"
            if self._sin_ella(it, a, l) and self.media(it, a, l) < FLOJO_SIN_ELLA:
                return "ella no sale"
            if max(ns)[0] <= FLOJO_NOTA:
                return collections.Counter(m or "floja" for _n1, m, _t in ns).most_common(1)[0][0]
        except Exception:
            pass
        return ""

    def _sin_ella(self, it, a, l):
        """(22-dic, mejora 2603; MEDIDO en los 30 planos del vertical de 1 min del XV 19-dic: 5 de los 9 malos eran la
        franja puesta en la mamá o en unas invitadas, con un 6 de nota) ¿Lo que enseña el recorte 9:16 es OTRA gente?
        Quién es lo principal lo dice el juez en cada respuesta; aquí, en la mitad o más de los cuadros de esa franja."""
        r = self._como_se_ve(it, a, l, False).get("_recorte")
        if not r or r[0] != "x":
            return False                             # en una toma entera, la familia y los invitados también valen
        it = self._como_se_ve(it, a, l, False)
        self._de_memoria(it, True)
        qs = [q for t, q in self._indice[3][(self._toma(it), r[0], r[2])][2] if a - 0.05 <= t <= a + l + 0.05]
        return bool(qs) and 2 * sum(1 for q in qs if q in ("familia", "invitados", "nadie")) >= len(qs)

    # (2537) solo el repaso de los videos LARGOS lo enciende: en el tráiler (armar_ref), con planos de 2-5 s y su
    # propia escalera de recambios, el juez más estricto dejaba sin recambio justo el plano peor (visto en seco)
    estricto = False
    sin_ligera = False      # (2553) True: solo la IA grande, sin encender la vista ligera (CLIP + caras)
    MEMORIA_CUBRE_S = 0.5   # (2537) cada cuadro en la raya de la memoria «cubre» este tiempo a cada lado…
    MEMORIA_PARTE = 0.4     # …y con esta parte del trozo cubierta, el trozo es malo (es lo que daría mirarlo: con el
    #                         40 % en la raya, dos de sus cinco cuadros de muestra salen flojos dos veces de cada tres)

    def cubierto(self, it, a, l):
        """(mejora 2537; VISTO en seco en el de 30 min del XV 13-dic: el recambio 015@110-136 pasaba con 42 cuadros de
        4 —«algo delante»— en la memoria, porque de sus cinco segundos de muestra solo uno estaba ya mirado) El motivo
        si los cuadros que la memoria del juez tiene EN LA RAYA o peor cubren MEMORIA_PARTE del trozo; «» si no. No
        mira nada nuevo."""
        if not (it or {}).get("ruta") or l <= 0 or not self.todo:
            return ""
        it = self._como_se_ve(it, a, l, False)
        try:
            import vision_ia
            mala = vision_ia.JUEZ_NOTA_MALA
            fl = sorted((t, str(m or "floja")) for t, nota, m in self._de_memoria(it) if a <= t <= a + l and nota <= mala)
            if len(fl) < 3:
                return ""
            cub, fin = 0.0, a
            for t, _m in fl:
                x0, x1 = max(t - self.MEMORIA_CUBRE_S, fin), min(a + l, t + self.MEMORIA_CUBRE_S)
                if x1 > x0:
                    cub += x1 - x0
                    fin = x1
            if cub >= self.MEMORIA_PARTE * l:
                return collections.Counter(m for _t, m in fl).most_common(1)[0][0]
        except Exception:
            return ""
        return ""

    def _en_duda(self, it, a, l):
        """(22-dic, mejora 2602; MEDIDO con cinco cuadros —15, 35, 50, 70 y 85 %— de 120 planos ya entregados: cambiar
        los dos de siempre por otros dos no gana nada; mirar ADEMÁS el final, solo si el peor de los dos es un 5 o un 6,
        caza 12 de 21 malos en vez de 10 y tira 2 buenos de 67 en vez de 1, por un cuadro más en 1 de cada 4 planos)
        El segundo que falta mirar de un plano dudoso; None si no hace falta. No mira nada: pregunta a la memoria."""
        if not 0 < l <= 7.0 or not _activa(2602):
            return None
        import vision_ia
        mem, ns = _memoria(), []
        for t in _tiempos_juez(a, l):
            r = mem.get(self._clave(it, round(t, 1))) or self._pegado(it, round(t, 1))
            if r:
                ns.append(r[0])
        return round(a + l * DUDA_EN, 1) if ns and vision_ia.JUEZ_NOTA_MALA < min(ns) <= DUDA_NOTA else None

    def _juez_muestra(self, it, a, l, candidato=False):
        """(22-dic, mejora 2525) El motivo si el JUEZ DE CUADROS (la IA grande con su pregunta de editor:
        vision_ia.juez_cuadro) le pone JUEZ_NOTA_MALA o menos a un cuadro del trozo; «» si pasa o si no se pudo
        mirar. candidato=True: el trozo es un recambio (a la JUEZ_TOMA_MAX vez que rechaza uno de la misma toma, deja
        de probar en ella)."""
        ruta = (it or {}).get("ruta")
        if not ruta or l <= 0 or not self.todo:
            return ""
        for x0, x1, m in self.malas.get(ruta, ()):
            if min(a + l, x1) - max(a, x0) >= 0.6 * min(l, x1 - x0):
                return m                             # casi el mismo trozo que ya dio por malo: sin volver a mirar
        if candidato and self.rechazos[ruta] >= JUEZ_TOMA_MAX:
            return "floja"
        peor = None
        try:
            import vision_ia
            mala = vision_ia.JUEZ_NOTA_MALA
            vistos = []
            self.mirar_juntos([(it, t) for t in _tiempos_juez(a, l)])
            for t in _tiempos_juez(a, l):
                r = self._nota_cuadro(it, round(t, 1))
                if r is not None:
                    vistos.append((round(t, 1), r))
                    if peor is None or r[0] < peor[0]:
                        peor = r
            if peor is None:
                return ""
            if peor[0] > mala:
                t = self._en_duda(it, a, l)              # (2602) la segunda mirada: el final del plano
                r = self._nota_cuadro(it, t) if t is not None else None
                if r is None or r[0] > mala:
                    return ""
                peor, vistos = r, []
            flojos = [(t, r) for t, r in vistos if r[0] <= mala]
            if peor[0] >= mala and len(flojos) == 1:
                # (22-dic, MEDIDO en los 97 planos de las plantillas 4 y 5 del XV 13-dic: con «un cuadro de 4 = malo»
                # caían 31, entre ellos la entrada de la quinceañera —4 y 8— por alguien de pie en la orilla; mirando
                # dos cuadros VECINOS del flojo siguen cayendo los 9 malos conocidos y ella pasa con 8 y 9) un solo
                # cuadro justo en la raya se CONFIRMA con sus vecinos: malo si otro de esa zona también lo es
                t_f, paso = flojos[0][0], min(JUEZ_VECINO_S, l * 0.15)
                vecinos = [round(max(a, min(a + l, t_f + d)), 1) for d in (-paso, paso)]
                self.mirar_juntos([(it, t) for t in vecinos], justo=True)      # justo: el pegado sería él mismo
                zona = [self._nota_cuadro(it, t, justo=True) for t in vecinos]
                zona = [r for r in zona if r is not None]
                if zona and not any(r[0] <= mala for r in zona):
                    return ""
                peor = min(zona + [peor], key=lambda r: r[0])
        except Exception:
            return ""
        self.malas.setdefault(ruta, []).append((a, a + l, peor[1]))
        if candidato:
            self.rechazos[ruta] += 1
        return peor[1]

    def peor(self, it, a, l):
        """(mejora 2536) (nota, motivo) del peor cuadro del trozo para el juez de cuadros; None si no se pudo mirar."""
        if not (it or {}).get("ruta") or l <= 0 or not self.todo:
            return None
        it = self._como_se_ve(it, a, l)
        peor = None
        try:
            self.mirar_juntos([(it, t) for t in _tiempos_juez(a, l)])
            for t in _tiempos_juez(a, l):
                r = self._nota_cuadro(it, round(t, 1))
                if r is not None and (peor is None or r[0] < peor[0]):
                    peor = r
        except Exception:
            return None
        return (peor[0], peor[1]) if peor is not None else None

    def leve(self, it, a, l):
        """(mejora 2536) True si el juez de cuadros deja pasar el trozo o lo deja JUSTO en la raya por algo que no
        estorba (MOTIVOS_LEVES); False si le ve algo peor. Sin poder mirar, True."""
        p = self.peor(it, a, l)
        if p is None:
            return True
        try:
            import vision_ia
            mala = vision_ia.JUEZ_NOTA_MALA
        except Exception:
            mala = 4
        return p[0] > mala or (p[0] == mala and p[1] in MOTIVOS_LEVES)

    MANCHA_MARGEN_S = 0.3   # (2536) un cuadro malo de la memoria a menos de esto del trozo también lo mancha

    def mancha(self, it, a, l):
        """(mejora 2536; VISTO en seco en el XV 13-dic: el recambio 016@104 pasaba con un fotógrafo cruzando delante a
        los 106-108 s, que el juez ya tenía anotado con un 3, porque solo se miran DOS segundos del trozo y ninguno
        caía ahí) El motivo si la MEMORIA del juez de cuadros guarda, dentro del trozo, un cuadro claramente malo
        (nota por debajo de la raya), aunque no sea de los segundos que se miran; «» si no. No mira nada nuevo: lo ya
        visto de una toma vale para todo recambio que lo pise."""
        if not (it or {}).get("ruta") or l <= 0 or not self.todo:
            return ""
        it = self._como_se_ve(it, a, l, False)
        try:
            import vision_ia
            mala = vision_ia.JUEZ_NOTA_MALA
            for t, nota, motivo in self._de_memoria(it):
                if a - self.MANCHA_MARGEN_S <= t <= a + l + self.MANCHA_MARGEN_S \
                        and (nota < mala or (self.fino and nota <= mala and a <= t <= a + l)):
                    return str(motivo or "floja")
        except Exception:
            return ""
        return ""

    def _de_memoria(self, it, suyos=False):
        """[(segundo, nota, motivo)] todo lo que la memoria del juez de cuadros guarda de la toma (el índice se rehace
        cuando la memoria crece). (2600) De una toma recortada: lo mirado de ese recorte y, donde aún no se ha mirado,
        lo que se sabe de la toma entera (suyos=True: solo lo primero)."""
        toma = self._toma(it)                        # antes que el índice: la primera vez muda sus claves de nombre
        ind = self._del_indice(toma)
        r = it.get("_recorte")
        if not r:
            return self._perdona(it, toma, ind[1].get(toma, ()), ind[3])
        k = (toma, r[0], r[2])
        if k not in ind[3]:
            los = [(d, q) for eje, c, d, q in ind[2].get(toma, ()) if eje == r[0] and abs(c - r[2]) <= REC_IGUAL + 1e-6]
            mios = [d for d, _q in los]
            ind[3][k] = (mios, mios + [d for d in ind[1].get(toma, ())
                                       if not any(abs(d[0] - m[0]) <= REC_MANDA_S for m in mios)],
                         [(d[0], q) for d, q in los if q])
        return ind[3][k][0 if suyos else 1]

    def _reindexa(self, mem):
        """El índice de esta revisión, al día (_indice_al_dia), con lo que ya tenía calculado de las tomas que no cambiaron."""
        antes = self._indice
        por, rec = (dict(d) for d in _indice_al_dia(mem))
        memo = {}
        if antes is not None:
            for k, v in antes[3].items():
                toma = k[1] if k[0] == "perdona" else k[0]
                if _la_misma(antes[1].get(toma), por.get(toma)) and _la_misma(antes[2].get(toma), rec.get(toma)):
                    memo[k] = v
        self._indice = (len(mem), por, rec, memo)
        return self._indice

    def _del_indice(self, toma):
        """El índice con el que se contesta de esa toma: se pone al día cuando la memoria crece (o si no la conocía)."""
        mem, ind = _memoria(), self._indice
        if ind is None or ind[0] != len(mem) or toma not in ind[1]:
            ind = self._reindexa(mem)
            if toma not in ind[1]:                   # sin una sola nota: apuntado para todos, que no se vuelva a repasar por ella
                ind[1][toma] = _INDICE["por"][toma] = NADA
        return ind

    def _contestado(self, plan, w):
        """(25-dic, MEDIDO: un plan vertical prueba miles de veces los mismos trozos de las mismas tomas, y un cuadro nuevo
        de UNA tiraba lo contestado de todas) {pregunta: respuesta} de los trozos de la toma w. Vale mientras no cambie lo que hace
        falta para contestar: sus notas en la memoria del juez, sus franjas medidas o la vara."""
        import vertical
        fijo = (id(plan), EN_LARGO[0], self.fino, self.linea)
        de = (len(_memoria()), len(_CAMS), len(vertical._cache))
        v = self._valen
        if v.get("fijo") != fijo:
            v = self._valen = {"fijo": fijo, "de": None, "por": {}}
        if v["de"] != de:
            v["de"], v["al_dia"] = de, set()
        ruta = w["ruta"]
        e = v["por"].get(ruta)
        if e is not None and ruta in v["al_dia"]:
            return e[1]
        toma = self._toma(w)
        ind = self._del_indice(toma)
        sello = (ind[1].get(toma), ind[2].get(toma), _sellos("cams", _CAMS, lambda k: k[0]).get(toma),
                 _sellos("franjas", vertical._cache, lambda k: k.rsplit("|", 7)[0]).get(os.path.basename(ruta)))
        if e is None or any(not _la_misma(a, b) for a, b in zip(e[0], sello)):
            e = v["por"][ruta] = (sello, {})
        if len(_memoria()) == de[0]:
            v["al_dia"].add(ruta)
        return e[1]

    def _perdona(self, it, toma, notas, memo):
        """(23-dic, mejora 2800; MEDIDO a ojo en la boda 62: de 847 cuadros «malos» del juez con 4 justo, 724 estaban bien:
        la misma toma quieta —los abuelos echando los pétalos, la familia mirando— saca 8, 6, 4, 6, y cada 4 suelto se
        llevaba 3 s; 606 s buenos fuera mientras otras tomas salían 10 veces) El 4 justo que otros dos testigos desmienten
        pasa a 5: entra si hace falta, pero cede ante lo mejor (flojo). Hace falta que la IA grande, cuadro a cuadro, viera
        bien ese segundo y no la toma mala, y ADEMÁS que sea por algo leve (MOTIVOS_LEVES) o que casi todo lo que el
        propio juez vio alrededor (PERDON_LADO_S) pase. Un 3 no se perdona, ni una toma recortada. Solo en los largos (EN_LARGO):
        y con la pregunta de editor (instantes_dicho): la de antes decía «bien» de gente de espaldas, no es testigo (XV 13-dic);
        a los de 1 y 3 min les sobra de lo mejor (MEDIDO: la nota de Horizontal 2 del XV 13-dic bajaba de 7,5 a 7,2)."""
        if not EN_LARGO[0] or not _activa(2800) or it.get("tipo") != "video" or not notas:
            return notas
        k = ("perdona", toma)      # (fuera de los largos no se llega aquí: la memoria del juez de cada largo es la misma)
        if k not in memo:
            ia, fuera = it.get("ia") or {}, notas
            try:
                import vision_ia
                raya = vision_ia.JUEZ_NOTA_MALA
                if any(x[1] == raya for x in notas) and ia.get("instantes_con") == "gemma-4-12b" \
                        and ia.get("instantes_dicho") and not (ia.get("detalle") or {}).get("mala"):
                    vio = [(float(x[0]), x[2]) for x in ia.get("instantes") or () if len(x) >= 3]
                    fuera = []
                    for t, nota, motivo in notas:
                        if nota == raya and vio:
                            t_ia, bien = min(vio, key=lambda x: abs(x[0] - t))
                            if bien and abs(t_ia - t) <= PERDON_IA_S:
                                cerca = [n for u, n, _m in notas if u != t and abs(u - t) <= PERDON_LADO_S]
                                if motivo in MOTIVOS_LEVES or (len(cerca) >= PERDON_PARTE[0] and
                                                               sum(n > raya for n in cerca) >= PERDON_PARTE[1] * len(cerca)):
                                    nota = raya + 1
                        fuera.append((t, nota, motivo))
            except Exception:
                fuera = notas
            memo[k] = fuera
        return memo[k]

    def _perdonado(self, it, t, r):
        """(mejora 2800) (nota, motivo) de ESE cuadro como lo da _de_memoria."""
        if not EN_LARGO[0] or it.get("_recorte") or not _activa(2800):
            return r
        return next(((n, m) for u, n, m in self._de_memoria(it) if abs(u - t) < 0.05 and m == r[1] and n == r[0] + 1), r)

    def malos_en(self, it, a, l):
        """(mejora 2537) Los segundos del trozo, en orden, con un cuadro que el juez de cuadros tiene en la raya o por
        debajo (su memoria: lo que miró al juzgar el plano y lo de otros armados)."""
        if not (it or {}).get("ruta") or l <= 0:
            return []
        it = self._como_se_ve(it, a, l, False)
        try:
            import vision_ia
            mala = vision_ia.JUEZ_NOTA_MALA
            return sorted(t for t, nota, _m in self._de_memoria(it) if a - 0.05 <= t <= a + l + 0.05 and nota <= mala)
        except Exception:
            return []

    def tramo(self, it, a, l):
        """(mejora 2537) ¿El trozo está limpio MIRADO POR SÍ MISMO? Como `juez`, pero sin dar por malo lo que cae dentro
        de un trozo mayor ya rechazado (`malas`): es para quedarse con la parte limpia de un plano malo. True = todo
        cuadro suyo que el juez conoce (los de siempre, que mira ahora si hay tarjeta, y los de su memoria) pasa de la
        raya; False = alguno no; None = no conoce ninguno (sin pruebas no se parte)."""
        if not (it or {}).get("ruta") or l <= 0 or not self.todo:
            return None
        it = self._como_se_ve(it, a, l)
        try:
            import vision_ia
            mala = vision_ia.JUEZ_NOTA_MALA
            ts = [round(t, 1) for t in _tiempos_juez(a, l)]
            self.mirar_juntos([(it, t) for t in ts])
            for t in ts:
                self._nota_cuadro(it, t)             # el que faltara, de uno en uno: queda en la memoria
            notas = [nota for t, nota, _m in self._de_memoria(it) if a - 0.05 <= t <= a + l + 0.05]
        except Exception:
            return None
        if not notas:
            return None
        return min(notas) > mala

    def _clave_mov(self, it, a, l):
        return "mov|%s|%.2f|%.2f" % (self._toma(it), a, l)

    def barrido(self, it, a, l):
        if os.environ.get("TRAILER_JUEZ_CUADROS") == "0" or not (it or {}).get("ruta"):
            return False
        if gira_con_ella(it, a, l):                  # (2648) el fondo corre, ella no
            return False
        if not _activa(2527):
            if self.mov >= MOV_MAX:
                return False
            self.mov += 1
            m = movimiento(it, a, l)
        else:                                    # (2527) el movimiento medido de un trozo también se recuerda
            mem = _memoria()
            k = self._clave_mov(it, a, l)
            if k in mem:
                m = mem[k]
            else:
                if self.solo_memoria or k in self.sin_mov or self.mov >= MOV_MAX or not self._esta(it["ruta"]):
                    return False
                self.mov += 1
                m = movimiento(it, a, l)
                if m:
                    mem[k] = list(m)
                    _MEM["nueva"] = True
                else:                                # sin medida no se guarda nada: otra vez, en otro video
                    self.sin_mov.add(k)
        if m and m[0] >= MOV_PARTE and m[1] >= MOV_DIF:
            self.barridos += 1
            return True
        return False

    def _clave_vista(self, it, t):
        return "vl%d|%s" % (1 if self.todo else 0, self._clave(it, t))

    def _vista_cuadro(self, it, t):
        """El motivo («» si se ve bien) que la vista ligera —y, sin el juez de cuadros, la IA grande— le da al cuadro
        del segundo t; None si no se pudo mirar. (2527) Lo mirado se recuerda."""
        t = round(t, 1)
        recuerda = _activa(2527)
        k = self._clave_vista(it, t)
        mem = _memoria()
        if recuerda and k in mem:
            return mem[k][0]
        if self.n >= FRESCOS_MAX or not self._esta(it["ruta"]) or not self._abrir():
            return None
        if self.vl is None and (self.todo or not self.grande):
            return ""                                # nadie que lo mire: ni se saca el cuadro
        import base64
        import io
        import orientacion
        from PIL import Image
        img = self.fotos.pop((it["ruta"], t), None)
        if img is None:
            img = orientacion._cuadro(it["ruta"], t)
        if img is None:
            return None
        im = Image.fromarray(img)
        im.thumbnail((448, 448))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=85)
        b64 = base64.b64encode(b.getvalue()).decode()
        self.n += 1
        m = ""
        if self.vl is not None:
            j = self.vl.juzgar(b64, self.log)
            if j and j.get("seguro") and j.get("motivo") in FRESCO_MALO:
                m = j["motivo"]
        if not m and self.grande and not self.todo:      # con el juez de cuadros (2525), su pregunta
            import vision_ia
            self.n_grande += 1
            mg = vision_ia._ver_cuadro(self.grande, b64)[1]
            if mg in GRANDE_MALO:
                m = mg
        if recuerda and self.vl is not None:
            mem[k] = [m]
            _MEM["nueva"] = True
        return m

    def _abrir(self):
        if self.listo is None:
            self.listo = False
            if not self._con_motores():
                return False                     # en seco (sin tarjeta) no se enciende ningún motor (=1: sí, para medir)
            # (22-dic, mejora 2557; MEDIDO en los 146 cuadros dudosos que miraron los dos en el XV 13-dic: la vista ligera
            # no dio por malo NINGUNO y el juez grande, 45; y su motor ocupa 3,9 GB, con los que la grande ya no cabe
            # junto a DaVinci: 30 s por pregunta en vez de 2) con el juez de cuadros, la grande sola; la ligera, si no hay
            sola = self.todo and _activa(2557)
            if sola:
                cerrar_clip()
            else:
                self._abrir_ligera()
            try:                                 # la IA grande, solo si cabe AHORA en la tarjeta (no espera)
                import mejoras
                import vision_ia
                if mejoras.activa(2524):
                    self.grande = vision_ia.modelo(self.log) or None
                    if self.grande and self.log and not self.tuvo_grande:
                        self.log("  el juez: lo que queda en duda lo mira también la IA grande en cuadros frescos.")
            except Exception:
                self.grande = None
            if sola and not self.grande:
                self._abrir_ligera()
            self.tuvo_grande = self.tuvo_grande or bool(self.grande)
            self.listo = bool(self.vl or self.grande)
        return self.listo

    def _abrir_ligera(self):
        try:
            import vista_ligera
            import ia_tomas
            if not self.sin_ligera and vista_ligera.disponible():
                ia_tomas.usar()
                self.vl = vista_ligera
        except Exception:
            self.vl = None

    def malo(self, it, a, l):
        """El motivo si DOS cuadros del trozo lo dicen (la vista ligera: techo, piso, de cabeza; la IA grande, además:
        a una pared, tapada, a la nada); «» si no o si no se pudo mirar."""
        try:
            motivos = []
            for t in (a + l * 0.35, a + l * 0.7):
                m = self._vista_cuadro(it, t)
                if not m:
                    return ""
                motivos.append(m)
            if motivos[0] == "de_cabeza":
                return "de cabeza"
            return "algo delante" if motivos[0] in ("tapado", "estorbo", "equipo") else "al piso o sin gente"
        except Exception:
            return ""

    def cerrar(self):
        if self.vl is not None:
            try:
                import ia_tomas
                ia_tomas.soltar()
            except Exception:
                pass
        self.listo, self.vl = False, None
        self.guardar_medidas()                       # (2600) y las franjas medidas: el armado las encuentra hechas
        if self.log and (self.n_juez or self.n_mem):
            self.log("  el juez de cuadros: %d cuadros mirados%s%s." % (
                self.n_juez, " en %.0f s" % self.t_juez if self.n_juez else "",
                " y %d que ya tenía mirados" % self.n_mem if self.n_mem else ""))
        if self.log and FALTAN and self._con_motores() and not _DICHO.get("faltan"):
            _DICHO["faltan"] = True                  # (2601) una vez por armado
            self.log("  el juez: no encuentro %s de video (¿se movió la carpeta?): esas tomas quedan sin mirar." % _n(
                len(FALTAN), "archivo", "archivos"))


# ---- la toma DE PIE en una línea horizontal (22-dic, mejora 2608; la persona: «si sale gente se le ve la cara», «sin
# cabeza, fuera»; VISTO en las PLANTILLA 4 y 5 del XV 19-dic: de una toma de pie que llena el 16:9 solo se ve un tercio
# de su alto, el del centro, y la quinceañera salía SIN CABEZA; el juez la daba por mala y no había con qué cambiarla)
PIE_ENTERA, PIE_ORILLA = 0.6, 0.01      # (2857) la cabeza entera al menos en esta parte del trozo; pegada al borde de la toma, a medias
PIE_CADA_S, PIE_MIRADAS = 1.0, 5      # la IA grande busca las cabezas cada tanto de la toma, y tantas veces por trozo
PIE_LADO = 640                        # el cuadro que se le manda (su lado largo)
PIE_PELO, PIE_BARBA = 0.95, 0.55      # de la mitad de una cara a lo alto del pelo y bajo la barbilla, en altos de cara
PIE_FORMA = 1.7                       # el alto de una cabeza, con su pelo, en anchos suyos: más que esto ya es cuerpo
PIE_SITIO = 0.38                      # dónde queda la cabeza principal en lo que se ve (0, arriba; 1, abajo)
PIE_OTROS = 0.25                      # lo que pesa la cabeza de otro, tan grande como la principal
PIE_BIEN = 0.85                       # si el centro ya la enseña bien en esta parte de los cuadros, no se toca…
PIE_CASI = 0.7                        # …y bien es sin cortarle lo alto y con esta parte de la cabeza a la vista
PIE_CABEZA_MIN = 0.03                 # una cabeza más chica que esto es gente muy al fondo: no mueve la toma
PIE_CARA_MIN = 0.04                   # y sin la IA, una cara más chica que esto (y que no es la de ella) tampoco
PIE_VISTA_CARAS = 0.25                # …ni si sale en menos de esta parte de los cuadros (de perfil no se le ve la cara)
PIE_POCO = 0.02                       # por menos que esto no se mueve: no se nota y habría que mirarla otra vez
PIE_IGUAL_S = 0.6                     # lo medido vale para un trozo que empieza y acaba a esto (sumado) o menos
PROMPT_CABEZAS = ('This is a frame of a {evento} video. First say what the shot is about: "people", or "thing" if its '
                  'subject is an object or a place (a cake, a table, flowers, a dress, lights, the venue) and the people '
                  'in it are just background. Then locate the HEAD of the people who matter in the shot: first the main '
                  'person ({quien} if she is in it, also from behind, in profile or in the dark; if not, the person '
                  'closest to the camera), then the other people closest to the camera. At most 4 heads. Each box goes '
                  'from the top of the hair, crown or hat down to the chin. If nobody is in the frame, an empty list. '
                  'Output JSON: {{"about": "people" or "thing", "heads": [{{"box_2d": [y1, x1, y2, x2]}}]}} with '
                  'coordinates from 0 to 1000, the main person first.')
# a quién se busca, cuando no es una sola persona (vertical.QUIEN pide una caja para los dos, y aquí hacen falta cabezas)
PIE_QUIEN = {"boda": "the bride and the groom, each one in a box of their own",
             "bautizo": "the baby being baptized and whoever is holding the baby, each one in a box of their own"}
FORMATO_CABEZAS = {"type": "object", "properties": {
    "about": {"type": "string", "enum": ["people", "thing"]},
    "heads": {"type": "array", "maxItems": 4, "items": {"type": "object", "properties": {
        "box_2d": {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4}}, "required": ["box_2d"]}}},
    "required": ["about", "heads"]}


GENTE_CADA_S, GENTE_MIRADAS = 0.5, 4  # (3163) en cuántos cuadros de un trozo se mira si a la gente se le ve la cabeza
GENTE_FUERA, GENTE_PARTE = 0.5, 0.6   # un cuadro sin cabezas: la mitad de la gente que manda; un trozo: esta parte de sus cuadros
GENTE_NADIE, GENTE_VACIO = 0.3, 0.4   # por debajo, hacia el medio del cuadro no hay nadie; con esta parte del trozo así, la cámara iba de uno a otro


def _tiempos_de_gente(a, l):
    """Los segundos de un trozo en que se mira a la gente: los de la rejilla de su TOMA (así otro trozo que lo pise encuentra lo ya mirado), repartidos."""
    ts = tiempos_lento(a, l, GENTE_CADA_S)
    return ts if len(ts) <= GENTE_MIRADAS else [ts[int(round(i * (len(ts) - 1) / (GENTE_MIRADAS - 1.0)))] for i in range(GENTE_MIRADAS)]


def _tiempos_de_pie(a, l):
    """Los segundos de un trozo en que se buscan las cabezas: los de la rejilla de su TOMA (PIE_CADA_S), para que otro
    trozo que lo pise encuentre lo ya mirado; en uno muy corto, el del medio."""
    k0, k1 = int(math.ceil((a + 0.1) / PIE_CADA_S)), int(math.floor((a + l - 0.1) / PIE_CADA_S))
    ts = [round(k * PIE_CADA_S, 1) for k in range(k0, k1 + 1)] or [round(a + l / 2.0, 1)]
    if len(ts) > PIE_MIRADAS:
        ts = [ts[int(round(i * (len(ts) - 1) / (PIE_MIRADAS - 1.0)))] for i in range(PIE_MIRADAS)]
    return ts


def _cabezas_en(im, tipo):
    """(va de gente, [[arriba, abajo, izquierda, derecha], …]) lo que la IA grande contesta de un cuadro (imagen de PIL)."""
    import base64
    import io
    import json
    import vertical
    import vision_ia
    im.thumbnail((PIE_LADO, PIE_LADO))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    texto = PROMPT_CABEZAS.format(evento=vertical.EVENTO.get(tipo, "celebration"), quien=PIE_QUIEN.get(tipo) or
                                  vertical.QUIEN.get(tipo, "the person being celebrated"))
    d = json.loads(vision_ia._pedir("/api/chat", {
        "model": vision_ia.modelo(), "stream": False, "format": FORMATO_CABEZAS, "keep_alive": "10m",
        "options": {"temperature": 0, "num_predict": 200, "num_ctx": 4096},
        "messages": [{"role": "user", "content": texto, "images": [base64.b64encode(b.getvalue()).decode("ascii")]}]},
        timeout=120.0)["message"]["content"])
    out = []
    for h in d.get("heads") or []:
        y0, x0, y1, x1 = [max(0.0, min(1.0, float(v) / 1000.0)) for v in h["box_2d"]]
        if y1 - y0 >= 0.01 and x1 - x0 >= 0.01:
            # a veces encuadra el pelo largo o el cuerpo entero: cuanto más alargada la caja, menos de ella es cabeza
            y1 = min(y1, y0 + (PIE_FORMA * (x1 - x0) * im.size[0] / float(im.size[1])) ** 2 / (y1 - y0))
            out.append([round(y0, 3), round(y1, 3), round(x0, 3), round(x1, 3)])
    return d.get("about") != "thing", out


def _ver_cabezas(ruta, t, tipo):
    """[[arriba, abajo, izquierda, derecha], …] (de 0 a 1) las cabezas que la IA grande ve en ese cuadro de la toma, la de
    la persona principal primero; [] si no hay nadie o va de una cosa (el pastel, una mesa) con gente al fondo; None si no
    contestó o no salió el cuadro."""
    try:
        import orientacion
        import rutas
        import vision_ia
        from PIL import Image
        img = orientacion._cuadro(ruta, t, PIE_LADO) if not rutas.PARAR.is_set() and vision_ia.modelo() else None
        if img is None:
            return None
        gente, cabezas = _cabezas_en(Image.fromarray(img), tipo)
        return cabezas if gente else []
    except Exception:
        return None


def _cabe(h0, h1, parte):
    """La cabeza (arriba, abajo) que se quiere ver; la de un primer plano no cabe entera: su medio."""
    m = (h0 + h1) / 2.0
    return (h0, h1) if h1 - h0 <= 0.9 * parte else (m - 0.45 * parte, m + 0.45 * parte)


def _se_ve_en(h0, h1, c, parte):
    """¿Se ve esa cabeza (arriba, abajo) en lo que se enseña de la toma, centrado en c? Lo alto entero y, por abajo, casi
    toda (PIE_CASI)."""
    return h0 >= c - parte / 2.0 - 1e-6 and min(h1, c + parte / 2.0) - h0 >= PIE_CASI * (h1 - h0)


def _cabezas_de_caras(medidas, parte):
    """Sin la IA grande: [(la principal, [las demás])] por cuadro medido (vertical.medir), cada cabeza (arriba, abajo) de
    0 a 1 del alto de la toma. La principal es la cara de ella o, si no sale en el trozo, la más grande."""
    def cabeza(c):
        return _cabe(c[3] - PIE_PELO * c[4], c[3] + PIE_BARBA * c[4], parte)
    filas = [f for m in medidas if m for f in m.get("caras") or []]
    esta, out = any(c[5] for f in filas for c in f), []
    for f in filas:
        suya = [c for c in f if c[5]] if esta else [c for c in f if c[4] >= PIE_CARA_MIN]
        prin = max(suya, key=lambda c: c[4], default=None)
        out.append((cabeza(prin) if prin else None,
                    [cabeza(c) for c in f if c is not prin and not c[5] and c[4] >= PIE_CARA_MIN]))
    return out


def altura_de_pie(cuadros, parte, vista=0.5):
    """(mejora 2608) El centro (0-1, de arriba abajo) de lo que se ve de una toma de pie en una línea horizontal, que
    enseña `parte` de su alto: donde la cabeza principal quepa entera en todos los cuadros [(principal, [las demás])], un
    poco arriba del medio, y sin dejar a los demás sin cabeza. Si se la ve en menos de `vista` de los cuadros (el trozo
    va de otra cosa), o si el centro ya la enseña bien, 0,5: como siempre."""
    suyas = [p for p, _o in cuadros if p]
    if len(suyas) < vista * len(cuadros):
        return 0.5

    def bien(c):
        """La parte de los cuadros en que se le ve la cabeza."""
        return sum(1 for h0, h1 in suyas if _se_ve_en(h0, h1, c, parte)) / float(len(suyas))

    def nota(c):
        a, b, s = c - parte / 2.0, c + parte / 2.0, 0.0
        for prin, otras in cuadros:
            alto = (prin[1] - prin[0]) if prin else max([h1 - h0 for h0, h1 in otras], default=1.0)
            for (h0, h1), w in ([(prin, 1.0)] if prin else []) + [
                    (x, PIE_OTROS * min(1.0, (x[1] - x[0]) / alto)) for x in otras]:
                if h0 >= a and h1 <= b:
                    s += w
                elif h0 < a < h1 + 5.0 * (h1 - h0):  # se le ve el cuerpo y no la cabeza: lo peor
                    s -= 1.5 * w
                elif h0 < b < h1:                    # cortada por la barbilla
                    s -= 0.5 * w
            if prin:
                s -= 0.5 * min(1.0, abs((prin[0] + prin[1]) / 2.0 - a - PIE_SITIO * parte) / (parte / 2.0)) ** 2
        return s
    if not suyas or bien(0.5) >= PIE_BIEN:
        return 0.5
    borde = int(math.ceil(50.0 * parte))
    mejor = max((k / 100.0 for k in range(borde, 101 - borde)), key=nota)
    return mejor if bien(mejor) > bien(0.5) and abs(mejor - 0.5) >= PIE_POCO else 0.5


def de_pie(trozos, items=(), tipo="xv", log=None, sin_saber=0.5):
    """(mejora 2608) Para el armado de una línea HORIZONTAL que se llena con tomas de pie: el centro de lo que se ve de
    cada trozo [(it, a, l)], el mismo que miró el juez (su memoria; si no lo tiene, se mide). sin_saber donde no se sabe."""
    f = _Fresco(log)
    f.sin_ligera = True                              # aquí no se juzga nada: la vista ligera no hace falta
    f.se_ve(False, items, tipo)
    try:
        f._medir_de_pie([(it, a, l) for it, a, l in trozos if f._pie(it, a, l, False) is None])
        return [f._pie(it, a, l, False) or sin_saber for it, a, l in trozos]
    finally:
        f.cerrar()


# ---- la cámara lenta y el final, revisados solo donde van (22-dic, mejora 2553)
LENTO_CADA_S = 0.5            # lo que va en cámara lenta se mira cada medio segundo de la toma…
LENTO_RADIO_S = 0.3           # …y cada cuadro mirado responde de lo que tiene a esta distancia
LENTO_RESTO_S = 0.15          # lo que quede de un tramo de la revisión vieja con menos que esto no cuenta
CARA_CUADROS = 5              # (mejora 2771) en cuántos cuadros de un trozo se busca SU cara…
CARA_MIN_ALTO = 0.05          # …desde este alto (parte del cuadro): más chica no se la reconoce ni se la ve
CARA_LLENA = 0.12             # con este alto cuenta entera; más chica, en proporción
CARAS_POR_CUADRO = 5          # las más grandes de cada cuadro: el gentío del fondo no se pregunta


def tiempos_lento(a, l, cada=LENTO_CADA_S):
    """Los segundos que se miran de un trozo que va en cámara lenta (o que cierra el video): los de la rejilla de su
    TOMA (0, 0,5, 1…) que caen dentro, para que otro trozo que lo pise encuentre lo ya mirado; en uno muy corto,
    además cerca de sus puntas."""
    k0, k1 = int(math.ceil((a + 0.05) / cada)), int(math.floor((a + l - 0.05) / cada))
    ts = [round(k * cada, 1) for k in range(k0, k1 + 1)]
    if len(ts) < 2:
        ts = sorted(set(ts + [round(a + l * 0.2, 1), round(a + l * 0.8, 1)]))
    return ts


class OjoLento:
    """(22-dic, mejora 2553; la persona: «sigue mejorando todos los modelos», «más optimizadas, más rápidas». MEDIDO en
    la XV del 19-dic —81 min de dos celulares—: la revisión de la cámara lenta (analisis/revision_lenta: cada medio
    segundo firme de CADA toma, 8.279 cuadros) tardó 60 min, más que todo el resto del análisis, para los 12-60 planos
    que un video lleva en lento. Y MIRADO a ojo donde ella y el juez de cuadros no coinciden, en 2.706 cuadros del XV
    13-dic que habían visto los dos: los 12 «estorbo» de ella que el juez daba por buenos lo eran, y de 12 que ella daba
    por limpios y el juez no, 8 eran malos —la quinceañera sin cabeza, la fogata tapada por una mano—.)
    El JUEZ DE CUADROS mira, cada medio segundo, solo los planos que el plan ELIGE para ir en lento y el que cierra el
    video: si le ve algo malo, el plan elige otro. Lo mirado queda en su memoria (juez_cuadros.json): en la sala de
    espera se adelanta y al rearmar no se vuelve a mirar. Lo que la revisión vieja dejó en ia["limpio"] sigue valiendo
    donde el juez no ha mirado."""

    def __init__(self, log=None, solo_memoria=False):
        self.f = _Fresco(log, solo_memoria)
        self.f.sin_ligera, self.f.pega_s = True, JUEZ_IGUAL_S     # lo lento se mira cada medio segundo: de verdad
        self.cache, self.lineas = {}, {}
        self.fuera = collections.Counter()           # lo que se quedó a su velocidad, por motivo

    def se_ve(self, vertical, items=(), tipo="xv"):
        """(mejora 2600; VISTO en seco en el vertical de 1 min del XV 19-dic: el plano que CIERRA era media pista vacía:
        la toma entera tenía a la quinceañera a un lado) Lo que va en lento y el cierre, mirados como se van a ver."""
        self.f.se_ve(vertical, items, tipo)

    def mirar(self, trozos, cada=LENTO_CADA_S):
        """Mira lo que falte de los trozos [(it, a, l)], de 4 en 4. Devuelve cuántos cuadros nuevos miró."""
        if not self.f.todo or SOLO_MIRA[0]:              # (2813) lo lento y el cierre, cuando el plan ya casi no cambia
            return 0
        antes = self.f.n_juez
        gs = [(self.f._como_se_ve(it, a, l), [round(t, 1) for t in tiempos_lento(a, l, cada)]) for it, a, l in trozos
              if (it or {}).get("ruta") and l > 0]
        cs = [(it, t) for it, ts in gs for t in ts]
        self.f.mirar_juntos(cs)
        for it, t in cs:
            self.f._nota_cuadro(it, t)               # el que quedara suelto: mirar_juntos no se molesta por uno
        if self.f.otra_vez(gs):                      # (2602) un malo solo entre buenos: ¿lo es, o la IA dudó?
            self.cache.clear()
            self.lineas.clear()
        n = self.f.n_juez - antes
        if n:
            _guardar_memoria()
        return n

    def su_cara(self, trozos, items=(), tipo="xv"):
        """(23-dic, mejora 2771) Cuánto se ve SU cara (la de la festejada; en una boda, las de los dos) en cada trozo
        [(it, a, l)], de 0 a 1: en qué parte de sus cuadros se la RECONOCE y de qué tamaño. None donde no se sabe. Lo
        medido queda en la memoria del juez («mov|cara|toma|segundo» → [alto de la cara más grande, alto de la suya…]);
        en seco solo vale lo que ya esté ahí."""
        try:
            import vertical
            ps = self._protas = getattr(self, "_protas", None) or vertical.protas(list(items or ()), tipo)
            if not len(ps):
                return [None] * len(trozos)
            pide = [[round(a + l * (i + 0.5) / CARA_CUADROS, 1) for i in range(CARA_CUADROS)] for _it, a, l in trozos]
            llaves = [["mov|cara|%s|%.1f" % (self.f._toma(it), t) for t in ts] for (it, _a, _l), ts in zip(trozos, pide)]
            faltan = [k for k, ks in enumerate(llaves) if any(q not in _memoria() for q in ks)]
            if faltan and (self.f._con_motores() or os.environ.get("TRAILER_CARA_FINAL") == "1"):
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                    for k, r in zip(faltan, ex.map(lambda k: _caras_de(trozos[k][0], pide[k], ps), faltan)):
                        for q, v in zip(llaves[k], r or ()):
                            _memoria()[q], _MEM["nueva"] = v, True
                _guardar_memoria()
            out = []
            for ks in llaves:
                vs = [_memoria().get(q) for q in ks]
                vs = [v for v in vs if v]
                out.append(None if len(vs) < 0.6 * len(ks) else sum(
                    sum(min(1.0, x / CARA_LLENA) for x in v[1:1 + len(ps)]) / float(len(ps)) for v in vs) / len(vs))
            return out
        except Exception:
            return [None] * len(trozos)

    def dice(self, it, a, l, cada=LENTO_CADA_S):
        """True si el juez ya miró el trozo entero y lo ve bien; False si tiene un cuadro malo (JUEZ_NOTA_MALA o
        menos); None si no lo ha mirado entero."""
        try:
            import bisect
            ts, malos = self._linea(self.f._como_se_ve(it, a, l, False))
            if not ts:
                return None
            i = bisect.bisect_left(malos, a - 0.05)
            if i < len(malos) and malos[i] <= a + l + 0.05:
                return False
            for t in tiempos_lento(a, l, cada):
                i = bisect.bisect_left(ts, t - JUEZ_IGUAL_S - 0.01)
                if i >= len(ts) or ts[i] > t + JUEZ_IGUAL_S + 0.01:
                    return None
            return True
        except Exception:
            return None

    def _linea(self, it):
        """(segundos que el juez ya miró de la toma, los que ve mal), en orden. Se rehace cuando su memoria crece (el
        plano final prueba miles de trozos)."""
        import vision_ia
        mem, k = self.f._de_memoria(it), (it["ruta"], it.get("_recorte"))
        r = self.lineas.get(k)
        if r is None or r[0] != len(mem):
            mala = vision_ia.JUEZ_NOTA_MALA
            r = self.lineas[k] = (len(mem), sorted(t for t, _n1, _m in mem),
                                  sorted(t for t, nota, _m in mem if nota <= mala))
        return r[1], r[2]

    def motivo(self, it, a, l):
        """Lo peor que el juez vio en el trozo, en palabras («» si nada)."""
        try:
            peor = min(((nota, m) for t, nota, m in self.f._de_memoria(self.f._como_se_ve(it, a, l, False))
                        if a - 0.05 <= t <= a + l + 0.05), default=None)
            return str(peor[1] or "floja") if peor else ""
        except Exception:
            return ""

    def sucios(self, it, antes=()):
        """[(desde, hasta, motivo)] lo que no puede ir en lento de la toma: los cuadros que el juez ve mal
        (± LENTO_RADIO_S) y los tramos de `antes` (la revisión vieja) menos lo que el juez miró y ve bien: donde no
        coinciden, acierta el juez."""
        try:
            import vision_ia
            mala, r = vision_ia.JUEZ_NOTA_MALA, LENTO_RADIO_S
            mem = self.f._de_memoria(it)
            k = (it["ruta"], len(mem), len(antes))
            if k in self.cache:
                return self.cache[k]
            out = [(t - r, t + r, str(m or "floja")) for t, nota, m in mem if nota <= mala]
            buenos = [t for t, nota, _m in mem if nota > mala]
            for a, b, m in antes:
                quedan = [(a, b)]
                for t in buenos:
                    if t - r < b and t + r > a:
                        quedan = [(x, y) for a1, b1 in quedan for x, y in ((a1, min(b1, t - r)), (max(a1, t + r), b1))
                                  if y - x > LENTO_RESTO_S]
                out += [(x, y, m) for x, y in quedan]
            self.cache[k] = out
            return out
        except Exception:
            return list(antes)

    def anota_fuera(self, it, a, l):
        self.fuera[self.motivo(it, a, l) or "algo delante"] += 1

    def resumen(self, que="en cámara lenta"):
        """La línea del registro («» si no miró nada nuevo ni quitó nada)."""
        f = self.f
        if not f.n_juez and not self.fuera:
            return ""
        n = sum(self.fuera.values())
        return "  el juez de cuadros, lo que va %s: %d cuadros nuevos%s%s." % (
            que, f.n_juez, " en %.0f s" % f.t_juez if f.n_juez else "",
            "; %d plano%s que iba%s a su velocidad (%s)" % (
                n, "" if n == 1 else "s", "" if n == 1 else "n",
                ", ".join("%s %d" % x for x in self.fuera.most_common(3))) if n else "")


def _caras_de(it, ts, ps):
    """(mejora 2771) [[alto de la cara más grande, alto de la de cada protagonista que se reconoce (la mayor primero)]]
    de esos segundos (seguidos y a la misma distancia) de la toma, en partes del alto del cuadro; None si no se lee."""
    try:
        import caras
        import numpy as np
        import vertical
        if not caras.disponible():
            return None
        paso = (ts[-1] - ts[0]) / float(len(ts) - 1) if len(ts) > 1 else 0.5
        cuadros = vertical._cuadros(vertical._fuente(it), ts[0], max(0.1, paso * len(ts)), len(ts))
        if len(cuadros) < len(ts):
            return None
        out = []
        for _t, img in cuadros:
            h = float(img.shape[0])
            cs = sorted(caras.detectar(img, vertical.CARA_MIN), key=lambda c: -c[3])
            suyas = {}
            for _x, _y, _w, alto, puntos, _p in cs[:CARAS_POR_CUADRO]:
                if alto < CARA_MIN_ALTO * h:
                    break
                v = caras.huella(img, puntos)
                s, k = max((float(np.dot(v, p)), k) for k, p in enumerate(ps))
                if s >= vertical.PARECIDO_PROTA:
                    suyas[k] = max(suyas.get(k, 0.0), float(alto) / h)
            out.append([round(float(cs[0][3]) / h, 3) if cs else 0.0] +
                       [round(x, 3) for x in sorted(suyas.values(), reverse=True)])
        return out
    except Exception:
        return None


def _se_juzga(p):
    it = p.get("item") or {}
    return p.get("tipo") in ("video", "dron") and it.get("tipo") in ("video", "dron") and bool(it.get("ruta")) \
        and float(it.get("dur") or 0.0) > 0


def _fijo(p):
    """Lo que el juez no mueve: lo que va entero y en vivo, la intro, el héroe y el cierre."""
    if p.get("apoyo_largo") and _activa(2651):       # larga y muda: nada se oye, se juzga como cualquier plano
        return bool(p.get("intro") or p.get("heroe") or p.get("final") or p.get("rampa"))
    return bool(p.get("en_vivo") or p.get("intro") or p.get("heroe") or p.get("final") or p.get("sincro")
                or p.get("rampa"))


def _ya_no_en_vivo(plan, p, fps):
    """(23-dic, mejora 2651) La toma larga y muda que el juez da por mala deja de ir «en vivo» (sin su sonido no hay nada
    que cuidar): desde aquí es un plano más, que se cambia, se corre o se parte. Lo que llevaba encima se devuelve."""
    if not p.get("apoyo_largo"):
        return
    _suelta_apoyos(plan, p, fps)
    for k in DE_LO_LARGO:
        p.pop(k, None)


DE_LO_LARGO = ("en_vivo", "sincro", "clave_vivo", "show", "apoyo_largo", "cortes_vivo", "parches_vivo", "abre_con_apoyo")


def _suelta_apoyos(plan, p, fps):
    """Las tomas que tapaban un plano largo y mudo dejan de contar como usadas (el plano se va o se parte)."""
    for _o, q in (p.get("cortes_vivo") or ()) if p.get("apoyo_largo") else ():
        if (q.get("item") or {}).get("ruta"):
            _soltar(plan, q["item"], float(q.get("ini") or 0.0), q["dur_f"] / float(fps))


def _tapado(p, fps):
    """[(a, b)] los segundos de la toma del plano que NO se ven: lo que tapan sus tomas de apoyo y parches (un momento
    en vivo: `cortes_vivo` = [(cuadro desde el inicio del plano, pieza)])."""
    a = float(p.get("ini") or 0.0)
    return [(a + o / float(fps), a + (o + int(q.get("dur_f") or 0)) / float(fps)) for o, q in p.get("cortes_vivo") or ()]


def juzgar(plan, p, fps, fresco=None):
    """El veredicto del plano p (con su ventana real y sin lo que le tapan) o None si no es un plano de video. Con
    `fresco`, lo que queda con UNA duda se mira en un cuadro del trozo."""
    if not _se_juzga(p):
        return None
    import nota_plan
    a, l = nota_plan.ventana(p, fps)
    v = veredicto(plan, p["item"], a, l, _tapado(p, fps))
    if fresco is not None and hay_duda(v):
        if fresco.barrido(p["item"], a, l):          # sin motor: lo primero
            v["seguros"].append((JUECES[5], "movida"))
            v["malo"] = True
            return v
        m = fresco.malo(p["item"], a, l)
        if m:
            v["seguros"].append((JUECES[4], m))
            v["malo"] = True
    if fresco is not None and not v["malo"]:         # (2525) el juez de cuadros mira TODOS los planos
        m = fresco.juez(p["item"], a, l)
        if m:
            v["seguros"].append((JUECES[4], m))
            v["malo"] = True
    return v


def hay_duda(v):
    """¿Este veredicto deja UNA duda? (se mide el movimiento del plano y lo mira la vista ligera: barrido y malo)"""
    return not v["malo"] and (len(v["dudas"]) == 1 or (not v["dudas"] and bool(v.get("mirar"))))


# (23-dic, mejora 2808; VISTO en el vertical de 1 min de la boda del 14-nov: la novia acomodando su vestido en la cama, en plena
# fiesta) La hora de esa toma estaba mal y la IA del análisis decía «anillos», pero el juez de cuadros ya había escrito lo que
# se ve: «una mujer sentada en la cama con un vestido», «preparando un vestido» (12 de sus 16 cuadros). MEDIDO en las 102 tomas
# de ceremonia y fiesta de esa boda: con la mitad de los cuadros solo sale esa
PREPARATIVOS = r"\bcama\b|maquill|\bpein|\bcabello\b|se prepara|preparando un vestido|\bbata\b"
PREPARATIVOS_PARTE = 0.5
_DICHOS = {"n": 0, "por": {}, "prep": {}, "de": None, "mud": 0}


def _dichos(toma):
    """Lo que el juez de cuadros escribió que se ve en esa toma, cuadro por cuadro. Lo que apunta va al final de su memoria: se lee
    solo eso (MEDIDO: rehacerlo entero por cada cuadro nuevo son 11 ms hoy y 90 cuando recuerde 40 eventos)."""
    mem, mud = _memoria(), len(_MEM.get("mudadas") or ())
    if _DICHOS["n"] != len(mem) or _DICHOS["de"] is not mem or _DICHOS["mud"] != mud:
        sigue = _DICHOS["de"] is mem and _DICHOS["mud"] == mud and len(mem) > _DICHOS["n"]
        por, prep = (_DICHOS["por"], _DICHOS["prep"]) if sigue else ({}, {})
        n, todo = _DICHOS["n"] if sigue else 0, list(mem.items())
        for k, v in todo[n:]:
            if not k.startswith("mov") and len(v) > 2 and isinstance(v[0], (int, float)) and str(v[2]).strip(" ≈"):
                p = k.rsplit("|", 1)[0]
                p = p.partition("|")[2] if p.startswith("rec") else p
                por.setdefault(p, []).append(str(v[2]).lower())
                prep.pop(p, None)
        _DICHOS.update({"n": len(todo), "por": por, "prep": prep, "de": mem, "mud": mud})
    return _DICHOS["por"].get(toma) or []


def dice_preparativos(it, toma=None):
    """(mejora 2808) ¿Por su hora es de la ceremonia o la fiesta y lo que el juez vio en ella son preparativos?"""
    if (it or {}).get("tipo") != "video" or it.get("momento") not in ("IGLESIA", "FIESTA"):
        return False
    toma = toma or _Fresco(None, True)._toma(it)
    los, ya = _dichos(toma), _DICHOS["prep"]     # (se pregunta por cada recambio que se prueba: miles de veces por plan)
    if toma not in ya:
        ya[toma] = len(los) >= 2 and sum(1 for d in los if re.search(PREPARATIVOS, d)) >= PREPARATIVOS_PARTE * len(los)
    return ya[toma]


def no_cuadran(items):
    """(23-dic, mejora 2808) Las rutas de los videos que no cuentan lo que pasaba a su hora, para el vertical: los que ya sacan
    las plantillas (armar_ref.incoherentes) y los que dice el juez (dice_preparativos). Si solo lo dice la IA del análisis y el
    juez, que los miró, no ve preparativos, se quedan (VISTO en esa boda: la 016, la novia caminando a la iglesia)."""
    import armar_ref
    fresco = _Fresco(None, True)
    por = {i["ruta"]: i for i in items if i.get("ruta") and i.get("tipo") == "video"}
    malas = {r for r in armar_ref.incoherentes(items) if r in por}
    for r in list(malas):
        los = _dichos(fresco._toma(por[r]))
        if not armar_ref.en_cabina(por[r]) and len(los) >= 3 and not any(re.search(PREPARATIVOS, d) for d in los):
            malas.discard(r)
    return malas | {r for r, i in por.items() if dice_preparativos(i, fresco._toma(i))}


def _otro_que_pase(plan, piezas, k, fps, g, fresco, dron=False, lado=None, evitar=()):
    """_otro_trozo que además pase el juez de cuadros (2525): hasta 4 tomas; la que rechaza no se vuelve a probar."""
    import nota_plan
    evitar = set(evitar)
    for _vez in range(4):
        antes = g["_estado_plan"](plan)
        nueva = _otro_trozo(plan, piezas, k, fps, g, evitar, fresco, dron, lado)
        if nueva is None:
            return None
        a, l = nota_plan.ventana(nueva, fps)
        # (2812) para cambiar algo que solo es flojo, lo que casi seguro es malo ni se pregunta
        if not (fresco.suave and fresco.previa(nueva["item"], a, l) >= PREVIA_NO) and not fresco.juez(nueva["item"], a, l, True):
            return nueva
        g["_estado_plan"](plan, antes)
        evitar.add(nueva["item"]["ruta"])
    return None


SOLTAR_PARTE = 0.7            # (2719) lo que un apunte de uso tiene en común con el plano para que sea el suyo


def _soltar(plan, it, a, l):
    """El trozo [a, a + l] deja de contar como usado (los planos de la fiesta al ritmo cortados de un momento en vivo
    no tienen entrada propia: su tramo entero sigue usado y no se toca)."""
    antes = plan.usados.get(it["ruta"], [])
    queda = [(u, w) for u, w in antes if not (abs(u - a) < 0.05 and abs(w - (a + l)) < 0.05)]
    if len(queda) != len(antes) - 1 and _activa(2719):
        # (23-dic, mejora 2719; MEDIDO en seco en la boda 19-dic: 164 a 216 s apuntados que ya nadie enseñaba) el ritmo mueve
        # las puntas de un plano y su apunte no: se suelta el que más se le parece, y solo uno
        def comun(j):
            return (min(antes[j][1], a + l) - max(antes[j][0], a)) / max(1e-6, antes[j][1] - antes[j][0], l)
        j = max(range(len(antes)), key=comun, default=None)
        queda = antes if j is None or comun(j) < SOLTAR_PARTE else antes[:j] + antes[j + 1:]
    if len(queda) < len(antes):
        plan.usados[it["ruta"]] = queda
        plan.usos[it["ruta"]] = max(0, plan.usos.get(it["ruta"], 0) - 1)


DE_SU_HORA_S = (900.0, 3600.0)       # (2806) lo que un recambio puede ser de antes o de después; más si su reloj es dudoso


def _de_otra_hora(piezas, k, w, x, g):
    """(mejora 2806; VISTO en seco en el vertical de la boda del 14-nov: la bendición en la casa, de las 18:00, entre el corte del
    pastel y el ramo) Segundos que el trozo se sale de lo que hay antes y después del plano k. Se mira el plano más cercano de
    cada lado con la hora segura: en esa boda la cámara grande la lleva dudosa y _desordena, que solo mira los dos de al lado,
    no veía nada."""
    return _de_otra_hora_en(piezas, k, g)(w, x)


def _de_otra_hora_en(piezas, k, g):
    """(25-dic) _de_otra_hora para probar muchos trozos en el mismo puesto k: f(w, x). Los vecinos y lo que se sale el plano de ahora se
    miran una vez."""
    hora = g.get("_hora")
    try:
        lados = []
        for lado, signo in ((reversed(piezas[:k]), 1.0), (piezas[k + 1:], -1.0)):
            q = next((q for q in lado if q.get("item") and q.get("tipo") == "video" and q["item"].get("reloj") != "dudoso"), None)
            if q is not None:
                lados.append((signo, hora(q["item"], float(q.get("ini") or 0.0))))

        def sale(it, t):
            h, dudosa = hora(it, t), it.get("reloj") == "dudoso"
            fuera = 0.0
            for signo, h_q in lados:
                fuera = max(fuera, signo * (h_q - h).total_seconds() - DE_SU_HORA_S[dudosa])
            return fuera
        p = piezas[k]
        suya = sale(p["item"], float(p.get("ini") or 0.0))
    except Exception:
        return lambda w, x: 0.0

    def f(w, x):
        try:
            return max(0.0, sale(w, x) - suya)
        except Exception:
            return 0.0
    return f


def _de_su_lado(plan, p):
    """(27-dic, mejora 3103) vale(pieza): en un largo, un plano de la fiesta se cambia por otro de la fiesta, y uno de antes (la bendición en la casa, que
    también es de FIESTA) por otro de antes. Es lo último que cambia planos: después nadie más lo mira."""
    try:
        if not plan.es_largo() or not _activa(3103):
            return lambda _n: True
        import largos_vivos
        antes = largos_vivos.de_antes(p.get("item"))
        return lambda n: largos_vivos.de_antes(n.get("item")) == antes
    except Exception:
        return lambda _n: True


def _en_su_rato(plan, piezas, k, fps, g, fresco, evitar=(), vale=None):
    """(mejoras 2806 y 2807) El recambio del plano k que además no descoloque el día (_desordena y _de_otra_hora) y que pase `vale` si se da. (la pieza, None) o (None, un recambio bueno pero de otro rato)."""
    antes, fuera, otro = g["_estado_plan"](plan), set(evitar), None
    for _vez in range(8):
        n = _otro_que_pase(plan, piezas, k, fps, g, fresco, evitar=fuera)
        if n is None:
            break
        x = float(n.get("ini") or 0.0)
        if vale is None or vale(n):
            if g["_desordena"](plan, piezas, k, n["item"], x) <= MEJOR_DIA and not _de_otra_hora(piezas, k, n["item"], x, g):
                return n, None
            otro = otro or n["item"].get("ruta")
        g["_estado_plan"](plan, antes)
        fuera.add(n["item"].get("ruta"))
    g["_estado_plan"](plan, antes)
    return None, otro


SIN_ELLA_PESA = 1.0           # (2806) lo que baja un recambio del vertical donde CLIP no la ve, o de otra hora


def _huellas_al_lado(plan, piezas, k):
    """(2607) Las huellas de CLIP y de DINO de los VUELVE_TRAS planos de cada lado del k: ([…], […])."""
    lados = [piezas[j] for j in range(max(0, k - VUELVE_TRAS), min(len(piezas), k + VUELVE_TRAS + 1)) if j != k]
    try:
        return tuple([h for h in map(f, lados) if h is not None] for f in (plan.clip_pieza, plan.dino_pieza))
    except Exception:
        return [], []


def _se_ve_igual(plan, w, x, l, lados, g):
    """(2607) ¿El trozo se ve como uno de los planos de al lado (lados: _huellas_al_lado)? Con los topes de
    Planificador.variar_por_imagen, que reparte la variedad ANTES de que el juez cambie nada."""
    for de, hs, tope in ((getattr(plan, "clip_en", None), lados[0], g.get("VARIEDAD_CLIP", 0.88)),
                         (getattr(plan, "dino_en", None), lados[1], g.get("DINO_MISMO", 0.82))):
        h = de(w, x + l / 2.0) if hs and de else None
        if h is not None and any(float(h @ o) >= tope for o in hs):
            return True
    return False


def _iguales_ya(plan, piezas, k, fresco):
    """(25-dic) {cuadros de una toma: ¿se ve igual que lo de al lado?} para ese puesto: vale mientras sus vecinos sean los mismos."""
    if fresco is None or not hasattr(plan, "filas_en"):
        return None
    de = tuple((q.get("tipo"), (q.get("item") or {}).get("ruta"), q.get("ini"), q.get("dur_f")) for j in range(
        max(0, k - VUELVE_TRAS), min(len(piezas), k + VUELVE_TRAS + 1)) if j != k for q in (piezas[j],))
    if fresco.iguales[0] != (id(plan), de):
        fresco.iguales = ((id(plan), de), {})
    return fresco.iguales[1]


PASOS_CERCA = 40              # de un tramo libre se prueban los tantos comienzos más cercanos a su hora


def _comienzos(u0, u1, l, x0):
    """Los PASOS_CERCA comienzos (cada PASO s) de un trozo de l en [u0, u1] más cercanos a x0, del más cercano al más lejano. Los de un
    tramo largo son cientos: solo se ordenan los que pueden entrar."""
    n = int((u1 - l - u0) / PASO) + 1
    i = int((x0 - u0) / PASO)
    pasos = [u0 + PASO * j for j in range(max(0, i - PASOS_CERCA - 2), min(n, i + PASOS_CERCA + 3))]
    return sorted(pasos, key=lambda x: abs(x - x0))[:PASOS_CERCA]


def _otro_trozo(plan, piezas, k, fps, g, evitar=(), fresco=None, dron=False, lado=None):
    """Otro trozo LIMPIO (ningún juez dice nada) del mismo largo para el plano k: de su momento, lo más cerca en la
    hora; primero las tomas que aún pueden salir; nunca la de al lado (en la fiesta al ritmo, ni las de los
    FIESTA_VUELVE_TRAS planos de cada lado, o `lado`). La pieza nueva o None."""
    p = piezas[k]
    it = p["item"]
    a = float(p.get("ini") or 0.0)
    l = p["dur_f"] / float(fps) * float(p.get("vel") or 1.0)
    mom = p.get("momento") or it.get("momento")
    hora = g.get("_hora")
    try:
        h = hora(it, a + l / 2.0)
    except Exception:
        h = None
    fiesta = bool(p.get("fiesta_ritmo"))
    lado = (lado or int(g.get("FIESTA_VUELVE_TRAS", 4))) if fiesta else 1
    cerca = {(piezas[j].get("item") or {}).get("ruta") for j in range(max(0, k - lado), min(len(piezas), k + lado + 1))
             if j != k} | set(evitar)
    # (22-dic, mejora 2607; VISTO en el vertical de 1 min del XV 19-dic: el recambio de un plano era la misma caminata por
    # la iglesia que se acababa de ver dos planos antes) ni, si hay otra, una toma que se ve ahí mismo, un poco más allá
    rato = {(piezas[j].get("item") or {}).get("ruta") for j in range(max(0, k - VUELVE_TRAS),
                                                                    min(len(piezas), k + VUELVE_TRAS + 1))
            if j != k} if _activa(2607) and not dron else set()
    # ni, si hay otro, algo que se VE igual que lo de al lado (VISTO ahí mismo: dos recambios seguidos eran ella de perfil
    # ante el altar, de dos tomas; MEDIDO: 3 de los 10 cambios de ese vertical y 5 de los 8 del horizontal de 1 min)
    lados = _huellas_al_lado(plan, piezas, k) if _activa(2607) and not dron else ([], [])
    # (23-dic, mejora 2667; VISTO en el de 30 min del XV 19-dic: el plano flojo de la entrada por el pasillo cambiado por una
    # foto ante el altar, de 55 min después) y de su rato: lo que haría volver atrás en el día pierde con lo que no; lo flojo,
    # si no hay otro de su rato, se queda como está
    desordena = None
    if not fiesta and not dron and g.get("_desordena_en"):
        desordena = g["_desordena_en"](plan, piezas, k)
    elif not fiesta and not dron and g.get("_desordena"):
        desordena = functools.partial(g["_desordena"], plan, piezas, k)
    iguales = _iguales_ya(plan, piezas, k, fresco) if lados != ([], []) else None
    con_nota = fresco is not None and _activa(2603)              # (2603) la nota que ya le puso el juez, para ordenar
    con_ella = fresco is not None and fresco.linea == "v" and fresco.fino and _activa(2806)
    de_otra_hora = _de_otra_hora_en(piezas, k, g) if con_ella else None
    cuenta = collections.Counter((x.get("item") or {}).get("ruta") for x in piezas if x.get("fiesta_ritmo"))
    tope = int(g.get("FIESTA_USOS_MAX", 3))
    antes = g["_estado_plan"](plan)
    _soltar(plan, it, a, l)
    mejor = None
    for w in plan.vids:
        # dron=True (2537, _con_dron): el recambio es el DRON de ese momento, no otra toma de su mismo tipo
        if w.get("tipo") != ("dron" if dron else it.get("tipo")) or w.get("descartar") or w["ruta"] in cerca:
            continue
        # (23-dic, mejora 2870; VISTO en seco en el de 1 min de la boda 62: la fachada que abría la ceremonia, cambiada por los novios
        # saliendo) lo que abre un momento desde el aire no se cambia por una aérea de su final
        if w.get("tipo") == "dron" and p.get("dron_clave") and _activa(2870) and not plan.es_largo() and plan._dron_tarde(w, [mom]):
            continue
        # (23-dic, mejora 2782; VISTO en el de 30 min de la boda 62: la 089, la mejor vista de la fiesta, era el recambio de
        # todo lo malo y salía diez veces) una toma que ya salió pocas_veces.TOPE veces no entra más, si queda otra salida
        if w is not it and plan.usos.get(w["ruta"], 0) >= (plan.__dict__.get("tope_recambio") or 10 ** 6):
            continue
        if mom and not (w.get("momento") == mom or any(m == mom for _a, _b, m in w.get("tramos") or [])):
            continue
        usa = plan.puede_usar(w) and (not fiesta or cuenta.get(w["ruta"], 0) < tope) and w["ruta"] not in rato
        if mejor is not None and mejor[0] and not usa:
            continue                             # ya hay una que aún puede salir: mejor que repetir
        ya = fresco._contestado(plan, w) if fresco is not None else {}       # (25-dic) lo ya contestado de sus trozos
        for u0, u1 in plan.libres(w, [mom] if mom else None):
            if u1 - u0 < l:
                continue
            x0 = u0
            if h is not None:
                try:
                    x0 = min(max(u0, (h - hora(w)).total_seconds() - l / 2.0), u1 - l)
                except Exception:
                    x0 = u0
            for x in _comienzos(u0, u1, l, x0):
                if w is it and abs(x - a) < l:
                    continue                     # el mismo trozo malo, corrido un poco
                if not (veredicto(plan, w, x, l)["limpio"] if fresco is None else fresco.vale_de_recambio(plan, w, x, l)):
                    continue
                try:
                    dt = abs((hora(w, x + l / 2.0) - h).total_seconds()) if h is not None else 0.0
                except Exception:
                    dt = 0.0
                s = ya.get(("sc", x, l))
                if s is None:
                    media = fresco.media(w, x, l) if con_nota else None
                    prev = fresco.previa(w, x, l) if fresco is not None else 0.0
                    ve = None
                    if con_ella and w.get("horizontal", True):       # antes donde CLIP la ve: la franja se mide después y no la encontraría
                        import vertical
                        ve = vertical.ella_clip(w, x, l)
                        ve = ve is not None and ve < vertical.NADIE_CLIP
                    s = ya[("sc", x, l)] = (float(plan.puntaje(w, x, l)), NOTA_PESA * (media - 7.0) if media is not None else 0.0, prev,
                                            SIN_ELLA_PESA if ve else 0.0)
                puntos, por_nota, prev, sin_ella = s
                sc = puntos - 0.15 * min(1.0, dt / 900.0) - 0.12 * plan.usos.get(w["ruta"], 0)
                sc += por_nota
                sc -= PREVIA_PESA * prev                     # (2812) primero el que casi seguro pasa
                if con_ella:
                    sc -= sin_ella
                    sc -= SIN_ELLA_PESA if de_otra_hora(w, x) else 0.0
                if usa and iguales is not None:              # los mismos cuadros contra los mismos vecinos: lo mismo
                    filas = (w["ruta"],) + plan.filas_en(w, x + l / 2.0)
                    igual = iguales.get(filas)
                    if igual is None:
                        igual = iguales[filas] = _se_ve_igual(plan, w, x, l, lados, g)
                    otra = not igual
                else:
                    otra = usa and not _se_ve_igual(plan, w, x, l, lados, g)
                peor = desordena(w, x) if desordena else 0.0
                if peor > DESORDEN_MAX:
                    if fresco is not None and fresco.suave:
                        continue
                    otra = False
                sc -= g["DESORDEN_PESA"] * peor if peor > 0 else 0.0
                if mejor is None or (otra, sc) > (mejor[0], mejor[1]):
                    mejor = (otra, sc, w, x)
                if (otra or not usa) and prev < PREVIA_NO:
                    break                        # el limpio más cercano a su hora en este tramo
    if mejor is None:
        g["_estado_plan"](plan, antes)
        return None
    _usa, _sc, w, x = mejor
    q = plan._pieza(w, x, int(round(l * fps)))
    nueva = dict(p)
    nueva.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
    nueva["juez_cambio"] = True
    nueva.pop("juez", None)
    # (2651) y (2719; la 2711 quedó a medias: las tomas que tapaban a la de antes seguían encima de la nueva)
    for kk in (DE_LO_LARGO if _activa(2719) else DE_LO_LARGO[:5]) if p.get("apoyo_largo") else ():
        nueva.pop(kk, None)
    return nueva


def _crecido(plan, piezas, k, n, fps, g, atras, fresco=None, tope=None):
    """El plano de antes (atras=False: dura más por su final) o el de después (atras=True: empieza antes) del plano k con n
    cuadros más, si su toma sigue limpia ahí, libre y sin pasar de `tope` (CRECE_MAX_S); None si no se puede. No toca nada:
    -> (el plano crecido, su tramo de antes, el de ahora)."""
    j = k + 1 if atras else k - 1
    if not 0 <= j < len(piezas):
        return None
    p, q = piezas[k], piezas[j]
    if not _se_juzga(q) or _fijo(q) or q.get("vel") or q.get("ini_exacto"):
        return None
    fps_f = float(fps)
    w = q["item"]
    a = float(q.get("ini") or 0.0)
    b = a + q["dur_f"] / fps_f
    mas = n / fps_f
    if (q["dur_f"] + n) / fps_f > float(tope or g.get("FIESTA_PLANO_MAX_S", CRECE_MAX_S)) + 1e-6:
        return None
    na, nb = (a - mas, b) if atras else (a, b + mas)
    mom = q.get("momento") or w.get("momento")
    # dentro de la toma (sin sus puntas ni lo que queda a oscuras); lo que se ve lo dice el juez más abajo
    if not any(u0 - 1e-6 <= na and nb <= u1 + 1e-6 for u0, u1 in plan.utiles(w, [mom] if mom else None, False)):
        return None
    sep = float(g.get("SEPARACION", 0.5))
    # (2665) libre, lo que gana: que por el otro lado ya tuviera a otro plano pegado no le impide seguir por este
    lo, hi = ((na - sep, a) if atras else (b, nb + sep)) if _activa(2665) else (na - sep, nb + sep)
    for u0, u1 in plan.usados.get(w["ruta"], []):
        if u0 - 0.05 <= a and b <= u1 + 0.05:
            continue                             # lo suyo, o el tramo en vivo del que se cortó (sus otros planos, abajo)
        if u0 < hi and u1 > lo:
            return None
    for x in piezas:
        if x is q or x is p or x.get("item") is not w or x.get("tipo") == "foto":
            continue
        xa = float(x.get("ini") or 0.0)
        if xa < hi and xa + x["dur_f"] / fps_f > lo:
            return None
    if getattr(plan, "reservar", False) and any(u0 < nb and u1 > na for u0, u1 in plan.reservado(w)):
        return None
    nueva = dict(q, ini=na, dur_f=q["dur_f"] + n)
    import nota_plan
    va, vl = nota_plan.ventana(nueva, fps)
    if veredicto(plan, w, va, vl)["malo"] or not veredicto(plan, w, (nb - mas) if not atras else na, mas)["limpio"]:
        return None
    if fresco is not None and fresco.juez(w, (nb - mas) if not atras else na, mas, True):
        return None                                  # (2525) lo que crece también lo mira el juez de cuadros
    nueva["juez_crece"] = True
    return nueva, (a, b), (na, nb)


def _pon_crecidos(plan, piezas, k, fps, crecidos):
    """El plano k sale y los vecinos que crecieron ({su sitio: _crecido}) se quedan con su tiempo."""
    p, fps_f = piezas[k], float(fps)
    for j, (nueva, antes, ahora) in crecidos.items():
        propias = plan.usados.get(nueva["item"]["ruta"]) or []
        i = next((i for i, u in enumerate(propias) if abs(u[0] - antes[0]) < 0.05 and abs(u[1] - antes[1]) < 0.05), None)
        if i is not None:
            propias[i] = ahora
        piezas[j] = nueva
    _soltar(plan, p["item"], float(p.get("ini") or 0.0), p["dur_f"] / fps_f * float(p.get("vel") or 1.0))
    del piezas[k]


def _crece(plan, piezas, k, fps, g, atras, fresco=None, tope=None):
    """Uno de los dos vecinos se queda con TODO el tiempo del plano k (_crecido). True si creció (k sale)."""
    r = _crecido(plan, piezas, k, piezas[k]["dur_f"], fps, g, atras, fresco, tope)
    if r is None:
        return False
    _pon_crecidos(plan, piezas, k, fps, {k + 1 if atras else k - 1: r})
    return True


CRECEN_MIN_S = 0.4            # (2665) lo menos que gana cada vecino cuando se reparten el tiempo del plano malo
CRECEN_CORTES = 5             # los sitios donde se prueba el corte entre los dos (el doble cuando solo crece uno)
CRECE_ULTIMO_S = 10.0         # y, si no, lo que llega a durar uno solo antes de dejar algo malo a la vista


# (2665) en la fiesta al ritmo, cuántos planos de cada lado no puede repetir la toma que tapa a uno malo; con 1, vuelve con
# otro plano en medio (VISTO: las tomas con 12 y 11 s limpios libres salían todas a dos planos del malo)
VUELVE_ULTIMO = (2, 1)
DESORDEN_MAX = 1.0            # (2667) un recambio que hace volver atrás en el día más que esto (_desordena) va el último
HUECO_MIN_S = 1.0             # (2665) lo menos que dura el plano que queda entre dos vecinos que crecieron


def _antes_que_dejarlo(plan, piezas, k, z0, fps, g, fresco):
    """(23-dic, mejora 2665; VISTO en el de 30 min del XV 19-dic: dos planos malos del final —un sombrero que tapa la cámara y
    mesas de espaldas— se quedaban: a cada vecino le faltaba un poco para cubrirlos solo y las otras tomas acababan de salir)
    Lo que hace un editor antes de dejar algo malo a la vista, en este orden: el plano de antes sigue y el de después
    empieza antes, con el corte entre los dos en un golpe de la canción; en la fiesta al ritmo, una toma que salió hace
    poco (VUELVE_ULTIMO); uno de los vecinos hasta CRECE_ULTIMO_S; una que vuelve con otro plano en medio; y, si nada llena
    el hueco, los vecinos se quedan con lo que pueden y lo que falta, más corto, lo pone otra toma. -> «crece», «toma» o
    None."""
    p, n, fps_f = piezas[k], int(piezas[k]["dur_f"]), float(fps)
    pos, m = z0 + sum(x["dur_f"] for x in piezas[:k]), int(CRECEN_MIN_S * fps_f)
    cortes = [int(x) - pos for x in getattr(plan, "golpes_v", None) or () if pos + m <= x <= pos + n - m]
    cortes = cortes or ([n // 2] if n >= 2 * m else [])
    if 0 < k < len(piezas) - 1 and piezas[k - 1].get("item") is not piezas[k + 1].get("item"):
        for c in sorted(cortes, key=lambda c: abs(c - n / 2.0))[:CRECEN_CORTES]:
            antes = _crecido(plan, piezas, k, c, fps, g, False, fresco)
            despues = antes and _crecido(plan, piezas, k, n - c, fps, g, True, fresco)
            if despues:
                _pon_crecidos(plan, piezas, k, fps, {k - 1: antes, k + 1: despues})
                return "crece"
    lados = VUELVE_ULTIMO if p.get("fiesta_ritmo") else ()
    for i, lado in enumerate(lados):
        nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco, False, lado)
        if nueva is not None:
            piezas[k] = nueva
            return "toma"
        if not i and any(_crece(plan, piezas, k, fps, g, atras, fresco, CRECE_ULTIMO_S) for atras in (False, True)):
            return "crece"
    if not lados and any(_crece(plan, piezas, k, fps, g, atras, fresco, CRECE_ULTIMO_S) for atras in (False, True)):
        return "crece"
    # cada vecino, hasta donde pueda: el corte más lejano que aguanta por su lado
    hueco = int(HUECO_MIN_S * fps_f)
    ca, antes = next(((c, x) for c in sorted((c for c in cortes if n - c >= hueco), reverse=True)[:2 * CRECEN_CORTES]
                      for x in (_crecido(plan, piezas, k, c, fps, g, False, fresco),) if x), (0, None))
    # (2719) si los dos vecinos son la misma toma, solo uno: los dos crecían hacia el mismo sitio y se veía dos veces
    mismas = bool(antes) and k + 1 < len(piezas) and piezas[k - 1].get("item") is piezas[k + 1].get("item") and _activa(2719)
    cd, despues = (n, None) if mismas else next(
        ((c, x) for c in sorted(c for c in cortes if c - ca >= hueco)[:2 * CRECEN_CORTES]
         for x in (_crecido(plan, piezas, k, n - c, fps, g, True, fresco),) if x), (n, None))
    if (antes or despues) and not p.get("vel"):
        guarda, copia = g["_estado_plan"](plan), list(piezas)
        crecen = dict(([(k - 1, antes)] if antes else []) + ([(k + 1, despues)] if despues else []))
        _pon_crecidos(plan, piezas, k, fps, crecen)
        piezas.insert(k, dict(p, dur_f=cd - ca, ini=float(p.get("ini") or 0.0) + ca / fps_f))
        for lado in (None,) + tuple(lados):
            nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco, False, lado)
            if nueva is not None:
                piezas[k] = nueva
                return "toma"
        g["_estado_plan"](plan, guarda)
        piezas[:] = copia
    return None


PARTIR_MIN_S = 8.0            # (2537) un plano malo sin recambio se parte si dura esto o más…
PARTIR_LIMPIO_MIN_S = 3.0     # …y su punta limpia dura esto o más
PARTIR_RESTO_MIN_S = 3.0      # lo malo que queda aparte dura esto o más (un inserto más corto se nota como un salto)
PARTIR_MIRA_S = 2.0           # antes de partir, un cuadro cada tantos segundos: DÓNDE está lo malo
PARTIR_MARGEN_S = 0.6         # lo limpio acaba / empieza a esta distancia del cuadro malo
PARTIR_VECES = 2              # las veces que lo que queda de un plano se vuelve a partir


def _cabe_corrido(plan, p, it, a, l, g, fresco):
    """(23-dic, mejora 2812) ¿Hay sitio en la toma para correr el plano fuera de lo malo que ya se le sabe? Mirar más cuadros
    solo puede agrandar lo malo: si ya no cabe, no se pregunta."""
    ya = fresco.malos_en(it, a, l) if _activa(2812) else ()
    if not ya:
        return True
    antes, mom = g["_estado_plan"](plan), p.get("momento") or it.get("momento")
    try:
        _soltar(plan, it, a, l)
        m0, m1 = ya[0] - PARTIR_MARGEN_S, ya[-1] + PARTIR_MARGEN_S
        return any(u1 - l >= m1 - 1e-6 or u0 <= m0 - l + 1e-6 for u0, u1 in plan.libres(it, [mom] if mom else None)
                   if u1 - u0 >= l - 1e-6)
    except Exception:
        return True
    finally:
        g["_estado_plan"](plan, antes)


def _correr(plan, piezas, k, fps, g, fresco):
    """(22-dic, mejora 2537) El plano k es malo y no hubo otro trozo ni vecino que creciera: se CORRE dentro de su
    toma lo justo para dejar de pisar lo malo (dónde está lo dice el juez de cuadros: su memoria y un cuadro cada
    PARTIR_MIRA_S), si ahí la toma está libre y limpia. Mismo largo, misma toma, ningún corte de más: es lo que haría
    un editor antes de partir el plano o de taparlo con una foto. True si se corrió."""
    p = piezas[k]
    if fresco is None or not fresco.todo or p.get("vel") or p.get("ini_exacto") or p.get("juez_partes"):
        return False
    fps_f = float(fps)
    it = p["item"]
    a = float(p.get("ini") or 0.0)
    n = int(p["dur_f"])
    l = n / fps_f
    if l < PARTIR_LIMPIO_MIN_S:
        return False
    se_ve = fresco._como_se_ve(it, a, l)             # (2600)
    if not _cabe_corrido(plan, p, it, a, l, g, fresco):
        return False
    ya = fresco.malos_en(it, a, l) if _activa(2812) else ()
    # (2812) importan el primer cuadro malo y el último: lo de en medio de dos malos ya sabidos no se mira
    fresco.mirar_juntos([(se_ve, t) for t in _cada_tanto(a, l) if not ya or not ya[0] <= t <= ya[-1]])
    malos = fresco.malos_en(it, a, l)
    if not malos:
        return False
    m0, m1 = malos[0] - PARTIR_MARGEN_S, malos[-1] + PARTIR_MARGEN_S
    mom = p.get("momento") or it.get("momento")
    ruta = it["ruta"]
    antes = g["_estado_plan"](plan)
    malas_antes = list(fresco.malas.get(ruta, ()))
    try:
        _soltar(plan, it, a, l)
        # lo malo es ya solo su zona: el trozo corrido se juzga por sí mismo
        motivo = next((mm for x0, x1, mm in malas_antes if abs(x0 - a) < 0.05 and abs(x1 - (a + l)) < 0.05), "")
        fresco.malas[ruta] = [e for e in malas_antes if not (abs(e[0] - a) < 0.05 and abs(e[1] - (a + l)) < 0.05)]
        fresco.malas[ruta].append((max(a, m0), min(a + l, m1), motivo or "floja"))
        cands = []
        for u0, u1 in plan.libres(it, [mom] if mom else None):
            for x in (m1, m0 - l):                   # empezando justo después de lo malo, o acabando justo antes
                if u0 - 1e-6 <= x and x + l <= u1 + 1e-6:
                    cands.append(x)
        reserv = list(plan.reservado(it)) if getattr(plan, "reservar", False) else []
        for x in sorted(set(cands), key=lambda x: abs(x - a)):
            if any(u0 < x + l and u1 > x for u0, u1 in reserv):
                continue
            n0, n1 = (a + l, x + l) if x > a else (x, a)   # lo que el plano no enseñaba antes
            if veredicto(plan, it, x, l)["malo"] or not veredicto(plan, it, n0, max(0.5, n1 - n0))["limpio"]:
                continue
            if fresco.tramo(it, x, l) is not True or fresco.juez(it, x, l):
                continue
            q = plan._pieza(it, x, n)
            nueva = dict(p)
            nueva.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
            nueva["juez_corrido"] = True
            nueva.pop("juez", None)
            piezas[k] = nueva
            return True
    except Exception:
        pass
    g["_estado_plan"](plan, antes)
    fresco.malas[ruta] = malas_antes
    return False


def _partir(plan, piezas, k, fps, g, fresco):
    """(22-dic, mejora 2537; VISTO en el de 30 min del XV 13-dic, 16:19: un plano de 25,6 s de la ceremonia —toma
    016, 109,5-135 s— con el brazo y la cámara del fotógrafo encima hasta los 124 s y limpio después; el juez lo daba
    por malo y, sin otro trozo de 25 s ni fotos para tanto, se quedaba ENTERO) El plano k es malo y no hubo con qué
    cambiarlo: se queda con su punta LIMPIA (la más larga, al principio o al final, que el juez de cuadros vuelve a
    mirar) y lo demás pasa a ser otro plano, más corto, que vuelve a pasar por el juez: un hueco corto sí encuentra
    otro trozo, un vecino que crezca o una foto; si tampoco, queda anotado, pero ya son menos segundos malos a la
    vista. True si lo partió (piezas[k] son ahora dos)."""
    p = piezas[k]
    if fresco is None or not fresco.todo or p.get("vel") or p.get("ini_exacto") \
            or int(p.get("juez_partes") or 0) >= PARTIR_VECES:
        return False
    fps_f = float(fps)
    it = p["item"]
    a = float(p.get("ini") or 0.0)
    n = int(p["dur_f"])
    l = n / fps_f
    if l < PARTIR_MIN_S:
        return False
    ya = fresco.malos_en(it, a, l) if _activa(2812) else ()
    if ya and max(ya[0] - PARTIR_MARGEN_S - a, a + l - (ya[-1] + PARTIR_MARGEN_S)) < PARTIR_LIMPIO_MIN_S - 0.1:
        return False                                 # (2812) ni la cabeza ni la cola dan ya para un plano: no se pregunta más
    se_ve = fresco._como_se_ve(it, a, l)             # (2600)
    for _lado in range(2 if ya else 1):
        # (2812) solo por el lado que más limpio promete; si ahí también hay algo malo, por el otro
        x0, x1 = (a, a + l) if not ya else (a, ya[0]) if ya[0] - a > a + l - ya[-1] else (ya[-1], a + l)
        fresco.mirar_juntos([(se_ve, t) for t in _cada_tanto(a, l) if x0 <= t <= x1])
        ya = fresco.malos_en(it, a, l) if ya else ()
    al_final, nl = False, 0
    for _vez in range(3):
        malos = fresco.malos_en(it, a, l)
        if not malos:
            return False                             # lo malo no lo dice el juez de cuadros: no se sabe dónde cortar
        cabeza = malos[0] - PARTIR_MARGEN_S - a        # lo limpio del principio
        cola = a + l - (malos[-1] + PARTIR_MARGEN_S)   # lo limpio del final
        al_final = cola >= cabeza
        # lo malo aparte nunca es más corto que un plano: si hace falta, se lleva algo de lo limpio (así un instante
        # malo a media toma acaba, a la segunda vez, entre dos trozos limpios de la misma toma)
        nl = min(int(max(cabeza, cola) * fps_f), n - int(PARTIR_RESTO_MIN_S * fps_f))
        if nl < int(PARTIR_LIMPIO_MIN_S * fps_f):
            return False
        x = a + (n - nl) / fps_f if al_final else a
        ok = fresco.tramo(it, x, nl / fps_f)
        if ok is None:
            return False
        if ok:
            if veredicto(plan, it, x, nl / fps_f)["malo"]:
                return False                         # los otros jueces tampoco quieren esa punta
            break
    else:
        return False
    antes = g["_estado_plan"](plan)
    xs = a + (n - nl) / fps_f if al_final else a     # la punta limpia
    xr = a if al_final else a + nl / fps_f           # lo demás
    try:
        _soltar(plan, it, a, l)
        buena, resto = dict(p), dict(p)
        for pieza, x0, n0 in ((buena, xs, nl), (resto, xr, n - nl)):
            q = plan._pieza(it, x0, n0)
            pieza.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
            pieza["dur_f"] = n0
            pieza["juez_partes"] = int(p.get("juez_partes") or 0) + 1
            pieza.pop("juez", None)
    except Exception:
        g["_estado_plan"](plan, antes)
        return False
    # lo que el juez de cuadros recuerda como malo es ya solo lo demás: la punta limpia se juzga por sí misma
    ruta = it["ruta"]
    m = next((mm for x0, x1, mm in fresco.malas.get(ruta, ()) if abs(x0 - a) < 0.05 and abs(x1 - (a + l)) < 0.05), "")
    fresco.malas[ruta] = [e for e in fresco.malas.get(ruta, ()) if not (abs(e[0] - a) < 0.05 and abs(e[1] - (a + l)) < 0.05)]
    if m:
        fresco.malas[ruta].append((xr, xr + (n - nl) / fps_f, m))
    piezas[k:k + 1] = [resto, buena] if al_final else [buena, resto]
    return True


def _juntar_partes(plan, piezas, fps, g):
    """(mejora 2537) Las dos partes de un plano partido que siguen una detrás de la otra y de corrido en su toma (a lo
    malo no se le encontró recambio) vuelven a ser UN plano: ni un corte de más ni un uso de más de la toma. Devuelve
    cuántos juntó."""
    fps_f = float(fps)
    n = k = 0
    while k + 1 < len(piezas):
        p, q = piezas[k], piezas[k + 1]
        if (p.get("juez_partes") and q.get("juez_partes") and _se_juzga(p) and _se_juzga(q)
                and p["item"]["ruta"] == q["item"]["ruta"] and not (p.get("vel") or q.get("vel"))
                and not (p.get("juez_cambio") or q.get("juez_cambio") or p.get("juez_crece") or q.get("juez_crece"))
                and abs(float(p["ini"]) + p["dur_f"] / fps_f - float(q["ini"])) < 1.5 / fps_f):
            antes = g["_estado_plan"](plan)
            try:
                it = p["item"]
                _soltar(plan, it, float(p["ini"]), p["dur_f"] / fps_f)
                _soltar(plan, it, float(q["ini"]), q["dur_f"] / fps_f)
                x = plan._pieza(it, float(p["ini"]), p["dur_f"] + q["dur_f"])
                una = dict(p)
                una.update({kk: x[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
                una["dur_f"] = p["dur_f"] + q["dur_f"]
                una["juez_partes"] = max(int(p.get("juez_partes") or 0), int(q.get("juez_partes") or 0))
                m = p.get("juez") or q.get("juez")
                una.pop("juez", None)
                if m:
                    una["juez"] = m
                piezas[k:k + 2] = [una]
                n += 1
                continue                             # la junta puede seguir con la parte siguiente
            except Exception:
                g["_estado_plan"](plan, antes)
        k += 1
    return n


DRON_TAPA_MIN_S = 3.0         # (2537) un plano de dron que tapa lo malo dura esto o más


def _gravedad(fresco, p, fps):
    """Qué tan malo es un plano que se queda (menor = peor): la nota media de lo que el juez de cuadros recuerda de
    su trozo; sin nada mirado, 10."""
    try:
        import nota_plan
        a, l = nota_plan.ventana(p, fps)
        notas = [nota for t, nota, _m in fresco._de_memoria(p["item"]) if a - 0.05 <= t <= a + l + 0.05]
        return sum(notas) / float(len(notas)) if notas else 10.0
    except Exception:
        return 10.0


def _con_dron(plan, piezas, k, fps, g, fresco):
    """(22-dic, mejora 2537; VISTO en el de 30 min del XV 13-dic: los 14,5 s del brazo del fotógrafo en la ceremonia
    no tenían otro trozo, ni vecino, ni foto, y el dron de esa ceremonia tenía 11 y 12 s libres) Último recurso antes
    de dejar un plano malo a la vista: lo tapa el DRON de ese mismo momento, que es lo que haría un editor. Un trozo
    del largo del plano; si no lo hay y el plano es lo malo de uno partido, dos mitades, una a cada lado de su parte
    limpia (así no van seguidos dos trozos del mismo vuelo). Devuelve cuántos planos de dron entraron (0 = nada)."""
    p = piezas[k]
    it = p.get("item") or {}
    if (fresco is None or p.get("tipo") != "video" or it.get("tipo") != "video" or p.get("vel")
            or p.get("ini_exacto") or p.get("fiesta_ritmo") or _fijo(p)
            or str(g.get("FORMATO") or "horizontal") != "horizontal"):
        return 0
    fps_f = float(fps)
    n = int(p["dur_f"])
    corto = int(DRON_TAPA_MIN_S * fps_f)
    if n < corto:
        return 0
    nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco, True)
    if nueva is not None:
        nueva["juez_dron"] = True
        piezas[k] = nueva
        return 1
    if not p.get("juez_partes") or n < 2 * corto:
        return 0
    a = float(p.get("ini") or 0.0)

    def hermana(j):                                  # la parte limpia del mismo plano, pegada a esta
        if not 0 <= j < len(piezas):
            return False
        q = piezas[j]
        if not (q.get("juez_partes") and _se_juzga(q) and not _fijo(q) and q["item"]["ruta"] == it["ruta"]) \
                or q.get("juez") or q.get("juez_cambio") or q.get("vel"):
            return False
        qa, qb = float(q.get("ini") or 0.0), float(q.get("ini") or 0.0) + q["dur_f"] / fps_f
        return abs(a + n / fps_f - qa) < 1.5 / fps_f if j > k else abs(qb - a) < 1.5 / fps_f

    j = k + 1 if hermana(k + 1) else k - 1 if hermana(k - 1) else None
    if j is None:
        return 0
    antes = g["_estado_plan"](plan)
    copia = list(piezas)
    try:
        n1 = n // 2
        _soltar(plan, it, a, n / fps_f)
        mitades = []
        for x0, n0 in ((a, n1), (a + n1 / fps_f, n - n1)):
            q = plan._pieza(it, x0, n0)
            h = dict(p)
            h.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
            h["dur_f"] = n0
            mitades.append(h)
        i0 = min(j, k)
        piezas[i0:i0 + 2] = [mitades[0], piezas[j], mitades[1]]
        for i in (i0, i0 + 2):
            nueva = _otro_que_pase(plan, piezas, i, fps, g, fresco, True)
            if nueva is None:
                raise ValueError("sin dron para las dos mitades")
            nueva["juez_dron"] = True
            piezas[i] = nueva
        return 2
    except Exception:
        g["_estado_plan"](plan, antes)
        piezas[:] = copia
        return 0


def _hora_de(p):
    """La hora del reloj de un plano (o de un item): datetime o None."""
    import datetime
    h = p.get("orden")
    if isinstance(h, datetime.datetime):
        return h
    it = p.get("item") or p
    try:
        return datetime.datetime.fromisoformat(it["hora"]) + datetime.timedelta(seconds=float(p.get("ini") or 0.0))
    except Exception:
        return None


def _fotos_de_su_hora(plan, p, mom, fps):
    """(2538) Las fotos libres del momento MÁS CERCANAS en el reloj al plano que se quita, en orden del día: las
    justas para llenarlo y dos de más (para que «con gente» y la nitidez sigan pudiendo elegir). [] si no se sabe la
    hora o no hay bastantes."""
    cuando = _hora_de(p)
    if cuando is None:
        return []
    try:
        hi = float(getattr(type(plan)._rellenar_fotos, "__globals__", {}).get("FOTO_RELLENO_S", (3.0, 4.5))[1])
    except Exception:
        hi = 4.5
    hacen_falta = max(1, int(math.ceil(p["dur_f"] / max(1.0, hi * float(fps)))))
    libres = []
    for f in plan.fotos:
        if f.get("ruta") in plan.fotos_usadas or (mom and f.get("momento") != mom):
            continue
        if f.get("quemado", 0.0) >= 0.12:
            continue
        h = _hora_de({"item": f})
        if h is None:
            continue
        libres.append((abs((h - cuando).total_seconds()), len(libres), f))
    if len(libres) < hacen_falta:
        return []
    libres.sort(key=lambda x: x[:2])
    cerca = libres[:hacen_falta + 2]
    cerca.sort(key=lambda x: x[1])               # otra vez en el orden del día
    return [x[2] for x in cerca]


def _con_foto(plan, piezas, k, fps):
    """Una foto (o dos) del momento en el sitio del plano k, donde la versión lleva fotos. True si entró.
    (2538, VISTO en el 30 min del XV 13-dic: el primer plano de la fiesta se cambió por 3 fotos repartidas por TODA
    la fiesta y el pastel salía antes del vals) primero las fotos de la hora del plano que se quita."""
    p = piezas[k]
    try:
        if not plan.es_largo() or plan.sin_fotos():
            return False
        mom = p.get("momento") or (p.get("item") or {}).get("momento")
        fotos, falta = [], True
        cerca = _fotos_de_su_hora(plan, p, mom, fps) if _activa(2538) else []
        if cerca:
            todas = plan.fotos
            plan.fotos = cerca
            try:
                falta = bool(plan._rellenar_fotos([p["dur_f"]], fotos, [mom] if mom else None)) or not fotos
            finally:
                plan.fotos = todas
            if falta:                            # con las de su hora no llenó: se devuelven y se prueba con todas
                for f in fotos:
                    plan.fotos_usadas.discard(f["item"]["ruta"])
                fotos = []
        if falta and (plan._rellenar_fotos([p["dur_f"]], fotos, [mom] if mom else None) or not fotos):
            for f in fotos:                      # no cupo entera: se devuelven
                plan.fotos_usadas.discard(f["item"]["ruta"])
            return False
    except Exception:
        return False
    it = p["item"]
    _soltar(plan, it, float(p.get("ini") or 0.0), p["dur_f"] / float(fps) * float(p.get("vel") or 1.0))
    for f in fotos:
        f["juez_foto"] = True
        if p.get("fiesta_ritmo"):
            f["fiesta_ritmo"] = True
    piezas[k:k + 1] = fotos
    return True


def _apoyos(plan, p, fps, g, r, pos_f):
    """Las tomas de apoyo y los parches que van ENCIMA de un momento en vivo también se ven: cada uno se juzga; el malo
    se cambia por otro trozo limpio de su momento; si no hay, se quita cuando lo de debajo está bien, o queda anotado."""
    cortes = p.get("cortes_vivo")
    if not cortes:
        return
    fps_f = float(fps)
    it = p.get("item") or {}
    a = float(p.get("ini") or 0.0)
    fuera = {(q.get("item") or {}).get("ruta") for _o, q in cortes} | {it.get("ruta")}
    nuevos = []
    for n, (o, q) in enumerate(cortes):
        v = juzgar(plan, q, fps)
        if v is None or not v["malo"]:
            nuevos.append((o, q))
            continue
        r["vistos"] += 1
        r["malos"] += 1
        r["motivos"][(v["seguros"] or v["dudas"])[0][1]] += 1
        nueva = _otro_trozo(plan, [q], 0, fps, g, fuera)
        if nueva is not None:
            nuevos.append((o, nueva))
            fuera.add(nueva["item"]["ruta"])
            r["cambiados"] += 1
            continue
        debajo = veredicto(plan, it, a + o / fps_f, q["dur_f"] / fps_f) if _se_juzga(p) else None
        if debajo is not None and debajo["limpio"] and not (n == 0 and p.get("abre_con_apoyo")):
            _soltar(plan, q["item"], float(q.get("ini") or 0.0), q["dur_f"] / fps_f)
            r["quitados"] = r.get("quitados", 0) + 1
            continue                             # lo de debajo se ve bien: mejor sin ese apoyo
        q["juez"] = _texto(v)
        r["quedan"].append(((pos_f + o) / fps_f, q["item"], q["juez"]))
        nuevos.append((o, q))
    if len(nuevos) != len(cortes) or any(x[1] is not y[1] for x, y in zip(nuevos, cortes)):
        p["cortes_vivo"] = nuevos
        if "parches_vivo" in p:
            p["parches_vivo"] = sum(1 for _o, q in nuevos if q.get("parche_vivo"))


FOTOS_OTRA_VEZ = 4               # (2888) las veces que se mira lo que entra en el sitio de una foto mala
FOTO_FLOJA, FOTO_GANA = 6, 2     # (2920) con esa nota o menos se cambia por otra que tenga tanto más…
FOTO_RATO_S = 900.0              # …de su mismo rato
FOTO_PRUEBAS = 2                 # …de las tantas más cercanas en hora
FOTO_FLOJAS_MIRA = 16            # …y mirando de nuevo tantas por plan como mucho
FOTO_BLOQUE_S = 120.0            # la mala de un bloque (el vals en fotos), por otra a esto o menos
FOTO_ORDEN_S = 60.0              # lo que la que entra puede salirse de entre sus vecinas (o lo que ya se salía la que se va)
FOTOS_SIN_CARA = 2               # (2920) fotos seguidas sin una cara (el pastel, los zapatos), como mucho


def _marcas_foto(d):
    """(2920) Lo que la IA contesta de una foto y, sin hacerla mala, la deja en floja: de espaldas, algo que tapa un poco, o una
    persona a la que no se le ve la cara. «persona»: el sujeto lo es (y si el análisis tampoco le midió cara, floja: _nota_foto)."""
    persona = str(d.get("sujeto") or "") not in ("lugar", "detalle", "nadie")
    return [m for m, si in (("espaldas", d.get("de_espaldas") is True), ("tapa", str(d.get("primer_plano")) == "poco"),
                            ("sin cara", persona and d.get("cara_visible") is False), ("persona", persona)) if si]


def _nota_foto(it):
    """(2920) La nota del juez a esa foto como se ve en el video (o entera, si solo la vio así); None si no la ha mirado. Con una de
    sus marcas (_marcas_foto) no pasa de floja: la novia sin ojos (F356) y el plato en su cara (F391) llevaban un 8. MEDIDO en las
    130: con ellas ninguna de las 20 malas queda sin señalar (17 fuera, 3 flojas), y de las 66 buenas, 6 flojas, que solo se cambian
    si hay otra mejor de su rato."""
    v = _lo_visto(it) or _fotos_vistas().get(_clave_foto(it))
    if not v:
        return None
    m = v[3:]
    floja = "espaldas" in m or "tapa" in m or "sin cara" in m or ("persona" in m and _sin_cara(it))
    return min(v[0], FOTO_FLOJA) if floja else v[0]


def _sin_cara(it):
    """(2920) Una foto de un detalle, o donde no se le ve la cara a nadie: lo sabe el análisis."""
    return str((it.get("der") or {}).get("gente") or "") in ("nadie", "sin cara")


def fotos_al_dia(zonas, plan, g, log=None):
    """(24-dic, mejora 2888) Lo último del plan de un largo: el juez mira todas sus fotos —también las que tapan un momento en vivo
    y las que pusieron los pasos de después de su revisión: en el armado de prueba de la boda 62 eran 27 de 78— y la mala deja su
    sitio a la buena de su momento más cercana en hora que no salga ya. -> (cambiadas, las malas que se quedan). Sin motores, con
    lo que recuerda.
    (2920) Las mira como se ven en el video (foto_mala, en_video); luego la floja se cambia si hay una claramente mejor de su mismo
    rato, y no van más de FOTOS_SIN_CARA seguidas sin una cara (VISTO ahí mismo, 27:36: 27 s con cuatro fotos del pastel solo). La
    que entra por gusto no desordena el día (en_orden) ni se lleva un paso que solo enseñaba la que sale (guarda); por una mala, si
    hay de cuál escoger. MEDIDO en el de 30 min: sin eso, 10 fotos fuera de su hora; con eso, 3 (sin la 2920, 4)."""
    if not _activa(2888):
        return 0, 0
    fotos = [q for _n, _z0, _z1, ps in zonas for p in ps for q in [p] + [c for _o, c in p.get("cortes_vivo") or []]
             if q.get("tipo") == "foto" and (q.get("item") or {}).get("ruta")
             and not (q.get("final") or q.get("heroe") or q.get("intro"))]
    if not fotos or (SOLO_MIRA[0] and _activa(2920)):
        # (2920; MEDIDO en la boda 62: 226 fotos miradas para un video que lleva 71) mientras el plan aún cambia de una vuelta a
        # otra (2813) no se miran: sus fotos también cambian
        return 0, 0
    fresco = _Fresco(log, bool(g.get("DRY_RUN")) and not (os.environ.get("TRAILER_JUEZ_CUADROS") == "1" and g.get("SOLO")))
    hora, otro_momento = g["_hora"], g["_foto_de_otro_momento"]
    import nota_plan
    cambiadas, estaban = set(), {q["item"]["ruta"] for q in fotos}
    # (25-dic, mejora 2955) las de un momento que solo tiene fotos (el vals): {momento: ([planos], lo nítidas que son)}
    bloques = {}
    for q in fotos if _activa(2955) else ():
        if q.get("bloque_clave"):
            bloques.setdefault(q["bloque_clave"], []).append(q)
    nitidas = {c: sorted(float(q["item"].get("nitidez") or 0.0) for q in qs)[len(qs) // 2] for c, qs in bloques.items()}

    def movida(q, f):
        """¿La foto f salió movida para el bloque de q? (VISTO en el vals de la boda 62: tres así entraban por las tapadas)"""
        return f.get("nitidez") is not None and float(f["nitidez"]) < g["BLOQUE_NITIDEZ"] * nitidas.get(q.get("bloque_clave"), 0.0)

    def de_su_lado(it, f):
        """(27-dic, mejora 3103; VISTO en seco en el de 15 min de la boda 62: a la foto del brindis, en plena canción de fiesta, la cambiaba por una de la
        bendición en la casa, que también es de FIESTA) Lo de antes de la fiesta con lo de antes, y nadie bebiendo de la botella."""
        if not _activa(3103):
            return True
        try:
            import largos_vivos as lv
            return lv.de_antes(it) == lv.de_antes(f) and (lv.bebe(it) or not lv.bebe(f))
        except Exception:
            return True

    def libres(q, vale=None):
        """[(segundos que las separan, foto)] las buenas de su momento que no salen ya, la más cercana en hora primero."""
        it, puestas = q["item"], {x["item"]["ruta"] for x in fotos}
        mom = q.get("momento") or it.get("momento")
        try:
            h = hora(it)
            return sorted(((abs((hora(f) - h).total_seconds()), f) for f in plan.fotos_evento
                           if f.get("momento") == mom and f["ruta"] not in puestas and f.get("quemado", 0.0) < 0.12
                           and f.get("brillo", 0.5) >= g["BRILLO_MIN_INTRO"] and (vale is None or vale(f))
                           and not foto_mala(f, True) and not otro_momento(f, [mom]) and de_su_lado(it, f)), key=lambda x: x[0])
        except Exception:
            return []

    fila = [p for _n, _z0, _z1, ps in zonas for p in ps]
    sitio = {id(p): k for k, p in enumerate(fila)}
    vivo = {id(c): p for p in fila for _o, c in p.get("cortes_vivo") or []}
    suyas = {id(q) for q in fotos if not q.get("bloque_clave")}
    tramo = {}                       # la foto -> (las seguidas con ella, el plano de antes de todas y el de después, en su capítulo)
    for _n, _z0, _z1, ps in zonas:
        k = 0
        while k < len(ps):
            j = k + 1
            while id(ps[k]) in suyas and j < len(ps) and id(ps[j]) in suyas and ps[j].get("momento") == ps[k].get("momento"):
                j += 1
            tramo.update((id(p), (ps[k:j], ps[k - 1] if k else None, ps[j] if j < len(ps) else None)) for p in ps[k:j])
            k = j

    def cuando(p, mas=0.0):
        try:
            return hora(p["item"], 0.0 if p.get("tipo") == "foto" else float(p.get("ini") or 0.0) + mas)
        except Exception:
            return None

    def fuera_de_hora(q, f):
        """(2920) Los segundos que la foto f se sale de su sitio (0: en su hora): de entre el plano de antes y el de después de las
        seguidas con q —entre ellas van luego por su hora: a_su_hora— o, si tapa un momento en vivo, de ese momento. VISTO: los papás
        del novio, ya en la iglesia, entre las fotos de ella en su casa."""
        v = vivo.get(id(q))
        if v:
            a, b = cuando(v), cuando(v, float(v.get("dur_f") or 0) / float(g.get("FPS") or 24.0))
        else:
            a, b = map(cuando, tramo[id(q)][1:])
        if a and b and a > b:
            b = None                 # lo que sigue es de otra hora (los bailes del final): manda lo de antes
        h = hora(f)
        return max((a - h).total_seconds() if a else 0.0, (h - b).total_seconds() if b else 0.0, 0.0)

    def a_su_hora():
        """(2920) Las fotos seguidas donde se cambió alguna, por su hora. VISTO: el novio andando por el pasillo y, después, en la puerta."""
        for t in {id(x[0][0]): x[0] for x in tramo.values()}.values():
            if len(t) > 1 and any(id(q) in cambiadas for q in t):
                try:
                    van = sorted((q["item"] for q in t), key=hora)
                except Exception:
                    continue
                for q, f in zip(t, van):
                    if q["item"] is not f:
                        pon(q, f, False)

    def igual(q):
        """foto -> ¿se ve como uno de los planos de al lado de q? (como en los recambios de video: 2607)"""
        lados = _huellas_al_lado(plan, fila, sitio[id(q)]) if id(q) in sitio else ([], [])
        return lambda f: _se_ve_igual(plan, f, 0.0, 0.0, lados, g)

    def en_orden(q, f):
        """¿No queda más fuera de su hora que la que sale? (FOTO_ORDEN_S de margen)"""
        return fuera_de_hora(q, f) <= max(FOTO_ORDEN_S, fuera_de_hora(q, q["item"]))

    def ensena(p):
        """{los pasos del día (el vals, la hora loca…: nota_plan) que enseña esa pieza}"""
        it, a = p.get("item") or {}, float(p.get("ini") or 0.0)
        b = a + float(p.get("dur_f") or 0) / float(g.get("FPS") or 24.0)
        return {k for t, k in nota_plan.claves_de(it) if it.get("tipo") == "foto" or a - 0.5 <= t <= b + 0.5}

    def guarda(q, f):
        """(2920) ¿La que entra enseña también los pasos del día que en todo el video solo enseña la que sale? VISTO: por gusto se iba
        la única de la hora loca, que la 2511 acababa de poner."""
        suyos = ensena(q)
        return not suyos or not (suyos - ensena({"item": f}) - {k for p in fila if p is not q for k in ensena(p)})

    def pon(q, f, nueva=True):
        q.update(item=f, orden=hora(f), hash=int(f["dhash"], 16) if f.get("dhash") else None)
        if nueva:
            plan.fotos_usadas.add(f["ruta"])
            cambiadas.add(id(q))

    def sin_malas():
        for _vez in range(FOTOS_OTRA_VEZ):
            fresco.mirar_fotos([q["item"] for q in fotos])
            malas = [q for q in fotos if foto_mala(q["item"], True) and (_activa(2920) or not q.get("bloque_clave"))]
            antes = len(cambiadas)
            for q in malas:
                # (2920) la de un bloque (el vals en fotos), solo por otra de ese mismo rato: si no, rompe el momento; y antes que
                # la más cercana, una que no desordene el día, ni se sepa floja, ni se vea como las de al lado
                van = [(s, f) for s, f in libres(q) if not q.get("bloque_clave") or (s <= FOTO_BLOQUE_S and not movida(q, f))]
                if _activa(2920):
                    repite = igual(q)
                    van.sort(key=lambda x: (not guarda(q, x[1]), not en_orden(q, x[1]),
                                            x[0] > FOTO_RATO_S or (_nota_foto(x[1]) or 10) <= FOTO_FLOJA, repite(x[1]), x[0]))
                if van:
                    pon(q, van[0][1])
            if len(cambiadas) == antes and not malas:
                break
    sin_malas()
    if _activa(2920):
        n0 = len(cambiadas)
        # lo flojo, por algo mejor de su mismo rato: con cientos de fotos, un 6 no hace falta. La peor y la más larga primero; si
        # ya se sabe de una que valga, sin mirar nada; si no, las más cercanas que nadie ha mirado
        flojas = [(_nota_foto(q["item"]), -int(q.get("dur_f") or 0), k, q) for k, q in enumerate(fotos)
                  if not q.get("bloque_clave") and not foto_mala(q["item"], True)]
        flojas = sorted(x for x in flojas if x[0] is not None and x[0] <= FOTO_FLOJA)

        def mejores(q, n, sin_ver):
            """[foto] de su rato con FOTO_GANA puntos más, la más cercana primero; sin_ver: también las que nadie ha mirado."""
            repite = igual(q)
            ya = repite(q["item"])                   # la que sale ya se veía como las de al lado: no empeora
            return [f for s, f in libres(q, lambda f: (_nota_foto(f) or (10 if sin_ver else 0)) >= n + FOTO_GANA)
                    if s <= FOTO_RATO_S and en_orden(q, f) and guarda(q, f) and (ya or not repite(f))]
        mirar = {}
        for n, _d, _k, q in flojas:
            van = mejores(q, n, True)
            if len(mirar) < FOTO_FLOJAS_MIRA and not any(_nota_foto(f) is not None for f in van):
                mirar.update((f["ruta"], f) for f in [f for f in van if f["ruta"] not in mirar][:FOTO_PRUEBAS])
        fresco.mirar_fotos(list(mirar.values()))
        for n, _d, _k, q in flojas:
            f = next(iter(mejores(q, n, False)), None)
            if f is not None:
                pon(q, f)

        def una_con_cara():
            """De más de FOTOS_SIN_CARA seguidas sin una cara cede la última o, si no puede (la única que cuenta ese paso), una de
            antes. ¿Cambió alguna?"""
            for _n, _z0, _z1, ps in zonas:
                seguidas = []
                for p in ps:
                    seguidas = seguidas + [p] if p.get("tipo") == "foto" and _sin_cara(p.get("item") or {}) else []
                    for q in [q for q in reversed(seguidas) if id(q) in suyas] if len(seguidas) > FOTOS_SIN_CARA else ():
                        van = [f for _s, f in libres(q, lambda f: not _sin_cara(f)) if en_orden(q, f) and guarda(q, f)][:FOTO_PRUEBAS]
                        fresco.mirar_fotos(van)
                        f = next((f for f in van if not foto_mala(f, True)), None)
                        if f is not None:
                            pon(q, f)
                            return True
            return False
        for _vez in fotos:                       # de una en una: al ponerse por su hora pueden volver a juntarse tres
            a_su_hora()
            if not una_con_cara():
                break
        if len(cambiadas) > n0:
            sin_malas()
        a_su_hora()
    for clave, suyos in bloques.items():         # (2955) la mala que no tuvo recambio se va y las de su lado duran lo suyo; y en su orden
        for q in [q for q in suyos if foto_mala(q["item"], True)]:
            ps = next((ps for _n, _z0, _z1, ps in zonas if any(p is q for p in ps)), None)
            k = next((k for k, p in enumerate(ps or ()) if p is q), None)
            lados = [ps[j] for j in (k - 1, k + 1) if 0 <= j < len(ps) and any(ps[j] is p for p in suyos)] if k is not None else []
            if not lados or len(suyos) < 3:
                continue
            otra = min(lados, key=lambda p: p["dur_f"])
            otra["dur_f"] += q["dur_f"]
            if q.get("clave_vivo"):              # el título va en la primera
                otra["clave_vivo"] = q["clave_vivo"]
            ps.pop(k)
            suyos[:] = [p for p in suyos if p is not q]
            fotos[:] = [p for p in fotos if p is not q]
        try:
            van = sorted((p["item"] for p in suyos), key=hora)
        except Exception:
            continue
        for p, f in zip(suyos, van):
            if p["item"] is not f:
                pon(p, f, False)
    return len({q["item"]["ruta"] for q in fotos} - estaban), sum(1 for q in fotos if foto_mala(q["item"], True))


def repasar(zonas, plan, fps, g, log=None):
    """El repaso del juez sobre el plan de UNA versión (zonas = [(nombre, z0, z1, piezas)]; las piezas se cambian en su
    sitio). Devuelve {"vistos", "malos", "cambiados", "crecidos", "fotos", "quedan": [(seg en la línea, toma, motivo)],
    "vivos": n, "vivos_s": s, "frescos": n}."""
    r = {"vistos": 0, "malos": 0, "cambiados": 0, "crecidos": 0, "fotos": 0, "quitados": 0, "quedan": [], "vivos": 0,
         "vivos_s": 0.0,
         "frescos": 0, "motivos": collections.Counter()}
    # (2527) un plan que NO se arma (el previo de las plantillas, el adelantado: DRY_RUN) no enciende los motores del
    # juez: lo medido y su memoria. TRAILER_JUEZ_CUADROS=1 los enciende en seco para la versión pedida (SOLO)
    fresco = _Fresco(log, bool(g.get("DRY_RUN")) and not (os.environ.get("TRAILER_JUEZ_CUADROS") == "1"
                                                         and g.get("SOLO")))
    fresco.estricto = True                           # (2537) aquí vale toda la memoria del juez de cuadros
    # (23-dic, mejora 2714; VISTO en el vertical de 1 min del XV 19-dic: la que la abraza, de espaldas y tapándola, 1,8 s,
    # con un 4 en medio que ninguno de los segundos de muestra tocaba) en 1 y 3 min hay de sobra donde elegir
    fresco.fino = not plan.es_largo() and _activa(2714)
    if g.get("VERTICAL"):                            # (2600) en 9:16 mira la franja que se va a ver, no la toma entera
        fresco.se_ve(True, getattr(plan, "items", None) or list(plan.vids) + list(getattr(plan, "fotos_todas", ())),
                     g.get("TIPO_EVENTO"))
    fps_f = float(fps)

    def dicho(piezas, k, z0, p, motivo, como, entra=None):
        """(2621) el cambio, para la página del armado (solo de lo que se arma de verdad)."""
        # (23-dic, mejora 2825) y al mirar antes de armar, que es donde pasa casi todo su tiempo (68 min en la boda 62 sin un
        # solo cambio a la vista); cada cambio sale una vez aunque el plan se repita (datos_armado._ult_cambio)
        if not g.get("DRY_RUN") or (DICE[0] is not None and _activa(2825)):
            cambia(DICE[0] or log, getattr(plan, "sufijo", ""), (z0 + sum(x["dur_f"] for x in piezas[:k])) / fps_f, p.get("item"),
                   p.get("ini"), motivo, (entra or {}).get("item"), (entra or {}).get("ini"), como)
    try:
        if fresco.todo and _activa(2527):            # los cuadros de todo el plan, de 4 en 4 y antes de recorrerlo
            import nota_plan
            antes, dudosos = [], []
            for _nombre, _z0, _z1, piezas in zonas:
                for p in piezas:
                    if _se_juzga(p) and not _fijo(p):
                        a_p, l_p = nota_plan.ventana(p, fps)
                        v_p = veredicto(plan, p["item"], a_p, l_p, _tapado(p, fps))
                        if not v_p["malo"]:
                            antes.append((p["item"], a_p, l_p))
                            if hay_duda(v_p):
                                dudosos.append(antes[-1])
            fresco.adelantar(antes, dudosos)
            if SOLO_MIRA[0]:                         # (2813) el plan se rehace con lo visto: los recambios, al final
                return r
        for _nombre, z0, _z1, piezas in zonas:
            k = 0
            dejados = []                             # (2537) los que se quedan en esta zona: [(plano, su aviso)]
            while k < len(piezas):
                p = piezas[k]
                _apoyos(plan, p, fps, g, r, z0 + sum(x["dur_f"] for x in piezas[:k]))
                v = juzgar(plan, p, fps, None if _fijo(p) and not (p.get("final") and fresco.linea) else fresco)
                if v is None:
                    k += 1
                    continue
                r["vistos"] += 1
                if not v["malo"]:
                    p.pop("juez", None)
                    k += 1
                    continue
                motivo = _texto(v)
                if p.get("final") and fresco.linea:      # (2600) el cierre lo eligió OjoLento con la toma entera
                    p["juez"] = motivo
                    r["malos"] += 1
                    r["quedan"].append(((z0 + sum(x["dur_f"] for x in piezas[:k])) / fps_f, p["item"], motivo))
                    dicho(piezas, k, z0, p, motivo, "queda")
                    k += 1
                    continue
                if _fijo(p):                     # entero y con su sonido: lo malo ya va tapado donde se puede
                    if p.get("en_vivo"):         # (Planificador._tapar_vivo); lo que queda a la vista se cuenta
                        tap = sum(y - x for x, y in _tapado(p, fps))
                        r["vivos"] += 1
                        r["vivos_s"] += max(0.0, p["dur_f"] / fps_f - tap) * v["parte"]
                    k += 1
                    continue
                tal_cual = (g["_estado_plan"](plan), dict(p)) if p.get("apoyo_largo") and _activa(2719) else None
                _ya_no_en_vivo(plan, p, fps)
                if not p.get("juez_partes"):         # (2537) las dos partes de un plano partido ya se contaron
                    r["malos"] += 1
                    r["motivos"][(v["seguros"] or v["dudas"])[0][1]] += 1
                nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco)
                if nueva is not None:
                    piezas[k] = nueva
                    r["cambiados"] += 1
                    dicho(piezas, k, z0, p, motivo,
                          "trozo" if nueva["item"].get("ruta") == p["item"].get("ruta") else "toma", nueva)
                    k += 1
                    continue
                if _crece(plan, piezas, k, fps, g, False, fresco):
                    r["crecidos"] += 1
                    dicho(piezas, k, z0, p, motivo, "crece", piezas[k - 1])
                    continue                     # k ya es el siguiente
                if _crece(plan, piezas, k, fps, g, True, fresco):
                    r["crecidos"] += 1
                    dicho(piezas, k, z0, p, motivo, "crece", piezas[k])
                    continue
                if _activa(2537) and _correr(plan, piezas, k, fps, g, fresco):
                    r["corridos"] = r.get("corridos", 0) + 1
                    dicho(piezas, k, z0, p, motivo, "corrido", piezas[k])
                    k += 1
                    continue
                if _activa(2537) and _partir(plan, piezas, k, fps, g, fresco):
                    r["partidos"] = r.get("partidos", 0) + 1
                    continue                     # k es ahora una de sus dos partes: se vuelve a juzgar, ya más corta
                n_antes = len(piezas)
                if _con_foto(plan, piezas, k, fps):
                    r["fotos"] += 1
                    dicho(piezas, k, z0, p, motivo, "foto", piezas[k])
                    k += 1 + len(piezas) - n_antes
                    continue
                como = None
                if _activa(2665):
                    como = _antes_que_dejarlo(plan, piezas, k, z0, fps, g, fresco)
                    if not como and plan.es_largo() and _activa(2757):
                        antes = g["_estado_plan"](plan)
                        _solo_capitulos(zonas, plan, fps)
                        nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco)
                        if nueva is not None:
                            piezas[k], como = nueva, "toma"
                        else:
                            como = _antes_que_dejarlo(plan, piezas, k, z0, fps, g, fresco)
                        if not como and _en_dos(plan, piezas, k, z0, fps, g, fresco):
                            r["cambiados"] += 1
                            for i in (k, k + 1):
                                dicho(piezas, i, z0, p, motivo, "toma", piezas[i])
                            k += 2
                            continue
                        if not como:
                            g["_estado_plan"](plan, antes)
                if como:
                    r["crecidos" if como == "crece" else "cambiados"] += 1
                    k = min(k, len(piezas) - 1)
                    dicho(piezas, k, z0, p, motivo, como, piezas[k])
                    k += como == "toma"
                    continue
                if tal_cual is not None:             # (2719) nada lo cambia: con lo que lo tapaba, como estaba
                    g["_estado_plan"](plan, tal_cual[0])
                    p.clear()
                    p.update(tal_cual[1])
                p["juez"] = motivo
                pos = z0 + sum(x["dur_f"] for x in piezas[:k])
                r["quedan"].append((pos / fps_f, p["item"], motivo))
                dejados.append((p, r["quedan"][-1]))
                k += 1
            if dejados and _activa(2537):            # lo peor primero: el dron de un momento no da para todos
                for p, aviso in sorted(dejados, key=lambda d: (_gravedad(fresco, d[0], fps), -d[0]["dur_f"])):
                    k = next((i for i, x in enumerate(piezas) if x is p), None)
                    if k is None:
                        continue
                    entran = _con_dron(plan, piezas, k, fps, g, fresco)
                    k = min(k, len(piezas) - 1)
                    dicho(piezas, k, z0, p, p.get("juez"), "dron" if entran else "queda", piezas[k] if entran else None)
                    if entran:
                        r["dron"] = r.get("dron", 0) + 1
                        r["quedan"] = [e for e in r["quedan"] if e is not aviso]
            if r.get("partidos"):                    # (2537) lo partido que se quedó como estaba, otra vez un plano
                r["partidos"] = max(0, r["partidos"] - _juntar_partes(plan, piezas, fps, g))
        if _activa(2531):
            try:
                r["seguidos"] = _sin_seguidos(zonas, plan, fps, g, fresco)
            except Exception:
                r["seguidos"] = 0
        if fresco.todo and _activa(2603):
            try:
                _mejora_flojos(zonas, plan, fps, g, fresco, r, dicho)
            except Exception:
                pass
        if fresco.todo and fresco.fino and _activa(2751):
            try:
                _lo_mejor_de_su_rato(zonas, plan, fps, g, fresco, r, dicho, log)
            except Exception:
                pass
        if fresco.todo and fresco.fino and _activa(2807):
            try:
                _dos_veces_igual(zonas, plan, fps, g, fresco, r, dicho)
            except Exception:
                pass
        if fresco.todo and _activa(2719):
            try:
                _otra_mirada(zonas, plan, fps, g, fresco, r, dicho)
            except Exception:
                pass
        if fresco.todo and fresco._con_motores() and _activa(2601):
            r["sin_ver"], r["sin_ia"] = _sin_ver(zonas, fps, fresco), not fresco.tuvo_grande
    finally:
        r["frescos"] = fresco.n + fresco.mov
        r["barridos"], r["grande"] = fresco.barridos, 0 if _solo_se_revisa() else fresco.n_grande
        fresco.cerrar()
    return r


def _otra_mirada(zonas, plan, fps, g, fresco, r, dicho):
    """(23-dic, mejora 2719; VISTO en seco: un plano aprobado al principio, malo por un cuadro que el juez miró después
    buscando recambio para otro, se armaba con «quedan 0») Al acabar, otra vez todo el plan con lo que el juez ya sabe, sin
    mirar nada nuevo: lo que ahora es malo se cambia; si no hay con qué, se dice."""
    import nota_plan
    for _nombre, z0, _z1, piezas in zonas:
        for k, p in enumerate(piezas):
            if not _se_juzga(p) or _fijo(p) or p.get("juez") or p.get("final"):
                continue
            a, l = nota_plan.ventana(p, fps)
            m = fresco.mancha(p["item"], a, l)
            if not m:
                continue
            r["malos"] += 1
            r["motivos"][m] += 1
            nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco)
            if nueva is not None:
                _suelta_apoyos(plan, p, fps)
                piezas[k] = nueva
                r["cambiados"] += 1
                dicho(piezas, k, z0, p, m, "toma", nueva)
                continue
            p["juez"] = m + " (un cuadro fresco)"
            r["quedan"].append(((z0 + sum(x["dur_f"] for x in piezas[:k])) / float(fps), p["item"], p["juez"]))
            dicho(piezas, k, z0, p, p["juez"], "queda")


def _solo_capitulos(zonas, plan, fps):
    """(23-dic, mejora 2757; VISTO en el de 30 min del XV 19-dic: 20 s del final de espaldas o tapados, y los mejores 8 s del
    pastel apartados porque 2,8 s ya habían salido en el resumen, 28 minutos antes) Lo que solo salió un instante en el resumen
    del principio deja de contar como usado: es un adelanto. Se usa cuando un plano malo o flojo no encontró otra cosa."""
    se_ve = {}
    for nombre, _z0, _z1, piezas in zonas:
        for p in piezas if nombre != "APERTURA" else ():
            for q in [p] + [c for _o, c in p.get("cortes_vivo") or ()]:
                ruta = (q.get("item") or {}).get("ruta")
                if ruta and q.get("tipo") != "foto":
                    a = float(q.get("ini") or 0.0)
                    se_ve.setdefault(ruta, []).append((a, a + q["dur_f"] / float(fps)))
    for w in plan.vids:
        us = plan.usados.get(w["ruta"])
        if us:
            plan.usados[w["ruta"]] = [(u, z) for u, z in us
                                      if any(min(z, b) - max(u, a) > 0.2 for a, b in se_ve.get(w["ruta"], ()))]


EN_DOS_MIN_S = 2.0            # (2757) lo menos que dura cada una de las dos tomas que ponen el tiempo de un plano malo


def _en_dos(plan, piezas, k, z0, fps, g, fresco):
    """(23-dic, mejora 2757; VISTO en el de 30 min del XV 19-dic: 8,3 s de sombreros y nucas en la hora loca se quedaban porque
    ninguna toma tenía 8,3 s limpios seguidos, y había cuatro con 4 y 5) Lo que hace un editor con un plano malo y largo: dos
    tomas más cortas en su sitio, con el corte entre las dos en un golpe de la canción. True si entraron."""
    p, n, fps_f = piezas[k], int(piezas[k]["dur_f"]), float(fps)
    m = int(EN_DOS_MIN_S * fps_f)
    if p.get("vel") or p.get("ini_exacto") or n < 2 * m:
        return False
    pos = z0 + sum(x["dur_f"] for x in piezas[:k])
    cortes = [int(x) - pos for x in getattr(plan, "golpes_v", None) or () if pos + m <= x <= pos + n - m] or [n // 2]
    guarda, copia, a = g["_estado_plan"](plan), list(piezas), float(p.get("ini") or 0.0)
    _soltar(plan, p["item"], a, n / fps_f)
    libre = g["_estado_plan"](plan)
    for c in sorted(cortes, key=lambda c: abs(c - n / 2.0))[:CRECEN_CORTES]:
        piezas[k:k + 1] = [dict(p, dur_f=c), dict(p, dur_f=n - c, ini=a + c / fps_f)]
        for i in (k, k + 1):
            nueva = _otro_que_pase(plan, piezas, i, fps, g, fresco)
            if nueva is None:
                break
            piezas[i] = nueva
        else:
            return True
        g["_estado_plan"](plan, libre)
        piezas[:] = copia
    g["_estado_plan"](plan, guarda)
    return False

FLOJO_VECES = 6               # (2755) las tomas que se proponen para un plano flojo antes de dejarlo


def _mejor_que_flojo(zonas, plan, piezas, k, fps, g, fresco, nota):
    """(23-dic, mejora 2755; VISTO en el de 30 min del XV 19-dic: tres planos del final, ella de espaldas, se quedaban con «no
    hay nada mejor» y el pastel —un 8,8— libre: solo se miraba la primera propuesta, y ninguna toma podía salir una tercera
    vez aunque la que se iba saliera cuatro) El recambio de un plano flojo: hasta FLOJO_VECES tomas, y una tercera vez solo
    si así sale menos que la que se va. La pieza nueva o None."""
    import nota_plan
    p, evitar = piezas[k], set()
    cuenta = collections.Counter((x.get("item") or {}).get("ruta") for z in zonas if z[0] != "APERTURA" for x in z[3])
    suya = p["item"].get("ruta")
    for _vez in range(FLOJO_VECES if _activa(2755) else 1):
        antes = g["_estado_plan"](plan)
        nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco, evitar=evitar)
        if nueva is None:
            return None
        media, r_n = fresco.media(nueva["item"], *nota_plan.ventana(nueva, fps)), nueva["item"].get("ruta")
        # (2719) y por uno que solo es flojo, ninguna toma sale una tercera vez (el resumen no cuenta): deshacía
        # lo que acababa de cuidar la 2514 (VISTO en el de 3 min del XV 13-dic: la 016, 4 veces)
        veces = cuenta[r_n] - (1 if r_n == suya and any(x is p for z in zonas if z[0] != "APERTURA" for x in z[3]) else 0)
        de_mas = r_n != suya and veces >= int(g.get("MAX_USOS_TOMA", 2)) and _activa(2719) and not (
            _activa(2755) and veces + 1 < cuenta[suya])
        if media is not None and media >= nota + FLOJO_GANA and not de_mas:
            return nueva
        g["_estado_plan"](plan, antes)
        evitar.add(r_n)
    return None


def _mejora_flojos(zonas, plan, fps, g, fresco, r, dicho=None):
    """(22-dic, mejora 2603; la persona: «si sale gente se le ve la cara… de espaldas, fuera») La última vuelta, cuando lo
    malo ya encontró recambio: los planos que pasan pero son flojos (_Fresco.flojo), los peores primero, se cambian por
    otro trozo de su momento SOLO si el juez lo ve claramente mejor (FLOJO_GANA). Si no lo hay, se quedan: no obliga, ni
    alarga al vecino, ni mete fotos, ni avisa. r["mejorados"] = cuántos; r["flojos"] = [(segundo, toma, motivo)] los que
    se quedan."""
    import nota_plan
    fps_f, flojos = float(fps), []
    for _nombre, z0, _z1, piezas in zonas:
        for p in piezas:
            if not _se_juzga(p) or _fijo(p) or p.get("juez") or p.get("ini_exacto"):
                continue
            a, l = nota_plan.ventana(p, fps)
            m = fresco.flojo(p["item"], a, l)
            if m:
                flojos.append((fresco.media(p["item"], a, l), len(flojos), p, m, z0, piezas))
    r["mejorados"], r["flojos"] = 0, []
    mirados = fresco.n_juez
    fresco.suave = True
    try:
        for n, (nota, _i, p, m, z0, piezas) in enumerate(sorted(flojos, key=lambda x: x[:2])):
            k = next((i for i, x in enumerate(piezas) if x is p), None)
            if k is None:
                continue
            nueva = None
            if n < FLOJOS_MAX and fresco.n_juez - mirados < FLOJOS_CUADROS:
                nueva = _mejor_que_flojo(zonas, plan, piezas, k, fps, g, fresco, nota)
                if nueva is None and plan.es_largo() and _activa(2757):
                    antes = g["_estado_plan"](plan)
                    _solo_capitulos(zonas, plan, fps)
                    nueva = _mejor_que_flojo(zonas, plan, piezas, k, fps, g, fresco, nota)
                    if nueva is None:
                        g["_estado_plan"](plan, antes)
            if nueva is None:
                r["flojos"].append(((z0 + sum(x["dur_f"] for x in piezas[:k])) / fps_f, p["item"], m))
                continue
            if _activa(2719):
                _suelta_apoyos(plan, p, fps)
            piezas[k] = nueva
            r["mejorados"] += 1
            if dicho is not None:
                dicho(piezas, k, z0, p, m, "mejor", nueva)
    finally:
        fresco.suave = False


MEJOR_GANA = 0.8              # (2751) lo que tiene que subir un plano, en puntos de la nota del juez, para correrse en su toma...
MEJOR_OTRA = 1.2              # ...y para dejarle el sitio a otra toma de su rato
MEJOR_YA = 9.0                # lo que ya tiene esta nota se queda donde está
MEJOR_ELLA = 1.5              # lo que pesa verla de cara (Planificador.ella_en, de 0 a 1) entre dos trozos de la misma toma
MEJOR_BIEN, MEJOR_PEOR = 7, 0.5     # cada punto que le falta al peor cuadro para el 7 quita medio
MEJOR_VISTOS = 3              # cuadros que el juez tiene que haber visto del trozo para fiarse de lo que recuerda
MEJOR_PUNTAJE = 0.5           # el puntaje del trozo nuevo no baja de esta parte del que había (de 1 para arriba, de 1)
MEJOR_VECES = 14              # planos como mucho por versión
MEJOR_DIA = 0.5               # lo que puede descolocar el día (build_trailers._desordena)
MEJOR_SIN_CARA = 1.5          # lo que baja un plano en la iglesia o arreglándose donde sale ella y no se le ve la cara


def _lo_mejor_de_su_rato(zonas, plan, fps, g, fresco, r, dicho=None, log=None):
    """(23-dic, mejora 2751; VISTO en seco en el de 1 min del XV 19-dic, plano por plano: el arco de noche con un señor de
    espaldas tapándola —el juez le tenía un 6 en medio— y la misma toma con ella de frente 20 s antes, un 9; el brindis con una
    silueta negra delante, y a 100 s de ahí todos de cara con la copa; ella con el plato entre dos sillas, y sin salir el abrazo
    de su mamá, un 9) En 1 y 3 min, lo que el juez ya sabe sirve también para lo que PASA pero no es lo mejor: cada plano se
    corre dentro de su toma al trozo libre con mejor nota (y donde más se la ve), y el que se queda flojo le deja el sitio a
    otra toma de su rato que no sale. Solo si gana de verdad, si el juez lo da por bueno tal como se va a ver, sin descolocar
    el día, sin verse como el de al lado y sin quitar el único plano de un paso del día. Los cortes no se mueven.
    r["al_mejor"] = corridos en su toma; los cambiados por otra van en r["mejorados"]."""
    import nota_plan
    fps_f, vert = float(fps), bool(g.get("VERTICAL"))
    memo, sabe, ella = {}, {}, {}

    def nota(v, a, l):
        """Lo que esos segundos valen para el juez: su media, menos lo que le falte al peor; None si apenas los vio."""
        c = (v["ruta"], round(a, 1), round(l, 1))
        if c not in memo:
            if v["ruta"] not in sabe:
                sabe[v["ruta"]] = _sabido(v, vert and not v.get("horizontal", True))
            ts, ns = sabe[v["ruta"]]
            suyas = ns[bisect.bisect_left(ts, a - 0.05):bisect.bisect_right(ts, a + l + 0.05)]
            memo[c] = None if len(suyas) < MEJOR_VISTOS else \
                sum(suyas) / float(len(suyas)) - MEJOR_PEOR * max(0, MEJOR_BIEN - min(suyas))
        return memo[c]

    def la_ve(v, a, l):
        c = (v["ruta"], round(a, 1), round(l, 1))
        if c not in ella:
            ella[c] = float(plan.ella_en(v, a, l) or 0.0)
        return ella[c]

    def sin_cara(v, a, l):
        """¿Sale la festejada y no se le ve la cara en ningún momento? (la persona: «si sale gente se le ve la cara»; VISTO: ella
        de espaldas ante el altar, 2 s, con un 8 del juez) En la fiesta no se pregunta: el vals se ve de lejos."""
        t = v.get("ia_tomas") or {}
        fe, em, paso = t.get("festejada") or [], t.get("emo") or [], float(t.get("paso") or 0.0)
        if paso <= 0 or not fe or not em:
            return False
        ks = [k for k in range(len(fe)) if a - paso / 2.0 <= k * paso <= a + l + paso / 2.0]
        return bool(ks) and min(float(fe[k] or 0.0) for k in ks) >= 0.6 and max(float(em[k] or 0.0) for k in ks if k < len(em)) <= 0.05

    def pasos(p):
        a, l = float(p.get("ini") or 0.0), p["dur_f"] / fps_f
        return {k for t, k in nota_plan.claves_de(p.get("item") or {}) if p.get("tipo") == "foto" or a - 0.5 <= t <= a + l + 0.5}
    cuenta, hay = collections.Counter(), collections.Counter()
    for nombre, _a, _b, ps in zonas:
        for p in ps:
            if p.get("item"):
                hay.update(pasos(p))
                if p.get("tipo") != "foto":
                    cuenta[p["item"].get("ruta")] += 1

    def ya_salen(menos):
        """Cómo se ven los demás planos del video (las huellas de _huellas_al_lado): la toma que entra enseña algo nuevo."""
        clip, dino = getattr(plan, "clip_en", None), getattr(plan, "dino_en", None)
        los = [(q["item"], float(q.get("ini") or 0.0) + q["dur_f"] / fps_f / 2.0) for _n, _a, _b, qs in zonas for q in qs
               if q is not menos and q.get("tipo") != "foto" and q.get("item")]
        return [[h for h in (de(*q) for q in los) if h is not None] if de else [] for de in (clip, dino)]
    quietos, malos = set(), set()
    r["al_mejor"], movible = 0, g["PIEZA_MOVIBLE"] | {"estabilizar", "juez_cambio"}
    for _vuelta in range(3 * MEJOR_VECES):
        mejor = None
        for nombre, z0, _b, ps in zonas:
            for i, p in enumerate(ps):
                it = p.get("item") or {}
                if p.get("tipo") != "video" or id(p) in quietos or _fijo(p) or p.get("juez") or p.get("ini_exacto") \
                        or plan._protegida(p) or set(p) - movible or abs(float(p.get("vel") or 1.0) - 1.0) > 1e-6:
                    continue
                a, l = float(p.get("ini") or 0.0), p["dur_f"] / fps_f
                n0 = nota(it, a, l)
                mom = p.get("momento") or it.get("momento") if nombre == "APERTURA" else nombre
                espalda = nombre in ("IGLESIA", "MAQUILLAJE") and sin_cara(it, a, l)
                if n0 is None or (n0 >= MEJOR_YA and not espalda):
                    continue
                lado = {(q.get("item") or {}).get("ruta") for q in ps[max(0, i - 1):i] + ps[i + 1:i + 2] if q.get("tipo") != "foto"}
                # (VISTO en el de 1 min del XV 19-dic: 002, 003 y otra vez 002) la toma que entra tampoco está a dos planos
                cerca = {(q.get("item") or {}).get("ruta") for q in ps[max(0, i - 2):i] + ps[i + 1:i + 3] if q.get("tipo") != "foto"}
                hs = [q.get("hash") for q in ps[max(0, i - 4):i] + ps[i + 1:i + 5] if q.get("hash") is not None]
                p0, e0, suyos = float(plan.puntaje(it, a, l)), la_ve(it, a, l), pasos(p)
                sola = any(hay[k] <= 1 for k in suyos)
                for w in plan.vids:
                    misma = w is it
                    if w.get("tipo") != "video" or w.get("descartar") or w["ruta"] in (lado if misma else cerca) \
                            or w.get("horizontal", True) != it.get("horizontal", True) \
                            or (not misma and (nombre == "APERTURA" or sola or not plan.puede_usar(w)
                                               or cuenta[w["ruta"]] > (1 if espalda else 0)
                                               or not (w.get("momento") == mom or any(t[2] == mom for t in w.get("tramos") or []
                                                                                      if len(t) > 2)))):
                        continue
                    otros = [u for u in plan.usados.get(w["ruta"], []) if not (misma and g["_es_propio"](u, a, a + l))]
                    for u0, u1 in g["restar"](plan.utiles(w, [mom] if mom else None), otros):
                        x = u0 - PASO
                        while x + PASO + l <= u1 + 1e-6:
                            x += PASO
                            n1 = nota(w, x, l)
                            if n1 is None or n1 < n0 or (w["ruta"], round(x, 1)) in malos or (misma and abs(x - a) < PASO) \
                                    or (nombre in ("IGLESIA", "MAQUILLAJE") and not misma and sin_cara(w, x, l)):
                                continue
                            gana = (n1 - n0 + MEJOR_ELLA * (la_ve(w, x, l) - e0)) / MEJOR_GANA if misma else \
                                (n1 - n0 + (MEJOR_SIN_CARA if espalda else 0.0)) / MEJOR_OTRA
                            orden = gana if misma else gana + MEJOR_ELLA * la_ve(w, x, l)
                            if gana < 1.0 or (mejor is not None and orden <= mejor[0]):
                                continue
                            if float(plan.puntaje(w, x, l)) < max(g["umbral_plano"](w), MEJOR_PUNTAJE * min(p0, 1.0)) \
                                    or g["_toca_malo"](plan, w, x, l) or g["_desordena"](plan, ps, i, w, x) > MEJOR_DIA \
                                    or (sola and not suyos <= pasos(dict(p, item=w, ini=x))):
                                continue
                            h = plan.huella(w, x + l / 2.0)
                            if (h is None or all(bin(int(h) ^ int(o)).count("1") > g["RESUMEN_NUEVA_BITS"] for o in hs)) \
                                    and (misma or not _se_ve_igual(plan, w, x, l, ya_salen(p), g)):
                                mejor = (orden, z0, ps, i, w, x, misma, n0, n1)
        if mejor is None or len(quietos) >= MEJOR_VECES:
            break
        _g, z0, ps, i, w, x, misma, n0, n1 = mejor
        p = ps[i]
        l = p["dur_f"] / fps_f
        if veredicto(plan, w, x, l)["malo"] or fresco.juez(w, x, l) or fresco.flojo(w, x, l):
            malos.add((w["ruta"], round(x, 1)))      # como se va a ver (en 9:16, su franja) no pasa
            continue
        hay.subtract(pasos(p))
        antes = dict(p)
        if misma:
            g["_mover_uso"](plan, p, x, x + l, fps)
            q = plan._pieza(w, x, p["dur_f"], marcar=False)
            p.update({k: q[k] for k in ("ini", "orden", "hash")})
            r["al_mejor"] += 1
        else:
            cuenta[p["item"]["ruta"]] -= 1
            cuenta[w["ruta"]] += 1
            nueva = g["_con_otra_toma"](plan, p, w, x, fps)
            p.clear()                                # el mismo objeto de hueco: otros lo apuntan
            p.update(nueva)
            r["mejorados"] = r.get("mejorados", 0) + 1
        if dicho is not None:
            dicho(ps, i, z0, antes, "había algo mejor", "mejor", p)
        quietos.add(id(p))
        hay.update(pasos(p))
        if log is not None:
            log("  %s: %s desde %.1f s (un %.1f) pasa a %s desde %.1f s (un %.1f)." % (
                getattr(plan, "sufijo", ""), nota_plan.nombre_corto(antes["item"]["ruta"]), float(antes.get("ini") or 0.0), n0,
                nota_plan.nombre_corto(w["ruta"]), x, n1))


IGUAL_CERCA_S = 4.0           # (2807) dos trozos de la misma toma a menos de esto uno del otro se ven igual
IGUAL_NOTA = 7.0              # el que entra, con esta nota del juez o más


def _dos_veces_igual(zonas, plan, fps, g, fresco, r, dicho=None):
    """(23-dic, mejora 2807; VISTO en el vertical de 1 min de la boda del 14-nov: el baile con su papá, el corte del pastel y el
    novio quitándole la cinta al cuchillo, dos veces cada uno con el mismo cuadro, a 10-25 s) En 1 y 3 min una toma sale dos
    veces solo si se ve distinta. De cada pareja que se ve igual (trozos a menos de IGUAL_CERCA_S en la toma, o la misma imagen
    para DINO), el de peor nota deja su sitio a otra toma de su momento que no salga; si no la hay, a un rato de una que sí sale
    y se ve distinto; si tampoco, se queda. Los cortes no se mueven. r["repetidos"] = cuántos."""
    import nota_plan
    r["repetidos"], probados = 0, set()

    def todos():
        return [(z0, ps, k, p) for _n, z0, _b, ps in zonas for k, p in enumerate(ps) if p.get("tipo") == "video" and p.get("item")]

    def huella(p):
        try:
            return plan.dino_pieza(p)
        except Exception:
            return None

    def igual(p, q):
        """¿Dos planos de la misma toma enseñan lo mismo?"""
        (a, l), (b, m) = nota_plan.ventana(p, fps), nota_plan.ventana(q, fps)
        if max(a, b) - min(a + l, b + m) < IGUAL_CERCA_S:
            return True
        h, o = huella(p), huella(q)
        return h is not None and o is not None and float(h @ o) >= g.get("DINO_MISMO", 0.82)

    def distinta(n, p):
        """¿Ese recambio de p gusta al juez y no se ve igual que otro plano de su toma?"""
        media = fresco.media(n["item"], *nota_plan.ventana(n, fps))
        return (media is None or media >= IGUAL_NOTA) and not any(
            z[3] is not p and z[3]["item"].get("ruta") == n["item"].get("ruta") and igual(z[3], n) for z in todos())

    def quieto(p):
        return _fijo(p) or p.get("ini_exacto") or p.get("final") or p.get("toma_final") or id(p) in probados

    for _vuelta in range(12):
        los, par = todos(), None
        for i, x in enumerate(los):
            for y in los[i + 1:]:
                p, q = x[3], y[3]
                if p["item"].get("ruta") == q["item"].get("ruta") and not (quieto(p) and quieto(q)) and igual(p, q):
                    par = sorted([z for z in (x, y) if not quieto(z[3])],
                                 key=lambda z: fresco.media(z[3]["item"], *nota_plan.ventana(z[3], fps)) or 0.0)
                    break
            if par:
                break
        if not par:
            break
        for z0, ps, k, p in par:
            probados.add(id(p))
            cuenta = collections.Counter(z[3]["item"].get("ruta") for z in los if z[3] is not p)
            llenas = {ruta for ruta, n in cuenta.items() if n >= int(g.get("MAX_USOS_TOMA", 2))}
            nueva = None
            for evitar in (set(cuenta), llenas):     # una que no sale; si no, un rato distinto de una que sale una vez
                nueva = _en_su_rato(plan, ps, k, fps, g, fresco, evitar, lambda n: distinta(n, p))[0]
                if nueva is not None:
                    break
            if nueva is None:
                continue
            _suelta_apoyos(plan, p, fps)
            ps[k] = nueva
            r["repetidos"] += 1
            r["mejorados"] = r.get("mejorados", 0) + 1       # y el día se vuelve a ordenar
            if dicho is not None:
                dicho(ps, k, z0, p, "se veía dos veces igual", "mejor", nueva)
            break


def ultima_vuelta(zonas, plan, fps, g, log=None):
    """(23-dic, mejoras 2806 y 2807) En 1 y 3 min, después de ordenar el día: al cambiar de hueco un plano queda más largo o más
    corto, y su trozo, en 9:16, ya no es el que se midió y miró (VISTO en seco: volvían la 073, otra pareja bailando, y el mismo
    abrazo dos veces). Lo ya mirado no se vuelve a mirar; lo malo se vuelve a cambiar. (cambiados, repetidos, los que se quedan)."""
    import nota_plan
    fresco = _Fresco(log, bool(g.get("DRY_RUN")) and not (os.environ.get("TRAILER_JUEZ_CUADROS") == "1" and g.get("SOLO")))
    fresco.estricto, fresco.fino = True, _activa(2714)
    r = {"cambiados": 0, "quedan": []}
    vert = bool(g.get("VERTICAL"))
    if vert:
        fresco.se_ve(True, getattr(plan, "items", None) or list(plan.vids), g.get("TIPO_EVENTO"))
    try:
        for _n, _z0, _b, ps in zonas if vert and _activa(2806) else ():
            for k, p in enumerate(ps):
                if p.get("tipo") != "video" or not p.get("item") or not p["item"].get("horizontal", True) or p.get("juez")                         or _fijo(p) or p.get("ini_exacto"):
                    continue
                a, l = nota_plan.ventana(p, fps)
                m = fresco.juez(p["item"], a, l)
                if not m:
                    continue
                nueva, otro = _en_su_rato(plan, ps, k, fps, g, fresco)
                if nueva is None and otro is not None:   # mejor otro rato de la fiesta que un plano sin ellos
                    nueva = _otro_que_pase(plan, ps, k, fps, g, fresco)
                if nueva is None:
                    p["juez"] = m
                    r["quedan"].append(nota_plan.nombre_corto(p["item"]["ruta"]) + ", " + m)
                    continue
                _suelta_apoyos(plan, p, fps)
                ps[k] = nueva
                r["cambiados"] += 1
        if fresco.todo and fresco.fino and _activa(2807):
            _dos_veces_igual(zonas, plan, fps, g, fresco, r)
    finally:
        fresco.cerrar()
    return r["cambiados"], r.get("repetidos", 0), r["quedan"]


NO_VISTO_CUADROS = 60            # (2921) lo más que se mira de nuevo buscando recambios para lo que nadie había visto


def lo_no_visto(zonas, plan, fps, g, log=None):
    """(24-dic, mejora 2921; VISTO en la boda 62 ya renderizada: el único plano malo del vertical —el novio saliéndose por el borde
    y los invitados solos, 0:46— era el único de sus 29 que nadie había mirado; en el de 30 min, 12 de 132) Después del juez hay
    pasos que cambian planos (el orden del día, lo repetido, el plan de corrido) y solo saben lo que él ya vio: lo que nadie miró
    pasaba por bueno. Y las tomas de apoyo de un momento en vivo las juzgaba solo lo medido. Lo último de cada plan: eso se mira
    ahora y lo malo —también lo que ya sabía malo y volvió— deja su sitio a otro trozo que pase, a su hora; un apoyo sin recambio
    se quita si lo de debajo se ve bien. Lo que ya se vio no se vuelve a mirar. -> (mirados, cambiados, quitados, [los que quedan])."""
    if not _activa(2921) or SOLO_MIRA[0]:            # (2813) mientras el plan se rehace con lo visto, lo de hoy no es lo de mañana
        return 0, 0, 0, []
    import nota_plan
    fps_f, en_seco = float(fps), bool(g.get("DRY_RUN")) and not (os.environ.get("TRAILER_JUEZ_CUADROS") == "1" and g.get("SOLO"))
    fresco, sabe_ = _Fresco(log, en_seco), _Fresco(None, True)
    for f in (fresco, sabe_):
        f.estricto, f.fino = True, not plan.es_largo() and _activa(2714)
        if g.get("VERTICAL"):
            f.se_ve(True, getattr(plan, "items", None) or list(plan.vids), g.get("TIPO_EVENTO"))
    cambiados = quitados = 0
    quedan = []

    def ventana(p):
        return nota_plan.ventana(p, fps)

    def recambio(ps, k):
        """Otro trozo que pase el juez, a su hora; con NO_VISTO_CUADROS miradas nuevas ya gastadas, solo de lo que él conoce."""
        conocido, lado = fresco.pedidos >= NO_VISTO_CUADROS, _de_su_lado(plan, ps[k])
        f, vale = (sabe_, lambda n: lado(n) and sabe_.visto(n["item"], *ventana(n))) if conocido else (fresco, lado)
        nueva, otro = _en_su_rato(plan, ps, k, fps, g, f, vale=vale)
        if nueva is None and otro is not None and not conocido and not plan.es_largo():
            nueva = _otro_que_pase(plan, ps, k, fps, g, f)       # en 1 y 3 min, mejor otro rato que un plano malo
        return nueva

    def mueve(p):
        return _se_juzga(p) and not _fijo(p) and not p.get("ini_exacto") and not p.get("juez")

    def malo(p):
        """Por qué el juez no lo quiere, o «». Solo mira cuadros nuevos de lo que nadie había mirado."""
        a, l = ventana(p)
        if l <= 0:
            return ""
        return (fresco if id(p) in nuevos else sabe_).juez(p["item"], a, l)

    def dicho(ps, k, z0, p, motivo, como, entra=None):
        if not g.get("DRY_RUN") or (DICE[0] is not None and _activa(2825)):      # (2621) para la página del armado
            cambia(DICE[0] or log, getattr(plan, "sufijo", ""), (z0 + sum(x["dur_f"] for x in ps[:k])) / fps_f, p.get("item"),
                   p.get("ini"), motivo, (entra or {}).get("item"), (entra or {}).get("ini"), como)
    try:
        todos = [q for _n, _z0, _z1, ps in zonas for p in ps
                 for q in ([p] if mueve(p) else []) + [c for _o, c in p.get("cortes_vivo") or () if _se_juzga(c) and not c.get("juez")]]
        faltan = [q for q in todos if ventana(q)[1] > 0 and not sabe_.visto(q["item"], *ventana(q))]
        nuevos = {id(q) for q in faltan}
        if faltan:
            fresco.adelantar([(q["item"],) + tuple(ventana(q)) for q in faltan])
        for _nombre, z0, _z1, ps in zonas:
            for k in range(len(ps)):
                p = ps[k]
                pos = (z0 + sum(x["dur_f"] for x in ps[:k])) / fps_f
                m = malo(p) if mueve(p) else ""
                if m:
                    nueva = recambio(ps, k)
                    if nueva is None:
                        p["juez"] = m
                        quedan.append((pos, p["item"], m))
                        continue
                    _suelta_apoyos(plan, p, fps)
                    ps[k] = nueva
                    cambiados += 1
                    dicho(ps, k, z0, p, m, "toma", nueva)
                    continue
                cortes, siguen = p.get("cortes_vivo") or [], []
                fuera = {(q.get("item") or {}).get("ruta") for _o, q in cortes} | {(p.get("item") or {}).get("ruta")}
                for n, (o, q) in enumerate(cortes):
                    m = malo(q) if _se_juzga(q) and not q.get("juez") else ""
                    if not m:
                        siguen.append((o, q))
                        continue
                    nueva = _otro_trozo(plan, [q], 0, fps, g, fuera, sabe_)
                    if nueva is not None and not fresco.juez(nueva["item"], *ventana(nueva)):
                        siguen.append((o, nueva))
                        fuera.add(nueva["item"]["ruta"])
                        cambiados += 1
                        continue
                    if nueva is not None:
                        _soltar(plan, nueva["item"], float(nueva.get("ini") or 0.0), nueva["dur_f"] / fps_f)
                    a, d = float(p.get("ini") or 0.0) + o / fps_f, q["dur_f"] / fps_f
                    if _se_juzga(p) and not (n == 0 and p.get("abre_con_apoyo")) and veredicto(plan, p["item"], a, d)["limpio"] \
                            and not sabe_.juez(p["item"], a, d):
                        quitados += 1                # lo de debajo se ve bien: mejor sin ese apoyo
                        continue
                    q["juez"] = m
                    quedan.append((pos + o / fps_f, q["item"], m))
                    siguen.append((o, q))
                if len(siguen) != len(cortes) or any(x[1] is not y[1] for x, y in zip(siguen, cortes)):
                    p["cortes_vivo"] = siguen
                    if "parches_vivo" in p:
                        p["parches_vivo"] = sum(1 for _o, q in siguen if q.get("parche_vivo"))
    finally:
        fresco.cerrar()
    return len(faltan), cambiados, quitados, quedan


def _sin_ver(zonas, fps, fresco):
    """(mejora 2601) [(segundo en la línea, toma)] los planos de los que el juez de cuadros no llegó a ver NI UNO (la IA
    no contestó): antes pasaban por buenos sin decirlo."""
    import nota_plan
    fps_f, out = float(fps), []
    for _nombre, z0, _z1, piezas in zonas:
        pos = z0
        for p in piezas:
            if _se_juzga(p) and not _fijo(p) and not p.get("juez"):
                a, l = nota_plan.ventana(p, fps)
                if l > 0 and not fresco.visto(p["item"], a, l):
                    out.append((pos / fps_f, p["item"]))
            pos += p["dur_f"]
    return out


SEGUIDO_S = 120.0             # (2531) lo mismo de una toma dos veces a menos de esto en la línea se nota: «ya lo vi»
SEGUIDO_MIN = 2.0             # segundos iguales desde los que cuenta
SEGUIDO_PARTE = 0.25          # (2656) y desde esta parte del plano
SEGUIDO_VALE = 0.6            # (2711) el trozo al que se corre vale al menos esta parte de lo que valía el suyo (puntaje)


def _vistas(zonas, fps):
    """[(segundo en la línea, ruta, desde, hasta, zona, k)] cada plano de video del plan con lo que enseña de su toma
    (k = None: una toma de apoyo dentro de un momento en vivo, que aquí no se mueve)."""
    import nota_plan
    fps_f = float(fps)
    out = []
    for zi, (_nombre, z0, _z1, piezas) in enumerate(zonas):
        pos = z0
        for k, p in enumerate(piezas):
            if _se_juzga(p):
                a, l = nota_plan.ventana(p, fps)
                out.append((pos / fps_f, p["item"]["ruta"], a, a + l, zi, k))
            for o, q in p.get("cortes_vivo") or ():
                try:
                    # (23-dic, mejora 2711; VISTO en el de 30 min del XV 19-dic: la entrada de la familia con su retrato se
                    # cambiaba por 26 s del pasillo vacío) la misma toma acercada, en sincronía, no es verla otra vez
                    if _se_juzga(q) and not (q.get("acercado_vivo") and _activa(2711)):
                        a, l = nota_plan.ventana(q, fps)
                        out.append(((pos + o) / fps_f, q["item"]["ruta"], a, a + l, zi, None))
                except Exception:
                    pass
            pos += p["dur_f"]
    return out


def _sin_seguidos(zonas, plan, fps, g, fresco=None):
    """(22-dic, mejora 2531; MEDIDO en el de 45 min del XV 13-dic, con 34 min de video para 45: la única toma de la
    ceremonia enseñaba los mismos 17 s a los 11:54 y a los 12:28) Cuando una toma ya no da para más, repetir algo es
    inevitable; lo que se nota es verlo DOS VECES SEGUIDAS. Cada plano que enseña SEGUIDO_MIN s o más de lo mismo que
    otro a menos de SEGUIDO_S en la línea se corre, dentro de su toma, al trozo sano que menos pise lo que se ve cerca
    (lo visto hace rato pesa menos); si no lo hay, a otra toma libre de su momento. Devuelve cuántos movió."""
    fps_f = float(fps)
    movidos, probados = 0, set()
    for _vuelta in range(80):
        vs = _vistas(zonas, fps)
        por = collections.defaultdict(list)
        for v in vs:
            por[v[1]].append(v)

        def pisa(t, ruta, x0, x1, yo):
            cerca = lejos = 0.0
            for w in por[ruta]:
                s = min(x1, w[3]) - max(x0, w[2])
                if w is not yo and s > 0:
                    if abs(w[0] - t) < SEGUIDO_S:
                        cerca += s
                    else:
                        lejos += s
            return cerca, lejos

        peores = []
        for v in vs:
            if v[5] is None:
                continue
            p = zonas[v[4]][3][v[5]]
            if _fijo(p) or p.get("fiesta_ritmo") or id(p) in probados:
                continue
            c, _l = pisa(v[0], v[1], v[2], v[3], v)
            # (23-dic, mejora 2656; VISTO en el de 45 min del XV 19-dic: los 28 s de la familia entrando con su retrato —la
            # única toma de esa entrada— se cambiaban por otra cosa porque el resumen del principio enseña 1,8 s de ella)
            # repetir un instante no echa fuera una toma larga: cuenta si es buena parte de lo que dura
            if c >= SEGUIDO_MIN and (c >= SEGUIDO_PARTE * (v[3] - v[2]) or not _activa(2656)):
                peores.append((c, v))
        if not peores:
            break
        c0, v = max(peores, key=lambda x: (x[0], x[1][0]))
        t, _ruta, a, a1, zi, k = v
        piezas = zonas[zi][3]
        p = piezas[k]
        probados.add(id(p))
        it, l = p["item"], a1 - a
        mom = p.get("momento") or it.get("momento")
        tope = max(0.0, c0 - max(1.0, 0.5 * c0))         # ha de bajar a la mitad o menos
        cands = []
        # (2717) a 30 c/s se ve el medio del plano: [a, a1] es lo que se ve y el plano empieza `antes` antes
        ini = float(p.get("ini") or 0.0)
        antes = a - ini if _activa(2717) else 0.0
        libres = plan.utiles(it, [mom] if mom else None)
        if g.get("_reservado_de") is not None:           # (2716) lo que solo va entero no se trocea
            libres = g["restar"](libres, g["_reservado_de"](plan, it))
        for u0, u1 in libres:
            x = max(u0, antes)
            while x <= u1 - l + 1e-6:
                c, lejos = pisa(t, it["ruta"], x, x + l, v)
                if c <= tope:
                    cands.append((round(c, 1), round(lejos, 1), abs(x - a), x))
                x += PASO
        nueva, fuera = None, []
        vale = plan.puntaje(it, a, l) if _activa(2711) else None
        for _c, _lejos, _d, x in sorted(cands)[:60]:
            if any(abs(x - y) < 0.5 * l for y in fuera):
                continue
            if vale is not None and plan.puntaje(it, x, l) < SEGUIDO_VALE * vale:
                continue                                 # (2711) mejor algo repetido que un trozo sin nada
            ver = veredicto(plan, it, x, l)
            m = "" if ver["malo"] or fresco is None else fresco.juez(it, x, l)
            if ver["malo"] or ((m or not ver["limpio"]) and not p.get("juez")):
                fuera.append(x)                          # peor que lo que hay: el plano de ahora pasó al juez
                if len(fuera) >= 5:
                    break
                continue
            if _activa(2717):
                _soltar(plan, it, ini, p["dur_f"] / fps_f * float(p.get("vel") or 1.0))
                q = plan._pieza(it, x - antes, p["dur_f"])
            else:
                _soltar(plan, it, ini, l)
                q = plan._pieza(it, x, int(round(l * fps_f)))
            nueva = dict(p)
            nueva.update({kk: q[kk] for kk in ("ini", "orden", "momento", "hash")})
            if not m and ver["limpio"]:
                nueva.pop("juez", None)
            break
        if nueva is None and fresco is not None:
            nueva = _otro_que_pase(plan, piezas, k, fps, g, fresco)
            if nueva is not None and _activa(2719):
                _suelta_apoyos(plan, p, fps)             # lo que llevaba encima era de la toma de antes
            elif nueva is not None and _activa(2711):
                _ya_no_en_vivo(plan, nueva, fps)
        if nueva is not None:
            nueva["sin_seguido"] = True
            probados.add(id(nueva))
            piezas[k] = nueva
            movidos += 1
    return movidos


LINEA_SABE = 0.5         # (2605) el juez conoce una línea si vio al menos esta parte de sus planos; si no, no opina
LINEA_SE_VE_S = 0.4           # (2605) un plano que asoma menos que esto entre los de encima no cuenta


_FRANJAS = {"de": None, "n": -1, "por": {}}


def _franjas_de(nombre, peso):
    """(25-dic) [(clave, desde, largo)] de lo medido de ese archivo, en el orden de vertical.json: se buscaba entre todo lo medido, por
    cada trozo que se probaba."""
    import vertical
    d = vertical._leer()
    if _FRANJAS["de"] is not d or _FRANJAS["n"] != len(d):
        por = {}
        for k in list(d):
            p = k.split("|", 4)
            if len(p) >= 4:
                try:
                    por.setdefault((p[0], p[1]), []).append((k, float(p[2]), float(p[3])))
                except ValueError:
                    pass
        _FRANJAS.update(de=d, n=len(d), por=por)
    return d, _FRANJAS["por"].get((nombre, str(peso))) or ()


def _franja_guardada(it, a, l):
    """(2605) El centro de la franja 9:16 que el armado midió para ese trozo (analisis/vertical.json), el más parecido
    en la toma; None si no midió ninguno cerca."""
    import vertical
    mejor = None
    medidas, suyas = _franjas_de(os.path.basename(it["ruta"]), vertical.peso(it["ruta"]))
    for k, ini, dur in suyas:
        d = abs(ini - a) + abs(ini + dur - a - l)
        if d <= 0.6 and (mejor is None or d < mejor[0]):
            mejor = (d, medidas[k])
    exacta = vertical.sabida(it, a, l) if mejor is None or mejor[0] > 0.04 else None     # (2805) como la busca el armado
    if exacta is not None:
        mejor = (0.0, exacta)
    if mejor is None:
        return None
    fr = vertical.franja(float(it.get("ancho") or 1920), float(it.get("alto") or 1080), 1080, 1920)
    return round(vertical.centro_medio(vertical.camino(mejor[1], fr, l, mover=False)), 2)


class Tomas(dict):
    """(2605) Las tomas del material por su ruta y, si la persona movió la carpeta de sus videos, por el nombre del archivo
    cuando solo hay una que se llame así. VISTO el 22-dic con el XV 19-dic: con los videos en otro disco no casaba ningún
    plano de la línea, y la revisión final decía «nada fuera de lugar» sin haber mirado nada."""

    def __init__(self, items):
        dict.__init__(self, ((os.path.normcase(i["ruta"]), i) for i in items or () if i.get("ruta")))
        cuenta = collections.Counter(os.path.basename(r) for r in self)
        self.solas = {os.path.basename(r): i for r, i in self.items() if cuenta[os.path.basename(r)] == 1}

    def get(self, ruta, nada=None):
        r = os.path.normcase(ruta or "")
        return dict.get(self, r) or self.solas.get(os.path.basename(r)) or nada


def _sin_codigo(c, it):
    """(23-dic, mejora 2809) Una línea anotada antes de esto lleva el código de tiempo de la cámara sumado al segundo de la toma
    (27612 = 07:40:12): se le quita con el del análisis, si así cae dentro de la toma."""
    dur = float((it or {}).get("dur") or 0.0)
    if not dur or float(c.get("src") or 0.0) <= dur + 1.0 or not it.get("tc") or not _activa(2809):
        return c
    import vista_previa
    s = float(c["src"]) - vista_previa.segundos_tc(it["tc"], it.get("fps"))
    return dict(c, src=max(0.0, s)) if -0.5 <= s <= dur + 1.0 else c


def linea_vista(etq, items=None, linea=None):
    """(22-dic, mejora 2605; VISTO en el XV 19-dic: la revisión del video terminado —con DaVinci llenando la tarjeta solo
    puede mirar la vista ligera— dijo «nada fuera de lugar» en tres videos con 14 planos malos; de siete no había visto
    ningún cuadro NADIE) La red final: qué sabe el juez de cuadros de cada plano de una línea YA armada, tal como quedó
    en DaVinci (vistas_previas/<etq>.json) y tal como se ve en ella (con su recorte). [{"t0", "t1", "item", "a", "l",
    "n": cuadros mirados, "nota": la peor, "s": en qué segundo de la línea está esa, "malo": por qué lo da por malo, con
    la misma regla que en el plan, o ""}] de los planos de video a la vista. Sin motores ni tarjeta: ~0,2 s. linea: la
    línea ya leída, con esa forma (la revisión del video terminado). "visto": la toma tal como se ve ahí, para preguntar
    por ella. None si no hay de dónde leerla."""
    import json
    import rutas
    import vista_previa
    try:
        if linea is None:
            with open(vista_previa.ruta_json(etq), encoding="utf-8") as f:
                linea = json.load(f)
        if items is None:
            with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
                items = json.load(f).get("items") or []
    except Exception:
        return None
    por = Tomas(items)
    clips = [(c, por.get(c["ruta"])) for c in linea.get("video") or ()]
    clips = [(_sin_codigo(c, it), it) for c, it in clips]
    clips = [(c, it) for c, it in clips if it is not None]           # lo demás (efectos, la intro) no tapa ni se juzga
    fresco = _Fresco(None, True)
    vertical_ = float(linea.get("alto") or 0) > float(linea.get("ancho") or 1)
    propio = " - VIDEO " in str(linea.get("nombre") or "")
    if vertical_ or not propio:                      # las horizontales del programa llevan lo vertical entero
        fresco.se_ve(vertical_, items)
    fresco.estricto = propio                         # como en el plan: repasar (2537) sí, las plantillas no
    largo = propio and max([c["t1"] for c, _it in clips], default=0.0) > LARGO_S
    with vara(largo):                                # (2800) y con la vara con que se planeó
        return _linea_vista(clips, fresco, vertical_, largo)


def _linea_vista(clips, fresco, vertical_, largo):
    out = []
    for c, it in sorted(clips, key=lambda x: x[0]["t0"]):
        if it.get("tipo") != "video" or not it.get("nombre_original"):
            continue
        libre, vel = [(c["t0"], c["t1"])], float(c["src_dur"]) / max(1e-3, c["t1"] - c["t0"])
        for d, _it in clips:
            if d["pista"] > c["pista"]:
                libre = [(x, y) for x0, x1 in libre for x, y in ((x0, min(x1, d["t0"])), (max(x0, d["t1"]), x1)) if y > x]
        for t0, t1 in libre:
            if t1 - t0 < LINEA_SE_VE_S:
                continue
            a, l = c["src"] + (t0 - c["t0"]) * vel, (t1 - t0) * vel
            if vertical_ and it.get("horizontal", True):
                try:
                    centro = _franja_guardada(it, c["src"], c["src_dur"])
                    if centro is not None:
                        _CAMS[(fresco._toma(it), round(a, 2), round(l, 2))] = centro
                except Exception:
                    pass
            visto = it
            if fresco.linea == "h" and not it.get("horizontal", True):
                visto = fresco._como_se_ve(it, a, l, False)
                if "_recorte" in visto:              # (2608) a la altura a la que se armó: sin saberla, quedó al centro
                    alto = fresco._pie(it, c["src"], c["src_dur"], False)
                    visto["_recorte"] = visto["_recorte"][:2] + (0.5 if alto is None else alto,)
            vistos = fresco._suyos(visto, a, l)
            fresco.malas.clear()                     # cada plano por sí mismo, no por el de al lado
            nota, _m, t = min(vistos, default=(None, "", a + l / 2.0))
            out.append({"t0": round(t0, 2), "t1": round(t1, 2), "item": it, "visto": visto, "a": round(a, 2),
                        "l": round(l, 2), "n": len(vistos), "nota": nota,
                        "s": round(min(max(t0 + (t - a) / max(1e-3, vel), t0 + 0.1), t1 - 0.1), 2),
                        "malo": fresco.juez(visto, a, l) if vistos else "", "linea": fresco.linea, "largo": largo})
    return out


# (24-dic, mejora 2922) EL VIDEO YA TERMINADO, plano a plano y con la misma pregunta: lo que el juez del plan no puede ver —el
# zoom de una foto, un título encima, el recorte de verdad, lo que cambió después de él—. MEDIDO en los tres videos de la boda 62
# (277 planos con verdad a ojo: 18 malos, 72 flojos, 187 buenos): el del medio y, si duda, los otros dos caza 7 malos y señala 2
# buenos a 0,8 s por plano; los tres siempre, los mismos 7 y 5 buenos al doble. Lo que caza de más que el plan de hoy son 2 planos
# de 222 en 3 min: por eso no va en el armado (tras el render, además, DaVinci deja 1 GB libre en la tarjeta)
HECHO_EN = (0.5, 0.12, 0.88)     # los segundos de cada plano (partes de lo que dura): el primero, siempre; los demás, si duda
HECHO_DUDA = 6                   # con esta nota o menos en el del medio se miran los otros dos
HECHO_CORTO_S = 1.2              # un plano más corto, con el del medio basta
HECHO_MIN_S = 0.4                # y uno aún más corto (un destello, un corte de paso), ninguno
HECHO_OTRA_VEZ_S = 12            # si no contesta ni una, lo que se espera antes de volver a encender la IA y preguntar otra vez


def _cuadro_hecho(video, s, lado):
    """El JPEG en base64 del segundo s del video terminado, a ese lado; None si no salió."""
    import base64
    import subprocess
    import rutas
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2", "-ss", "%.3f" % max(0.0, s), "-i", video,
                        "-frames:v", "1", "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease" % (lado, lado), "-f",
                        "image2pipe", "-c:v", "mjpeg", "-q:v", "3", "-"], capture_output=True, timeout=120,
                       creationflags=getattr(rutas, "SIN_VENTANA", 0))
    return base64.b64encode(r.stdout).decode() if r.stdout else None


def plano_hecho_malo(notas):
    """[(nota, motivo) o None] de los cuadros de un plano del video terminado -> (la peor nota, el motivo si es malo o «»)."""
    import vision_ia
    vistas = [x for x in notas if x and x[0] is not None]
    if not vistas:
        return None, ""
    peor = min(vistas, key=lambda x: x[0])
    malas = [x for x in vistas if x[0] <= vision_ia.JUEZ_NOTA_MALA]
    # un solo cuadro justo en la raya no basta (como en el plan): dos, o uno claramente malo
    return peor[0], peor[1] if len(malas) >= 2 or peor[0] < vision_ia.JUEZ_NOTA_MALA or (malas and len(notas) == 1) else ""


def video_terminado(video, planos, log=None, visto=None):
    """(mejora 2922) Cada plano [{"a": segundo, "b": segundo…}] del video terminado con sus notas: "notas" [[segundo, nota, motivo,
    qué se ve]], "nota" la peor (None: nadie lo miró) y "malo" el motivo o «». visto: {"segundo": [nota, motivo, qué]} lo ya
    preguntado de ESTE archivo (se completa). None si no hay IA grande, no contesta o no cabe en la tarjeta ahora: tras un render
    DaVinci la llena."""
    import concurrent.futures
    import time
    import vision_ia
    visto = {} if visto is None else visto
    fresco = _Fresco(log)
    lado = vision_ia.LADO_FINO

    def mira(s):
        img = _cuadro_hecho(video, s, lado)
        return vision_ia.juez_cuadro(fresco.grande, img, crudo=True) if img else None

    def pregunta(segundos):
        """Lo que falte de esos segundos, a `visto`. False si la IA grande no está o no contestó ni una."""
        segundos = [s for s in segundos if "%.2f" % s not in visto]
        if not segundos:
            return True
        if not fresco._abrir() or not fresco.grande:
            return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=2 * max(1, int(getattr(vision_ia, "PARALELO", 4)))) as ex:
            for s, d in zip(segundos, ex.map(mira, segundos)):
                nota, motivo = vision_ia.leer_juez(d) if d else (None, "")
                if nota is not None:
                    visto["%.2f" % s] = [nota, motivo, str(d.get("que_se_ve") or "")[:90]]
        return any("%.2f" % s in visto for s in segundos)
    for p in planos:
        d = float(p["b"]) - float(p["a"])
        p["en"] = [round(p["a"] + d * x, 2) for x in (HECHO_EN if d >= HECHO_CORTO_S else HECHO_EN[:1] if d >= HECHO_MIN_S else ())]
    try:
        medios = [p["en"][0] for p in planos if p["en"]]
        if not pregunta(medios):
            # (24-dic, VISTO) corrida justo detrás de otro programa que usaba la IA, le contestaba el motor de él, que ya se iba:
            # ni una respuesta y «0 malos». Otra vez, con un motor nuevo
            fresco.cerrar()
            time.sleep(HECHO_OTRA_VEZ_S)
            vision_ia._volver["fallo"] = vision_ia._corte["hasta"] = 0.0
            vision_ia._volver_ia()
            fresco = _Fresco(log)
            if not pregunta(medios):
                return None
        for p in planos:                             # lo que ya gusta en su cuadro del medio no gasta más
            if (visto.get("%.2f" % p["en"][0]) or (10,))[0] > HECHO_DUDA if p["en"] else False:
                p["en"] = p["en"][:1]
        pregunta([s for p in planos for s in p["en"]])
    finally:
        fresco.cerrar()
    for p in planos:
        suyas = [(s, visto.get("%.2f" % s)) for s in p.pop("en")]
        p["notas"] = [[s] + list(v) for s, v in suyas if v]
        p["nota"], p["malo"] = plano_hecho_malo([v[:2] for _s, v in suyas if v])
    return planos


def la_conoce(planos):
    """(mejora 2605) ¿Vio el juez lo bastante de esta línea (linea_vista) para que valga «este plano no lo miró nadie»?
    Sin la IA grande, o con una línea de antes de que el juez mirara, no: entonces todo sigue como antes de 2605."""
    return bool(planos) and sum(1 for x in planos if x["n"]) >= LINEA_SABE * len(planos)


def seguidos(planos, junto=6.0):
    """(mejora 2605) Los planos de linea_vista juntados cuando son la misma toma de corrido (una ceremonia partida en
    veinte por sus tomas de apoyo es UN aviso), con el segundo del peor de ellos y "k" = cuántos son."""
    out = []
    for x in planos:
        y = out[-1] if out else None
        if y and y["item"] is x["item"] and y["malo"] == x["malo"] and x["t0"] - y["t1"] <= junto:
            peor = x if (99 if x["nota"] is None else x["nota"]) < (99 if y["nota"] is None else y["nota"]) else y
            out[-1] = dict(y, t1=max(y["t1"], x["t1"]), k=y["k"] + 1, nota=peor["nota"], s=peor["s"])
        else:
            out.append(dict(x, k=1))
    return out


def _mmss(s):
    return "%d:%02d" % (int(s) // 60, int(s) % 60)


def _n(n, uno, varios):
    return "%d %s" % (n, uno if n == 1 else varios)


def texto(sufijo, r):
    """Las líneas del registro de un repaso (lista; vacía si el juez no encontró nada)."""
    n_ = _n
    out = []
    if r.get("seguidos"):
        out.append("%s: %s a otra parte de su toma: enseñaba lo mismo que otro a menos de %d min." % (
            sufijo, n_(r["seguidos"], "plano corrido", "planos corridos"), int(SEGUIDO_S // 60)))
    if r.get("mejorados") or r.get("flojos"):    # (2603)
        out.append("%s: %s que pasaban pero eran flojos (de espaldas, sin nada que destaque): %s." % (
            sufijo, n_(r.get("mejorados", 0) + len(r.get("flojos") or ()), "plano", "planos"), ", ".join(
                x for x in ("%d por otro que el juez ve mejor" % r["mejorados"] if r.get("mejorados") else "",
                            "%d se quedan, no hay nada mejor" % len(r["flojos"]) if r.get("flojos") else "") if x)))
    if r.get("sin_ver"):                         # (2601)
        out.append("%s: %s sin que el juez de cuadros %s viera (%s)." % (
            sufijo, n_(len(r["sin_ver"]), "plano", "planos"), "lo" if len(r["sin_ver"]) == 1 else "los", _por_que(r)))
    if not (r["malos"] or r["vivos"]):
        return out
    if r["malos"]:
        hecho = []
        if r["cambiados"]:
            hecho.append("%s por otro trozo limpio" % n_(r["cambiados"], "cambiado", "cambiados"))
        if r["crecidos"]:
            hecho.append("%s con el plano de al lado, que dura más" % n_(r["crecidos"], "tapado", "tapados"))
        if r["fotos"]:
            hecho.append("%s por una foto de ese momento" % n_(r["fotos"], "cambiado", "cambiados"))
        if r.get("corridos"):
            hecho.append("%s dentro de su toma a donde ya no pisa lo malo" % n_(r["corridos"], "corrido", "corridos"))
        if r.get("dron"):
            hecho.append("%s con el dron de ese momento" % n_(r["dron"], "tapado", "tapados"))
        if r.get("partidos"):
            hecho.append("%s para quedarse con su parte limpia (lo malo de cada uno, ya más corto, va contado en los "
                         "cambios)" % n_(r["partidos"], "partido", "partidos"))
        if r.get("quitados"):
            hecho.append("%s (lo de debajo se ve bien)" % n_(r["quitados"], "apoyo quitado", "apoyos quitados"))
        if r["quedan"]:
            hecho.append("%s: no había con qué cambiarlo%s" % (n_(len(r["quedan"]), "se queda", "se quedan"),
                                                              "" if len(r["quedan"]) == 1 else "s"))
        out.append("%s: el juez (segunda revisión antes de armar) vio %s de %d (%s): %s." % (
            sufijo, n_(r["malos"], "plano malo", "planos malos"), r["vistos"],
            ", ".join("%s %d" % (m, c) for m, c in r["motivos"].most_common(3)), "; ".join(hecho)))
    if r["vivos"]:
        out.append("%s: el juez ve %.0f s malos a la vista en %s en vivo (van enteros; lo demás va tapado)." % (
            sufijo, r["vivos_s"], n_(r["vivos"], "momento", "momentos")))
    if r.get("barridos") or r.get("grande"):
        out.append("%s: el juez miró cuadros frescos de lo dudoso: %s%s." % (
            sufijo, n_(r.get("barridos") or 0, "barrido", "barridos"),
            "; la IA grande miró %s" % n_(r["grande"], "cuadro", "cuadros") if r.get("grande") else ""))
    return out


def no_miro(vistos=0):
    """(2601) Lo que esta revisión pidió y no pudo mirar, y por qué, en una frase («» si nada, o si fue casi nada para los
    cuadros `vistos`): en la sala de espera el juez trabaja callado y lo dice quien lo llamó (motor._juez_adelantado)."""
    tope = max(3, vistos // 20) if vistos else 0
    n = collections.Counter(SIN_MIRAR.values())
    partes = ["no encuentro %s de video (¿se movió la carpeta?)" % _n(len(FALTAN), "archivo", "archivos")] if FALTAN else []
    if n["ia"] > tope:
        partes.append("la IA no contestó en %s, que se miran al armar" % _n(n["ia"], "cuadro", "cuadros"))
    if n["cuadro"] > tope:
        partes.append("de %s no salió la imagen" % _n(n["cuadro"], "cuadro", "cuadros"))
    return "; ".join(partes)


def _por_que(r):
    """(2601) Por qué nadie miró esos planos: su video no está en su carpeta, la IA no abrió o dejó de contestar."""
    n = sum(1 for _t, it in r["sin_ver"] if (it or {}).get("ruta") in FALTAN)
    ia = "la IA grande no abrió: solo las medidas" if r.get("sin_ia") else "la IA dejó de contestar"
    return ia if not n else "no encuentro su video" + (
        "" if n == len(r["sin_ver"]) else " en %d; en los demás, %s" % (n, ia))


def aviso_de(sufijo, r, corto=None):
    """El AVISO de lo que se queda malo (None si nada): dónde y por qué, para revisarlo antes de entregar. (2601) Y de
    lo que nadie llegó a mirar porque la IA dejó de contestar o su video no está en su carpeta."""
    sin_ver = [x for x in r.get("sin_ver") or () if not r.get("sin_ia") or (x[1] or {}).get("ruta") in FALTAN]
    if not r["quedan"] and not sin_ver:
        return None
    if corto is None:
        try:
            import nota_plan
            corto = lambda it: nota_plan.nombre_corto(it.get("ruta") or "")    # noqa: E731
        except Exception:
            corto = None
    nombre = corto or (lambda it: os.path.basename(it.get("ruta") or "")[:24])
    partes = []
    if r["quedan"]:
        partes.append("%d plano%s que el juez da por malo%s y no hubo con qué cambiar: %s%s" % (
            len(r["quedan"]), "" if len(r["quedan"]) == 1 else "s", "" if len(r["quedan"]) == 1 else "s",
            ", ".join("%s (%s, %s)" % (_mmss(t), nombre(it), m) for t, it, m in r["quedan"][:6]),
            "…" if len(r["quedan"]) > 6 else ""))
    if sin_ver:
        partes.append("%s que el juez no llegó a mirar (%s): %s%s" % (
            _n(len(sin_ver), "plano", "planos"), _por_que(dict(r, sin_ver=sin_ver)),
            ", ".join("%s (%s)" % (_mmss(t), nombre(it)) for t, it in sin_ver[:8]),
            "…" if len(sin_ver) > 8 else ""))
    return "%s: %s" % (sufijo, "; ".join(partes))

# -*- coding: utf-8 -*-
"""
ia_tomas.py - Mas IA mirando cada toma, sin preguntarle a Gemma (30-nov, la persona: «APLICA TODO» a las mejoras
propuestas para analizar las tomas). En un hilo del analisis, como caras y el oido; cada 2 s de cada video y cada foto:

    1. BELLEZA   CLIP ViT-L/14 (openai, MIT) + el predictor de estetica de LAION (sac+logos+ava1-l14-linearMSE, en
                 recursos/modelos): nota 1-10 de composicion y luz -> «la mejor de las buenas» (build_trailers._serie,
                 intro y foto final).
    2. HUELLA    la misma huella de CLIP (768 numeros): tomas casi iguales de camaras distintas (el limite de escenas
                 las cuenta juntas: build_trailers.escena_llena) y momentos clave por texto (beso, anillos, pastel,
                 vals, brindis...) sin IntelliSearch -> suben la emocion.
    3. EMOCION   HSEmotion (enet_b0_8_best_vgaf.onnx, Apache 2.0) sobre las caras de YuNet (caras.detectar): alegria,
                 llanto, sorpresa -> los «mas emotivos» de la camara lenta.

CLIP corre en la GPU con el Python de CineCaptions (motor_clip.py, como servidor_gemma); HSEmotion en la CPU
(onnxruntime). Sin CLIP hace solo la emocion; sin nada, nada (el armado no cambia).

Queda en el cache de cada archivo: d["ia_tomas"] = {"v", "paso", "nota": [...], "emo": [...], "clave": [[t, que, p]],
"mom": {MAQUILLAJE, IGLESIA, FIESTA}, "vistas": [[palabra, p]] (mejora 2301)} (fotos: un solo valor en cada lista) y las huellas en datos/analisis/huellas_tomas.json.

    analizar(tomas, log)  -> mira las que faltan (falta(d)); apagar() suelta la GPU
    TRAILER_IA_TOMAS=0 lo apaga
"""
import base64
import io
import json
import os
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import rutas

VERSION = 4                     # 2: frases y umbral de los momentos clave afinados en la XV del 21-nov
#                                 3 (7-dic): los momentos de una boda y unos XV (velas, zapatillas, corona, arras...)
#                                 4 (7-dic): umbral propio de la «entrada» (CLAVE_MIN_POR)
VERSION_SOLO_FRASES = (2, 3)    # de estas a VERSION solo cambian las frases: se recalcula con la huella guardada
PASO = 2.0                      # un cuadro cada 2 s
MAX_CUADROS = 240               # tomas muy largas: el paso crece (8 min a 2 s; una de 30 min, cada 7,5 s)
LADO = 960                      # los cuadros se leen asi (las caras chicas siguen viendose)
LADO_CLIP = 336                 # lo que viaja a CLIP (el lo deja en 224)
HILOS = 3                       # videos a la vez (caras y el oido tambien usan la CPU)
LOTE = 32                       # imagenes por pedido a CLIP
CLIP_CPU = False                # (30-nov) modo liviano con tarjeta de menos de 2,5 GB: CLIP en el procesador
EMO_MODELO = "enet_b0_8_best_vgaf.onnx"
ESTETICA = "sac+logos+ava1-l14-linearMSE.pth"
# HSEmotion (8 clases, AffectNet): Anger, Contempt, Disgust, Fear, Happiness, Neutral, Sadness, Surprise
EMO_PESO = (0.15, 0.0, 0.0, 0.2, 1.0, 0.0, 0.85, 0.6)
# (31-dic, mejora 3307) la hermana grande (EfficientNet-B2). La chica llamaba «tristeza» a quien solo mira hacia abajo. MEDIDO en 384 caras de
# las bodas 62 y 72 y del XV 19-dic, etiquetadas a ojo antes de pasarlas por ninguna: desde 0,35 la chica da 40 de 48 con emoción, 52 de 200
# serias y 22 de 72 borrosas; la grande, 43, 13 y 3 (y mejora en cada boda por separado). El «asco» en una fiesta es una risa o un llanto que
# arruga la cara. Los cinco llantos vistos en 3.805 cuadros pasan el corte, pero no salen más altos que una sonrisa
EMO_GRANDE = "enet_b2_8.onnx"
EMO_GRANDE_LADO = 260
EMO_GRANDE_PESO = (0.0, 0.0, 0.5, 0.0, 1.0, 0.0, 0.5, 0.6)
EMO_GRANDE_ESCALA = (0.35, 3.93)  # responde más bajo (casi nunca pasa de 0,55): desde el corte se estira, y 0,9 es tan raro como con la chica
# probabilidad (entre todas las frases) desde la que se marca un momento clave. (30-nov, XV 21-nov) con 0,55 marco
# «pastel» en gente de pie junto a una mesa alta (0,56); el vals de la festejada dio 0,71 y 0,98. Con las frases de
# ahora, en las 370 tomas y fotos: unas tortugas como «primer baile» 0,65 y un señor bailando solo 0,68; lo bueno (vals
# con el papa, bendicion, abrazos, brindis, pastel) de 0,71 a 0,99
CLAVE_MIN = 0.70
# (7-dic, MEDIDO en la boda del 28-nov) «entrada» con 0,70 marcaba 74 archivos (cualquier foto de la novia caminando);
# desde 0,85 quedan 30 y el tramo más denso es la entrada de verdad (analizar_material.UNICOS deja solo ese)
CLAVE_MIN_POR = {"entrada": 0.85}
# (17-dic, mejora 2359; la persona: «usa los mejores modelos y grandes») con SigLIP 2 GRANDE (so400m, el que ya mira la
# calidad de cada cuadro) los momentos clave salen de SU huella y sus frases (escala propia, ~110) desde este corte.
# MEDIDO en 60 cuadros del XV 13-dic y la boda 27-nov etiquetados a ojo (32 con un momento clave): CLIP con 0,70 da 5
# bien y 7 falsos (casi todos «aplausos» en invitados sentados); SigLIP 2 grande con 0,70, 8 bien y 5 falsos, y con 0,60,
# 14 bien y 4 falsos (contando «vals» en los novios bailando, que en la boda es el primer baile). CLIP queda si no está
# la grande (la base ya se midió peor: 1 de 6)
CLAVE_MIN_SIG = 0.60
# (31-dic, mejora 3306; la persona: «usa los modelos más grandes… solo entran si aciertan igual o más») lo mismo con las dos IA GIGANTES
# juntas (SigLIP 2 gigante + CLIP bigG, _juntas_carpetas). MEDIDO por el motor (cuadros a LADO_CLIP) contra la verdad a ojo de las bodas
# 62, 72 y 82 y el XV 19-dic: ciertos de cada 100 que marca 63 · 48 · 83 · 78 -> 68 · 51 · 87 · 77; de los que hay, encuentra
# 39 · 38 · 64 · 44 -> 41 · 38 · 67 · 52. En las bodas la «entrada» va con el mismo corte (con 0,85 se perdían 15 de 22 en la 72); en unos
# XV se queda en CLAVE_MIN_POR
CLAVE_MIN_JUNTAS = 0.53
# (15-dic, mejora 1541 de las 1000, #141 «la 12B condiciona a CLIP en su toma») la 12B mira la toma entera y dice su
# momento clave (vision_ia.detalle «clave»); CLIP mira cada 2 s. Si dijo «ninguno», los pasos que ELLA podía nombrar en
# ese tipo de evento solo cuentan desde CLAVE_12B_SUBE (lo que no está en su lista —aplausos, abrazo, bendición, lazo,
# liga— sigue igual). Lo quitado queda en «clave_fuera» con su motivo («12b: ninguno»). MEDIDO en la boda 14-nov con las
# huellas guardadas: salen 7 marcas y las 7 eran cosas (la mesa de las tarjetas y el libro de firmas como «firma», los
# letreros de madera como «beso», el niño de los anillos como «salida»); en los planes, el 3 min ya no pone un letrero
# como su «beso» ni el 15 min la mesa de tarjetas como su «firma». Los «anillos» NO (las manos de los novios con los
# anillos, 073, son ese paso aunque la 12B diga que no pasa nada: sin ellas el 1 min se quedaba sin anillos). Probado y
# NO puesto: bajar a 0,5 lo que la 12B sí nombró (6 de 8 bien, pero el «primer baile» era la novia mirando una pantalla,
# y la marca del pastel a 0,58 tapaba la de X-CLIP a 0,93 —analizar_material._claves_con_acciones— y el pastel se iba
# del 15 y el 30 min). CLAVE_12B: la clave de CLIP -> los nombres de la 12B (vision_ia.DETALLE_CLAVES)
CLAVE_12B_V = 2                 # (2: la de las pruebas del 15-dic, con lo que bajaba, quedó en los flujos :trailer)
CLAVE_12B_SUBE = 0.9
CLAVE_12B = {"beso": ("beso",), "pastel": ("pastel",), "brindis": ("brindis",),
             "primer baile": ("primer_baile", "vals"), "vals": ("vals", "primer_baile"), "entrada": ("entrada",),
             "firma": ("firma",), "salida": ("salida",), "ramo": ("ramo",), "zapatillas": ("zapatilla",),
             "corona": ("coronacion",), "muneca": ("ultima_muneca",), "sorpresa": ("baile_sorpresa",)}
# (etiqueta, frase para CLIP). Las de etiqueta None compiten pero no marcan (lo de todos los dias de un evento)
FRASES = (
    ("beso", "a photo of a bride and groom kissing"),
    ("anillos", "a close-up photo of hands exchanging wedding rings"),
    ("pastel", "a photo of people cutting a cake at a party"),
    ("primer baile", "a photo of a couple slow dancing together on the dance floor"),
    # (30-nov, XV 21-nov) «a girl in a ball gown dancing a waltz» dio 186 de 228 claves: cualquier vestido de XV (hasta
    # colgado, en el maquillaje, o visto desde el dron). Ahora pide bailar CON alguien y compite con el vestido quieto
    ("vals", "a photo of a girl in a ball gown dancing hand in hand with a man on the dance floor"),
    ("brindis", "a photo of people raising their glasses for a toast"),
    ("aplausos", "a photo of guests clapping and cheering"),
    ("llanto", "a photo of a person crying with emotion"),
    ("abrazo", "a photo of two people hugging emotionally"),
    ("bendicion", "a photo of a priest blessing a couple at the altar"),
    # (7-dic, la persona: «en el análisis de las tomas debes saber qué es cada momento para armar la historia») lo que
    # pasa en una boda y unos XV en Guatemala, en el orden del día (build_trailers.EN_VIVO_CLAVE_ORDEN)
    ("entrada", "a photo of a bride walking down the church aisle on her father's arm"),
    ("arras", "a close-up photo of a groom pouring gold coins into the bride's hands"),
    ("lazo", "a photo of a bride and groom kneeling at the altar with a rosary lasso over their shoulders"),
    ("firma", "a photo of a couple signing a marriage certificate at a table"),
    ("salida", "a photo of newlyweds walking out while guests throw petals, rice or confetti at them"),
    ("zapatillas", "a photo of a father kneeling and changing the shoes of a girl in a ball gown"),
    ("corona", "a photo of a girl in a ball gown receiving a tiara crown on her head"),
    ("muneca", "a photo of a girl in a ball gown holding a doll"),
    ("velas", "a photo of a girl in a ball gown with family members holding lit candles"),
    ("sorpresa", "a photo of a group of young people performing a choreographed dance on the dance floor"),
    ("ramo", "a photo of a bride tossing her bouquet to a group of single women"),
    ("liga", "a photo of a groom removing the garter from the bride's leg"),
    ("hora loca", "a photo of a crazy party with people in funny hats, masks, wigs and glow sticks"),
    (None, "a photo of a ball gown dress hanging"),
    (None, "a photo of a girl in a ball gown posing for the camera"),
    (None, "a photo of a girl in a ball gown walking or standing"),
    (None, "an aerial photo taken by a drone"),
    (None, "a photo of animals, plants or nature"),
    (None, "a photo of people sitting in church pews"),
    (None, "a photo of people sitting at tables"),
    (None, "a photo of people standing and talking at a party"),
    (None, "a photo of a table with drinks or a photo booth"),
    (None, "a photo of people walking"),
    (None, "a photo of an empty room"),
    (None, "a photo of the floor"),
    (None, "a photo of decorations"),
    (None, "a photo of a woman getting her makeup done"),
    (None, "a photo of the inside of a church"),
    (None, "a photo of a party with colored lights"),
    (None, "a photo of a person talking"),
    (None, "a photo of a photographer holding a camera"),
)
# (22-dic, mejora 2560) MÁS FRASES, solo para SigLIP 2 grande, y la decisión por FAMILIAS (_por_familia). MEDIDO a ojo y a
# ciegas en tres eventos (XV 19-dic, XV 13-dic y una boda): 463 cuadros en tres muestras (la tercera, de cuadros que no se
# habían mirado al elegir las frases) y 290 ventanas de 4 s, ya con la 12B y los filtros de analizar_material. Marcas
# ciertas 141 -> 226, FALSAS 114 -> 42, momentos de verdad sin marcar 95 -> 23; en las ventanas el brindis 0 -> 10 de 13,
# el abrazo 1 -> 5 de 7 y el baile 14 -> 32 de 43. Lo que más se corrige: «velas» era SIEMPRE falsa (la quinceañera
# sentada en misa junto a la corona de Adviento, una fogata), «sorpresa» eran parejas bailando, y nadie veía el brindis de
# la familia parada con copas. Quitadas una por una: estas son las que hacen falta. Probado y NO puesto (no cambia o quita
# más ciertas que falsas): filas de gente parada, la pista vacía, siluetas, la madrina con el anillo, el beso de la mamá,
# la novia con el ramo en la mano, misa sentada, gente que aplaude
FRASES_2560 = (
    (None, "a photo of a girl in a ball gown kneeling in a church"),
    (None, "a photo of people around a campfire at night"),
    (None, "a photo of a live band playing on a stage"),
    (None, "a photo of people waving ribbon wands"),
    (None, "a photo of a girl in a ball gown posing with her family at the church altar"),
    ("baile", "a photo of couples dancing together at a party"),
    ("baile", "a photo of a crowd of people dancing on a dance floor"),
    ("entrada", "a photo of a girl in a ball gown walking down the church aisle"),
    ("abrazo", "a photo of a girl in a ball gown hugging her mother"),
    ("brindis", "a photo of a family toasting with a girl in a ball gown"),
    ("pastel", "a photo of people eating cake"),
)
# el vals, la coreografía y la pista llena se reparten la probabilidad entre ellas y ninguna pasaba el corte: juntas sí
CLAVE_FAMILIA = {"vals": "bailar", "primer baile": "bailar", "baile": "bailar", "sorpresa": "bailar",
                 "hora loca": "bailar"}
CLAVE_JUNTAS = ("bailar", "abrazo")       # bailar abrazados: el corte lo pasan entre las dos y se llama como la mayor
# lo que ya tiene sus rivales no espera a la 12B (mejora 1541, abajo): MEDIDO con estas frases, donde ella dijo «ninguno»
# su corte de 0,9 sacaba 42 marcas ciertas (el baile sorpresa, la pista, el brindis a contraluz) y 4 falsas
CLAVE_SIN_12B = frozenset(CLAVE_FAMILIA) | {e for e, _ in FRASES_2560 if e}
# (1.9.28) GENTE: cuanto de cada cuadro es de PERSONAS (CLIP, suave contra cosas sin nadie). MEDIDO en el de 1 min de la
# boda 14-nov: 43-48 de 60 s eran sillas vacias, el arco, letreros, el vestido colgado (lo quieto y nitido gana al
# puntaje); un video de evento cuenta lo que hace la GENTE
GENTE_SI = ("a photo of people at a wedding or party", "a photo of a bride", "a close-up photo of a person's face",
            "a photo of a couple", "a photo of guests dancing or celebrating", "a photo of a person getting ready")
GENTE_NO = ("a photo of empty chairs", "a photo of decorations without people", "a photo of a dress hanging",
            "a photo of a sign or a picture frame", "a photo of a cake or a table without people",
            "a photo of plants, flowers or a garden without people", "a photo of an empty room or venue")
# (7-dic, la persona viendo las vistas previas de las plantillas automáticas: «hay tomas incoherentes, debes analizarlo
# bien») FESTEJADA: cuánto de cada cuadro es de la festejada / los novios (CLIP, suave contra lo que no lo es). MEDIDO
# en 29 tramos de la boda del 28-nov vistos a ojo: los 15 de los novios (firmando, en el altar, el beso, la bendición,
# cortando el pastel, la novia arreglándose) 0,55-0,99; los 14 sin ellos (el paje, la planta del árbol, la señora al
# teléfono, la mesa de regalos, testigos firmando, invitadas de espaldas) 0,00-0,48. Con «los novios firmando» en las de
# sí, los testigos firmando salían de ella (0,8-1,0): por eso la firma va como «el novio firmando junto a la novia de
# velo». El «prota» del archivo (por caras) fallaba: el beso con velo no era de ella. En res["festejada"], 0-1 por
# cuadro; FESTEJADA_V sube si cambian las frases (se recalcula con la huella guardada)
FESTEJADA_SI = ("a photo of a bride in a white wedding dress", "a photo of the bride and groom together",
                "a photo of a groom next to his bride", "a photo of a quinceanera girl in a ball gown",
                "a photo of a bride and groom cutting their wedding cake", "a photo of a bride with a veil",
                "a photo of a groom signing next to his bride in a white veil")
FESTEJADA_NO = ("a photo of wedding guests sitting at tables", "a photo of a woman talking on a telephone",
                "a photo of guests standing and chatting", "a photo of a table with objects and decorations",
                "a photo of trees and a path outdoors", "a photo of a little boy in a suit",
                "a photo of an older woman", "a photo of a wedding guest in an elegant dress",
                "a photo of a plant in a pot", "a photo of a building from above",
                "a photo of a guest signing a document", "a photo of a woman in a black dress seen from behind")
FESTEJADA_V = 1
# (15-dic, mejora 1444 de las 1000) fotos impresas, cuadros y pantallas no son la festejada. MEDIDO con las huellas
# guardadas de la boda 14-nov (2.052 cuadros; hoja de los 41 que cruzan 0,5, armar_ref.FESTEJADA_MIN): 40 dejan de
# contar y 39 eran anillos en su caja, letreros, las letras LOVE, la mesa con la foto de los novios y sillas; 1 de los
# novios bajó 0,50 -> 0,49. Con ella encendida la versión es FESTEJADA_V + 1 (_refestejada lo recalcula con la huella)
FESTEJADA_NO_1444 = ("a framed photograph on a table", "a printed photo held in hands", "a picture on a screen")
# (15-dic, mejora 1551 de las 1000, #151 «la festejada por tres») los anillos en su caja, los letreros y el pastel solo
# NO son la festejada. MEDIDO con las huellas guardadas de la boda 14-nov: en las tomas que la 12B llama «objeto» el 38 %
# de los cuadros daba festejada >= 0,8 y el 51 % >= 0,5; con estas negativas 28 % y 33 % («lugar» 19 -> 10 %); «novia»
# (77 %) y «novios» (69 %) no cambian. Probado y NO puesto: «a wedding dress on a hanger» (dejaba los objetos en 9 %, pero
# bajaba a la novia JUNTO al vestido colgado —051-055, 078 con el velo— de 0,99 a 0,06-0,79: 14 de 18 cuadros que caían
# de 0,8 eran ella). El vestido solo, los novios de juguete y las letras los baja la segunda voz (abajo).
FESTEJADA_NO_1551 = ("a close-up photo of wedding rings in a jewelry box", "a photo of a wooden sign with words",
                     "a photo of a wedding cake without people")
# y la segunda voz: lo que dijo la 12B de la toma entera (vision_ia.detalle). Si el sujeto es un «objeto» o el «lugar» y
# no pasa ningún momento clave, ahí no está la festejada (lo que CLIP aún confunde: los novios de juguete del pastel, las
# letras D&I, el vestido de lado; 21 de 24 en la hoja de lo que quedaba). La tercera (las caras de ArcFace por archivo)
# NO se usa: la mesa con la foto enmarcada de los novios (048) los «reconoce» y a los novios del pastel (087) no.
FESTEJADA_TOPE_12B = 0.45      # por debajo de armar_ref.FESTEJADA_MIN (0,5)
FESTEJADA_QUIEN_NO = ("objeto", "lugar")
# (15-dic, mejora 1558 de las 1000, #158 «la gente, por caras y CLIP juntas») CLIP veía GENTE en los anillos en su caja
# (0,97-0,99), la mesa puesta con la foto de los novios, las letras LOVE y los letreros. MEDIDO en la boda 14-nov con las
# huellas guardadas: en las tomas que la 12B llama «objeto» el 42 % de los cuadros daba gente >= 0,6 (en la hoja de 24,
# 20 eran cosas); con estas negativas 18 % (hoja: 5 -> 19 aciertos de 24) y «lugar» 56 -> 40 %; «novia» 85 %, «novios»
# 94 % e «invitados» 97 % no cambian; de 32 cuadros que bajan de 0,6, 29 eran cosas. Las CARAS no suben la gente: de 78
# cuadros con cara en tomas «objeto», casi todos eran fotos impresas sobre la mesa (las sube la mejora 1460 a nada).
# Sin «a photo of the ground» ni «a dress on a hanger» (bajaban a los novios caminando y a la novia junto al vestido) y
# la mesa «vacía» (con «a table set with glasses and a framed photo» bajaban los novios brindando en su mesa).
# APAGADA DE FÁBRICA: la etiqueta mejora, pero en el plan (nota_del_plan, en seco) los anillos en su caja pasan a ser
# «detalle» (analizar_material._detalles: gente < 0,3 rescata los cuadros «sin cara») y en el 15 min entran dos tomas de
# cosas (anillos, vestido) y salen tres de la novia arreglándose (018, 021, 053) y la firma (077); el 30 min gana a la
# novia (020, 021, 082) pero también 5 tomas de cosas o del lugar. Encenderla cuando el plan pese los detalles aparte.
GENTE_NO_1558 =("a close-up photo of wedding rings in a jewelry box", "a photo of an empty table setting with glasses and plates",
                 "a photo of big illuminated letters", "a photo of a wooden sign with words")
GENTE_V = 1
# (15-dic, mejora 1460 de las 1000, #60 «caras que no son del evento») la cara de una foto impresa, un cuadro, la figura
# del pastel o el dibujo de un letrero no da EMOCIÓN: HSEmotion veía 0,8-1,0 en la foto de los novios sobre la mesa (048:
# 0,92-1,00, 50 cuadros). El cuadro donde CLIP no ve gente (la serie «gente», ya con la 1558) queda con emoción 0; lo de
# antes se guarda en «emo_sin_gente» ([[cuadro, emoción]]) y vuelve si se apaga. MEDIDO en la boda 14-nov: con gente
# < 0,3 salen 37 de 1.051 cuadros con cara (19 de ellos >= 0,6) y en la hoja de 32 todos eran fotos impresas, el cuadro
# del difunto, los novios de juguete del pastel y el vestido; con < 0,4 caían también 2 fotos de la novia junto al
# vestido colgado (0,37). Probado y NO puesto: CLIP «foto impresa» contra «gente» (atrapaba a los novios en su mesa con
# las fotos de los niños delante, 0,59-0,98, y a la novia con una foto en la mano)
EMO_GENTE_MIN = 0.3
EMO_GENTE_V = 1


def _activa(n, fabrica=True):
    """mejoras.activa(n); una mejora aún sin registrar (mejoras.TABLA) va como `fabrica`, salvo TRAILER_MEJORA_n."""
    try:
        import mejoras
        if int(n) not in getattr(mejoras, "TABLA", {}) and os.environ.get("TRAILER_MEJORA_%d" % int(n)) not in ("0", "1"):
            return fabrica
        return mejoras.activa(n)
    except Exception:
        return fabrica


def _con_1444():
    return _activa(1444)


def festejada_v():
    """La versión de «festejada» de hoy (FESTEJADA_V, +1 con las negativas de la mejora 1444, +4 con las de la 1551:
    cada combinación, su número; +4 y no +2 porque las pruebas del 15-dic dejaron «4» con otra lista de frases en los
    flujos :trailer de la boda 14-nov)."""
    return FESTEJADA_V + (1 if _con_1444() else 0) + (4 if _activa(1551) else 0)


def _festejada_no():
    return tuple(FESTEJADA_NO) + (FESTEJADA_NO_1444 if _con_1444() else ()) + \
        (FESTEJADA_NO_1551 if _activa(1551) else ())


def gente_v():
    """La versión de «gente» de hoy (GENTE_V, +1 con las negativas de la mejora 1558)."""
    return GENTE_V + (1 if _activa(1558, False) else 0)


def _gente_no():
    return tuple(GENTE_NO) + (GENTE_NO_1558 if _activa(1558, False) else ())


def _detalle(d):
    """Lo que dijo la IA grande (Gemma 4 12B) de la toma entera (vision_ia.detalle: quien, clave...) o {}. Lo de la E4B
    (cuando la grande no cabe) no cuenta: lo medido fue con la 12B."""
    det = (d.get("ia") or {}).get("detalle") if isinstance(d.get("ia"), dict) else None
    return det if isinstance(det, dict) and det.get("quien") and det.get("ia") == "12B" else {}


def _tope_12b(det):
    """(mejora 1551) True si la 12B dice que en la toma no está la festejada: un objeto o el lugar, sin momento clave."""
    return bool(det) and det.get("quien") in FESTEJADA_QUIEN_NO and str(det.get("clave") or "ninguno") == "ninguno"


def _festejada_12b(det):
    """La marca de la festejada con la 12B (mejora 1551): con su detalle, 1; sin él (o apagada), None."""
    return 1 if det and _activa(1551) else None


# (1.9.28) CALIDAD con SigLIP 2 (como CLIP-IQA: cada cuadro contra pares de frases buena / mala; DOVER, que lo hace con
# una red propia, tiene licencia solo para uso no comercial): 0-1 por cuadro en res["cal"]
CALIDAD = (("a sharp, in focus, high quality photo", "a blurry, out of focus, low quality photo"),
           ("a well exposed photo with nice light", "a dark, underexposed or overexposed photo"),
           ("a clean, clear photo", "a grainy, noisy photo"),
           ("a well framed, beautiful photo", "a badly framed photo of nothing in particular"))
MOMENTOS = (("MAQUILLAJE", "a photo of a woman getting ready, makeup and hair styling"),
            ("IGLESIA", "a photo of a religious ceremony inside a church"),
            ("FIESTA", "a photo of a reception party with guests, music and dancing"))
# (16-dic, mejora 2301, la persona: «compara las IA locales y la IA Better de IntelliSearch: cuál sí te sirve») LO QUE SE
# VE, en palabras para buscar en DaVinci (Palabras clave del clip) y en el archivo. MEDIDO en 36 tomas de la boda 14-nov
# revisadas a ojo: IntelliSearch Better ve lo mismo que CLIP/SigLIP (agrupa 0,80 contra 0,81-0,83) y su buscador no se
# puede leer por el API; buscando en ESPAÑOL, CLIP acierta 45 %, SigLIP 2 (multilingüe) 91 %, y las palabras de Gemma
# + SigLIP 33 de 33. En 88 tomas: SigLIP casi nunca contradice a Gemma; de 11 palabras que solo puso SigLIP, 9 bien.
# Frases en español a propósito; umbral alto (probabilidad propia de SigLIP): pocas palabras, pero ciertas.
VISTAS = (("anillos", "anillos de boda en una caja"), ("vestido", "vestido de novia colgado"),
          ("maquillaje", "maquillaje y peinado de una mujer"), ("baile", "pareja bailando"),
          ("letras LOVE", "letras LOVE iluminadas"), ("niños", "un niño"),
          ("micrófono", "una persona hablando por micrófono"), ("sillas", "sillas blancas vacías en la ceremonia"),
          ("invitados", "invitados sentados"), ("caja de tarjetas", "caja de madera para tarjetas"),
          ("fotos enmarcadas", "fotos enmarcadas en la mesa"), ("manos", "manos de cerca"),
          ("letrero", "letrero en un caballete"), ("pastel", "pastel de boda"), ("beso", "una pareja besándose"),
          ("brindis", "brindis con copas de champán"), ("ramo", "ramo de flores de la novia"),
          ("zapatos", "zapatos de mujer"), ("iglesia", "interior de una iglesia con bancas"),
          ("altar", "altar decorado con flores"), ("auto", "auto decorado para la boda"),
          ("chispas", "chispas o fuegos artificiales"), ("corona", "corona o tiara"),
          ("toma aérea", "vista aérea desde un dron"), ("mesa decorada", "mesa de banquete decorada"),
          ("pista de baile", "pista de baile con luces de colores"), ("firma", "persona firmando un documento"),
          ("velo", "novia con velo"), ("globos", "globos de colores"), ("toga", "toga y birrete de graduación"))
VISTA_MIN = 0.10
# (16-dic, mejora 2302) con SigLIP 2 grande (so400m-384) el mismo umbral: MEDIDO por el motor en las 36 tomas de la prueba
# de IntelliSearch, a 0,10 la palabra de su tipo sale en 26 de 33 (la base 24) con 42 palabras en total (la base 36);
# arregla «letrero» en la caja de tarjetas y suma niños, micrófono y fotos enmarcadas. A 0,05: 28/33 pero 55 palabras
VISTA_MIN_GRANDE = 0.10
# (31-dic, mejora 3306) con la gigante, 0,07: en las 4 (bodas 62, 72 y 82, XV 19-dic) ciertas 73 -> 75 % y encuentra 83 -> 108 de 170
VISTA_MIN_JUNTAS = 0.07

_m = {"proc": None, "probado": 0.0, "textos": None, "momentos": None}
_candado = threading.Lock()
_candado_huellas = threading.Lock()
_emo_ses = {}


def _modelo(nombre):
    return os.path.join(rutas.RECURSOS, "modelos", nombre)


# (1-dic) Primero lo PROPIO (DATOS/ia: el motor y los modelos que el programa baja solo, ia_propia) y despues lo de
# CineCaptions (motor_qwen y la cache de Hugging Face)
def _python():
    return __import__("ia_propia").python_torch()


def _clip_snapshot():
    return __import__("ia_propia").modelo("clip")


def _grandes_caben():
    """(16-dic, mejoras 2302/2303) las IA grandes de las tomas solo con NVIDIA, sin el modo liviano ni el ahorro de
    memoria de video (tarjetas de menos de 8 GB)."""
    if CLIP_CPU or os.environ.get("TRAILER_VRAM_AHORRO") == "1":
        return False
    try:
        r = __import__("rendimiento")
        return not r.liviano() and not r.cuda_vieja()
    except Exception:
        return False


TARJETA_GRANDES_GB = 12.0      # (17-dic) desde cuánta memoria de video van la mezcla de acciones y Florence-2 grande


def tarjeta_para_grandes():
    """(17-dic, mejoras 2356 y 2357) ¿Caben las IA grandes del «detalle» (VideoPrism en las acciones, Florence-2
    grande)? MEDIDO con la RTX 5070 Ti de 16 GB: el motor llega a 7,1 GB con todo (antes 5,0); con Florence grande en una
    tarjeta de 8-10 GB no entra. Con menos de TARJETA_GRANDES_GB siguen X-CLIP grande sola y Florence base."""
    if not _grandes_caben():
        return False
    try:
        return (__import__("rendimiento").vram_cuda_gb() or 0) >= TARJETA_GRANDES_GB
    except Exception:
        return False


# (17-dic, MEDIDO por proceso con el contador de Windows en un análisis aislado, RTX 5070 Ti de 16 GB) lo que llega a
# ocupar el motor de CLIP en el «detalle» (Florence-2 y las acciones): con las IA grandes 7,9 GB; sin ellas ~5 GB
VRAM_DETALLE_GB = (8.0, 5.0)


def vram_detalle_gb():
    """(17-dic) Memoria de video que va a necesitar el «detalle» (analizar_material._soltar_gemma_si_llena)."""
    return VRAM_DETALLE_GB[0] if tarjeta_para_grandes() else VRAM_DETALLE_GB[1]


def _siglip_snapshot():
    """(1.9.28) SigLIP 2 (google/siglip2-base-patch16-224, 1,5 GB) o None. (16-dic, mejora 2302) con NVIDIA y la grande
    en DATOS/ia/modelos/siglip_grande (google/siglip2-so400m-patch14-384, 4,5 GB, Apache 2.0), esa: MEDIDO en las 36
    tomas de la prueba de IntelliSearch, buscar en español con 1-2 palabras 67 -> 88 %, frase larga 94 -> 100 %."""
    ip = __import__("ia_propia")
    if _activa(2302) and _grandes_caben():
        g = ip.modelo("siglip_grande")
        if g:
            return g
    return ip.modelo("siglip")


# (31-dic, mejora 3306) LAS DOS GIGANTES JUNTAS: SigLIP 2 gigante (google/siglip2-giant-opt-patch16-384) y CLIP bigG (LAION), en una
# sola huella (motor_clip.juntas), para los momentos clave, el momento del día, la festejada, lo que se ve, la calidad, la belleza y las
# frases de los capítulos. Las acciones NO: medida, su segunda voz acierta menos con ellas (71 -> 59 % en la boda 62, 69 -> 51 % en la
# 72), así que SigLIP 2 grande sigue mirando y dejando su huella (huellas_sig.json); la de las gigantes va aparte (huellas_juntas.json) y
# lo ya analizado con la grande sigue igual, con su huella y sus cortes. Sus frases son fijas y van ya calculadas (frases_juntas.npz):
# solo se carga la parte que mira
LARGO_JUNTAS = 2816
ESCALA_JUNTAS = 104.09375        # la media de las dos escalas (motor_clip.ESCALAS_JUNTAS): la huella y las frases son de largo 1
SESGO_JUNTAS = -15.984375        # el de la gigante, para VISTAS (sus frases van solo con la parte de la gigante)
JUNTAS_TARJETA_GB = 15.0         # la tarjeta más chica (una de 16 GB dice 15,9)
JUNTAS_LIBRE_GB = 8.5            # lo que piden libre al cargarse, con lo demás del motor ya puesto (MEDIDO: 7,7 de pico; el motor, 12 en total)


def _juntas_carpetas():
    """(carpeta de SigLIP 2 gigante, carpeta de CLIP bigG), o None: apagada, sin tarjeta para ellas, sin sus archivos o sin sus frases."""
    if not (_activa(3306) and _activa(2359) and _activa(2360) and _activa(2361) and tarjeta_para_grandes()):
        return None
    try:
        if (__import__("rendimiento").vram_cuda_gb() or 0) < JUNTAS_TARJETA_GB:
            return None
        ip = __import__("ia_propia")
        g, b = ip.modelo("siglip_gigante"), ip.modelo("clip_bigg")
    except Exception:
        return None
    return (g, b) if g and b and _textos_juntas() else None


def _hay_sitio_juntas(espera_s=20.0):
    """¿Entran ahora en la tarjeta? Espera un poco a que se suelte lo que se acaba de cerrar (la IA grande)."""
    if _m.get("juntas_puestas"):
        return True
    fin = time.time() + espera_s
    while True:
        try:
            libre = __import__("rendimiento").vram_libre_gb()
        except Exception:
            libre = None
        if libre is None or libre >= JUNTAS_LIBRE_GB:
            return True
        if time.time() >= fin:
            return False
        time.sleep(1.0)


def soltar_juntas():
    """Las saca de la tarjeta (antes de la IA grande): el motor sigue con lo demás."""
    if _m.pop("juntas_puestas", None):
        _pedir({"suelta_juntas": 1}, 60.0)


def frases_de_las_juntas():
    """(las frases que se comparan con las dos, las de VISTAS): lo que tiene que traer frases_juntas.npz (herramientas/frases_juntas.py)."""
    import frases_capitulo as fc
    todas = [f for _, f in FRASES + FRASES_2560 + MOMENTOS] + [x for par in CALIDAD for x in par]
    todas += list(FESTEJADA_SI + FESTEJADA_NO + FESTEJADA_NO_1444 + FESTEJADA_NO_1551 + FESTEJADA_NO_SIG)
    todas += [f for d in (fc.GRUPOS, fc.PAREJAS) for g in d.values() for f in g] + list(fc.DE_PIE)
    return list(dict.fromkeys(todas)), [f for _, f in VISTAS]


def _textos_juntas():
    """Como _textos_siglip, para las gigantes juntas ({} si falta alguna frase: entonces no se usan)."""
    if _m.get("juntas_textos") is None:
        import numpy as np
        import frases_capitulo
        t = frases_capitulo._juntas()
        try:
            _m["juntas_textos"] = {
                "frases": np.stack([t[f] for _, f in FRASES]), "mas": np.stack([t[f] for _, f in FRASES_2560]),
                "momentos": np.stack([t[f] for _, f in MOMENTOS]), "calidad": np.stack([t[x] for par in CALIDAD for x in par]),
                "vistas": np.stack([t["vista:" + f] for _, f in VISTAS]), "escala": ESCALA_JUNTAS, "sesgo": SESGO_JUNTAS,
                "festejada": np.stack([t[f] for f in FESTEJADA_SI + _festejada_no() + FESTEJADA_NO_SIG]), "juntas": 1}
        except (KeyError, ValueError):
            _m["juntas_textos"] = {}
    return _m["juntas_textos"]


# (31-dic, mejora 3306) la CALIDAD con las gigantes, llevada a la escala de la de SigLIP 2 grande (misma media y mismo reparto en 6.300
# cuadros de cuatro eventos): CAL_BIEN y CAL_PESO de build_trailers siguen valiendo
CAL_JUNTAS = (0.845, 1.145)
# y la BELLEZA (la «nota» 1-10) sale de esas mismas frases en vez de LAION, llevada a la escala de LAION (media 4,25 y desvío 0,34 en los
# mismos cuadros): nota_bella y los demás cortes no cambian. MEDIDO, cuántas veces pone la buena delante de la mala: fotos de la boda 82
# (73, a ciegas) 0,68 -> 0,79 y sus cuadros (85) 0,77 -> 0,87; fotos de la 62 0,60 -> 0,66; cuadros del XV 19-dic 0,78 -> 0,81
NOTA_JUNTAS = (4.505, 0.225)


def _calidad_juntas(sg, st):
    """(calidad 0-1, belleza 1-10) de cada cuadro con las gigantes."""
    import numpy as np
    cal = sg @ st["calidad"].T * st["escala"]
    dif = cal[:, 0::2] - cal[:, 1::2]
    k, o = CAL_JUNTAS
    a, b = NOTA_JUNTAS
    return (1.0 / (1.0 + np.exp(-(dif * k + o)))).mean(axis=1), np.clip(a + b * dif.mean(axis=1), 1.0, 10.0)


def _xclip_grande():
    """(16-dic, mejora 2303) X-CLIP grande (microsoft/xclip-large-patch14, 2,3 GB, MIT) para mirar las acciones JUNTO
    con la base (acciones.py), o None."""
    if not (_activa(2303) and _grandes_caben()):
        return None
    return __import__("ia_propia").modelo("xclip_grande")


def _dino3_snapshot():
    """(17-dic, mejora 2355; la persona: «usa siempre los modelos grandes») DINOv3 grande (facebook/dinov3-vitl16-
    pretrain-lvd1689m, 1,2 GB, DINOv3 License: uso comercial) para la huella de «mismo sitio y ángulo»
    (huellas_dino3.json); lo analizado antes solo tenía la de DINOv2 y queda solo con CLIP. MEDIDO en 52 tomas del XV 13-dic
    y la boda 27-nov: con el mismo acierto que DINOv2 a 0,76, a 0,82 junta 5 pares que de verdad son el mismo sitio
    (cabina de fotos, sillas del jardín, la pista) y DINOv2 junta 4 de los que 2 no lo son. Solo si está en
    DATOS/ia/modelos (el repo pide la aprobación de Meta: no se baja solo); con las mismas condiciones que DINOv2.
    (17-dic, la persona: «ya elimina DINOv2 y deja DINOv3») DINOv2 ya no se carga: solo esta."""
    if not _activa(2304) or not _activa(2355) or CLIP_CPU:
        return None
    try:
        if __import__("rendimiento").liviano() or __import__("rendimiento").cuda_vieja():
            return None
    except Exception:
        return None
    return __import__("ia_propia").modelo("dinov3_grande")


def _wavlm_snapshot():
    return __import__("ia_propia").modelo("wavlm")


def con_voces():
    """(1.9.28) Huella de voz (WavLM x-vector, hablantes.py) disponible."""
    return bool(_python() and _clip_snapshot() and _wavlm_snapshot())


def huellas_voz(audios):
    """(1.9.28) Huella de voz (largo 1) de cada trozo de audio (float32 16 kHz) o None."""
    import numpy as np
    if not audios or not _arrancar(None):
        return None
    r = _pedir({"voces": [base64.b64encode(np.asarray(a, np.float32).tobytes()).decode("ascii") for a in audios]})
    return _vectores(r["emb"]) if r else None


_CON_CLIP = [None, 0.0]


def con_clip():
    # (14-dic, MEDIDO: falta() lo pregunta por cada archivo —885 en la boda— y cada vez miraba el disco: 1,6 s por pasada
    # del análisis) la respuesta vale 30 s
    import time
    if _CON_CLIP[0] is None or time.time() - _CON_CLIP[1] > 30.0:
        _CON_CLIP[:] = [bool(_python() and _clip_snapshot()), time.time()]
    return _CON_CLIP[0]


def con_emocion():
    try:
        import onnxruntime  # noqa: F401
        import caras
    except Exception:
        return False
    return os.path.isfile(_modelo(EMO_MODELO)) and caras.disponible()


def disponible():
    return os.environ.get("TRAILER_IA_TOMAS") != "0" and (con_clip() or con_emocion())


def _emo_gente_v():
    return EMO_GENTE_V if _activa(1460) else None


def _clave_12b_v(det):
    return CLAVE_12B_V if det.get("clave") == "ninguno" and _activa(1541) else None


def _pendiente(d):
    """(15-dic, mejoras 1541, 1551, 1558 y 1460 de las 1000) Lo que hay que rehacer con la huella guardada (segundos, sin
    volver a mirar) porque cambiaron las frases o porque la 12B ya miró la toma: un conjunto con «gente», «festejada»,
    «clave», «emo» (vacío: nada). Encender o apagar una mejora también lo pide (vuelve a lo de antes)."""
    x = d.get("ia_tomas") or {}
    det = _detalle(d)
    out = set()
    if "gente" in x and x.get("gente_v", GENTE_V) != gente_v():
        out.add("gente")
    if "festejada" in x and x.get("festejada_12b") != _festejada_12b(det):
        out.add("festejada")
    if x.get("clave_12b") != _clave_12b_v(det):
        out.add("clave")
    if _cosas_pendientes(x):
        out.add("lazo")                                  # (mejoras 1430 y 1427: lazo y anillos solo donde se ven)
    if x.get("cabina_v") != cabina_v():
        out.add("cabina")                                # (mejora 2377: la cabina de fotos, con la huella guardada)
    # (17-dic, auditoría) lo que salió de SigLIP 2 grande con su mejora ya APAGADA vuelve a CLIP (con la huella de CLIP)
    if x.get("clave_sig") and not _activa(2359):
        out.add("clave_clip")
    if x.get("mom_sig") and not _activa(2360):
        out.add("mom_clip")
    if x.get("festejada_sig") and not _activa(2361):
        out.add("festejada")
    if (x.get("emo_gente") != _emo_gente_v() or "gente" in out) and (any(x.get("emo") or ()) or x.get("emo_sin_gente")):
        out.add("emo")
    return out


def falta(d):
    x = d.get("ia_tomas") or {}
    if d.get("error"):
        return False
    # (8-dic, VISTO en la boda del 27-nov: un video de 0,1 s «faltaba» en CADA armado, y por él se cargaba CLIP ~9 s y
    # se llenaba la tarjeta justo antes de DaVinci) un video sin cuadros que mirar (_cuadros: dur <= 0,5 s) no falta
    if d.get("tipo") != "foto" and float(d.get("dur") or 0.0) <= 0.5:
        return False
    if x.get("v") != VERSION:
        return True
    # (1.9.28) sin «gente» (de CLIP) o mirado sin SigLIP 2 y ahora esta: se vuelve a mirar
    if "gente" not in x and con_clip():
        return True
    if x.get("festejada_v") != festejada_v() and con_clip():   # (7-dic) con su huella (_refestejada) o mirándola
        return True
    if x.get("v") == VERSION and _pendiente(d) and con_clip():   # (mejoras 1541/1551/1558/1460) con su huella
        return True
    # (2-dic, VISTO al rearmar la boda 14-nov: sus huellas ya no estaban en huellas_tomas.json y variar_por_imagen no
    # podía ver que el vestido colgado salía 9 veces) mirado, pero sin su huella guardada: se vuelve a mirar
    if con_clip() and d.get("ruta") and not _tiene_huella(d["ruta"]):
        return True
    return not x.get("sig") and os.environ.get("TRAILER_SIGLIP") != "0" and _siglip_snapshot() is not None         and con_clip()


# --------------------------------------------------------------------------------------------------- CLIP (GPU)
_candado_arranque = threading.Lock()
_candado_usos = threading.Lock()
_usos = {"n": 0}


def usar():
    """(30-nov, revision) Alguien va a usar el motor CLIP (la IA de las tomas, la vista ligera): no se apaga hasta que
    todos lo suelten. Antes la IA de las tomas lo apagaba al terminar mientras la vista ligera seguia revisando."""
    with _candado_usos:
        _usos["n"] += 1


def soltar():
    """Lo deja de usar quien llamo usar(); el ultimo lo apaga (suelta la GPU)."""
    with _candado_usos:
        _usos["n"] = max(0, _usos["n"] - 1)
        ultimo = _usos["n"] == 0
    if ultimo:
        apagar(esperar=False)


def _arrancar(log=None, solo_acciones=False):
    """El motor de CLIP vivo (True) o None si no se puede (se reintenta a los 2 min). solo_acciones (22-dic, mejora
    2567): si hay que encenderlo, sin cargar CLIP ni SigLIP 2 hasta que alguien los pida."""
    p = _m["proc"]
    if p is not None and p.poll() is None:
        return True
    # (30-nov) la vista ligera y la IA de las tomas lo piden a la vez: el segundo ESPERA a que el primero lo cargue
    # (~10 s); antes salia «no se puede» y la toma quedaba sin revisar
    with _candado_arranque:
        return _arrancar_ya(log, solo_acciones)


def _arrancar_ya(log=None, solo_acciones=False):
    p = _m["proc"]
    if p is not None and p.poll() is None:
        return True
    if time.time() - _m["probado"] < 120:
        return False
    _m["probado"] = time.time()
    py, snap = _python(), _clip_snapshot()
    if not py or not snap:
        return False
    try:
        import vision_ia
        libs = vision_ia._libs_gemma(py, log)               # la misma carpeta con Pillow que usa Gemma
    except Exception:
        libs = None
    if libs is None:
        return False
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8")
    if CLIP_CPU:                                 # (en el liviano ya está puesto) nunca con todos los núcleos
        env.setdefault("TRAILER_HILOS_IA", str(__import__("rendimiento").hilos_ia()))
    try:
        sig = _siglip_snapshot() if os.environ.get("TRAILER_SIGLIP") != "0" else None
        # (16-dic) las frases de SigLIP se piden otra vez a ESTE motor: con la grande (mejora 2302) cambian de tamaño
        _m["sig_textos"] = None
        _m["sig_grande"] = bool(sig) and os.path.normcase(sig) == os.path.normcase(
            __import__("ia_propia").modelo("siglip_grande") or "")
        xg = _xclip_grande()
        dno = None                               # (17-dic) DINOv2 fuera: solo DINOv3 grande (mejora 2355)
        dn3 = _dino3_snapshot()
        vpr = __import__("ia_propia").modelo("videoprism_lvt") if xg and _activa(2356) and tarjeta_para_grandes() \
            else None
        wav = _wavlm_snapshot()
        flo = None
        try:                                     # (mejora 2329) Florence-2 donde la baja el programa (DATOS/ia)
            import mejoras
            if mejoras.activa(2329):
                flo = __import__("florence")._snapshot()
        except Exception:
            flo = None
        jun = _juntas_carpetas()                 # (mejora 3306) se cargan solo cuando `mirar` las pide
        _m["juntas"] = jun is not None
        _m.pop("juntas_puestas", None)
        _m.pop("juntas_falla", None)
        p = subprocess.Popen([py, rutas.codigo("motor_clip.py"), "--modelo", snap, "--libs", libs,
                              "--estetica", _modelo(ESTETICA), "--padre", str(os.getpid())]
                             + (["--cpu"] if CLIP_CPU else []) + (["--siglip", sig] if sig else [])
                             # (3-dic) sin NVIDIA: la huella por ONNX Runtime (DirectML o el procesador), aqui el .onnx
                             + ["--onnx", os.path.join(__import__("ia_propia").CARPETA, "onnx")]
                             + (["--wavlm", wav] if wav else []) + (["--xclip2", xg] if xg else [])
                             + (["--dino", dno] if dno else []) + (["--florence", flo] if flo else [])
                             + (["--dino3", dn3] if dn3 else [])
                             + (["--gigante", jun[0], "--bigg", jun[1]] if jun else [])
                             # (mejora 2356) las acciones con X-CLIP grande + VideoPrism + SigLIP 2
                             + (["--videoprism", vpr, "--mezcla_acciones"] if vpr else [])
                             + (["--solo_acciones"] if vpr and solo_acciones and _activa(2567) else [])
                             + (["--xclip_sin_base"] if xg and _activa(2331) else []),
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             env=env, text=True, encoding="utf-8", bufsize=1, creationflags=rutas.SIN_VENTANA)
    except OSError:
        return False
    r = {}

    def leer():
        try:
            r["linea"] = p.stdout.readline()
        except Exception:
            pass
    h = threading.Thread(target=leer, daemon=True)
    h.start()
    h.join(180)                                             # cargar CLIP L/14: ~10 s (la primera vez del disco, mas)
    try:
        listo = json.loads(r.get("linea") or "{}")
        ok = listo.get("listo")
        _m["siglip"] = bool(listo.get("siglip"))
        _m["onnx"] = listo.get("onnx")                      # (3-dic) DmlExecutionProvider / CPUExecutionProvider
    except ValueError:
        ok = False
    if not ok:
        try:
            p.kill()
        except OSError:
            pass
        return False
    _m["proc"] = p
    _m["probado"] = 0.0          # (30-nov, revision) los 2 min de espera son tras un FALLO; apagado a proposito, se
    #                              puede volver a encender ya (antes la vista ligera quedaba sin CLIP hasta 2 min)
    import atexit
    atexit.register(apagar)
    return True


def apagar(esperar=True):
    """Suelta la GPU (antes de que DaVinci arme y renderice). (1-dic, sesion principal: «ia_tomas.soltar 13,9 s
    esperando que la IA se apague» en cada armado) esperar=False: se le pide que termine y la espera (hasta 5 s, luego
    se cierra a la fuerza: es un proceso NUESTRO) va en otro hilo; el armado sigue. Lo que suelta la memoria de video
    tarda menos que planear y abrir DaVinci."""
    p, _m["proc"] = _m["proc"], None
    if p is None:
        return

    def fin():
        try:
            p.wait(5)
        except Exception:
            try:
                p.kill()
            except OSError:
                pass
    try:
        p.stdin.write('{"fin": 1}\n')
        p.stdin.flush()
    except Exception:
        try:
            p.kill()
        except OSError:
            pass
        return
    if esperar:
        fin()
    else:
        threading.Thread(target=fin, daemon=True, name="ia_tomas_apagar").start()


def _pedir(carga, limite_s=300.0):
    # (8-dic) con tope, como ia_local._pedir: un motor que no contesta ya no deja el armado parado para siempre
    if not _candado.acquire(timeout=limite_s):
        return None
    try:
        p = _m["proc"]
        if p is None or p.poll() is not None:
            return None
        try:
            p.stdin.write(json.dumps(carga) + "\n")
            p.stdin.flush()
            res = {}
            h = threading.Thread(target=lambda: res.update(linea=p.stdout.readline()), daemon=True)
            h.start()
            h.join(limite_s)
            if h.is_alive():                      # colgado: se apaga; dos veces = sin él el resto del armado
                try:
                    p.kill()
                except OSError:
                    pass
                _m["proc"] = None
                _m["colgados"] = _m.get("colgados", 0) + 1
                _m["probado"] = time.time() if _m["colgados"] < 2 else float("inf")
                return None
            r = json.loads(res.get("linea") or "{}")
        except Exception:
            return None
    finally:
        _candado.release()
    return None if r.get("error") else r


def _vectores(lista64):
    import numpy as np
    return np.stack([np.frombuffer(base64.b64decode(x), np.float16).astype(np.float32) for x in lista64])


def _textos_gente():
    v = gente_v()
    if _m.get("gente") is None or _m.get("gente_tv") != v:
        r = _pedir({"textos": list(GENTE_SI) + list(_gente_no())})
        if not r:
            return None
        _m["gente"], _m["gente_tv"] = _vectores(r["emb"]), v
    return _m["gente"]


def _textos_festejada():
    v = festejada_v()
    if _m.get("festejada") is None or _m.get("festejada_tv") != v:
        r = _pedir({"textos": list(FESTEJADA_SI) + list(_festejada_no())})
        if not r:
            return None
        _m["festejada"], _m["festejada_tv"] = _vectores(r["emb"]), v
    return _m["festejada"]


# (17-dic, mejora 2361; la persona: «usa los mejores modelos y grandes») la festejada con SigLIP 2 GRANDE y las mismas
# frases: con su escala (~110) y la balanza CORRIDA hacia «no es ella» en FESTEJADA_SIG_CORRIDO (logit), para que sea
# tajante como CLIP (el armado usa 0,5 FESTEJADA_MIN, 0,8 BROLL_FESTEJADA, 0,9 el nombre «SALE LA FESTEJADA» y 0,95
# RESCATE_FESTEJADA). MEDIDO en 57 cuadros del XV 13-dic y la boda 27-nov etiquetados a ojo (30 con la quinceañera, la
# novia o los novios; AUC CLIP 0,77, SigLIP 0,93), bien/falsos en 0,5 · 0,8 · 0,9 · 0,95: CLIP 24/9 · 16/7 · 12/5 · 6/4;
# SigLIP corrido 3: 25/5 · 23/3 · 18/0 · 14/0 (sin correr 30/14: casi todo 1,0; corrido 2: 29/8 · 25/5 · 23/3 · 20/1).
# Con una escala baja (18) acertaba en 0,5 pero dejaba todo entre 0,35 y 0,6: los cortes altos no se alcanzaban nunca
FESTEJADA_SIG_CORRIDO = 3.0
FESTEJADA_JUNTAS_CORRIDO = 0.0    # (31-dic, mejora 3306) con las gigantes: el mismo reparto en 0,5 · 0,8 · 0,9 · 0,95 (y separan igual)
# y solo para SigLIP, la niña de las flores (VISTO en la entrada del XV 13-dic: la niña de vestido blanco con su canasta
# por el pasillo daba 0,4-0,9; con estas dos, 0,0-0,04, los niños bailando 0,01-0,24 y la quinceañera sentada con la
# oficiante sigue en 0,88-0,97). En los 57 cuadros: 25/3 · 21/2 · 14/0 · 11/0 (sigue ganando a CLIP en cada corte)
FESTEJADA_NO_SIG = ("a photo of a little flower girl in a white dress", "a photo of a little girl walking down the aisle")


def _textos_festejada_sig():
    """(mejora 2361) Las frases de la festejada en SigLIP 2 grande (como _textos_festejada), o None."""
    v = festejada_v()
    if _m.get("festejada_sig") is None or _m.get("festejada_sig_tv") != v:
        if not _m.get("sig_grande"):
            return None
        r = _pedir({"textos2": list(FESTEJADA_SI) + list(_festejada_no()) + list(FESTEJADA_NO_SIG)})
        if not r:
            return None
        _m["festejada_sig"], _m["festejada_sig_tv"] = _vectores(r["emb"]), v
    return _m["festejada_sig"]


def festejada_de(hs, det=None, sg=None):
    """0-1 por huella de CLIP: cuánto es de la festejada / los novios (contra invitados, cosas, plantas, el lugar). det:
    lo que dijo la 12B de la toma (mejora 1551: un objeto o el lugar sin momento clave -> hasta FESTEJADA_TOPE_12B).
    sg: las huellas de SigLIP 2 grande de los mismos cuadros (mejora 2361), en vez de CLIP."""
    import numpy as np
    if sg is not None:
        juntas = sg.shape[1] == LARGO_JUNTAS                 # (mejora 3306) cada huella, con las frases de su modelo
        st = _textos_juntas() if juntas else _textos_siglip()
        t = (st or {}).get("festejada") if juntas else _textos_festejada_sig()
        if t is None or not st:
            return None
        x = (sg @ t.T) * float(st.get("escala") or 100.0)
        n = len(FESTEJADA_SI)

        def lse(a):
            m = a.max(axis=1, keepdims=True)
            return (m + np.log(np.exp(a - m).sum(axis=1, keepdims=True)))[:, 0]
        f = 1.0 / (1.0 + np.exp(-(lse(x[:, :n]) - lse(x[:, n:])
                                  - (FESTEJADA_JUNTAS_CORRIDO if juntas else FESTEJADA_SIG_CORRIDO))))
        if _festejada_12b(det) and _tope_12b(det):
            f = np.minimum(f, FESTEJADA_TOPE_12B)
        return f
    else:
        t = _textos_festejada()
        if t is None or hs is None:
            return None
        pr = _suave(hs @ t.T)
    f = pr[:, :len(FESTEJADA_SI)].sum(axis=1)
    if _festejada_12b(det) and _tope_12b(det):
        f = np.minimum(f, FESTEJADA_TOPE_12B)
    return f


def gente_de(hs):
    """0-1 por huella de CLIP: cuanto es de personas (contra lo mismo sin nadie)."""
    import numpy as np
    t = _textos_gente()
    if t is None or hs is None:
        return None
    pr = _suave(hs @ t.T)
    return pr[:, :len(GENTE_SI)].sum(axis=1)


# (20-dic, auditoría de lo entregado; mejora 2377) LA CABINA DE FOTOS, VISTA DIRECTO. VISTO en los videos de la boda del
# 27-nov armados el 19-dic: AUTOMATICO 1 con 3 planos de la cabina (0:33-0:45, 12 s de 62) y la PLANTILLA 5 con 2
# (2:13 y 2:17). La regla de antes (armar_ref.incoherente) la sacaba de rebote —la IA veía «maquillaje» por el fondo
# blanco— y dejó de verla con las IA grandes del 17-dic (SigLIP 2 dice FIESTA 0,90-0,99 y las acciones «posan»).
# Ahora se mide lo que ES: por cuadro, la mejor frase de cabina menos la mejor de fiesta, y la MEDIANA de la toma.
# MEDIDO con las huellas guardadas (187 archivos de esa boda, mirados uno a uno en una hoja): las 10 tomas de la cabina
# dan 0,054-0,132 (V025-V028, H116-H119 y las desenfocadas H061 y H120) y la siguiente, el cuarto donde maquillan a la
# novia (cortinas blancas), 0,033; todo lo demás <= 0,023. Corte 0,045. Sale de la huella de CLIP ya guardada (segundos,
# sin volver a mirar nada: _refestejada). Quién la usa: armar_ref.en_cabina (fuera de todas las plantillas).
CABINA_SI = ("a photo of people posing with funny hats and sunglasses inside a white inflatable photo booth",
             "a photo of party guests posing for the camera inside a photo booth with props",
             "a photo of people inside a white inflatable cube tent with quilted walls")
CABINA_NO = ("a photo of guests dancing at a wedding party",
             "a photo of a bride and groom at their wedding reception",
             "a photo of people at a wedding party at night")
CABINA_DIF = 0.045
CABINA_V = 1


def cabina_v():
    return CABINA_V if _activa(2377) else None


def _textos_cabina():
    if _m.get("cabina") is None:
        r = _pedir({"textos": list(CABINA_SI) + list(CABINA_NO)})
        if not r:
            return None
        _m["cabina"] = _vectores(r["emb"])
    return _m["cabina"]


def cabina_de(hs):
    """Cuánto es la toma de la cabina de fotos (>= CABINA_DIF: lo es): la mediana, cuadro a cuadro, de la mejor frase
    de cabina menos la mejor de fiesta. hs: sus huellas de CLIP. None si CLIP falló."""
    import numpy as np
    if hs is None or not len(hs):
        return None
    t = _textos_cabina()
    if t is None:
        return None
    s = np.asarray(hs, dtype=np.float32) @ t.T
    n = len(CABINA_SI)
    return float(np.median(s[:, :n].max(axis=1) - s[:, n:].max(axis=1)))


def es_cabina(it):
    """¿La toma (un item del material) es de la cabina de fotos? Las que por su hora son de los preparativos no
    cuentan (el cuarto donde se arreglan, de paredes blancas, es lo que más se le parece: 0,033). La usan
    armar_ref.en_cabina (plantillas) y build_trailers.Planificador (1 y 3 min del Horizontal Automático)."""
    x = (it or {}).get("ia_tomas") or {}
    if x.get("cabina_v") is None or it.get("momento") == "MAQUILLAJE" or not _activa(2377):
        return False
    try:
        return float(x.get("cabina") or 0.0) >= CABINA_DIF
    except (TypeError, ValueError):
        return False


def _poner_cabina(x, hs):
    """Deja en x (un ia_tomas) «cabina» y «cabina_v» (o los quita con la mejora apagada). False si CLIP falló."""
    if cabina_v() is None:
        x.pop("cabina", None)
        x.pop("cabina_v", None)
        return True
    c = cabina_de(hs)
    if c is None:
        return False
    x.update(cabina=round(c, 3), cabina_v=cabina_v())
    return True


def _textos():
    if _m["textos"] is None:
        r = _pedir({"textos": [f for _, f in FRASES]})
        r2 = _pedir({"textos": [f for _, f in MOMENTOS]})
        if not r or not r2:
            return None, None
        _m["textos"], _m["momentos"] = _vectores(r["emb"]), _vectores(r2["emb"])
    return _m["textos"], _m["momentos"]


def _textos_siglip():
    """(1.9.28) {"frases", "momentos", "calidad": [(buena, mala)], "escala", "sesgo"} de SigLIP 2 o None."""
    if _m.get("sig_textos") is None and _m.get("siglip"):
        r = _pedir({"textos2": [f for _, f in FRASES] + [f for _, f in MOMENTOS] +
                    [x for par in CALIDAD for x in par] + [f for _, f in VISTAS] + [f for _, f in FRASES_2560]})
        if r:
            v = _vectores(r["emb"])
            a, b = len(FRASES), len(FRASES) + len(MOMENTOS)
            c = b + 2 * len(CALIDAD)
            m = c + len(VISTAS)
            _m["sig_textos"] = {"frases": v[:a], "momentos": v[a:b], "calidad": v[b:c], "vistas": v[c:m], "mas": v[m:],
                                "escala": r["escala"], "sesgo": r["sesgo"]}
    return _m.get("sig_textos")


def vistas_de(sg, st):
    """(mejora 2301) [[palabra, probabilidad]] de lo que SigLIP 2 ve en algún cuadro (huellas sg N x 768 contra las
    frases de VISTAS), de la más segura a la menos; [] si no ve nada o la mejora está apagada."""
    import numpy as np
    if sg is None or not len(sg) or st is None or st.get("vistas") is None or not len(st["vistas"]) \
            or not _activa(2301):
        return []
    p = 1.0 / (1.0 + np.exp(-(np.asarray(sg, np.float32) @ np.asarray(st["vistas"], np.float32).T
                              * float(st["escala"]) + float(st["sesgo"]))))
    pm = p.max(axis=0)
    u = VISTA_MIN_JUNTAS if st.get("juntas") else VISTA_MIN_GRANDE if _m.get("sig_grande") else VISTA_MIN
    return [[VISTAS[k][0], round(float(pm[k]), 3)] for k in np.argsort(-pm) if pm[k] >= u]


def _clip(imgs, con_sig=None, con_dino=None, con_dino3=None, con_juntas=None):
    """(huellas N x 768, notas N) de imagenes RGB (arrays) o (None, None). con_sig: una lista donde quedan las huellas
    de SigLIP 2 (si esta cargado); con_dino, las de DINOv2 (mejora 2304); con_juntas, las de las dos gigantes (3306)."""
    import numpy as np
    juntas = con_juntas is not None and bool(_m.get("juntas"))
    if juntas and not _hay_sitio_juntas():               # se pregunta una vez: hasta que el motor se encienda otra vez, la grande
        _m["juntas"], juntas = False, False
        _m["juntas_falla"] = "no quedan %.1f GB libres" % JUNTAS_LIBRE_GB
    from PIL import Image
    hs, ns = [], []
    for k in range(0, len(imgs), LOTE):
        rutas.revisar_parada()
        lote = []
        for img in imgs[k:k + LOTE]:
            im = Image.fromarray(img)
            im.thumbnail((LADO_CLIP, LADO_CLIP))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=90)
            lote.append(base64.b64encode(b.getvalue()).decode("ascii"))
        # (17-dic, auditoría) DINOv3 grande solo cuando se pide su huella (el análisis): el armado pide imágenes con
        # DaVinci abierto y no la usa (1,2 GB de tarjeta de más)
        r = _pedir(dict({"imgs": lote, "dino": con_dino is not None or con_dino3 is not None},
                        **({"lote": 1} if _activa(2564) else {}),       # (mejora 2564) se preparan en la tarjeta
                        **({"juntas": 1} if juntas else {})))
        if not r:
            return None, None
        hs.append(_vectores(r["emb"]))
        ns.extend(r.get("nota") or [None] * len(lote))
        if con_sig is not None and r.get("emb2"):
            con_sig.append(_vectores(r["emb2"]))
        if con_dino is not None and r.get("emb3"):
            con_dino.append(_vectores(r["emb3"]))
        if con_dino3 is not None and r.get("emb4"):          # (mejora 2355) DINOv3 grande
            con_dino3.append(_vectores(r["emb4"]))
        if juntas and r.get("emb5"):
            _m["juntas_puestas"] = True
            con_juntas.append(_vectores(r["emb5"]))
        elif juntas:                                     # no entraron en la tarjeta: lo que falta, con SigLIP 2 grande
            _m["juntas"], juntas = False, False
            _m["juntas_falla"] = r.get("juntas_falla")
    return (np.concatenate(hs) if hs else None), ns


def _suave(p, logit=100.0):
    import numpy as np
    x = p * logit
    x = x - x.max(axis=1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=1, keepdims=True)


# --------------------------------------------------------------------------------------------- EMOCION (CPU)
def _emo_sesion():
    with _candado:
        if "s" not in _emo_ses:
            import rendimiento
            _emo_ses["grande"] = _activa(3307) and os.path.isfile(_modelo(EMO_GRANDE))
            _emo_ses["s"] = rendimiento.sesion_onnx(_modelo(EMO_GRANDE if _emo_ses["grande"] else EMO_MODELO), 1, HILOS)     # (4-dic) DirectML si rinde
        return _emo_ses["s"]


EMO_CARA_MIN = 0.04             # (3-dic) alto mínimo de la cara (parte del cuadro) para medir su emoción


def emocion_de(img):
    """0-1: cuanta emocion (alegria, llanto, sorpresa) muestran las caras de la imagen RGB; None si no hay caras."""
    import numpy as np
    from PIL import Image
    import caras
    cajas = caras.detectar(img)
    if not cajas:
        return None
    s = _emo_sesion()
    grande = _emo_ses["grande"]
    lado = EMO_GRANDE_LADO if grande else 224
    h, w = img.shape[:2]
    recortes, pesos = [], []
    for x, y, cw, ch, _, _ in cajas[:6]:
        m = 0.12 * max(cw, ch)
        x0, y0 = max(0, int(x - m)), max(0, int(y - m))
        x1, y1 = min(w, int(x + cw + m)), min(h, int(y + ch + m))
        # (3-dic, MEDIDO en la boda 14-nov: emoción 0,98-1,00 en tomas de invitados lejos y en una foto impresa sobre
        # la mesa) caras de menos del EMO_CARA_MIN del alto no dicen nada: fuera
        # (15-dic, mejora 1469) contra el lado corto, como caras.detectar: en un video vertical el alto es el largo
        if x1 - x0 < 24 or y1 - y0 < 24 or ch < EMO_CARA_MIN * (min(h, w) if _activa(1469) else h):
            continue
        c = np.asarray(Image.fromarray(img[y0:y1, x0:x1]).resize((lado, lado), Image.BILINEAR), np.float32) / 255.0
        c = (c - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
        recortes.append(c.transpose(2, 0, 1))
        pesos.append(ch / float(h))
    if not recortes:
        return None
    sal = s.run(None, {s.get_inputs()[0].name: np.asarray(recortes, np.float32)})[0]
    sal = sal - sal.max(axis=1, keepdims=True)
    pr = np.exp(sal) / np.exp(sal).sum(axis=1, keepdims=True)
    por_cara = pr @ np.asarray(EMO_GRANDE_PESO if grande else EMO_PESO, np.float32)
    if grande:
        corte, por = EMO_GRANDE_ESCALA
        por_cara = np.where(por_cara <= corte, por_cara, np.minimum(1.0, corte + por * (por_cara - corte)))
    # la cara mas grande pesa mas (la de primer plano es la que se ve), pero una emocion fuerte de fondo tambien cuenta
    pesos = np.asarray(pesos) / max(pesos)
    return round(float(max(por_cara * (0.6 + 0.4 * pesos))), 3)


# ------------------------------------------------------------------------------------------------- cuadros
def _derecha(ruta):
    """(23-dic, mejora 2776) Lo que se añade al «-vf» para ver derecha la toma grabada de cabeza o de lado («» si está bien)."""
    try:
        import orientacion
        return orientacion.filtro(ruta)
    except Exception:
        return ""


def _cuadros(item):
    """[(t, RGB)] de un video, un cuadro cada `paso` s (solo los cuadros clave: rapido aun en 5,3K HEVC); o la foto."""
    import numpy as np
    from PIL import Image
    if item.get("tipo") == "foto":
        import caras
        return [(0.0, im) for im in caras._imagenes(item)[:1]], 0.0
    dur = float(item.get("dur") or 0.0)
    if dur <= 0.5:
        return [], PASO
    paso = max(PASO, dur / MAX_CUADROS)
    # (22-dic, MEDIDO: 12 tomas, 3 a la vez) la tarjeta 3,1-3,4 s; el procesador 6,3 s con 2 hilos y 9,6 con uno;
    # «-discard nokey» no cambia nada
    for antes in (["-hwaccel", "auto", "-skip_frame", "nokey"], []):
        try:
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + antes + [
                "-i", item["ruta"], "-an", "-vf", "fps=1/%.3f:start_time=0,scale=%d:%d:force_original_aspect_ratio=decrease"
                % (paso, LADO, LADO) + _derecha(item["ruta"]), "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                capture_output=True, timeout=max(120, dur * 2), creationflags=rutas.SIN_VENTANA)
        except (OSError, subprocess.SubprocessError):
            continue
        datos, out, i = r.stdout or b"", [], 0
        while True:
            a = datos.find(b"\xff\xd8", i)
            if a < 0:
                break
            b = datos.find(b"\xff\xd9\xff\xd8", a)
            b = len(datos) if b < 0 else b + 2
            try:
                out.append((round(len(out) * paso, 2), np.asarray(Image.open(io.BytesIO(datos[a:b])).convert("RGB"))))
            except Exception:
                pass
            i = b
        if len(out) >= max(1, int(dur / paso) // 2):
            return out, paso
    return [], paso


def cuadros_tramo(ruta, a, b, fps=4.0, lado=LADO_CLIP):
    """(30-nov, para calcar una referencia al cuadro) [(t, RGB)] del tramo [a, b] de un video, fps cuadros por segundo."""
    import numpy as np
    from PIL import Image
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % max(0.0, a), "-t",
                            "%.3f" % max(0.1, b - a), "-i", ruta, "-an", "-vf",
                            "fps=%g,scale=%d:%d:force_original_aspect_ratio=decrease" % (fps, lado, lado) + _derecha(ruta),
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
    except (OSError, subprocess.SubprocessError):
        return []
    datos, out, i = r.stdout or b"", [], 0
    while True:
        s = datos.find(b"\xff\xd8", i)
        if s < 0:
            break
        e = datos.find(b"\xff\xd9\xff\xd8", s)
        e = len(datos) if e < 0 else e + 2
        try:
            out.append((round(max(0.0, a) + len(out) / float(fps), 3),
                        np.asarray(Image.open(io.BytesIO(datos[s:e])).convert("RGB"))))
        except Exception:
            pass
        i = e
    return out


# --------------------------------------------------------------------------------------------------- huellas
def _huellas_ruta():
    return os.path.join(rutas.ANALISIS, "huellas_tomas.json")


# (14-dic, VISTO en la boda 14-nov: 51 de sus 88 videos sin huella para el armado —las letras LOVE de la 043 y la 044
# salían seguidas porque apartar_iguales no tenía con qué compararlas—) al escribir los metadatos dentro del archivo
# su tamaño cambia unos bytes (76-230) y la clave «nombre|tamaño» se pasa en los .json; huellas_tomas.json quedó con
# los tamaños de antes (la IA de las tomas guarda las claves que calculó al mirar). Una clave que no está se busca
# con el MISMO nombre y un tamaño a no más de HUELLA_TOLERA bytes (la más cercana). Y un video o dron renombrado
# otra vez mientras la IA lo miraba (8 de esa boda: «VIDEO HORIZONTAL 058 (CEREMONIA).mp4» -> «... 058 B-ROLL ...
# (FIESTA) - USAR ...»), con el mismo número de toma y ese tamaño (en videos de decenas de MB no se confunde; las
# fotos, de pocos MB y con números que se repiten en cada evento, no).
HUELLA_TOLERA = 4096
_TOMA_PROPIA = re.compile(r"^((?:VIDEO HORIZONTAL|VIDEO VERTICAL|DRON) \d{3,})\b", re.I)


_SIN_HEREDAR = set()         # (23-dic, mejora 2786) videos que se confunden con otro de otro evento (boveda.es_ajeno)


def sin_heredar(clave):
    """Desde ahora ese archivo solo toma huellas guardadas con SU nombre: no las de otro con su mismo número de toma."""
    _SIN_HEREDAR.add(clave)


def clave_parecida(clave, claves):
    """La clave guardada de ese archivo aunque su tamaño haya cambiado unos bytes (ver arriba), o None. `claves`: un
    índice de indice_claves() o cualquier colección de claves (se indexa al vuelo)."""
    if not clave or "|" not in clave:
        return None
    nombre, _, tam = clave.rpartition("|")
    try:
        tam = int(tam)
    except ValueError:
        return None
    idx = claves if isinstance(claves, _IndiceClaves) else indice_claves(claves)
    for lista in (idx.get(nombre, ()), () if clave in _SIN_HEREDAR else idx.get(_toma_propia(nombre), ())):
        mejor = None
        for t, k in lista:
            d = abs(t - tam)
            if d <= HUELLA_TOLERA and (mejor is None or d < mejor[0]):
                mejor = (d, k)
        if mejor:
            return mejor[1]
    return None


def _toma_propia(nombre):
    m = _TOMA_PROPIA.match(nombre or "")
    return ("#toma", m.group(1).upper()) if m else None


class _IndiceClaves(dict):
    pass


def indice_claves(claves):
    """{nombre: [(tamaño, clave)]} de unas claves «nombre|tamaño»."""
    idx = _IndiceClaves()
    for k in claves:
        nombre, _, tam = str(k).rpartition("|")
        try:
            t = int(tam)
        except ValueError:
            continue
        idx.setdefault(nombre, []).append((t, k))
        toma = _toma_propia(nombre)
        if toma:
            idx.setdefault(toma, []).append((t, k))
    return idx


class Huellas(dict):
    """Las huellas guardadas: .get(clave) encuentra también la de un archivo que cambió unos bytes (clave_parecida)."""
    _idx = None

    def _guardada(self, clave):
        if dict.__contains__(self, clave):
            return clave
        if self._idx is None:
            self._idx = indice_claves(self.keys())
        return clave_parecida(clave, self._idx) if isinstance(clave, str) else None

    def get(self, clave, defecto=None):
        k = self._guardada(clave)
        return dict.get(self, k, defecto) if k else defecto

    def __contains__(self, clave):                    # armar_ref: «k in hs and hs[k]»
        return self._guardada(clave) is not None

    def __missing__(self, clave):
        k = self._guardada(clave)
        if k is None:
            raise KeyError(clave)
        return dict.__getitem__(self, k)


_HUELLAS_MEMO = {"de": None, "h": None}
_HUELLAS_CANDADO = threading.Lock()


def leer_huellas():
    """{clave nombre|tamaño: (tiempos, matriz N x 768 float32 de largo 1)} de lo ya mirado (Huellas: .get tolera que
    el archivo haya cambiado unos bytes).
    (15-dic, medido por el ayudante de rendimiento: huellas_tomas.json, 26 MB y 5.858 entradas, se leía 2 veces por
    versión y 6 en la película, 0,16-0,25 s cada vez) queda en memoria por (ruta, fecha, tamaño) del archivo: cada
    llamada da un diccionario NUEVO (se le puede agregar o quitar) con las MISMAS matrices, de SOLO LECTURA (cambiarlas
    en su sitio da error en vez de estropear las de los demás). Si el archivo cambia (_guardar_huellas), se lee otra vez."""
    ruta = _huellas_ruta()
    try:
        st = os.stat(ruta)
        de = (ruta, st.st_mtime_ns, st.st_size)
    except OSError:
        return Huellas()
    if os.environ.get("TRAILER_HUELLAS_MEMO") == "0":             # (para medir: como antes, del disco cada vez)
        return Huellas(_leer_huellas_disco(ruta))
    with _HUELLAS_CANDADO:
        if _HUELLAS_MEMO["de"] != de:
            _HUELLAS_MEMO["h"], _HUELLAS_MEMO["de"] = _leer_huellas_disco(ruta), de
        return Huellas(_HUELLAS_MEMO["h"])


def _leer_huellas_disco(ruta, largo=768):
    """{clave: (tiempos, N x largo normalizada)}; largo None = el que tenga cada una (bytes / cuadros)."""
    import numpy as np
    try:
        with open(ruta, encoding="utf-8") as f:
            guardadas = dict(json.load(f).get("h") or {})
    except Exception:
        return {}
    out = {}
    for k, v in guardadas.items():
        try:
            m = np.frombuffer(base64.b64decode(v["q"]), np.int8).astype(np.float32)
            m = m.reshape(len(v["t"]), -1) if largo is None else m.reshape(-1, largo)
            m /= np.maximum(1e-6, np.linalg.norm(m, axis=1, keepdims=True))
            m.flags.writeable = False
            out[k] = (v["t"], m)
        except Exception:
            pass
    return out


class _CandadoArchivo:
    """(3-dic) Candado ENTRE PROCESOS para huellas_tomas.json. VISTO en la boda 14-nov: el preanálisis (ventana) y el
    armado (otro proceso) guardaban a la vez: cada uno leía, agregaba lo suyo y escribía, y el último borraba lo del otro
    (64 de 87 tomas sin huella: sin ellas no hay variedad por imagen ni se ve el piso). Un archivo .lock creado en
    exclusiva; uno de más de 60 s es de un proceso que murió."""
    def __init__(self, ruta, espera=20.0):
        self.ruta, self.espera, self.fd = ruta + ".lock", espera, None

    def __enter__(self):
        fin = time.time() + self.espera
        while True:
            try:
                self.fd = os.open(self.ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.ruta) > 60:
                        os.remove(self.ruta)
                        continue
                except OSError:
                    pass
                if time.time() > fin:
                    return self                  # no se espera para siempre: se guarda igual
                time.sleep(0.1)
            except OSError:
                return self

    def __exit__(self, *a):
        if self.fd is not None:
            try:
                os.close(self.fd)
                os.remove(self.ruta)
            except OSError:
                pass


def _guardar_huellas(nuevas, ruta=None):
    """Agrega {clave: (tiempos, matriz N x 768)} a huellas_tomas.json (o a `ruta`: huellas_dino.json, mejora 2304)."""
    import numpy as np
    ruta = ruta or _huellas_ruta()
    with _candado_huellas, _CandadoArchivo(ruta):
        try:
            with open(ruta, encoding="utf-8") as f:
                j = json.load(f)
        except Exception:
            j = {}
        h = j.get("h") or {}
        for k, (t, m) in nuevas.items():
            q = np.clip(np.round(m * 127.0 / np.maximum(1e-6, np.abs(m).max(axis=1, keepdims=True))), -127, 127)
            h[k] = {"t": t, "q": base64.b64encode(q.astype(np.int8).tobytes()).decode("ascii")}
        try:
            os.makedirs(rutas.ANALISIS, exist_ok=True)
            with open(ruta + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "h": h}, f)
            os.replace(ruta + ".tmp", ruta)
        except OSError:
            pass


def _dino_ruta():
    return os.path.join(rutas.ANALISIS, "huellas_dino.json")


def _dino3_ruta():
    return os.path.join(rutas.ANALISIS, "huellas_dino3.json")


_DINO3_MEMO = {"de": None, "h": None}


def _juntas_ruta():
    return os.path.join(rutas.ANALISIS, "huellas_juntas.json")


_JUNTAS_MEMO = {"de": None, "h": None}


def leer_huellas_juntas():
    """(31-dic, mejora 3306) Las huellas de las dos gigantes juntas (huellas_juntas.json, N x 2816): solo del material analizado con ellas."""
    ruta = _juntas_ruta()
    try:
        st = os.stat(ruta)
        de = (ruta, st.st_mtime_ns, st.st_size)
    except OSError:
        return Huellas()
    with _HUELLAS_CANDADO:
        if _JUNTAS_MEMO["de"] != de:
            _JUNTAS_MEMO["h"], _JUNTAS_MEMO["de"] = _leer_huellas_disco(ruta, LARGO_JUNTAS), de
        return Huellas(_JUNTAS_MEMO["h"])


def _sig_ruta():
    return os.path.join(rutas.ANALISIS, "huellas_sig.json")


_SIG_MEMO = {"de": None, "h": None}


def leer_huellas_sig():
    """(17-dic, mejoras 2359-2361) Las huellas de SigLIP 2 grande de cada cuadro (huellas_sig.json): con ellas se
    rehacen los momentos clave y la festejada que salieron de SigLIP (_refestejada) en vez de con CLIP."""
    ruta = _sig_ruta()
    try:
        st = os.stat(ruta)
        de = (ruta, st.st_mtime_ns, st.st_size)
    except OSError:
        return Huellas()
    with _HUELLAS_CANDADO:
        if _SIG_MEMO["de"] != de:
            _SIG_MEMO["h"], _SIG_MEMO["de"] = _leer_huellas_disco(ruta, None), de
        return Huellas(_SIG_MEMO["h"])


def leer_huellas_dino3():
    """(17-dic, mejora 2355) Como leer_huellas_dino, las de DINOv3 grande (huellas_dino3.json, N x 1024). Solo del
    material analizado desde la mejora 2355."""
    ruta = _dino3_ruta()
    try:
        st = os.stat(ruta)
        de = (ruta, st.st_mtime_ns, st.st_size)
    except OSError:
        return Huellas()
    with _HUELLAS_CANDADO:
        if _DINO3_MEMO["de"] != de:
            _DINO3_MEMO["h"], _DINO3_MEMO["de"] = _leer_huellas_disco(ruta, 1024), de
        return Huellas(_DINO3_MEMO["h"])


_DINO_MEMO = {"de": None, "h": None}


def leer_huellas_dino():
    """(16-dic, mejora 2304) Como leer_huellas, las de DINOv2 (huellas_dino.json): {clave: (tiempos, N x 768)}. Solo
    del material analizado con DINOv2; lo de antes no la tiene (no se vuelve a mirar) y el armado sigue con CLIP."""
    ruta = _dino_ruta()
    try:
        st = os.stat(ruta)
        de = (ruta, st.st_mtime_ns, st.st_size)
    except OSError:
        return Huellas()
    with _HUELLAS_CANDADO:
        if _DINO_MEMO["de"] != de:
            _DINO_MEMO["h"], _DINO_MEMO["de"] = _leer_huellas_disco(ruta), de
        return Huellas(_DINO_MEMO["h"])


def _clave(ruta):
    return "%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta))


_CLAVES_HUELLAS = {"mtime": None, "claves": frozenset()}


def _tiene_huella(ruta):
    """(2-dic) ¿Está la huella de CLIP de este archivo en huellas_tomas.json? (las claves se leen una vez por cambio)."""
    try:
        mt = os.path.getmtime(_huellas_ruta())
    except OSError:
        return False
    if _CLAVES_HUELLAS["mtime"] != mt:
        try:
            with open(_huellas_ruta(), encoding="utf-8") as f:
                _CLAVES_HUELLAS["claves"] = frozenset((json.load(f).get("h") or {}).keys())
        except Exception:
            _CLAVES_HUELLAS["claves"] = frozenset()
        _CLAVES_HUELLAS["mtime"] = mt
        _CLAVES_HUELLAS["idx"] = None
    try:
        k = _clave(ruta)
    except OSError:
        return True                              # no se puede leer el archivo: no se pide otra vez
    if k in _CLAVES_HUELLAS["claves"]:
        return True
    # (14-dic) con unos bytes de más o de menos (los metadatos escritos dentro): ya la tiene, no se vuelve a mirar
    if _CLAVES_HUELLAS.get("idx") is None:
        _CLAVES_HUELLAS["idx"] = indice_claves(_CLAVES_HUELLAS["claves"])
    return clave_parecida(k, _CLAVES_HUELLAS["idx"]) is not None


# ----------------------------------------------------------------------------------------------- el analisis
def _lote_fotos(fotos, ex):
    """(17-dic, mejora 2362) {id(d): pre} de unas fotos: leídas en paralelo (ex) y miradas por el motor JUNTAS (CLIP,
    SigLIP y DINO en un pedido de hasta LOTE). Lo que no salga entero se deja fuera (esa foto se mira sola)."""
    import numpy as np
    leidas = [(d, r) for d, r in zip(fotos, ex.map(lambda d_: _cuadros(d_), fotos)) if r and r[0]]
    if not leidas:
        return {}
    imgs = [r[0][0][1] for _d, r in leidas]
    sigs, dinos, dinos3, junt = [], [], [], []
    hs, notas = _clip(imgs, sigs, dinos, dinos3, junt)
    if hs is None or len(hs) != len(imgs):
        return {}
    n = len(imgs)

    def juntas(lista):
        if not lista:
            return None
        m = np.concatenate(lista)
        return m if len(m) == n else None
    sg, d2, d3, jn = juntas(sigs), juntas(dinos), juntas(dinos3), juntas(junt)
    out = {}
    for i, (d, (cuadros, paso)) in enumerate(leidas):
        out[id(d)] = {"cuadros": cuadros[:1], "paso": paso, "hs": hs[i:i + 1], "notas": list(notas[i:i + 1]),
                      "sigs": [sg[i:i + 1]] if sg is not None else [], "dinos": [d2[i:i + 1]] if d2 is not None else [],
                      "dinos3": [d3[i:i + 1]] if d3 is not None else [],
                      "juntas": [jn[i:i + 1]] if jn is not None else []}
    return out


def mirar(d, clip=True, emo=True, pre=None):
    """Lo de un archivo (d: item del cache con ruta, tipo, dur): (resultado para d["ia_tomas"], huellas o None).
    pre: lo ya leído y mirado por el motor en lote (_lote_fotos), o None."""
    import numpy as np
    cuadros, paso = (pre["cuadros"], pre["paso"]) if pre else _cuadros(d)
    if not cuadros:
        raise RuntimeError("sin cuadros de %s" % os.path.basename(d["ruta"]))
    res = {"v": VERSION, "paso": paso, "nota": [], "emo": [], "clave": [], "mom": {}}
    emos = []
    if emo:
        for t, img in cuadros:
            rutas.revisar_parada()
            try:
                emos.append(emocion_de(img))
            except Exception:
                emos.append(None)
    res["emo"] = [round(e, 3) if e is not None else 0.0 for e in emos]
    hs = None
    dinos, dinos3, junt = [], [], []
    sg_claves = sg_mom = sg_todo = jn = None
    if clip:
        sigs = []
        if pre and pre.get("hs") is not None:        # (17-dic) ya mirada con las demás fotos de su lote
            hs, notas = pre["hs"], pre["notas"]
            sigs, dinos, dinos3 = list(pre["sigs"]), list(pre["dinos"]), list(pre["dinos3"])
            junt = list(pre.get("juntas") or [])
        else:
            hs, notas = _clip([img for _, img in cuadros], sigs, dinos, dinos3, junt)
        st = _textos_siglip() if sigs else None
        if hs is not None and st is not None and sum(len(x) for x in sigs) == len(cuadros):
            # (1.9.28) SigLIP 2, solo la CALIDAD (pares buena / mala). MEDIDO en 256 cuadros de la boda 14-nov: lo peor
            # fue piso, barridos y desenfoque; lo mejor, detalles nitidos (correlacion con LAION 0,16: mide otra cosa).
            # Los momentos clave siguen con CLIP: con SigLIP, en 6 cuadros revisados a ojo, CLIP acerto 3 y SigLIP 1
            sg = np.concatenate(sigs)
            if _m.get("sig_grande") and _activa(2359):       # (mejora 2359) los momentos clave, con SigLIP 2 grande
                sg_claves = (sg, st)
            if _m.get("sig_grande") and _activa(2360):       # (mejora 2360) y el momento del día
                sg_mom = (sg, st)
            if _m.get("sig_grande"):                          # (17-dic) su huella se guarda (huellas_sig.json)
                sg_todo = sg
            cal = sg @ st["calidad"].T * st["escala"]
            dif = cal[:, 0::2] - cal[:, 1::2]
            res["cal"] = [round(float(x), 3) for x in (1.0 / (1.0 + np.exp(-dif))).mean(axis=1)]
            res["sig"] = 2 if _m.get("sig_grande") else 1      # (16-dic) 2 = con SigLIP 2 grande (mejora 2302)
            vistas = vistas_de(sg, st)
            if vistas:
                res["vistas"] = vistas
        jt = _textos_juntas() if hs is not None and junt and sum(len(x) for x in junt) == len(cuadros) else None
        if jt:                                       # (31-dic, mejora 3306) las dos gigantes juntas, en lugar de la grande
            jn = np.concatenate(junt)
            res["juntas"] = 1
            sg_claves = sg_mom = (jn, jt)
            cal, notas = _calidad_juntas(jn, jt)
            res["cal"], notas = [round(float(x), 3) for x in cal], [float(x) for x in notas]
            res.pop("vistas", None)
            vistas = vistas_de(jn, jt)
            if vistas:
                res["vistas"] = vistas
        if hs is not None:
            det = _detalle(d)                    # (al volver a mirar, la 12B ya puede haber dicho lo suyo)
            res["nota"] = [round(n, 2) if n is not None else None for n in notas]
            g = gente_de(hs)
            if g is not None:
                res["gente"] = [round(float(x), 3) for x in g]
                res["gente_v"] = gente_v()
            _poner_cabina(res, hs)               # (mejora 2377)
            fsig = (jn is not None or sg_todo is not None) and _activa(2361)
            f = festejada_de(hs, det, (jn if jn is not None else sg_todo) if fsig else None)
            if f is None and fsig:
                fsig, f = False, festejada_de(hs, det)
            if f is not None:
                res["festejada"] = [round(float(x), 3) for x in f]
                res["festejada_v"] = festejada_v()
                _marca(res, "festejada_12b", _festejada_12b(det))
                _marca(res, "festejada_sig", 1 if fsig else None)       # (mejora 2361) salió de SigLIP 2 grande
            txt, mom = _textos()
            if txt is not None:
                fuera = []
                res["clave"] = claves_de([t for t, _ in cuadros], hs, det, fuera=fuera, sig=sg_claves)
                if sg_claves is not None:
                    res["clave_sig"] = 2 if _activa(2560) else 1     # (mejora 2359) de SigLIP 2 grande (2: con la 2560)
                if fuera:
                    res["clave_fuera"] = fuera
                _marca(res, "clave_12b", _clave_12b_v(det))
                if res["clave"] is not None:
                    _poner_cosas(res, [t for t, _ in cuadros], hs)      # (mejoras 1430 y 1427)
                # (17-dic, mejora 2360) el momento del día con SigLIP 2 grande: MEDIDO en 46 cuadros del XV 13-dic y la
                # boda 27-nov con su momento claro, CLIP acierta 27 (la ceremonia al aire libre 1 de 18: la ve fiesta) y
                # SigLIP 37 (ceremonia 11 de 18, preparativos 4 de 4, fiesta 22 de 24; sus 2 fiestas vistas preparativos
                # no llegan a FOTO_OTRO_MOMENTO, así que ninguna foto cambia de capítulo por ellas)
                if sg_mom is not None:
                    pm = _suave(sg_mom[0] @ sg_mom[1]["momentos"].T, float(sg_mom[1].get("escala") or 100.0)).mean(axis=0)
                    res["mom_sig"] = 1
                else:
                    pm = _suave(hs @ mom.T).mean(axis=0)
                res["mom"] = {MOMENTOS[k][0]: round(float(pm[k]), 3) for k in range(len(MOMENTOS))}
    _emo_con_gente(res)
    dn = None
    if hs is not None and dinos and sum(len(x) for x in dinos) == len(cuadros):      # (mejora 2304)
        dn = ([t for t, _ in cuadros], np.concatenate(dinos))
    dn3 = None
    if hs is not None and dinos3 and sum(len(x) for x in dinos3) == len(cuadros):    # (mejora 2355)
        dn3 = ([t for t, _ in cuadros], np.concatenate(dinos3))
    sgh = None
    if hs is not None and sg_todo is not None and len(sg_todo) == len(cuadros):
        sgh = ([t for t, _ in cuadros], sg_todo)
    jnh = ([t for t, _ in cuadros], jn) if hs is not None and jn is not None else None
    return res, (None if hs is None else ([t for t, _ in cuadros], hs)), dn, dn3, sgh, jnh


def _marca(x, campo, valor):
    """x[campo] = valor (sin el campo si es None: lo de antes de las mejoras queda igual que antes)."""
    if valor is None:
        x.pop(campo, None)
    else:
        x[campo] = valor


def _emo_con_gente(x):
    """(mejora 1460) En x (un ia_tomas) la emoción de los cuadros donde CLIP no ve gente (< EMO_GENTE_MIN) va a 0 y lo de
    antes queda en «emo_sin_gente»; apagada, lo guardado vuelve. Cambia x."""
    emo = list(x.get("emo") or [])
    for j, e in x.pop("emo_sin_gente", None) or ():
        if 0 <= int(j) < len(emo) and not emo[int(j)]:
            emo[int(j)] = e
    gente, quitados = x.get("gente") or [], []
    if _emo_gente_v() and len(gente) == len(emo):
        for j, (e, g) in enumerate(zip(emo, gente)):
            if e and g is not None and float(g) < EMO_GENTE_MIN:
                quitados.append([j, e])
                emo[j] = 0.0
    if "emo" in x:
        x["emo"] = emo
    if quitados:
        x["emo_sin_gente"] = quitados
    _marca(x, "emo_gente", _emo_gente_v())
    return x


def _tipo_evento():
    try:
        with open(rutas.ESTADO, encoding="utf-8") as f:
            return str(json.load(f).get("tipo_evento") or "").lower() or None
    except Exception:
        return None


def _nombra_la_12b(tipo):
    """Los momentos que la 12B puede nombrar en ese tipo de evento (vision_ia.claves_de) o None si no se sabe."""
    try:
        import vision_ia
        return set(vision_ia.claves_de(tipo)) if tipo else None
    except Exception:
        return None


def _por_familia(pr, frases):
    """(mejora 2560) De las probabilidades por frase (N x frases) a [(clave, p)] por cuadro: cada clave suma sus frases,
    cada familia (CLAVE_FAMILIA) suma sus claves; gana la familia mayor y dentro de ella la clave mayor. p = la de la
    familia (con CLAVE_JUNTAS, la de las dos). Las frases sin etiqueta no ganan: solo se llevan su parte."""
    import numpy as np
    claves = list(dict.fromkeys(e for e, _ in frases if e))
    fams = list(dict.fromkeys(CLAVE_FAMILIA.get(c, c) for c in claves))
    s = np.stack([pr[:, [k for k, (e, _) in enumerate(frases) if e == c]].sum(axis=1) for c in claves], axis=1)
    sf = np.stack([s[:, [k for k, c in enumerate(claves) if CLAVE_FAMILIA.get(c, c) == f]].sum(axis=1) for f in fams],
                  axis=1)
    jun = [k for k, f in enumerate(fams) if f in CLAVE_JUNTAS]
    out = []
    for j in range(len(pr)):
        f = int(np.argmax(sf[j]))
        p = float(sf[j, jun].sum()) if f in jun else float(sf[j, f])
        k = max((k for k, c in enumerate(claves) if CLAVE_FAMILIA.get(c, c) == fams[f]), key=lambda k: float(s[j, k]))
        out.append((claves[k], min(1.0, p)))
    return out


def claves_de(ts, hs, det=None, tipo=None, fuera=None, sig=None, mas=None):
    """[[t, clave, prob]] de los momentos clave de unas huellas de CLIP (las frases de hoy). det: lo que dijo la 12B de
    la toma (mejora 1541: si dijo «ninguno», lo que ella podía nombrar necesita CLAVE_12B_SUBE en ESA toma; lo que ya
    no pasa va a `fuera` como [t, clave, prob, «12b: ninguno»]). sig = (huellas de SigLIP 2 grande, _textos_siglip()):
    con ellas, en vez de CLIP (mejora 2359, desde CLAVE_MIN_SIG). mas: con FRASES_2560 y por familias (None: si la mejora
    2560 está encendida; False: como se marcaron las tomas de antes, clave_sig = 1)."""
    import numpy as np
    juntas = None
    if sig is not None:
        sg, st = sig
        if (_activa(2560) if mas is None else mas) and st.get("mas") is not None and len(st["mas"]) == len(FRASES_2560):
            juntas = _por_familia(_suave(sg @ np.concatenate([st["frases"], st["mas"]]).T,
                                         float(st.get("escala") or 100.0)), FRASES + FRASES_2560)
        else:
            pr = _suave(sg @ st["frases"].T, float(st.get("escala") or 100.0))
        minimo = CLAVE_MIN_JUNTAS if st.get("juntas") else CLAVE_MIN_SIG
    else:
        txt, _mom = _textos()
        if txt is None:
            return None
        pr = _suave(hs @ txt.T)
        minimo = CLAVE_MIN
    dice = str(det.get("clave") or "") if det and _activa(1541) else ""
    nombra = None
    if dice == "ninguno":
        nombra = _nombra_la_12b(tipo or _tipo_evento())
    # (mejora 3306) con las gigantes, en una boda la entrada va con el corte de todas
    por = {} if sig is not None and sig[1].get("juntas") and (tipo or _tipo_evento()) == "boda" else CLAVE_MIN_POR
    out = []
    for j, t in enumerate(ts):
        if juntas is not None:
            et, p = juntas[j]
        else:
            k = int(np.argmax(pr[j]))
            et = FRASES[k][0]
            if not et:
                continue
            p = float(pr[j, k])
        base = max(minimo, por.get(et, 0.0))
        umbral = base
        suyos = CLAVE_12B.get(et, ()) if juntas is None or et not in CLAVE_SIN_12B else ()
        if dice == "ninguno" and suyos and (nombra is None or any(s in nombra for s in suyos)):
            umbral = max(base, CLAVE_12B_SUBE)          # ella podía nombrarlo y dijo que no pasa
        if p >= umbral:
            out.append([t, et, round(p, 2)])
        elif p >= base and fuera is not None:
            fuera.append([t, et, round(p, 2), FUERA_12B])
    return out


MARCA_12B = "12b"                 # [t, clave, p, "12b"]: entró por lo que vio la 12B (hoy no se pone; se quita si hay)
FUERA_12B = "12b: ninguno"        # en clave_fuera: salió porque la 12B dijo que en esa toma no pasa

# (15-dic, mejora 1430 de las 1000: «negativas sacadas de los falsos medidos») el «lazo» de CLIP marcaba a los novios
# en el altar o SENTADOS toda la ceremonia (boda 5-dic: 260 cuadros en 15 archivos y el lazo solo se ve en 057 y 061;
# BODA 27: 380 en 33; 14 NOV REU: 71 fotos de la misa; MAZATE: 58 sin lazo a la vista). Lo que separa es la MISMA escena
# con y sin el lazo: (lazo a la vista - novios en el altar) en la toma. Medido por archivo (el mayor de sus cuadros
# marcados): con lazo de verdad 0,049-0,100 (BODA 27: 073, 072, 089, 083, 084, 082, 071, 078; 5-dic: 061 0,100 y 057
# 0,090; REU: la foto del lazo en la mesa 0,056); sin lazo a la vista <= 0,044 (5-dic 050 0,024 con 74 cuadros, BODA 27
# 069 0,041 con 75, MAZATE <= 0,011). Una toma sin el lazo a la vista pierde sus marcas de lazo (a clave_fuera con
# FUERA_LAZO): ya no sale «El lazo» sobre los novios sentados. No toca ninguna otra clave (aplausos, firma: igual).
LAZO_SI = "a photo of a bride and groom with a large white rosary lasso looped around both of their shoulders"
LAZO_NO = "a photo of a bride and groom at the altar during a wedding ceremony"
LAZO_DIF = 0.045
LAZO_V = 1
FUERA_LAZO = "sin lazo a la vista"
# (15-dic, mejora 1427 de las 1000: «cada clave contra sus negativas») lo mismo con los «anillos»: CLIP marcaba la CAJA de
# los anillos en el arreglo (14-nov: 8 videos y 67 cuadros, 003/004 «dos anillos en una caja azul»; fotos de detalle de
# 14 NOV y 27 NOV) como el intercambio. Manos poniendo el anillo contra los anillos en su caja: con el intercambio
# 0,031-0,092 (27 NOV, 14 NOV, REU, 5-dic FX30 44-45, BODA 27), la caja o el detalle <= 0,011. Medido en 6 eventos.
# Probado y NO puesto (no separan): beso (sale más alto el brindis o cantar que el beso de verdad), ramo (el juego de los
# listones de 5-dic ES el ramo), liga (los hombres con la cajita y los pajecitos salen más alto que el juego de la liga).
ANILLOS_SI = "a close-up photo of hands exchanging wedding rings"
ANILLOS_NO = "a close-up photo of wedding rings in an open ring box"
# clave -> (mejora, la escena CON la cosa, la misma SIN ella, corte, versión)
COSAS = {"lazo": (1430, LAZO_SI, LAZO_NO, LAZO_DIF, LAZO_V),
         "anillos": (1427, ANILLOS_SI, ANILLOS_NO, 0.025, 1)}


def _fuera_cosa(cl):
    return "sin %s a la vista" % cl                      # «sin lazo a la vista» = FUERA_LAZO


def _cosa_v(cl):
    m, _si, _no, _dif, v = COSAS[cl]
    return v if _activa(m) else None


def _lazo_v():
    return _cosa_v("lazo")


def _con_cosa(x, cl):
    return any(c[1] == cl for c in x.get("clave") or []) or any(
        len(c) > 3 and c[3] == _fuera_cosa(cl) for c in x.get("clave_fuera") or [])


def _con_lazo(x):
    return _con_cosa(x, "lazo")


def _cosas_pendientes(x):
    """(mejoras 1430 y 1427) True si alguna cosa (lazo, anillos) está por rehacer: encendida, apagada o con otro corte."""
    return any(x.get("clave_" + cl) != (_cosa_v(cl) if _con_cosa(x, cl) else None) for cl in COSAS)


def _textos_cosas():
    if _m.get("cosas") is None:
        orden = sorted(COSAS)
        r = _pedir({"textos": [f for cl in orden for f in COSAS[cl][1:3]]})
        if not r:
            return None
        v = _vectores(r["emb"])
        _m["cosas"] = {cl: v[2 * i:2 * i + 2] for i, cl in enumerate(orden)}
    return _m["cosas"]


def _poner_cosas(x, ts, hs):
    """(mejoras 1430 lazo y 1427 anillos) Por cada cosa: deshace lo de antes (lo que salió por «sin X a la vista» vuelve)
    y, encendida, saca las marcas de esa clave de una toma donde la cosa no se ve en ninguno de sus cuadros marcados (la
    misma escena con la cosa menos sin ella < su corte). Cambia x; None si CLIP falló."""
    import numpy as np
    for cl_cosa, (_m_, _si, _no, dif, _v) in COSAS.items():
        tag = _fuera_cosa(cl_cosa)
        vuelve = [list(c[:3]) for c in x.get("clave_fuera") or [] if len(c) > 3 and c[3] == tag]
        fu = [c for c in x.get("clave_fuera") or [] if not (len(c) > 3 and c[3] == tag)]
        cl = list(x.get("clave") or [])
        tiene = {_llave(c) for c in cl}
        cl += [c for c in vuelve if _llave(c) not in tiene]
        cl.sort(key=lambda c: float(c[0]))
        suyas = [c for c in cl if c[1] == cl_cosa]
        if _cosa_v(cl_cosa) is not None and suyas and ts is not None and len(ts) and hs is not None:
            vs = _textos_cosas()
            if vs is None:
                return None
            tt = np.asarray(ts, dtype=np.float32)
            filas = [int(np.argmin(np.abs(tt - float(c[0])))) for c in suyas]
            s = np.asarray(hs, dtype=np.float32)[filas] @ vs[cl_cosa].T
            if float((s[:, 0] - s[:, 1]).max()) < dif:
                fu += [list(c[:3]) + [tag] for c in suyas]
                cl = [c for c in cl if c[1] != cl_cosa]
        x["clave"] = cl
        _marca(x, "clave_fuera", fu or None)
        _marca(x, "clave_" + cl_cosa, _cosa_v(cl_cosa) if suyas or vuelve else None)
    return x


_poner_lazo = _poner_cosas          # (nombre de la 5.a tanda)


def _llave(c):
    return round(float(c[0]), 1), str(c[1])


def _quitar_12b(x):
    """Deshace en x (un ia_tomas) lo que puso la 12B en los momentos clave (sin huella): fuera lo que entró por ella y de
    vuelta lo que sacó. Cambia x."""
    x.pop("clave_12b", None)
    if not any(len(c) > 3 and c[3] in (MARCA_12B, FUERA_12B)
               for c in list(x.get("clave") or []) + list(x.get("clave_fuera") or [])):
        return x                                   # nada suyo: queda tal cual
    cl = [c for c in x.get("clave") or [] if not (len(c) > 3 and c[3] == MARCA_12B)]
    tiene = {_llave(c) for c in cl}
    fu = []
    for c in x.get("clave_fuera") or []:
        if len(c) > 3 and c[3] == FUERA_12B:
            if _llave(c) not in tiene:
                cl.append(list(c[:3]))
        else:
            fu.append(c)
    x["clave"] = cl
    _marca(x, "clave_fuera", fu or None)
    x.pop("clave_12b", None)
    return x


def _poner_12b(x, ts, hs, det, tipo, sig=None):
    """(mejora 1541) Sobre los momentos clave GUARDADOS de x (no se recalculan: pudieron salir con otras frases), solo lo
    que cambia la 12B: lo que ella saca va a clave_fuera. None si CLIP falló."""
    _quitar_12b(x)
    if _clave_12b_v(det) is None:
        return x
    fuera = []
    # (mejora 2359) con SigLIP si de ahí salieron, y con las frases con que salieron (mejora 2560: clave_sig = 2)
    con = claves_de(ts, hs, det, tipo, fuera, sig=sig, mas=x.get("clave_sig") == 2)
    if con is None:
        return None
    sale = {_llave(c) for c in fuera}
    cl, fu = [], list(x.get("clave_fuera") or [])
    for c in x.get("clave") or []:
        (fu.append(list(c[:3]) + [FUERA_12B]) if _llave(c) in sale else cl.append(c))
    x["clave"] = cl
    _marca(x, "clave_fuera", fu or None)
    x["clave_12b"] = _clave_12b_v(det)
    return x


def _reclaves(tomas, log=print):
    """(7-dic) Las tomas miradas con una VERSION que solo difiere en las frases (VERSION_SOLO_FRASES) y con su huella
    guardada: los momentos clave se recalculan con esa huella (segundos) en vez de volver a mirar cada video (minutos).
    Devuelve cuántas quedaron al día."""
    viejas = [d for d in tomas if (d.get("ia_tomas") or {}).get("v") in VERSION_SOLO_FRASES and d.get("ruta")]
    if not viejas or not con_clip():
        return 0
    hs_todas = leer_huellas()
    con_h = []
    for d in viejas:
        try:
            h = hs_todas.get(_clave(d["ruta"]))
        except OSError:
            h = None
        if h is not None and len(h[0]) == len(h[1]):
            con_h.append((d, h))
    if not con_h or not _arrancar(log):
        return 0
    n = 0
    tipo = _tipo_evento()
    for d, (ts, hs) in con_h:
        rutas.revisar_parada()
        det, fuera = _detalle(d), []
        cl = claves_de(ts, hs, det, tipo, fuera)
        if cl is None:
            break
        d["ia_tomas"] = dict(d["ia_tomas"], v=VERSION, clave=cl)
        d["ia_tomas"].pop("clave_fuera", None)
        d["ia_tomas"].pop("clave_sig", None)          # (17-dic, auditoría) rehechos con CLIP: ya no son de SigLIP
        if fuera:
            d["ia_tomas"]["clave_fuera"] = fuera
        _marca(d["ia_tomas"], "clave_12b", _clave_12b_v(det))
        n += 1
    if n:
        log("IA de las tomas: momentos de boda y XV puestos al día en %d archivos (con su huella, sin volver a mirar)." % n)
    return n


def _refestejada(tomas, log=print):
    """(7-dic) Las tomas ya miradas (VERSION de hoy) con «festejada» de otra versión, y desde el 15-dic (mejoras 1541,
    1551, 1558 y 1460 de las 1000) con «gente» de otra versión o lo que dijo la 12B aún sin usar (_pendiente): con la
    huella guardada (segundos) en vez de volver a mirar cada video. Devuelve cuántas quedaron al día."""
    import numpy as np
    fv = festejada_v()
    sin = []
    for d in tomas:
        x = d.get("ia_tomas") or {}
        if x.get("v") != VERSION or not d.get("ruta"):
            continue
        que = _pendiente(d)
        if x.get("festejada_v") != fv:
            que.add("festejada")
        if que:
            sin.append((d, que))
    if not sin:
        return 0
    solo_emo = [(d, q) for d, q in sin if q == {"emo"}]
    for d, _q in solo_emo:                   # la emoción sin gente no necesita CLIP
        d["ia_tomas"] = _emo_con_gente(dict(d["ia_tomas"]))
    sin = [(d, q) for d, q in sin if q != {"emo"}]
    if not sin or not con_clip():
        return len(solo_emo)
    hs_todas = leer_huellas()
    con_h = []
    for d, que in sin:
        try:
            h = hs_todas.get(_clave(d["ruta"]))
        except OSError:
            h = None
        if h is not None and len(h[0]) == len(h[1]) and len(h[0]):
            con_h.append((d, que, h))
    if not con_h or not _arrancar(log):
        return len(solo_emo)
    n, cuenta, tipo = 0, {}, _tipo_evento()
    sg_todas = jn_todas = None
    for d, que, (ts, hs) in con_h:
        rutas.revisar_parada()
        hs = np.asarray(hs, dtype=np.float32)
        x, det = dict(d["ia_tomas"]), _detalle(d)
        # (17-dic, mejoras 2359-2361) lo que salió de SigLIP 2 grande se rehace con SU huella (huellas_sig.json); si no
        # está o no se carga la grande, con CLIP como antes y sin la marca
        sg = sgt = None
        if x.get("juntas"):                      # (mejora 3306) lo de las gigantes, con la suya
            if jn_todas is None:
                jn_todas = leer_huellas_juntas()
            try:
                h2 = jn_todas.get(_clave(d["ruta"]))
            except OSError:
                h2 = None
            if h2 is not None and len(h2[0]) == len(ts) and _textos_juntas():
                sg, sgt = np.asarray(h2[1], dtype=np.float32), _textos_juntas()
        elif x.get("clave_sig") or x.get("festejada_sig"):
            if sg_todas is None:
                sg_todas = leer_huellas_sig()
            try:
                h2 = sg_todas.get(_clave(d["ruta"]))
            except OSError:
                h2 = None
            st = _textos_siglip() if h2 is not None and _m.get("sig_grande") else None
            if h2 is not None and st is not None and len(h2[0]) == len(ts):
                sg, sgt = np.asarray(h2[1], dtype=np.float32), st
        if "festejada" in que:
            usa = sg is not None and bool(x.get("festejada_sig")) and _activa(2361)
            f = festejada_de(hs, det, sg if usa else None)
            if not usa:
                x.pop("festejada_sig", None)
            if f is None:
                break
            x.update(festejada=[round(float(v), 3) for v in f], festejada_v=fv)
            _marca(x, "festejada_12b", _festejada_12b(det))
        if "gente" in que:
            g = gente_de(hs)
            if g is None:
                break
            x.update(gente=[round(float(v), 3) for v in g], gente_v=gente_v())
        if "cabina" in que and not _poner_cabina(x, hs):
            break
        clip_entera = "clave_clip" in que or (x.get("clave_sig") and sg is None and "clave" in que)
        if clip_entera:
            # (17-dic, auditoría) sin SigLIP (mejora 2359 apagada o sin su huella) los momentos se rehacen ENTEROS con CLIP
            # y su corte: cruzar los «fuera» de CLIP con momentos de SigLIP mezclaba los dos
            fuera = []
            cl = claves_de(ts, hs, det, tipo, fuera)
            if cl is None:
                break
            x["clave"] = cl
            _marca(x, "clave_fuera", fuera or None)
            _marca(x, "clave_12b", _clave_12b_v(det))
            x.pop("clave_sig", None)
        elif "clave" in que and _poner_12b(x, ts, hs, det, tipo,
                                           sig=(sg, sgt) if sg is not None and x.get("clave_sig") and _activa(2359)
                                           else None) is None:
            break
        if "mom_clip" in que:                   # (17-dic) la mejora 2360 apagada: el momento del día, con CLIP
            _txt, mom = _textos()
            if mom is None:
                break
            pm = _suave(hs @ mom.T).mean(axis=0)
            x["mom"] = {MOMENTOS[k][0]: round(float(pm[k]), 3) for k in range(len(MOMENTOS))}
            x.pop("mom_sig", None)
        if ("clave" in que or "clave_clip" in que or "lazo" in que) and _poner_cosas(x, ts, hs) is None:
            break
        d["ia_tomas"] = _emo_con_gente(x)
        for q in que:
            cuenta[q] = cuenta.get(q, 0) + 1
        n += 1
    if n:
        log("IA de las tomas: puesto al día con su huella, sin volver a mirar (%s)." % ", ".join(
            "%s en %d" % ({"festejada": "dónde salen los novios / la festejada", "gente": "la gente",
                           "clave": "los momentos clave con lo que vio la IA grande",
                           "lazo": "el lazo y los anillos solo donde se ven",
                           "cabina": "la cabina de fotos",
                           "emo": "la emoción sin gente", "clave_clip": "los momentos clave otra vez con CLIP",
                           "mom_clip": "el momento del día otra vez con CLIP"}.get(k, k), v)
            for k, v in sorted(cuenta.items())))
    return n + len(solo_emo)


def despues_del_detalle(tomas, log=print):
    """(15-dic, mejoras 1541 y 1551) Para llamar DESPUÉS de que la 12B miró cada toma de principio a fin (detalle): pone
    al día con la huella guardada lo que depende de lo que ella dijo (momentos clave y festejada), sin volver a mirar
    nada. tomas: items del cache con «ruta». Sin esto, se hace solo en el armado siguiente (ia_tomas.falta)."""
    if not disponible() or not con_clip():
        return 0
    van = [d for d in tomas if (d.get("ia_tomas") or {}).get("v") == VERSION and _pendiente(d)]
    if not van:
        return 0
    usar()
    try:
        return _refestejada(van, log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: los momentos clave no se cruzaron con lo que vio la IA grande (%s)" % ex)
        return 0
    finally:
        soltar()


def analizar(tomas, log=print):
    """tomas: items del cache (con ruta, tipo, dur). Mira las que faltan y deja d["ia_tomas"] en cada una."""
    if not disponible():
        return 0
    try:                                     # (7-dic) solo cambiaron las frases: con la huella guardada, sin volver a mirar
        _reclaves([d for d in tomas if falta(d)], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: los momentos nuevos se miran de nuevo toma por toma (%s)" % ex)
    try:                                     # (7-dic) dónde sale la festejada: también con la huella guardada
        _refestejada([d for d in tomas if falta(d)], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: la festejada se mira de nuevo toma por toma (%s)" % ex)
    faltan = [d for d in tomas if falta(d)]
    if not faltan:
        return 0
    clip = con_clip() and _arrancar(log)
    emo = con_emocion()
    if not clip and not emo:
        return 0
    global PASO, MAX_CUADROS
    if clip and CLIP_CPU and _m.get("onnx") == "DmlExecutionProvider":
        # (4-dic) el liviano miraba un cuadro cada 8 s porque CLIP iba en el procesador (~0,7 s por cuadro); con DirectML
        # va en la tarjeta (0,04 s): lo mismo que el liviano con NVIDIA
        PASO, MAX_CUADROS = min(PASO, 4.0), max(MAX_CUADROS, 120)
    t0 = dicho = time.time()
    nv = sum(1 for d in faltan if d.get("tipo") != "foto")
    donde = {"DmlExecutionProvider": " con la tarjeta (DirectML)", "CPUExecutionProvider": " en el procesador (ONNX)"}
    log("IA de las tomas: %s en %d videos y %d fotos%s…" % (
        " y ".join(x for x, s in (("belleza y momentos clave (CLIP)", clip), ("emoción en las caras", emo)) if s),
        nv, len(faltan) - nv, donde.get(_m.get("onnx"), "") if clip else ""))
    huellas, hechos = {}, 0
    dinos = {}                                   # (mejora 2304) las de DINOv2, en huellas_dino.json
    dinos3 = {}                                  # (mejora 2355) las de DINOv3 grande, en huellas_dino3.json
    sigs_h = {}                                  # (17-dic) las de SigLIP 2 grande, en huellas_sig.json
    junt_h = {}                                  # (31-dic, mejora 3306) las de las dos gigantes, en huellas_juntas.json

    def uno(d):
        rutas.revisar_parada()
        try:
            return d, mirar(d, clip, emo)
        except rutas.Detenido:
            raise
        except Exception:
            return d, None

    pre_de = {}

    def uno_con(d):
        rutas.revisar_parada()
        try:
            return d, mirar(d, clip, emo, pre=pre_de.get(id(d)))
        except rutas.Detenido:
            raise
        except Exception:
            return d, None

    def en_orden(ex):
        # (17-dic, «mejora la rapidez»; MEDIDO con 59 fotos de 6000x4000 de la boda 27-nov) las FOTOS en lotes de LOTE: se
        # leen en paralelo y van al motor en UN pedido (antes un pedido por foto, y el motor atiende de a uno); después
        # cada una sigue como siempre. Los videos, como antes
        fotos = [d for d in faltan if d.get("tipo") == "foto"] if clip and _activa(2362) else []
        resto = [d for d in faltan if id(d) not in {id(x) for x in fotos}]
        for k in range(0, len(fotos), LOTE):
            lote = fotos[k:k + LOTE]
            pre_de.clear()
            try:
                pre_de.update(_lote_fotos(lote, ex))
            except rutas.Detenido:
                raise
            except Exception:
                pre_de.clear()                       # (sin lote: cada foto se mira sola, como antes)
            yield from ex.map(uno_con, lote)
        pre_de.clear()
        yield from ex.map(uno, resto)

    with ThreadPoolExecutor(HILOS) as ex:
        for n, (d, r) in enumerate(en_orden(ex), 1):
            if r is not None:
                d["ia_tomas"] = r[0]
                hechos += 1
                if os.environ.get("TRAILER_PAGINA") == "1":      # (23-dic, mejora 2824) sus notas, para la página
                    try:
                        import datos_analisis
                        datos_analisis.anotar_gusto(d, n, len(faltan), log)
                    except Exception:
                        pass
                if r[1] is not None:
                    try:
                        huellas[_clave(d["ruta"])] = r[1]
                    except OSError:
                        pass
                if len(r) > 2 and r[2] is not None:
                    try:
                        dinos[_clave(d["ruta"])] = r[2]
                    except OSError:
                        pass
                if len(r) > 3 and r[3] is not None:
                    try:
                        dinos3[_clave(d["ruta"])] = r[3]
                    except OSError:
                        pass
                if len(r) > 4 and r[4] is not None:
                    try:
                        sigs_h[_clave(d["ruta"])] = r[4]
                    except OSError:
                        pass
                if len(r) > 5 and r[5] is not None:
                    try:
                        junt_h[_clave(d["ruta"])] = r[5]
                    except OSError:
                        pass
            if len(huellas) >= 40:
                _guardar_huellas(huellas)
                huellas = {}
            if len(dinos) >= 40:
                _guardar_huellas(dinos, _dino_ruta())
                dinos = {}
            if len(dinos3) >= 40:
                _guardar_huellas(dinos3, _dino3_ruta())
                dinos3 = {}
            if len(sigs_h) >= 40:
                _guardar_huellas(sigs_h, _sig_ruta())
                sigs_h = {}
            if len(junt_h) >= 40:
                _guardar_huellas(junt_h, _juntas_ruta())
                junt_h = {}
            if n == len(faltan) or time.time() - dicho >= 6.0:
                dicho = time.time()
                log("  IA de las tomas %d/%d" % (n, len(faltan)))
    if huellas:
        _guardar_huellas(huellas)
    if dinos:
        _guardar_huellas(dinos, _dino_ruta())
    if dinos3:
        _guardar_huellas(dinos3, _dino3_ruta())
    if sigs_h:
        _guardar_huellas(sigs_h, _sig_ruta())
    if junt_h:
        _guardar_huellas(junt_h, _juntas_ruta())
    con_ellas = sum(1 for d in faltan if (d.get("ia_tomas") or {}).get("juntas"))
    if con_ellas:
        log("  Con SigLIP 2 gigante y CLIP bigG juntas: %d de %d." % (con_ellas, hechos))
    elif _m.get("juntas_falla"):
        log("  SigLIP 2 gigante y CLIP bigG no entraron en la tarjeta (%s): miró SigLIP 2 grande." % _m["juntas_falla"])
    if clip:
        soltar_juntas()                          # antes de la IA grande y del detalle: las tres no caben en 16 GB
    if clip and _m.get("sig_grande") and _activa(2561) and _activa(2567):
        try:                                     # (mejora 2567) con SigLIP 2 aún cargado, las frases de las acciones:
            import acciones                      # así el motor que las mira ya no lo carga solo para leerlas
            acciones.textos_voz()
        except Exception:
            pass
    claves = sum(len((d.get("ia_tomas") or {}).get("clave") or []) for d in faltan)
    log("IA de las tomas lista en %.0f s: %d archivos, %d momentos clave vistos." % (time.time() - t0, hechos, claves))
    if _activa(1595):
        try:
            _vigilar_deriva(faltan, log)
        except Exception:
            pass
    return hechos


# (15-dic, mejora 1595 de las 1000: «alarma de deriva») si en un evento CLIP, LAION o HSEmotion dan números muy lejos de
# los de siempre (5 veces más o menos momentos clave por minuto, ninguna cara con emoción, la belleza igual en todo), el
# modelo cambió o se rompió (como AST, que un día no oía nada): aviso en el registro, no cambia el armado. Lo de siempre
# es la mediana de los últimos eventos mirados de una vez (>= DERIVA_MIN archivos), en DATOS/analisis/ia_normal.json.
# MEDIDO con lo guardado: boda 14-nov 4,5 claves por minuto de video, 61 % de cuadros con la festejada, belleza 4,26
# ± 0,45; boda 5-dic 6,3, 60 %, 4,20 ± 0,25: lejos de avisar entre eventos de verdad.
DERIVA_MIN = 40
DERIVA_VECES = 5.0
DERIVA_GUARDA = 12


def _numeros(tomas):
    vids = [d for d in tomas if d.get("tipo") != "foto" and d.get("ia_tomas")]
    mins = sum(float(d.get("dur") or 0.0) for d in vids) / 60.0
    cl = sum(len(d["ia_tomas"].get("clave") or []) for d in vids)
    emo = [x for d in tomas for x in (d.get("ia_tomas") or {}).get("emo") or []]
    fest = [x for d in tomas for x in (d.get("ia_tomas") or {}).get("festejada") or [] if x is not None]
    notas = [x for d in tomas for x in (d.get("ia_tomas") or {}).get("nota") or [] if x is not None]
    media = sum(notas) / len(notas) if notas else None
    return {"archivos": len(tomas), "claves_min": round(cl / mins, 3) if mins >= 2.0 else None,
            "con_cara": round(sum(1 for x in emo if x) / float(len(emo)), 3) if emo else None,
            "festejada": round(sum(1 for x in fest if x >= 0.5) / float(len(fest)), 3) if fest else None,
            "nota_dif": round((sum((x - media) ** 2 for x in notas) / len(notas)) ** 0.5, 3) if notas else None}


def _vigilar_deriva(tomas, log):
    """Compara lo de este evento con lo de siempre y lo agrega a la historia (solo si se miró de una vez)."""
    if len(tomas) < DERIVA_MIN:
        return
    ruta = os.path.join(rutas.ANALISIS, "ia_normal.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            hist = json.load(f).get("eventos") or []
    except Exception:
        hist = []
    hoy = _numeros(tomas)
    nombres = {"claves_min": "momentos clave por minuto (CLIP)", "con_cara": "cuadros con cara y emoción (HSEmotion)",
               "festejada": "cuadros con la festejada (CLIP)", "nota_dif": "variedad de la belleza (LAION)"}
    raros = []
    if len(hist) >= 2:
        for k, nombre in nombres.items():
            vals = sorted(h[k] for h in hist if h.get(k) is not None)
            if hoy.get(k) is None or len(vals) < 2:
                continue
            med = vals[len(vals) // 2]
            if med > 0.02 and (hoy[k] > DERIVA_VECES * med or hoy[k] < med / DERIVA_VECES):
                raros.append("%s %.2f (lo de siempre: %.2f)" % (nombre, hoy[k], med))
    if raros:
        log("Aviso: la IA de las tomas dio números muy distintos a los de siempre: %s. ¿Cambió o se rompió un modelo?"
            % "; ".join(raros))
    try:
        os.makedirs(rutas.ANALISIS, exist_ok=True)
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"v": 1, "eventos": (hist + [dict(hoy, fecha=time.strftime("%Y-%m-%d %H:%M"))])[-DERIVA_GUARDA:]}, f)
        os.replace(ruta + ".tmp", ruta)
    except OSError:
        pass

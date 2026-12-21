# -*- coding: utf-8 -*-
"""
build_trailers.py - Arma un evento en las 4 plantillas del TRAILER DE XV (DaVinci Resolve Studio 21).

Usa el analisis de analizar_material.py (fotos y videos por hora, clasificados en MAQUILLAJE / IGLESIA /
FIESTA, con la calidad de cada medio segundo de video). Por cada plantilla "TRAILER XV - 1min/3min/15min/30min":
  1. La duplica como "<EVENTO> - 1min", etc. La plantilla NO se toca.
  2. Intro (pista V2): 8 fotos de 5 frames, con los whoosh de la plantilla. Solo esas 8 fotos.
  3. Zonas en V1 segun los marcadores de la plantilla:
       APERTURA (fin de las fotos -> MAQUILLAJE): resumen con las mejores tomas de todo el evento
       MAQUILLAJE / IGLESIA / FIESTA: videos de ese momento en orden; IGLESIA y FIESTA abren con dron
     Elige las mejores tomas (nitidas, bien expuestas, sin temblor) y corta al ritmo de la musica.
  4. Acabado: transiciones (fundido a negro entre momentos, encadenados suaves en las versiones largas,
     fundido final), titulos con diseno (letra script + subtitulo, sombra, animacion y fundidos),
     whoosh en cada cambio de momento, LUT de color activado.
  5. Clasifica por colores: media pool en carpetas MAQUILLAJE / IGLESIA / FIESTA y cada clip con su
     color (morado / verde / rosa), tambien en la timeline.
  6. Sin audio original. Deja el render en cola en EVENTO TERMINADO - <EVENTO>\\VIDEO TERMINADO (no lo inicia).

Se ejecuta dentro de Resolve: desde el programa (motor.py) o con el MCP (run_script_unsafe).
Variables opcionales antes de ejecutar: EVENTO, SOLO, REHACER, DRY_RUN, NOMBRE_XV, FRASE, FECHA_LUGAR.
"""
import os
import re
import math
import time
import bisect
import random
import collections
import datetime
import json
import importlib.util
from concurrent.futures import ThreadPoolExecutor

# ============================ CONFIGURACION ============================
import rutas                                     # carpetas del programa y de Resolve (Windows y Mac)
BASE = rutas.BASE
SKILL_DIR = rutas.PROGRAMA

# corte = (min, max) s por plano en las zonas; apertura = idem en el resumen inicial (mas rapido).
# tr = transiciones en frames: zona (fundido a negro entre momentos), suave (encadenado) en suaves_en,
#      final (fundido a negro al terminar). (16-nov) La persona vio feo el encadenado en TODOS los cortes («tiene un
#      efecto raro, las transiciones se ven feo»: doble imagen a cada rato): dentro de cada momento se corta al ritmo
#      y el encadenado va solo donde ayuda: al entrar o salir de una camara lenta o una foto, y entre dos planos con
#      un salto fuerte de luz (transiciones()). suaves_en queda vacio (se puede volver a poner por momento).
ZONAS_TODAS = ["MAQUILLAJE", "IGLESIA", "FIESTA"]
VERSIONES = [
    {"plantilla": "TRAILER XV - 1min", "sufijo": "1min", "seg": 60, "corte": (1.0, 2.2), "apertura": (0.6, 1.2),
     "grupo": "XV 1min - COLOR", "tr": {"zona": 14, "suave": 7, "suaves_en": (), "apertura": 3, "final": 30}},
    # (17-nov, la persona: «en el de 1 minuto al ritmo de la música; de 3 a 30, más tranquilo, para no aburrir con tanto
    # corte») planos mas largos en las versiones largas: 3 min 1,8-4,0 -> 2,4-5,0; 15 min 3-7 -> 4-9; 30 min 4-9 -> 5-12
    {"plantilla": "TRAILER XV - 3min", "sufijo": "3min", "seg": 180, "corte": (2.4, 5.0), "apertura": (0.8, 1.6),
     "grupo": "XV 3min - COLOR", "tr": {"zona": 20, "suave": 12, "suaves_en": (), "apertura": 4, "final": 42}},
    {"plantilla": "TRAILER XV - 15min", "sufijo": "15min", "seg": 900, "corte": (4.0, 9.0), "apertura": (1.2, 2.5),
     "grupo": "XV 15min - COLOR", "tr": {"zona": 28, "suave": 18, "suaves_en": (), "apertura": 5, "final": 54}},
    {"plantilla": "TRAILER XV - 30min", "sufijo": "30min", "seg": 1800, "corte": (5.0, 12.0), "apertura": (1.5, 3.0),
     "grupo": "XV 30min - COLOR", "tr": {"zona": 32, "suave": 20, "suaves_en": (), "apertura": 6, "final": 60}},
    # (21-dic, mejora 2390; la persona: «crea una plantilla horizontal 6 de 45 minutos») el de 45 MIN (Horizontal 6,
    # automaticas.LARGAS «TRAILER PLANTILLA 10»): el video largo como el de 30 (momentos en vivo con su voz, piano y la
    # fiesta al final) en 45 min. Se duplica la línea de 30 min del molde y se alarga (seg_plantilla = LARGO_45_BASE_S:
    # los capítulos, a escala; el cierre y la música se corren). Solo sale si se pide (SOLO) y con la mejora 2390
    {"plantilla": "TRAILER XV - 30min", "sufijo": "45min", "seg": 2700, "corte": (5.0, 12.0), "apertura": (1.5, 3.0),
     "grupo": "XV 30min - COLOR", "tr": {"zona": 32, "suave": 20, "suaves_en": (), "apertura": 6, "final": 60}},
    # (15-dic, la persona: «un video espectacular, bien editado, con audio, su música y efectos»; mejora 2001) la
    # PELÍCULA (Horizontal 5, automaticas.LARGAS «TRAILER PLANTILLA 8»): un largo que dura lo que dé el material, de
    # PELICULA_MIN_S a PELICULA_MAX_S (acortar_largos lo baja hasta donde no rellena ni repite), con UNA canción por
    # capítulo (musica_capitulos), sin fotos después de la intro (Planificador.sin_fotos) y lo demás como el de 15 min
    # (momentos en vivo con su voz, lentos, whoosh y luces en cada capítulo, final de fiesta a negro). Solo sale si se
    # pide (SOLO) y con la mejora 2001; «plantilla» es la línea que se duplica (pelicula_base: la de 15 o la de 30 min)
    {"plantilla": "TRAILER XV - 15min", "sufijo": "pelicula", "seg": 1200, "corte": (4.0, 9.0), "apertura": (1.2, 2.5),
     "grupo": "XV 15min - COLOR", "tr": {"zona": 28, "suave": 18, "suaves_en": (), "apertura": 5, "final": 54}},
]
PELICULA = "pelicula"
PELICULA_MIN_S, PELICULA_MAX_S = 600, 1200     # 10-20 min: con poco material no se estira, con mucho no pasa de 20
PELICULA_COMO = "15min"                        # sus medidas por versión (lentos, voces, momentos en vivo...): las del 15
PELICULA_BASES = (("TRAILER XV - 15min", 900), ("TRAILER XV - 30min", 1800))   # la más corta en la que cabe (acortada)
PELICULA_MARCAS = "TRAILER XV - 15min"         # los capítulos, en las proporciones de la de 15 min
LARGO_45 = "45min"                             # (mejora 2390) la Horizontal 6
LARGO_45_BASE_S = 1800                         # dura la línea del molde que se duplica (la de 30 min)
LARGO_45_COMO = "30min"                        # sus medidas por versión: las del de 30, × LARGO_45_X las que cuentan cosas
LARGO_45_X = 1.5
# (1.5.7, la persona: «las transiciones están muy bruscas») antes solo habia fundidos entre momentos y en algunas zonas
# de las versiones largas: todo lo demas era corte seco. Ahora: disolvencia corta en TODOS los cortes (mas corta en la
# apertura, que va al ritmo), mas larga en las versiones largas, y un fundido a color mas largo al cambiar de momento.
INTRO_CORTES = [5] * 8                  # 8 fotos de 5 frames (24 fps): las unicas fotos del video
# (17-nov, la persona: «en Ajustes, escoger los tipos de intro, ya sea la speed ramp u otras, con su SFX y musica») El
# ritmo de las 8 fotos de la apertura; todos suman 40 cuadros (el impacto de la musica y del SFX cae ahi, al arrancar
# el video). Cada uno tiene su SFX (hacer_sfx.RAMPAS -> recursos/sfx/XV_RAMPA*.wav; el del «zoom» lleva un riser con
# licencia y va en recursos/audio; sfx.momentos lo elige por el ritmo y, si falta, pone XV_RAMPA).
INTROS = {"rampa": [5] * 8,                      # pareja: una foto cada 5 cuadros
          "acelera": [9, 7, 6, 5, 4, 4, 3, 2],   # empieza lenta y se dispara hasta el impacto
          "frena": [2, 3, 4, 4, 5, 6, 7, 9],     # rafaga que se va deteniendo en la ultima foto
          "latido": [7, 3, 7, 3, 7, 3, 7, 3],    # de dos en dos, como un corazon
          # (1.9.0, la persona: «crea una intro rapid zoom», referencia «Efecto de alejamiento rápido en DaVinci
          # Resolve», 0-6 s; eligio «8 fotos que aceleran» y que sea la de por defecto) cada foto se aleja a velocidad
          # pareja (zoom_rapido: un Transform de Fusion con desenfoque de movimiento), cortes cada vez mas seguidos
          "zoom": [7, 6, 5, 5, 5, 4, 4, 4],
          # (1.9.28, la persona eligio 2 de 5 propuestas con fotos de la boda del 14-nov) «Destello dorado»: cada foto
          # se aleja suave de 1,09 con un destello calido en cada corte y una luz que cruza; «B/N a color»: fotos en
          # blanco y negro con grano y golpe de zoom que se aceleran, y el video entra A COLOR con un destello blanco.
          # Lo de cada foto va en su comp (_intro_comp); los destellos, en un overlay sobre la intro (overlays.intro)
          "destello": [7, 6, 5, 5, 5, 4, 4, 4],
          "byn": [9, 7, 6, 5, 4, 4, 3, 2]}
INTRO_NOMBRES = {"byn": "B/N a color"}    # el nombre en la ventana (si no, la clave con mayuscula)
INTRO_TIPO = "zoom"
try:
    import motor as _motor_intro
    INTRO_TIPO = str(os.environ.get("TRAILER_INTRO") or _motor_intro.leer_estado().get("intro_tipo") or "zoom").lower()
    INTRO_CORTES = list(INTROS.get(INTRO_TIPO, INTRO_CORTES))
except Exception:
    pass
INTRO_ZOOM = INTRO_TIPO == "zoom"
INTRO_FUSION = INTRO_TIPO in ("zoom", "destello", "byn")     # las que llevan un comp en cada foto (_intro_comp)
# (1.9.1, la persona: «agrega la opción en Tráiler de speed ramp»; eligio «en los videos» y «pocas, en momentos clave»)
# Interruptor «Speed ramp» de la pagina Tráilers (estado «speed_ramp», de fabrica apagado). TRAILER_SPEED_RAMP=0/1 lo
# fuerza (pruebas). Ver marcar_rampas.
SPEED_RAMP = False
try:
    import motor as _motor_rampa
    SPEED_RAMP = bool(_motor_rampa.leer_estado().get("speed_ramp", False))
except Exception:
    pass
if os.environ.get("TRAILER_SPEED_RAMP") in ("0", "1"):
    SPEED_RAMP = os.environ["TRAILER_SPEED_RAMP"] == "1"
RAMPAS_POR_VERSION = {"1min": 2, "3min": 3, "15min": 6, "30min": 10}
RAMPA_ZONAS = ("APERTURA", "FIESTA")
RAMPA_ETIQUETAS = {"entrada", "baile", "primer_baile", "brindis", "pastel", "risas", "beso", "cortejo"}
RAMPA_MIN_S, RAMPA_MAX_S = 2.2, 9.0   # largo en la linea (si el plano es corto, se junta con el siguiente; en el de
#                                       30 min los planos duran 4-8 s: con 5 de tope salia 1 rampa de 10)
RAMPA_RAPIDO = 2.5                    # el tramo rapido, al 250 % (con mezcla de cuadros: deja estela)
RAMPA_RAPIDO_S = (0.2, 0.42)          # cuanto dura el tramo rapido (s)
RAMPA_LENTO_DESDE = (0.40, 0.70)      # donde puede empezar la camara lenta (parte del plano), en un golpe si lo hay
# (1.9.0) el zoom «Continuo»: la persona lo eligio de 5 propuestas; el primero (empezaba a 1,45 y se abria de golpe al
# final, con obturador de 360° y bordes que se oscurecian) «debe ser mas fluido»
ZOOM_INTRO_VEL = 0.045            # cuanto se aleja por cuadro, parejo: cada foto empieza a 1 + 0,045 x sus cuadros
ZOOM_INTRO_OBTURADOR = 180.0      # desenfoque de movimiento como el de una camara (con 360 se embarraba)
ZOOM_INTRO_BORDES = 0.25          # viñeta fija: cuanto mas oscuros quedan los bordes (0 = nada)
ZONAS = ["MAQUILLAJE", "IGLESIA", "FIESTA"]


def _orden_zona(z):
    """(17-dic, VISTO en la boda 13-dic: «VIDEO FINAL HORIZONTAL 15 MIN: no se pudo elegir la voz (list.index(x): x not
    in list)» y el de 15 min salió SIN ninguna voz) desde el 2-dic la frase de apertura de 15/30 va en «APERTURA», que no
    está en ZONAS: al ordenar las voces, el resumen va primero y lo desconocido al final, sin romper."""
    return -1 if z == "APERTURA" else (ZONAS.index(z) if z in ZONAS else len(ZONAS))


# (18-nov) cuanto del resumen del principio va a cada momento (el dia en orden: preparativos, ceremonia y fiesta)
RESUMEN_PESO = {"MAQUILLAJE": 0.25, "IGLESIA": 0.30, "FIESTA": 0.45}
COLORES = {"MAQUILLAJE": "Purple", "IGLESIA": "Green", "FIESTA": "Pink", "DESCARTADOS": "Brown"}
PISTA_VIDEOS, PISTA_FOTOS, PISTA_TEXTOS, PISTA_WHOOSH = "VIDEOS", "FOTOS INTRO", "TEXTOS", "SFX WHOOSH"
MARGEN = 1.0                  # s que se evitan al inicio y fin de cada video (arranque de camara, handles)
SEPARACION = 0.5              # s minimos entre dos planos del mismo video
PASO_CALIDAD = 0.5            # s por muestra de calidad (igual que analizar_material)
BRILLO_MIN_INTRO = 0.18
UMBRAL_LENTO = 0.55           # emocion media (0-1) para que un plano vaya en camara lenta
UMBRAL_LENTO_MIN = 0.30       # si no hay bastantes con UMBRAL_LENTO, se baja hasta aqui (los mas emotivos primero)
NITZ_RAZON = 2.6              # (8-dic, mejora 31) zona más nítida / cuadro entero en una toma normal (MEDIDO 1,65-2,6:
#                               se usa el tope, así solo sube lo que de verdad tiene una zona mucho más nítida)
LENTO_NATURAL_BONO = 0.15     # (8-dic, mejora 35) al ORDENAR los candidatos a lento: lo grabado a 48 c/s o mas, antes
# (8-dic, mejora 37) un PRIMER PLANO: la cara mas grande de la toma mide esto del alto de la imagen o mas (caras.py,
# la mediana de sus cuadros). Dos seguidos se ven como un salto de cara a cara: Planificador.alternar_cerrados
CERRADO_ALTO = 0.28
UMBRAL_TEMBLOR = 0.35         # temblor medio (px en 192 de ancho) para pasar el estabilizador de Resolve (1.5.7: antes
#                               0,6; la persona: «mejora la estabilidad»: se estabiliza mucho mas y se prefieren tomas firmes)
TEMBLOR_ESTABILIZAR_MAX = 2.5  # (16-nov) y solo si tiembla poco: con mas, el estabilizador de Resolve recorta y deforma
#                               la toma («no apuntan a nada, tal vez el error es al estabilizarlo»); las que tiemblan mas
#                               de TEMBLOR_MAX ya no entran y entre medio pierden mucho puntaje (PESO_TEMBLOR)
PESO_TEMBLOR = 0.7            # (1.9.28: 0,6 -> 0,7, «tomas que tambalean») cuanto baja el puntaje de un medio segundo que tiembla (las tomas firmes ganan)
LENTOS = {"1min": 3, "3min": 6, "15min": 24, "30min": 40}    # planos en camara lenta por version (1.8.7: 12/18 -> 24/40 en
#                               los largos; la persona: «aplica técnicas de cámara lenta»)
# (1.8.7) LENTO NATURAL en los videos largos: las tomas grabadas a 48 c/s o mas se ven al 40 % sin inventar cuadros (como
# en las peliculas de boda: el B-roll va lento). Esta parte de los planos firmes de cada capitulo, los de mas emocion y
# donde sale la persona festejada primero. No en el resumen del principio (va al ritmo), ni en quien habla con su voz.
LENTO_NATURAL = {"15min": 0.30, "30min": 0.35}
LENTO_MIN_S = 1.5             # s en pantalla que debe durar un plano para ir en camara lenta (si no, no se aprecia)
LENTO_MAX_S = 8.0             # (mejora 2007) ...y como mucho esto: MEDIDO en el de 30 min de datos_real, 21 de 25 lentos
#                               duraban 8-15 s en pantalla (4,5 min de cámara lenta, casi todo Speed Warp): un editor deja
#                               el lento en 3-8 s; lo más largo va a su velocidad (la toma ya está reservada entera)
HABLA_LENTO_MAX = 0.45        # (mejora 1667) lo que oye hablar el oído (0-1, como EN_VIVO_HABLA) desde lo que no va lento
LENTO_PARTE_ZONA = 0.45       # como mucho esta parte de las camaras lentas en un mismo momento (repartidas)
LENTO_TEMBLOR_MAX = 1.5       # temblor medio maximo para ir lento si la toma es de 48 fps o mas (lento natural)
LENTO_TEMBLOR_WARP = 0.8      # (16-nov) y si es de 24-30 fps (Speed Warp inventa cuadros: con movimiento, deforma)
LENTO_BARRIDO_WARP = 2.0      # px por cuadro de barrido medio maximo para Speed Warp
# (1.9.3, MEDIDO en DaVinci con el 15 min de la boda de JUTIAPA, GoPro 5,3K HEVC: 2.000 cuadros todos en camara lenta
# = 103 s con Speed Warp «Better» y 42-55 s con «Faster»; el mismo tramo sin lentos ~22 s. Cuadro a cuadro, con zoom,
# no se ve diferencia: las lentas van solo en tomas firmes) «Faster»; TRAILER_SPEED_WARP=better vuelve al de antes
SPEED_WARP_MEJOR = os.environ.get("TRAILER_SPEED_WARP", "").lower() == "better"
# El FINAL: desde un poco antes del marcador CIERRE hasta el ultimo cuadro va UNA sola imagen con la tarjeta final
# encima: la mejor foto del evento con zoom lento (Planificador.foto_final) o, si no hay foto que valga, el mejor
# plano de video en camara lenta (Planificador.heroe). Antes caia el plano que tocara (espaldas bailando).
FINAL_ANTES_S = 1.5           # s antes del marcador CIERRE en que entra el plano final
FINAL_VEL = 0.5               # velocidad del plano final (Speed Warp de Resolve inventa los cuadros que faltan)
FINAL_NOVIOS_S = 5.0          # (1.8.7) en los largos, los novios en camara lenta antes de la foto final (sin aerea)
FINAL_NOVIOS_MAX = 8.0        # y como mucho esto (si el ultimo plano era largo, conserva su parte)
# (20-dic, mejora 2384) lo que hace BONITO un cierre, por lo que la IA grande vio en esos cuadros (vision_ia.MOMENTOS_CLAVE)
# o dijo de la toma entera (vision_ia.DETALLE_CLAVES, de cualquier tipo de evento): 0-1; lo que no está, 0
FINAL_BONITO = {"beso": 1.0, "primer_baile": 1.0, "vals": 1.0, "bengalas": 0.9, "baile_sorpresa": 0.9, "baile": 0.8,
                "abrazo": 0.8, "lagrimas": 0.8, "coronacion": 0.8, "ultima_muneca": 0.7, "birrete": 0.7, "risas": 0.6,
                "diploma": 0.6, "agua": 0.6, "brindis": 0.5, "ramo": 0.5, "velas": 0.5, "pinata": 0.5, "bendicion": 0.5,
                "anillos": 0.5, "sonrisa": 0.4, "pastel": 0.4, "entrada": 0.4, "zapatilla": 0.4, "votos": 0.3,
                "salida": 0.3}
FINAL_BONITO_PESO = 0.6        # un beso o el primer baile en el tramo vale × 1,6
HEROE_SIN_CARAS = 0.25        # (6-dic) lo que vale para el plano final un tramo donde la IA de las tomas no vio ni una cara
POSADO_EMO = 0.5              # (7-dic, boda 27-nov) la emoción de una toma de gente POSANDO (sonríen a la cámara: no es
                              # un momento) y lo que vale para el plano final
FINAL_RECIENTE_S = 60.0       # (6-dic) el plano final con caras puede repetir lo visto, pero no lo de este ultimo minuto
FUNDIR_VEL_MIN = 0.7          # (6-dic) dos planos de la misma toma que no caben seguidos: hasta este lento antes que repetir
# Las PERSONAS que reconoce DaVinci (escenas_ia.reconocer -> it["caras"], it["prota"]): cuanto pesa en el puntaje de
# un video que salga la persona festejada, que salga alguien de frente o que no salga nadie (el piso, espaldas,
# detalles sueltos). El dron no cuenta: ahi nunca hay caras.
PESO_PROTA, PESO_SIN_CARAS = 1.25, 0.72
# (1.5.7) lo que VE la IA local en cada toma (analizar_material -> vision_ia, it["ia"]): los momentos clave suben, los
# novios / la festejada un poco, y lo que no sirve (si no quedo ya fuera) casi no entra
CLAVE_IA = {"beso", "anillos", "votos", "primer_baile", "pastel", "brindis", "entrada", "lagrimas", "risas"}
# (1.5.9) el oido (analisis/oido.py, earshot): sonido -> (desde que probabilidad cuenta, emocion maxima). Boda 7-nov: el
# aplauso real da 0,68; los vitores de la pista 0,2-0,4
OIDO_EMOCION = {"aplausos": (0.3, 0.9), "vitores": (0.25, 0.85), "risas": (0.2, 0.85), "llanto": (0.2, 0.85),
                "campanas": (0.3, 0.6)}
OIDO_PESO_VOLUMEN = 0.5       # con el oido, el volumen solo vale la mitad
# (1.5.7) multicamara: un plano emotivo con otra camara que grabo lo mismo se parte en dos angulos
MULTICAM_MAX, MULTICAM_MIN_S, MULTICAM_EMOCION = 3, 2.4, 0.6
CERCANO_BONO = 0.06            # (5-dic) puntaje extra de una toma con la gente cercana (puntaje va de 0 a 1,2)
PESO_CLAVE_IA, PESO_PROTA_IA, PESO_GENTE_IA, PESO_INUTIL_IA = 1.35, 1.12, 1.05, 0.3
INTRO_REVELADO = (0.08, 0.10)  # (2020, la 756) saturación y luz: más lejos de la mediana de la intro, «otro revelado»
ACCIDENTAL_SIN_CARAS = 0.35   # un video sin ninguna cara es accidental si sirve menos de esta parte (con caras: 0,15)
TRAMO_BUENO_S = 4.0           # (14-dic) ...y si no tiene ni este tramo bueno seguido (como analizar_material)
GEL_MALO = 0.25               # (mejora 2009) «gel» medido por el estabilizador (estabilizar.GEL_AVISO) desde el que la
#                               gelatina del obturador se nota: ya estabilizado es lo único que se mueve
GEL_TEMBLOR_4K = 1.55         # (mejora 2009) sin medir, en una toma de 4K: temblor del análisis (px/cuadro, imagen de 384)
#                               desde el que se espera esa gelatina. FX30: gel ~ 0,08 + 0,22 x «antes» del estabilizador (0,77
#                               de «antes» = gel 0,25), y MEDIDO en 265 planos 4K de datos_real: «antes» ~ 0,5 x el temblor del
#                               análisis (con 0,77 de análisis salía el 66 % de los planos; con 1,55, el 20 %; con «antes», 11 %)
GEL_ANTES = (0.08, 0.22)      # (mejora 2009) gel ~ a + b x «antes» en 4K, para lo medido antes de que se guardara «gel»
GEL_ANCHO_4K = 3000           # px del lado mayor desde el que una toma es de 4K (como estabilizar.ANCHO_4K)
GEL_FACTOR = 0.85             # lo que vale un medio segundo gelatinoso: se prefiere otro tramo si lo hay (no se prohíbe;
#                               MEDIDO en datos_real: con 0,55 o 0,75 y las demás de la tanda, el de 30 min bajaba a 91)
DETALLE_BUENO_PARTE = 0.8     # (mejora 2006) ...salvo que el detalle de la IA local la dé por «buena» con esta parte de
#                               sus cuadros «bien» (anillos en su caja, zapatos: detalles con el fondo desenfocado)
UMBRAL_PLANO = 0.20           # puntaje minimo de un tramo para entrar; por debajo se rellena (dron, fotos) o se
#                               repite uno bueno, antes que meter una toma floja
VOCES = {"1min": 1, "3min": 2, "15min": 10, "30min": 22}     # pasajes de voz original (pastor, brindis, discursos)
#                                                               (1.8.7: 6/14 -> 10/22, «la voz más presente, no poquito»)
# Voz original por version. En el video largo (30 min) va SIEMPRE; en el de 15 viene activada y en los cortos no
# (la persona lo cambia en Ajustes > Voz original: llega aqui como VOZ = {"1min": True, ...}).
VOZ_DEFECTO = {"1min": False, "3min": False, "15min": True, "30min": True}
VOZ_SIEMPRE = ()             # (18-nov, la persona: «que pueda desactivar el sonido de 30 min») ya ninguna es obligada
VOZ_LARGO = {"1min": (3.0, 7.0), "3min": (4.0, 9.0), "15min": (8.0, 22.0), "30min": (10.0, 30.0)}  # s de cada pasaje
# (21-dic, mejora 2385; la persona: «quiero que el video, la plantilla de 3 minutos, también tenga sonido», y eligió
# «voces clave» en Horizontal 1 y 2) las HORIZONTALES AUTOMÁTICAS de ~3 min (TRAILER PLANTILLA 4 y 5, armar_ref) llevan
# hasta 2 frases de voz original sobre su música, con las reglas de siempre (elegir_voces). Van con este nombre de
# versión; los videos de 1 y 3 min del PROGRAMA siguen sin voz (regla del 2-dic)
PLANTILLA_VOZ = "plantilla3"
VOCES[PLANTILLA_VOZ] = 2
VOZ_LARGO[PLANTILLA_VOZ] = (4.0, 9.0)
VOZ_DEFECTO[PLANTILLA_VOZ] = True
#             (1.8.7: 15 min 6-16 -> 8-22 s; 30 min 8-24 -> 10-30 s: que se entienda la idea completa)
# ---- Tomas malas: medidas ABSOLUTAS del analizador ("vista" de cada medio segundo). No se comparan con el propio
# video: un video entero grabado por accidente (camara colgando, apuntando al piso) ya no puntua como uno bueno.
FOCO_MIN = 0.20               # enfoque respecto al tipico de ESA camara: por debajo esta desenfocada o movida
# (16-nov) y respecto a la MEJOR camara del evento: el celular de noche (barridos, gente como manchas) tenia un enfoque
# tipico de 13,7 contra 35,7 de la camara principal, asi que contra «lo suyo» siempre parecia normal y entraba
# (18-nov, la persona: «agrega reglas estrictas: no tomas al piso, a paredes, borrosas, quemadas, muy movidas o sin
# sentido»; visto en la hoja de contacto del de 3 min: un barrido borroso del dron sobre el cesped, DOS veces; el
# maquillaje en vertical con los lados estirados; 25 s seguidos del mismo encuadre de la mesa) Umbrales mas duros
# (antes 0,55 / 0,25 / 6,0 / 3,0), regla propia para el dron (FOCO_DRON, BARRIDO_DRON: antes no se le pedia enfoque) y
# el «estorbo» fuera en TODAS las versiones, sin volver a admitirlo cuando falta material.
FOCO_ABS_MIN = 0.62           # por debajo de esta parte del enfoque tipico de la mejor camara: borrosa, fuera
CAMARA_PROPIA_PARTE = 0.25    # (23-nov) una camara con esta parte de lo medido del evento y caras en la mitad de sus
CAMARA_PROPIA_CARAS = 0.5     # tomas se mide contra su propio enfoque tipico, no contra la mejor (_enfoque_evento)
FOCO_ABS_VERTICAL = 0.75     # lo vertical dentro del horizontal se ve chico y con los lados rellenos: mas exigente
FOCO_ABS_BIEN = 0.9           # desde aqui no resta puntaje
# (8-dic tarde, la persona: «para que de verdad analice los videos y no saque tomas malas»; VISTO en la boda 27-nov,
# verticales del iPhone, enfoque típico 20: el maquillaje de la novia con luz suave de ventana —004, enfoque 11— y la
# SALIDA de los novios con luces de bengala —034, 035 y 036, enfoque 4-6 por la bruma de las luces— quedaban fuera
# ENTERAS por «desenfocadas» —y la IA ni miraba sus cuadros—; con 14 tomas buenas para 31 cortes los planos se
# alargaban a 4,7-6,6 s y pisaban los inicios y finales movidos de otras tomas) la nitidez mide DETALLE, no enfoque: de
# noche o con luz suave baja sin que la toma esté desenfocada. Una toma que la IA vio BONITA (belleza >= 8), con los
# novios / la festejada (cara reconocida >= 0,95 con caras, o un momento clave claro) no queda fuera por enfoque
# mientras tenga algo de detalle (RESCATE_FOCO del enfoque típico); movida, al piso, oscura o reventada sigue fuera
RESCATE_BELLEZA, RESCATE_FESTEJADA, RESCATE_CLAVE = 8, 0.95, 0.85
RESCATE_FOCO = 0.15           # parte del enfoque típico de la mejor cámara: por debajo ni la IA la salva
RESCATE_QUIEN = ("novios", "novia", "novio", "festejada")   # (8-dic noche) la IA GRANDE (Gemma 4 12B) vio la toma
RESCATE_CUADROS = 0.8         # de principio a fin: con los protagonistas y esta parte de los cuadros «bien», se rescata
DETALLE_CUADRO_S = 1.0        # alrededor de un cuadro que la 12B vio malo a media toma, fuera ± esto
DETALLE_MOTIVO = {"borrosa": "desenfocada", "barrida": "movida", "oscura": "oscura", "tapada": "al piso o sin gente",
                  "piso": "al piso o sin gente", "techo": "al piso o sin gente", "espaldas": "al piso o sin gente",
                  "sin_sujeto": "al piso o sin gente"}
RESCATE_FACTOR = 0.75         # lo que vale el enfoque de un medio segundo rescatado (no compite con una toma nítida)
QUEMADO_MAX = 0.20            # parte de la imagen con las luces reventadas desde la que la toma no se usa
QUEMADO_SUAVE = 0.02          # desde aqui ya resta puntaje: se prefiere otra toma del mismo momento
BARRIDO_MAX = 4.5             # px por cuadro (192 de ancho, 10 c/s): la camara barre y no se ve nada (antes 8, luego 6)
TEMBLOR_MAX = 2.6             # (1.9.28: probado 1,8 -> el de 30 min de la boda 14-nov paso de 27 a 125 planos repetidos; con el estabilizador ya llegando al render, 2,6) temblor que ni el estabilizador arregla (antes 5: la camara principal tiene 1,6 tipico y
#                               3 en una de cada cuatro tomas; con 5 entraba lo que el estabilizador deformaba)
FOCO_DRON = 0.65              # el dron, contra SU enfoque tipico: por debajo va borroso (movido al girar o acelerar)
BARRIDO_DRON = 3.2            # y barre mas despacio que una camara en mano: desde aqui es una pasada borrosa
# (17-dic, auditoría) PESO_VERTICAL estaba aquí también (0,35) y más abajo (0,5): valía el de abajo. Solo queda ese
OSCURA_MAX = 0.07             # luz media con la que ya no se ve nada
TORCIDA = (25, 0.20, 0.16)    # giro minimo, pico minimo y eje maximo: camara ladeada o apuntando al piso
# (6-dic, VISTO en la boda 14-nov: el primer baile —la pareja de cerca, cámara en mano girando con ellos, nítido a tamaño
# real— quedaba FUERA entero por «movida»: lo que se mueve es la pareja, que llena el cuadro) en una toma que la IA ve
# como baile, el barrido y el temblor aguantan más; el enfoque se exige igual
BAILE_IA = frozenset(("baile", "primer_baile"))
BARRIDO_BAILE, TEMBLOR_BAILE = 6.5, 4.8
# (16-dic, mejora 2310; la persona: «no quiero ninguna toma movida»; VISTO por el ayudante en la boda 14-nov: el vals 085
# entraba con barridos de 5-9 y temblor de 4-6 —y era el plano final del 1 y del 3 min, en cámara lenta—) el baile
# aguanta menos (sin volver a lo de cualquier toma: la pareja que llena el cuadro mueve la imagen); y en cámara lenta
# (también el plano final) ningún medio segundo pasa de LENTO_*_PICO: la media dejaba pasar un golpe fuerte entre
# medios segundos firmes, y en lento se ve el doble
BARRIDO_BAILE_2310, TEMBLOR_BAILE_2310 = 5.5, 4.2
LENTO_TEMBLOR_PICO, LENTO_BARRIDO_PICO = 2.0, 3.0
HEROE_FIRME_PARTE = 0.5        # (mejora 2310) el plano final firme gana si vale al menos esto del mejor
BAILE_SUELTO_2310 = 1.3        # el medio segundo movido suelto del baile se perdona hasta esto × el límite (antes 2)
# (16-dic, mejora 2313; la persona: «sí, hazlo» —que la IA revise cada medio segundo lo que puede ir en lento—; VISTO: el
# final del 1 y 3 min de la boda 14-nov, en lento, con el celular de un invitado cruzando delante) lo que la 12B vio en
# ia["limpio"] (analisis/revision_lenta.py): un tramo con algo borroso delante, de espaldas o borroso no va en cámara lenta
# ni de plano final (sucio_en); el plano final que solo queda así vale HEROE_SUCIO. A velocidad normal no quita nada
# (MEDIDO: en la primera pregunta la mitad de los «estorbos» eran manos de la maquillista, burbujas u orquídeas; con la
# pregunta afinada quedó 1 de 6 de esos y 6 de 8 de los buenos: lo que se equivoca solo cuesta un lento, no material)
HEROE_SUCIO = 0.3
SUCIO_PASO_S = 0.5             # sin tramo guardado, lo sucio llega hasta el cuadro revisado de al lado
# (mejora 2313, MEDIDO en la boda 14-nov: la fiesta solo tenía dos tomas para cerrar; la 085 tiembla y la 086, la buena,
# lleva el celular a los 8,25 s y alguien de espaldas a los 5,75) si el final solo cabe con algo sucio, va la parte
# limpia MÁS LENTA con Speed Warp (una toma de 24 c/s al 50 % ya va con 12 cuadros reales por segundo; aquí, firme como
# pide Speed Warp —LENTO_*_WARP—, hasta 10: el 3 min de esa boda, 1,375 s limpios para 7,5 s de final, son 11)
FINAL_REAL_MIN = 10.0
# (6-dic) una cámara con pocas tomas (la segunda cámara del baile) también se mide contra su enfoque si tiene al menos
# CAMARA_CHICA_MUESTRAS medios segundos y caras en CAMARA_CHICA_CARAS de sus tomas (VISTO: 4 tomas de una cámara a 1080p,
# nítidas, «desenfocadas» frente a la principal)
CAMARA_CHICA_MUESTRAS, CAMARA_CHICA_CARAS = 60, 0.75
# (6-dic, VISTO en la hoja de 1 min de esa boda: 9 de 14 planos de la ceremonia eran letreros, sillas vacías y mesas
# —tomas largas y quietas, que pesan por sus segundos— y solo 4 la ceremonia) la decoración sin gente llena como mucho
# TOPE_DECO de los planos de la ceremonia o la fiesta si las tomas con gente alcanzan para el resto, y pesa PESO_DECO
TOPE_DECO = 0.25
TOPE_OBJETOS_PREPARA = 0.34    # (con la mejora 1558) los objetos de los preparativos: un tercio de los planos
PESO_DECO = 0.4
# (7-dic, VISTO en la boda 27-nov: 59 de los 180 s del tráiler de 3 min eran la familia posando ante el letrero de
# bienvenida —43 tomas largas, quietas y con caras sonrientes—) lo POSADO (analizar_material.es_posado), igual que la
# decoración: llena como mucho TOPE_POSADO de los planos de la ceremonia o la fiesta y pesa PESO_POSADO
TOPE_POSADO = 0.1
PESO_POSADO = 0.4
DECO_FINAL_MIN = 2            # planos de decoración que la toma final de 1 y 3 min no saca de la fiesta
MOMENTOS_GENTE = ("IGLESIA", "FIESTA")
INTRO_PARECIDA = 0.92          # (mejora 223) dos fotos de la intro con CLIP a esto o más se ven casi iguales
PROTA_CAPITULO_MIN, PROTA_CAPITULO_MAX = 0.30, 2.0     # (mejora 294) parte del peso del capítulo para la festejada
LENTOS_SEGUIDOS_MAX = 3        # (mejora 351) cámaras lentas seguidas como mucho en un capítulo
# (14-dic, mejora 290 de las 200) lo que la persona deja en una carpeta «FAVORITAS» dentro del material: entra antes
# (bono en el puntaje de cada tramo y primero en la intro de fotos)
CARPETAS_FAVORITAS = frozenset(("favoritas", "favoritos", "favorita", "favorito", "mejores"))
FAVORITA_BONO = 0.5
_FAVORITA = {}


def _favorita(it):
    r = (it or {}).get("ruta")
    if not r:
        return False
    if r not in _FAVORITA:
        partes = os.path.normpath(os.path.dirname(r)).replace("\\", "/").lower().split("/")
        _FAVORITA[r] = ((bool(CARPETAS_FAVORITAS & {p.strip() for p in partes}) and _mejora(290))
                        or (_estrellas(it) or 0) >= ESTRELLAS_FAVORITA)
    return _FAVORITA[r]


# (14-dic, mejora 230 de las 200) las estrellas que puso la PERSONA (Lightroom, Bridge o el Explorador: XMP Rating, en
# la foto o en su .xmp de al lado) mandan sobre la nota de la IA: 4-5 = favorita; -1 (rechazada en Bridge) = fuera.
# Las que escribe el propio programa no cuentan: metadatos.py las pone en el mismo xmp:Rating de la cámara y anota
# cuáles fueron en su bloque («trailer:v="1"», trailer:estrellas="N"); si coinciden, son nuestras.
ESTRELLAS_FAVORITA = 4
ESTRELLAS_RE = re.compile(rb"xmp:Rating\s*(?:=\s*[\"']|>)\s*(-?\d)")
NUESTRO_XMP_RE = re.compile(rb"<rdf:Description[^>]*trailer:v=\"1\"[^>]*>.*?</rdf:Description>", re.S)
NUESTRAS_RE = re.compile(rb"trailer:estrellas=\"(-?\d)\"")
_ESTRELLAS = {}


def _estrellas(it):
    r = (it or {}).get("ruta")
    if not r or not _mejora(230):
        return None
    if not r.lower().endswith((".jpg", ".jpeg")):
        # (16-dic, mejora 1943 de las 1000) un VIDEO: solo su .xmp de al lado (Bridge, Lightroom), con la misma regla
        # (las estrellas que anotó el programa en su bloque no cuentan); el archivo de video no se lee
        if not _mejora(1943) or (it or {}).get("tipo") == "foto":
            return None
        if r not in _ESTRELLAS:
            m = None
            try:
                with open(os.path.splitext(r)[0] + ".xmp", "rb") as fh:
                    b = fh.read(196608)
                blq = NUESTRO_XMP_RE.search(b)
                mias = NUESTRAS_RE.search(blq.group(0)) if blq else None
                m = ESTRELLAS_RE.search(NUESTRO_XMP_RE.sub(b"", b))
                if m is not None and (m.group(1) == b"0" or (mias and mias.group(1) == m.group(1))):
                    m = None
            except OSError:
                pass
            _ESTRELLAS[r] = int(m.group(1)) if m else None
        return _ESTRELLAS[r]
    if r not in _ESTRELLAS:
        m = None
        try:
            with open(r, "rb") as fh:
                b = fh.read(196608)
            blq = NUESTRO_XMP_RE.search(b)
            mias = NUESTRAS_RE.search(blq.group(0)) if blq else None
            m = ESTRELLAS_RE.search(NUESTRO_XMP_RE.sub(b"", b))
            if m is not None and (m.group(1) == b"0" or (mias and mias.group(1) == m.group(1))):
                m = None                                  # sin estrellas, o las puso el programa
            lado = os.path.splitext(r)[0] + ".xmp"
            if m is None and os.path.exists(lado):
                with open(lado, "rb") as fh:
                    m = ESTRELLAS_RE.search(fh.read(196608))
        except OSError:
            pass
        _ESTRELLAS[r] = int(m.group(1)) if m else None
    return _ESTRELLAS[r]
# (14-dic, mejora 344 de las 200) en 1 y 3 min una toma que ya salio en el resumen pesa esto en su capitulo
PESO_EN_APERTURA = 0.35
# (14-dic, mejora 305 de las 200: VISTO en la boda 14-nov, la fiesta casi sin video de gente se llenaba de LOVE,
# letreros y mesas) la decoracion sin gente de la ceremonia o la fiesta cuenta esto en la capacidad del capitulo:
# con poco de la gente, el capitulo se acorta y su tiempo pasa a los otros (repartir_zonas)
CAP_DECO = 0.35
ENFOQUE_CAIDA = 0.40           # el enfoque cae a esta parte del de 2 s alrededor: desenfoque momentaneo o tiron
# (16-dic, mejora 2312; VISTO por el ayudante en la boda 14-nov: la 024 a los 26 s, un destello de sol que lava la imagen:
# nitidez 25 contra 36-42 al lado —0,6, no 0,4— con el contraste de 0,22 a 0,16) la caída del enfoque cuenta desde
# DESTELLO_CAIDA si a la vez el contraste baja de DESTELLO_CON × el de alrededor o la luz sube más de DESTELLO_LUZ
DESTELLO_CAIDA, DESTELLO_CON, DESTELLO_LUZ = 0.65, 0.8, 0.04
VEREDICTO_MIN_S = 2.0         # (3-dic) con menos tiempo bueno que esto la toma queda «fuera» en la pantalla de trabajo
BORDE_MALO = 0.5              # s que se evitan a cada lado de un tramo malo (la camara aun se esta acomodando)
# (5-dic, la persona: «mejora el descarte de tomas o pedazos de tomas… una animación del por qué se descartó el pedazo»)
# el motivo de CADA medio segundo malo viaja a la pantalla de trabajo con una letra (Planificador.mapa_toma)
MOTIVO_LETRA = {"al piso o sin gente": "P", "ladeada": "L", "oscura": "O", "luces reventadas": "Q", "movida": "M",
                "grabada sin querer": "S", "desenfocada": "D", "acomodando la cámara": "A",
                "arranque malo": "A", "final malo": "A", "mala de principio a fin": "I"}
# (8-dic tarde, la persona: «me muevo, enfoco al piso o hago paneos malos… igual al final de los videos») el arranque o
# el final que la IA vio que no sirve (ia["detalle"], vision_ia.detalle): fuera estos segundos de esa punta, como mucho
# DETALLE_PUNTA_PARTE de la toma (una toma de 3 s no se queda en nada)
DETALLE_INICIO_S, DETALLE_FINAL_S, DETALLE_PUNTA_PARTE = 1.0, 1.5, 0.25
MAPA_CELDAS = 120             # tope de tramos del mapa de una toma (las largas se resumen)
FOTO_BLANDA = 0.25            # una foto con menos de esta parte de la nitidez mediana del evento: desenfocada o movida
FOTO_QUEMADA = 0.20           # parte de la foto con las luces reventadas desde la que queda fuera
FOTOS_BUENAS_MIN = 24         # si al quitar las malas quedaran menos fotos que estas, se usan todas
FOTOS_FUERA_LINEAS = 24       # fotos descartadas que se cuentan una por una a la pantalla de trabajo
# (30-nov) el arranque y la parada de cada toma (Planificador.vista): fuera hasta que la camara esta firme
ARRANQUE_PAN, ARRANQUE_TEMBLOR = 1.6, 1.3    # firme: barrido y temblor de cada medio segundo hasta esto
ARRANQUE_FIRME_S = 1.5        # s seguidos firmes desde los que la toma «ya graba bien»
# (2-dic, la persona: «aprende de Plotline, aplica todo») LO QUE LA CAMARA HIZO SIN QUERER, a media toma (el arranque y la
# parada ya se quitan): Plotline deja fuera el tiron de una camara movida, el enfoque que busca y la luz que se acomoda,
# y juzga el temblor contra lo firme que es ESA toma (lo hecho a mano no pierde por serlo; luces de fiesta y flashes se
# quedan). MEDIDO en la boda 14-nov (87 tomas, 4981 medios segundos): 96 tirones (la camara reacomodandose, vistos en
# sus cuadros), 1 luz que se acomoda, 1 enfoque que busca. `_sin_querer`
SACUDIDA_X, SACUDIDA_MIN = 3.0, 1.3     # tiron: temblor de ese medio segundo > 3x el de la toma (y > 1,3)
# (16-dic, mejora 2311; VISTO por el ayudante en la boda 14-nov: la 075, plano fijo de los novios, barre 2,7 a los 7 s y se
# mete en las hojas; la 087, la mesa del pastel, barre 3,2 a los 60,5 s con borrón; ninguno pasaba: el temblor 1,3 no es
# MAYOR que 1,3 y en la 087 «desordenada» 3 × su mediana es 2,7) un tirón también es un BARRIDO corto (≤ TIRON_LARGO
# medios segundos sobre TIRON_MUEVE, alguno sobre TIRON_PAN) con la cámara quieta antes y después (mediana de 2 s <
# TIRON_QUIETO); un movimiento que sigue ya es un paneo (lo mira la mejora 2309)
TIRON_PAN, TIRON_MUEVE, TIRON_QUIETO, TIRON_LARGO = 2.0, 1.2, 0.8, 3
LUZ_ACOMODA = 0.15            # luz: cambia esto en 1,5 s en un solo sentido, con la camara quieta, y luego se queda
LUZ_QUIETA = 0.03
FOCO_BUSCA = 0.7              # enfoque: dos caidas a menos de esto del maximo en 2,5 s, con la camara quieta
ARRANQUE_MAX_S, PARADA_MAX_S = 6.0, 3.0      # como mucho se quita esto al principio y al final (una toma movida
#                                              entera no se pierde por esta regla)
VIDEO_ACCIDENTAL = 0.15       # si sirve menos de esta parte del video, el video entero fue un accidente
PARECIDAS = 10                # bits de diferencia (de 64) con los que dos imagenes son el mismo encuadre
TOPE_MISMO_ENCUADRE = 0.15    # parte de los planos de una zona que puede venir del mismo video o encuadre (antes 0,22)
TOPE_DRON = 0.15              # parte de los planos de una zona que puede ser de dron
# (1.8.7, la persona: «hay tomas aéreas que no apuntan a nada... debería agarrar tomas en paneo o cosas importantes, no
# cuando está despegando, y centra al objeto que se está grabando») del dron fuera el despegue y el aterrizaje, se
# prefieren los tramos con un paneo parejo (ni quieto ni brusco) y el plano se centra en lo importante (encuadre.py)
DRON_DESPEGUE_S, DRON_ATERRIZA_S = 10.0, 3.0
DRON_PANEO = (0.35, 2.6)      # px por cuadro de un paneo parejo (192 de ancho): sube el puntaje; quieto, baja
# (16-dic, mejora 2309; la persona: «no quiero que esté quieta en un paneo de un dron, quede quieto y luego ya en el
# segundo tal haga un paneo»; VISTO por el ayudante en la boda 14-nov: 7 de 21 planos malos eran una cámara que ARRANCA o
# PARA dentro del plano —el dron de 2,7 a 0,01 en H1, la 042 de 0,2 a 2,9 en 3 min, la 082 de 0,04 a 2,8—, también el
# dron, que antes estaba exento) un tramo con algún medio segundo quieto (barrido < ARRANCA_QUIETO) y otro moviéndose
# (> ARRANCA_MUEVE) vale ARRANCA_PESO de su puntaje: gana el tramo todo quieto o todo en movimiento
ARRANCA_QUIETO, ARRANCA_MUEVE = 0.5, 1.8
ARRANCA_PESO = 0.6
ARRANCA_LARGO_MAX = 6.0      # en el puntaje, solo planos hasta esto (en uno largo de la película seguir la acción es normal:
#                               MEDIDO: con todos, la película de la boda 14-nov quedaba con 087 dos veces seguida)
# (1.8.7, «la persona que habla, un par de tomas que la enfoque») quien habla se ve DOS veces: al empezar (algo
# acercado, se ve donde esta) y hacia el final de la voz (mas cerca); las aereas se centran en lo importante
ZOOM_HABLA = (1.12, 1.38)     # primera vez (contexto) / segunda (cerca)
ZOOM_HABLA_MAX = 2.0          # (1.8.7) hasta aqui se acerca a quien habla si la toma lo da nitido (4K -> 1080: 2x)
ZOOM_HABLA_HD = 1.15          # (2-dic) y una toma Full HD (o menos), solo hasta aqui: a 1,38x se veia blanda
CARA_HABLA = (0.11, 0.20)     # alto de su cara (del cuadro): plano medio la 1.a vez, medio corto la 2.a
CARA_HABLA_SEGURA = 0.07      # (1.8.7) con la cara mas chica (de lejos) es menos seguro quien es: hasta 1,5x
ZOOM_AEREO = 1.16
HABLA_OTRA_VEZ_S = 2.5        # s minimos entre una vez y la otra (y de la segunda en pantalla)
HABLA_MAX_TOMA = 2           # (1.8.7) veces que se ve a quien habla por toma y por version (sus otras frases, sobre otras tomas)
# ---- Relleno cuando no alcanzan las tomas buenas (mejor que repetir o meter una toma fea)
RELLENO_FOTOS = ("15min", "30min", "45min", "pelicula")   # (la película: momentos en vivo sí, fotos no: sin_fotos)
# versiones que se rellenan con fotos del mismo momento (1.8.7: tambien el de 15;
#                                      la persona: «si no hay material suficiente lo armas con fotos»)
# (1.8.7, la persona: «no repitas más de 2 veces una toma ni de la misma escena») Cada toma (archivo) sale como mucho
# MAX_USOS_TOMA veces en una version, en partes distintas; y la misma ESCENA (casi la misma imagen desde la misma
# camara: la camara fija de la ceremonia, la misma mesa) tambien como mucho MAX_USOS_ESCENA. Si asi no alcanza: dron,
# fotos del momento, fotos de todo el evento y solo al final se repite (avisando).
MAX_USOS_TOMA = 2
# (21-dic, mejora 2388) antes de rellenar con fotos, una toma larga da más partes: una por cada OTRA_PARTE_CADA_S
OTRA_PARTE_CADA_S = 45.0      # segundos de toma por cada parte de más
OTRA_PARTE_TOPE = 6           # y nunca más de estas partes de más por toma
OTRA_PARTE_LEJOS_S = 8.0      # la parte nueva, a esta distancia o más de lo ya visto de su toma
MAX_USOS_ESCENA = 2
# (6-dic) Lo que puede llevar un plano para fundirse con el siguiente de la MISMA toma (Planificador._fundir_seguidas):
# los momentos en vivo, con su voz, los bloques de fotos y los ya marcados para otra cosa no se tocan
PIEZA_FUNDIBLE = frozenset(("tipo", "item", "ini", "dur_f", "orden", "momento", "hash", "alargado", "dron_clave"))
# (30-nov, la persona: «APLICA TODO») La IA de las tomas (analisis/ia_tomas.py, cache «ia_tomas», cada 2 s):
# - belleza (CLIP + LAION, nota 1-10; en la XV del 21-nov los videos daban 3,8-4,7 y las fotos 5,2-5,4): de
#   ESTETICA_RANGO[0] a [1] el tramo vale de 1 - ESTETICA_PESO/2 a 1 + ESTETICA_PESO/2 (la mejor de las buenas)
# - emocion en las caras (HSEmotion 0-1): desde EMO_CARAS_MIN sube la emocion del tramo (camara lenta, heroe)
# - momentos clave que vio CLIP (beso, anillos, pastel, vals, brindis...): ±3 s valen CLIP_CLAVE_EMO
# - lo MISMO desde otra camara (huellas de CLIP con coseno >= CLIP_MISMA) pesa CLIP_CASTIGO menos
ESTETICA_RANGO = (3.8, 6.0)
ESTETICA_PESO = 0.24
# (1.9.28) la calidad de SigLIP 2 (0-1, ia_tomas «cal») solo RESTA: desde CAL_BIEN no cambia nada; en 0, x(1 - CAL_PESO).
# MEDIDO en el de 1 min de la boda 14-nov: cuando tambien PREMIABA (x0,9-1,1) salieron 48 de 60 s de decoracion (vestido
# colgado, letreros, sillas): lo quieto y nitido le gusta mas que la gente
CAL_PESO, CAL_BIEN = 0.30, 0.60
# (1.9.28, la persona: «los estás entregando muy genéricos»; MEDIDO en el de 1 min de la boda 14-nov: 43 de 60 s de sillas
# vacias, el arco, letreros y el vestido colgado) lo que NO es de personas (ia_tomas «gente», CLIP) pesa menos: sin
# nadie x GENTE_MIN; desde GENTE_BIEN de personas, x1. Los detalles siguen entrando, pero no le ganan a la gente
GENTE_MIN, GENTE_BIEN = 0.55, 0.6
if os.environ.get("TRAILER_GENTE_MIN"):                     # (pruebas) TRAILER_GENTE_MIN=1 lo apaga
    GENTE_MIN = float(os.environ["TRAILER_GENTE_MIN"])
EMO_CARAS_MIN = 0.35
CLIP_CLAVE_EMO = 0.8
CLIP_MISMA = 0.94
CLIP_CASTIGO = 0.15
# (14-dic, mejora 347 de las 200; MEDIDO en la boda 14-nov: 20 de los 35 planos del 1 min eran el MISMO trozo en el 3 min y
# 14 pares seguidos iguales: quien recibe los dos ve el mismo montaje) en 1 y 3 min, el trozo que ya salió en la otra
# versión corta pesa menos (por la parte que se pisa); la toma puede salir, con otra parte. MEDIDO: 0,15 -> 12 de 35;
# 0,3 -> 8 de 35, con la misma nota del 3 min
OTRA_VERSION_CASTIGO = 0.30
# (15-dic, mejora 328) cámara lenta y energía de la canción (musica_ia: 0 la parte más suave del tramo, 1 la más fuerte)
LENTO_ENERGIA_MAX = 0.80
LUZ_OVERLAY_MAX = 0.55        # (mejora 362) luz media (0-1) desde la que un plano no lleva destello encima
LENTO_ENERGIA_PESO = 0.30
# (15-dic, mejora 404; VISTO con la nota nueva en el de 1 min de la boda 14-nov: el beso de la 081 en el segundo 2-4 (CLIP
# 0,99) y el plano salía del 10; el de la 087 en el 40-46 y el plano, del 7: «falta el beso» con sus dos tomas puestas) un
# paso del día SEGURO (CLIP_CLAVE_SEGURA; X-CLIP con su escala) en su momento del día que el capítulo aún no enseña: el
# plano de esa toma va sobre ese instante (+CLAVE_EN_PLANO_BONO al puntaje de la ventana que lo contiene)
CLAVE_EN_PLANO_BONO = 0.40
CLIP_CLAVE_SEGURA = 0.85
XCLIP_CLAVE_SEGURA = 0.60
CLAVES_QUIETAS = ("anillos", "firma", "lazo", "arras", "corona")   # (mejora 1442) sin movimiento: X-CLIP no las ve
CLAVE_VECINA_S = 2.5          # (mejora 1433) otra vista de la misma clave a esta distancia = no es un cuadro suelto
# (30-nov, la persona: «haz algo envolvente: que las tomas del video se acompañen con las fotos de ese momento
# relacionado, para videos largos de 15 a 30 minutos, con la voz original o tomas largas donde hay audio») Como en las
# peliculas de boda de referencia (el audio de los votos y discursos es la columna; encima, tomas y fotos de ESE
# momento): bajo cada voz de la historia los planos que no son de quien habla pasan a ser fotos y tomas del mismo
# momento, las mas cercanas en la hora y parecidas (CLIP) a lo que se oye, alternando foto y video
# (cubrir_voces). Y las tomas con sonido de verdad (aplausos, risas, vitores, llanto: el oido) suenan solas un rato
# con su imagen, y encima fotos del momento (elegir_ambientes, papel «ambiente»).
VARIEDAD_CLIP = 0.88          # (30-nov) coseno de CLIP desde el que dos planos «se ven igual» (el mismo vestido colgado
#                               desde otro clip; las mismas sillas del altar)
VARIEDAD_VENTANA = 3          # contra cuantos planos de antes se compara
# (1.9.28) y cuantas veces puede salir el MISMO sujeto (CLIP >= VARIEDAD_CLIP) en toda la version
SUJETO_MAX = {"1min": 2, "3min": 3, "15min": 3, "30min": 4}
# (2-dic, VISTO en el de 30 min de la boda 14-nov: el vestido colgado ~9 veces, la mesa del «Cariño» 5 y el pasillo de
# sillas 5, cada vez desde otro ángulo: CLIP ~0,83-0,87, no «iguales») para el tope de TODA la versión el mismo sujeto
# se reconoce desde un poco menos parecido que el de al lado
VARIEDAD_SUJETO_CLIP = 0.82
SUJETO_MAX_DEFECTO = 4
# (7-dic, VISTO en el de 3 min de la boda 14-nov: las letras LOVE de la 043 y de la 044, desde casi el mismo sitio, CLIP
# 0,97, seguidas en la fiesta: se ve como un salto) desde aqui dos tomas DISTINTAS seguidas se ven como el mismo plano y
# se apartan (Planificador.apartar_iguales); dos camaras del mismo baile (0,90) o el pasillo de frente y de lejos (0,93)
# son otro angulo y si van seguidas
IGUAL_SEGUIDA_CLIP = 0.95
# (7-dic) un OBJETO (plano sin gente) visto desde casi el mismo sitio es la misma escena aunque sea de otra toma o la
# huella no lo vea (las letras LOVE de la 043 y de la 044 entre si 0,94-0,97): como mucho MAX_USOS_ESCENA veces en la
# version (Planificador._objeto_lleno). El vestido colgado desde otro lado (0,84-0,86) es otro plano del sujeto: eso lo
# ve variar_por_imagen
IGUAL_OBJETO_CLIP = 0.93
# (7-dic, VISTO en el de 3 min de la boda 14-nov: el vestido colgado de la 008 y de la 009, CLIP 0,86, y el de la 023 y la
# 052, 0,88, seguidos en el maquillaje; casi todo el maquillaje de esa boda es el vestido —10 de sus 29 tomas— y no hay
# con que cambiarlos) dos planos SIN gente seguidos desde aqui son el mismo sujeto: apartar_iguales los separa con lo
# que haya en medio (la novia maquillandose, los anillos)
SUJETO_SEGUIDO_CLIP = 0.84
# (16-dic, mejora 2304; la persona: «mete más IAs locales para el análisis y el armado») DINOv2 (huellas_dino.json)
# dice «el mismo sitio y ángulo» mejor que CLIP: MEDIDO en 42 pares de planos seguidos de los planes de 15 y 30 min de
# la boda 5-dic revisados a ojo, desde 0,76 encuentra 14 de las 19 repeticiones (el peinado o el vestido desde otra
# toma, la mesa de las tarjetas) sin ningún corte bueno (el más alto, 0,74); CLIP con VARIEDAD_CLIP 8 de 19, y entre
# 0,79 y 0,87 no separa una repetición de un plano abierto -> detalle. Se SUMA a CLIP (CLIP solo no cambia) y solo
# cuando los dos planos tienen su huella (lo analizado antes no la tiene: no se vuelve a mirar)
# (17-dic, la persona: «ya elimina DINOv2 y deja DINOv3») ahora es el corte de DINOv3 grande (DINO3_MISMO)
DINO_MISMO = 0.82
# (17-dic, mejora 2355; la persona: «usa siempre los modelos grandes») DINOv3 grande (huellas_dino3.json): MEDIDO en 52
# tomas del XV 13-dic y la boda 27-nov, 0,82 encuentra lo mismo que DINOv2 a 0,76 (36 de 52 parejas de la misma toma) y
# lo que junta de más es de verdad el mismo sitio (5 de 5 a ojo: la cabina de fotos, las sillas del jardín, la pista);
# lo que solo junta DINOv2, 2 de 4 eran tomas distintas
DINO3_MISMO = DINO_MISMO
# (17-dic, auditoría) lo YA analizado guarda su huella de DINOv2 (huellas_dino.json): se sigue LEYENDO (el modelo DINOv2
# ya no se carga ni se baja) con su corte de siempre. MEDIDO en seco con la XV 13-dic (analizada antes): sin esas huellas
# las Plantillas 4 y 5 repetían una toma 3 veces (antes ≤ 2) y el aviso de repetidas pasó de 1 a 3. Dos huellas solo se
# comparan si son del MISMO modelo (_HuellaDino)
DINO2_MISMO = 0.76



def _guardar_proyecto(pm):
    """(17-dic, auditoría; regla: nunca pm.SaveProject() sobre «Untitled Project» —sale «Crear proyecto» y la API se
    cuelga—) Guarda el proyecto abierto solo si tiene nombre de verdad (como motor._sin_titulo). Hoy el motor siempre
    abre el del evento antes de armar, pero aquí no se miraba."""
    return rutas.guardar_proyecto(pm)

class _HuellaDino:
    """(17-dic) La huella de «mismo sitio y ángulo» de un cuadro: la de DINOv3 grande (v3, lo analizado desde la mejora
    2355) o la guardada de DINOv2 (v2, lo analizado antes). `a @ b` compara las del mismo modelo y lo da en la escala de
    DINOv3 (el corte DINO_MISMO aquí y en armar_ref sirve igual): v2 corrida en DINO_MISMO - DINO2_MISMO; sin ninguna en
    común, -1 (no se juntan)."""
    __slots__ = ("v2", "v3")

    def __init__(self, v2, v3):
        self.v2, self.v3 = v2, v3

    def __matmul__(self, o):
        if self.v3 is not None and o.v3 is not None:
            return float(self.v3 @ o.v3)
        if self.v2 is not None and o.v2 is not None:
            return float(self.v2 @ o.v2) + DINO_MISMO - DINO2_MISMO
        return -1.0
# lo que puede llevar un plano para que apartar_iguales lo mueva o lo corra (no los en vivo, con voz, el heroe, los
# bloques de fotos ni lo marcado para otra cosa)
PIEZA_MOVIBLE = PIEZA_FUNDIBLE | {"variedad", "cobertura", "relleno", "fiesta_ritmo"}
# (8-dic) en 15/30 (Horizontal 3 y 4) dos planos de la misma toma se juntan en uno aunque uno haya entrado por variedad
PIEZA_JUNTABLE = PIEZA_FUNDIBLE | {"variedad", "cobertura"}
FIESTA_USOS_MAX = 3           # (8-dic) el pachangón: la misma toma, como mucho estas veces
FIESTA_VUELVE_SALTO_S = 2.0   # (mejora 2515) y cuando vuelve, al menos esto más adelante en su toma (antes 0,5 s)
FIESTA_VUELVE_TRAS = 4        # y solo vuelve después de estos planos de otras tomas (sin ida y vuelta A-B-A-B)
# (8-dic noche, VISTO en el 15 min de la boda del 27-nov: el pachangón daba TRES vueltas enteras a la noche —discursos,
# fotos con invitados, baile, pastel y otra vez los discursos—: la mesa del brindis volvía 5-6 veces) las tomas se
# alternan solo entre estas vecinas en el orden del día y la ventana avanza con el tiempo: la noche pasa UNA vez
FIESTA_VENTANA = 6            # TRAILER_FIESTA_VENTANA=0 lo deja como antes (todas alternan con todas)
FIESTA_PLANO_MAX_S = 8.0      # un plano del pachangón que crece (toma el tiempo de los que salen) no pasa de esto
DISTINTO_IGUAL = 0.25         # al repartir el tiempo, una toma que se ve igual a otra del momento cuenta esta parte
COBERTURA_ESCALA_S = 600.0   # a 10 min de la voz una foto vale 1/e de una del mismo instante
COBERTURA_LEJOS_S = 1800.0    # mas lejos que esto no es «ese momento»
COBERTURA_PARECIDO = 0.8      # cuanto suma el parecido de CLIP (0-1) a la cercania
# (2-dic, la persona: «aprende de Plotline, aplica todo») LA TOMA DE APOYO SEGUN LO QUE SE DICE: Plotline pone sobre cada
# frase la toma que muestra lo que se dice. Las palabras de la transcripcion (español) que se pueden VER pasan a una
# descripcion en inglés para CLIP (el texto de CLIP es en inglés); la toma o foto que más se parece a eso gana bajo esa
# frase (además de la hora y el parecido con quien habla). Solo cosas que se ven: nada de «papá» (CLIP no sabe quién es).
LO_QUE_SE_VE = (
    (r"anill|alianza", "close-up of wedding rings on hands"),
    (r"\barras\b|moneda", "wedding coins in open hands"),
    (r"\blazo\b", "a ceremonial rope lasso around a couple"),
    (r"\bvelas?\b|veladora", "lit candles"),
    (r"\bflor|\bramo\b|bouquet", "a bouquet of flowers"),
    (r"\bbail|\bvals\b|pista", "people dancing at a party"),
    (r"brindi|\bcopas?\b|champa", "people toasting with glasses"),
    (r"\bbes[oaá]|\bbesar", "a couple kissing"),
    (r"abraz", "people hugging"),
    (r"\bdios\b|señor|iglesia|\baltar|oraci[oó]n|bendic|\bfe\b", "a church altar with a priest"),
    (r"vestido", "a white dress"),
    (r"\bmanos?\b", "holding hands close-up"),
    (r"\bniñ[oa]s|\bhij[oa]s\b|\bbeb[eé]", "children"),
    (r"amig[oa]s", "a group of friends smiling together"),
    (r"familia", "a family group together"),
    (r"lágrima|lagrima|llor", "a person crying with emotion"),
    (r"\bre[ií]r|\brisa|sonris", "people laughing"),
    (r"pastel|\btorta\b|\bcake\b", "a wedding cake"),
    (r"música|musica|\bcant", "a band playing music"),
    (r"\bplaya\b|\bmar\b", "the beach and the sea"),
    (r"\bcielo\b|\bestrella", "the sky"),
    (r"\bcasa\b|\bhogar\b", "a house"),
    (r"\bmesa", "decorated tables at a reception"),
    (r"maquill|peinad", "a woman getting her makeup done"),
    (r"zapat", "shoes"),
)
COBERTURA_DICE = 1.2          # cuanto suma (0-1) que la toma muestre lo que se dice
_LSV = {}


def _vectores_lo_que_se_ve():
    return _vectores_clip("lo_que_se_ve", [en for _, en in LO_QUE_SE_VE])


def _vectores_clip(nombre, frases):
    """{descripcion: huella de CLIP} de esas frases. (2-dic, 1.9.65 «va muy trabado»: pedirlas al armar abria un motor
    CLIP NUEVO por cada frase distinta (un modulo cargado aparte) y nunca lo cerraba: 5 motores, 13 GB, sin memoria de
    video para Gemma.) Se calculan UNA vez con el motor de siempre (usar/soltar: se apaga al terminar) y quedan en
    DATOS/analisis/<nombre>_clip.json; si no se puede, una vez por proceso y se sigue sin ellas."""
    if nombre in _LSV:
        return _LSV[nombre]
    _LSV[nombre] = {}
    import base64
    import json
    import numpy as np
    ruta = os.path.join(rutas.ANALISIS, "%s_clip.json" % nombre)
    try:
        import ia_tomas
        modelo = str(ia_tomas._clip_snapshot() or "")
    except Exception:
        return _LSV[nombre]
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("modelo") == modelo and all(x in d.get("emb", {}) for x in frases):
            _LSV[nombre] = {k: np.frombuffer(base64.b64decode(v), np.float32) for k, v in d["emb"].items()}
            return _LSV[nombre]
    except (OSError, ValueError):
        pass
    if not modelo or not ia_tomas.con_clip():
        return _LSV[nombre]
    ia_tomas.usar()
    try:
        r = ia_tomas._pedir({"textos": frases}) if ia_tomas._arrancar(None) else None
    finally:
        ia_tomas.soltar()                        # el ultimo que lo usa lo apaga: no queda un motor suelto
    if not r:
        return _LSV[nombre]
    m = ia_tomas._vectores(r["emb"]).astype(np.float32)
    m = m / np.maximum(1e-6, np.linalg.norm(m, axis=1, keepdims=True))
    _LSV[nombre] = {f: m[i] for i, f in enumerate(frases)}
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump({"modelo": modelo, "emb": {k: base64.b64encode(v.tobytes()).decode("ascii")
                                                 for k, v in _LSV[nombre].items()}}, f)
    except OSError:
        pass
    return _LSV[nombre]


# (3-dic, la persona: «sigue puliendo, veo tomas al piso») VISTO en el de 30 min de la boda 14-nov (sin la IA grande en
# ese análisis): 23 segundos de piso y pasto A LA VISTA (066 del 40 al 48 s, 081, 072, 067, 070), que la IA de las tomas
# (CLIP, huellas cada 2 s ya guardadas) marca con 0,6-1,0 contra gente, novios, decoración, invitados y ceremonia.
PISO_CLIP_MALO = ("a photo of the floor", "a photo of the ground while walking", "a photo of the ceiling")
PISO_CLIP_BIEN = ("a photo of people at a wedding", "a photo of a bride and groom", "a photo of a decorated room",
                  "a photo of guests sitting", "a photo of a church ceremony")
PISO_CLIP_MIN = 0.6
# (3-dic, la persona: «al de 30 min de Natalia le faltan el vals y el brindis») el vals (535 s en tripie sobre la pista
# de luces LED) salia «al piso» el 99 %: CLIP y Gemma confunden la pista iluminada con el suelo. MEDIDO: lo que de
# verdad va al piso (boda 14-nov, 17 tomas) se mueve (temblor 3-35) y casi sin gente (SigLIP 0,02-0,66); el vals y el
# brindis, firmes (0,03-0,2) y con gente (0,97-1,0). Con la camara firme Y gente a la vista, el «piso» no cuenta.
PISO_FIRME_TEMBLOR = 0.5     # temblor maximo (±1 s) de una camara puesta (tripie, mesa)
PISO_GENTE_MIN = 0.8         # SigLIP 2 ve gente (ia_tomas["gente"]) en ese instante
DICE_BASE, DICE_ESCALA = 0.18, 0.06     # parecido texto-imagen de CLIP (MEDIDO en 150 fotos de la boda 14-nov: lo comun 0,13-0,18, lo que SI lo muestra 0,21-0,24: anillos, pastel, baile, beso)
COBERTURA_CERCA_S = 240.0     # un plano de video a menos de esto de la voz ya es de ese momento (se queda)
COBERTURA_MIN_S = 1.4         # planos mas cortos no se cambian (en una foto no se alcanza a ver nada)
# (4-dic, la persona: «no debe agarrar el audio original de los B-rolls»; 3-dic: «las tomas cortas no deben tener audio»)
# VISTO en el de 30 min de la boda 14-nov: sonaban solas la 077 (la mesa del pastel, con gente platicando) y la 066
# (invitados) por un aplauso o una risa: apagado; TRAILER_AMBIENTES=1 lo vuelve a poner
AMBIENTES = {"15min": 3, "30min": 6} if os.environ.get("TRAILER_AMBIENTES") == "1" else {}   # tomas con su sonido real
AMBIENTE_S = (5.0, 9.0)       # s de cada una (empieza un poco antes del pico: lo que provoca el aplauso)
AMBIENTE_ANTES_S = 3.5
AMBIENTE_SONIDOS = ("aplausos", "vitores", "risas", "llanto")
AMBIENTE_MIN = 0.4            # probabilidad del oido desde la que cuenta
AMBIENTE_MUSICA_MAX = 0.5     # con mas musica que esto (el DJ) el sonido chocaria con la cancion del video
AMBIENTE_PARTE_ZONA = 0.12    # como mucho esta parte de un capitulo suena con el ambiente
# (1.8.7) con poco material bueno (NUESTRA BODA: de 101 videos, 55 con tramos buenos de 5 s o mas, 31 min) un video de
# 30 min salia con 415 fotos de 532 planos. Antes que fotos, los planos buenos que ya entraron DURAN MAS (como en un
# documental de boda: la ceremonia, los discursos y el baile respiran): hasta LARGO_X veces el corte mas largo de la
# version, con mas de su misma toma si es buena y no se uso. Solo en las versiones de planos largos (corte desde 3 s).
LARGO_X = 2.0
LARGO_DESDE_S = 3.0
# (1.8.7, la persona: «ni de la misma escena») una ESCENA continua (tomas grabadas sin pausa de mas de ESCENA_PAUSA_S
# entre ellas: la bendicion en casa, el baile) no llena mas de ESCENA_MAX_PARTE de un capitulo de los videos largos
ESCENA_PAUSA_S = 180.0
ESCENA_MAX_PARTE = 0.40
# (1.9.34, 1-dic, la persona: «los videos largos son de pura foto, no hay video; quiero que sea más video: si la mamá
# pasa a hablar que se vea y se escuche; un par de fotos y video, no tantas fotos, aburre; al final es el video del
# evento, no una presentación de fotos; un baile que dura 8 minutos déjalo con su sonido original»). MEDIDO en el XV
# 21-nov (palmeto: la fiesta con 28 min de video, el vals en tomas de 9, 7 y 4,5 min): el de 15 min salia con 75 % de
# fotos y el de 30 con 83 %, porque cada toma daba 2 planos de 3-6 s y lo demas se llenaba con fotos.
# MOMENTOS EN VIVO: en cada capitulo de 15/30 los tramos largos y continuos de video con su sonido (el vals, un baile,
# un discurso) van enteros, a velocidad real y con SU audio (la musica del video baja casi a nada: MUSICA_EN_VIVO).
# (s minimos, s maximos de cada uno, parte del capitulo que pueden llenar, cuantos por capitulo)
# (1.9.34, REGLA de la persona: «si es un baile o hay discurso déjalo completo y solo mete un par de tomas o fotos,
# pero no abuses, y deja la voz de fondo; si es un show de baile no metas tomas ni fotos») van COMPLETOS (hasta lo que
# da el capitulo); un discurso (tambien el padre o el pastor en la iglesia) lleva un par de TOMAS DE APOYO de ese momento
# ENCIMA (pista de arriba, su voz sigue sonando y vuelve la toma; nunca fotos); un show de baile (vals, coreografia,
# baile sorpresa) va limpio, sin nada encima.
EN_VIVO = {"15min": (20.0, 600.0, 0.85, 3), "30min": (25.0, 900.0, 0.85, 4)}
# (7-dic, la persona: «hay un error, los videos horizontales no se grabó el audio, entonces arma un video de 15 minutos
# y usa las tomas verticales que sí tienen audio» y «D:\27 NOV BODA YO\REEL: usa los audios completos cuando hablan y
# usa las tomas horizontales de fondo» —VIDEO y DRON—; MEDIDO en la boda del 27-nov: las 139 tomas de la cámara grande
# en silencio digital, -91 dB; solo los clips del celular, de 5 a 95 s, con sonido) con el evento SIN SONIDO
# (Planificador.sin_sonido) el video largo toma el sonido de los clips que sí lo tienen: más momentos en vivo, desde
# clips cortos, y lo que se habla en un clip vertical va entero con la imagen de la cámara grande encima (_fondo_vivo)
MUDA_DB = -70.0               # una toma con todo su audio por debajo de esto no grabó sonido (toma_muda)
MUDA_PARTE = 0.6              # con más de esta parte de los segundos de video mudos, el evento grabó sin sonido
EN_VIVO_MUDA = {"15min": (8.0, 6), "30min": (8.0, 8)}    # (mínimo s, momentos por capítulo) del evento sin sonido
FONDO_CORTE_S = 5.0           # cada pedazo de imagen de la cámara grande encima de la voz del celular
EN_VIVO_HUECO_S = 8.0         # un tramo malo (desenfocado un instante) de hasta esto no corta un momento en vivo
# (18-dic, mejora 2373; REGLA de la persona: «es algo lógico: las coreografías siempre deben estar completas, igual que
# las palabras, los votos, bendiciones y sermones: es lo más importante»; VISTO con el revisor de momentos en el XV
# 13-dic: el baile sorpresa grabado en 3 partes —023, 024, 025— entraba solo la tercera y las otras troceadas bajo la
# música de fiesta; la 027 y la 028, otras cámaras de la coreografía 026, troceadas después; en la película la 026 se
# cortaba a los 164 de 190 s y el discurso de la 014 salía sin su voz) una COREOGRAFÍA (la IA ve vals, baile sorpresa o
# primer baile: COREO_CLAVES) va en vivo ENTERA con su música, también si se grabó en partes seguidas de la misma
# cámara (a menos de COREO_HUECO_S: lo malo de en medio se tapa); completa o nada (puede ocupar el capítulo entero). Y
# en los largos, fuera del resumen de 15/30, ni sus tomas ni las de otra cámara de ese instante ni lo que se dice
# importante salen troceados bajo la música (Planificador.reservado)
COREO_CLAVES = ("vals", "baile_sorpresa", "primer_baile")
COREO_CLAVES_CLIP = ("vals", "primer baile", "baile sorpresa")
COREO_HUECO_S = 15.0
COREO_PARTE_MIN_S = 6.0
COREO_MIN_S = 20.0
RESERVA_VOZ_S = 0.5
EN_VIVO_SHOW = ("vals", "baile", "show", "coreograf", "sorpresa", "danza")   # lo que la IA ve en un show de baile
EN_VIVO_CORTE_S = 4.5         # s de cada toma o foto encima de un discurso
EN_VIVO_CORTE_CADA_S = 40.0   # una cada tanto (el primero despues de esto), como mucho EN_VIVO_CORTES_MAX
EN_VIVO_CORTES_MAX = 2       # «un par», sin abusar
EN_VIVO_APOYO_CADA_S = 12.0   # (mejora 2369) una toma de apoyo cada tanto en lo que se dice largo
EN_VIVO_APOYO_S = 4.0
EN_VIVO_APOYO_PARTE = 0.4     # sin tapar más de esto del plano (se ve a quien habla)
# (18-dic, mejora 2370; MEDIDO con el juez en el render del de 30 min del XV 13-dic: 43 s seguidos del mismo encuadre de
# los invitados mientras hablaba el oficiante —de 5 apoyos entró 1: la ceremonia ya había gastado sus tomas—) el apoyo
# que no encuentra otra toma es la MISMA toma en el mismo instante, acercada x VIVO_ACERCAR (en sincronía con la voz;
# no repite nada): el plano abierto y el cerrado alternan, como con dos cámaras
VIVO_ACERCAR = 1.28
VIVO_ACERCAR_HD = 1.18        # una fuente de 1080p (menos de ACERCAR_ANCHO_MIN de ancho): lo que no se ve blando
VIVO_ACERCAR_ANCHO_MIN = 1900
EN_VIVO_AUDIO_MIN_DB = -32.0  # con menos sonido que esto (de media) no es un momento con sonido
EN_VIVO_CLAVES = ("vals", "baile", "discurso", "brindis", "habla", "bendicion", "sorpresa", "pastel", "llegada",
                  "entrada", "votos", "anillos", "misa", "sermon", "sacerdote", "pastor", "padre", "oracion",
                  "predica", "ceremonia",
                  # (7-dic) los momentos de una boda y unos XV que ve la IA de las tomas (ia_tomas.FRASES)
                  "velas", "zapatillas", "corona", "muneca", "arras", "lazo", "firma", "salida", "ramo", "liga",
                  "hora loca")
# (1.9.34, la persona: «discursos o el padre en la iglesia o el pastor son discursos: déjalos completos sin cortes»)
# donde se habla de corrido (el oido oye mas voz que musica) el momento pesa mas y NUNCA se recorta: si no cabe
# entero en el capitulo, va otro
EN_VIVO_HABLA = 0.45
# (1.9.34, propuesta 2 elegida: «momentos clave que no faltan») si el material los tiene, estos entran como momento en
# vivo ANTES que cualquier otro (uno de cada uno, en este orden), aunque haya tramos mas bonitos
EN_VIVO_CLAVE_ORDEN = ("entrada", "vals", "votos", "anillos", "brindis", "pastel", "sorpresa", "discurso", "baile",
                       # (7-dic, la persona: «debes saber qué es cada momento para armar la historia») detrás de los
                       # de siempre, para no quitarles su lugar: XV (velas, zapatillas, corona, muñeca) y boda (arras,
                       # lazo, salida, ramo, liga), la hora loca y la firma
                       "velas", "zapatillas", "corona", "arras", "lazo", "salida", "ramo", "liga", "hora loca",
                       "muneca", "firma")
# (2-dic, REGLA de la persona: «tramo completo y si en ese tramo pasa algo malo que apunte al piso o al techo o
# movimiento brusco lo tapas con una foto de ese momento o un pedazo de video») un momento en vivo ya NO se corta donde
# se ve mal: va ENTERO con su sonido y lo malo se TAPA en la pista de arriba (Planificador._parches_vivo): primero la
# otra cámara en el mismo instante, si no una foto o un trozo de otra toma de ese momento (alternando). VISTO en el XV
# 21-nov: en la cámara fija de la pista de luces la IA marcaba «piso» en el 19 % (el suelo iluminado, con el encuadre de
# siempre): eso NO se tapa, ni el humo con contraluz (es parte del show). Un show de baile también lleva sus parches.
# (3-dic, VISTO revisando «la IA pone maquillando a la novia y está parada») X-CLIP (acciones.py) guarda «baile» y
# «vals», nunca «bailar»: el armado buscaba «bailar» y no lo hallaba NUNCA (los vals/baile de CLIP se descartaban todos
# cuando había acciones, y los tramos de baile por acción no salían)
ACCION_BAILE = frozenset(("baile", "vals"))
ACCION_SEGURA = 0.45          # (3-dic, MEDIDO) X-CLIP: lo demás (entrada, brindis, discurso...) solo desde aquí
BAILE_FIESTA_MIN = 0.30       # vals/baile: SOLO en la fiesta y desde aquí


def _acciones(v):
    """(3-dic, la persona: «revisa cuál IA no sirve»; MEDIDO con los cuadros de la boda 14-nov y el XV) [(t, accion)] de
    X-CLIP que valen. Antes contaba la mejor de cada ventana de 4 s AUNQUE fuera 0,2. X-CLIP dice «vals» en vestidos
    colgados, anillos y novias quietas (46 veces en los preparativos de la boda, hasta 0,87): bailar solo cuenta en la
    FIESTA (ahí 9 de 12 tibias 0,30-0,45 y 5 de 6 seguras eran baile de verdad) y nunca en el dron."""
    fiesta = v.get("momento") == "FIESTA" or any(len(x) > 2 and x[2] == "FIESTA" for x in v.get("tramos") or [])
    out = []
    for t, q, *r in ((v.get("acciones") or {}).get("top") or []):
        p = float(r[0]) if r and isinstance(r[0], (int, float)) else 1.0
        if q in ACCION_BAILE:
            if not fiesta or v.get("tipo") == "dron" or p < BAILE_FIESTA_MIN:
                continue
        elif p < ACCION_SEGURA:
            continue
        out.append((t, q))
    return out
EN_VIVO_TAPAR = ("piso", "techo", "de_cabeza", "al_reves", "tapado", "nada", "equipo")   # lo que la IA vio y se tapa
EN_VIVO_TAPAR_MIN_S = 0.8     # lo malo más corto que esto no se tapa (un parche tan corto molesta más)
VIVO_TAPAR_VISTA = ("movida", "grabada sin querer")   # (mejora 2011) lo que la vista da por malo y en vivo se tapa
EN_VIVO_TAPAR_MAX_S = 4.5     # cada parche como mucho; un tramo malo más largo lleva varios (foto y toma alternadas)
EN_VIVO_TAPAR_MARGEN_S = 0.3  # el parche entra un poco antes y sale un poco después de lo malo
EN_VIVO_TAPAR_PARTE = 0.35    # un tramo con más de esto tapado no es un buen momento en vivo (pesa poco)
EN_VIVO_FIJA_PX = 0.3         # movimiento medio (px por cuadro) por debajo del cual la toma es de cámara fija (trípode)
EN_VIVO_PARCHE_MIN_S = 1.5    # ningún parche más corto (una foto de 1 s parpadea): se alarga a los lados
MUSICA_EN_VIVO = -30.0        # dB de la musica del video bajo un momento en vivo (se oye el evento)
EN_VIVO_COLA_S = 3.5          # (propuesta 4) el sonido real (aplausos, la gente) sigue esto despues del plano en vivo,
#                               antes de que vuelva la cancion
RESUMEN_LARGO_S = 90.0
# (propuesta 1: «capítulos con su historia en orden real») cada momento en vivo abre con su titulo corto
TITULO_VIVO = {"entrada": "La entrada", "vals": "El vals", "votos": "Los votos", "anillos": "Los anillos",
               "brindis": "El brindis", "pastel": "El pastel", "sorpresa": "El baile sorpresa",
               "discurso": "Unas palabras", "baile": "A bailar", "mensajes": "Mensajes para ti",
               "bendicion": "La bendición", "velas": "Las quince velas", "zapatillas": "Las zapatillas",
               "corona": "La coronación", "muneca": "La última muñeca", "arras": "Las arras", "lazo": "El lazo",
               "firma": "La firma", "salida": "La salida", "ramo": "El ramo", "liga": "La liga",
               "hora loca": "La hora loca"}
TITULO_VIVO_BODA = {"vals": "El primer baile"}
# (3-dic, la persona: «al de 30 min de Natalia le faltan el vals y el brindis») VISTO en el XV 21-nov: el vals (19:54-19:58,
# con su papa) y el brindis (20:02-20:05) no tienen NI UN video (ninguno entre 19:18 y 20:26), solo fotos; el de 30 min
# les daba 4 y 3 fotos de relleno. Un momento clave SIN video entra en 15/30 como un BLOQUE de sus fotos, en orden, con
# su titulo: las marcadas por la IA de las tomas (CLAVE_VIVO_MIN) y las de esa misma rafaga.
BLOQUE_CLAVES = ("entrada", "vals", "primer baile", "anillos", "brindis", "pastel", "bendicion")
BLOQUE_TITULO = {"primer baile": "vals"}      # la clave del titulo (TITULO_VIVO) de cada una
BLOQUE_FOTOS = {"15min": 6, "30min": 10}      # cuantas fotos del momento, como mucho
BLOQUE_FOTO_S = 3.5           # s que dura cada una (con su zoom lento)
BLOQUE_MARGEN_S = 20.0        # la rafaga: fotos hasta esto antes y despues de la primera y la ultima marcadas
BLOQUE_ANTES_S = 150.0        # con menos de BLOQUE_MIN_FOTOS marcadas, desde esto antes (un brindis: el discurso y las
BLOQUE_MIN_FOTOS = 4          #   copas arriba; la IA solo marco la ultima)
BLOQUE_VIDEO_S = 60.0         # un video a menos de esto del momento ya lo cuenta (va en vivo o en planos): sin bloque
BLOQUE_CLAVE_VIDEO_S = 900.0  # y un video donde la IA o X-CLIP ven ESE momento a menos de 15 min (el pastel del XV
#                               21-nov: el video a las 22:34 y las fotos a las 22:40)
BLOQUE_PARTE = 0.25           # todos los bloques, como mucho esta parte del capitulo
TITULO_VIVO_S = 5.0
CLAVE_VIVO_MIN = 0.6       # (2-dic) un momento clave de la IA de las tomas pone título en vivo desde esta seguridad
# lo que se oye (la transcripcion: escenas_ia, it["pasajes"]) tambien dice que momento es
PASAJE_CLAVE = {"PASTOR": "discurso", "DISCURSO": "discurso", "BRINDIS": "brindis", "VOTOS": "votos",
                "DECLARACION": "votos"}
# (propuesta 6: «mensajes a la cámara») lo que alguien le dice a la festejada o a los novios («felicidades, te
# queremos...»): en la FIESTA de 15/30 van juntos, en un bloque, con su voz y sin nada encima. (cuantos, parte del
# capitulo como mucho)
MENSAJES = {"15min": (3, 0.10), "30min": (6, 0.12)}
MENSAJE_PALABRAS = r"felicidad|felicito|feliz (cumple|quince|dia|aniversario)|te queremos|te quiero|te amo|" \
    r"que dios te bendiga|bendicion(es)? para|mis mejores deseos|te deseo|les deseo|mucho(s)? exito|" \
    r"princesa|estamos (muy )?orgullosos|disfruta(lo)?|que sean (muy )?felices"
MENSAJE_S = (6.0, 60.0)        # (propuesta 7) el resumen del principio de 15/30, como mucho esto (antes 2-4 min)
FOTOS_PARTE_LARGO = 0.10      # en 15/30 las fotos llenan como mucho esta parte de un capitulo (acento, no presentacion)
FOTOS_PARTE_FALTA = 0.25      # (2-dic, «rellena con fotos») si el video del momento NO alcanza, fotos nuevas hasta esto (3-dic: 0,40 -> 0,25, «demasiadas fotos y poco video»: antes se acorta el video, acortar_largo)
OTRA_PARTE_MAX = 2            # (2-dic) «otra parte» de una misma toma para rellenar: como mucho tantas por versión
FOTOS_PARTE_RESUMEN = 0.25    # y del resumen del principio (planos cortos de todo el dia: alguna foto mas)
FOTO_VALE_LARGO = 0.15        # en 15/30 una foto cuenta esto en el reparto de los capitulos (antes, como video)
# (1.9.34, la persona: «1 y 3 min aplica también: bájale el uso de tantas fotos, más video») en las versiones cortas
# tambien: las fotos como mucho FOTOS_PARTE_CORTO de cada zona (antes que otra foto, otra parte sin usar de una toma de
# ese momento) y en el reparto una foto vale FOTO_VALE_CORTO. MEDIDO en el XV 21-nov: el de 3 min tenia 70 % de fotos
# (3-dic, la persona: «no uses tantas fotos, solo las fotos de la intro para el video de 3 minutos y 1 minuto; lo
# importante son los videos») en 1 y 3 min NINGUNA foto fuera de la intro: el momento sin video se achica en el reparto
# (una foto no vale nada) y lo que falta es otra parte de una toma o, al final, repetir una toma antes que una foto
FOTOS_PARTE_CORTO = 0.0
FOTO_VALE_CORTO = 0.0
ALARGAR_LARGO_S = 30.0        # en 15/30, antes que fotos, un plano de video puede durar hasta esto
# (18-dic, VISTO en la línea real del de 15 min del XV 13-dic: un plano del DRON 001 de 79 s —planos seguidos de la
# misma aérea fundidos sin tope— tapaba la prédica) dos planos de la misma toma juntos nunca pasan de ALARGAR_LARGO_S
# en los largos, ni de DRON_JUNTO_MAX_S si son del dron
DRON_JUNTO_MAX_S = 15.0
# (8-dic noche, VISTO en el 15 min de la boda del 27-nov, la camara grande sin sonido: un plano fijo del oficiante 35 s
# y otro de la ceremonia 36 s, mudos, solo con la musica) una toma que no grabo sonido no tiene por que durar tanto: no
# hay nada que oir. Hasta esto; lo que falte lo resuelve acortar_largos (el video dura menos, sin estirar)
ALARGAR_MUDA_S = 15.0
TECHO_LARGO = 3.0             # en 15/30 un capitulo con video de sobra crece hasta esto (antes 1,5x): el que no tiene
#                               video se achica y su tiempo va al que si
FOTO_RELLENO_S = (3.0, 4.5)   # s que dura cada foto de relleno
FOTO_RELLENO_LARGO_S = 9.0    # (1.9.28) y si no alcanzan las fotos, UNA por hueco (los del de 30 min son de 8,5 s; con su
#                               movimiento lento) antes de repetir un video
# 30 c/s en una linea de 24: Resolve tira 1 de cada 5 cuadros y el movimiento salta. Al 80 % se ven TODOS los
# cuadros (lento suave, sin saltos). Solo en los planos sin voz sincronizada.
CONFORMAR_30_A_24 = True
FUNDIDO_FOTO = 12             # cuadros del encadenado al entrar y salir de una foto de relleno
FUNDIDO_SALTO = 8             # cuadros del encadenado entre dos planos casi iguales (evita el salto)
# El mismo video usado varias veces en una zona (la camara fija de la ceremonia, el vals): se alterna el plano
# abierto con uno acercado, como si fueran dos camaras. Asi el corte entre dos trozos del mismo encuadre no se ve
# como un salto. Solo con fuente 4K (acercar no pierde nitidez en la linea de 1080).
ACERCAR = 1.28                # cuanto se acerca el plano alterno
ACERCAR_ANCHO_MIN = 3000      # ancho minimo de la fuente para acercar
# True = tambien entran los videos grabados en vertical (celular parado): llenan la pantalla recortados y el
# reencuadre inteligente de Resolve Studio (Smart Reframe) sigue a la persona. Lo decide Ajustes > Videos verticales.
USAR_VIDEOS_VERTICALES = bool(globals().get("VERTICALES", True))
PESO_VERTICAL = 0.5               # en lo horizontal un video vertical ocupa solo el centro (con los lados rellenos con su
#                                   imagen desenfocada): entra solo si es muy buena o si ya no quedan horizontales (16-nov)
# Formato de la entrega (lo elige el apartado de la pantalla de Inicio):
#   "horizontal" = 16:9, lo de siempre: entran los videos horizontales y los verticales.
#   "vertical"   = 9:16 para celular, con las mismas duraciones: lo grabado en vertical y (1.9.1) lo horizontal
#                  recortado a lo importante.
VERTICAL = str(globals().get("FORMATO") or "").lower().startswith("v")
# (9-dic, la persona: «en la página de Horizontal abajo deja un icono de ver más y metes estas intros, y la que
# seleccione le aplicas la intro; esto aplica para todos los horizontales») Las 10 intros «de composición»
# (intro_fotos.py: polaroids, mosaico, abanico…): la intro se hace con las 8 fotos del evento como UN clip que va
# encima de ellas (hacer_intro_clip). (18-dic, mejora 2376) también en 9:16, dibujada a 1080x1920 (antes, ahí salía la «zoom»).
INTRO_CLIP = None
try:
    import intro_fotos as _intro_fotos
    if _intro_fotos.es(INTRO_TIPO):
        # (18-dic, mejora 2376, la persona: «que cualquiera que se escoja se adapte a las plantillas horizontales o
        # verticales») en 9:16 también: el clip se dibuja a 1080x1920 (hacer_intro_clip con intro_fotos.vertical())
        try:                                         # (aquí aún no existe _mejora: se pregunta directo)
            import mejoras as _mej
            _con_2376 = _mej.activa(2376)
        except Exception:
            _con_2376 = True
        if VERTICAL and not _con_2376:
            INTRO_TIPO, INTRO_ZOOM, INTRO_FUSION, INTRO_CORTES = "zoom", True, True, list(INTROS["zoom"])
        else:
            INTRO_CLIP = INTRO_TIPO
            INTRO_CORTES = _intro_fotos.cortes(INTRO_CLIP)
except Exception:
    pass
# (1.9.1, la persona: «si escojo plantillas, igual armas con lo de video en horizontal adaptado a vertical para llenar
# las plantillas; pule más eso y en los videos largos hazlo mejor») Su XV 2026-11-15 no tenia ni un video vertical: las
# plantillas 9:16 salieron con 2-3 tomas de dron y los verticales no se podian armar. En 9:16 entran tambien los
# videos HORIZONTALES: se ve la franja de lo importante (vertical.py: la festejada al centro, sin cortar caras; en los
# planos largos la franja la sigue). Valen menos que uno grabado en vertical (se ve un tercio de su ancho) y, si la
# toma es HD (607 px estirados a 1080: blando), menos todavia.
HORIZONTAL_EN_VERTICAL = bool(globals().get("HORIZONTALES_EN_VERTICAL", True))
PESO_HORIZONTAL_V = 0.6
# (2017, la 759 de las 1000; MEDIDO en el 1 min vertical de la boda 5-dic: 18 % de los medios segundos con paneo lateral
# rápido, 7 de 31 planos) en el 9:16 de una horizontal se ve un tercio del ancho: un paneo lateral de 1,6 px por cuadro
# (192 de ancho) cruza la franja como un barrido de 4,5 en horizontal (BARRIDO_MAX). Pesa menos desde V_LATERAL[0] hasta
# V_LATERAL_PESO en V_LATERAL[1]; subir o bajar (grúa, dron que sube) se ve bien en lo angosto: V_SUBE
V_LATERAL = (0.8, 1.6)
V_LATERAL_PESO = 0.5
V_SUBE = 1.1
PESO_HORIZONTAL_V_HD = 0.3


def peso_formato(v):
    """Lo que vale una toma por su forma en el formato que se arma (1 = la del formato)."""
    if not VERTICAL:
        # (26-nov) la grabada con el celular acostado (ladeada) ES horizontal: se endereza y llena el cuadro
        return 1.0 if v.get("horizontal", True) or v.get("ladeada") else PESO_VERTICAL
    if not v.get("horizontal", True):
        return 1.0
    corto = min(float(v.get("ancho") or 1920), float(v.get("alto") or 1080))
    return PESO_HORIZONTAL_V if corto * 9.0 / 16.0 >= 1000 else PESO_HORIZONTAL_V_HD


def umbral_plano(v):
    """(14-dic, mejora 401; VISTO en la prueba en DaVinci del 1 min VERTICAL de la boda 14-nov: 0 tomas verticales, las 88
    horizontales recortadas, y 14 planos repetidos «falta material» con 31 tomas libres en el maquillaje) el puntaje de
    cada medio segundo va multiplicado por peso_formato (0,6 / 0,3 lo horizontal en 9:16) para que gane lo del formato;
    contra el UMBRAL_PLANO de calidad, ese castigo dejaba «flojas» tomas buenas (0,12-0,19). El umbral se mide igual."""
    if not _mejora(401):
        return UMBRAL_PLANO
    return UMBRAL_PLANO * peso_formato(v)
FORMATO = "vertical" if VERTICAL else "horizontal"
ETIQUETA_VERTICAL = "VERTICAL"    # la linea se llama «XV 2026-11-08 - VERTICAL 1min»
VERTICAL_MATERIAL_MIN = 1.0       # video que sirve en 9:16 (1.9.1: vertical + horizontal) que hace falta: al menos lo
#                                   que dura la version (medido con solo verticales: con
                                  # 17 min de video, la de 30 min repetia la mitad de los planos y la de 15, 4 de cada 10)


def etiqueta(ver):
    """Como se llama la version en la linea y en el archivo: «1min» o «VERTICAL 1min»."""
    return ("%s %s" % (ETIQUETA_VERTICAL, ver["sufijo"])) if VERTICAL else ver["sufijo"]
# (1.9.39, 1-dic, la persona: «ahorita no uses LUT ni nada de color grading») SIN COLOR: cada toma de video en DOS nodos
# (drx_nodos.py: «1 RUIDO Y NITIDEZ» y «2 COLOR» vacio), sin CDL por toma, sin la base DCTL ni el look del grupo, sin el
# color ni el blanco y negro de la referencia en las plantillas. Queda: el ruido y la nitidez de Ajustes y la conversion
# de los videos HDR del iPhone (Input LUT del clip: no es color, es pasarlos a Rec.709). TRAILER_COLOR=1 lo vuelve a poner.
SIN_COLOR = os.environ.get("TRAILER_COLOR", "") != "1"
# Igualacion automatica por plano (CDL en el nodo 2 «COLOR» del clip): exposicion, negros, balance de blancos, saturacion
# (2-dic, la persona eligió «Nodo 3 COLOR») con sus nodos guardados de 3 (ruido, nitidez, color), «Igualar luz y color» va
# en ese nodo 3 aunque el resto del color siga apagado (SIN_COLOR): la corrección de luz de cada toma y el DCTL de la receta
try:
    import ruido as _rd_nodo3
    NODO3 = _rd_nodo3.tiene_nodo3()
except Exception:
    NODO3 = False
IGUALAR = globals().get("IGUALAR", True) and (not SIN_COLOR or NODO3)
# Las tomas ya vienen en Rec.709 (color terminado de camara): la correccion por plano solo EMPAREJA, con poco margen.
FUERZA_EXPOSICION = 0.55          # 0 = no toca, 1 = iguala del todo (1.9.28: 0,4 -> 0,55; MEDIDO en el de 1 min de la boda
#                                   14-nov: la luz L* de un plano al otro iba de 28 a 57)
FUERZA_BLANCOS = 0.0              # (1-dic, la persona: «a veces me colocas muy verde los videos o magentas… que el color
#                                   no lo arruines»; MEDIDO en el XV 21-nov: el balance por toma metia hasta 3,8 % de verde
#                                   o magenta, 21 de 189 tramos > 2 %, sobre todo en la pista con luces) APAGADO: el tono
#                                   queda el de la camara. Antes: cuanto corrige la dominante de color de los grises (1.9.28: 0,4 -> 0,55; el tono
#                                   saltaba de verdoso a magenta entre planos: a* de -11 a +7)
LUZ_OBJETIVO = (0.30, 0.54)       # limites de la luz tipica de cada momento (1.9.28: 0,50 -> 0,54)
PENDIENTE_LIMITES = (0.92, 1.10)  # (1.9.28: 1,18 -> 1,10: el vestido blanco se quemaba)  # cuanto puede oscurecer o aclarar una toma (1.8.7: 1,12; las de noche quedaban oscuras)
# (1.8.7, la persona: «pule el color grading») MEDIDO en el de 15 min de NUESTRA BODA con medir_color.py: el final quedaba
# mas oscuro que la toma (medios 0,394 -> 0,370; 7 planos OSCURO) y 24 % mas gris (DCTL 0,93 + CDL + look). La luz de
# cada momento apunta un poco por encima de su mediana (boda luminosa) y la saturacion base sube a 0,98 (nunca pasa
# de la de camara: lo muy vivo lo sigue calmando el DCTL).
LUZ_MAS = 0.025                   # (1.9.28, 1-dic, la persona: «hay tomas como si tuviera neblina o saturado en caras… que el color no queme los blancos») 0,045 -> 0,025: con mas luz objetivo, las tomas oscuras que no se podian aclarar sin quemar recibian gamma en las sombras (neblina). Antes: (1.9.28: 0,02 -> 0,045, la persona: «colores más bonitos, más vívidos»; el de 1 min
#                                   salia con L* medio 38: oscuro para una boda)
NEGRO_LECHOSO = 0.08              # desde aqui el negro se considera lavado y se limpia (antes 0.05: tocaba de mas)
# (1.9.28, la persona: «tomas como si tuviera neblina»; MEDIDO: el dron de la boda 14-nov trae el negro (p1) en 19-36 de
# 255 —bruma de la camara— y el final seguia en 28-30: con -0,04 no alcanzaba) hasta -0,09 y NUNCA se levantan los negros
DESPLAZO_LIMITES = (-0.09, 0.0)   # cuanto baja unos negros lechosos
NEBLINA_ANCLA = 0.95              # (1.9.28) el blanco que no se mueve al quitar la neblina (cdl_para)
NEBLINA_PENDIENTE_MAX = 1.15      # y lo mas que estira desde ahi hacia abajo
BLANCOS_LIMITES = (0.96, 1.04)    # cuanto mueve cada canal al quitar una dominante
SAT_OBJETIVO = 0.36               # respaldo; lo normal es la saturacion tipica del propio evento (objetivo_de_saturacion)
SAT_OBJETIVO_LIMITES = (0.28, 0.38)
VIVEZA = 1.05                     # (1-dic, la persona: «solo un poco de saturación, sin tantas cosas») +5 % parejo en todas
#                                   las tomas (el guardian cuida caras y quemados). Antes 1,0: (1.9.28, 1-dic: la persona eligio la propuesta «2 NATURAL LIMPIO»: sin viveza ni look) era 1,10; (1.9.28, «saturado en caras»: 1,18 -> 1,10, lo del 26-nov) (26-nov) color un poco más vivo en todas las tomas (1.0 = como de cámara); (1.9.28,
#                                   «colores más bonitos, más vívidos») 1,10 -> 1,18
SAT_TOPE_VIVO = 1.14              # y lo más que puede subir la saturación de una toma (1.9.28: 1,12 -> 1,22 -> 1,14, caras saturadas)
if NODO3 and SIN_COLOR:            # (2-dic) la fuerza de la receta del nodo 3 (ruido.RECETAS_NODO3: suave o fuerte)
    try:
        _rec = _rd_nodo3.receta_nodo3()
        VIVEZA, SAT_TOPE_VIVO = _rec["VIVEZA"], _rec["SAT_TOPE_VIVO"]
        FUERZA_EXPOSICION, PENDIENTE_LIMITES = _rec["FUERZA_EXPOSICION"], _rec["PENDIENTE_LIMITES"]
    except Exception:
        pass
SAT_LIMITES = (1.00, 1.00)       # (1-dic, «sin tantas cosas») ya no se baja por toma: queda VIVEZA parejo. Antes 0,90-1,00: cuanto puede bajar la saturacion de una toma; nunca sube (1.8.7: 0,85 dejaba todo
                                  # gris, -18 % medido; lo muy vivo, LED y flores, ya lo calma el DCTL)
LUZ_OSCURA = 0.30                 # (1.8.7) toma oscura (la fiesta de noche): si la pendiente no puede aclararla (trae
POTENCIA_OSCURA = 0.94            # luces quemadas), la gamma levanta los medios hasta esto sin mover el blanco (1.9.28: 0,88 -> 0,94, levantaba las sombras: neblina)
POTENCIA_MAX = 1.22               # cuanto puede bajar los medios (gamma) una toma sobreexpuesta, sin tocar el blanco
FUERZA_QUEMADA = 0.75             # fuerza de la exposicion cuando la toma viene con las luces reventadas de camara
FUENTE_TITULO, FUENTE_SUB = "Great Vibes", "Montserrat"
ESTILO_SUB = "Regular"            # peso del subtitulo (Light se pierde sobre vestidos blancos)
VELO_TITULO = 0.55                # oscuridad del velo suave detras de los titulos (0 = sin velo)
ORDEN_ACTOS = ["FIESTA", "ROMANTICA", "CEREMONIA", "EPICA"]   # palabra del marcador ACTO -> frase del perfil
WHOOSH = "50 overcrowed"      # parte del nombre del whoosh en el media pool
CARPETAS_MOMENTO = {"MAQUILLAJE": "01 MAQUILLAJE", "IGLESIA": "02 IGLESIA", "FIESTA": "03 FIESTA",
                    "DESCARTADOS": "99 DESCARTADOS"}
# Color y ruido por separado (universal): ruido en el nodo de cada clip, correccion en el nodo PRE-CLIP del
# grupo de color de la version y el LOOK (LUT) en el nodo POST-CLIP. Cada uno se apaga por separado.
DCTL_RUIDO = "MCP/XV_REDUCCION_RUIDO.dctl"
DCTL_COLOR = "MCP/XV_CORRECCION_COLOR.dctl"
DIR_LUT = rutas.DIR_LUT
ACTIVAR_LUT = False               # (1.9.28, 1-dic, propuesta «2 NATURAL LIMPIO» elegida por la persona) sin look: el nodo
                                  # POST-CLIP del grupo queda APAGADO (preparar_grupo); True = el _REC709 de LOOK_REC709
LOOK_REC709 = {"1min": "MCP/XV_1min_CINE_TEAL_ORANGE_REC709.cube", "3min": "MCP/XV_3min_ROMANTICO_CALIDO_REC709.cube",
               "15min": "MCP/XV_15min_FILM_KODAK_REC709.cube", "30min": "MCP/XV_30min_NATURAL_SUAVE_REC709.cube"}
ACTIVAR_SIEMPRE = ["MULTITEXT"]   # titulos de la plantilla que se activan aunque esten apagados (firma)
CORTAR_AL_RITMO = True
ENCOLAR_RENDER = True
EDITABLE = True                   # deja la linea de cada video (.drt) en EVENTO TERMINADO - <evento>/PLANTILLAS DE LOS VIDEOS

EVENTO = globals().get("EVENTO") or None
SOLO = globals().get("SOLO") or None
REHACER = globals().get("REHACER", True)
# (2-dic, la persona: «que continúe donde se quedó exactamente: si ya hizo un armado, pasa al siguiente») cada versión
# que este armado deja lista queda guardada en DaVinci y anotada (motor: armado_en_curso.json, «versiones»); al
# continuar un armado cortado (programa cerrado, DaVinci caído, PC apagada) esas versiones NO se rehacen: sigue la
# siguiente. Solo con «Continuar» (motor._CONTINUA): un armado nuevo las rehace todas.
try:
    import motor as _motor_c
    YA_HECHAS = set((_motor_c.leer_pendiente() or {}).get("versiones") or []) \
        if _motor_c._CONTINUA.get("activo") and not globals().get("DRY_RUN") else set()
except Exception:
    _motor_c, YA_HECHAS = None, set()
DRY_RUN = globals().get("DRY_RUN", False)
NOMBRE_XV = globals().get("NOMBRE_XV") or ""
FRASE = globals().get("FRASE") or ""
FECHA_LUGAR = globals().get("FECHA_LUGAR") or ""
TIPO_EVENTO = (globals().get("TIPO_EVENTO") or "xv").lower()   # xv, boda, bautizo, graduacion, cumpleanos
RUIDO = globals().get("RUIDO")          # intensidad de la reduccion de ruido 0-100 (None = la de ruido.DEFECTO)
# =======================================================================

try:
    resolve
except NameError:  # ejecucion fuera de Resolve
    import DaVinciResolveScript as _dvr
    resolve = _dvr.scriptapp("Resolve")

reporte = {"avisos": [], "versiones": []}


def aviso(msg):
    print("AVISO: " + msg)
    reporte["avisos"].append(msg)


def cargar_perfil(tipo):
    """Perfil del tipo de evento (perfiles_evento.json): titulos, frases y nombres de los momentos."""
    import json
    try:
        with open(rutas.perfiles(), encoding="utf-8") as f:
            perfiles = json.load(f)
    except Exception as ex:
        aviso("No se pudo leer perfiles_evento.json (%s); se usan textos de XV." % ex)
        perfiles = {}
    perfil = perfiles.get(tipo) or perfiles.get("xv") or {}
    perfil.setdefault("prefijo", "XV")
    perfil.setdefault("titulo", "Mis XV años")
    perfil.setdefault("frase", "MIS XV AÑOS")
    perfil.setdefault("momentos", {"MAQUILLAJE": "Maquillaje", "IGLESIA": "Iglesia", "FIESTA": "Fiesta"})
    perfil.setdefault("actos", {"FIESTA": ["¡A celebrar!", ""], "ROMANTICA": ["Un sueño hecho realidad", ""]})
    perfil.setdefault("plantilla", {})
    return perfil


def _mejor_foto(f):
    """(5-dic) Para escoger UNA de una ráfaga: primero la que no tiene los ojos cerrados ni la cara fuera de foco; entre
    esas, la más nítida con un poco más para la que sonríe y mira (_gesto). Antes quedaba la más nítida aunque fuera la
    de los ojos cerrados, y la buena de al lado se iba por «repetida»."""
    m = f.get("mirada") or {}
    am = _am()
    return (0 if am.ojos_cerrados(f) or (m.get("borrosa") and am.cara_manda(f, m)) else 1,
            (f.get("nitidez") or 0.0) * max(_gesto(f), 0.5))


# (14-dic) la misma ráfaga: dHash parecida, a menos de RAFAGA_S y CLIP casi igual. MEDIDO en la boda 14-nov: ráfagas de
# verdad CLIP 0,93-1,0 a 0-27 s; distintas que se juntaban, papá/mamá 0,82, sola/con el novio 0,79, beso/velo 0,91,
# brindis/baile a 360 s
RAFAGA_DHASH = 10
RAFAGA_S = 90.0
RAFAGA_CLIP = 0.92


def _copia_foto(a, b):
    """(mejora 216) La misma foto en dos archivos: la misma hora al segundo, la misma huella (dHash a 2 o menos) y la
    misma forma (mejora 228: también en OTRO tamaño, la de redes y la original)."""
    if not _mejora(216) or a is b:
        return False
    h, k = a.get("dhash"), b.get("dhash")
    if not h or not k or (int(h, 16) ^ int(k, 16)).bit_count() > 2:
        return False
    s = _segundos_entre(a.get("hora"), b.get("hora"))
    if s is None or s > 1:
        return False
    ma, mb = _medidas_foto(a), _medidas_foto(b)
    if ma and mb:
        if ma != mb and not _mejora(228):
            return False
        if abs(ma[0] / float(ma[1]) - mb[0] / float(mb[1])) > 0.01 * ma[0] / float(ma[1]):
            return False
    return True


_MEDIDAS_FOTO, _RETOCADA = {}, {}
EDITORES_FOTO = ("lightroom", "photoshop", "capture one", "luminar", "dxo", "affinity", "darktable", "rawtherapee",
                 "on1", "snapseed", "vsco", "retouch4me", "evoto", "imagenomic", "aftershoot")


def _medidas_foto(f):
    """(ancho, alto) de la foto (el análisis no las guarda: se leen de la cabecera, sin abrir la imagen) o None."""
    r = f.get("ruta")
    if f.get("ancho") and f.get("alto"):
        return int(f["ancho"]), int(f["alto"])
    if r not in _MEDIDAS_FOTO:
        try:
            from PIL import Image
            with Image.open(r) as im:
                _MEDIDAS_FOTO[r] = im.size
        except Exception:
            _MEDIDAS_FOTO[r] = None
    return _MEDIDAS_FOTO[r]


def _retocada(f):
    """(mejora 217) La foto pasó por un programa de retoque (EXIF «Software»: Lightroom, Photoshop, DxO...)."""
    r = f.get("ruta")
    if r not in _RETOCADA:
        sw = ""
        try:
            from PIL import Image
            with Image.open(r) as im:
                sw = str(im.getexif().get(0x0131) or "")
        except Exception:
            pass
        _RETOCADA[r] = any(e in sw.lower() for e in EDITORES_FOTO) and _mejora(217)
    return _RETOCADA[r]


FOTO_REDES_MP = 2.0           # (mejora 227) una foto sin cámara en el EXIF y de menos megapíxeles que esto


def _foto_de_redes(f):
    """(14-dic, mejora 227 de las 200) Captura de pantalla o foto pasada por WhatsApp / redes: sin cámara en el EXIF y
    pequeña (WhatsApp las deja en 1600 px de lado: 1,9 MP). En pantalla grande se ven blandas: fuera, con su porqué."""
    if not _mejora(227) or f.get("camara") or f.get("tipo") != "foto":
        return None
    m = _medidas_foto(f)
    if m and m[0] * m[1] < FOTO_REDES_MP * 1e6:
        return "captura o foto de WhatsApp (%d x %d, sin cámara)" % m
    return None


def _calidad_copia(f):
    """De dos copias de la misma foto gana la retocada (217), luego la más grande en píxeles (228) y luego el archivo
    más pesado (menos comprimido, 216)."""
    m = _medidas_foto(f) or (0, 0)
    return (_retocada(f), m[0] * m[1], _peso_archivo(f))


def _peso_archivo(f):
    try:
        return os.path.getsize(f["ruta"])
    except OSError:
        return 0


def _segundos_entre(a, b):
    """Segundos entre dos horas (datetime o texto ISO), o None."""
    try:
        a = datetime.datetime.fromisoformat(a) if isinstance(a, str) else a
        b = datetime.datetime.fromisoformat(b) if isinstance(b, str) else b
        return abs((a - b).total_seconds())
    except Exception:
        return None


def _am():
    """(14-dic) analizar_material (la regla de las fotos: ojos de la cara que manda, luz de la cara), una vez."""
    if "m" not in _AM:
        _AM["m"] = _modulo("analizar_material")
    return _AM["m"]


_AM = {}


def _gesto(f):
    """(1.6.0) La mirada de una foto (la vio la IA en el analisis, cache «mirada»): 0 con los ojos cerrados; un poco mas
    si sonrie y mira a la camara; 1 si no se sabe. (14-dic) los ojos cerrados de una cara chica del fondo no cuentan."""
    m = f.get("mirada") or {}
    if _am().ojos_cerrados(f):
        return 0.0
    return 1.0 + 0.15 * bool(m.get("sonrie") or m.get("rie")) + 0.05 * bool(m.get("mira"))


# (1.8.2, la persona: «aplica todo») el ruido medido (ruido_tomas, ya medido al analizar) como preferencia SUAVE:
# entre dos tomas parecidas entra la limpia. Nunca descarta: ruido alto x0,94, muy alto x0,86.
PESO_RUIDO = {4: 0.94, 5: 0.86}
_RUIDO_PLAN = {}


def _peso_ruido(v):
    if v.get("tipo") == "foto":
        return 1.0
    if "medidas" not in _RUIDO_PLAN:
        try:
            rt, rdm = _modulo("ruido_tomas"), _modulo("ruido")
            _RUIDO_PLAN.update(medidas=rt.leer_cache(), clave=rt._clave, nivel=rdm.nivel_base)
        except Exception:
            _RUIDO_PLAN["medidas"] = None
    if not _RUIDO_PLAN.get("medidas"):
        return 1.0
    try:
        medida = _RUIDO_PLAN["medidas"].get(_RUIDO_PLAN["clave"](v["ruta"]))
        return PESO_RUIDO.get(_RUIDO_PLAN["nivel"](medida), 1.0) if isinstance(medida, dict) else 1.0
    except Exception:
        return 1.0


def _modulo(nombre):
    ruta = rutas.codigo(nombre + ".py")
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ utilidades
def restar(intervalos, quitar):
    res = [tuple(x) for x in intervalos]
    for qa, qb in quitar:
        nuevo = []
        for a, b in res:
            if qb <= a or qa >= b:
                nuevo.append((a, b))
            else:
                if qa > a:
                    nuevo.append((a, qa))
                if qb < b:
                    nuevo.append((qb, b))
        res = nuevo
    return [(a, b) for a, b in res if b - a > 0.05]


def espaciadas(lista, n, desfase=0.5):
    if n <= 0 or not lista:
        return []
    if n >= len(lista):
        return list(lista)
    paso = len(lista) / float(n)
    idx, vistos = [], set()
    for i in range(n):
        j = min(len(lista) - 1, int((i + desfase) * paso))
        while j in vistos and j + 1 < len(lista):
            j += 1
        vistos.add(j)
        idx.append(j)
    return [lista[j] for j in sorted(idx)]


def _min_seg(s):
    """«4:05» (minutos:segundos) para decir cuanto video hay."""
    return "%d:%02d" % (int(s) // 60, int(s) % 60)


def _seg_corto(s):
    """«4 s», «2,5 s» o «1:20» para decir cuánto dura un pedazo."""
    if s >= 60:
        return _min_seg(s)
    return ("%.1f" % s).replace(".", ",").replace(",0", "") + " s"


def _hora(it, desplazamiento=0.0):
    return datetime.datetime.fromisoformat(it["hora"]) + datetime.timedelta(seconds=desplazamiento)


# ------------------------------------------------------------------ plan (sin tocar Resolve)
# Los pasos de cada momento, en el orden en que pasan. Cada paso: las etiquetas (de la IA de vista) que lo muestran.
HISTORIA = {
    "xv": {"MAQUILLAJE": [("maquillaje", "peinado"), ("vestido", "zapatos"), ("festejada",)],
           "IGLESIA": [("entrada", "cortejo"), ("altar", "sacerdote", "votos"), ("familia", "grupo")],
           "FIESTA": [("entrada",), ("primer_baile",), ("brindis",), ("pastel",), ("baile", "dj"), ("familia", "grupo", "risas")]},
    "boda": {"MAQUILLAJE": [("maquillaje", "peinado"), ("vestido", "traje"), ("anillos", "zapatos", "detalle")],
             "IGLESIA": [("entrada", "cortejo"), ("votos", "altar", "sacerdote"), ("anillos",), ("beso",), ("familia", "grupo")],
             "FIESTA": [("entrada",), ("primer_baile",), ("brindis",), ("pastel",), ("baile", "dj"), ("familia", "grupo", "risas")]},
    "bautizo": {"MAQUILLAJE": [("vestido", "traje", "detalle"), ("familia",)],
                "IGLESIA": [("entrada",), ("altar", "sacerdote"), ("familia", "grupo")],
                "FIESTA": [("mesa", "comida"), ("pastel",), ("niños", "risas"), ("familia", "grupo")]},
}
HISTORIA["graduacion"] = HISTORIA["cumpleanos"] = HISTORIA["xv"]


_DECO = {}


_POSADO = {}


def _es_posado(v):
    """(7-dic) La toma es gente POSANDO para la foto (analizar_material.es_posado: lo dice la escena que vio la IA). VISTO
    en la boda 27-nov: la sesión de fotos con la familia (emoción de caras ~0,87, los votos ~0,4) se llevaba el plano final
    del de 30 min y un tercio del tráiler de 3 min. Se mira una vez por toma."""
    clave = v.get("ruta") or id(v)
    if clave not in _POSADO:
        if "f" not in _POSADO:
            try:
                _POSADO["f"] = _modulo("analizar_material").es_posado
            except Exception:
                _POSADO["f"] = lambda _v: False
        try:
            _POSADO[clave] = bool(_POSADO["f"](v))
        except Exception:
            _POSADO[clave] = False
    return _POSADO[clave]


# (8-dic noche, mejora 31, VISTO con la nota del plan del 1 min de la boda 27-nov: 9 de los 20 planos de la fiesta eran
# discursos en la mesa —tomas largas, quietas, con los novios de frente—; en un tráiler con música no se oyen) un
# DISCURSO (lo dice la IA: accion «hablan», o el texto de la escena) llena como mucho TOPE_DISCURSO de la FIESTA de
# 1 y 3 min y pesa PESO_DISCURSO, igual que los posados. En 15/30 son momentos en vivo con su voz: sin tope.
TOPE_DISCURSO = 0.2
PESO_DISCURSO = 0.5
_DISCURSO = {}
_DISCURSO_RE = re.compile(r"discurso|micr[oó]fono|unas palabras|lee un|leen un|habla frente|habla ante|hablan frente",
                          re.I)


def _es_discurso(v):
    clave = v.get("ruta") or id(v)
    if clave not in _DISCURSO:
        ia = v.get("ia") or {}
        det = ia.get("detalle") or {}
        try:
            import mejoras
            ok = mejoras.activa(31)
        except Exception:
            ok = True
        if not ok or v.get("tipo") != "video":
            _DISCURSO[clave] = False
        elif det.get("accion"):
            _DISCURSO[clave] = det["accion"] == "hablan"
        else:
            _DISCURSO[clave] = bool(_DISCURSO_RE.search(str(ia.get("escena") or "") + " " + str(det.get("que_pasa") or "")))
    return _DISCURSO[clave]


def _revelado(f):
    """(2020) (luz, saturación) de una foto (su firma de color) o None."""
    c = f.get("color") or []
    c = c[0] if c and isinstance(c[0], (list, tuple)) else c
    try:
        return float(c[0]), float(c[2])
    except (IndexError, TypeError, ValueError):
        return None


def _intro_mismo_revelado(sel, resto):
    """(15-dic, mejora 2020: la 756 de las 1000, «fotos de la intro con el mismo revelado»; MEDIDO en el 1 min de la
    boda 14-nov: saturación 0,22-0,47 y luz 0,33-0,53 entre las 8 —una del Lightroom entre las de cámara—) La foto de la
    intro cuya luz o saturación se aleja de la mediana de las 8 más de INTRO_REVELADO pasa a la que más se parece de las
    que quedan (misma forma, la más cercana en la hora entre las que caen dentro). Devuelve la lista nueva."""
    med = [_revelado(f) for f in sel]
    vals = [m for m in med if m]
    if len(vals) < 4 or not resto:
        return sel
    ml = sorted(m[0] for m in vals)[len(vals) // 2]
    ms = sorted(m[1] for m in vals)[len(vals) // 2]

    def lejos(m):
        return m is None or abs(m[0] - ml) > INTRO_REVELADO[1] or abs(m[1] - ms) > INTRO_REVELADO[0]
    sel, libres = list(sel), list(resto)
    for i, f in enumerate(sel):
        if not lejos(_revelado(f)):
            continue
        buenas = [g for g in libres if not lejos(_revelado(g)) and g.get("horizontal") == f.get("horizontal")]
        if not buenas:
            continue
        try:
            g = min(buenas, key=lambda g_: abs((_hora(g_) - _hora(f)).total_seconds()))
        except Exception:
            g = buenas[0]
        sel[i] = g
        libres.remove(g)
    return sel


def _clase_toma(v):
    """«posado», «discurso» o None: las clases de toma de la ceremonia y la fiesta que tienen tope."""
    if not v or v.get("tipo") != "video":
        return None
    if _es_posado(v):
        return "posado"
    if v.get("momento") == "FIESTA" and _es_discurso(v):
        return "discurso"
    return None


def _clase_pieza(p):
    it = p.get("item") or {}
    if p.get("tipo") == "foto" or (p.get("momento") or it.get("momento")) not in MOMENTOS_GENTE:
        return None
    return _clase_toma(it)


def _topes_clase(n, largo):
    return {"posado": int(math.ceil(n * TOPE_POSADO)), "discurso": n if largo else int(math.ceil(n * TOPE_DISCURSO))}


def _es_decoracion(v):
    """(6-dic) La toma es de decoración sin gente (analizar_material.es_decoracion: la misma cuenta del reparto del día).
    El módulo se carga UNA vez (_modulo lo vuelve a ejecutar entero en cada llamada: el plan tardaba minutos) y cada
    toma se mira una vez."""
    clave = v.get("ruta") or id(v)
    if clave not in _DECO:
        if "f" not in _DECO:
            try:
                _DECO["f"] = _modulo("analizar_material").es_decoracion
            except Exception:
                _DECO["f"] = lambda _v: False
        try:
            _DECO[clave] = bool(_DECO["f"](v))
        except Exception:
            _DECO[clave] = False
    return _DECO[clave]


def _lo_que_muestra(v):
    """Etiquetas de la toma: las de la primera vista y los momentos clave de sus cuadros buenos."""
    ia = v.get("ia") or {}
    et = set(ia.get("etiquetas") or [])
    for x in ia.get("instantes") or []:
        if len(x) > 2 and x[2] is not False:
            et.update(x[1] or [])
    return et


def factor_planos():
    """(18-nov, la persona: «que exista un slider para decir cuántas tomas, ya que hay muchas tomas y estresa») estado
    tomas_ritmo 0-100 (50 = como siempre): 0 = pocas tomas (planos hasta 2 veces mas largos), 100 = muchas (30 % mas
    cortos como mucho: mas cortos se vuelve un parpadeo). Multiplica el largo de cada plano; los cortes siguen al ritmo."""
    try:
        v = float(_modulo("motor").leer_estado().get("tomas_ritmo", 50))
    except Exception:
        return 1.0
    v = max(0.0, min(100.0, v))
    return 1.0 + (50.0 - v) / 50.0 if v < 50 else 1.0 - 0.3 * (v - 50.0) / 50.0


def id_plano(p):
    """Como se reconoce un plano entre el plan que se ve y el que se arma: archivo y segundo de la toma."""
    return "%s@%.1f" % ((p.get("item") or {}).get("nombre", ""), float(p.get("ini") or 0.0))


def aplicar_orden(zonas, clave, fps):
    """(18-nov, la persona: «que pueda mover el orden de las tomas para hacer la corrección del video de una vez») El
    orden que la persona arrastro en «Qué entra al video» (estado orden_planos[clave] = [id_plano...]): cada HUECO del
    plan conserva su duracion y su corte a la musica y recibe la toma que la persona puso en esa posicion; las que no
    estan en su lista siguen en su orden. Devuelve cuantos planos cambiaron de lugar."""
    try:
        orden = (_modulo("motor").leer_estado().get("orden_planos") or {}).get(clave) or []
    except Exception:
        orden = []
    if not orden:
        return 0
    huecos = [(zi, pi) for zi, z in enumerate(zonas) for pi, p in enumerate(z[3]) if p.get("tipo") != "foto"]
    piezas = [zonas[zi][3][pi] for zi, pi in huecos]
    por_id = {}
    for p in piezas:
        por_id.setdefault(id_plano(p), []).append(p)
    nueva, usadas = [], set()
    for i in orden:
        if por_id.get(i):
            p = por_id[i].pop(0)
            nueva.append(p)
            usadas.add(id(p))
    nueva += [p for p in piezas if id(p) not in usadas]
    movidos = 0
    for (zi, pi), contenido in zip(huecos, nueva):
        viejo = zonas[zi][3][pi]
        if contenido is viejo:
            continue
        p = dict(contenido)
        p["dur_f"] = viejo["dur_f"]                     # el hueco manda: duracion y corte a la musica
        dur_toma = float((p.get("item") or {}).get("dur") or 0.0)
        hace_falta = p["dur_f"] * float(p.get("vel") or 1.0) / float(fps)
        if dur_toma > 0:
            p["ini"] = max(0.0, min(float(p.get("ini") or 0.0), dur_toma - hace_falta))
        zonas[zi][3][pi] = p
        movidos += 1
    return movidos


def emo_suave(items):
    """(mejora 44, «emoción con más de un cuadro») La emoción de las caras de cada 2 s (ia_tomas «emo», HSEmotion) pasa
    por una mediana de 3: una mueca de un cuadro ya no cuenta como risa, y lo que dura 4 s o más queda igual. Se hace al
    leer, sobre lo ya analizado (nada se vuelve a analizar), una sola vez por toma («emo_suave»)."""
    if not _mejora(44):
        return 0
    n = 0
    for it in items:
        t = it.get("ia_tomas") if isinstance(it, dict) else None
        if not isinstance(t, dict) or t.get("emo_suave"):
            continue
        e = [float(x or 0.0) for x in t.get("emo") or []]
        if len(e) >= 3:
            # en las puntas (2 valores) el menor: una mueca del primer o último cuadro tampoco cuenta
            t["emo"] = [round(sorted(e[max(0, k - 1):k + 2])[(len(e[max(0, k - 1):k + 2]) - 1) // 2], 3)
                        for k in range(len(e))]
            n += 1
        t["emo_suave"] = True
    return n


def _ritmo_a_pantalla(ver, ritmo):
    """(17-dic, mejora 2344) «ritmo <sufijo> | {json}»: la canción de esta versión (golpes, compases, partes) para
    la banda «La música» de la pantalla de trabajo (Ventana._evento_trabajo)."""
    try:
        dato = getattr(ritmo, "ULTIMO", {}).get("pantalla")
        if dato and _mejora(2344):
            print("ritmo %s | %s" % (ver["sufijo"], json.dumps(dato, ensure_ascii=False, separators=(",", ":"))))
    except Exception:
        pass


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


_NP_MOD = []


def _nota_plan_mod():
    """nota_plan cargado UNA vez (16-dic: _modulo() lo volvía a ejecutar por cada momento clave de cada toma)."""
    if not _NP_MOD:
        _NP_MOD.append(_modulo("nota_plan"))
    return _NP_MOD[0]


_GEL_INDICE = {}
_EST_MOD = []        # (16-dic) el módulo del estabilizador UNA vez: _modulo() lo carga de nuevo en cada llamada y con él
                     # se perdía lo leído; aquí se llama por cada toma y releía los 12 MB de estabilizar.json cada vez
                     # (MEDIDO: el plan de 1 min pasaba de 9 s a más de 45 s, un armado entero se arrastraba)


def _gel_medido(v):
    """(mejora 2009) [(a, b, gel o None, antes)] de los planos de esta toma que el estabilizador ya midió
    (estabilizar.json: clave «archivo|tamaño|ini|dur», con «gel» desde la mejora 1496). [] si no hay nada o no se lee."""
    try:
        if not _EST_MOD:
            _EST_MOD.append(_modulo("estabilizar"))
        datos = _EST_MOD[0]._leer_guardado()
        pre = "%s|%d" % (os.path.basename(v["ruta"]), os.path.getsize(v["ruta"]))
    except Exception:
        return []
    if _GEL_INDICE.get("id") != (id(datos), len(datos)):
        idx = {}
        for k, c in datos.items():
            if isinstance(c, dict) and isinstance(c.get("gel", c.get("antes")), (int, float)):
                partes = k.rsplit("|", 2)
                try:
                    a, d = float(partes[1]), float(partes[2])
                except (IndexError, ValueError):
                    continue
                g = float(c["gel"]) if isinstance(c.get("gel"), (int, float)) else None
                idx.setdefault(partes[0], []).append((a, a + d, g, float(c.get("antes") or 0.0)))
        _GEL_INDICE.clear()
        _GEL_INDICE.update({"id": (id(datos), len(datos)), "idx": idx})
    return _GEL_INDICE["idx"].get(pre, [])


def _gelatina(v, n):
    """(16-dic, mejora 2009, la persona: «sale todo gelatinoso, tambalea») Los medios segundos de la toma con gelatina
    del obturador: lo medido por el estabilizador manda (gel >= GEL_MALO; medido bajo, aunque tiemble, no); sin medir,
    en una toma de 4K, el temblor del análisis >= GEL_TEMBLOR_4K. set() con la mejora apagada."""
    if v.get("tipo") != "video" or not _mejora(2009):
        return set()
    medido = {}
    cuatro_k = max(float(v.get("ancho") or 0), float(v.get("alto") or 0)) >= GEL_ANCHO_4K
    for a, b, g, antes in _gel_medido(v):
        if g is None:                            # medido antes de la 1496: lo estima su temblor «antes» (solo en 4K)
            if not cuatro_k:
                continue
            g = GEL_ANTES[0] + GEL_ANTES[1] * antes
        for i in range(max(0, int(a / PASO_CALIDAD)), min(n, int(math.ceil(b / PASO_CALIDAD)))):
            medido[i] = max(medido.get(i, 0.0), g)
    tem = v.get("temblor") or []
    return {i for i in range(n) if (medido[i] >= GEL_MALO if i in medido
                                    else cuatro_k and i < len(tem) and isinstance(tem[i], (int, float))
                                    and tem[i] >= GEL_TEMBLOR_4K)}


def _coreo_rescatable(v):
    """(18-dic, mejora 2373; VISTO en el XV 13-dic: la 019, la festejada y una dama bailando en la pista —49 s, de noche
    con luces de escenario—, quedaba fuera por «accidental» con el detalle de la 12B diciendo «sirve», veredicto
    «recortar» y 9 de 12 cuadros «bien») Una coreografía (la IA ve vals, baile sorpresa o primer baile, y bailan) que la
    IA no da por mala y ve «bien» en al menos la mitad de sus cuadros no es un accidente: entra con lo que se ve bien
    (y en vivo lo malo se tapa)."""
    d = ((v or {}).get("ia") or {}).get("detalle") or {}
    if not _mejora(2373) or str(d.get("clave") or "").lower() not in COREO_CLAVES or d.get("accion") not in (None, "bailan"):
        return False
    if d.get("veredicto") == "mala" or d.get("mala") or d.get("sirve") is False:
        return False
    cu = [c for c in d.get("cuadros") or [] if isinstance(c, (list, tuple)) and len(c) > 1]
    return len(cu) >= 3 and sum(1 for c in cu if c[1] == "bien") >= 0.5 * len(cu)


def _detalle_bueno(v):
    """(mejora 2006; MEDIDO por el análisis: los anillos en su caja —VIDEO 004, boda 14-nov— y los zapatos con el cojín
    de los anillos —FX30-2850, boda 5-dic— quedaban «accidentales» con el detalle de la 12B dándolos por «buena» con 6
    de 6 cuadros «bien») El detalle de la IA local (ia.detalle) da la toma por buena con al menos DETALLE_BUENO_PARTE de
    sus cuadros «bien»: no es un accidente aunque su nitidez medida sea baja (un detalle con el fondo desenfocado). Lo
    malo de la toma sigue quedando fuera tramo a tramo."""
    d = ((v or {}).get("ia") or {}).get("detalle") or {}
    if d.get("veredicto") != "buena" or d.get("mala") or d.get("sirve") is False:
        return False
    cu = [c for c in d.get("cuadros") or [] if isinstance(c, (list, tuple)) and len(c) > 1]
    return len(cu) >= 3 and sum(1 for c in cu if c[1] == "bien") >= DETALLE_BUENO_PARTE * len(cu) and _mejora(2006)


def _lenta_grabada(v):
    """(mejora 2002) La toma YA es cámara lenta grabada (el análisis la marca «lenta_grabada», mejora 1817: capture.fps
    mayor que los c/s del archivo): ni Speed Warp, ni lento natural, ni speed ramp encima (se vería dos veces lenta)."""
    return bool((v or {}).get("lenta_grabada")) and _mejora(2002)


def decisiones(items):
    """(18-nov, «Qué entra al video» de Material) Lo que la persona decidio a mano manda sobre el analisis: las tomas
    de «No la uses» (estado tomas_no) quedan fuera y las de «Úsala de todos modos» (tomas_si) vuelven a entrar aunque
    el analisis las hubiera descartado enteras (sus tramos malos siguen sin usarse)."""
    try:
        emo_suave(items)
    except Exception:
        pass
    # (1.9.10, VISTO al probar una plantilla) un análisis guardado antes de la regla «plantilla ≠ material» aún trae
    # el video de una plantilla como toma: no entra en NINGÚN armado (tráilers y plantillas pasan por aquí)
    try:
        items = [i for i in items if not (i.get("ruta") and rutas.es_video_de_plantilla(i["ruta"]))]
    except Exception:
        pass
    try:
        est = _modulo("motor").leer_estado()
        no = {str(n).upper() for n in est.get("tomas_no") or []}
        si = {str(n).upper() for n in est.get("tomas_si") or []}
    except Exception:
        return items
    if not (no or si):
        return items
    out = []
    for i in items:
        n = str(i.get("nombre", "")).upper()
        if n in no:
            i = dict(i, descartar=True, a_mano="no")
        elif n in si:
            i = dict(i, descartar=False, forzada=True, a_mano="si")
        out.append(i)
    return out


PREPARATIVOS_VISTOS = r"maquill|peina|peinad|vistiendo|se viste|se pone el vestido"
# (1.9.1, la persona: «en los videos largos hazlo mejor»; XV 2026-11-15: «La festejada se arregla el vestido» a las
# 16:16, entre el discurso y el canto, la regla la mandaba a los preparativos y el capitulo de MAQUILLAJE salia con esa
# toma 76 veces en el de 15 min y 121 en el de 30) arreglarse o ajustarse el vestido tambien pasa en la fiesta: esas
# palabras solo cuentan si la hora no deja la toma en medio de otro momento (tomas de un mismo momento antes Y despues,
# a menos de ENTRE_MIN)
PREPARATIVOS_DUDOSOS = r"arregl|ajust|revisa su vestido"
ENTRE_MIN = 20
RODEADA_MIN = 10            # (9-dic) Planificador._rodeada_en_su_camara: las tomas de la misma cámara a menos de esto
RODEADA_TOMAS = 3           # y cuántas se miran a cada lado


def _sin_acentos(t):
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _cuadro_huella(h, t):
    """La fila de (tiempos, matriz) de unas huellas más cercana al segundo t, o None."""
    if not h or not h[0]:
        return None
    tiempos, m = h
    paso = (tiempos[-1] - tiempos[0]) / (len(tiempos) - 1) if len(tiempos) > 1 else 0.0
    j = int(round((t - tiempos[0]) / paso)) if paso > 0 else 0
    return m[max(0, min(len(tiempos) - 1, j))]


class Planificador:
    dice = None                   # (2-dic, Plotline) huella de CLIP de lo que se dice bajo la pieza que se busca

    def __init__(self, items, fps):
        self.fps = fps
        # videos verticales (celular parado) no entran al montaje 16:9; quedan clasificados en el media pool
        validos = [i for i in items if i["tipo"] != "foto" and not i.get("descartar")]
        horizontales = [i for i in validos if i.get("horizontal", True)]
        utiles_h = sum(max(0.0, i.get("dur", 0) - sum(b - a for a, b in i.get("oscuros") or [])) for i in horizontales)
        verticales = USAR_VIDEOS_VERTICALES or len(horizontales) < 3 or utiles_h < 45
        n_vert = len(validos) - len(horizontales)
        fotos = [i for i in items if i["tipo"] == "foto" and not i.get("descartar")]
        if VERTICAL:                                     # 9:16: lo grabado en vertical
            # (19-nov, la persona: «testea con tomas aéreas de dron... si es vertical, vertical») y el dron, recortado
            # al centro: un vuelo 4K llena el 9:16 de sobra (1215 x 2160) y el paisaje aguanta el recorte;
            # (1.9.1) y lo horizontal, por la franja de lo importante (pesa menos: peso_formato)
            self.vids = [i for i in validos if (not i.get("horizontal", True) or i["tipo"] == "dron"
                                                or HORIZONTAL_EN_VERTICAL) and not i.get("ladeada")]   # (26-nov) acostadas: solo en 16:9
            fotos_v = [i for i in fotos if not i.get("horizontal", True)]
            if len(fotos_v) > len(INTRO_CORTES):         # alcanzan para la intro y el final
                fotos = fotos_v
            elif fotos:
                print("Hay %d fotos verticales: la intro se completa con fotos horizontales recortadas." % len(fotos_v))
        else:
            self.vids = validos if verticales else horizontales
            if n_vert and not verticales:
                print("%d video%s fuera del montaje (%s en el media pool)."
                      % (n_vert, " vertical queda" if n_vert == 1 else "s verticales quedan", "esta" if n_vert == 1 else "estan"))
            elif n_vert and not USAR_VIDEOS_VERTICALES:  # casi todo es de celular parado: mejor recortado que en negro
                print("Hay pocos videos horizontales: se usan tambien los %d verticales (llenando el cuadro)." % n_vert)
            elif n_vert:
                print("%d video%s entra%s tambien al montaje, llenando el cuadro."
                      % (n_vert, " vertical" if n_vert == 1 else "s verticales", "" if n_vert == 1 else "n"))
            fotos_h = [i for i in fotos if i.get("horizontal", True)]
            if len(fotos_h) > len(INTRO_CORTES) or not fotos:
                fotos = fotos_h
            else:                                        # casi todas las fotos son verticales: sin ellas no hay intro
                print("Hay %d fotos horizontales: la intro se completa con fotos verticales recortadas." % len(fotos_h))
        # (1.8.7, NUESTRA BODA: la camara C puesta en hora por el sonido dejo «una joven con corona se maquilla» en
        # medio de la iglesia) el orden del dia gana a la IA por la hora; pero si la IA VIO preparativos claros (se
        # maquilla, la peinan, se viste) la toma es de los preparativos. (1.9.1) Si solo se arregla o ajusta el
        # vestido, cuenta solo si la hora no la deja en medio de otro momento; y lo que un armado anterior ya habia
        # pasado asi a preparativos (queda guardado en el analisis) vuelve a su momento
        rodeadas = []
        for i in validos + fotos:
            ia = i.get("ia") or {}
            if i.get("tramos") or ia.get("momento") != "MAQUILLAJE":
                continue
            escena = _sin_acentos(ia.get("escena") or "")
            clara = bool(re.search(PREPARATIVOS_VISTOS, escena))
            if not clara and i.get("por") == "ia (preparativos que se ven)":
                m = self._momento_vecinas(i, validos)
                if m and m != "MAQUILLAJE":
                    i["momento"], i["por"] = m, "ia (orden del dia)"
                continue
            if i.get("momento") != "MAQUILLAJE" and (clara or (re.search(PREPARATIVOS_DUDOSOS, escena)
                                                              and not self._momento_vecinas(i, validos))):
                if clara and self._rodeada_en_su_camara(i, validos):
                    rodeadas.append(i)           # (9-dic) su misma cámara grabó ESE momento justo antes y después
                    continue
                i["momento"], i["por"] = "MAQUILLAJE", "ia (preparativos que se ven)"
        if rodeadas:
            print("%d toma%s que la IA leyó como preparativos se queda%s en su momento (su cámara grabó ese momento "
                  "justo antes y después): %s." % (
                      len(rodeadas), "" if len(rodeadas) == 1 else "s", "" if len(rodeadas) == 1 else "n",
                      ", ".join("%s en %s" % (os.path.basename(x.get("ruta") or x.get("nombre") or "")[:22].strip(),
                                              x.get("momento")) for x in rodeadas[:4])))
        # (1.8.7, NUESTRA BODA: la recepcion en casa, el pastel y el primer baile —la IA vio «fiesta» en 25 tomas—
        # quedaron como IGLESIA por el orden del dia y el capitulo de la ceremonia tenia 8 min del mismo cuarto)
        # Cuando TERMINA la ceremonia (la ultima toma de video que la IA vio como iglesia, con 10 min de margen), lo que
        # quedo como IGLESIA y la IA no vio como iglesia es la celebracion
        igl = [i for i in validos if i.get("momento") == "IGLESIA" and (i.get("ia") or {}).get("momento") == "IGLESIA"]
        if igl:
            fin_igl = max(_hora(i, i.get("dur", 0)) for i in igl) + datetime.timedelta(minutes=10)
            for i in validos + fotos:
                if i.get("momento") == "IGLESIA" and (i.get("ia") or {}).get("momento") != "IGLESIA" and \
                        not i.get("tramos") and _hora(i) > fin_igl:
                    i["momento"], i["por"] = "FIESTA", "ia (despues de la ceremonia)"
        # (3-dic, la persona: «colocas maquillando a la novia y simplemente está parada») el CONTEXTO: una toma suelta
        # cuyo momento no es el de las de justo antes Y justo después (por la hora, de cualquier cámara) toma el de
        # ellas si su propia IA no dice otra cosa (lo que la IA vio claro —preparativos, después de la ceremonia— manda)
        cambios = []                                     # todas miran el orden de antes (no se encadenan)
        for i in validos:
            if i.get("tramos") or str(i.get("por") or "").startswith("ia (") or not i.get("momento"):
                continue
            m = self._momento_vecinas(i, validos)
            if m and m != i["momento"] and (i.get("ia") or {}).get("momento") in (None, "", "OTRO", m):
                cambios.append((i, m))
        for i, m in cambios:
            i["momento"], i["por"] = m, "contexto (las de antes y después)"
        cambiadas = len(cambios)
        if cambiadas:
            print("Contexto: %d toma%s suelta%s pasa%s al momento de las de antes y después."
                  % (cambiadas, "" if cambiadas == 1 else "s", "" if cambiadas == 1 else "s", "" if cambiadas == 1 else "n"))
        self.fotos_fuera = {}         # (5-dic) ruta -> por que esa foto no entra (veredicto_foto)
        self.fotos_todas = fotos
        self.fotos = self._juzgar_fotos(fotos)
        self.usados = {}
        self.usos = {}                # (1.8.7) ruta -> planos de esa toma en la version (tope MAX_USOS_TOMA)
        self.escenas = []             # (1.8.7) [(toma, huella)] de cada plano puesto (tope MAX_USOS_ESCENA por escena)
        self.fotos_usadas = set()
        self._pref = {}
        self._emo = {}
        self._vistas = {}
        self._motivos = {}           # (3-dic) ruta -> Counter de motivos de lo malo (veredicto)
        self._mapas = {}             # (5-dic) ruta -> el motivo de cada medio segundo («» = bueno): mapa_toma
        self._por_detalle = set()     # (mejora 2006) rutas que entran por el detalle «bueno» de la IA local (vista)
        self._detalle_acc = set()     # (mejora 2006) ...de ellas, las que eran accidentales (capacidad_f, _distinto)
        self._clip = self.__dict__.get("_clip")   # (30-nov) huellas de CLIP por toma (ia_tomas.leer_huellas), al
        #                                            primer uso (14-dic: las ráfagas de fotos ya pudieron leerlas)
        self.puestos_clip = []        # (30-nov) [(ruta, huella)] de cada plano puesto: lo mismo desde otra camara
        self.de_otra_version = {}     # (mejora 347) ruta -> [(a, b)] de lo que salió en otra versión corta
        self.sin_cabina = False       # (20-dic, mejora 2377) en 1 y 3 min la cabina de fotos queda fuera (poner_sin_cabina)
        self.estorbo_duro = False     # (16-nov) en 1 y 3 min el estorbo tambien queda fuera (poner_estorbo_duro)
        self._firmas = {}
        self._mismos = {}             # (5-dic) mismo_encuadre ya resuelto por par de rutas
        self._refs = self._enfoque_tipico(self.vids)
        self._ref_evento = self._enfoque_evento(self.vids)
        # videos grabados por accidente (camara colgando, desenfocada, apuntando al piso): no entran al montaje
        # (14-dic, VISTO en la boda 14-nov: 6 de los 13 «accidentales» eran los anillos en su caja —001 con 12 s buenos
        # seguidos—, el vestido colgado y el letrero LOVE: detalles sin caras con poca parte buena, pero perfecta) con un
        # tramo bueno seguido de TRAMO_BUENO_S no es un accidente: lo malo ya queda fuera tramo a tramo
        accidentes = [v for v in self.vids if not v.get("forzada") and (v.get("vista") or {}).get("nit") and self.parte_buena(v) < (
            ACCIDENTAL_SIN_CARAS if v["tipo"] == "video" and v.get("caras") == [] else VIDEO_ACCIDENTAL)
            and self.tramo_bueno_s(v) < TRAMO_BUENO_S]
        # (mejora 2006) ...salvo el detalle que la IA local vio «bueno» cuadro a cuadro: no es accidental y su vista se
        # rehace con el rescate de lo que la IA vio bien (bien_vista). Solo las que la vista dejaba sin un tramo bueno de
        # TRAMO_BUENO_S (accidentales o casi: los zapatos de la boda 5-dic quedaban con 1 s); las demás, como estaban
        for v in [x for x in self.vids if not x.get("forzada") and (x.get("vista") or {}).get("nit")
                  and self.tramo_bueno_s(x) < TRAMO_BUENO_S and (_detalle_bueno(x) or _coreo_rescatable(x))]:
            self._por_detalle.add(v["ruta"])
            self._vistas.pop(v["ruta"], None)
        if self._por_detalle:
            self._detalle_acc = {v["ruta"] for v in accidentes if v["ruta"] in self._por_detalle}
            accidentes = [v for v in accidentes if v["ruta"] not in self._por_detalle]
            print("%d toma%s de detalle que la IA vio buena%s cuadro a cuadro: entra%s con lo que se ve bien: %s" % (
                len(self._por_detalle), "" if len(self._por_detalle) == 1 else "s",
                "" if len(self._por_detalle) == 1 else "s", "" if len(self._por_detalle) == 1 else "n",
                ", ".join(os.path.basename(r) for r in sorted(self._por_detalle)[:4])))
        self.accidentales = []
        self.voz_fuera = []           # (7-dic) accidentales verticales con voz de corrido (para el evento sin sonido)
        self.vids_accidentales = []   # (5-dic) las mismas, enteras: su veredicto («fuera» con su motivo y su mapa)
        if accidentes and len(accidentes) < len(self.vids):
            self.accidentales = [v["nombre"] for v in accidentes]
            self.vids_accidentales = accidentes
            fuera = {v["ruta"] for v in accidentes}
            self.vids = [v for v in self.vids if v["ruta"] not in fuera]
            # (7-dic, boda 27-nov: los votos y discursos solo sonaban en clips del celular oscuros o movidos) un clip
            # vertical con voz de corrido queda aparte: si el evento grabó sin sonido, su voz entra igual, entera,
            # con la imagen de la cámara grande encima (zona -> _en_vivo -> _fondo_vivo)
            self.voz_fuera = [v for v in accidentes if v["tipo"] == "video" and not v.get("horizontal", True)
                              and voz_de_corrido(v)]
            print("%d video%s fuera del montaje por accidental%s (desenfocado, movido o apuntando al piso): %s"
                  % (len(accidentes), "" if len(accidentes) == 1 else "s", "" if len(accidentes) == 1 else "es",
                     ", ".join(v["nombre"] for v in accidentes[:8]) + ("…" if len(accidentes) > 8 else "")))

    @staticmethod
    def _camara(v):
        return (v.get("camara") or "?", v.get("ancho"), v["tipo"] == "dron")

    def _enfoque_tipico(self, vids):
        """Enfoque tipico (mediana) de cada camara del evento: contra ESO se mide cada toma."""
        por = {}
        for v in vids:
            por.setdefault(self._camara(v), []).extend((v.get("vista") or {}).get("nit") or [])
        return {k: _mediana(x) for k, x in por.items() if x}

    def _enfoque_evento(self, vids):
        """(16-nov) Enfoque tipico de la MEJOR camara del evento (sin el dron, que ve paisajes; con al menos 30 s
        medidos): contra eso se mide tambien cada toma, para que lo borroso del celular no pase por «normal»."""
        por, tomas = {}, {}
        for v in vids:
            if v["tipo"] != "dron":
                por.setdefault(self._camara(v), []).extend((v.get("vista") or {}).get("nit") or [])
                tomas.setdefault(self._camara(v), []).append(v)
        tipicos = [_mediana(x) for x in por.values() if len(x) >= 60] or [_mediana(x) for x in por.values() if x]
        mejor = max(tipicos) if tipicos else 0.0
        # (23-nov, boda de JUTIAPA, VISTO en la hoja de cuadros: 29 de 40 videos de la GoPro —el maquillaje, los votos,
        # el brindis, bien enfocados— quedaban fuera por «desenfocados»: su enfoque tipico es 14,6 y el de la Nikon, que
        # grabo 10 tomas con tele, 37,1; el gran angular siempre mide menos) La camara que grabo buena parte del evento
        # y en la que SE VE a la gente (la IA de caras encontro personas en la mitad de sus tomas o mas, y la de vista
        # no las dio por inutiles) se mide contra LO SUYO. El celular de noche del 16-nov (gente como manchas: sin
        # caras) sigue midiendose contra la mejor.
        # (8-dic noche, boda del 27-nov, MEDIDO: el iPhone que grabó los verticales tiene enfoque típico 20 y la cámara
        # de los horizontales 37,2: 28 de 36 verticales caían por «desenfocados» y a las plantillas verticales —que
        # solo llevan tomas verticales— les quedaban 14 tomas) En formato vertical, lo vertical se mide contra la
        # mejor cámara que grabó EN VERTICAL (vista): compiten entre ellas, no con la cámara de cine
        vert = {}
        for v in vids:
            if v["tipo"] != "dron" and not v.get("horizontal", True):
                vert.setdefault(self._camara(v), []).extend((v.get("vista") or {}).get("nit") or [])
        tv = [_mediana(x) for x in vert.values() if len(x) >= 60] or [_mediana(x) for x in vert.values() if x]
        self._ref_vertical = max(tv) if tv else 0.0
        self._ref_camara = {}
        total = sum(len(x) for x in por.values())
        for k, x in por.items():
            propio = _mediana(x) if x else 0.0
            vs = tomas[k]
            vistas = [v for v in vs if (v.get("ia") or {}).get("util") is not None]
            con_caras = sum(1 for v in vs if v.get("caras"))
            if (0 < propio < mejor and len(vs) >= 3
                    and (len(x) >= CAMARA_PROPIA_PARTE * total
                         or (len(x) >= CAMARA_CHICA_MUESTRAS and con_caras >= CAMARA_CHICA_CARAS * len(vs)))
                    and con_caras >= CAMARA_PROPIA_CARAS * len(vs)
                    and sum(1 for v in vistas if v["ia"].get("util") is not False) >= 0.8 * len(vistas)):
                self._ref_camara[k] = propio
        return mejor

    def bien_vista(self, v):
        """(8-dic tarde) ¿La IA vio esta toma bonita y con los novios / la festejada? (RESCATE_*): su enfoque bajo es
        de la luz (noche, bengalas, ventana), no de estar desenfocada."""
        if v.get("tipo") != "video":
            return False
        ia = v.get("ia") or {}
        det = ia.get("detalle") or {}
        if det.get("ia") == "12B":               # la IA grande la vio de principio a fin: manda ella
            if det.get("mala") or det.get("sirve") is False:
                return False
            cs = [c for c in det.get("cuadros") or () if len(c) == 2]
            if det.get("quien") in RESCATE_QUIEN and cs and sum(
                    1 for c in cs if c[1] == "bien") >= RESCATE_CUADROS * len(cs):
                return True
        try:
            if ia.get("util") is False or float(ia.get("belleza") or 0) < RESCATE_BELLEZA:
                return False
            tm = v.get("ia_tomas") or {}
            fest = max([float(x) for x in tm.get("festejada") or () if isinstance(x, (int, float))] or [0.0])
            clave = max([float(c[2]) for c in tm.get("clave") or () if len(c) == 3] or [0.0])
        except (TypeError, ValueError):
            return False
        return fest >= RESCATE_FESTEJADA and (bool(v.get("caras")) or clave >= RESCATE_CLAVE)

    def vista(self, v):
        """([(a, b)] tramos que NO se usan, [factor 0-1 de cada medio segundo]) por lo que se ve en la toma:
        desenfocada o movida, luces reventadas, camara barriendo, temblor fuerte, a oscuras o ladeada / al piso."""
        r = self._vistas.get(v["ruta"])
        if r is not None:
            return r
        vi = v.get("vista") or {}
        nit = vi.get("nit") or []
        ref = self._refs.get(self._camara(v)) or 0.0
        quem, pan = vi.get("quem") or [], vi.get("pan") or []
        giro, pico, eje = vi.get("giro") or [], vi.get("pico") or [], vi.get("eje") or []
        tem, col = v.get("temblor") or [], v.get("color") or []
        dron = v["tipo"] == "dron"
        ref_ev = (self._ref_camara.get(self._camara(v)) or self._ref_evento) if not dron else 0.0
        if VERTICAL and not dron and not v.get("horizontal", True) and 0 < getattr(self, "_ref_vertical", 0.0) < ref_ev:
            ref_ev = self._ref_vertical              # lo vertical, contra la mejor cámara que grabó en vertical
        baile = not dron and bool(BAILE_IA & set((v.get("ia") or {}).get("etiquetas") or ()))
        p_max, t_max = (((BARRIDO_BAILE_2310, TEMBLOR_BAILE_2310) if _mejora(2310) else (BARRIDO_BAILE, TEMBLOR_BAILE))
                        if baile else (BARRIDO_MAX, TEMBLOR_MAX))
        abs_min = FOCO_ABS_VERTICAL if (not VERTICAL and not v.get("horizontal", True)) else FOCO_ABS_MIN
        # (16-nov) lo que la IA vio que no sirve en la revision cuadro por cuadro (techo, piso, de cabeza, gente sin
        # cabeza o sin ninguna cara): fuera ese tramo (medio paso antes y despues de cada cuadro malo)
        ia_malo = set()
        inst = [x for x in (v.get("ia") or {}).get("instantes") or [] if len(x) >= 3]
        if inst:
            ts = sorted(x[0] for x in inst)
            paso = _mediana([b - a for a, b in zip(ts, ts[1:])]) if len(ts) > 1 else 3.0
            malos_t = [x[0] for x in inst if self.malo_ia(v, x, dron)]
            for x in inst:
                if _cuadro_malo(x, dron) and not self.malo_ia(v, x, dron):
                    continue                     # (3-dic) la pista de luces en tripie: no es el piso
                # (2-dic, VISTO en el de 30 min de la boda 14-nov: la toma 070 entró 10 veces seguidas caminando con la
                # cámara al piso) un instante que la IA NO miró («medidas», sirve = None) pegado a uno malo es la misma
                # caminata: también fuera
                sin_mirar = x[2] is None and any(abs(x[0] - t) <= paso * 1.1 for t in malos_t)
                if _cuadro_malo(x, dron) or sin_mirar or (self.estorbo_duro and x[2] is False and len(x) > 3
                                                          and x[3] in IA_BLANDOS):
                    for i in range(max(0, int((x[0] - paso / 2.0) / PASO_CALIDAD)),
                                   int(math.ceil((x[0] + paso / 2.0) / PASO_CALIDAD))):
                        ia_malo.add(i)
        # (8-dic noche, «elimina las IA pequeñas») lo que la IA GRANDE ya revisó cuadro por cuadro no lo tira CLIP
        if not dron and not v.get("forzada") and (v.get("ia") or {}).get("instantes_con") != "gemma-4-12b":
            try:                                 # (3-dic) al piso o al techo segun CLIP: ±1 s (las huellas van cada 2 s)
                for t in self.piso_clip(v):
                    for i in range(max(0, int((t - 1.0) / PASO_CALIDAD)), int(math.ceil((t + 1.0) / PASO_CALIDAD))):
                        ia_malo.add(i)
            except Exception:
                pass
        # (20-dic, mejora 2377) la cabina de fotos, fuera de 1 y 3 min (poner_sin_cabina); en 15/30 y la película, el video del evento, queda
        cabina = False
        if self.sin_cabina and not dron:
            try:
                cabina = bool(__import__("ia_tomas").es_cabina(v))
            except Exception:
                cabina = False
        punta_ini, punta_fin = set(), set()          # (8-dic tarde) el arranque / el final que la IA vio malos
        toda_mala = False                            # la IA vio la toma mala de principio a fin (4 de 6 cuadros)
        det_malo = {}                                # medio segundo -> motivo, por un cuadro malo a media toma
        det = (v.get("ia") or {}).get("detalle") or {}
        if det and not dron and not v.get("forzada") and nit:
            tope_s = DETALLE_PUNTA_PARTE * len(nit) * PASO_CALIDAD
            if det.get("inicio") is False:
                seg = min(float(det.get("ini_s") or DETALLE_INICIO_S), tope_s)
                punta_ini = set(range(0, int(math.ceil(seg / PASO_CALIDAD))))
            if det.get("final") is False:
                seg = min(float(det.get("fin_s") or DETALLE_FINAL_S), tope_s)
                punta_fin = set(range(max(0, len(nit) - int(math.ceil(seg / PASO_CALIDAD))), len(nit)))
            ia12 = det.get("ia") == "12B"
            toda_mala = bool(det.get("mala")) and (ia12 or not self.bien_vista(v))
            cs = [c for c in det.get("cuadros") or () if len(c) == 2]
            if ia12 and len(cs) >= 6:                # un cuadro malo a media toma (las puntas ya van arriba)
                for c in cs[1:-1]:
                    if c[1] != "bien":
                        for i in range(max(0, int((float(c[0]) - DETALLE_CUADRO_S) / PASO_CALIDAD)),
                                       min(len(nit), int(math.ceil((float(c[0]) + DETALLE_CUADRO_S) / PASO_CALIDAD)))):
                            det_malo[i] = DETALLE_MOTIVO.get(c[1], "al piso o sin gente")
        motivos = collections.Counter()
        malo, factor, por = [], [], []               # por: el motivo de cada medio segundo malo («» = bueno)
        sin_querer = set() if dron else _sin_querer(nit, [c[0] for c in col], pan, tem)
        destello = not dron and _mejora(2312)
        con_v = vi.get("con") or []
        nitz = vi.get("nitz") or []
        # (8-dic, mejora 31) retrato con el fondo desenfocado: la persona nítida y el resto no. Solo en tomas CON CARAS
        # y con la cámara quieta (una toma movida también tiene una zona «nítida»: VISTO en la 049 de la boda, el piso
        # barrido, zona 3,2 × el cuadro), el enfoque se mide por la zona más nítida / NITZ_RAZON
        rescate_foco = bool(nitz) and not dron and bool(v.get("caras"))
        rescate_ia = not dron and self.bien_vista(v)     # (8-dic tarde) bonita y con los novios: no cae por enfoque
        # (mejora 2006) un detalle que la IA local dio por «bueno» cuadro a cuadro (anillos, zapatos: el fondo desenfocado
        # baja la nitidez del cuadro entero y la cámara quieta parecía «grabada sin querer»): el mismo rescate. Lo movido y
        # el arranque mientras se acomoda la cámara siguen fuera
        if not dron and v["ruta"] in self.__dict__.get("_por_detalle", ()):
            rescate_ia = True
        rescatados = set()
        if rescate_ia:       # de noche o con bengalas el enfoque «busca» siempre: de lo hecho sin querer, solo los tirones
            sin_querer = _sin_querer([1.0] * len(nit), [c[0] for c in col], pan, tem)
        for i in range(len(nit)):
            q = quem[i] if i < len(quem) else 0.0
            p = math.hypot(pan[i][0], pan[i][1]) if i < len(pan) else 0.0
            t = tem[i] if i < len(tem) else 0.0
            n_ef = nit[i]
            if rescate_foco and i < len(nitz) and p <= BARRIDO_MAX / 2.0 and t <= TEMBLOR_MAX / 2.0:
                n_ef = max(n_ef, nitz[i] / NITZ_RAZON)
            foco = n_ef / ref if ref > 0 else 1.0
            foco_ev = n_ef / ref_ev if ref_ev > 0 else 1.0
            luz = col[i][0] if i < len(col) else 0.3
            torcida = (not dron and i < len(giro) and i < len(pico) and i < len(eje)
                       and giro[i] >= TORCIDA[0] and pico[i] >= TORCIDA[1] and eje[i] <= TORCIDA[2])
            # se va de foco un momento, alguien cruza pegado al lente o la camara da un tiron: el enfoque cae a
            # menos de la mitad de lo que tiene 2 s antes y despues
            cerca = max(nit[max(0, i - 4):i + 5])
            tiron = cerca > 0 and nit[i] < ENFOQUE_CAIDA * cerca and cerca >= 0.4 * ref
            if not tiron and destello and cerca > 0 and nit[i] < DESTELLO_CAIDA * cerca and cerca >= 0.4 * ref:
                con_c = con_v[max(0, i - 4):i + 5]
                luz_c = [c[0] for c in col[max(0, i - 4):i + 5]]
                tiron = ((i < len(con_v) and con_c and con_v[i] < DESTELLO_CON * _mediana(con_c))
                         or (luz_c and luz - _mediana(luz_c) > DESTELLO_LUZ))
            desenf = foco < FOCO_MIN or foco_ev < abs_min
            if desenf and rescate_ia and foco_ev >= RESCATE_FOCO:
                desenf = False
                rescatados.add(i)
            m = (desenf or q >= QUEMADO_MAX or p > p_max or t > t_max
                 or luz < OSCURA_MAX or torcida or tiron or i in ia_malo or i in sin_querer
                 or i in punta_ini or i in punta_fin or toda_mala or cabina or i in det_malo
                 or (dron and (foco < FOCO_DRON or p > BARRIDO_DRON)))
            if m and v.get("forzada") and i not in ia_malo:
                m = False        # (18-nov) «Úsala de todos modos»: la persona la vio y la quiere; solo manda lo que vio la IA
            mot = ""
            if m:                # (3-dic) el motivo, para el veredicto de la toma en la pantalla de trabajo
                mot = ("al piso o sin gente" if i in ia_malo else "cabina de fotos" if cabina
                       else "mala de principio a fin" if toda_mala
                       else det_malo[i] if i in det_malo else "arranque malo" if i in punta_ini
                       else "final malo" if i in punta_fin else "ladeada" if torcida else "oscura" if luz < OSCURA_MAX
                       else "luces reventadas" if q >= QUEMADO_MAX else "movida" if p > p_max or t > t_max
                       else "grabada sin querer" if i in sin_querer else "desenfocada")
                motivos[mot] += 1
            malo.append(m)
            por.append(mot)
            if m:
                factor.append(0.0)
            else:
                fq = 1.0 - 0.65 * _lim((q - QUEMADO_SUAVE) / (QUEMADO_MAX - QUEMADO_SUAVE), 0.0, 1.0)
                ff = _lim(foco / 0.6, 0.4, 1.0) * _lim(0.6 + 0.4 * (foco_ev - abs_min) / (FOCO_ABS_BIEN - abs_min),
                                                       0.6, 1.0)
                if i in rescatados:
                    ff = max(ff, RESCATE_FACTOR)
                fp = 1.0 - 0.4 * _lim((p - 3.0) / (p_max - 3.0), 0.0, 1.0)
                ft = 1.0 - PESO_TEMBLOR * _lim((t - 0.5) / (t_max - 0.5), 0.0, 1.0)     # (1.5.7) firme gana
                factor.append(fq * ff * fp * ft)
        if not dron:                                 # (mejora 2009) con gelatina vale menos: se elige otro tramo si lo hay
            for i in _gelatina(v, len(factor)):
                factor[i] *= GEL_FACTOR
        if baile:
            # (6-dic, VISTO: el baile de 27 s quedaba en pedazos de 1 s —«b5.M1.b1.M1.b4»— y ningún plano cabía) en un
            # baile, medio segundo «movida» SUELTO entre dos buenos (un giro de la pareja) no parte la toma, salvo un
            # tirón de verdad (más del doble del límite); vale la mitad que sus vecinos
            for i in range(1, len(malo) - 1):
                if por[i] == "movida" and not malo[i - 1] and not malo[i + 1]:
                    p = math.hypot(pan[i][0], pan[i][1]) if i < len(pan) else 0.0
                    t = tem[i] if i < len(tem) else 0.0
                    suelto = BAILE_SUELTO_2310 if _mejora(2310) else 2.0
                    if p <= suelto * p_max and t <= suelto * t_max:
                        malo[i], por[i] = False, ""
                        factor[i] = 0.5 * min(factor[i - 1], factor[i + 1])
                        motivos["movida"] -= 1
            motivos = +motivos
        if not dron and not v.get("forzada") and malo:
            # (30-nov, la persona: «al principio del video, grabando un anillo, solo me estoy acomodando y después ya
            # grabo bien y fluido; sin embargo usas los primeros segundos que no eran») MEDIDO en la boda 14-nov: en casi
            # todas las tomas los primeros 1-2,5 s llevan barrido 2-4 y temblor 2-11 y luego se asientan (< 1), pero
            # solo el primer medio segundo pasaba de los limites de «malo». El ARRANQUE (y la parada) queda fuera hasta
            # que la camara esta firme ARRANQUE_FIRME_S seguidos
            n_m = len(malo)

            def firme(i):
                p = math.hypot(pan[i][0], pan[i][1]) if i < len(pan) else 0.0
                t = tem[i] if i < len(tem) else 0.0
                return p <= ARRANQUE_PAN and t <= ARRANQUE_TEMBLOR and not malo[i]
            seg = max(1, int(round(ARRANQUE_FIRME_S / PASO_CALIDAD)))

            def hasta_firme(orden, tope):
                for k, i in enumerate(orden[:int(tope / PASO_CALIDAD)]):
                    if all(firme(j) for j in orden[k:k + seg]) and len(orden[k:k + seg]) == seg:
                        return k
                return None
            k = hasta_firme(list(range(n_m)), ARRANQUE_MAX_S)
            for i in range(k if k is not None else 0):
                if not malo[i]:
                    motivos["acomodando la cámara"] += 1
                    por[i] = "acomodando la cámara"
                malo[i], factor[i] = True, 0.0
            k = hasta_firme(list(range(n_m - 1, -1, -1)), PARADA_MAX_S)
            for i in range(n_m - 1, n_m - 1 - (k if k is not None else 0), -1):
                if not malo[i]:
                    motivos["acomodando la cámara"] += 1
                    por[i] = "acomodando la cámara"
                malo[i], factor[i] = True, 0.0
        if ia_malo and len(malo) * PASO_CALIDAD < float(v.get("dur") or 0.0):
            # (19-nov) sin las medidas de cada medio segundo (vino solo el resumen) lo que vio la IA quedaba SIN
            # aplicar: sus cuadros malos cuentan igual hasta el final de la toma
            for i in range(len(malo), int(math.ceil(float(v.get("dur") or 0.0) / PASO_CALIDAD))):
                m = i in ia_malo
                malo.append(m)
                factor.append(0.0 if m else 1.0)
                por.append("al piso o sin gente" if m else "")
                if m:                                # (5-dic) sin esto la toma quedaba «fuera: muy corta» sin serlo
                    motivos["al piso o sin gente"] += 1
        tramos, i = [], 0
        while i < len(malo):
            if malo[i]:
                j = i
                while j + 1 < len(malo) and malo[j + 1]:
                    j += 1
                tramos.append((i * PASO_CALIDAD - BORDE_MALO, (j + 1) * PASO_CALIDAD + BORDE_MALO))
                i = j + 1
            else:
                i += 1
        r = (tramos, factor)
        self._vistas[v["ruta"]] = r
        self._motivos[v["ruta"]] = motivos
        self._mapas[v["ruta"]] = por
        return r

    def mapa_toma(self, v):
        """(5-dic) El mapa de la toma para la pantalla de trabajo: «b12.M4.b30.A3» = tramos seguidos (b = bueno; la
        letra del motivo: MOTIVO_LETRA) y cuántos medios segundos dura cada uno. Una toma larga se resume en
        MAPA_CELDAS celdas (la celda es mala si lo es al menos su mitad, con su motivo más repetido)."""
        self.vista(v)
        letras = [MOTIVO_LETRA.get(m, "D") if m else "b" for m in self._mapas.get(v["ruta"]) or []]
        if not letras:
            return ""
        k = 1
        if len(letras) > MAPA_CELDAS:
            k = int(math.ceil(len(letras) / float(MAPA_CELDAS)))
            celdas = []
            for i in range(0, len(letras), k):
                malas = [x for x in letras[i:i + k] if x != "b"]
                celdas.append(collections.Counter(malas).most_common(1)[0][0]
                              if len(malas) * 2 >= len(letras[i:i + k]) else "b")
            letras = celdas
        tramos = []
        for x in letras:
            if tramos and tramos[-1][0] == x:
                tramos[-1][1] += k
            else:
                tramos.append([x, k])
        return ".".join("%s%d" % (x, n) for x, n in tramos)

    def veredicto(self, v, accidental=False):
        """(3-dic, la persona: «cómo decide qué toma es buena o mala, todo en tiempo real») Lo que el armado decide de la
        toma con lo medido de cada medio segundo: («sirve", texto) o («fuera», motivo). accidental: la toma ya quedó
        fuera entera (casi nada de ella sirve): se dice su motivo."""
        _tramos, factor = self.vista(v)
        dur = float(v.get("dur") or 0.0)
        if not factor:
            return "sirve", "%.0f s, sin medidas" % dur
        util = sum(1 for f in factor if f > 0) * PASO_CALIDAD
        mot = self._motivos.get(v["ruta"]) or collections.Counter()
        if accidental:
            return "fuera", (mot.most_common(1)[0][0] if mot else "grabada sin querer")
        if util < VEREDICTO_MIN_S:
            return "fuera", (mot.most_common(1)[0][0] if mot else "muy corta")
        if util >= dur - 1.0 or not mot:
            return "sirve", "%.0f s buenos" % util
        # (5-dic) con los segundos de cada motivo («fuera: 4 s movida, 2 s acomodando la cámara»)
        return "sirve", "%.0f s buenos de %.0f (fuera: %s)" % (util, dur, ", ".join(
            "%s %s" % (_seg_corto(n * PASO_CALIDAD), m) for m, n in mot.most_common(2)))

    def poner_sin_cabina(self, sin):
        """(20-dic, mejora 2377) En 1 y 3 min (hasta SIN_CABINA_HASTA_S) la cabina de fotos queda fuera; en 15/30 y la
        película, el video del evento, se queda. Va aparte del estorbo duro: en modo estricto ese vale para TODAS las
        versiones (MEDIDO en seco: con él, el de 15 min perdía sus 6 tomas de la cabina). Limpia lo ya calculado."""
        if bool(sin) != self.sin_cabina:
            self.sin_cabina = bool(sin)
            self._vistas, self._pref = {}, {}

    def poner_estorbo_duro(self, duro):
        """(16-nov) En las versiones cortas (1 y 3 min) solo entra lo limpio: el estorbo (gente borrosa pegada al
        lente) queda fuera como lo demas; en las largas es blando (hace falta material). Limpia lo ya calculado."""
        if bool(duro) != self.estorbo_duro:
            self.estorbo_duro = bool(duro)
            self._vistas, self._pref = {}, {}

    def parte_buena(self, v):
        """Parte (0-1) del video que se puede usar."""
        _, factor = self.vista(v)
        return sum(1 for f in factor if f > 0.0) / float(len(factor)) if factor else 1.0

    def tramo_bueno_s(self, v):
        """(14-dic) Segundos del tramo bueno seguido más largo del video (sin medidas: todo él)."""
        _, factor = self.vista(v)
        if not factor:
            return float(v.get("dur") or 0.0)
        mejor = n = 0
        for f in factor:
            n = n + 1 if f > 0.0 else 0
            mejor = max(mejor, n)
        return mejor * PASO_CALIDAD

    def huella(self, v, t):
        """Huella de la imagen (64 bits) del video en el segundo t; None si no se midio."""
        hs = (v.get("vista") or {}).get("hash") or []
        if not hs:
            return None
        return int(hs[min(len(hs) - 1, max(0, int(t / PASO_CALIDAD)))], 16)

    def firma(self, v):
        """Tres huellas del video (al 25, 50 y 75 %): dos videos con la misma firma son el mismo encuadre (la camara
        en el tripode grabando varios archivos seguidos)."""
        f = self._firmas.get(v["ruta"])
        if f is None:
            f = [self.huella(v, v["dur"] * k) for k in (0.25, 0.5, 0.75)]
            self._firmas[v["ruta"]] = f
        return f

    def mismo_encuadre(self, a, b):
        if a is b:
            return True
        # (5-dic, MEDIDO: 850 mil llamadas y ~50 s en «Qué entra al video» con 14 plantillas) cada par, una vez
        k = (a["ruta"], b["ruta"])
        r = self._mismos.get(k)
        if r is None:
            fa, fb = self.firma(a), self.firma(b)
            r = None not in fa and None not in fb and                 sum(1 for x in fa if min((x ^ y).bit_count() for y in fb) <= PARECIDAS + 3) >= 2
            self._mismos[k] = r                # (no es simétrica: el par al revés se mide aparte)
        return r

    def _juzgar_fotos(self, fotos):
        """(5-dic, la persona: «mejora el análisis de caras y descarte… de fotos») Las fotos que NO entran y por qué,
        con lo medido de cada una: repetida (la ráfaga de la cámara), ojos cerrados o cara principal fuera de foco
        (gestos.py), desenfocada o movida, oscura o con las luces reventadas. Antes cada parte (intro, foto final, fotos
        de un momento) tenía su propio filtro y nadie decía por qué una foto no salía. Si al quitarlas quedaran muy
        pocas, se usan todas (menos las repetidas)."""
        rechazadas = [f for f in fotos if _estrellas(f) == -1]          # (mejora 230) las que la persona rechazó
        for f in rechazadas:
            self.fotos_fuera[f["ruta"]] = "la rechazaste (estrellas)"
        if rechazadas and len(rechazadas) < len(fotos):
            fotos = [f for f in fotos if _estrellas(f) != -1]
        quedan = self._sin_repetidas(fotos, self.fotos_fuera)
        nit = sorted(f["nitidez"] for f in quedan if f.get("nitidez") is not None)
        self._nit_fotos = nit[len(nit) // 2] if nit else 0.0
        malas = {}
        for f in quedan:
            # (mejora 230) con 4-5 estrellas de la persona, la foto entra aunque la IA la vea floja
            m = None if (_estrellas(f) or 0) >= ESTRELLAS_FAVORITA else (self._foto_mala(f, self._nit_fotos)
                                                                         or _foto_de_redes(f))
            if m:
                malas[f["ruta"]] = m
        buenas = [f for f in quedan if f["ruta"] not in malas]
        if len(buenas) < max(FOTOS_BUENAS_MIN, len(quedan) // 2):
            return quedan
        self.fotos_fuera.update(malas)
        return buenas

    @staticmethod
    def _foto_mala(f, mediana):
        """El motivo por el que una foto no entra, o None. (14-dic) La regla es la de analizar_material.motivo_foto:
        los ojos y el foco solo de la cara grande; oscura o reventada mirando también la luz de la cara."""
        return _am().motivo_foto(f, mediana, BRILLO_MIN_INTRO, FOTO_QUEMADA, FOTO_BLANDA)

    def veredicto_foto(self, f):
        """(«sirve» | «fuera», texto, datos para la pantalla de trabajo): c = la caja [x, y, ancho, alto] de la cara
        que decide, v = lo medido (0-100), g = la foto que queda en lugar de una repetida."""
        mot = self.fotos_fuera.get(f["ruta"])
        m = f.get("mirada") or {}
        extra = {}
        if m.get("caja"):
            extra["c"] = m["caja"]
        if not mot:
            partes = []
            if f.get("nitidez") is not None and self._nit_fotos > 0:
                partes.append("nitidez %d %%" % min(100, round(60.0 * f["nitidez"] / self._nit_fotos)))
            if m.get("rie"):
                partes.append("ríe")
            elif m.get("sonrie"):
                partes.append("sonríe")
            if m.get("mira"):
                partes.append("mira a la cámara")
            return "sirve", " · ".join(partes) or "buena", extra
        if mot.startswith(("repetida", "copia")):     # (mejora 216) «copia»: la misma foto en otro archivo
            extra.pop("c", None)
            extra["g"] = mot.partition(": ")[2]
            return "fuera", mot.partition(":")[0], extra
        if mot == "ojos cerrados" and m.get("cierre") is not None:
            extra["v"] = round(100 * float(m["cierre"]))
        elif mot == "cara fuera de foco" and m.get("foco") is not None:
            extra["v"] = min(100, round(100 * float(m["foco"]) / 5.0))     # 5 = el foco tipico de una cara nitida
        elif mot == "desenfocada o movida" and self._nit_fotos > 0:
            extra["v"] = min(100, round(60.0 * f["nitidez"] / self._nit_fotos))
        elif mot == "oscura":
            extra["v"] = round(100 * float(f.get("brillo", 0.0)))
        elif mot == "luces reventadas":
            extra["v"] = round(100 * float(f.get("quemado", 0.0)))
        if mot not in ("ojos cerrados", "cara fuera de foco"):
            extra.pop("c", None)
        return "fuera", mot, extra

    def _sin_repetidas(self, fotos, fuera=None):
        """Rafagas: de varias fotos casi iguales (huella dHash parecida, tomadas seguidas) queda la MEJOR (_mejor_foto:
        con los ojos abiertos y la cara en foco antes que la mas nitida). En «fuera» (ruta -> motivo) queda anotada cada
        repetida con la foto que quedo en su lugar.
        (14-dic, VISTO en la boda 14-nov: la novia con su papá y con su mamá, la novia sola y los novios juntos, el brindis
        y el baile seis minutos después quedaban como UNA ráfaga y solo salía una) dos fotos son de la misma ráfaga si su
        dHash se parece, están a menos de RAFAGA_S Y CLIP las ve casi iguales (RAFAGA_CLIP; sin huella de CLIP, solo lo
        demás). Y se comparan con las fotos de cada ráfaga, no con la que va ganando: antes, al cambiar la mejor, la
        ráfaga se iba corriendo y se tragaba fotos distintas (la 521 con las 485-491: dHash 16)."""
        fotos = sorted(fotos, key=lambda f: f["hora"])
        grupos = []                                  # [{"mejor": foto, "todas": [fotos], "caidas": [...]}]

        def misma(f, g):
            h, k = f.get("dhash"), g.get("dhash")
            if not h or not k or (int(h, 16) ^ int(k, 16)).bit_count() > RAFAGA_DHASH:
                return False
            s = _segundos_entre(f.get("hora"), g.get("hora"))
            if s is not None and s > RAFAGA_S:
                return False
            a, b = self.clip_en(f, 0.0), self.clip_en(g, 0.0)
            return a is None or b is None or float(a @ b) >= RAFAGA_CLIP
        for f in fotos:
            gr = None
            if f.get("dhash"):
                # con cualquiera de las últimas de la ráfaga (las copias de una misma foto re-exportada dan un CLIP
                # apenas distinto: VISTO 504-511, cuatro copias de cada una)
                for g in reversed(grupos[-6:]):
                    if any(misma(f, x) for x in g["todas"][-8:]):
                        gr = g
                        break
            if gr is None:
                grupos.append({"mejor": f, "todas": [f], "caidas": []})
                continue
            gr["todas"].append(f)
            # (14-dic, mejora 216 de las 200; VISTO en la boda 14-nov: cada foto en FINAL —8 MB— y en FINAL\export —2,4
            # MB—, mismos 5682x3788) dos COPIAS de la misma foto: queda la de mas calidad (el archivo mas grande, menos
            # comprimido), no la que mide un poco mas nitida por el ruido de la compresion
            if _copia_foto(f, gr["mejor"]):
                mejor_f = _calidad_copia(f) > _calidad_copia(gr["mejor"])
            else:
                mejor_f = _mejor_foto(f) > _mejor_foto(gr["mejor"])
            if mejor_f:
                gr["caidas"].append(gr["mejor"])
                gr["mejor"] = f
            else:
                gr["caidas"].append(f)
        if fuera is not None:
            for g in grupos:
                for f in g["caidas"]:
                    fuera[f["ruta"]] = "%s: %s" % ("copia" if _copia_foto(f, g["mejor"]) else "repetida",
                                                   g["mejor"].get("nombre") or os.path.basename(g["mejor"]["ruta"]))
        return [g["mejor"] for g in grupos]

    @staticmethod
    def momento_en(v, t):
        """Momento del video en el segundo t (los videos largos pueden pasar de IGLESIA a FIESTA)."""
        for a, b, m in v.get("tramos") or []:
            if a <= t < b:
                return m
        return v.get("momento")

    def utiles(self, v, momentos=None, estricto=True, margen=MARGEN):
        u = restar([(margen, v["dur"] - margen)], v.get("oscuros") or [])
        if v["tipo"] == "dron" and v.get("dur", 0) > DRON_DESPEGUE_S + DRON_ATERRIZA_S + 4.0:
            u = restar(u, [(0.0, DRON_DESPEGUE_S), (v["dur"] - DRON_ATERRIZA_S, v["dur"])])     # (1.8.7)
        if estricto:                                # fuera lo que se ve mal (desenfocado, quemado, al piso...)
            u = restar(u, self.vista(v)[0])
        if momentos and v.get("tramos"):            # solo los tramos de ese momento
            u = restar(u, [(a, b) for a, b, m in v["tramos"] if m not in momentos])
        return u

    def libres(self, v, momentos=None):
        u = restar(self.utiles(v, momentos), self.usados.get(v["ruta"], []))
        if getattr(self, "reservar", False) and v.get("tipo") == "video":     # (mejora 2373)
            u = restar(u, self.reservado(v))
        return u

    def _es_coreo(self, v):
        """(mejora 2373) ¿La IA ve en la toma una coreografía (vals, baile sorpresa, primer baile)?"""
        if v.get("tipo") != "video":
            return False
        if str(((v.get("ia") or {}).get("detalle") or {}).get("clave") or "").lower() in COREO_CLAVES:
            return True
        return any(str(k).lower() in COREO_CLAVES_CLIP and r and isinstance(r[0], (int, float)) and r[0] >= CLAVE_VIVO_MIN
                   for _t, k, *r in ((v.get("ia_tomas") or {}).get("clave") or []))

    def _tramo_coreo(self, v):
        """(mejora 2373) (a, b): el tramo de baile más largo de la toma (lo que sirve unido con huecos de hasta
        COREO_HUECO_S: lo malo de en medio se tapa), o None."""
        memo = self.__dict__.setdefault("_coreo_t", {})
        if v["ruta"] not in memo:
            u = []
            for a, b in restar(self.utiles(v, None, False), self._malos_vivo(v)):
                if u and a - u[-1][1] <= COREO_HUECO_S:
                    u[-1] = (u[-1][0], b)
                else:
                    u.append((a, b))
            memo[v["ruta"]] = next(((a, b) for a, b in sorted(u, key=lambda x: x[0] - x[1])
                                    if b - a >= COREO_PARTE_MIN_S and baile_de_verdad(v, a, b)), None)
        return memo[v["ruta"]]

    def coreografias(self):
        """(mejora 2373) [[(toma, a, b, hora_a, hora_b), ...]]: cada coreografía con sus partes en orden (tomas de la misma
        cámara una tras otra, a menos de COREO_HUECO_S), de al menos COREO_MIN_S en total."""
        if "_coreos" not in self.__dict__:
            partes = []
            for v in self.vids:
                t = self._tramo_coreo(v) if self._es_coreo(v) else None
                if t:
                    try:
                        partes.append((v, t[0], t[1], _hora(v, t[0]), _hora(v, t[1])))
                    except Exception:
                        pass
            partes.sort(key=lambda q: q[3])
            grupos = []
            for q in partes:
                u = grupos[-1][-1] if grupos else None
                try:
                    hueco = (_hora(q[0]) - _hora(u[0], float(u[0].get("dur") or 0))).total_seconds() if u else None
                except Exception:
                    hueco = None
                if u and hueco is not None and -1.0 <= hueco <= COREO_HUECO_S \
                        and (q[0].get("camara") or "") == (u[0].get("camara") or ""):
                    grupos[-1].append(q)
                else:
                    grupos.append([q])
            self._coreos = [g for g in grupos if sum(b - a for _v, a, b, _h0, _h1 in g) >= COREO_MIN_S]
        return self._coreos

    def reservado(self, v):
        """(mejora 2373) Lo de la toma v que solo entra ENTERO y en vivo, nunca como plano suelto bajo la música: lo que
        se dice importante (prédica, discurso, votos, brindis) y las coreografías, también las vistas desde otra cámara
        al mismo instante. [(a, b)] en segundos de la toma."""
        memo = self.__dict__.setdefault("_reserva", {})
        if v["ruta"] not in memo:
            r = [(max(0.0, float(pa["ini"]) - RESERVA_VOZ_S), float(pa["fin"]) + RESERVA_VOZ_S)
                 for pa in v.get("pasajes") or [] if pa.get("tipo") in VOZ_ENTERA_TIPOS + ("BRINDIS",)
                 and float(pa["fin"]) - float(pa["ini"]) >= VOZ_VIVO_MIN_S]
            try:
                v0, dur = _hora(v), float(v.get("dur") or 0.0)
                for g in self.coreografias():
                    for _w, _a, _b, h0, h1 in g:
                        x0, x1 = (h0 - v0).total_seconds(), (h1 - v0).total_seconds()
                        if x1 > 0 and x0 < dur:
                            r.append((max(0.0, x0), min(dur, x1)))
            except Exception:
                pass
            memo[v["ruta"]] = sorted(r)
        return memo[v["ruta"]]

    def _serie(self, v):
        """Puntaje de cada medio segundo: calidad (nitidez, luz, sin temblor) x lo que se ve (enfoque real, luces
        sin quemar, camara quieta) x emocion del audio (aplausos, gritos, brindis: sube sobre lo normal del video)."""
        cal = v.get("calidad") or []
        emo = self.emocion(v)
        _, factor = self.vista(v)
        gente = self.gente(v) * self.lo_que_ve(v) * peso_formato(v)
        tramo_ia = self.ia_tramos(v, len(cal))
        bella = self.estetica(v, len(cal))       # (30-nov) la belleza que vio CLIP + LAION (1.0 sin ella)
        tramo_ia = [t * b for t, b in zip(tramo_ia, bella)] + tramo_ia[len(bella):]
        mov = [1.0] * len(cal)
        if v["tipo"] == "dron":                  # (1.8.7) un paneo parejo vale mas que el dron quieto o colgado
            pan = [math.hypot(q[0], q[1]) for q in (v.get("vista") or {}).get("pan") or []]
            for i in range(len(cal)):
                x = pan[i] if i < len(pan) else 0.0
                mov[i] = 1.15 if DRON_PANEO[0] <= x <= DRON_PANEO[1] else (0.8 if x < DRON_PANEO[0] * 0.5 else 1.0)
        if VERTICAL and v.get("horizontal", True) and _mejora(2017):   # (2017) en 9:16, mejor subir que barrer de lado
            for i, q in enumerate(((v.get("vista") or {}).get("pan") or [])[:len(cal)]):
                dx, dy = abs(float(q[0])), abs(float(q[1]))
                if dx > dy:
                    mov[i] *= 1.0 - (1.0 - V_LATERAL_PESO) * _lim((dx - V_LATERAL[0]) / (V_LATERAL[1] - V_LATERAL[0]),
                                                                 0.0, 1.0)
                elif dy >= V_LATERAL[0] and dy >= 2.0 * dx:
                    mov[i] *= V_SUBE
        return [c * gente * tramo_ia[i] * mov[i] * (factor[i] if i < len(factor) else 1.0) *
                (0.85 + 0.35 * (emo[i] if i < len(emo) else 0.0)) for i, c in enumerate(cal)]

    @staticmethod
    def lo_que_ve(v):
        """(1.5.7) Cuanto vale la toma por lo que VE la IA local: beso, anillos, votos, primer baile, pastel, brindis o la
        entrada suben; los novios o la festejada, un poco; lo que la IA dice que no sirve baja mucho. Sin IA: 1."""
        ia = v.get("ia") or {}
        if not ia:
            return 1.0
        et = set(ia.get("etiquetas") or [])
        p = PESO_CLAVE_IA if et & CLAVE_IA else 1.0
        if et & {"novia", "novio", "festejada"}:
            p *= PESO_PROTA_IA
        elif et & {"familia", "grupo", "baile"}:
            p *= PESO_GENTE_IA
        try:                                     # (17-nov) lo bonito primero: belleza 1-10 de la vista -> x0,8 a x1,25
            p *= 0.75 + 0.05 * max(1, min(10, int(ia["belleza"])))
        except (KeyError, TypeError, ValueError):
            pass
        return p * (PESO_INUTIL_IA if ia.get("util") is False else 1.0) * _peso_ruido(v)

    @staticmethod
    def gente(v):
        """Cuanto vale un video por QUIEN sale (lo que reconocio DaVinci): mas si sale la persona festejada, menos si
        no sale nadie de frente. Sin analizar todavia (None) o dron: no cambia."""
        caras = v.get("caras")
        if caras is None or v["tipo"] == "dron":
            return 1.0
        if v.get("prota"):
            return PESO_PROTA
        return 1.0 if caras else PESO_SIN_CARAS

    def emocion(self, v):
        """0-1 por medio segundo: el audio sube sobre lo normal del video (aplausos, gritos) y los momentos clave que
        entendio Resolve al escuchar (votos, "los declaro", el beso que viene despues, "te amo", brindis)."""
        cache = self._emo.get(v["ruta"])
        if cache is not None:
            return cache
        n = len(v.get("calidad") or []) or int(v.get("dur", 0) / PASO_CALIDAD)
        emo = [0.0] * n
        aud = v.get("audio") or []
        if len(aud) >= 6:
            normal = sorted(aud)[len(aud) // 2]
            crudo = [max(0.0, min(1.0, (x - normal - 4.0) / 10.0)) for x in aud]
            for i in range(min(n, len(crudo))):
                emo[i] = (crudo[max(0, i - 1)] + crudo[i] + crudo[min(len(crudo) - 1, i + 1)]) / 3.0
        for fr in v.get("frases") or []:
            fin = fr["fin"] + (8.0 if fr["tipo"] == "DECLARACION" else 2.0)    # tras "puede besar...": el beso
            for i in range(max(0, int((fr["ini"] - 1.0) / PASO_CALIDAD)), min(n, int(fin / PASO_CALIDAD) + 1)):
                emo[i] = max(emo[i], 0.6 + 0.4 * fr.get("puntaje", 0.5))
        # (1.5.9) lo que ESCUCHO el oido (earshot): aplausos, vitores, risas, llanto, campanas, en ventanas de 8 s cada
        # 4 s (cada medio segundo vale el promedio de las ventanas que lo cubren). Con el oido, el volumen solo pesa
        # menos: la musica fuerte o alguien hablando junto al micro no son emocion
        oido = v.get("oido") or {}
        paso, ven = oido.get("paso"), oido.get("ventana")
        if paso and ven:
            emo = [e * OIDO_PESO_VOLUMEN for e in emo]
            for grupo, (umbral, tope) in OIDO_EMOCION.items():
                serie = oido.get(grupo) or []
                if not serie or max(serie) < umbral:
                    continue
                suma, cuenta = [0.0] * n, [0] * n
                for j, p in enumerate(serie):
                    for i in range(int(j * paso / PASO_CALIDAD), min(n, int((j * paso + ven) / PASO_CALIDAD))):
                        suma[i] += p
                        cuenta[i] += 1
                for i in range(n):
                    p = suma[i] / cuenta[i] if cuenta[i] else 0.0
                    if p >= umbral:
                        emo[i] = max(emo[i], tope - 0.3 + 0.3 * min(1.0, (p - umbral) / umbral))
        # (1.5.7) los instantes clave que VIO la IA local en la toma (el beso, los anillos, el pastel...): ±3 s
        for x in (v.get("ia") or {}).get("instantes") or []:
            t, et = x[0], x[1]
            if set(et) & CLAVE_IA and x[2] is not False:
                for i in range(max(0, int((t - 3.0) / PASO_CALIDAD)), min(n, int((t + 3.0) / PASO_CALIDAD) + 1)):
                    emo[i] = max(emo[i], 0.8)
        # (30-nov) la IA de las tomas: emocion en las caras (HSEmotion) y los momentos clave que vio CLIP
        it = v.get("ia_tomas") or {}
        paso = it.get("paso") or 0.0
        if paso > 0:
            for j, e in enumerate(it.get("emo") or []):
                if e >= EMO_CARAS_MIN:
                    for i in range(max(0, int((j * paso - paso / 2) / PASO_CALIDAD)),
                                   min(n, int((j * paso + paso / 2) / PASO_CALIDAD) + 1)):
                        emo[i] = max(emo[i], 0.75 * e)
            cl_e = it.get("clave") or []
            for t, k_e, p, *_ in cl_e:                      # (1.9.39) X-CLIP agrega un 4.o dato
                k_e = str(k_e).lower()
                # (15-dic, mejoras 1431 y 1433 de las 1000) un paso de otro tipo de evento (corona en una boda) no
                # sube la emoción; uno visto en UN solo cuadro y poco seguro tampoco (un cuadro suelto engaña)
                if _mejora(1431) and k_e in _nota_plan_mod().CLAVE_NO_ES_DE.get(str(TIPO_EVENTO).lower(), ()):
                    continue
                if _mejora(1433) and p < CLIP_CLAVE_SEGURA and not any(
                        abs(float(t2) - float(t)) <= CLAVE_VECINA_S and str(k2).lower() == k_e
                        for t2, k2, *_ in cl_e if t2 != t):
                    continue
                for i in range(max(0, int((t - 3.0) / PASO_CALIDAD)), min(n, int((t + 3.0) / PASO_CALIDAD) + 1)):
                    emo[i] = max(emo[i], CLIP_CLAVE_EMO * min(1.0, p + 0.2))
        if _es_posado(v):                                # (7-dic) posar para la foto no es un momento
            emo = [e * POSADO_EMO for e in emo]
        self._emo[v["ruta"]] = emo
        return emo

    @staticmethod
    def nota_bella(nota):
        """(30-nov) Nota de LAION (1-10) -> factor de ESTETICA_RANGO (1.0 sin nota)."""
        if nota is None:
            return 1.0
        lo, hi = ESTETICA_RANGO
        x = max(0.0, min(1.0, (nota - lo) / (hi - lo)))
        return 1.0 - ESTETICA_PESO / 2.0 + ESTETICA_PESO * x

    def estetica(self, v, n):
        """(30-nov) Factor de belleza de cada medio segundo de la toma (ia_tomas: una nota cada `paso` s)."""
        it = v.get("ia_tomas") or {}
        notas, paso = it.get("nota") or [], it.get("paso") or 0.0
        if not notas or paso <= 0:
            return [1.0] * n
        cal = it.get("cal") or []                # (1.9.28) calidad que vio SigLIP 2 (0-1): nitida, bien expuesta...
        gente = it.get("gente") or []            # (1.9.28) cuanto del cuadro es de personas (CLIP)
        out = []
        for i in range(n):
            j = min(len(notas) - 1, int(i * PASO_CALIDAD / paso))
            f = self.nota_bella(notas[j])
            if j < len(gente) and v.get("tipo") != "dron":
                f *= GENTE_MIN + (1.0 - GENTE_MIN) * _lim(gente[j] / GENTE_BIEN, 0.0, 1.0)
            if j < len(cal):                     # solo RESTA: premiar lo nitido llenaba el de 1 min de decoracion
                f *= 1.0 - CAL_PESO * _lim((CAL_BIEN - cal[j]) / CAL_BIEN, 0.0, 1.0)
            out.append(f)
        return out

    def clip_en(self, v, t):
        """(30-nov) La huella de CLIP de la toma en el segundo t (la del cuadro mas cercano) o None."""
        # (14-dic) también antes de que __init__ llegue a poner _clip (las ráfagas de fotos se juzgan antes)
        if self.__dict__.get("_clip") is None:
            try:
                import ia_tomas
                self._clip = ia_tomas.leer_huellas()
            except Exception:
                self._clip = {}
            self._clip_ruta = {}
        if not self._clip:
            return None
        k = self._clip_ruta.get(v["ruta"], 0)
        if k == 0:
            try:
                k = "%s|%d" % (os.path.basename(v["ruta"]), os.path.getsize(v["ruta"]))
            except OSError:
                k = None
            self._clip_ruta[v["ruta"]] = k
        return _cuadro_huella(self._clip.get(k) if k else None, t)

    def dino_en(self, v, t):
        """(16-dic, mejora 2304) La huella de DINOv2 de la toma en el segundo t (el cuadro más cercano) o None: solo el
        material analizado con DINOv2 la tiene."""
        if self.__dict__.get("_dino") is None:
            # (17-dic, la persona: «ya elimina DINOv2 y deja DINOv3») las de DINOv3 grande (huellas_dino3.json, mejora
            # 2355) y, de lo analizado antes, la huella de DINOv2 ya guardada (sin cargar DINOv2): _HuellaDino
            try:
                import ia_tomas
                self._dino = ia_tomas.leer_huellas_dino3() if _mejora(2304) and _mejora(2355) else {}
            except Exception:
                self._dino = {}
            try:
                import ia_tomas
                self._dino2 = ia_tomas.leer_huellas_dino() if _mejora(2304) else {}
            except Exception:
                self._dino2 = {}
        d2 = self.__dict__.get("_dino2") or {}
        if not (self._dino or d2) or not v.get("ruta"):
            return None
        rk = self.__dict__.get("_dino_ruta")
        if rk is None:
            rk = self._dino_ruta = {}
        k = rk.get(v["ruta"], 0)
        if k == 0:
            try:
                k = "%s|%d" % (os.path.basename(v["ruta"]), os.path.getsize(v["ruta"]))
            except OSError:
                k = None
            rk[v["ruta"]] = k
        if not k:
            return None
        h3 = _cuadro_huella(self._dino.get(k), t)
        h2 = None if h3 is not None else _cuadro_huella(d2.get(k), t)
        return None if h2 is None and h3 is None else _HuellaDino(h2, h3)

    def dino_pieza(self, p):
        """(mejora 2304) La huella de DINOv2 del medio del plano (la foto) o None."""
        it = p.get("item") or {}
        if not it.get("ruta"):
            return None
        if p.get("tipo") == "foto":
            return self.dino_en(it, 0.0)
        return self.dino_en(it, float(p.get("ini") or 0.0) + p.get("dur_f", 0) / (2.0 * self.fps))

    def mismo_sitio(self, a, b):
        """(mejora 2304) Dos planos desde el mismo sitio y ángulo según DINOv2 (>= DINO_MISMO); False si alguno no tiene
        su huella."""
        da, db = self.dino_pieza(a), self.dino_pieza(b)
        return da is not None and db is not None and float(da @ db) >= DINO_MISMO

    def _puestos(self):
        """(8-dic, MEDIDO con cProfile en la boda 27-nov: el plan de las 4 duraciones 73 s, de ellos parecido_otra 42 s
        en 253.000 llamadas —un producto de numpy por cada plano ya puesto— y _cuentas_iguales 21 s, que apilaba
        puestos_clip de nuevo en cada llamada) puestos_clip (que SOLO crece: _pieza) apilado una vez en una matriz que
        crece con él: (n, matriz[:n], ids de ruta[:n], {ruta: id})."""
        import numpy as np
        n = len(self.puestos_clip)
        c = self.__dict__.get("_mat_puestos")
        if c is None or c[0] > n:
            c = [0, None, np.zeros(0, dtype=np.int32), {}]
            self._mat_puestos = c
        if c[0] < n:
            nuevos = self.puestos_clip[c[0]:]
            filas = np.stack([o for _, o in nuevos])
            ids = np.array([c[3].setdefault(r, len(c[3])) for r, _ in nuevos], dtype=np.int32)
            if c[1] is None:
                cap = max(64, 2 * n)
                c[1] = np.empty((cap, filas.shape[1]), dtype=filas.dtype)
                c[2] = np.empty(cap, dtype=np.int32)
            elif n > len(c[1]):                  # sin sitio: el doble
                cap = 2 * n
                m2, i2 = np.empty((cap, c[1].shape[1]), dtype=c[1].dtype), np.empty(cap, dtype=np.int32)
                m2[:c[0]], i2[:c[0]] = c[1][:c[0]], c[2][:c[0]]
                c[1], c[2] = m2, i2
            c[1][c[0]:n], c[2][c[0]:n] = filas, ids
            c[0] = n
        return n, c[1][:n], c[2][:n], c[3]

    def _claves_seguras(self, v):
        """(mejora 404) [(segundo, clave)] de los pasos del día que CLIP vio SEGUROS en la toma, en su momento del día."""
        cache = self.__dict__.setdefault("_claves_seg", {})
        r = cache.get(v["ruta"])
        if r is None:
            import nota_plan
            r = []
            for c in (v.get("ia_tomas") or {}).get("clave") or []:
                try:
                    t, k, p = float(c[0] or 0.0), str(c[1]).lower(), float(c[2])
                except (TypeError, ValueError, IndexError):
                    continue
                es_x = len(c) > 3 and c[3] == "x-clip"
                if es_x and k in CLAVES_QUIETAS and _mejora(1442):
                    continue                     # (mejora 1442) X-CLIP ve ACCIONES: en un paso quieto no cuenta
                tope = XCLIP_CLAVE_SEGURA if es_x else CLIP_CLAVE_SEGURA
                if k in nota_plan.CLAVES_HISTORIA and p >= tope and \
                        nota_plan.clave_en_su_momento(k, self.momento_en(v, t), TIPO_EVENTO):
                    r.append((t, k))
            cache[v["ruta"]] = r
        return r

    def bono_clave(self, v, x, l):
        """(mejora 404) CLAVE_EN_PLANO_BONO si [x, x + l] enseña un paso del día seguro que el capítulo aún no tiene."""
        vistas = getattr(self, "claves_zona", None)
        if vistas is None or not _mejora(404):
            return 0.0
        for t, k in self._claves_seguras(v):
            if k not in vistas and x + 0.3 <= t <= x + l - 0.3:
                return CLAVE_EN_PLANO_BONO
        return 0.0

    def ya_en_otra(self, v, x, l):
        """(mejora 347) OTRA_VERSION_CASTIGO por la parte de [x, x + l] que ya salió en la otra versión corta (1 / 3 min)."""
        ws = self.de_otra_version.get(v["ruta"]) if not self.es_largo() else None
        if not ws or l <= 0:
            return 0.0
        pisa = sum(max(0.0, min(x + l, b) - max(x, a)) for a, b in ws)
        return OTRA_VERSION_CASTIGO * min(1.0, pisa / l)

    def parecido_otra(self, v, t):
        """(30-nov) CLIP_CASTIGO si en el segundo t la toma v muestra lo MISMO que un plano ya puesto de OTRA toma
        (otra camara en el mismo instante: el limite de escenas solo veia la misma camara); 0 si no."""
        if not self.puestos_clip:
            return 0.0
        h = self.clip_en(v, t)
        if h is None:
            return 0.0
        _n, mat, ids, id_de = self._puestos()       # (8-dic) un solo producto contra todos los puestos
        return CLIP_CASTIGO if bool(((mat @ h >= CLIP_MISMA) & (ids != id_de.get(v["ruta"], -1))).any()) else 0.0

    def _cuentas_iguales(self, v, umbral=IGUAL_SEGUIDA_CLIP, otras=True):
        """(7-dic, VISTO en el de 1 min de la boda 14-nov: las letras LOVE tres veces en la fiesta —dos de la 043 y una de
        la 044, dos tomas desde casi el mismo sitio que para la huella eran dos escenas—) Por cada cuadro de CLIP de la
        toma v, cuantos planos ya puestos de OTRAS tomas se ven como el mismo plano (>= IGUAL_SEGUIDA_CLIP): cuentan para
        el tope de la escena (escena_llena). (tiempos, cuentas) o None. umbral/otras=False: con otro parecido y contando
        tambien los de la misma toma (el tope de un objeto: _objeto_lleno).
        (8-dic) Lo ya contado se guarda por toma y solo se suman los planos puestos desde la vez anterior."""
        if not self.puestos_clip or self.clip_en(v, 0.0) is None:
            return None
        h = self._clip.get(self._clip_ruta.get(v["ruta"]))
        if not h or not h[0]:
            return None
        n, mat, ids, id_de = self._puestos()
        guardadas = self.__dict__.setdefault("_cuentas_guardadas", {})
        clave = (v["ruta"], umbral, otras)
        hecho, cuentas = guardadas.get(clave, (0, None))
        if hecho > n:                            # (no pasa: puestos_clip solo crece) desde cero
            hecho, cuentas = 0, None
        tiempos, m = h
        if hecho < n:
            nuevas, ids_n = mat[hecho:], ids[hecho:]
            if otras:
                nuevas = nuevas[ids_n != id_de.get(v["ruta"], -1)]
            suma = (m @ nuevas.T >= umbral).sum(axis=1) if len(nuevas) else None
            if suma is not None:
                cuentas = suma if cuentas is None else cuentas + suma
            guardadas[clave] = (n, cuentas)
        if cuentas is None:                      # todos los puestos son de la misma toma (otras=True): como antes
            return None
        return tiempos, cuentas

    def _objeto_lleno(self, v, x, lf, cuentas):
        """(7-dic, VISTO en el de 1 min de la boda 14-nov: las letras LOVE tres veces en la fiesta, dos de la 043 y una
        de la 044) Un OBJETO (el plano sin gente: _sin_gente) que ya salio MAX_USOS_ESCENA veces desde casi el mismo
        sitio en la version (CLIP >= IGUAL_OBJETO_CLIP, de cualquier toma: cuentas = _cuentas_iguales(v,
        IGUAL_OBJETO_CLIP, otras=False)) no vuelve a entrar. Con gente no cuenta (dos camaras del mismo baile son otro
        angulo). MEDIDO: con el sujeto amplio (0,82 y sujeto_max) el de 3 min de la misma boda bajaba de 98 a 94."""
        if cuentas is None:
            return False
        if self._cuenta_en(cuentas, x + lf / (2.0 * self.fps)) < MAX_USOS_ESCENA:
            return False
        return self._sin_gente({"tipo": v["tipo"], "item": v, "ini": x, "dur_f": lf})

    @staticmethod
    def _cuenta_en(cuentas, t):
        """(7-dic) La cuenta de _cuentas_iguales en el segundo t (el cuadro mas cercano, como clip_en)."""
        if cuentas is None:
            return 0
        tiempos, c = cuentas
        paso = (tiempos[-1] - tiempos[0]) / (len(tiempos) - 1) if len(tiempos) > 1 else 0.0
        j = int(round((t - tiempos[0]) / paso)) if paso > 0 else 0
        return int(c[max(0, min(len(tiempos) - 1, j))])

    def clip_pieza(self, p):
        """(30-nov) La huella de CLIP de lo que muestra una pieza (el medio del plano; la foto) o None."""
        it = p.get("item") or {}
        if not it.get("ruta"):
            return None
        if p.get("tipo") == "foto":
            return self.clip_en(it, 0.0)
        return self.clip_en(it, float(p.get("ini") or 0.0) + p.get("dur_f", 0) / (2.0 * self.fps))

    @staticmethod
    def _protegida(p):
        return bool(p.get("sincro") or p.get("habla") or p.get("final") or p.get("heroe") or p.get("intro")
                    or p.get("dron_clave") or p.get("multicam") or p.get("rampa") or p.get("reaccion")
                    or p.get("toma_final") or p.get("bloque_clave"))

    def variar_por_imagen(self, piezas, foto_max_s=None):
        """(30-nov, VISTO en la hoja del de 30 min de la boda 14-nov ZONA 11: el vestido colgado 6 veces en minuto y
        medio —9 clips distintos del celular—, las sillas vacias del altar 5 seguidas, el pastel 5 al final) Un plano que
        SE VE casi igual (CLIP >= VARIEDAD_CLIP) a alguno de los VARIEDAD_VENTANA de antes se cambia por una foto o toma
        de ese momento, cercana en la hora, que se vea distinta (cobertura con `evitar`). foto_max_s (6-dic, VISTO en el
        resumen del de 15 min del XV 21-nov: un plano de 6,7 s cambiado por una FOTO de 6,7 s): un plano mas largo no
        se cambia por una foto. Devuelve cuantos cambio."""
        n, prev, prevd = 0, [], []
        todas = getattr(self, "huellas_version", None)
        if todas is None:
            todas = self.huellas_version = []
        tope = getattr(self, "sujeto_max", SUJETO_MAX_DEFECTO)
        total_f = sum(p["dur_f"] for p in piezas) or 1
        # (8-dic noche, VISTO con la nota del plan del 1 min de la boda 27-nov: tras el reparto —que topa posados—
        # este cambio «por otro que se ve distinto» metía discursos en la mesa: 9 de los 20 planos de la fiesta) lo
        # que pasa del tope de su clase (posado, discurso) se cambia aquí por otra toma del momento que no lo sea
        topes_c = _topes_clase(len(piezas), self.es_largo())
        van_c = {}
        for k, p in enumerate(piezas):
            h = self.clip_pieza(p)
            cerca = prev[-VARIEDAD_VENTANA:]
            clase = _clase_pieza(p)
            sobra_posa = bool(clase) and van_c.get(clase, 0) >= topes_c[clase] and not self._protegida(p)
            # (1.9.28, VISTO en el de 15 min de la boda 14-nov: el vestido colgado ~18 veces en los primeros 4,5 min, 9
            # clips distintos que se ven igual) ademas de los de al lado, el MISMO sujeto en toda la version: tope
            iguales = [o for o in todas if float(h @ o) >= VARIEDAD_SUJETO_CLIP] if h is not None else []
            # (16-dic, mejora 2304) o el mismo sitio y ángulo que uno de al lado según DINOv2 (si los dos la tienen)
            dp = self.dino_pieza(p)
            cerca_d = [o for o in prevd[-VARIEDAD_VENTANA:] if o is not None]
            mismo_d = dp is not None and bool(cerca_d) and max(float(dp @ o) for o in cerca_d) >= DINO_MISMO
            if sobra_posa or (h is not None and not self._protegida(p) and (
                    (cerca and max(float(h @ o) for o in cerca) >= VARIEDAD_CLIP) or mismo_d
                    or len(iguales) >= tope)):
                cerca = cerca + iguales[-8:]
                nueva = None
                # primero lo otro (foto <-> video); (1.9.34) en 15/30 primero otra TOMA (el video del evento, no fotos)
                orden_f = (False, True)          # (1.9.34) primero otra TOMA (el video del evento), en todas
                # (2-dic, «rellena con fotos»: el vestido colgado ~10 veces en el de 30 min de la boda 14-nov) un sujeto
                # que ya pasó su tope en la versión puede cambiarse por una foto hasta FOTOS_PARTE_FALTA
                parte_f = (FOTOS_PARTE_FALTA if len(iguales) >= tope else FOTOS_PARTE_LARGO) if self.es_largo() \
                    else FOTOS_PARTE_CORTO
                if p["tipo"] != "foto" and sum(q["dur_f"] for q in piezas if q["tipo"] == "foto") + p["dur_f"] > \
                        parte_f * total_f:
                    orden_f = (False,)           # (1.9.34) ya hay fotos de sobra: se queda el video
                # (21-dic, mejora 2388; REGLA de la persona: «solo rellenas con fotos si es necesario para llegar a los
                # tiempos»; MEDIDO en el de 15 min de la boda 19-dic: 30 de sus 46 fotos —2:36— entraban AQUÍ, en vez de
                # un plano de video que se parecía al de al lado, con 53 min grabados) en 15/30 un video que solo se
                # PARECE al vecino se cambia por otra toma o se queda: la foto, solo si ese sujeto ya pasó su tope
                if self.es_largo() and p["tipo"] != "foto" and len(iguales) < tope and _mejora(2388):
                    orden_f = (False,)
                # (6-dic, VISTO en la hoja de 1 min: el plano cambiado «por otro que se ve distinto» era otra parte de la
                # toma de al lado = dos planos seguidos de la misma toma) ni la de antes ni la de después
                lado = {(q.get("item") or {}).get("ruta") for q in piezas[max(0, k - 1):k + 2] if q is not p}
                # (14-dic, VISTO en el de 1 min de la boda 14-nov: el cambio «por otro que se ve distinto» traía la 069
                # —la novia con el micrófono, 8 s— que ya iba 4 planos antes, con ~40 tomas de ceremonia sin usar)
                # primero una toma que no esté ya en el capítulo; si no hay, como antes (solo no la de al lado)
                ya = {(q.get("item") or {}).get("ruta") for q in piezas if q is not p} | lado
                ya.discard(None)
                lados = (ya, lado) if ya != lado else (lado,)
                # el reemplazo no puede ser de una clase que ya llenó su tope (ni de la que sobra)
                hay_c = {}
                for q in piezas:
                    if q is not p and _clase_pieza(q):
                        hay_c[_clase_pieza(q)] = hay_c.get(_clase_pieza(q), 0) + 1
                llenas = {c for c in topes_c if hay_c.get(c, 0) >= topes_c[c]} | ({clase} if sobra_posa else set())
                sin_posados = (lambda v_, _ll=llenas: _clase_toma(v_) in _ll) if llenas else False
                for sin_t, foto in [(s, f) for s in lados for f in orden_f]:
                    if foto and foto_max_s and p["dur_f"] > foto_max_s * self.fps:
                        continue
                    # (7-dic) un plano SIN gente que pasa el tope de su sujeto (el vestido colgado) se cambia por otro
                    # sujeto; con gente no (en la fiesta todo el baile se parece: quedaria pura decoracion)
                    nueva = self.cobertura(p.get("momento"), p.get("orden"), None, p["dur_f"], foto=foto, evitar=cerca,
                                           sin=sin_t, sujeto=iguales if len(iguales) >= tope and self._sin_gente(p)
                                           else None, lleno=(todas, tope), sin_posados=sin_posados,
                                           evitar_d=cerca_d)
                    if nueva is not None:
                        break
                if nueva is not None:
                    nueva["variedad"] = True
                    self._soltar(p)
                    piezas[k] = nueva
                    h = self.clip_pieza(nueva)
                    dp = self.dino_pieza(nueva)
                    n += 1
                    clase = _clase_pieza(nueva)
            if clase:
                van_c[clase] = van_c.get(clase, 0) + 1
            if h is not None:
                prev.append(h)
                prevd.append(dp)
                todas.append(h)
        return n

    def _sin_gente(self, p):
        """(7-dic) El plano no muestra a nadie: una toma de decoracion o la IA de las tomas no vio ninguna cara en lo
        que se ve (`ia_tomas.emo`). Una foto o una toma sin mirar: no se sabe (False)."""
        v = p.get("item") or {}
        if p.get("tipo") == "foto" or not v.get("ruta"):
            return False
        if _es_decoracion(v):
            return True
        it = v.get("ia_tomas") or {}
        emo_t, paso_t = it.get("emo") or [], float(it.get("paso") or 0.0)
        if not emo_t or paso_t <= 0:
            return False
        x, l = float(p.get("ini") or 0.0), p["dur_f"] / float(self.fps)
        caras = emo_t[max(0, int(x / paso_t)):int(math.ceil((x + l) / paso_t)) + 1]
        return bool(caras) and max(caras) <= 0.0

    def se_ven_iguales(self, a, b):
        """(7-dic) Dos planos de tomas DISTINTAS que se ven como el mismo plano (CLIP >= IGUAL_SEGUIDA_CLIP)."""
        if a.get("item") is b.get("item"):
            return False
        ha, hb = self.clip_pieza(a), self.clip_pieza(b)
        return (ha is not None and hb is not None and float(ha @ hb) >= IGUAL_SEGUIDA_CLIP) or self.mismo_sitio(a, b)

    def apartar_iguales(self, piezas, alcance=4):
        """(7-dic, VISTO en el de 3 min de la boda 14-nov: las letras LOVE de la 043 y de la 044 —dos tomas desde casi el
        mismo sitio, CLIP 0,97— seguidas en la fiesta: se ve como un salto, y variar_por_imagen no tenia con que
        cambiarlas) Dos planos seguidos de tomas DISTINTAS que se ven como el mismo plano (CLIP >= IGUAL_SEGUIDA_CLIP) se
        apartan, y a dos de distancia (LOVE, copas, LOVE) tambien se alejan: un plano cercano (hasta `alcance` puestos)
        cambia de puesto si asi la lista queda mejor (ni la misma toma ni el mismo encuadre seguidos, ni un ida y vuelta
        A-B-A de mas; a igual mejora, lo que menos se mueve). Solo se mueven y se corren planos sin marca (PIEZA_MOVIBLE:
        no los en vivo, con voz, el heroe ni los bloques de fotos) y no se cruza el paso del vals a la fiesta loca.
        (7-dic, VISTO en el de 3 min de la boda 14-nov: el vestido colgado 008-009 y 023-052 seguidos, sin otro con
        que cambiarlo) dos planos SIN gente del mismo sujeto (CLIP >= SUJETO_SEGUIDO_CLIP) seguidos tambien se
        separan. El costo de cada prueba se mide solo donde cambia y cada par se compara una vez (los de 15 y 30 min
        tienen cientos de planos).
        Devuelve (cuantos aparto, cuantos pares seguidos quedan)."""
        h = {id(p): self.clip_pieza(p) for p in piezas}
        hd = {id(p): self.dino_pieza(p) for p in piezas}         # (mejora 2304)
        sola, memo = {}, {}

        def mismo_d(a, b):     # el mismo sitio y ángulo según DINOv2 (los dos con su huella)
            da, db = hd.get(id(a)), hd.get(id(b))
            return da is not None and db is not None and float(da @ db) >= DINO_MISMO

        def sin_gente(p):
            if id(p) not in sola:
                sola[id(p)] = self._sin_gente(p)
            return sola[id(p)]

        def parecido(a, b):
            ha, hb = h.get(id(a)), h.get(id(b))
            return -1.0 if ha is None or hb is None else float(ha @ hb)

        def igual(a, b):
            return a.get("item") is not b.get("item") and (parecido(a, b) >= IGUAL_SEGUIDA_CLIP or mismo_d(a, b))

        def par(a, b):        # dos seguidos: 10 el mismo trozo, 3 el mismo encuadre, 2 el mismo sujeto sin gente
            clave = (id(a), id(b))
            if clave not in memo:
                if self._parecidas(a, b):
                    c = 10
                elif a.get("item") is b.get("item"):
                    # (14-dic, mejora 243 de las 200; VISTO en el resumen del de 15 min: la 087 dos veces seguida, un
                    # salto) la misma toma seguida, en dos trozos movibles, también se aparta si hay con qué (en los
                    # capítulos de 15/30 orden_del_dia ya los junta en un plano; lo en vivo no se mueve)
                    c = 4 if _mejora(243) and movible(a) and movible(b) else 0
                else:
                    x = parecido(a, b)
                    c = 3 if x >= IGUAL_SEGUIDA_CLIP or mismo_d(a, b) else \
                        2 if x >= SUJETO_SEGUIDO_CLIP and sin_gente(a) and sin_gente(b) else 0
                memo[clave] = c
            return memo[clave]

        def ida_vuelta(a, b):  # a dos de distancia: A-B-A
            clave = ("aba", id(a), id(b))
            if clave not in memo:
                memo[clave] = 1 if a.get("item") is b.get("item") or igual(a, b) else 0
            return memo[clave]

        def costo(lista, desde=1):
            c = 0
            for k in range(max(1, desde), len(lista)):
                c += par(lista[k - 1], lista[k])
                if k >= 2:
                    c += ida_vuelta(lista[k - 2], lista[k])
            return c

        def movible(p):
            return not self._protegida(p) and not (set(p) - PIEZA_MOVIBLE)

        movidos, n = 0, len(piezas)
        for _ in range(n):
            mejor = None
            for k in range(1, n):
                # (14-dic, mejora 248 de las 200; VISTO en el de 3 min de la boda 14-nov: 081-076-081 al cerrar la
                # ceremonia) también la MISMA toma a dos de distancia: el ida y vuelta se aparta si hay con qué
                aba = k >= 2 and piezas[k - 2].get("item") is piezas[k].get("item") and _mejora(248)
                # (mejora 243) y la misma toma seguida, aunque se vea como el mismo trozo (costo 10)
                mismo = piezas[k - 1].get("item") is piezas[k].get("item") and piezas[k]["tipo"] != "foto" \
                    and _mejora(243)
                if par(piezas[k - 1], piezas[k]) not in (2, 3, 4) and not (k >= 2 and igual(piezas[k - 2], piezas[k])) \
                        and not aba and not mismo:
                    continue
                cerca_k = range(max(0, k - 2 - alcance), min(n, k + 1 + alcance))
                for j in cerca_k:                    # el plano j pasa al puesto i
                    for i in cerca_k:
                        if i == j:
                            continue
                        lo, hi = min(i, j), max(i, j)
                        tramo = piezas[lo:hi + 1]        # lo que se mueve o se corre
                        if not all(movible(q) for q in tramo) or len({bool(q.get("fiesta_ritmo")) for q in tramo}) > 1:
                            continue
                        a0 = max(0, lo - 2)              # solo cambia el costo de lo + 2 a cada lado
                        antes = piezas[a0:min(n, hi + 3)]
                        despues = list(antes)
                        despues.insert(i - a0, despues.pop(j - a0))
                        d = costo(despues, lo - a0) - costo(antes, lo - a0)
                        if d < 0 and (mejor is None or (d, abs(i - j)) < mejor[:2]):
                            mejor = (d, abs(i - j), j, i)
            if mejor is None:
                break
            piezas.insert(mejor[3], piezas.pop(mejor[2]))
            movidos += 1
        return movidos, sum(1 for a, b in zip(piezas, piezas[1:]) if igual(a, b))

    def _soltar(self, p):
        """(6-dic, VISTO: la toma del baile cambiada «por otra que se ve distinta» seguía contando como usada y no volvía
        a entrar en la fiesta, con solo 3 tomas de baile en el evento) El plano p ya no va: su toma recupera ese uso y
        esos segundos."""
        ruta = (p.get("item") or {}).get("ruta")
        if p.get("tipo") == "foto" or not ruta:
            return
        ini, tramos = float(p.get("ini") or 0.0), self.usados.get(ruta) or []
        for k, (a, _b) in enumerate(tramos):
            if abs(a - ini) < 0.05:
                del tramos[k]
                if self.usos.get(ruta, 0) > 0:
                    self.usos[ruta] -= 1
                return

    def cobertura(self, momento, hora, ref, dur_f, foto=True, evitar=None, sin=(), sujeto=None, lleno=None,
                  sin_posados=False, evitar_d=None):
        """(30-nov, la persona: «que las tomas del video se acompañen con las fotos de ese momento relacionado» en los
        de 15 y 30, «con la voz original o tomas largas donde hay audio») Una pieza de ESE momento para ir bajo una voz:
        la foto (foto=True) o el tramo libre de otra toma mas cercano en la hora, y entre los cercanos el que mas se
        parece a lo que se oye (huella de CLIP `ref` de quien habla). None si no hay nada a menos de COBERTURA_LEJOS_S."""
        import math as _m
        if self.sin_fotos():                     # (mejora 2001) la película: bajo la voz, otra toma; nunca una foto
            foto = False

        def cerca(dt):
            return _m.exp(-abs(dt) / COBERTURA_ESCALA_S)

        def parecido(h):
            return 0.0 if ref is None or h is None else max(0.0, float(h @ ref))

        def repetida(h, d=None):               # (30-nov) se ve igual a lo que hay al lado (variar_por_imagen)
            if h is None:
                return False
            # (16-dic, mejora 2304) o, con DINOv2, desde el mismo sitio y ángulo que lo de al lado (evitar_d)
            if d is not None and evitar_d and max(float(d @ o) for o in evitar_d) >= DINO_MISMO:
                return True
            # (7-dic, VISTO en el de 3 min de la boda 14-nov: el vestido colgado 5 de 9 planos del maquillaje; el que
            # pasaba su tope se cambiaba por OTRO vestido, a 0,85 del primero) si el plano se cambia por pasar el tope
            # de su sujeto (sujeto = sus huellas en la version), el nuevo tampoco puede ser ese sujeto
            return (bool(evitar) and max(float(h @ o) for o in evitar) >= VARIEDAD_CLIP) or \
                (bool(sujeto) and max(float(h @ o) for o in sujeto) >= VARIEDAD_SUJETO_CLIP)
        dice = self.dice

        def lo_dicho(h):                       # (2-dic, Plotline) muestra lo que se dice
            if dice is None or h is None:
                return 1.0
            return 1.0 + COBERTURA_DICE * _lim((float(h @ dice) - DICE_BASE) / DICE_ESCALA, 0.0, 1.0)
        l = dur_f / float(self.fps)
        if foto:
            mejor = None
            for f in self.fotos:
                if f["ruta"] in self.fotos_usadas or f.get("momento") != momento:
                    continue
                if (f.get("ia") or {}).get("util") is False or _gesto(f) <= 0:
                    continue
                try:
                    dt = (_hora(f) - hora).total_seconds() if hora is not None else 0.0
                except Exception:
                    dt = 0.0
                if abs(dt) > COBERTURA_LEJOS_S:
                    continue
                hf = self.clip_en(f, 0.0)
                if repetida(hf, self.dino_en(f, 0.0) if evitar_d else None):
                    continue
                it = f.get("ia_tomas") or {}
                sc = cerca(dt) * (1.0 + COBERTURA_PARECIDO * parecido(hf)) * lo_dicho(hf) * \
                    self.nota_bella((it.get("nota") or [None])[0]) * (1.0 + 0.2 * bool(f.get("prota")))
                if mejor is None or sc > mejor[0]:
                    mejor = (sc, f)
            if mejor is None:
                return None
            f = mejor[1]
            self.fotos_usadas.add(f["ruta"])
            return {"tipo": "foto", "item": f, "dur_f": dur_f, "orden": _hora(f), "momento": f.get("momento"),
                    "relleno": True, "cobertura": True, "hash": int(f["dhash"], 16) if f.get("dhash") else None}
        mejor = None
        for v in self.vids:
            if v["tipo"] != "video" or not self.puede_usar(v) or v["ruta"] in sin:
                continue
            if sin_posados and (sin_posados(v) if callable(sin_posados) else _es_posado(v)):
                continue
            # (6-dic, VISTO en la hoja de 1 min de la boda 14-nov: 4 planos de la FIESTA cambiados «por otros del momento»
            # eran de la ceremonia y del maquillaje) libres() solo filtra el momento en las tomas partidas en tramos
            if momento and v.get("momento") != momento and not any(m == momento for _, _, m in v.get("tramos") or []):
                continue
            for a, b in self.libres(v, [momento]):
                if b - a < l:
                    continue
                try:
                    t_h = (hora - _hora(v)).total_seconds() if hora is not None else (a + b) / 2.0
                except Exception:
                    t_h = (a + b) / 2.0
                x = max(a, min(b - l, t_h - l / 2.0))
                try:
                    dt = (_hora(v, x + l / 2.0) - hora).total_seconds() if hora is not None else 0.0
                except Exception:
                    dt = 0.0
                if abs(dt) > COBERTURA_LEJOS_S:
                    continue
                if self.escena_llena(self.huella(v, x + l / 2.0), self.escenas_de(v),
                                     self._cuenta_en(self._cuentas_iguales(v), x + l / 2.0)):
                    continue
                pt = self.puntaje(v, x, l)
                if pt < umbral_plano(v):
                    continue
                hv = self.clip_en(v, x + l / 2.0)
                if repetida(hv, self.dino_en(v, x + l / 2.0) if evitar_d else None):
                    continue
                # (7-dic, VISTO en el de 3 min de la boda 14-nov: la novia maquillandose cambiada por OTRO vestido
                # colgado) lleno = (huellas de la version, tope): un plano sin gente de un sujeto que ya salio su tope
                # no entra
                if lleno and lleno[0] and hv is not None and \
                        sum(1 for o in lleno[0] if float(hv @ o) >= VARIEDAD_SUJETO_CLIP) >= lleno[1] and \
                        self._sin_gente({"tipo": v["tipo"], "item": v, "ini": x, "dur_f": dur_f}):
                    continue
                sc = pt * cerca(dt) * (1.0 + COBERTURA_PARECIDO * parecido(hv)) * lo_dicho(hv)
                if mejor is None or sc > mejor[0]:
                    mejor = (sc, v, x)
        if mejor is None:
            return None
        p = self._pieza(mejor[1], mejor[2], dur_f)
        p["cobertura"] = True
        return p

    def piso_falso(self, v, t):
        """(3-dic) Un «al piso» en el instante t que no lo es: camara firme y gente a la vista (la pista de baile en
        tripie, con luces en el suelo)."""
        tem = v.get("temblor") or []
        cerca = tem[max(0, int((t - 1.0) / PASO_CALIDAD)):int((t + 1.0) / PASO_CALIDAD) + 1]
        if not cerca or max(cerca) > PISO_FIRME_TEMBLOR:
            return False
        it = v.get("ia_tomas") or {}
        gente, paso = it.get("gente") or [], float(it.get("paso") or 0.0)
        if not gente or paso <= 0:
            return False
        k = int(round(t / paso))
        return k < len(gente) and float(gente[k] or 0.0) >= PISO_GENTE_MIN

    def malo_ia(self, v, x, dron=False):
        """_cuadro_malo, salvo el «piso» que no lo es (piso_falso: camara firme y gente a la vista)."""
        return _cuadro_malo(x, dron) and not (len(x) > 3 and x[3] == "piso" and self.piso_falso(v, x[0]))

    def piso_clip(self, v):
        """(3-dic) Los segundos de la toma (huellas de CLIP cada 2 s) que se ven al piso, al pasto o al techo: la toma
        de la cámara bajada o caminando que la IA grande no revisó. [] sin huellas o sin las frases."""
        if v.get("tipo") == "dron" or self.clip_en(v, 0.0) is None:
            return []
        h = self._clip.get(self._clip_ruta.get(v["ruta"]))
        tabla = _vectores_clip("piso", list(PISO_CLIP_MALO + PISO_CLIP_BIEN))
        if not h or len(tabla) < len(PISO_CLIP_MALO + PISO_CLIP_BIEN):
            return []
        import numpy as np
        tiempos, m = h
        T = np.stack([tabla[f] for f in PISO_CLIP_MALO + PISO_CLIP_BIEN])
        lg = 100.0 * (m @ T.T)
        pr = np.exp(lg - lg.max(axis=1, keepdims=True))
        pr /= pr.sum(axis=1, keepdims=True)
        malo = pr[:, :len(PISO_CLIP_MALO)].sum(axis=1)
        return [float(t) for t, p in zip(tiempos, malo) if p >= PISO_CLIP_MIN and not self.piso_falso(v, float(t))]

    @staticmethod
    def lo_que_dice(v, a, b):
        """Lo que se dice en la toma v entre a y b s (las oraciones de la transcripcion), o «»."""
        out = []
        for pa in v.get("pasajes") or []:
            for o in pa.get("oraciones") or []:
                if len(o) > 3 and o[1] > a and o[0] < b:
                    out.append(str(o[3]))
        return " ".join(out).strip()

    _dice_cache = {}

    def huella_dice(self, texto):
        """(2-dic, Plotline) La huella de CLIP de lo que se VE en lo que se dice (LO_QUE_SE_VE), o None si no se dice
        nada que se pueda ver o CLIP no esta."""
        import re as _re
        t = (texto or "").lower()
        frases = [en for pat, en in LO_QUE_SE_VE if _re.search(pat, t)]
        if not frases:
            return None
        clave = tuple(frases[:3])
        if clave in Planificador._dice_cache:
            return Planificador._dice_cache[clave]
        vec = None
        tabla = _vectores_lo_que_se_ve()
        m = [tabla[f] for f in clave if f in tabla]
        if m:
            import numpy as np
            vec = np.mean(np.stack(m), axis=0)
            vec = vec / max(1e-6, float(np.linalg.norm(vec)))
        Planificador._dice_cache[clave] = vec
        return vec

    def ia_tramos(self, v, n):
        """(1.5.7) 0-1 por medio segundo segun lo que vio la IA local a lo largo de la toma: donde vio el piso, la
        pantalla de una camara o algo borroso (±4 s), la toma vale mucho menos."""
        f = [1.0] * n
        inst = [x for x in (v.get("ia") or {}).get("instantes") or [] if len(x) >= 3]
        ts = sorted(x[0] for x in inst)
        paso = _mediana([b - a for a, b in zip(ts, ts[1:])]) if len(ts) > 1 else 3.0
        for x in inst:
            t = x[0]
            if self.malo_ia(v, x, v["tipo"] == "dron"):  # (16-nov) el tramo mismo ya queda fuera (vista); alrededor,
                for i in range(max(0, int((t - 4.0) / PASO_CALIDAD)), min(n, int((t + 4.0) / PASO_CALIDAD) + 1)):
                    f[i] = min(f[i], 0.6)                 # hasta 4 s, la camara aun se esta acomodando: vale menos
            elif x[2] is False and len(x) > 3 and x[3] in IA_BLANDOS:   # algo de gente delante: vale mucho menos
                for i in range(max(0, int((t - paso / 2.0) / PASO_CALIDAD)),
                               min(n, int(math.ceil((t + paso / 2.0) / PASO_CALIDAD)))):
                    f[i] = min(f[i], PESO_ESTORBO)
        for x in inst:                                   # (17-nov) donde la persona SONRIE, el tramo vale mas: ahi se corta
            if x[2] is not False and "sonrisa" in (x[1] or []):
                for i in range(max(0, int((x[0] - paso / 2.0) / PASO_CALIDAD)),
                               min(n, int(math.ceil((x[0] + paso / 2.0) / PASO_CALIDAD)))):
                    if f[i] >= 1.0:
                        f[i] = PESO_SONRISA
        return f

    def sucios(self, v):
        """(mejora 2313) [(desde, hasta, motivo)] lo que la 12B vio mal al revisar lo que puede ir en lento: «estorbo»
        (algo borroso delante), «espaldas» o «borrosa», entre los cuadros revisados limpios de cada lado
        (revision_lenta.poner_tramos). [] si la toma no se revisó (material de antes: como siempre)."""
        lim = (v.get("ia") or {}).get("limpio") or {}
        out = []
        for m in lim.get("malos") or ():
            try:
                t_s = float(m[0])
                out.append((float(m[3]), float(m[4]), str(m[1])) if len(m) > 4 else
                           (t_s - SUCIO_PASO_S, t_s + SUCIO_PASO_S, str(m[1])))
            except (TypeError, ValueError, IndexError):
                pass
        return out

    def sucio_en(self, v, a, l):
        """(mejora 2313) ¿El tramo [a, a+l] toca algo que la 12B vio delante, de espaldas o borroso?"""
        if not _mejora(2313):
            return False
        a, b = float(a), float(a) + float(l)
        return any(s_a < b - 1e-6 and s_b > a + 1e-6 for s_a, s_b, _m in self.sucios(v))

    def lento_sin_golpes(self, v, a, l):
        """(mejora 2310) ¿Ningún medio segundo del tramo [a, a+l] pasa de LENTO_TEMBLOR_PICO de temblor ni de
        LENTO_BARRIDO_PICO de barrido? (True con la mejora apagada). (mejora 2313) Y la 12B no vio en él nada delante,
        a nadie de espaldas ni nada borroso."""
        if self.sucio_en(v, a, l):
            return False
        if not _mejora(2310):
            return True
        tem = v.get("temblor") or []
        pan = (v.get("vista") or {}).get("pan") or []
        i0 = max(0, int(float(a) / PASO_CALIDAD))
        i1 = max(i0 + 1, int(math.ceil((float(a) + float(l)) / PASO_CALIDAD)))
        return (max([float(x) for x in tem[i0:i1]] or [0.0]) <= LENTO_TEMBLOR_PICO
                and max([math.hypot(q[0], q[1]) for q in pan[i0:i1]] or [0.0]) <= LENTO_BARRIDO_PICO)

    def media(self, serie, a, l):
        if not serie:
            return 0.0
        i0 = min(len(serie) - 1, max(0, int(a / PASO_CALIDAD)))
        i1 = min(len(serie), max(i0 + 1, int(math.ceil((a + l) / PASO_CALIDAD))))
        return sum(serie[i0:i1]) / float(i1 - i0)

    def _sin_lentos_seguidos(self, zonas, fps):
        """(14-dic, mejora 351 de las 200) Como mucho LENTOS_SEGUIDOS_MAX cámaras lentas seguidas en un capítulo: de una
        racha más larga vuelve a velocidad real el de menos emoción (nunca el héroe, el final ni un tramo de rampa). Lo
        lento se nota por contraste. Devuelve cuántos quitó."""
        if not _mejora(351):
            return 0
        quitados = 0
        for _n, _a, _b, piezas in zonas:
            rachas, racha = [], []
            for p in piezas + [None]:
                if p is not None and p["tipo"] != "foto" and (p.get("vel") or 1.0) < 1.0 and not p.get("conformado"):
                    racha.append(p)
                else:
                    if len(racha) > LENTOS_SEGUIDOS_MAX:
                        rachas.append(racha)
                    racha = []
            while rachas:                        # al quitar uno, la racha se parte en dos: se revisan las dos
                racha = rachas.pop()
                sueltos = [q for q in racha if not (q.get("heroe") or q.get("final") or q.get("rampa"))]
                if not sueltos:
                    continue
                q = min(sueltos, key=lambda q: self.media(self.emocion(q["item"]), q["ini"], q["dur_f"] / float(fps)))
                q.pop("vel", None)
                q.pop("lento_natural", None)
                quitados += 1
                k = racha.index(q)
                rachas += [r for r in (racha[:k], racha[k + 1:]) if len(r) > LENTOS_SEGUIDOS_MAX]
        return quitados

    def marcar_efectos(self, zonas, fps, max_lentos, natural=0.0, partes_musica=None):
        """Despues de cortar al ritmo: camara lenta (Speed Warp de Resolve) en los planos mas emotivos y estabilizador
        en los que tiemblan. Pone p['vel'] (0,4-0,5) y p['estabilizar']. natural (1.8.7): parte de los planos de cada
        capitulo que van en LENTO NATURAL (grabados a 48 c/s o mas: se ven lentos sin inventar cuadros).
        partes_musica (15-dic, mejora 328 de las 200: «la cámara lenta solo donde la música baja»): [(cuadro ini, fin,
        energía 0-1)] de la canción en la línea (ritmo.ULTIMO["partes"]): en lo más fuerte (>= LENTO_ENERGIA_MAX) no va
        lento y, entre parecidos, primero lo que cae donde la música está más suave."""
        energia = {}
        if partes_musica and _mejora(328):
            for _n, z0_e, _z1, piezas_e in zonas:
                pos = z0_e
                for p in piezas_e:
                    medio = pos + p["dur_f"] // 2
                    e_m = next((e for a, b, e in partes_musica if a <= medio < b), None)
                    if e_m is not None:
                        energia[id(p)] = e_m
                    pos += p["dur_f"]
        cand, con_ella, con_habla, agrandadas, grabadas = [], [], 0, 0, 0
        largos = set()                           # (mejora 2007) planos de más de LENTO_MAX_S que no van lentos
        natural_viejo = natural                  # (mejora 1699) lo que dejaba el bucle de abajo en `natural`
        for nombre, _, _, piezas in zonas:
            for p in piezas:
                if p["tipo"] != "video" or p.get("sincro") or p.get("heroe") or p.get("fiesta_ritmo"):
                    continue                     # (3-dic) el pachangón va a velocidad real, al ritmo
                v = p["item"]
                if _lenta_grabada(v):            # (mejora 2002) ya es cámara lenta: a su velocidad
                    grabadas += 1
                    continue
                l = p["dur_f"] / float(fps)
                e = self.media(self.emocion(v), p["ini"], l)
                # camara lenta donde pasa algo (aplausos, gritos, una frase clave) y la toma esta firme: lento sobre
                # una toma que tiembla o barre solo alarga el defecto. (16-nov) Y en 24-30 fps el Speed Warp inventa
                # los cuadros: con la camara moviendose deforma la imagen (el «efecto raro»): ahi, solo muy firme
                # (16-dic, mejora 1699 de las 1000) antes se llamaba `natural` y pisaba el parámetro: el lento natural
                # de 15/30 salía en TODOS los planos o en ninguno según la última toma mirada (60 c/s o no)
                es_natural = (v.get("fps") or 30) >= 48
                natural_viejo = es_natural
                pan = [math.hypot(q[0], q[1]) for q in (v.get("vista") or {}).get("pan") or []]
                firme = (self.media(v.get("temblor") or [], p["ini"], l) <= (LENTO_TEMBLOR_MAX if es_natural
                                                                            else LENTO_TEMBLOR_WARP)
                         and self.media(pan, p["ini"], l) <= (BARRIDO_MAX / 2.0 if es_natural else LENTO_BARRIDO_WARP)
                         and self.lento_sin_golpes(v, p["ini"], l))
                if energia.get(id(p), 0.0) >= LENTO_ENERGIA_MAX:
                    continue                     # (mejora 328) en lo más fuerte de la canción, a velocidad real
                if _mejora(1667) and self._habla_media(v, p["ini"], l) > HABLA_LENTO_MAX:
                    con_habla += 1               # (mejora 1667 de las 1000) quien habla, nunca en lento: boca de goma
                    continue
                if nombre in ("IGLESIA", "FIESTA", "APERTURA") and l >= LENTO_MIN_S and firme:
                    if l > LENTO_MAX_S and _mejora(2007):
                        largos.add(id(p))        # (mejora 2007) un lento de más de 8 s se arrastra: a su velocidad
                        continue
                    if not es_natural and _agrandada(v) > LENTO_AGRANDADA_MAX and _mejora(1676):
                        agrandadas += 1          # (mejora 1676 de las 1000) lento inventado + agrandado: se ensucia
                        continue
                    if e >= UMBRAL_LENTO_MIN:
                        cand.append((e, nombre, p))
                    elif v.get("prota"):         # sin emocion en el audio, pero sale la persona festejada
                        con_ella.append((self.puntaje(v, p["ini"], l), nombre, p))
        lentos, por_zona = sum(1 for _, _, _, ps in zonas for p in ps
                               if p.get("heroe") and not _lenta_grabada(p.get("item"))), {}
        tope_zona = max(1, int(math.ceil(max_lentos * LENTO_PARTE_ZONA)))

        # (8-dic, mejora 35) entre momentos parecidos, primero lo grabado a 48 c/s o más: su lento es de verdad (sin
        # que Speed Warp invente cuadros, sin deformar); el umbral de emoción no cambia, solo el orden
        def orden(t):
            return -(t[0] + (LENTO_NATURAL_BONO if (t[2]["item"].get("fps") or 30) >= 48 else 0.0)
                     - LENTO_ENERGIA_PESO * energia.get(id(t[2]), 0.5 if energia else 0.0))
        for umbral in (UMBRAL_LENTO, UMBRAL_LENTO_MIN):          # primero los claros; si faltan, los siguientes
            for e, nombre, p in sorted(cand, key=orden):
                if lentos >= max_lentos:
                    break
                if e < umbral or p.get("vel") or por_zona.get(nombre, 0) >= tope_zona:
                    continue
                vf = p["item"].get("fps") or 30
                p["vel"] = 0.4 if vf >= 48 else 0.5      # 60 fps: lento natural; 24-30 fps: Speed Warp inventa cuadros
                por_zona[nombre] = por_zona.get(nombre, 0) + 1
                lentos += 1
        # si el audio no marco bastantes momentos (un evento con musica alta todo el rato), se completa hasta el 70 %
        # con las mejores tomas firmes donde sale la persona festejada (la reconocio DaVinci)
        for _, nombre, p in sorted(con_ella, key=orden):
            if lentos >= int(math.ceil(max_lentos * 0.7)):
                break
            if p.get("vel") or por_zona.get(nombre, 0) >= tope_zona:
                continue
            p["vel"] = 0.4 if (p["item"].get("fps") or 30) >= 48 else 0.5
            por_zona[nombre] = por_zona.get(nombre, 0) + 1
            lentos += 1
        # (1.8.7, la persona: «aplica técnicas de cámara lenta») LENTO NATURAL en los videos largos: como en las
        # peliculas de boda, lo grabado a 48 c/s o mas va lento (al 40 % con 60 c/s) sin que Resolve invente cuadros.
        # Los firmes primero por emocion, la persona festejada y lo bonito que vio la IA. Nunca quien habla con su
        # voz, ni el resumen del principio (va al ritmo), ni el plano final (ya va lento).
        if not _mejora(1699):
            natural = natural_viejo              # (mejora 1699 apagada) la conducta de antes
        if natural > 0:
            for nombre, _, _, piezas in zonas:
                if nombre not in ZONAS:
                    continue
                videos = [p for p in piezas if p["tipo"] != "foto"]
                ya = sum(1 for p in videos if p.get("vel"))
                tope = int(round(len(videos) * natural))
                cand_n = []
                for p in videos:
                    v = p["item"]
                    vf = float(v.get("fps") or 30)
                    l = p["dur_f"] / float(fps)
                    if p.get("vel") or p.get("sincro") or p.get("heroe") or p.get("final") or vf < 48 or l < LENTO_MIN_S \
                            or energia.get(id(p), 0.0) >= LENTO_ENERGIA_MAX or _lenta_grabada(v):
                        continue
                    if l > LENTO_MAX_S and _mejora(2007):
                        largos.add(id(p))        # (mejora 2007) tampoco el lento natural de más de 8 s
                        continue
                    if _mejora(1667) and self._habla_media(v, p["ini"], l) > HABLA_LENTO_MAX:
                        con_habla += 1           # (mejora 1667) tampoco en lento natural
                        continue
                    pan = [math.hypot(q[0], q[1]) for q in (v.get("vista") or {}).get("pan") or []]
                    if self.media(v.get("temblor") or [], p["ini"], l) > LENTO_TEMBLOR_MAX or \
                            self.media(pan, p["ini"], l) > BARRIDO_MAX / 2.0 or not self.lento_sin_golpes(v, p["ini"], l):
                        continue
                    belleza = float(((v.get("ia") or {}).get("belleza")) or 5) / 10.0
                    sc = self.media(self.emocion(v), p["ini"], l) + (0.35 if v.get("prota") else 0.0) + 0.3 * belleza
                    cand_n.append((sc, p))
                for _, p in sorted(cand_n, key=lambda t: -t[0]):
                    if ya >= tope:
                        break
                    vf = float(p["item"].get("fps") or 60)
                    p["vel"] = round(max(0.25, min(0.5, fps / vf)), 3)
                    p["lento_natural"] = True
                    lentos += 1
                    ya += 1
        lentos -= self._sin_lentos_seguidos(zonas, fps)
        if con_habla:
            print("  %d plano%s con alguien hablando no van en cámara lenta (mejora 1667)." % (
                con_habla, "" if con_habla == 1 else "s"))
        if grabadas:
            print("  %d plano%s ya grabado%s en cámara lenta: a su velocidad, sin ralentizar otra vez (mejora 2002)." % (
                grabadas, "" if grabadas == 1 else "s", "" if grabadas == 1 else "s"))
        if largos:
            print("  %d plano%s de más de %g s sin cámara lenta: el lento se arrastra (mejora 2007)." % (
                len(largos), "" if len(largos) == 1 else "s", LENTO_MAX_S))
        if agrandadas:
            print("  %d plano%s agrandado%s en el 9:16 sin cámara lenta inventada (mejora 1676): solo lento natural." % (
                agrandadas, "" if agrandadas == 1 else "s", "" if agrandadas == 1 else "s"))
        for _, _, _, piezas in zonas:
            for p in piezas:
                if p["tipo"] == "foto" or p["tipo"] == "dron":
                    continue
                l = p["dur_f"] / float(fps) * p.get("vel", 1.0)
                if de_cabeza(p["item"]):          # (1.8.7) medida derecha y aplicada de cabeza: empeoraria
                    continue
                if UMBRAL_TEMBLOR <= self.media(p["item"].get("temblor") or [], p["ini"], l) <= TEMBLOR_ESTABILIZAR_MAX:
                    p["estabilizar"] = True
        return lentos, sum(1 for _, _, _, ps in zonas for p in ps if p.get("estabilizar"))

    def foto_final(self, dur_f):
        """La imagen del FINAL: la mejor foto del evento (las del fotografo son retratos cuidados de la persona
        festejada), de la ceremonia o la fiesta si hay, bien expuesta y sin quemar: la mas nitida. Va con zoom lento
        y la tarjeta final encima. Devuelve la pieza o None si no hay ninguna foto que valga."""
        cand = [f for f in self.fotos if f.get("nitidez") is not None and f.get("quemado", 0.0) < 0.08
                and 0.22 <= f.get("brillo", 0.5) <= 0.62]
        if VERTICAL:
            # (16-nov) en 9:16 una foto horizontal se recorta al centro: en la boda la imagen final quedo con el padre
            # (al centro) y sin los novios. Solo fotos verticales; si no hay, el mejor plano de video (heroe)
            cand = [f for f in cand if not f.get("horizontal", True)]
            if not cand:
                return None
        tarde = [f for f in cand if f.get("momento") in ("IGLESIA", "FIESTA")]
        cand = tarde or cand

        def lo_que_vio(f):                            # (1.5.7) la IA local: los DOS novios (o la festejada), y mejor
            ia = f.get("ia") or {}                    # en un momento clave (beso, anillos, votos, primer baile)
            if ia.get("util") is False:
                return -1
            et = set(ia.get("etiquetas") or [])
            return 2 * ({"novia", "novio"} <= et) + bool(et & {"novia", "novio", "festejada"}) + \
                bool(et & {"beso", "anillos", "votos", "primer_baile"})
        mejor_ia = max([lo_que_vio(f) for f in cand] or [0])
        if mejor_ia > 0:
            cand = [f for f in cand if lo_que_vio(f) == mejor_ia]
        elif any((f.get("ia") or {}).get("v") for f in cand) and not any(f.get("prota") for f in cand):
            # (16-nov) la IA miro las fotos y en ninguna salen los novios ni la festejada (en la boda, en vertical solo
            # quedaba una mesa de botanas): la imagen final es el mejor plano de video (heroe)
            return None
        # con la persona festejada y poca gente (un retrato suyo, no una foto de grupo); si no hay, donde salga
        retratos = [f for f in cand if f.get("prota") and len(f.get("caras") or []) <= 3]
        cand = retratos or [f for f in cand if f.get("prota")] or cand
        # (1.6.0) «foto final sin ojos cerrados»: la IA miro las candidatas (cache «mirada»): fuera las de ojos cerrados
        # y, a nitidez parecida, gana la que sonrie y mira a la camara
        cand = [f for f in cand if _gesto(f) > 0] or cand
        # (30-nov, XV 21-nov, de 3 min) la FOTO 248 salio en la fiesta y 7 s despues otra vez como imagen final: se elige
        # despues de llenar las zonas, asi que mejor una que todavia no salio (si no queda ninguna, la de siempre)
        cand = [f for f in cand if f["ruta"] not in self.fotos_usadas] or cand
        if not cand:
            return None
        # (30-nov) y la mas bella (CLIP + LAION) y emotiva (HSEmotion: sonrisa) pesan tambien
        def bella(x):
            it = x.get("ia_tomas") or {}
            nota = (it.get("nota") or [None])[0]
            emo = (it.get("emo") or [0.0])[0] or 0.0
            return self.nota_bella(nota) * (1.0 + 0.15 * min(1.0, emo))
        f = max(cand, key=lambda x: x["nitidez"] * _gesto(x) * bella(x))
        self.fotos_usadas.add(f["ruta"])
        return {"tipo": "foto", "item": f, "dur_f": dur_f, "orden": _hora(f), "momento": f.get("momento"),
                "relleno": True, "final": True, "hash": int(f["dhash"], 16) if f.get("dhash") else None}

    def bonito(self, v, x, l):
        """(20-dic, mejora 2384; la persona, al preguntarle si el 1 min cerraba con baile o beso en vez de la mesa con
        alguien hablando: «sí, aplica para cualquier material, para el momento más bonito») Cuánto vale el tramo [x, x+l]
        de la toma como CIERRE (multiplica el puntaje del plano final, `heroe`), con lo que la IA grande ya dijo y sin
        nombres de un evento en particular: 1) lo que pasa en esos cuadros (`ia["instantes"]`: beso, primer baile, vals,
        baile, lágrimas, risas, brindis… `FINAL_BONITO`; el más alto, × FINAL_BONITO_PESO) y el momento clave de la toma
        entera (`detalle["clave"]`, a la mitad); 2) la emoción (1-5) y la belleza (1-10) que le puso a la toma; 3) un
        DISCURSO (gente sentada oyendo a quien habla) vale PESO_DISCURSO: no es imagen de cierre."""
        ia = v.get("ia") or {}
        det = ia.get("detalle") if isinstance(ia.get("detalle"), dict) else {}
        w = 0.0
        for q in ia.get("instantes") or ():
            try:
                if len(q) > 2 and q[2] is not False and x - 0.5 <= float(q[0]) <= x + l + 0.5:
                    w = max([w] + [FINAL_BONITO.get(str(e), 0.0) for e in (q[1] or ())])
            except (TypeError, ValueError):
                continue
        w = max(w, 0.5 * FINAL_BONITO.get(str(det.get("clave") or ""), 0.0))
        f = 1.0 + FINAL_BONITO_PESO * w
        if isinstance(det.get("emocion"), int):
            f *= 0.85 + 0.075 * (_lim(det["emocion"], 1, 5) - 1)          # 1 → 0,85 … 5 → 1,15
        if isinstance(ia.get("belleza"), (int, float)):
            f *= 0.8 + 0.04 * _lim(float(ia["belleza"]), 1.0, 10.0)        # 5 → 1,0 · 8 → 1,12
        if v.get("momento") == "FIESTA" and _es_discurso(v):
            f *= PESO_DISCURSO
        return f

    def heroe(self, dur_f, vel=FINAL_VEL, momentos=("IGLESIA", "FIESTA"), prota=True, evitar=None, con_caras=False,
              firme=False):
        """El plano del FINAL: el mejor tramo del evento para cerrar (emotivo, firme, sin quemar), que ira en camara
        lenta. De `momentos` (la ceremonia o la fiesta), no de dron; prota=False: aunque no salga la festejada. Devuelve la
        pieza o None. evitar: {ruta: [(a, b)]} segundos ya vistos en esta versión que el final no repite (5-dic).
        con_caras: solo tramos donde la IA de las tomas vio alguna cara (si la toma no se miro, vale) y que no son de
        decoracion. firme (mejora 2310): solo un tramo sin golpes (lento_sin_golpes), o None."""
        l0 = dur_f / float(self.fps) * vel              # en lento se gasta menos toma de la que se ve
        mejor = mejor_firme = None                      # (mejora 2310) primero el tramo sin golpes (va en lento)
        mejor_lento = None                              # (mejora 2313) (puntaje, toma, desde, largo) más lento y limpio
        evitar = evitar or {}
        hay_prota = prota and any(v.get("prota") for v in self.vids)
        mas_bonito = _mejora(2384)
        libres_h = [v for v in self.vids if self.puede_usar(v)]      # (1.8.7) mejor una toma que no salio 2 veces
        # (3-dic, XV 21-nov de 3 min sin fotos: las libres eran del maquillaje y el final quedaba en foto) si ninguna
        # libre sirve, cualquiera de la iglesia o la fiesta
        for v in [x for x in libres_h if x["tipo"] == "video"] + [x for x in self.vids if x not in libres_h]:
            if mejor is not None and not self.puede_usar(v):
                break
            if v["tipo"] != "video" or not (v.get("vista") or {}).get("nit") or (hay_prota and not v.get("prota")):
                continue
            l = dur_f / float(self.fps) if _lenta_grabada(v) else l0     # (mejora 2002) ya lenta: a su velocidad
            if _mejora(2310) and not _lenta_grabada(v) and (v.get("fps") or 30) >= 48:
                l = dur_f / float(self.fps) * 0.4      # (mejora 2310) a 48 c/s o más va al 40 %: lo que de verdad se ve
            tem, pan = v.get("temblor") or [], (v.get("vista") or {}).get("pan") or []
            vistos = evitar.get(v["ruta"]) or []
            # (6-dic, VISTO en el de 15 min de la boda 14-nov: acababa en camara lenta sobre el letrero «Encuentra tu
            # mesa»: la toma 033 cuenta como «con la novia» por una foto impresa y lo mas firme ganaba) un tramo donde
            # la IA de las tomas no vio ninguna cara (su emocion es 0 en todos los cuadros: ia_tomas.emocion_de da None
            # sin caras) vale mucho menos; si no hay otra cosa, igual sale
            emo_t = (v.get("ia_tomas") or {}).get("emo") or []
            paso_t = float((v.get("ia_tomas") or {}).get("paso") or 0.0)
            # una toma de decoracion (mesas, letreros) tampoco: la foto impresa de los novios sobre la mesa tiene
            # caras (VISTO: la 048 de la misma boda, con emocion 0,99 en la foto de la mesa)
            deco = _es_decoracion(v)
            if deco and con_caras:
                continue
            posado = _es_posado(v)
            for a, b in self.utiles(v, momentos):
                x = a
                while x + l <= b + 1e-6:
                    if self.momento_en(v, x + l / 2.0) not in momentos or \
                            any(x < ub - 0.05 and x + l > ua + 0.05 for ua, ub in vistos):
                        x += 0.5
                        continue
                    # (18-dic; VISTO en la película del XV 13-dic: el plano final era la festejada hablando en el brindis
                    # al 40 %: «boca de goma») el héroe va en lento: quien habla, nunca (mejora 1667)
                    if _mejora(1667) and not _lenta_grabada(v) and self._habla_media(v, x, l) > HABLA_LENTO_MAX:
                        x += 0.5
                        continue
                    emo = self.media(self.emocion(v), x, l)
                    quieto = 1.0 - 0.5 * _lim(self.media(tem, x, l) / 3.0, 0.0, 1.0)
                    i0 = int(x / PASO_CALIDAD)
                    barre = max([math.hypot(q[0], q[1]) for q in pan[i0:i0 + max(1, int(l / PASO_CALIDAD))]] or [0.0])
                    sc = self.puntaje(v, x, l) * (0.6 + 0.8 * emo) * quieto * (1.0 - 0.5 * _lim(barre / 6.0, 0.0, 1.0))
                    if posado:
                        sc *= POSADO_EMO
                    if mas_bonito:                   # (mejora 2384) el cierre, el momento más bonito
                        sc *= self.bonito(v, x, l)
                    if deco:
                        sc *= HEROE_SIN_CARAS
                    elif emo_t and paso_t > 0:
                        caras_x = emo_t[max(0, int(x / paso_t)):int(math.ceil((x + l) / paso_t)) + 1]
                        if caras_x and max(caras_x) <= 0.0:
                            if con_caras:
                                x += 0.5
                                continue
                            sc *= HEROE_SIN_CARAS
                    if self.sucio_en(v, x, l):
                        sc *= HEROE_SUCIO        # (mejora 2313) algo delante, de espaldas o borroso
                        if firme and not _lenta_grabada(v):
                            # (mejora 2313) lo limpio desde x, más corto (irá más lento con Speed Warp): firme como
                            # pide Speed Warp y con al menos FINAL_REAL_MIN cuadros reales por segundo
                            l_min = dur_f / float(self.fps) * min(1.0, FINAL_REAL_MIN / float(v.get("fps") or 30))
                            l2 = min([l - 0.25] + [s_a - x for s_a, s_b, _m in self.sucios(v) if s_b > x + 1e-6])
                            while l2 >= l_min - 0.02:            # (59,94 c/s: 11,99 cuadros reales vale)
                                if self.lento_sin_golpes(v, x, l2):
                                    pan_m = [math.hypot(q[0], q[1]) for q in pan]
                                    if self.media(tem, x, l2) <= LENTO_TEMBLOR_WARP and \
                                            self.media(pan_m, x, l2) <= LENTO_BARRIDO_WARP:
                                        sc2 = sc / HEROE_SUCIO * l2 / l
                                        if mejor_lento is None or sc2 > mejor_lento[0]:
                                            mejor_lento = (sc2, v, x, l2)
                                    break
                                l2 -= 0.25
                    if mejor is None or sc > mejor[0]:
                        mejor = (sc, v, x)
                    if (mejor_firme is None or sc > mejor_firme[0]) and self.lento_sin_golpes(v, x, l) \
                            and _mejora(2310):
                        mejor_firme = (sc, v, x)
                    x += 0.5
        # sin pedir «firme», lo firme gana solo si vale al menos HEROE_FIRME_PARTE de lo mejor (una mesa decorada
        # firme no le gana a los novios: VISTO en el 3 min de la boda 14-nov)
        if mejor_firme is not None and (firme or mejor_firme[0] >= HEROE_FIRME_PARTE * mejor[0]):
            mejor = mejor_firme
        elif firme and mejor_lento is not None and _mejora(2313):
            mejor = mejor_lento                         # (mejora 2313) la parte limpia, más lenta
        elif firme and _mejora(2310):
            return None
        if mejor is None:
            return None
        p = self._pieza(mejor[1], mejor[2], dur_f, marcar=False)
        p["vel"] = 1.0 if _lenta_grabada(mejor[1]) else 0.4 if (mejor[1].get("fps") or 30) >= 48 else vel
        if len(mejor) > 3:                              # (mejora 2313) lo que dura lo limpio, con Speed Warp
            p["vel"] = round(mejor[3] / (dur_f / float(self.fps)), 4)
            p["warp"] = True
        # colocar() centra la parte que se ve dentro de [ini, ini + largo en pantalla]: se corre el inicio para que lo
        # que se vea sea justo el tramo elegido
        p["ini"] = max(0.0, mejor[2] - dur_f / float(self.fps) * (1.0 - p["vel"]) / 2.0)
        p["heroe"] = True
        return p

    def puntaje(self, v, a, l):
        """Puntaje medio (0-1,2) del tramo [a, a+l] del video."""
        pref = self._pref.get(v["ruta"])
        if pref is None:
            pref = [0.0]
            for x in self._serie(v):
                pref.append(pref[-1] + x)
            self._pref[v["ruta"]] = pref
        n = len(pref) - 1
        if n < 1:
            return 0.5
        i0 = min(n - 1, max(0, int(a / PASO_CALIDAD)))
        i1 = min(n, max(i0 + 1, int(math.ceil((a + l) / PASO_CALIDAD))))
        # (5-dic, mejora 28) la gente cercana (papás, padrinos: escenas_ia.aplicar_personas) un poco por delante de
        # otra toma igual de buena sin ellos; la protagonista ya pesa por su lado
        bono = CERCANO_BONO if v.get("cercano") and not v.get("prota") else 0.0
        if _favorita(v):                         # (mejora 290 de las 200) lo que la persona puso en «FAVORITAS»
            bono += FAVORITA_BONO
        p = (pref[i1] - pref[i0]) / float(i1 - i0)
        if _mejora(2309) and l <= ARRANCA_LARGO_MAX and self._arranca(v, i0, i1):
            p *= ARRANCA_PESO
        return p + bono

    def arranca_en(self, v, a, l):
        """(mejora 2309) ¿La cámara arranca o para dentro del tramo [a, a+l] (segundos)? False con la mejora apagada."""
        if not _mejora(2309):
            return False
        i0 = max(0, int(float(a) / PASO_CALIDAD))
        i1 = max(i0 + 1, int(math.ceil((float(a) + float(l)) / PASO_CALIDAD)))
        return self._arranca(v, i0, i1)

    def _arranca(self, v, i0, i1):
        """(mejora 2309) ¿En los medios segundos [i0, i1) la cámara pasa de quieta a moverse (o al revés)?"""
        memo = self.__dict__.setdefault("_pan_m", {})
        pan = memo.get(v["ruta"])
        if pan is None:
            pan = [math.hypot(float(q[0]), float(q[1])) for q in ((v.get("vista") or {}).get("pan") or [])
                   if q is not None and len(q) >= 2]
            memo[v["ruta"]] = pan
        trozo = pan[i0:i1]
        return len(trozo) >= 2 and min(trozo) < ARRANCA_QUIETO and max(trozo) > ARRANCA_MUEVE

    def _intro_variada(self, sel, pool):
        """(14-dic, mejora 223 de las 200) Las 8 fotos de la intro, sin dos que CLIP vea casi iguales (dos retratos del
        mismo instante, el mismo grupo desde el mismo sitio): la segunda se cambia por la foto del pool más cercana en
        la hora que no se parezca a ninguna de las elegidas. Las favoritas (290/230) no se cambian."""
        if not _mejora(223) or len(sel) < 2:
            return sel
        sel = list(sel)
        vec = lambda f: self.clip_en(f, 0.0)
        parecida = lambda a, b: (vec(a) is not None and vec(b) is not None and float(vec(a) @ vec(b)) >= INTRO_PARECIDA)
        for i in range(1, len(sel)):
            f = sel[i]
            if _favorita(f) or not any(parecida(f, g) for g in sel[:i]):
                continue
            otros = [g for g in sel if g is not f]
            libres = [p for p in pool if p not in sel and not any(parecida(p, g) for g in otros)]
            if libres:
                sel[i] = min(libres, key=lambda p: abs(_segundos_entre(p.get("hora"), f.get("hora")) or 0))
        return sel

    def intro(self, k):
        n = len(INTRO_CORTES)
        cand = [f for f in self.fotos if f.get("brillo", 0.5) >= BRILLO_MIN_INTRO] or self.fotos
        # (1.5.7) lo que vio la IA local: fuera las que no sirven; con los novios / la festejada si alcanzan
        cand = [f for f in cand if (f.get("ia") or {}).get("util") is not False] or cand
        cand = [f for f in cand if _gesto(f) > 0] or cand          # (1.6.0) sin ojos cerrados (los que vio la IA)
        con_novios = [f for f in cand if set((f.get("ia") or {}).get("etiquetas") or []) & {"novia", "novio", "festejada"}]
        if len(con_novios) >= n:
            cand = con_novios
        con_ella = [f for f in cand if f.get("prota")]           # la intro es de la persona festejada
        if len(con_ella) >= 2 * n:
            cand = con_ella
        # (2019, la 771 de las 1000) en el 9:16 la intro, con fotos VERTICALES (enteras, sin perder dos tercios de una
        # horizontal recortada): si alcanzan, solo ellas; si no, todas las que haya entran (abajo)
        vert_i = [f for f in cand if f.get("horizontal") is False] if VERTICAL and _mejora(2019) else []
        if len(vert_i) >= n:
            cand = vert_i
        nit = sorted(f["nitidez"] for f in cand if f.get("nitidez") is not None)
        if len(nit) > 3 * n:                        # fuera las movidas o desenfocadas (el 30 % menos nitido)
            corte = nit[int(len(nit) * 0.3)]
            cand = [f for f in cand if f.get("nitidez") is None or f["nitidez"] >= corte]
        # (30-nov) la belleza que vio CLIP + LAION: fuera el 30 % menos bello (si sobran fotos)
        bellas = sorted(f["ia_tomas"]["nota"][0] for f in cand if (f.get("ia_tomas") or {}).get("nota"))
        if len(bellas) > 3 * n:
            corte = bellas[int(len(bellas) * 0.3)]
            cand = [f for f in cand if not (f.get("ia_tomas") or {}).get("nota")
                    or f["ia_tomas"]["nota"][0] is None or f["ia_tomas"]["nota"][0] >= corte]
        libres = [f for f in cand if f["ruta"] not in self.fotos_usadas]
        # (mejora 290) las fotos de una carpeta «FAVORITAS» entran primero en la intro (las que haya, hasta n)
        favs = [f for f in self.fotos if _favorita(f) and f["ruta"] not in self.fotos_usadas]
        if favs:
            favs = espaciadas(favs, min(n, len(favs)), 0.2 + 0.19 * k)
            resto = [f for f in (libres if len(libres) >= n else cand) if f not in favs]
            sel = favs + (espaciadas(resto, n - len(favs), 0.2 + 0.19 * k) if len(favs) < n and resto else [])
        else:
            sel = espaciadas(libres if len(libres) >= n else cand, n, 0.2 + 0.19 * k)
        sel = self._intro_variada(sel, [f for f in (libres if len(libres) >= n else cand)])
        if 0 < len(vert_i) < n:                  # (2019) pocas verticales: cada una en vez de la horizontal de su hora
            for f in vert_i:
                hs = [h for h in sel if h.get("horizontal") is not False]
                if f in sel or not hs:
                    continue
                try:
                    h = min(hs, key=lambda h_: abs((_hora(h_) - _hora(f)).total_seconds()))
                except Exception:
                    h = hs[-1]
                sel[sel.index(h)] = f
        if _mejora(2020):                        # (2020) las 8 con el mismo revelado
            sel = _intro_mismo_revelado(sel, [f for f in (libres if len(libres) >= n else cand) if f not in sel])
        for f in sel:
            self.fotos_usadas.add(f["ruta"])
        sel.sort(key=lambda f: f["hora"])
        cortes = getattr(self, "intro_cortes", None) or INTRO_CORTES
        return [{"tipo": "foto", "item": f, "dur_f": d, "intro": True} for f, d in zip(sel, cortes)]

    def es_largo(self):
        """(1.9.34) La version que se planea es de 15 o 30 min (momentos en vivo, pocas fotos)."""
        return getattr(self, "sufijo", None) in EN_VIVO

    def sin_fotos(self):
        """(mejora 2001) La película: las 8 fotos de la intro y ninguna más (lo que falte de video, más corta)."""
        return getattr(self, "sufijo", None) == PELICULA

    def sin_sonido(self):
        """(7-dic, boda del 27-nov: la cámara grande grabó sin sonido) ¿Más de MUDA_PARTE de los segundos de video del
        evento son mudos (toma_muda) y hay algún clip con sonido? Se mide una vez."""
        if getattr(self, "_sin_sonido", None) is None:
            mudo = total = 0.0
            con = False
            for v in getattr(self, "vids", None) or []:
                if v.get("tipo") != "video":
                    continue
                d = float(v.get("dur") or 0.0)
                total += d
                if toma_muda(v):
                    mudo += d
                else:
                    con = True
            self._sin_sonido = bool(con and total > 0 and mudo / total >= MUDA_PARTE)
            if self._sin_sonido:
                print("El evento grabó casi sin sonido (%.0f %% del video mudo): el sonido sale de los clips que sí "
                      "lo tienen." % (100.0 * mudo / total))
        return self._sin_sonido

    def capacidad_f(self, momento, corte):
        """(1.5.7) Frames de planos DISTINTOS que da el material bueno de ese momento con ese largo de corte (lo que
        cabe sin repetir tomas)."""
        lo, hi = corte
        if self.es_largo() and lo >= LARGO_DESDE_S:
            # (1.9.34) en 15/30 un tramo bueno largo es un momento en vivo (hasta EN_VIVO max) y las fotos casi no
            # cuentan: el capitulo sin video se achica en vez de llenarse de fotos
            mx = max(EN_VIVO[self.sufijo][1], hi * LARGO_X)
            total = 0.0
            distinto = self._distinto(momento)
            for v in self.vids:
                if v.get("momento") != momento and not any(m == momento for _, _, m in v.get("tramos") or []):
                    continue
                # (mejora 2006, MEDIDO en datos_real: un detalle rescatado sumaba 7 s «en vivo» al maquillaje del de
                # 15 min, el capítulo crecía 21 s y se llenaba alargando la 009: nota 96 -> 93) la accidental que vuelve
                # por el detalle de la IA cuenta solo con lo bueno de verdad (antes no contaba nada)
                tramos = self.utiles(v, [momento]) if v["ruta"] in self.__dict__.get("_detalle_acc", ()) \
                    else self._tramos_vivo(v, [momento])
                total += sum(min(b - a, mx) for a, b in tramos if b - a >= lo) * \
                    distinto.get(v["ruta"], 1.0) * self._cap_deco(v, momento)
            return int(total * self.fps) + int(self.fotos_f(momento) * FOTO_VALE_LARGO)
        foto_vale = FOTO_VALE_CORTO
        # (17-nov, XV 8-nov: la «iglesia» eran 3 videos y en el de 1 min uno salia 4 veces) en las versiones cortas una
        # misma toma no cuenta mas de 2 planos (1 min) o 3 (3 min): el momento con poco material se acorta y su tiempo
        # pasa a los que tienen de sobra (repartir_zonas), en vez de repetir la toma
        tope = MAX_USOS_TOMA                     # (1.8.7) en todas las versiones (antes 3 en el de 3 min y sin tope en
        #                                          los largos: una toma larga salia muchas veces)
        # (1.8.7) cada plano puede durar hasta hi x LARGO_X en las versiones de planos largos (_alargar)
        pieza = hi * LARGO_X if lo >= LARGO_DESDE_S else (lo + hi) / 2.0
        total = 0.0
        distinto = self._distinto(momento)
        for v in self.vids:
            if v.get("momento") != momento and not any(m == momento for _, _, m in v.get("tramos") or []):
                continue
            # cada plano sale de UN tramo bueno: con 2 planos por toma, lo que dan sus 2 tramos mas largos
            tramos = sorted((b - a for a, b in self.utiles(v, [momento]) if b - a >= lo), reverse=True)
            total += sum(min(t, pieza) for t in tramos[:tope]) * distinto.get(v["ruta"], 1.0) * self._cap_deco(v, momento)
        return int(total * self.fps) + int(self.fotos_f(momento) * foto_vale)

    @staticmethod
    def _cap_deco(v, momento):
        """(mejora 305) Cuanto cuenta una toma en la capacidad de su capitulo: la decoracion sin gente de la ceremonia o
        la fiesta, CAP_DECO; lo demas, 1."""
        if momento in MOMENTOS_GENTE and v.get("tipo") == "video" and _mejora(305) and _es_decoracion(v):
            return CAP_DECO
        return 1.0

    def _distinto(self, momento):
        """(30-nov, boda 14-nov ZONA 11: 9 clips del MISMO vestido colgado y 7 de la misma caja de anillos contaban como
        16 tomas para el capitulo del MAQUILLAJE; el reparto le dio 430 s y repitio 33 planos) Cuanto material NUEVO trae
        cada toma de ese momento por lo que se ve: 1 si no se parece a ninguna de las ya contadas; DISTINTO_IGUAL si se
        ve igual (CLIP >= VARIEDAD_CLIP en el medio de la toma) a alguna. {ruta: factor}."""
        cache = getattr(self, "_distinto_c", None)
        if cache is None:
            cache = self._distinto_c = {}
        if momento in cache:
            return cache[momento]
        out, vistas = {}, []
        for v in sorted(self.vids, key=lambda x: -float(x.get("dur") or 0.0)):
            if v.get("momento") != momento and not any(m == momento for _, _, m in v.get("tramos") or []):
                continue
            if v["ruta"] in self.__dict__.get("_detalle_acc", ()):
                continue                         # (mejora 2006) la accidental rescatada no le quita lo «nuevo» a otra
            h = self.clip_en(v, float(v.get("dur") or 0.0) / 2.0)
            if h is None:
                continue
            if vistas and max(float(h @ o) for o in vistas) >= VARIEDAD_CLIP:
                out[v["ruta"]] = DISTINTO_IGUAL
            else:
                vistas.append(h)
        cache[momento] = out
        return out

    def fotos_f(self, momento):
        """(30-nov, boda 14-nov ZONA 11, de 30 min: la FIESTA tenia 6 videos y 71 fotos buenas; el reparto solo contaba
        video y la bajo de 684 a 342 s, mientras el MAQUILLAJE —23 clips del vestido y los anillos, 11 fotos— subia a
        396 s y se llenaba con fotos de la ceremonia y la fiesta) Frames que dan las fotos buenas de ese momento (cada
        una FOTO_RELLENO_S de media): tambien son material del capitulo."""
        n = sum(1 for f in self.fotos if f.get("momento") == momento
                and f.get("quemado", 0.0) < 0.12 and f.get("brillo", 0.5) >= BRILLO_MIN_INTRO)
        return int(n * sum(FOTO_RELLENO_S) / 2.0 * self.fps)

    def material_f(self, momento):
        """(1.9.1) Frames de TODO el material bueno de ese momento, sin el tope de planos por toma: lo que se puede
        mostrar sin que se vea dos veces lo mismo (repartir_zonas reparte con esto el tiempo que nadie llena)."""
        total = 0.0
        distinto = self._distinto(momento)
        for v in self.vids:
            if v.get("momento") != momento and not any(m == momento for _, _, m in v.get("tramos") or []):
                continue
            total += sum(b - a for a, b in self.utiles(v, [momento])) * distinto.get(v["ruta"], 1.0)
        return int(total * self.fps) + int(self.fotos_f(momento) * (FOTO_VALE_LARGO if self.es_largo() else FOTO_VALE_CORTO))

    def _malos_vivo(self, v):
        """(1.9.34) Lo que NO va en un momento en vivo: solo lo claramente malo (lo que la IA vio como techo, piso, de
        cabeza o tapado; luces reventadas; a oscuras; la camara barriendo fuerte). MEDIDO en el XV 21-nov: la vista
        estricta dejaba 101 s buenos de los 415 del vals (de noche, con poca luz y gente moviendose), en trocitos de 2 s."""
        vi = v.get("vista") or {}
        quem, pan, col = vi.get("quem") or [], vi.get("pan") or [], v.get("color") or []
        malo = set()
        inst = [x for x in (v.get("ia") or {}).get("instantes") or [] if len(x) >= 3]
        if inst:
            ts = sorted(x[0] for x in inst)
            paso = _mediana([b - a for a, b in zip(ts, ts[1:])]) if len(ts) > 1 else 3.0
            for x in inst:
                if self.malo_ia(v, x, False):
                    malo.update(range(max(0, int((x[0] - paso / 2.0) / PASO_CALIDAD)),
                                      int(math.ceil((x[0] + paso / 2.0) / PASO_CALIDAD))))
        for i in range(max(len(quem), len(pan), len(col))):
            q = quem[i] if i < len(quem) else 0.0
            p = math.hypot(pan[i][0], pan[i][1]) if i < len(pan) else 0.0
            luz = col[i][0] if i < len(col) else 0.3
            if q >= QUEMADO_MAX or p > 1.5 * BARRIDO_MAX or luz < OSCURA_MAX:
                malo.add(i)
        out = []
        for i in sorted(malo):
            a, b = i * PASO_CALIDAD, (i + 1) * PASO_CALIDAD
            if out and a - out[-1][1] < 1e-6:
                out[-1] = (out[-1][0], b)
            else:
                out.append((a, b))
        return out

    def _tapar_vivo(self, v):
        """(2-dic) Los tramos [(a, b)] de la toma que en un momento en vivo se TAPAN (EN_VIVO_TAPAR): lo que la IA vio
        como piso, techo, de cabeza o tapado —salvo el falso «piso» de una cámara fija (trípode)—, la cámara barriendo
        de golpe, las luces reventadas y lo que queda a oscuras."""
        vi = v.get("vista") or {}
        quem, pan, col = vi.get("quem") or [], vi.get("pan") or [], v.get("color") or []

        def barrido(t):                          # el mayor movimiento de la cámara a ±2 s
            i = int(t / PASO_CALIDAD)
            return max((math.hypot(p[0], p[1]) for p in pan[max(0, i - 4):i + 5]), default=0.0)

        inst = [x for x in (v.get("ia") or {}).get("instantes") or [] if len(x) >= 3]
        # (VISTO en el XV 21-nov) en una cámara FIJA toda la toma (trípode) el «piso» o el «techo» de la IA es el suelo de
        # luces con el encuadre de siempre: no pudo apuntar a otro lado. El humo con contraluz es parte del show: no se tapa
        mov = sorted(math.hypot(p[0], p[1]) for p in pan) if pan else []
        fija = bool(mov) and mov[len(mov) // 2] < EN_VIVO_FIJA_PX
        malo = set()
        if inst:
            ts = sorted(x[0] for x in inst)
            paso = _mediana([b - a for a, b in zip(ts, ts[1:])]) if len(ts) > 1 else 3.0
            # (2-dic) un instante que la IA no miró pegado a uno malo es la misma caminata al piso: también se tapa
            malos_v = [(y[0], y[3]) for y in inst if y[2] is False and len(y) > 3 and y[3] in EN_VIVO_TAPAR]
            inst = inst + [[x[0], [], False, next(m for t, m in malos_v if abs(x[0] - t) <= paso * 1.1)]
                           for x in inst if x[2] is None and any(abs(x[0] - t) <= paso * 1.1 for t, _m in malos_v)]
            for x in inst:
                motivo = x[3] if len(x) > 3 else ""
                if x[2] is not False or motivo not in EN_VIVO_TAPAR:
                    continue
                if motivo in ("piso", "techo") and fija and barrido(x[0]) < 0.25 * BARRIDO_MAX:
                    continue                     # cámara fija que no se movió: falso piso
                malo.update(range(max(0, int((x[0] - paso / 2.0) / PASO_CALIDAD)),
                                  int(math.ceil((x[0] + paso / 2.0) / PASO_CALIDAD))))
        for i in range(max(len(quem), len(pan), len(col))):
            q = quem[i] if i < len(quem) else 0.0
            p = math.hypot(pan[i][0], pan[i][1]) if i < len(pan) else 0.0
            luz = col[i][0] if i < len(col) else 0.3
            if q >= QUEMADO_MAX or p > 1.5 * BARRIDO_MAX or luz < OSCURA_MAX:
                malo.add(i)
        if _mejora(2011) and not v.get("forzada"):
            # (16-dic, mejora 2011; VISTO por el QA en el 15 min entregado de la boda 5-dic: la 058 y la 071 al 100 % con
            # tramos que la revisión marcó RECORTAR —«grabada sin querer y movida»—, picos de temblor 2,6-2,8 contra 0,41 de
            # lo estabilizado, y los parches entraban 3 s tarde por ir con los instantes de la IA, cada 3 s) lo movido y lo
            # grabado sin querer que dice la vista (cada medio segundo) también se tapa, desde que empieza; la voz sigue
            self.vista(v)
            malo.update(i for i, m in enumerate(self._mapas.get(v["ruta"]) or []) if m in VIVO_TAPAR_VISTA)
        out = []
        for i in sorted(malo):
            a, b = i * PASO_CALIDAD, (i + 1) * PASO_CALIDAD
            if out and a - out[-1][1] <= 1.0:    # lo malo separado por menos de 1 s, un solo tramo
                out[-1] = (out[-1][0], b)
            else:
                out.append((a, b))
        return out

    def _voz_entera(self, v, x, l, mx):
        """(3-dic, la persona: «la voz se corta y no deja los clips con voz, lo anda cortando»; VISTO en el de 30 min de
        la boda 14-nov: la toma 078 entraba del segundo 13 al 44, y los votos del novio van del 0,4 al 27,9 y la novia
        empieza en el 33,2) La ventana (x, l) de un momento en vivo crece hasta las ORACIONES ENTERAS de lo que se dice
        en ella (VOZ_ENTERA_TIPOS), y de lo que se dice enseguida (a menos de VOZ_ENTERA_HUECO_S: el otro voto), sin
        pasar a lo ya usado de la toma ni de VOZ_ENTERA_MAX_X veces el largo maximo. Lo malo de la parte nueva se tapa
        (_parches_vivo). Devuelve (x, l)."""
        ps = sorted([p for p in v.get("pasajes") or [] if p.get("tipo") in VOZ_ENTERA_TIPOS],
                    key=lambda p: p["ini"])
        if not any(p["ini"] < x + l and p["fin"] > x for p in ps):
            return x, l
        a, b = x, x + l
        cambio = True
        while cambio:
            cambio = False
            for p in ps:
                toca = p["ini"] < b + VOZ_ENTERA_HUECO_S and p["fin"] > a - VOZ_ENTERA_HUECO_S
                na, nb = min(a, p["ini"] - VOZ_ENTERA_ANTES_S), max(b, p["fin"] + VOZ_ENTERA_COLA_S)
                if toca and (na, nb) != (a, b):
                    a, b, cambio = na, nb, True
        a, b = max(0.0, a), min(float(v.get("dur") or b), b)
        for u0, u1 in self.usados.get(v["ruta"], []):        # sin repetir lo ya usado de la toma
            if u1 <= x + 0.01:
                a = max(a, u1)
            elif u0 >= x + l - 0.01:
                b = min(b, u0)
        if b - a > VOZ_ENTERA_MAX_X * mx:
            b = a + VOZ_ENTERA_MAX_X * mx
        return (a, b - a) if b - a >= l - 0.01 else (x, l)

    def _tramos_vivo_completo(self, v, momentos=None):
        """(2-dic, «tramo completo») Los tramos para un momento en vivo SIN cortarlos donde se ve mal (eso se tapa:
        _parches_vivo); solo se quita lo malo del principio y del final de cada tramo, y lo ya usado."""
        tapar = self._tapar_vivo(v)
        out = []
        for a, b in restar(self.utiles(v, momentos, False), self.usados.get(v["ruta"], [])):
            for x, y in tapar:
                if x <= a < y:
                    a = y
            for x, y in reversed(tapar):
                if x < b <= y:
                    b = x
            if b - a > 0:
                out.append((a, b))
        return out

    def _parte_tapada(self, v, a, l):
        """Qué parte (0-1) del tramo [a, a + l] hay que tapar."""
        return sum(max(0.0, min(a + l, y) - max(a, x)) for x, y in self._tapar_vivo(v)) / max(0.1, l)

    def _parches_vivo(self, v, a, lf):
        """(2-dic) [(cuadro desde el inicio del plano, pieza)] que TAPAN lo malo del momento en vivo [a, a + l] (pista
        de arriba; su sonido sigue debajo): la otra cámara en el mismo instante; si no, una foto o un trozo de otra toma
        de ese momento, alternando; si no, la toma de apoyo más cercana en la hora. Nunca en el primer ni el último medio
        segundo (ahí _tramos_vivo_completo ya quitó lo malo)."""
        fps = self.fps
        l = lf / float(fps)
        ref = self.clip_en(v, a + l / 2.0)
        out, foto_primero = [], True
        for x, y in self._tapar_vivo(v):
            if y <= a or x >= a + l:
                continue
            if y - x < EN_VIVO_TAPAR_MIN_S:
                continue
            x, y = x - EN_VIVO_TAPAR_MARGEN_S, y + EN_VIVO_TAPAR_MARGEN_S
            if y - x < EN_VIVO_PARCHE_MIN_S:     # un parche corto, alargado a los dos lados
                x, y = x - (EN_VIVO_PARCHE_MIN_S - (y - x)) / 2.0, x + (EN_VIVO_PARCHE_MIN_S + (y - x)) / 2.0
            x, y = max(a + 0.5, x), min(a + l - 0.5, y)
            if y - x < 0.5 * EN_VIVO_PARCHE_MIN_S:
                continue
            t = x
            while t < y - 0.2:
                d_s = min(EN_VIVO_TAPAR_MAX_S, y - t)
                if y - (t + d_s) < EN_VIVO_PARCHE_MIN_S:
                    d_s = y - t                  # lo que sobra, pegado a este (sin parches de un instante)
                d = int(round(d_s * fps))
                try:
                    hora = _hora(v, t + d_s / 2.0)
                except Exception:
                    hora = None
                q = self._otra_camara(v, t, d)
                if q is None:
                    self.dice = self.huella_dice(self.lo_que_dice(v, t - 3.0, t + d_s + 3.0))
                    q = self.cobertura(v.get("momento"), hora, ref, d, foto=foto_primero) or \
                        self.cobertura(v.get("momento"), hora, ref, d, foto=not foto_primero)
                    self.dice = None
                    foto_primero = not foto_primero
                if q is None:
                    q = self._apoyo_cercano(v, hora, d)
                if q is not None and q.get("item") is not v:
                    q["parche_vivo"] = True
                    out.append((int(round((t - a) * fps)), q))
                t += d_s
        return out

    def _tramos_apoyo(self, v, momentos=None):
        """(7-dic, VISTO en el de 30 min de la boda 27-nov: encima de un discurso entraron 4,5 s del piso —el final de la
        065, la cámara bajando, que la IA no miró—) Los tramos de una toma de APOYO (otra cámara o una toma cercana
        encima de lo en vivo): lo que se ve bien (vista estricta) sin lo claramente malo, SIN unir huecos (un plano de
        4 s cabría entero en un hueco de 8 s) y sin lo que la IA no miró (veredicto None), sin lo ya usado."""
        u = restar(self.utiles(v, momentos), self._malos_vivo(v))
        inst = [x for x in (v.get("ia") or {}).get("instantes") or [] if len(x) >= 3]
        if inst:
            ts = sorted(x[0] for x in inst)
            paso = _mediana([b - a for a, b in zip(ts, ts[1:])]) if len(ts) > 1 else 3.0
            u = restar(u, [(x[0] - paso / 2.0, x[0] + paso / 2.0) for x in inst if x[2] is None])
        return restar(u, self.usados.get(v["ruta"], []))

    def _tramos_vivo(self, v, momentos=None):
        """(1.9.34) Los tramos de la toma que sirven para un momento en vivo (sin lo claramente malo: _malos_vivo),
        uniendo los cortes de hasta EN_VIVO_HUECO_S (un instante movido no corta un baile de minutos), sin lo ya usado."""
        u = []
        for a, b in restar(self.utiles(v, momentos, False), self._malos_vivo(v)):
            if u and a - u[-1][1] <= EN_VIVO_HUECO_S:
                u[-1] = (u[-1][0], b)
            else:
                u.append((a, b))
        return restar(u, self.usados.get(v["ruta"], []))

    def _habla_media(self, v, a, l):
        """(1.9.34) Cuanto se habla (0-1, lo que oyo el oido) en el tramo [a, a + l] de la toma; 0 si no se sabe."""
        o = v.get("oido") or {}
        paso = float(o.get("paso") or 0.0)
        if paso <= 0:
            return 0.0
        i0, i1 = int(a / paso), max(int(a / paso) + 1, int((a + l) / paso))
        h = [x for x in (o.get("habla") or [])[i0:i1] if isinstance(x, (int, float))]
        return sum(h) / len(h) if h else 0.0

    def _mensajes(self, vz, momentos, dur_f):
        """(1.9.34, propuesta 6) Los mensajes a la camara de la FIESTA: lo que la transcripcion oye que alguien le dice
        a la festejada o a los novios (MENSAJE_PALABRAS), completos, con su voz, sin nada encima, JUNTOS en un bloque
        (todos a la hora del primero: al ordenar el capitulo quedan seguidos)."""
        n_max, parte = MENSAJES.get(self.sufijo, (0, 0.0))
        if n_max <= 0:
            return []
        import re as _re
        fps, lo, hi = self.fps, MENSAJE_S[0], MENSAJE_S[1]
        cand = []
        for v in vz:
            if v.get("tipo") != "video" or v.get("audio_pista") is False:
                continue
            tramos = self._tramos_vivo(v, momentos)
            for pa in v.get("pasajes") or []:
                a, b = max(0.0, pa["ini"] - 0.4), pa["fin"] + 0.6
                if not (lo <= b - a <= hi) or not _re.search(MENSAJE_PALABRAS, str(pa.get("texto") or "").lower()):
                    continue
                if not any(x <= a and b <= y for x, y in tramos):     # ya usado o se ve mal
                    continue
                cand.append((float(pa.get("puntaje") or 1.0), v, a, b - a))
        cand.sort(key=lambda c: -c[0])
        piezas, puesto, tope = [], 0, int(dur_f * parte)
        for _, v, a, l in cand:
            lf = int(l * fps)
            if len(piezas) >= n_max or puesto + lf > tope:
                continue
            if any(p["item"] is v and abs(p["ini"] - a) < l for p in piezas):
                continue
            p = self._pieza(v, a, lf)
            p.update({"en_vivo": True, "sincro": True, "show": True, "mensaje": True, "clave_vivo": ""})
            piezas.append(p)
            puesto += lf
        if piezas:                                 # el bloque: a la hora del primero, en el orden en que se dijeron
            piezas.sort(key=lambda p: p["orden"])
            h0 = piezas[0]["orden"]
            for k, p in enumerate(piezas):
                p["orden"] = h0 + datetime.timedelta(microseconds=k + 1)
            piezas[0]["clave_vivo"] = "mensajes"
        return piezas

    def _es_show(self, v, a, l):
        """(1.9.34) El tramo [a, a + l] de la toma es un show de baile (vals, coreografia, baile sorpresa): lo que vio la
        IA ahi. Va limpio: sin tomas ni fotos encima. (4-dic) Ya NO basta que el oido oiga mas musica que voz: en la boda
        14-nov eso hacia «show» la entrada de la novia, los novios posando y la mesa del pastel (la musica del lugar)."""
        return baile_de_verdad(v, a, a + l)

    def _otra_camara(self, v, t, lf, fondo=False):
        """(1.9.34, propuesta 3: multicamara en lo en vivo) OTRA camara que grabo el mismo instante [t, t + l] de la toma
        v (por la hora real), en un tramo sin lo claramente malo: el mismo momento desde otro angulo, en sincronia con
        la voz. fondo (7-dic, _fondo_vivo): solo tomas horizontales o de dron. None si no hay."""
        l = lf / float(self.fps)
        try:
            h0 = _hora(v, t)
        except Exception:
            return None
        for w in self.vids:
            if w is v or w.get("tipo") not in (("video", "dron") if fondo else ("video",)) \
                    or (fondo and w.get("tipo") == "video" and not w.get("horizontal", True)) \
                    or self.mismo_encuadre(v, w):
                continue
            try:
                x = (h0 - _hora(w)).total_seconds()      # ese instante en la toma w
            except Exception:
                continue
            if x < 0 or x + l > float(w.get("dur") or 0.0):
                continue
            try:                                         # (1.9.46) los relojes no coinciden al segundo: el audio manda
                import sincro_audio
                y = sincro_audio.ajustar(v.get("ruta"), t, w.get("ruta"), x, l)
                if y is not None and 0 <= y and y + l <= float(w.get("dur") or 0.0):
                    if abs(y - x) > 0.04:
                        print("Otra cámara sincronizada por el audio: %s %+.2f s." % (
                            os.path.basename(w.get("ruta") or ""), y - x))
                    x = y
            except Exception:
                pass
            if any(a <= x and x + l <= b for a, b in self._tramos_apoyo(w)):
                p = self._pieza(w, x, lf)
                p.update({"cobertura": True, "multicam": True, "sincro": True, "ini_exacto": True})
                return p
        return None

    def _apoyo_cercano(self, v, hora, lf, fondo=False):
        """(1.9.34) Una toma de apoyo para un discurso cuando la cobertura estricta no encuentra (de noche la vista
        estricta deja muy poco): OTRA toma de ese momento, la mas cercana en la hora, en un tramo sin lo claramente malo
        (_tramos_vivo). fondo (7-dic, _fondo_vivo): solo tomas horizontales o de dron. None si no hay a menos de
        COBERTURA_LEJOS_S."""
        if hora is None:
            return None
        l = lf / float(self.fps)
        mejor = None
        for w in self.vids:
            if w is v or w.get("tipo") not in (("video", "dron") if fondo else ("video",)) \
                    or (fondo and w.get("tipo") == "video" and not w.get("horizontal", True)) \
                    or w.get("momento") != v.get("momento"):
                continue
            for a, b in self._tramos_apoyo(w, [v.get("momento")]):
                if b - a < l:
                    continue
                try:
                    t = (hora - _hora(w)).total_seconds()
                except Exception:
                    continue
                x = max(a, min(b - l, t - l / 2.0))
                try:
                    dt = abs((_hora(w, x + l / 2.0) - hora).total_seconds())
                except Exception:
                    continue
                if dt <= COBERTURA_LEJOS_S and (mejor is None or dt < mejor[0]):
                    mejor = (dt, w, x)
        if mejor is None:
            return None
        p = self._pieza(mejor[1], mejor[2], lf)
        p["cobertura"] = True
        return p

    def _acercada(self, v, t0, d):
        """(mejora 2370) La misma toma v en el mismo instante t0 (segundos), d cuadros, acercada (VIVO_ACERCAR, o
        VIVO_ACERCAR_HD en 1080p): en sincronía con su voz o su música. None si no se puede acercar (vertical, chica)."""
        ancho_v = max(float(v.get("ancho") or 0), float(v.get("alto") or 0))
        if not _mejora(2370) or VERTICAL or v.get("tipo") != "video" or not v.get("horizontal", True) \
                or v.get("ladeada") or ancho_v < VIVO_ACERCAR_ANCHO_MIN:
            return None
        q = self._pieza(v, t0, d, marcar=False)
        q["zoom"] = VIVO_ACERCAR if ancho_v >= ACERCAR_ANCHO_MIN else VIVO_ACERCAR_HD
        q["acercado_vivo"] = True
        return q

    def _cortes_vivo(self, v, a, lf):
        """(1.9.34) Un discurso o un brindis en vivo: un par de TOMAS DE APOYO (otra camara, la gente; nunca fotos) de ese
        momento, cercanas en la hora, ENCIMA del plano (pista de arriba) mientras su voz sigue; luego vuelve la toma. [(cuadro desde el inicio del
        plano, pieza)], como mucho EN_VIVO_CORTES_MAX, nunca al principio ni al final."""
        fps = self.fps
        l = lf / float(fps)
        n = min(EN_VIVO_CORTES_MAX, int(l // EN_VIVO_CORTE_CADA_S))
        out, d = [], int(EN_VIVO_CORTE_S * fps)
        if _mejora(2369):
            # (18-dic, mejora 2369; MEDIDO con el juez en el XV 13-dic: 84 s del plano general fijo de las sillas mientras
            # hablaba el pastor en el de 15 min, y casi 2 min de la bendición en un solo encuadre en el de 30) en lo que
            # se dice largo, una toma de apoyo cada EN_VIVO_APOYO_CADA_S (caras, la gente, otra cámara) mientras la voz
            # sigue, sin pasar de EN_VIVO_APOYO_PARTE del plano
            d = int(EN_VIVO_APOYO_S * fps)
            n = min(int(l // EN_VIVO_APOYO_CADA_S), int(EN_VIVO_APOYO_PARTE * l / EN_VIVO_APOYO_S))
        ref = self.clip_en(v, a + l / 2.0)
        for k in range(n):
            t = a + l * (k + 1) / float(n + 1)
            try:
                hora = _hora(v, t)
            except Exception:
                hora = None
            # (1.9.34, la persona: «solo tomas de apoyo con la voz de fondo y regresas a la toma otra vez») solo VIDEO
            # de otra toma (la gente, otra camara), nunca fotos; si no hay, el discurso sigue sin corte.
            # (propuesta 3, multicamara) primero OTRA CAMARA en el mismo instante (en sincronia con la voz)
            nueva = self._otra_camara(v, t - EN_VIVO_CORTE_S / 2.0, d)
            if nueva is None:
                self.dice = self.huella_dice(self.lo_que_dice(v, t - 4.0, t + 4.0))
                nueva = self.cobertura(v.get("momento"), hora, ref, d, foto=False)
                self.dice = None
            if nueva is not None and nueva.get("item") is v:      # la misma toma, otra parte: no
                nueva = None
            if nueva is None:
                nueva = self._apoyo_cercano(v, hora, d)
            if nueva is None:
                nueva = self._acercada(v, t - d / (2.0 * fps), d)
            if nueva is not None:
                nueva["corte_vivo"] = True
                out.append((int(round((t - a) * fps)) - d // 2, nueva))
        return out

    def _fondo_vivo(self, v, a, lf):
        """(7-dic, la persona: «usa los audios completos cuando hablan y usa las tomas horizontales de fondo») Con el
        evento sin sonido (sin_sonido), lo que se habla en un clip vertical del celular va ENTERO con su audio y la imagen
        es la de la cámara grande (o el dron) en ese mismo instante (_otra_camara), en pedazos de FONDO_CORTE_S encima de
        todo el plano; donde no hay, una toma horizontal de ese momento, la más cercana en la hora (_apoyo_cercano); si
        tampoco, se ve el clip. [(cuadro desde el inicio del plano, pieza)]"""
        fps = self.fps
        d = int(FONDO_CORTE_S * fps)
        out, k = [], 0
        while k < lf:
            dk = min(d, lf - k)
            if lf - (k + dk) < int(1.0 * fps):       # el último pedazo, nunca de menos de 1 s
                dk = lf - k
            t = a + k / float(fps)
            nueva = self._otra_camara(v, t, dk, fondo=True)
            if nueva is None:
                try:
                    hora = _hora(v, t + dk / (2.0 * fps))
                except Exception:
                    hora = None
                nueva = self._apoyo_cercano(v, hora, dk, fondo=True)
            if nueva is not None:
                nueva["corte_vivo"] = True
                nueva["fondo_vivo"] = True
                out.append((k, nueva))
            k += dk
        return out

    def _en_vivo(self, vz, momentos, dur_f):
        """(1.9.34, la persona: «un baile que dura 8 minutos déjalo con su sonido original; si la mamá pasa a hablar que
        se vea y se escuche») Los MOMENTOS EN VIVO de un capitulo de 15/30: los tramos largos y continuos de video con
        sonido (lo que la IA vio como vals, baile, discurso... pesa mas), enteros hasta EN_VIVO max, como mucho EN_VIVO
        parte del capitulo. Van a velocidad real con su audio (en_vivo y sincro: sin lento, sin cambiarlos por otro
        plano) y la musica baja debajo. Devuelve sus piezas (ya anotadas como usadas)."""
        mn, mx, parte, n_max = EN_VIVO[self.sufijo]
        fps = self.fps
        # (7-dic) el evento grabó sin sonido: en vivo solo lo que suena, desde clips cortos y más momentos (EN_VIVO_MUDA)
        muda = self.sin_sonido()
        if muda:
            mn_m, n_m = EN_VIVO_MUDA.get(self.sufijo, (mn, n_max))
            mn, n_max = min(mn, mn_m), max(n_max, n_m)
        tope = int(dur_f * parte)
        cand = []
        for v in vz:
            # una toma que ya dio planos cortos (en otro capitulo o en la intro) puede dar un momento en vivo de OTRA
            # parte (lo usado ya no esta en _tramos_vivo)
            if v.get("tipo") != "video" or self.usos.get(v["ruta"], 0) >= MAX_USOS_TOMA + 2 or \
                    v.get("audio_pista") is False or (muda and toma_muda(v)):
                continue
            niv = [x for x in (v.get("audio") or []) if isinstance(x, (int, float))]
            paso_a = float(v.get("dur") or 0.0) / max(1, len(niv)) if niv else 0.0
            # (2-dic, la persona: «los capítulos no coinciden con lo que pasa»; VISTO en el de 30 min de la boda 14-nov:
            # «El primer baile» sobre el novio levantando el velo, «Unas palabras» sobre los novios caminando) el momento
            # clave que pone título solo si la IA está segura (CLAVE_VIVO_MIN), un baile solo si X-CLIP ve bailar ahí, y
            # un discurso solo si es de verdad (alguien habla de corrido PREDICA_DISCURSO_MIN_S)
            acc = _acciones(v)
            claves = []
            for t, k, *r in ((v.get("ia_tomas") or {}).get("clave") or []):
                if (r and isinstance(r[0], (int, float)) and r[0] < CLAVE_VIVO_MIN):
                    continue
                if str(k).lower() in ("vals", "baile") and acc and not any(abs(t - ta) <= 6.0 and q in ACCION_BAILE
                                                                            for ta, q in acc):
                    continue
                claves.append((t, k))
            claves += [((pa["ini"] + pa["fin"]) / 2.0, PASAJE_CLAVE[pa.get("tipo")]) for pa in v.get("pasajes") or []
                       if pa.get("tipo") in PASAJE_CLAVE and (pa.get("tipo") != "DISCURSO"
                                                              or pa["fin"] - pa["ini"] >= PREDICA_DISCURSO_MIN_S)]
            # (2-dic, «tramo completo») lo malo de en medio no corta el momento: se tapa (_parches_vivo)
            # (7-dic, la persona: «en el video largo van las tomas completas de los votos y palabras que se dan, sin
            # cortes, solo encima b-roll de fotos o tomas; jamás se corta el audio de esas tomas»; VISTO en la boda
            # 27-nov: la cámara grande grabó sin sonido y los votos solo estaban en un clip del celular de 21 s, menos
            # que el mínimo de 25 s: entraban 7 s mudos) una toma con voz de corrido va en vivo aunque sea corta
            # (en el maquillaje nada suena —razon_de_sonido—: ahí la voz es el fotógrafo dirigiendo y no cuenta)
            voz_v = [] if v.get("momento") == "MAQUILLAJE" or (momentos and all(m == "MAQUILLAJE" for m in momentos)) \
                else [(pa["ini"], pa["fin"]) for pa in v.get("pasajes") or []
                      if pa.get("tipo") in VOZ_ENTERA_TIPOS and pa["fin"] - pa["ini"] >= VOZ_VIVO_MIN_S]
            # (7-dic) con el evento sin sonido, lo que se habla en un clip vertical va con la imagen de la cámara grande
            # encima (_fondo_vivo): la imagen del clip no importa (oscura, movida) y entra lo que se habla, entero
            fondo_v = bool(muda and voz_v and not v.get("horizontal", True))
            tramos_v = self._tramos_vivo_completo(v, momentos)
            if fondo_v:
                d_v = float(v.get("dur") or 0.0)
                tramos_v = [(max(0.0, p0 - 0.5), min(d_v or p1 + 0.5, p1 + 0.5)) for p0, p1 in voz_v]
            elif voz_v and _mejora(2367):
                # (mejora 2367) ceñido a lo que se dice; (18-dic, la persona: «las coreografías… lo dejes, son momentos
                # especiales») salvo un baile de verdad (coreografía, vals: el animador que habla no lo recorta)
                baile_t = [(a_t, b_t) for a_t, b_t in tramos_v if baile_de_verdad(v, a_t, b_t)]
                tramos_v = sorted(baile_t + tramos_de_voz([x for x in tramos_v if x not in baile_t], voz_v))
            for a, b in tramos_v:
                con_voz = any(p0 < b and p1 > a for p0, p1 in voz_v)
                if b - a < (min(mn, VOZ_VIVO_MIN_S) if con_voz else mn):
                    continue
                l = min(b - a, mx)
                # la mejor ventana de largo l dentro del tramo (cada 2 s)
                mejor = None
                x = a
                while x + l <= b + 1e-6:
                    sc = self.puntaje(v, x, l)
                    if niv and paso_a > 0 and not fondo_v:
                        parte_a = niv[int(x / paso_a):max(int(x / paso_a) + 1, int((x + l) / paso_a))]
                        if parte_a and sum(parte_a) / len(parte_a) < EN_VIVO_AUDIO_MIN_DB:
                            sc *= 0.2                # casi en silencio: no es un momento con sonido
                    if any(x <= t <= x + l and any(c in str(k).lower() for c in EN_VIVO_CLAVES) for t, k in claves):
                        sc *= 1.5
                    if self._habla_media(v, x, l) >= EN_VIVO_HABLA:
                        sc *= 1.5                # un discurso, el padre, el pastor: se habla de corrido
                    if not fondo_v and self._parte_tapada(v, x, l) > EN_VIVO_TAPAR_PARTE:
                        sc *= 0.3                # casi todo habria que taparlo: no es un buen momento en vivo
                    if fondo_v:                      # (7-dic) la imagen va de fondo: vale lo que se dice (su nivel,
                        sc = max(sc, 2.0 * umbral_plano(v))   # bajo en un celular lejos, no lo hace «casi en silencio»)
                    if mejor is None or sc > mejor[0]:
                        mejor = (sc, x)
                    x += 2.0
                if mejor is not None and mejor[0] >= umbral_plano(v):
                    x0 = mejor[1]
                    # (3-dic) la voz ENTERA: si en la ventana alguien dice sus votos, una prédica o un discurso, el
                    # momento empieza antes de su primera palabra y acaba después de la última (lo malo se tapa)
                    x0, l = self._voz_entera(v, x0, l, mx)
                    hay = [k for k in EN_VIVO_CLAVE_ORDEN
                           if any(x0 <= t <= x0 + l and k in str(c).lower() for t, c in claves)]
                    # (3-dic) solo va EN VIVO lo que tiene razón para sonar (voz de corrido, baile); lo demás es toma
                    # de apoyo y se arma en planos normales con la música
                    # (VISTO: sin esto las tomas largas de apoyo daban solo 2 planos cortos y la ceremonia pasó de 47 %
                    # a 64 % de fotos) la toma de apoyo larga entra igual, pero corta (EN_VIVO_MUDO_MAX_S) y muda
                    zona_v = momentos[0] if len(momentos or []) == 1 else ""
                    # (7-dic) sin sonido en el evento, el de un clip que sí lo tiene (fuera del maquillaje y de los
                    # detalles) es el único sonido real de ese momento: tiene razón para sonar
                    del_evento = muda and zona_v != "MAQUILLAJE" and v.get("momento") != "MAQUILLAJE" \
                        and not es_toma_de_detalle(v)
                    if not del_evento and not razon_de_sonido(v, x0, x0 + l, zona_v,
                                                              [c for t, c in claves if x0 <= t <= x0 + l],
                                                              self._es_show(v, x0, l)):
                        l = min(l, EN_VIVO_MUDO_MAX_S)
                        hay = []
                    cand.append((mejor[0] * (l ** 0.5), v, x0, l, hay, fondo_v, del_evento))
        # (mejora 2373) cada coreografía de estos momentos es un candidato (sus partes van juntas: abajo)
        coreos = {}
        if _mejora(2373) and not muda:
            rutas_vz = {v["ruta"] for v in vz}
            for g in self.coreografias():
                if not all(w["ruta"] in rutas_vz for w, *_r in g):
                    continue
                for w, *_r in g:
                    coreos[w["ruta"]] = g
                if not any(c[1]["ruta"] in {w["ruta"] for w, *_r in g} for c in cand):
                    tot = sum(b - a for _w, a, b, _h0, _h1 in g)
                    sc = max(self.puntaje(w, a, b - a) for w, a, b, _h0, _h1 in g)
                    if sc >= umbral_plano(g[0][0]):
                        cand.append((sc * 1.5 * (tot ** 0.5), g[0][0], g[0][1], g[0][2] - g[0][1], [], False, False))
        cand.sort(key=lambda t: -t[0])
        # primero un momento de cada clave que haya (entrada, vals, votos, brindis...), luego por puntaje
        orden_c, ya = [], set()
        for k in EN_VIVO_CLAVE_ORDEN:
            c = next((c for c in cand if k in c[4] and id(c) not in ya), None)
            if c is not None:
                orden_c.append(c)
                ya.add(id(c))
        orden_c += [c for c in cand if id(c) not in ya]
        piezas, puesto, tomas, horas = [], 0, set(), []
        n_mom = 0                                # (mejora 2373) momentos puestos (una coreografía en partes cuenta uno)
        varios = _mejora(2367)                   # (mejora 2367) la prédica en dos partes: dos momentos de su toma
        ya_v = {}
        for sc, v, x, l, hay, fondo_v, del_evento in orden_c:
            # (mejora 2367) los de voz (prédica, discursos) tienen 3 lugares más: manda el tope de tiempo del capítulo
            habla_c = varios and any(pa.get("tipo") in VOZ_ENTERA_TIPOS + ("BRINDIS",) and pa["ini"] < x + l and pa["fin"] > x
                                     for pa in v.get("pasajes") or [])
            g_c = coreos.get(v["ruta"])
            # (mejora 2373) una coreografía tiene los mismos lugares de más que lo que se dice
            if n_mom >= n_max + ((1 if self.sufijo == "15min" else 3) if (habla_c or g_c) else 0):
                continue
            if v["ruta"] in tomas and (not varios or any(x < b_ and a_ < x + l for a_, b_ in ya_v.get(v["ruta"], ()))):
                continue
            try:                                 # el mismo instante desde otra camara: uno solo en vivo
                h0, h1 = _hora(v, x), _hora(v, x + l)
                if any(h0 < q1 and h1 > q0 for q0, q1 in horas):
                    continue
            except Exception:
                h0 = h1 = None
            if g_c:
                # (mejora 2373) la coreografía ENTERA con su música, también si se grabó en partes (en orden); completa
                # o nada: puede ocupar el capítulo entero si es lo primero
                if any(w["ruta"] in tomas for w, *_r in g_c):
                    continue
                lf_g = sum(int((b - a) * fps) for _w, a, b, _h0, _h1 in g_c)
                if lf_g > ((int(dur_f) - puesto) if not piezas else (tope - puesto)):
                    continue
                for w, a, b, q0, q1 in g_c:
                    lf_w = int((b - a) * fps)
                    p = self._pieza(w, a, lf_w)
                    p.update({"en_vivo": True, "sincro": True, "show": True, "coreografia": len(g_c),
                              "clave_vivo": hay[0] if hay else ("sorpresa" if "sorpresa" in str(
                                  ((w.get("ia") or {}).get("detalle") or {}).get("clave")) else "baile")})
                    # (21-dic, mejora 2389; REGLA de la persona: «si es un vals, una coreografía o un baile no metas cortes
                    # ni fotos encima: se mira fatal; tienen que verse tal y como son»; MEDIDO en el plan de 15 min de la
                    # boda 19-dic: el primer baile con 3 parches y otro baile de 140 s con 14) un baile va LIMPIO: ni
                    # siquiera lo malo se tapa
                    parches = [] if _mejora(2389) else self._parches_vivo(w, a, lf_w)
                    if parches:
                        p["cortes_vivo"] = sorted(parches, key=lambda c: c[0])
                        p["parches_vivo"] = len(parches)
                    piezas.append(p)
                    tomas.add(w["ruta"])
                    ya_v.setdefault(w["ruta"], []).append((a, b))
                    horas.append((q0, q1))
                    puesto += lf_w
                n_mom += 1
                continue
            lf = int(l * fps)
            # (17-dic, REGLA de la persona: «todos los discursos o palabras o bendiciones o cosas importantes deben estar
            # completos»; VISTO en el de 30 min del XV 13-dic: la prédica del pastor iba del 389,8 al 452,2 s de su toma
            # y el momento en vivo acababa en el 432,4: el tope del capítulo —EN_VIVO parte 0,85— la cortaba) un momento
            # con prédica, discurso, votos o brindis puede ocupar el capítulo ENTERO; si ni así cabe, acaba al final de
            # una frase, nunca a mitad
            habla_imp = _mejora(2363) and any(
                pa.get("tipo") in VOZ_ENTERA_TIPOS + ("BRINDIS",) and pa["ini"] < x + l and pa["fin"] > x
                for pa in v.get("pasajes") or [])
            # (mejora 2373) un show de baile tampoco se corta: puede ocupar el capítulo entero y, si ni así cabe, no va
            show_c = _mejora(2373) and self._es_show(v, x, l)
            cabe = (int(dur_f) - puesto) if (habla_imp or show_c) and not piezas else (tope - puesto)
            if lf > cabe:
                # (1.9.34) completo o nada: un baile o un discurso no se corta; solo si es el primero y ni asi cabe
                # en el capitulo, va lo que cabe
                if piezas or cabe < int(mn * fps) or show_c:
                    continue
                lf = cabe
                if habla_imp:
                    # no cabe entero: la ventana ACABA tras lo último importante que se dice (completo) y empieza lo
                    # antes que quepa; lo que se diga justo donde empieza no entra a medias (empieza tras ello)
                    imp = sorted([pa for pa in v.get("pasajes") or [] if pa.get("tipo") in VOZ_ENTERA_TIPOS + ("BRINDIS",)
                                  and pa["ini"] < x + l and pa["fin"] > x], key=lambda pa: pa["ini"])
                    fin_v = min(x + l, float(imp[-1]["fin"]) + VOZ_ENTERA_COLA_S)
                    ini_v = max(x, fin_v - cabe / float(fps))
                    for pa in imp:
                        if float(pa["ini"]) < ini_v < float(pa["fin"]):
                            ini_v = float(pa["fin"]) + 0.3
                    if (fin_v - ini_v) * fps >= int(mn * fps):
                        x, lf = ini_v, int((fin_v - ini_v) * fps)       # (lo usado se anota en _pieza, con esta)
            p = self._pieza(v, x, lf)
            p.update({"en_vivo": True, "sincro": True, "clave_vivo": hay[0] if hay else ""})
            # show de baile (lo que vio la IA o la musica manda sobre la voz): limpio; si no (un discurso, un
            # brindis): un par de tomas o fotos de ese momento encima, su voz sigue
            p["show"] = self._es_show(v, x, lf / float(fps))
            # (2-dic) lo malo, tapado; (21-dic, mejora 2389) en un show de baile NO: se ve tal como es
            parches = [] if (p["show"] and _mejora(2389)) else self._parches_vivo(v, x, lf)
            # (2-dic, la persona: «en el video largo los videos de votos se cortan, pasa en cualquier armado»; VISTO en
            # el de 30 min de la boda 14-nov: a mitad de «Prometo buscar a Dios contigo…» entraba 4,5 s otra toma de
            # apoyo) los VOTOS (o el «sí, acepto») van limpios como un baile: sin tomas de apoyo encima
            l_s = lf / float(fps)
            votos = any(pa.get("tipo") in ("VOTOS", "DECLARACION") and pa["ini"] < x + l_s and pa["fin"] > x
                        for pa in v.get("pasajes") or []) or "votos" in hay
            if fondo_v:
                # (7-dic, «usa los audios completos cuando hablan y usa las tomas horizontales de fondo») también los
                # votos: la voz del celular entera, la imagen de la cámara grande encima de TODO el plano
                cortes = self._fondo_vivo(v, x, lf)
                parches = []
                p["fondo_vivo"] = len(cortes)
            else:
                cortes = [] if (p["show"] or votos) else self._cortes_vivo(v, x, lf)
            if del_evento:
                p["sonido_evento"] = True
            if votos:
                p["votos"] = True
            # las tomas de apoyo de un discurso que caerian encima de un parche, fuera
            cortes = [(o, q) for o, q in cortes if not any(o < o2 + q2["dur_f"] and o2 < o + q["dur_f"]
                                                           for o2, q2 in parches)]
            if parches or cortes:
                p["cortes_vivo"] = sorted(parches + cortes, key=lambda c: c[0])
                p["parches_vivo"] = len(parches)
            if varios and v["ruta"] in tomas and not fondo_v:
                # (mejora 2367) otra parte de la MISMA toma (la prédica en dos partes): abre tapada con una toma de apoyo
                # de ese momento mientras su voz sigue (si quedan pegadas no se ve el salto); sin apoyo, no entra
                ap = self._cortes_vivo(v, x, max(lf, int(2 * EN_VIVO_CORTE_CADA_S * fps))) or []
                if not ap:
                    continue
                pz = ap[0][1]
                resto = [c for c in p.get("cortes_vivo") or [] if c[0] >= int(pz.get("dur_f") or 0)]
                p["cortes_vivo"] = [(0, pz)] + resto
                p["abre_con_apoyo"] = True
            piezas.append(p)
            if h0 is not None:
                horas.append((h0, h1))
            tomas.add(v["ruta"])
            ya_v.setdefault(v["ruta"], []).append((x, x + lf / float(fps)))
            puesto += lf
            n_mom += 1
        return piezas

    def fotos_de_clave(self, clave, momentos, n_max, ya=()):
        """(3-dic) Las fotos de un momento clave que NO tiene video (ni uno a BLOQUE_VIDEO_S de su hora): las marcadas
        por la IA de las tomas (CLAVE_VIVO_MIN) y las de su rafaga, nitidas, con los ojos abiertos, sin dos casi iguales,
        repartidas en orden. ([fotos], {rutas de la rafaga}) o None si hay video o no hay fotos."""
        fotos = [f for f in self.fotos if (not momentos or f.get("momento") in momentos) and f.get("reloj") != "dudoso"]
        marcadas = [f for f in fotos if any(len(x) > 2 and x[1] == clave and float(x[2] or 0) >= CLAVE_VIVO_MIN
                                            for x in (f.get("ia_tomas") or {}).get("clave") or [])]
        if not marcadas:
            return None
        try:
            hs = sorted(_hora(f) for f in marcadas)
            antes = BLOQUE_ANTES_S if len(marcadas) < BLOQUE_MIN_FOTOS else BLOQUE_MARGEN_S
            h0 = hs[0] - datetime.timedelta(seconds=antes)
            h1 = hs[-1] + datetime.timedelta(seconds=BLOQUE_MARGEN_S)
            cerca = datetime.timedelta(seconds=BLOQUE_VIDEO_S)
            lejos = datetime.timedelta(seconds=BLOQUE_CLAVE_VIDEO_S)
            for v in self.vids:
                if v.get("tipo") == "dron" or v.get("reloj") == "dudoso":
                    continue
                if _hora(v) - cerca < h1 and _hora(v, v.get("dur", 0)) + cerca > h0:
                    return None                      # hay video de ese momento: lo cuenta el video
                ve = any(len(x) > 2 and x[1] == clave and float(x[2] or 0) >= 0.5
                         for x in (v.get("ia_tomas") or {}).get("clave") or []) or                     any(q == clave for _t, q in _acciones(v))
                if ve and _hora(v) - lejos < h1 and _hora(v, v.get("dur", 0)) + lejos > h0:
                    return None
            rafaga = sorted((f for f in fotos if h0 <= _hora(f) <= h1 and f["ruta"] not in ya), key=_hora)
        except Exception:
            return None
        # las de otra clave de la rafaga son de su propio momento (el vals no entra en el brindis)
        rafaga = [f for f in rafaga if not any(len(x) > 2 and x[1] in BLOQUE_CLAVES and x[1] != clave
                                               and float(x[2] or 0) >= CLAVE_VIVO_MIN
                                               for x in (f.get("ia_tomas") or {}).get("clave") or [])]
        buenas = [f for f in rafaga if f.get("quemado", 0.0) < 0.12 and f.get("brillo", 0.5) >= BRILLO_MIN_INTRO
                  and not _am().ojos_cerrados(f)]
        sin_rep = []                                 # dos casi iguales (rafaga de la camara): la mas nitida
        for f in sorted(buenas, key=lambda f: -(f.get("nitidez") or 0.0)):
            h = int(f["dhash"], 16) if f.get("dhash") else None
            if h is not None and any(o is not None and (h ^ o).bit_count() <= PARECIDAS for _, o in sin_rep):
                continue
            sin_rep.append((f, h))
        elegidas = espaciadas(sorted((f for f, _ in sin_rep), key=_hora), n_max)
        return (elegidas, {f["ruta"] for f in rafaga}) if elegidas else None

    def _bloques_fotos(self, momentos, vivos, dur_f):
        """(3-dic) Los momentos clave del capitulo que SOLO tienen fotos: un bloque de sus fotos en orden
        (BLOQUE_FOTOS, BLOQUE_FOTO_S cada una), la primera con su titulo. Devuelve sus piezas."""
        n_max = BLOQUE_FOTOS.get(self.sufijo, 0)
        if not n_max:
            return []
        d = int(round(BLOQUE_FOTO_S * self.fps))
        piezas, cupo, usadas = [], int(dur_f * BLOQUE_PARTE), set()
        for clave in BLOQUE_CLAVES:
            if any(p.get("en_vivo") and p.get("clave_vivo") == BLOQUE_TITULO.get(clave, clave) for p in vivos):
                continue
            r = self.fotos_de_clave(clave, momentos, n_max, usadas)
            if not r:
                continue
            elegidas = r[0][:max(0, cupo // d)]
            if len(elegidas) < 2:
                continue
            usadas |= r[1]
            for k, f in enumerate(elegidas):
                p = {"tipo": "foto", "item": f, "dur_f": d, "orden": _hora(f), "momento": f.get("momento"),
                     "relleno": True, "bloque_clave": clave,
                     "hash": int(f["dhash"], 16) if f.get("dhash") else None}
                if k == 0:
                    p["clave_vivo"] = BLOQUE_TITULO.get(clave, clave)
                piezas.append(p)
                cupo -= d
            print("%s: «%s» solo tiene fotos (ni un video a esa hora): entra con %d fotos en orden (%s - %s)." % (
                self.sufijo, clave, len(elegidas), _hora(elegidas[0]).strftime("%H:%M"),
                _hora(elegidas[-1]).strftime("%H:%M")))
        self.fotos_usadas.update(usadas)
        return piezas

    def zona(self, momentos, dur_f, corte, rng, dron_primero, con_fotos=False, fundir=False):
        """Planos de video (las mejores tomas libres) para llenar dur_f frames, en orden cronologico. Si las tomas
        buenas no alcanzan se rellena con dron y, con con_fotos, con fotos del momento (self.relleno dice cuantos)."""
        fps = self.fps
        lo, hi = corte
        self.claves_zona = set()                 # (mejora 404) los pasos del día que ya enseña este capítulo
        vz = [v for v in self.vids if v.get("momento") in momentos
              or any(m in momentos for _, _, m in v.get("tramos") or [])]
        filtro = momentos
        if not vz:
            aviso("No hay videos de %s; se usa material de todo el evento." % "/".join(momentos))
            vz, filtro = self.vids, None
        # (1.9.34) en los capitulos de 15/30, primero los momentos en vivo; el resto, al ritmo como siempre
        vivos = []
        if con_fotos and len(momentos) == 1 and lo >= LARGO_DESDE_S and self.es_largo():
            vz_vivo = [v for v in vz if v.get("tipo") != "dron"]
            if self.voz_fuera and self.sin_sonido():     # (7-dic) los clips con voz aunque su imagen no sirva
                ya_v = {v["ruta"] for v in vz_vivo}
                vz_vivo += [v for v in self.voz_fuera if v["ruta"] not in ya_v and (
                    filtro is None or v.get("momento") in momentos
                    or any(m in momentos for _, _, m in v.get("tramos") or []))]
            vivos = self._en_vivo(vz_vivo, filtro, dur_f)
            if momentos[0] == "FIESTA":          # (propuesta 6) y los mensajes a la camara, en un bloque
                vivos += self._mensajes([v for v in vz if v.get("tipo") != "dron"], filtro, dur_f)
            try:                                 # (3-dic) y los momentos clave que solo tienen fotos
                vivos += self._bloques_fotos(momentos, vivos, dur_f)
            except Exception as ex:
                aviso("Bloques de fotos de los momentos clave: %s" % ex)
        cortes, rest = [], dur_f - sum(p["dur_f"] for p in vivos)
        while rest > 0:
            c = int(round(rng.uniform(lo, hi) * fps))
            if rest - c < int(lo * fps * 0.6):
                c = rest
            c = min(c, rest)
            cortes.append(c)
            rest -= c
        # (1.8.7, la persona: «usa las tomas aéreas en momentos claves») el capitulo ABRE desde el aire: la mejor toma
        # de dron de ese momento, en el plano mas largo (las aereas necesitan tiempo); si no hay, como siempre
        clave_dron = None
        if dron_primero and len(cortes) >= 3:
            largo_d = max(cortes)
            clave_dron = self.dron_clave(filtro, largo_d)
            if clave_dron is not None:
                cortes.remove(largo_d)
        cand = [(v, [x for x in self.libres(v, filtro) if x[1] - x[0] >= lo]) for v in vz]
        cand = [(v, ls) for v, ls in cand if ls]
        # (6-dic) la ceremonia y la fiesta son de la GENTE: la decoración sin gente pesa PESO_DECO (una mesa quieta de
        # 74 s pesaba 4 veces el primer baile) y llena como mucho TOPE_DECO de los planos (o lo que haga falta si las
        # tomas con gente no alcanzan para el resto)
        de_gente = len(momentos) == 1 and momentos[0] in MOMENTOS_GENTE
        deco = [de_gente and v["tipo"] == "video" and _es_decoracion(v) for v, _ls in cand]
        # (16-dic, con la mejora 1558: CLIP ya no ve gente en los anillos en su caja ni en el vestido colgado y en el de
        # 15 min le ganaban a la novia arreglándose) en los PREPARATIVOS los objetos sin la festejada pesan PESO_DECO y
        # llenan como mucho TOPE_OBJETOS_PREPARA de los planos (o lo que haga falta si las tomas de ella no alcanzan)
        prepara = list(momentos) == ["MAQUILLAJE"] and _mejora(1558)
        if prepara:
            deco = [v["tipo"] == "video" and not v.get("prota") and (_es_decoracion(v) or es_toma_de_detalle(v))
                    for v, _ls in cand]
        posa = [de_gente and v["tipo"] == "video" and not d and _es_posado(v) for (v, _ls), d in zip(cand, deco)]
        charla = [momentos == ["FIESTA"] and not self.es_largo() and v["tipo"] == "video" and not d and not q
                  and _es_discurso(v) for (v, _ls), d, q in zip(cand, deco, posa)]
        pesos, topes = [], []
        for (v, ls), es_deco, es_posa, es_charla in zip(cand, deco, posa, charla):
            largo = sum(b - a for a, b in ls)
            peso = largo * (0.2 + self.puntaje(v, 0, v["dur"])) * (PESO_DECO if es_deco else 1.0) * \
                (PESO_POSADO if es_posa else 1.0) * (PESO_DISCURSO if es_charla else 1.0)
            peso *= peso_formato(v)              # (18-nov) lo vertical en el horizontal (1.9.1: y al reves), si falta
            if v["ruta"] in (getattr(self, "otras_plantillas", None) or ()):
                peso *= 0.2                      # (1.8.7) ya salio en otra plantilla: solo si no hay otra cosa
            # (14-dic, mejora 344 de las 200: VISTO en el de 1 min de la boda 14-nov, 023, 055, 048, 085 y 086 en el
            # resumen y otra vez en su capitulo) en 1 y 3 min lo que ya salio en el resumen pesa menos en el capitulo
            if v["ruta"] in (getattr(self, "en_apertura", None) or ()) and _mejora(344):
                peso *= PESO_EN_APERTURA
            pesos.append(peso)
            # (1.8.7) como mucho MAX_USOS_TOMA planos de cada toma en toda la version (cuenta lo que ya salio antes).
            # n planos piden n cortes y n-1 separaciones (6-dic, boda civil CC: la 005 con 1 s libre daba 0 planos y
            # el maquillaje repetia la 006)
            topes.append(max(0, min(int((largo + SEPARACION + 1e-6) // (lo + SEPARACION)),
                                    (getattr(self, "tope_toma", None) or MAX_USOS_TOMA) - self.usos.get(v["ruta"], 0))))
        # (14-dic, mejora 294 de las 200) un capítulo donde la festejada (o los novios) sale poco: sus tomas suben hasta
        # pesar PROTA_CAPITULO_MIN del capítulo (como mucho x PROTA_CAPITULO_MAX); el video es de ella
        if _mejora(294) and de_gente and pesos:
            de_ella = [bool(v.get("prota")) for v, _ls in cand]
            p_ella = sum(p for p, e in zip(pesos, de_ella) if e)
            p_todo = sum(pesos)
            if 0 < p_ella < PROTA_CAPITULO_MIN * p_todo:
                x = min(PROTA_CAPITULO_MAX, PROTA_CAPITULO_MIN * (p_todo - p_ella) / ((1 - PROTA_CAPITULO_MIN) * p_ella))
                pesos = [p * x if e else p for p, e in zip(pesos, de_ella)]
        # variedad: los videos del mismo encuadre (la camara en el tripode, varios archivos seguidos) cuentan como uno
        # y todo el dron junto tiene su propio tope (es bonito, pero no es el evento)
        grupo = list(range(len(cand)))
        for i in range(len(cand)):
            if cand[i][0]["tipo"] == "dron":
                grupo[i] = "dron"
                continue
            for j in range(i):
                if grupo[j] != "dron" and self.mismo_encuadre(cand[i][0], cand[j][0]):
                    grupo[i] = grupo[j]
                    break
        # (1.8.7) escena continua de cada toma (por la hora real): ninguna llena mas de ESCENA_MAX_PARTE del capitulo
        escena = [0] * len(cand)
        if lo >= LARGO_DESDE_S and len(cand) >= 2:
            orden_h = sorted(range(len(cand)), key=lambda i: _hora(cand[i][0]))
            n_esc, fin_esc = 0, None
            for i in orden_h:
                v = cand[i][0]
                ini_v = _hora(v)
                if fin_esc is not None and (ini_v - fin_esc).total_seconds() > ESCENA_PAUSA_S:
                    n_esc += 1
                escena[i] = n_esc
                fin_v = _hora(v, v.get("dur", 0))
                fin_esc = fin_v if fin_esc is None or fin_v > fin_esc else fin_esc
        tope_escena = int(math.ceil(len(cortes) * ESCENA_MAX_PARTE)) if len(set(escena)) >= 2 else len(cortes)
        varios = len(set(grupo)) >= 3
        tope_de = {g: (max(1, int(math.ceil(len(cortes) * TOPE_DRON))) if g == "dron" and varios else
                       max(2, int(math.ceil(len(cortes) * TOPE_MISMO_ENCUADRE))) if varios else len(cortes))
                   for g in set(grupo)}
        total = sum(pesos)
        tope_deco = len(cortes)
        con_gente = sum(t for t, d in zip(topes, deco) if not d)
        if any(deco) and con_gente:
            tope_deco = max(int(math.ceil(len(cortes) * (TOPE_OBJETOS_PREPARA if prepara else TOPE_DECO))),
                            len(cortes) - con_gente)
        tope_posa = len(cortes)
        del_momento = sum(t for t, d, q in zip(topes, deco, posa) if not d and not q)
        if any(posa):
            de_deco = min(tope_deco, sum(t for t, d in zip(topes, deco) if d))     # lo que la decoración llena
            tope_posa = max(int(math.ceil(len(cortes) * TOPE_POSADO)), len(cortes) - del_momento - de_deco)
        tope_charla = len(cortes)                # (mejora 31) los discursos de la fiesta de 1 y 3 min
        if any(charla):
            sin_charla = sum(t for t, d, q, c in zip(topes, deco, posa, charla) if not d and not q and not c)
            tope_charla = max(int(math.ceil(len(cortes) * TOPE_DISCURSO)), len(cortes) - sin_charla)
        if os.environ.get("TRAILER_DIAG_ZONA"):
            print("   zona %s: %d cortes, %d candidatas (%d posan, %d decoración, %d discursos), caben %d del momento; "
                  "tope posados %d, decoración %d, discursos %d" % (
                      momentos, len(cortes), len(cand), sum(posa), sum(deco), sum(charla), del_momento, tope_posa,
                      tope_deco, tope_charla))

        def repartir(topes):
            cuenta, en_grupo, en_esc, en_deco, en_posa, en_charla = [0] * len(cand), {}, {}, [0], [0], [0]
            if total <= 0:
                return cuenta
            ideal = [len(cortes) * p / total for p in pesos]
            orden = sorted(range(len(cand)), key=lambda i: -ideal[i])
            for i in orden:                         # primero la parte entera, sin pasar el tope de su encuadre
                n = min(int(ideal[i]), topes[i], tope_de[grupo[i]] - en_grupo.get(grupo[i], 0),
                        tope_escena - en_esc.get(escena[i], 0))
                if deco[i]:
                    n = min(n, tope_deco - en_deco[0])
                if posa[i]:
                    n = min(n, tope_posa - en_posa[0])
                if charla[i]:
                    n = min(n, tope_charla - en_charla[0])
                if n > 0:
                    cuenta[i] = n
                    en_grupo[grupo[i]] = en_grupo.get(grupo[i], 0) + n
                    en_esc[escena[i]] = en_esc.get(escena[i], 0) + n
                    en_deco[0] += n if deco[i] else 0
                    en_posa[0] += n if posa[i] else 0
                    en_charla[0] += n if charla[i] else 0
            # lo que falta, a las de mas peso primero (antes: por la parte decimal, que con tope por toma dejaba fuera
            # a las mejores)
            falta = len(cortes) - sum(cuenta)
            while falta > 0:
                hubo = False
                for i in orden:
                    if falta > 0 and cuenta[i] < topes[i] and en_grupo.get(grupo[i], 0) < tope_de[grupo[i]] and \
                            en_esc.get(escena[i], 0) < tope_escena and not (deco[i] and en_deco[0] >= tope_deco) \
                            and not (posa[i] and en_posa[0] >= tope_posa) \
                            and not (charla[i] and en_charla[0] >= tope_charla):
                        cuenta[i] += 1
                        en_deco[0] += 1 if deco[i] else 0
                        en_posa[0] += 1 if posa[i] else 0
                        en_charla[0] += 1 if charla[i] else 0
                        en_grupo[grupo[i]] = en_grupo.get(grupo[i], 0) + 1
                        en_esc[escena[i]] = en_esc.get(escena[i], 0) + 1
                        falta -= 1
                        hubo = True
                if not hubo:
                    break
            return cuenta
        # (17-nov, XV 8-nov: el de 1 min sacaba 5 veces la misma toma larga de la fiesta y 3 otra, con 56 videos de
        # fiesta sin usar: el reparto es por minutos de toma y una de 10 min se lo lleva todo) VARIEDAD: cada toma sale
        # como mucho lo justo para llenar la zona entre todas (x1,5); si asi no alcanza, se reparte como antes.
        por_toma = max(1, int(math.ceil(1.5 * len(cortes) / float(max(1, len(cand))))))
        cuenta = repartir([min(t, por_toma) for t in topes])
        if sum(cuenta) < len(cortes):
            cuenta = repartir(topes)
        # (18-nov, «crear historias con el video: tú sabes cómo es el proceso de una boda y de unos quince años») Los
        # PASOS del momento (HISTORIA: maquillaje, vestido... entrada, vals, brindis, pastel, baile) que el material
        # tiene no se quedan fuera: si ninguna toma elegida muestra un paso, entra la mejor que lo muestra, quitandole
        # un plano a la que mas tiene. El orden sigue siendo el de la hora (la historia del dia).
        if len(momentos) == 1 and len(cortes) >= 2:
            pasos = (HISTORIA.get(TIPO_EVENTO) or HISTORIA["xv"]).get(momentos[0]) or []
            falta_h = []
            for paso in pasos:
                con = [i for i, (v, _ls) in enumerate(cand) if set(paso) & _lo_que_muestra(v)]
                if not con or any(cuenta[i] > 0 for i in con):
                    continue
                mejor = max((i for i in con if topes[i] >= 1), key=lambda i: pesos[i], default=None)
                dona = max(range(len(cand)), key=lambda i: cuenta[i]) if cand else None
                if mejor is not None and dona is not None and cuenta[dona] >= 2:
                    cuenta[dona] -= 1
                    cuenta[mejor] = 1
                else:
                    falta_h.append(paso[0])
            self.historia = {"pasos": [p[0] for p in pasos],
                             "hay": [p[0] for p in pasos if any(set(p) & _lo_que_muestra(v) for v, _ in cand)],
                             "sin_sitio": falta_h}
        piezas, pendientes, cola = list(vivos), [], list(cortes)
        por_toma_c = list(zip(cand, cuenta))
        if _mejora(402) and not self.es_largo():
            # (14-dic, mejora 402; VISTO en el de 3 min de la boda 14-nov: 4 planos de la ceremonia repetidos con 37
            # tomas, cada uno un corte de 4 s que le tocó a una toma con tramos libres de 3,5 s) los cortes largos, a las
            # tomas con los tramos libres más largos (pop() saca el más largo); el orden en la línea sigue siendo la hora.
            # Solo en 1 y 3 min: MEDIDO en el de 15 min, las repeticiones de verdad subían de 3 a 8 (sus planos largos
            # ya se reparten por los momentos en vivo y _alargar)
            cola.sort()
            por_toma_c.sort(key=lambda t: -max([b - a for a, b in t[0][1]] or [0.0]))
        for (v, ls), n in por_toma_c:
            if n <= 0:
                continue
            largos = [cola.pop() for _ in range(min(n, len(cola)))]
            puestos, sobran = self._colocar(v, ls, largos)
            piezas += puestos
            pendientes += sobran
        pendientes += cola
        self.relleno = {"dron": 0, "fotos": 0}
        if pendientes:                          # no alcanzan las tomas buenas: dron, fotos y, al final, repetir
            hay = sum(1 for p in piezas if p["tipo"] == "dron")
            pendientes = self._rellenar_dron(pendientes, piezas, max(0, int(len(cortes) * TOPE_DRON) - hay), filtro)
        # (1.8.7) cupo de tiempo de cada escena continua (lo que ya entro cuenta); _reusar y _alargar lo respetan
        esc_de = {cand[i][0]["ruta"]: escena[i] for i in range(len(cand))}
        tiempo_esc = {}
        for p in piezas:
            e = esc_de.get(p["item"]["ruta"]) if p["tipo"] != "foto" else None
            if e is not None:
                tiempo_esc[e] = tiempo_esc.get(e, 0) + p["dur_f"]
        tope_f = int(dur_f * ESCENA_MAX_PARTE) if len(set(escena)) >= 2 else None
        self._cupo_escena = (esc_de, tope_f, tiempo_esc)
        reusos, sobran = 0, []
        for d in pendientes:                    # otra parte de una toma que aun no sale 2 veces
            p = self._reusar([v for v in vz if self.cabe_escena(v, d)], d, rng, filtro)
            if p:
                self.cabe_escena(p["item"], p["dur_f"], sumar=True)
            if p:
                piezas.append(p)
                reusos += 1
            else:
                sobran.append(d)
        if sobran and lo >= LARGO_DESDE_S:      # (1.8.7) antes que fotos: los planos buenos duran mas
            sobran = self._alargar(piezas, sobran, filtro, hi * LARGO_X, (lo + hi) / 2.0)
        largo_v = con_fotos and len(momentos) == 1 and self.es_largo()
        if sobran and largo_v and lo >= LARGO_DESDE_S:
            # (1.9.34) en 15/30, antes que fotos, los planos de video duran mucho mas (hasta ALARGAR_LARGO_S)
            sobran = self._alargar(piezas, sobran, filtro, max(hi * LARGO_X, ALARGAR_LARGO_S), (lo + hi) / 2.0)
        if sobran and largo_v and _mejora(2388):
            # (21-dic, mejora 2388; REGLA de la persona: «solo rellenas con fotos si es necesario para llegar a los
            # tiempos»; MEDIDO en el de 15 min de la boda 19-dic: 3:15 de fotos con 53 min grabados y solo 11:12
            # distintos en el video —de una toma de 8 min se veían 9 s—) ANTES que cualquier foto, otra parte que aún
            # no salió de una toma con gente de ese momento (lejos de lo ya visto de ella y sin llenar su escena)
            falta_v = []
            for d in sobran:
                p = self._otra_parte([v for v in vz if self.cabe_escena(v, d)], d, filtro, deco_max=MAX_USOS_TOMA,
                                     antes_de_fotos=True)
                if p:
                    self.cabe_escena(p["item"], p["dur_f"], sumar=True)
                    piezas.append(p)
                else:
                    falta_v.append(d)
            sobran = falta_v
        aparte = []
        if sobran:
            # (1.9.34) y las fotos, solo de acento: como mucho FOTOS_PARTE_LARGO del capitulo (lo que pase, otra parte
            # de una toma aunque ya haya salido: el video del evento antes que una presentacion de fotos)
            ya_f = sum(p["dur_f"] for p in piezas if p.get("tipo") == "foto")
            parte_f = (FOTOS_PARTE_LARGO if largo_v else FOTOS_PARTE_RESUMEN) if self.es_largo() else FOTOS_PARTE_CORTO
            cupo_f = max(0, int(dur_f * parte_f) - ya_f)
            entran = []
            for d in sorted(sobran):
                if d <= cupo_f:
                    entran.append(d)
                    cupo_f -= d
                else:
                    aparte.append(d)
            sobran = entran
        if sobran and self.es_largo():          # (1.8.7) antes que pasar de 2 veces una toma: fotos (3-dic: solo
            sobran = self._rellenar_fotos(sobran, piezas, filtro or momentos)          # en 15/30), las de ese
            # (1.9.28, MEDIDO en el de 30 min de la boda 14-nov: en la FIESTA faltaban 106 fotos para 53 huecos de 8,5 s,
            # habia 76 y los 15 huecos que sobraron fueron el MISMO tramo del pastel 13 veces) si no alcanzan, cada foto
            # dura mas (FOTO_RELLENO_LARGO_S) y luego vuelven fotos ya vistas en otro capitulo: antes que repetir video
            if sobran:
                sobran = self._rellenar_fotos(sobran, piezas, filtro or momentos, hi_s=FOTO_RELLENO_LARGO_S)
            if sobran:
                sobran = self._rellenar_fotos(sobran, piezas, filtro or momentos, hi_s=FOTO_RELLENO_LARGO_S,
                                              reusar=True)
            # (30-nov, boda 14-nov ZONA 11, de 30 min: 20 fotos de la fiesta y 23 de la ceremonia en el capitulo del
            # MAQUILLAJE; 39 de la fiesta en la ceremonia, y la FIESTA se quedo sin ninguna) las fotos de OTRO momento
            # rompen la historia: solo en el resumen (que mezcla todo el dia), nunca en un capitulo
            if sobran and (not momentos or len(momentos) > 1):                         # momento y luego las demas
                sobran = self._rellenar_fotos(sobran, piezas, None)
        if aparte and largo_v:
            # (2-dic, la persona sobre el de 30 min de la boda 14-nov: «más corto, sin relleno… o rellena con fotos»;
            # VISTO: lo que no cabía en el 10 % de fotos se llenó con otras partes de las mismas tomas —el piso, el
            # vestido colgado 10 veces—) cuando el video del momento no alcanza, primero fotos NUEVAS de ese momento
            # hasta FOTOS_PARTE_FALTA del capítulo; después, otra parte buena de una toma
            ya_f = sum(p["dur_f"] for p in piezas if p.get("tipo") == "foto")
            cupo_f = max(0, int(dur_f * FOTOS_PARTE_FALTA) - ya_f)
            con_foto, resto = [], []
            for d in sorted(aparte):
                if d <= cupo_f:
                    con_foto.append(d)
                    cupo_f -= d
                else:
                    resto.append(d)
            if con_foto:
                resto += self._rellenar_fotos(con_foto, piezas, filtro or momentos)
            aparte = resto
        corto = not self.es_largo()
        if aparte and corto:
            # (7-dic, la persona sobre la fiesta del de 1 min de la boda 14-nov —las mesas de la 048 cuatro veces, el
            # pastel tres—: «planos B-roll pero no forzar tanto») en 1 y 3 min, antes que otra parte de una toma que ya
            # dio sus planos, los planos buenos duran más: menos cortes, no más de lo mismo
            aparte = self._alargar(piezas, aparte, filtro, hi * LARGO_X, (lo + hi) / 2.0)
        if aparte:
            # (1.9.34) lo que el tope de fotos dejo fuera: otra parte de una toma de ESE momento; si no hay, fotos.
            # (7-dic) en 1 y 3 min, de una toma CON gente: la decoración sin nadie (B-roll) no pasa de MAX_USOS_TOMA
            sin = []
            for d in aparte:
                p = self._otra_parte(vz, d, filtro, deco_max=MAX_USOS_TOMA if corto else None)
                if p:
                    piezas.append(p)
                else:
                    sin.append(d)
            if sin and corto:                    # (3-dic) en 1 y 3 min sin fotos: lo que falte, se repite (abajo)
                sobran += sin
            elif sin:
                sobran += self._rellenar_fotos(sin, piezas, filtro or momentos, hi_s=FOTO_RELLENO_LARGO_S, reusar=True)
        sin_toma = []
        for d in sobran:                        # ultimo recurso: ni fotos quedan, se repite la mejor toma posible
            p = self._reusar(vz, d, rng, filtro, tope=False)
            if p:
                piezas.append(p)
                reusos += 1
                self.repetidos = getattr(self, "repetidos", 0) + 1
                if getattr(self, "repetidas", None) is not None:   # (mejora 2001) la película acorta lo que repite
                    self.repetidas.append(p)
            else:
                sin_toma.append(d)
        if sin_toma and not self.es_largo():    # (3-dic) en 1 y 3 min, una foto solo si no hay ni una toma que repetir
            self._rellenar_fotos(sin_toma, piezas, filtro or momentos, hi_s=FOTO_RELLENO_LARGO_S, reusar=True)
        piezas.sort(key=lambda p: p["orden"])
        if clave_dron is not None:
            piezas.insert(0, clave_dron)
        elif dron_primero:
            dron = next((p for p in piezas if p["tipo"] == "dron"), None)
            if dron is not None:
                piezas.remove(dron)
                piezas.insert(0, dron)
        self.separar(piezas, dos=fundir)
        if fundir:     # (6-dic) lo que no se pudo separar, en un plano seguido (el armado automatico; las plantillas
            #            tienen armar_ref.sin_seguidas); la cuenta la dice el armado de cada version
            self.fundidos = getattr(self, "fundidos", 0) + self._fundir_seguidas(piezas, filtro)
            self.separar(piezas, atras=True)     # lo que no se pudo fundir (en vivo, voz...): con uno de antes
        self.alternar_cerrados(piezas)           # (8-dic, mejora 37) ni dos primeros planos seguidos
        return piezas, reusos

    @staticmethod
    def _rodeada_en_su_camara(i, todos, minutos=RODEADA_MIN, cuantas=RODEADA_TOMAS):
        """(9-dic, VISTO en la boda 27-nov: el photo booth de la fiesta —invitadas probándose sombreros con la novia, a
        las 21:24— lo leyó la IA como «Maquillaje y peinado de la novia» y pasó al capítulo de preparativos) True si la
        MISMA cámara (prefijo del nombre original: su orden no depende de que el reloj esté en hora) grabó, entre sus
        `cuantas` tomas de antes y sus `cuantas` de después a menos de `minutos`, algo que la IA VIO como el momento que
        le da la hora a esta toma, a los dos lados, y ninguna de ellas es de preparativos claros. Con la cámara
        de reloj corrido de 1.8.7 (toda su tanda son preparativos) da False y la toma pasa a preparativos como antes."""
        m = i.get("momento")
        if not m or m == "MAQUILLAJE":
            return False

        def camara(o):
            pref = re.match(r"[A-Za-z]+", o.get("nombre_original") or "")
            return pref.group(0).upper() if pref else None
        cam = camara(i)
        try:
            h = _hora(i)
        except (KeyError, TypeError, ValueError):
            return False
        if not cam:
            return False
        lim = datetime.timedelta(minutes=minutos)
        antes, despues = [], []
        for o in todos:
            if o is i or o.get("tipo") != i.get("tipo") or camara(o) != cam:
                continue
            try:
                ho = _hora(o)
            except (KeyError, TypeError, ValueError):
                continue
            if h - lim <= ho < h:
                antes.append((h - ho, o))
            elif h < ho <= h + lim:
                despues.append((ho - h, o))
        lados = []
        for lado in (antes, despues):
            cerca = [o for _, o in sorted(lado, key=lambda x: x[0])[:cuantas]]
            if any(re.search(PREPARATIVOS_VISTOS, _sin_acentos((o.get("ia") or {}).get("escena") or "")) for o in cerca):
                return False
            lados.append(any((o.get("ia") or {}).get("momento") == m for o in cerca))
        return all(lados)

    @staticmethod
    def _momento_vecinas(i, todos, minutos=ENTRE_MIN):
        """(1.9.1) El momento de las tomas que hay justo antes Y justo despues de esta por la hora (a menos de
        `minutos`, de cualquier camara; sin contar las que la IA paso a preparativos), si es uno solo; si no, None."""
        try:
            h = _hora(i)
        except (KeyError, TypeError, ValueError):
            return None
        lim = datetime.timedelta(minutes=minutos)
        antes, despues = set(), set()
        for o in todos:
            if o is i or o.get("por") == "ia (preparativos que se ven)" or not o.get("momento"):
                continue
            try:
                ho = _hora(o)
            except (KeyError, TypeError, ValueError):
                continue
            if h - lim <= ho < h:
                antes.add(o["momento"])
            elif h < ho <= h + lim:
                despues.add(o["momento"])
        comun = antes & despues
        return next(iter(comun)) if len(comun) == 1 else None

    def cabe_escena(self, v, f, sumar=False):
        """(1.8.7) La escena continua de la toma v aun tiene sitio para f cuadros (ESCENA_MAX_PARTE del capitulo)."""
        esc_de, tope_f, tiempo = getattr(self, "_cupo_escena", None) or ({}, None, {})
        e = esc_de.get(v.get("ruta"))
        if tope_f is None or e is None:
            return True
        if tiempo.get(e, 0) + f > tope_f:
            return False
        if sumar:
            tiempo[e] = tiempo.get(e, 0) + f
        return True

    def _alargar(self, piezas, largos, momentos, hasta_s, medio_s):
        """(1.8.7) Material corto: antes que fotos, los planos de video que ya entraron duran mas (hasta `hasta_s`), con
        lo que sigue o lo que viene antes en su misma toma (si es bueno, de ese momento y no se uso). Los mejores
        primero. Devuelve los largos que aun faltan (en planos de ~medio_s)."""
        fps = self.fps
        falta = sum(largos)
        tope_f = int(hasta_s * fps)
        orden = sorted((p for p in piezas if p["tipo"] != "foto" and not p.get("dron_clave")),
                       key=lambda p: -self.puntaje(p["item"], p["ini"], p["dur_f"] / float(fps)))
        for p in orden:
            if falta <= 0:
                break
            v = p["item"]
            sitio = (min(tope_f, int(ALARGAR_MUDA_S * fps)) if toma_muda(v) else tope_f) - p["dur_f"]
            if sitio < int(1.0 * fps):
                continue
            a0, a1 = p["ini"], p["ini"] + p["dur_f"] / float(fps)
            propias = self.usados.get(v["ruta"], [])
            otros = [w for w in propias if not (abs(w[0] - a0) < 1e-6 and abs(w[1] - a1) < 1e-6)]
            libres = restar(self.utiles(v, momentos), [(x - SEPARACION, y + SEPARACION) for x, y in otros])
            tramo = next(((x, y) for x, y in libres if x <= a0 + 1e-6 and a1 <= y + 1e-6), None)
            if tramo is None:
                continue
            mas_fin = max(0, min(sitio, int((tramo[1] - a1) * fps), falta))
            if mas_fin and self.puntaje(v, a1, mas_fin / float(fps)) < umbral_plano(v):
                mas_fin = 0
            mas_ini = max(0, min(sitio - mas_fin, int((a0 - tramo[0]) * fps), falta - mas_fin))
            if mas_ini and self.puntaje(v, a0 - mas_ini / float(fps), mas_ini / float(fps)) < umbral_plano(v):
                mas_ini = 0
            if mas_fin + mas_ini <= 0 or not self.cabe_escena(v, mas_fin + mas_ini, sumar=True):
                continue
            p["ini"] = a0 - mas_ini / float(fps)
            p["dur_f"] += mas_fin + mas_ini
            p["orden"] = _hora(v, p["ini"])
            p["alargado"] = True
            for k, w in enumerate(propias):
                if abs(w[0] - a0) < 1e-6 and abs(w[1] - a1) < 1e-6:
                    propias[k] = (p["ini"], p["ini"] + p["dur_f"] / float(fps))
                    break
            falta -= mas_fin + mas_ini
        if falta <= 0:
            return []
        n = max(1, int(round(falta / (medio_s * fps))))
        base = falta // n
        return [base + (1 if i < falta - base * n else 0) for i in range(n)]

    def _rellenar_dron(self, largos, piezas, cupo, momentos=None):
        """Planos de dron que aun no se usaron para lo que falta, hasta `cupo`. Devuelve los largos que siguen sin
        llenar. (19-nov, la persona: «no vas a poner una toma del dron del día si van por la fiesta... sé coherente
        dónde va en el orden») solo el dron de ESOS momentos; antes, de cualquiera."""
        faltan = []
        for lf in sorted(largos, reverse=True):
            l = lf / float(self.fps)
            puesto = None
            if cupo > 0:
                for v in sorted((d for d in self.vids if d["tipo"] == "dron" and self.puede_usar(d)
                                 and (not momentos or d.get("momento") in momentos)),
                                key=lambda d: -self.puntaje(d, 0, d["dur"])):
                    ls = [x for x in self.libres(v) if x[1] - x[0] >= l]
                    if ls:
                        puesto, _ = self._colocar(v, ls, [lf])
                        if puesto:
                            break
            if puesto:
                piezas += puesto
                cupo -= 1
                self.relleno["dron"] += 1
            else:
                faltan.append(lf)
        return faltan

    def _rellenar_fotos(self, largos, piezas, momentos, hi_s=None, reusar=False):
        """Fotos del mismo momento (nitidas, sin quemar, sin repetir) para lo que falta: cada hueco se llena con
        fotos de 3 a 4,5 s. Devuelve los largos que siguen sin llenar. (1.9.28) hi_s: hasta cuanto dura cada foto;
        reusar: tambien las ya usadas en OTRO capitulo (nunca dos veces en este)."""
        if self.sin_fotos():                     # (mejora 2001) la película: ninguna foto después de la intro
            return list(largos)
        fps = self.fps
        lo, hi = (int(round(x * fps)) for x in FOTO_RELLENO_S)
        if hi_s:
            hi = int(round(hi_s * fps))
        en_zona = {p["item"]["ruta"] for p in piezas if p.get("tipo") == "foto"}
        cand = [f for f in self.fotos if (f["ruta"] not in self.fotos_usadas or (reusar and f["ruta"] not in en_zona))
                and (not momentos or f.get("momento") in momentos)
                and not (momentos and _foto_de_otro_momento(f, momentos))
                and f.get("quemado", 0.0) < 0.12 and f.get("brillo", 0.5) >= BRILLO_MIN_INTRO]

        def partir(h):
            out = []
            for lf in largos:                   # un hueco largo son varias fotos
                k = max(1, int(math.ceil(lf / float(h))))
                base = lf // k
                out.append([base + (1 if i < lf - base * k else 0) for i in range(k)])
            return out
        tramos = partir(hi)
        # (1.9.28) si no alcanzan para todos los huecos, menos fotos por hueco y mas largas (hasta FOTO_RELLENO_LARGO_S):
        # antes se gastaban 2 por hueco en los primeros y los ultimos se llenaban repitiendo un video
        if sum(len(t) for t in tramos) > len(cand):
            tramos = partir(max(hi, int(round(FOTO_RELLENO_LARGO_S * fps))))
        pedidas = sum(len(t) for t in tramos)
        con_gente = [f for f in cand if f.get("caras")]          # fotos con alguien de frente antes que detalles
        if len(con_gente) >= pedidas:
            cand = con_gente
        nit = sorted(f["nitidez"] for f in cand if f.get("nitidez") is not None)
        if len(nit) > 2 * pedidas:               # sobran: fuera el 30 % menos nitido
            corte = nit[int(len(nit) * 0.3)]
            cand = [f for f in cand if f.get("nitidez") is None or f["nitidez"] >= corte]
        sel = espaciadas(cand, pedidas)
        if os.environ.get("TRAILER_DEPURAR_RELLENO"):
            print("DEPURAR relleno fotos: momentos=%s huecos=%s pedidas=%d cand=%d sel=%d usadas=%d" % (
                momentos, [round(sum(t) / float(fps), 1) for t in tramos], pedidas, len(cand), len(sel),
                len(self.fotos_usadas)))
        faltan = []
        for t in tramos:
            if len(sel) < len(t) or min(t) < lo // 2:
                faltan.append(sum(t))
                continue
            for d in t:
                f = sel.pop(0)
                self.fotos_usadas.add(f["ruta"])
                piezas.append({"tipo": "foto", "item": f, "dur_f": d, "orden": _hora(f), "momento": f.get("momento"),
                               "relleno": True, "hash": int(f["dhash"], 16) if f.get("dhash") else None})
                self.relleno["fotos"] += 1
        return faltan

    @staticmethod
    def _parecidas(a, b):
        """Dos planos que se ven casi iguales (mismo video o mismo encuadre): juntos se ven como un salto."""
        if a["item"] is b["item"]:
            return True
        ha, hb = a.get("hash"), b.get("hash")
        return ha is not None and hb is not None and (ha ^ hb).bit_count() <= PARECIDAS

    @classmethod
    def separar(cls, piezas, alcance=4, atras=False, dos=False):
        """Variedad: que no vayan dos planos seguidos del MISMO video ni del mismo encuadre (se ve como un salto). Se
        adelanta un plano cercano distinto (hasta `alcance` puestos), asi el orden sigue siendo casi cronologico.
        atras: si adelante no hay con que, el de antes cambia de lugar con uno anterior (el ultimo recurso, despues de
        _fundir_seguidas). Devuelve cuantos pares quedaron pegados (cuando el momento tiene un solo video no hay con
        que separar).
        dos (6-dic, VISTO: 16 «A-B-A» en el XV de 3 min —la misma toma con UN plano en medio, el ida y vuelta 001/008/001
        del resumen— y el maquillaje de la CC 006/dron/006/dron/006): se adelantan DOS planos distintos (A-X-Y-A); si
        solo hay uno (dos tomas que se turnan), el par se queda junto y _fundir_seguidas lo hace UN plano. Solo donde
        despues se funde (el armado automatico; las plantillas, como antes)."""
        n = len(piezas)
        for i in range(1, n):
            if not cls._parecidas(piezas[i], piezas[i - 1]):
                continue
            if piezas[i].get("bloque_clave") and piezas[i].get("bloque_clave") == piezas[i - 1].get("bloque_clave"):
                continue                         # (3-dic) las fotos de un momento clave van juntas
            for j in range(i + 1, min(n, i + 1 + alcance)):
                if not cls._parecidas(piezas[j], piezas[i - 1]):
                    if dos:
                        y = next((k for k in range(j + 1, min(n, i + 2 + alcance))
                                  if not cls._parecidas(piezas[k], piezas[j])
                                  and not cls._parecidas(piezas[k], piezas[i - 1])
                                  and not cls._parecidas(piezas[k], piezas[i])), None)
                        if y is None:            # el par queda junto: lo funde _fundir_seguidas (no A-X-A-X)
                            break
                        py, px = piezas.pop(y), piezas.pop(j)
                        piezas[i:i] = [px, py]
                    else:
                        piezas.insert(i, piezas.pop(j))
                    break
            else:
                # (6-dic, VISTO en el de 15 min de la boda 14-nov: la 048 y su momento en vivo al final de lo de antes
                # del baile) al final no hay con que hacia adelante: el de antes cambia de lugar con uno anterior que
                # no deje otro par pegado (ni parte un bloque de fotos). Solo tras fundir: un plano seguido se ve
                # mejor que la misma toma, otra y otra vez la primera (MEDIDO: antes de fundir subia los planos por
                # toma del XV de 3 min de 48 a 52)
                if not atras or piezas[i - 1].get("bloque_clave"):
                    continue
                for j in range(i - 2, max(-1, i - 2 - alcance), -1):
                    if piezas[j].get("bloque_clave"):
                        continue
                    prueba = list(piezas)
                    prueba[j], prueba[i - 1] = prueba[i - 1], prueba[j]
                    if not any(cls._parecidas(prueba[k], prueba[k - 1]) for k in range(max(1, j), min(n, i + 1))):
                        piezas[:] = prueba
                        break
        return sum(1 for a, b in zip(piezas, piezas[1:]) if cls._parecidas(a, b))

    @staticmethod
    def _cerrado(p):
        v = p.get("item") or {}
        return p.get("tipo") != "foto" and (v.get("cara_alto") or 0.0) >= CERRADO_ALTO

    @classmethod
    def alternar_cerrados(cls, piezas, alcance=3):
        """(8-dic, mejora 37) Que no vayan dos PRIMEROS PLANOS seguidos (cara grande y otra cara grande: se ve como un
        salto): se adelanta el plano abierto mas cercano (hasta `alcance` puestos) si no deja dos parecidos juntos ni
        parte un bloque de fotos. Sin el alto de la cara (material mirado antes) no cambia nada. Devuelve cuantos movio."""
        movidos, n = 0, len(piezas)
        for i in range(1, n):
            if not (cls._cerrado(piezas[i]) and cls._cerrado(piezas[i - 1])) or piezas[i].get("bloque_clave"):
                continue
            for j in range(i + 1, min(n, i + 1 + alcance)):
                if cls._cerrado(piezas[j]) or piezas[j].get("bloque_clave"):
                    continue
                prueba = list(piezas)
                prueba.insert(i, prueba.pop(j))
                if not any(cls._parecidas(prueba[k], prueba[k - 1]) for k in range(i, min(n, j + 2))):
                    piezas[:] = prueba
                    movidos += 1
                    break
        return movidos

    def _fundir_seguidas(self, piezas, momentos=None, fundible=PIEZA_FUNDIBLE, tope_s=None):
        """(6-dic, VISTO en el de 1 min de la boda civil CC: la iglesia era el MISMO dron 8 veces seguidas —10,2 / 10,4 /
        10,4 / 12,0...: trozos repetidos y saltos de 0,2 s— y el maquillaje la 006 cuatro veces; la persona: «los
        cortes tampoco») Dos planos seguidos de la MISMA toma que separar no pudo apartar (el momento no tiene otra) se
        funden en UN plano continuo del largo de los dos, en el tramo bueno de esa toma que los contiene y mejor se ve:
        se ve seguido en vez de a saltos o repetido, y los demas cortes no se mueven. Lo de 30 c/s cabe en menos toma
        (va al 80 % en la linea de 24: CONFORMAR_30_A_24). Devuelve cuantos fundio."""
        fps = float(self.fps)
        fundidos, i = 0, 1
        while i < len(piezas):
            a, b = piezas[i - 1], piezas[i]
            v = a["item"]
            if a["tipo"] == "foto" or b["tipo"] == "foto" or b["item"] is not v:
                i += 1
                continue
            if (set(a) | set(b)) - fundible:            # uno va en su instante (en vivo, con voz...): no se funden
                if self._absorber_seguida(piezas, i, momentos):
                    fundidos += 1
                    i = max(1, i - 1)
                    continue
                i += 1
                continue
            d = a["dur_f"] + b["dur_f"]
            l = d / fps
            tope_l = min(tope_s or ALARGAR_LARGO_S, ALARGAR_MUDA_S) if self.es_largo() and toma_muda(v) else tope_s
            if tope_l is None and self.es_largo():
                tope_l = ALARGAR_LARGO_S
            if v.get("tipo") == "dron":
                tope_l = min(tope_l or DRON_JUNTO_MAX_S, DRON_JUNTO_MAX_S)
            if tope_l and l > tope_l:            # (8-dic) juntos pasarian del plano mas largo que se admite (una toma
                # muda, ALARGAR_MUDA_S, la junte quien la junte: VISTO dos de 15 s de la misma hechos uno de 30)
                i += 1
                continue
            # lo que se ve de la toma: a 30 c/s en la linea de 24 va al 80 % (colocar, CONFORMAR_30_A_24) y la parte
            # que se ve va en el medio de [ini, ini + l]
            vf = float(v.get("fps") or 0)
            k = fps / vf if CONFORMAR_30_A_24 and fps == 24 and 28.0 <= vf <= 31.0 else 1.0
            m0 = l * (1.0 - k) / 2.0  # (m1 = l * (1.0 + k) / 2.0)
            a0, b0 = a["ini"], b["ini"]
            s0 = min(a0, b0)
            s1 = max(a0 + a["dur_f"] / fps, b0 + b["dur_f"] / fps)
            # (6-dic, VISTO en el de 3 min de la boda civil CC: la 017 fundida en 32 s volvia a pasar los 14 s de otro
            # plano suyo) mejor donde no pisa lo que ya sale de esa toma en la version (sin estos dos; se prueba tambien
            # justo antes y justo despues de cada parte usada); si no hay donde, se funde igual (pegados se ve peor)
            otras = [(q0, q1) for q0, q1 in self.usados.get(v["ruta"], [])
                     if not any(abs(q0 - p["ini"]) < 1e-6 and abs(q1 - (p["ini"] + p["dur_f"] / fps)) < 1e-6
                                for p in (a, b))]
            mejor = None
            # (6-dic, VISTO en el de 1 min con la cancion de la boda civil CC: 9,2 s de maquillaje con 7 s buenos de la
            # 006, que salia y luego REPETIA su segundo 6) si no cabe en lo bueno, con medio margen al inicio y al final
            # de la toma: mejor eso que ver dos veces lo mismo
            for margen in (MARGEN, MARGEN / 2.0):
                for u0, u1 in self.utiles(v, momentos, margen=margen):
                    # un tramo bueno seguido donde estaban: lo que se ve [ini + m0, ini + m1] dentro de el (si luego se
                    # le ve hablar, _misma_toma_en_sincro le da otro ini, dentro de la toma). w: donde empieza lo que se
                    # ve. (6-dic, VISTO en la boda civil CC: 7,5 s buenos desde el 0,5 para 7,4 s que se ven: centrado,
                    # el ini quedaba antes del primer cuadro y no se fundia) si ini < 0, va desde w (ini_exacto)
                    w0, w1 = u0, u1 - l * k
                    if w1 < w0 - 1e-6 or u1 <= s0 or u0 >= s1:
                        continue
                    for x in [a0, b0, s0, s1 - l] + [q1 - m0 for _, q1 in otras] + [q0 - l * k - m0 for q0, _ in otras]:
                        w = min(max(x + m0, w0), w1)
                        libre = not any(w < q1 - 0.05 and w + l * k > q0 + 0.05 for q0, q1 in otras)
                        clave = (libre, round(self.puntaje(v, w, l * k), 3), -abs(w - m0 - a0))
                        if mejor is None or clave > mejor[0]:
                            mejor = (clave, w)
                if mejor is not None:
                    break
            if mejor is None:
                if self._absorber_seguida(piezas, i, momentos):
                    fundidos += 1
                    i = max(1, i - 1)
                    continue
                # (6-dic, VISTO en el de 1 min con la cancion de la boda civil CC: 9,2 s de maquillaje y 7 s buenos de
                # la 006, que salia y luego REPETIA 1,5 s) ni con medio margen cabe ni lo cubre el de al lado: UN plano
                # seguido un poco mas lento (hasta FUNDIR_VEL_MIN; Speed Warp si es de 24-30 c/s) en vez de repetir.
                # Va desde el inicio del tramo bueno (ini_exacto: colocar no lo centra)
                lento = None
                for u0, u1 in self.utiles(v, momentos, margen=MARGEN / 2.0):
                    k2 = (u1 - u0) / l
                    if u1 > s0 and u0 < s1 and FUNDIR_VEL_MIN <= k2 < k and (lento is None or k2 > lento[0]):
                        # (18-dic) quien habla, nunca más lento (mejora 1667: boca de goma)
                        if _mejora(1667) and self._habla_media(v, u0, u1 - u0) > HABLA_LENTO_MAX:
                            continue
                        lento = (k2, u0, u1)
                if lento is None:
                    i += 1
                    continue
                k2, x, x_fin = lento
                nueva = dict(a, ini=x, dur_f=d, vel=round(k2, 3), ini_exacto=True, orden=_hora(v, x),
                             momento=self.momento_en(v, (x + x_fin) / 2.0), hash=self.huella(v, (x + x_fin) / 2.0))
            else:
                w = mejor[1]
                x = w - m0
                exacto = x < 0.0
                if exacto:
                    x = w
                medio = w + l * k / 2.0
                nueva = dict(a, ini=x, dur_f=d, orden=_hora(v, x), momento=self.momento_en(v, medio),
                             hash=self.huella(v, medio))
                if exacto:
                    nueva["ini_exacto"] = True
                x_fin = x + l
            if b.get("dron_clave"):
                nueva["dron_clave"] = True
            propias = self.usados.setdefault(v["ruta"], [])
            for p in (a, b):                     # lo usado de la toma: los dos tramos pasan a ser uno
                w0, w1 = p["ini"], p["ini"] + p["dur_f"] / fps
                j = next((j for j, w in enumerate(propias) if abs(w[0] - w0) < 1e-6 and abs(w[1] - w1) < 1e-6), None)
                if j is not None:
                    propias.pop(j)
            propias.append((x, x_fin))
            self.usos[v["ruta"]] = max(1, self.usos.get(v["ruta"], 1) - 1)        # es UN plano
            j = next((j for j in range(len(self.escenas) - 1, -1, -1)
                      if self.escenas[j][0] is v and b["hash"] is not None and self.escenas[j][1] == b["hash"]), None)
            if j is not None:
                self.escenas.pop(j)
            piezas[i - 1:i + 1] = [nueva]        # sin avanzar: puede seguir otro de la misma toma
            fundidos += 1
        return fundidos

    def orden_del_dia(self, piezas, momentos=None, fundir=True):
        """(8-dic, la persona sobre Horizontal 3 y 4 —los videos de 15 y 30 min—: «sin cortes repetidos de la misma
        toma o incoherencias») VISTO en el plan de la boda del 27-nov: al cambiar planos por variedad el nuevo se
        quedaba en el sitio del viejo (la novia posando con el ramo de las 18:08 y la firma de las 18:43 antes de la
        entrada de las 18:22) y la misma toma volvia dos planos despues (la 011, la 013 y la 017 del maquillaje). En
        15/30 el capitulo queda OTRA VEZ en el orden del dia (lo que abre desde el aire sigue primero) y los planos de
        la misma toma que quedan juntos pasan a ser UNO seguido (hasta ALARGAR_LARGO_S); lo que no se puede juntar se
        aparta con dos planos de otras tomas. Devuelve (planos que cambiaron de sitio, planos juntados)."""
        if len(piezas) < 3:
            return 0, 0
        cabeza = [piezas[0]] if piezas[0].get("dron_clave") or piezas[0].get("tipo") == "dron" else []
        resto = piezas[len(cabeza):]
        antes = [id(p) for p in resto]
        resto.sort(key=lambda p: p["orden"])
        movidos = sum(1 for a, p in zip(antes, resto) if a != id(p))
        nuevas = cabeza + resto
        juntados = 0
        if fundir:
            juntados = self._fundir_seguidas(nuevas, momentos, fundible=PIEZA_JUNTABLE, tope_s=ALARGAR_LARGO_S)
        self.separar(nuevas, dos=True)
        if fundir:
            juntados += self._fundir_seguidas(nuevas, momentos, fundible=PIEZA_JUNTABLE, tope_s=ALARGAR_LARGO_S)
            self.separar(nuevas, atras=True)
        self.alternar_cerrados(nuevas)
        piezas[:] = nuevas
        return movidos, juntados

    def _absorber_seguida(self, piezas, i, momentos=None):
        """(6-dic, VISTO en el de 15 min de la boda 14-nov: la 048 4 s y enseguida 21,5 s en vivo de la misma toma; en
        el de la boda civil CC, cuatro asi) piezas[i - 1] y piezas[i] son de la misma toma y no se funden (una va en su
        instante —en vivo, con voz...— o seguidas no caben en lo bueno): la que se puede tocar sale y el plano de al
        lado, de OTRA toma, dura lo suyo si su toma tiene ese tramo bueno libre. El largo de la zona no cambia. True si
        lo hizo."""
        fps = float(self.fps)
        for j, k in ((i - 1, i - 2), (i, i + 1)):          # sale piezas[j]; piezas[k] dura lo de los dos
            if not 0 <= k < len(piezas):
                continue
            x, c = piezas[j], piezas[k]
            if x.get("tipo") == "foto" or c.get("tipo") == "foto" or c.get("item") is x.get("item") \
                    or (set(x) | set(c)) - PIEZA_FUNDIBLE:
                continue
            w = c["item"]
            c0, c1 = c["ini"], c["ini"] + c["dur_f"] / fps
            l = (c["dur_f"] + x["dur_f"]) / fps
            if l > (ALARGAR_MUDA_S if toma_muda(w) else ALARGAR_LARGO_S) and l > c["dur_f"] / fps + 2.0:
                continue                         # (8-dic noche) el vecino no se estira mas alla del plano mas largo
            propias = self.usados.setdefault(w["ruta"], [])
            otros = [u for u in propias if not (abs(u[0] - c0) < 1e-6 and abs(u[1] - c1) < 1e-6)]
            if not any(u0 <= c0 + 1e-6 and c0 + l <= u1 + 1e-6 for u0, u1 in restar(self.utiles(w, momentos), otros)):
                continue
            propias[:] = otros + [(c0, c0 + l)]
            r = x["item"]["ruta"]
            x0, x1 = x["ini"], x["ini"] + x["dur_f"] / fps
            del_x = self.usados.get(r) or []
            q = next((q for q, u in enumerate(del_x) if abs(u[0] - x0) < 1e-6 and abs(u[1] - x1) < 1e-6), None)
            if q is not None:
                del_x.pop(q)
            self.usos[r] = max(0, self.usos.get(r, 1) - 1)
            q = next((q for q in range(len(self.escenas) - 1, -1, -1)
                      if self.escenas[q][0] is x["item"] and x.get("hash") is not None and self.escenas[q][1] == x["hash"]),
                     None)
            if q is not None:
                self.escenas.pop(q)
            piezas[k] = dict(c, dur_f=c["dur_f"] + x["dur_f"])
            del piezas[j]
            return True
        return False

    def _colocar(self, v, intervalos, largos):
        """Elige las mejores ventanas del video (calidad alta, repartidas) para cada largo pedido."""
        fps = self.fps
        libres = list(intervalos)
        res, falta, elegidos, vistas = [], [], [], []
        for lf in sorted(largos, reverse=True):
            l = lf / float(fps)
            mejor = None
            ya_vistas = self.escenas_de(v)                   # (1.8.7) la misma escena, como mucho 2 veces
            iguales_v = self._cuentas_iguales(v)             # (7-dic) contando lo que se ve igual desde otra toma
            objeto_v = self._cuentas_iguales(v, IGUAL_OBJETO_CLIP, otras=False)    # (7-dic) y un objeto, su tope
            for a, b in libres:
                x = a
                while x + l <= b + 1e-6:
                    if (ya_vistas or iguales_v is not None) and self.escena_llena(
                            self.huella(v, x + l / 2.0), ya_vistas, self._cuenta_en(iguales_v, x + l / 2.0)) or \
                            self._objeto_lleno(v, x, lf, objeto_v):
                        x += 0.25
                        continue
                    sc = self.puntaje(v, x, l) - self.parecido_otra(v, x + l / 2.0) - self.ya_en_otra(v, x, l) + \
                        self.bono_clave(v, x, l)
                    if elegidos:
                        dist = min(abs(x - e) for e in elegidos)
                        sc -= 0.25 * max(0.0, 1.0 - dist / max(4.0 * l, 8.0))
                        h = self.huella(v, x + l / 2.0)          # otro plano del mismo video: que se vea distinto
                        if h is not None and any((h ^ o).bit_count() <= PARECIDAS for o in vistas):
                            sc -= 0.2
                    if mejor is None or sc > mejor[0]:
                        mejor = (sc, x)
                    x += 0.25
            if mejor is None or self.puntaje(v, mejor[1], l) < umbral_plano(v):   # nada o solo tramos flojos
                falta.append(lf)
                continue
            s = mejor[1]
            res.append(self._pieza(v, s, lf))
            elegidos.append(s)
            if res[-1].get("hash") is not None:
                vistas.append(res[-1]["hash"])
            libres = [x for x in restar(libres, [(s - SEPARACION, s + l + SEPARACION)]) if x[1] - x[0] >= l * 0.5]
        return res, falta

    def _otra_parte(self, vids, lf, momentos=None, deco_max=None, antes_de_fotos=False):
        """(1.9.34) En 15/30, en vez de otra foto: la mejor parte que AUN NO salio de una toma de ese momento, aunque
        la toma ya haya dado sus planos (es otra parte: no se ve dos veces lo mismo). None si no queda. (7-dic) Con
        deco_max: un plano sin gente (decoración) solo de una toma que aún no da deco_max planos."""
        l = lf / float(self.fps)
        mejor = None
        otras = self.__dict__.setdefault("_otras_partes", {})
        for v in vids:
            if v["tipo"] == "dron":
                continue
            # (2-dic, VISTO en el de 30 min de la boda 14-nov: con el criterio flojo de los momentos en vivo entraron 10
            # partes seguidas de la misma toma caminando al piso) con el criterio ESTRICTO de cualquier plano (vista:
            # desenfocado, movido, al piso...), con puntaje de plano bueno y como mucho OTRA_PARTE_MAX por toma
            tope_o, ya_v = OTRA_PARTE_MAX, self.usados.get(v["ruta"], [])
            if antes_de_fotos:
                # (mejora 2388) una toma LARGA da una parte más por cada OTRA_PARTE_CADA_S de video (hasta
                # OTRA_PARTE_TOPE), y la parte nueva queda a OTRA_PARTE_LEJOS_S o más de lo ya visto de ella: se ve
                # otro rato del mismo momento, no lo mismo otra vez
                tope_o = min(OTRA_PARTE_TOPE, OTRA_PARTE_MAX + int(float(v.get("dur") or 0.0) // OTRA_PARTE_CADA_S))
                ya_v = [(q0 - OTRA_PARTE_LEJOS_S, q1 + OTRA_PARTE_LEJOS_S) for q0, q1 in ya_v]
            if otras.get(v["ruta"], 0) >= tope_o:
                continue
            deco_llena = deco_max is not None and self.usos.get(v["ruta"], 0) >= deco_max
            for a, b in restar(self.utiles(v, momentos, True), ya_v):
                x = a
                while x + l <= b + 1e-6:
                    sc = self.puntaje(v, x, l)
                    if sc >= umbral_plano(v) and (mejor is None or sc > mejor[0]) and not (
                            deco_llena and self._sin_gente({"tipo": v["tipo"], "item": v, "ini": x, "dur_f": lf})):
                        mejor = (sc, v, x)
                    x += max(1.0, l / 2.0)
        if mejor is None:
            return None
        otras[mejor[1]["ruta"]] = otras.get(mejor[1]["ruta"], 0) + 1
        return self._pieza(mejor[1], mejor[2], lf)

    def _reusar(self, vids, lf, rng, momentos=None, tope=True, solo=False):
        """Lo que falta cuando ya no quedan tomas buenas libres. (1.8.7) Con tope: otra parte (sin usar) de una toma
        que aun no sale MAX_USOS_TOMA veces y que no sea una escena ya vista 2 veces; None si no hay (entonces van
        fotos). Sin tope (ultimo recurso, ni fotos quedan): como antes, la mejor parte posible aunque se repita."""
        l = lf / float(self.fps)
        nuevo = []
        if tope:
            ok = [v for v in vids if self.puede_usar(v)]
            sin_dron = [v for v in ok if v["tipo"] != "dron"]
            cand = [(v, u) for v in sin_dron for u in self.libres(v, momentos) if u[1] - u[0] >= l] or \
                   [(v, u) for v in ok for u in self.libres(v, momentos) if u[1] - u[0] >= l]
        else:
            sin_dron = [v for v in vids if v["tipo"] != "dron"]   # el dron ya tiene su tope: no se repite de relleno
            cand = [(v, u) for v in sin_dron for u in self.utiles(v, momentos) if u[1] - u[0] >= l] or \
                   [(v, u) for v in vids for u in self.utiles(v, momentos) if u[1] - u[0] >= l]
            if not cand and solo:                # (1.9.34) solo de ESE momento (la iglesia no se llena con la fiesta)
                cand = [(v, u) for v in sin_dron for u in self.utiles(v, momentos, False) if u[1] - u[0] >= l]
            elif not cand:
                cand = [(v, u) for v in self.vids for u in self.utiles(v) if u[1] - u[0] >= l] or \
                    [(v, u) for v in self.vids for u in self.utiles(v, None, False) if u[1] - u[0] >= l]
            # (6-dic, VISTO en el de 1 min de la boda civil CC: el dron 10,2-11,8 / 10,4-12,0 / 10,4-12,0, lo mismo tres
            # veces) primero lo que AUN NO salio de esas tomas; repetir el mismo trozo, solo si no queda otro
            nuevo = [(v, w) for v, u in cand for w in restar([u], self.usados.get(v["ruta"], [])) if w[1] - w[0] >= l]
            cand = nuevo or cand
        if not cand:
            return None
        pruebas, vistas, intentos = [], {}, []
        if not tope and not nuevo:
            # (6-dic, VISTO en el de 3 min del XV 21-nov: la 008 9,5 / 9,6 / 9,8 s, el mismo trozo tres veces, con 3,4 s
            # sin usar de la 001) sin parte nueva del largo del plano, tambien al borde de lo que queda libre de cada
            # toma: lo que menos se repite
            for v, (a, b) in cand:
                for w0, w1 in restar([(a, b)], self.usados.get(v["ruta"], [])):
                    intentos += [(v, min(max(w0, a), b - l)), (v, min(max(w1 - l, a), b - l))]
        for _ in range(48 if tope else 60):
            v, (a, b) = rng.choice(cand)
            intentos.append((v, rng.uniform(a, b - l)))
        for v, x in intentos:
            p = self.puntaje(v, x, l)
            if tope:
                if v["ruta"] not in vistas:
                    vistas[v["ruta"]] = (self.escenas_de(v), self._cuentas_iguales(v),
                                         self._cuentas_iguales(v, IGUAL_OBJETO_CLIP, otras=False))
                if self.escena_llena(self.huella(v, x + l / 2.0), vistas[v["ruta"]][0],
                                     self._cuenta_en(vistas[v["ruta"]][1], x + l / 2.0)) or \
                        self._objeto_lleno(v, x, int(round(l * self.fps)), vistas[v["ruta"]][2]):
                    continue
            else:
                # (1.9.1, XV 2026-11-15: el 019, la entrada, 59 veces en el de 30 min) el ultimo recurso tampoco repite
                # LO MISMO: antes no se anotaba lo reusado y la mejor parte de la mejor toma salia una y otra vez. Pesa
                # menos lo que ya salio (esa parte, y esa toma cuantas mas veces salio)
                # (6-dic) segun CUANTO se repite: tocar 0,2 s de lo ya visto no es ver lo mismo
                encima = min(1.0, sum(max(0.0, min(x + l, y1) - max(x, y0))
                                      for y0, y1 in self.usados.get(v["ruta"], [])) / max(l, 1e-6))
                # (7-dic, VISTO en el de 1 min de la boda 14-nov con la cancion de la persona: las mesas de la 048 cuatro
                # veces en la fiesta loca) lo que no tiene a nadie (mesas, letreros) pesa mas cada vez que se repite: se
                # repite antes el baile que la decoracion
                usos_v = self.usos.get(v["ruta"], 0)
                if usos_v and self._sin_gente({"tipo": v["tipo"], "item": v, "ini": x, "dur_f": lf}):
                    usos_v *= 3
                p *= (1.0 - 0.75 * encima) / (1.0 + 0.5 * usos_v)
            pruebas.append((p, v, x))
        if not pruebas:
            return None
        _, v, x = max(pruebas, key=lambda t: t[0])
        return self._pieza(v, x, lf)                     # (1.9.1) tambien el ultimo recurso queda anotado

    def multicamara(self, piezas, maximo=MULTICAM_MAX):
        """(1.5.7) Angulos alternos en los momentos clave: si un plano emotivo (el beso, los votos, el pastel...) tiene
        otra camara que grabo LO MISMO (simultaneas confirmadas por el sonido), el plano se parte en dos: la primera
        mitad desde su camara y la segunda desde la otra, en el mismo instante real (como un multicamara). El largo del
        plano no cambia. Como mucho `maximo` por zona. Devuelve cuantos partio."""
        por_ruta = {v["ruta"]: v for v in self.vids}
        out, n = [], 0
        for p in piezas:
            v = p["item"]
            l = p["dur_f"] / float(self.fps)
            otras = [s for s in v.get("simultaneas") or [] if s.get("audio") and s["ruta"] in por_ruta]
            if (n >= maximo or p["tipo"] == "foto" or not otras or l < MULTICAM_MIN_S or p.get("toma_final")
                    or self.media(self.emocion(v), p["ini"], l) < MULTICAM_EMOCION):
                out.append(p)
                continue
            mitad_f = p["dur_f"] // 2
            t_corte = p["ini"] + mitad_f / float(self.fps)               # segundo del plano donde cambia de camara
            hecho = False
            for s in otras:
                b = por_ruta[s["ruta"]]
                if not self.puede_usar(b):                                # (1.8.7) como mucho 2 veces cada toma
                    continue
                ini_b = t_corte - s["desde"]                              # el mismo instante en la otra camara
                fin_b = ini_b + (p["dur_f"] - mitad_f) / float(self.fps)
                if not any(a <= ini_b and fin_b <= c for a, c in self.utiles(b)):
                    continue
                primera = dict(p, dur_f=mitad_f)
                segunda = self._pieza(b, ini_b, p["dur_f"] - mitad_f)
                segunda["multicam"] = True
                out += [primera, segunda]
                n += 1
                hecho = True
                break
            if not hecho:
                out.append(p)
        piezas[:] = out
        return n

    def _pieza(self, v, ini, dur_f, marcar=True):
        medio = ini + dur_f / (2.0 * self.fps)
        h = self.huella(v, medio)
        if marcar:
            self.usados.setdefault(v["ruta"], []).append((ini, ini + dur_f / float(self.fps)))
            self.usos[v["ruta"]] = self.usos.get(v["ruta"], 0) + 1
            if h is not None:
                self.escenas.append((v, h))
            hc = self.clip_en(v, medio)
            if hc is not None:
                self.puestos_clip.append((v["ruta"], hc))
            if getattr(self, "claves_zona", None) is not None and _mejora(404):
                fin = ini + dur_f / float(self.fps)
                self.claves_zona.update(k for t, k in self._claves_seguras(v) if ini <= t <= fin)
        return {"tipo": v["tipo"], "item": v, "ini": ini, "dur_f": dur_f, "orden": _hora(v, ini),
                "momento": self.momento_en(v, medio), "hash": h}

    def puede_usar(self, v):
        """(1.8.7) La toma aun no salio MAX_USOS_TOMA veces en esta version (tope_toma: otro tope, el del resumen)."""
        return self.usos.get(v["ruta"], 0) < (getattr(self, "tope_toma", None) or MAX_USOS_TOMA)

    def escenas_de(self, v):
        """(1.8.7) Huellas de lo ya puesto que es la MISMA escena que la toma v (la misma toma o el mismo encuadre: la
        camara fija). Se calcula una vez por toma y se compara con cada ventana (escena_llena)."""
        return [h for item, h in self.escenas if item is v or self.mismo_encuadre(item, v)]

    @staticmethod
    def escena_llena(h, vistas, otras=0):
        """(1.8.7) La imagen h ya salio MAX_USOS_ESCENA veces entre las huellas `vistas` (escenas_de); (7-dic) `otras`:
        las veces que ya salio IGUAL desde otra toma (_cuentas_iguales)."""
        n = sum(1 for o in vistas if (h ^ o).bit_count() <= PARECIDAS) if h is not None and vistas else 0
        return n + otras >= MAX_USOS_ESCENA

    def dron_clave(self, momentos, lf):
        """(1.8.7, la persona: «usa las tomas aéreas en momentos claves») La mejor toma de dron de ESOS momentos que aun
        se puede usar, para abrir un capitulo o despedir el video. Devuelve la pieza (ya contada) o None."""
        l = lf / float(self.fps)
        drones = [d for d in self.vids if d["tipo"] == "dron" and self.puede_usar(d)
                  and (not momentos or d.get("momento") in momentos
                       or any(m in momentos for _, _, m in d.get("tramos") or []))]
        for d in sorted(drones, key=lambda d: -self.puntaje(d, 0, d["dur"])):
            ls = [x for x in self.libres(d, momentos) if x[1] - x[0] >= l]
            if ls:
                puesto, _ = self._colocar(d, ls, [lf])
                if puesto:
                    puesto[0]["dron_clave"] = True
                    return puesto[0]
        return None


def al_ritmo(piezas, z0, z1, golpes, fps, lo, compases=()):
    """Mueve cada corte al golpe de musica mas cercano (sin acortar demasiado ningun plano). (1.9.28) compases: los
    inicios de compas (el «uno», Beat This!): si hay uno casi tan cerca como el golpe, se corta ahi (COMPAS_VENTAJA)."""
    uno = set(compases or ())
    if not golpes or len(piezas) < 2:
        return 0
    bordes, pos = [], z0
    for p in piezas[:-1]:
        pos += p["dur_f"]
        bordes.append(pos)
    minimo_z = max(6, int(lo * fps * 0.55))
    nuevos, prev, movidos = [], z0, 0
    for i, b in enumerate(bordes):
        # (8-dic, «con el ritmo de la música») el mínimo era el de la zona (0,55 × su corte más corto: 2,2 s en 15 min y
        # 2,75 en 30) y un plano del pachangón planeado en 2 s no podía acabar en su golpe: el corte se iba a
        # «anterior + mínimo», fuera de ritmo, y corría los siguientes. El mínimo es el del plano (0,55 × lo planeado)
        minimo = max(6, min(minimo_z, int(piezas[i]["dur_f"] * 0.55)))
        j = bisect.bisect_left(golpes, b)
        # (2-dic, la persona: «mejora el armado y más al ritmo de la música»; MEDIDO en el de 30 min de la boda 14-nov:
        # 178 de 220 cortes al golpe, los demás a más de 0,5 s y se quedaban fuera) hasta UN golpe de distancia (el
        # espacio entre golpes de ahí, como mucho RITMO_TOL_MAX_S): todo corte cae en un golpe si el plano lo aguanta
        vecinos = golpes[max(0, j - 1):j + 1]
        paso_g = (vecinos[1] - vecinos[0]) if len(vecinos) == 2 else int(0.5 * fps)
        tol = min(max(int(0.5 * fps), paso_g), int(RITMO_TOL_MAX_S * fps), piezas[i]["dur_f"] // 2,
                  piezas[i + 1]["dur_f"] // 2)
        mejor = None
        for g in golpes[max(0, j - 2): j + 2]:
            if abs(g - b) <= tol and g - prev >= minimo and z1 - g >= minimo:
                if mejor is None or _lejos_golpe(g, b, uno) < _lejos_golpe(mejor, b, uno):
                    mejor = g
        nb = max(mejor if mejor is not None else b, prev + minimo)
        movidos += mejor is not None
        nuevos.append(nb)
        prev = nb
    for i, p in enumerate(piezas[1:]):                  # (1.5.7) multicamara: el otro angulo sigue en el mismo instante
        if p.get("multicam"):
            p["ini"] += (nuevos[i] - bordes[i]) / float(fps)
    pos = z0
    for p, nb in zip(piezas, nuevos + [z1]):
        d = max(1, nb - pos)
        if p["tipo"] != "foto":
            limite = p["item"]["dur"] - 0.15
            if p["ini"] + d / float(fps) > limite:
                p["ini"] = max(0.15, limite - d / float(fps))
        p["dur_f"] = d
        pos += d
    return movidos


COMPAS_VENTAJA = 0.45     # (1.9.28) un corte en el «uno» del compas cuenta como si estuviera a esta parte de su distancia
#                           (2-dic, «más al ritmo»: 0,6 -> 0,45, el «uno» manda más)
RITMO_TOL_MAX_S = 0.8      # (2-dic) un corte se mueve como mucho esto para caer en un golpe


def _lejos_golpe(g, b, uno):
    return abs(g - b) * (COMPAS_VENTAJA if g in uno else 1.0)


def _lim(x, a, b):
    return max(a, min(b, x))


def _sin_querer(nit, luz, pan, tem):
    """{indice de medio segundo} que la camara hizo sin querer a media toma (ver SACUDIDA_X): un tiron contra el
    temblor de la propia toma, la luz que se acomoda (exposicion) o el enfoque que busca."""
    n = min(len(nit), len(luz), len(pan), len(tem))
    if n < 8:
        return set()
    t_med = _mediana(tem[:n])
    mov = [math.hypot(pan[k][0], pan[k][1]) for k in range(n)]
    out = set()
    con_tiron = _mejora(2311)
    if con_tiron:                                    # (mejora 2311) el barrido corto entre dos tramos quietos
        i = 0
        while i < n:
            if mov[i] <= TIRON_MUEVE:
                i += 1
                continue
            j = i
            while j + 1 < n and mov[j + 1] > TIRON_MUEVE:
                j += 1
            antes, despues = mov[max(0, i - 4):i], mov[j + 1:j + 5]
            if j - i + 1 <= TIRON_LARGO and max(mov[i:j + 1]) > TIRON_PAN and len(antes) >= 2 and len(despues) >= 2 \
                    and _mediana(antes) < TIRON_QUIETO and _mediana(despues) < TIRON_QUIETO:
                out.update(range(i - 1, j + 2))
            i = j + 1
    for i in range(n):
        if tem[i] > max(SACUDIDA_X * t_med, SACUDIDA_MIN):
            out.update((i - 1, i, i + 1))
        if 3 <= i <= n - 4:
            a, b = luz[i - 3], luz[i]
            if abs(b - a) >= LUZ_ACOMODA and all((luz[k + 1] - luz[k]) * (b - a) >= 0 for k in range(i - 3, i)) \
                    and all(mov[k] <= ARRANQUE_PAN for k in range(i - 3, i + 1)) \
                    and max(luz[i:i + 4]) - min(luz[i:i + 4]) <= LUZ_QUIETA:
                out.update(range(i - 3, i + 1))
        if 2 <= i <= n - 3:
            w = nit[i - 2:i + 3]
            mx = max(w)
            caidas = [k for k in range(1, 4) if w[k] < FOCO_BUSCA * mx and w[k] <= w[k - 1] and w[k] <= w[k + 1]]
            if len(caidas) >= 2 and all(mov[k] <= ARRANQUE_PAN and tem[k] <= max(2 * t_med, 1.0)
                                        for k in range(i - 2, i + 3)):
                out.update(range(i - 2, i + 3))
    return {i for i in out if 0 <= i < n}


def _mediana(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0.0


def plano_blando(plan, p, fps):
    """(1-dic, la persona: «que se enfoque bien, que no haya tomas borrosas») ¿El tramo que usa este plano esta UN POCO
    blando? Su enfoque (vista «nit», cada medio segundo) contra el tipico de la mejor camara o de la suya (el mismo
    foco_ev de Planificador.vista): por debajo de FOCO_ABS_BIEN lleva la nitidez fuerte (ruido.NITIDEZ_ARCHIVO_FUERTE);
    lo que baja de FOCO_ABS_MIN ya quedo fuera al elegir. Dron y fotos: no (la media)."""
    try:
        v = p["item"]
        if p.get("tipo", v.get("tipo")) != "video" or v.get("tipo") != "video":
            return False
        nit = (v.get("vista") or {}).get("nit") or []
        ref = (plan._ref_camara.get(plan._camara(v)) or plan._ref_evento) if plan is not None else 0.0
        if not nit or not ref:
            return False
        a = int(float(p.get("ini") or 0.0) / PASO_CALIDAD)
        b = a + max(1, int(round(p["dur_f"] / float(fps) * float(p.get("vel") or 1.0) / PASO_CALIDAD)))
        if p.get("trozo_tramo"):                 # (2015) los trozos de un plano partido, la misma nitidez
            a = int(float(p["trozo_tramo"][0]) / PASO_CALIDAD)
            b = a + max(1, int(round(float(p["trozo_tramo"][1]) / PASO_CALIDAD)))
        tramo = [x for x in nit[a:b] if x > 0] or [x for x in nit if x > 0]
        return bool(tramo) and _mediana(tramo) / ref < FOCO_ABS_BIEN
    except Exception:
        return False


FOTO_OTRO_MOMENTO = (0.12, 0.65)   # (2-dic) CLIP: el momento del capítulo por debajo de esto y otro por encima


def _foto_de_otro_momento(f, momentos):
    """(2-dic, la persona: «las fotos no coinciden con el momento»; VISTO en la boda 14-nov: el reloj de la Canon estaba
    un día atrás y las fotos se ordenaron por la hora alineada) la IA de las tomas (CLIP, ia_tomas «mom») ve CLARO que la
    foto es de otro momento: el del capítulo casi nada y otro casi todo. Entre ceremonia y fiesta CLIP duda (0,5/0,5):
    ahí no se toca."""
    mom = (f.get("ia_tomas") or {}).get("mom") or {}
    if not isinstance(mom, dict) or not mom:
        return False
    # (MEDIDO en la boda 14-nov, en un jardín: CLIP daba «fiesta» a 339 fotos de la ceremonia; quitarlas dejó la
    # ceremonia repitiendo tomas) solo la PREPARACIÓN contra lo demás, que CLIP sí separa
    try:
        if "MAQUILLAJE" in momentos:
            aqui = float(mom.get("MAQUILLAJE", 0.0))
            otro = max(float(v) for k, v in mom.items() if k != "MAQUILLAJE")
        else:
            aqui = max(float(mom.get(m, 0.0)) for m in momentos)
            otro = float(mom.get("MAQUILLAJE", 0.0))
    except (TypeError, ValueError):
        return False
    return aqui < FOTO_OTRO_MOMENTO[0] and otro > FOTO_OTRO_MOMENTO[1]


def _cuadro_malo(x, dron=False):
    """(16-nov) Un instante de la revision de la IA local ([t, etiquetas, sirve, motivo]) que no sirve: techo, piso,
    de cabeza, algo tapa, gente sin cabeza o sin ninguna cara (la regla de la persona). Al dron no se le piden caras."""
    if len(x) < 3 or x[2] is not False:
        return False
    motivo = x[3] if len(x) > 3 else ""
    if motivo in IA_BLANDOS:                      # el estorbo no tira: solo baja el puntaje (ia_tramos)
        return False
    return not (dron and motivo in ("sin_cara", "sin_cabeza", "piso"))    # desde el aire: hacia abajo


IA_BLANDOS = ("estorbo",)     # (16-nov) algo de gente delante: se prefiere lo limpio, pero no se tira (vision_ia.BLANDOS)
PESO_SONRISA = 1.3            # (17-nov) un tramo donde la vista ve sonreir a la persona vale un 30 % mas
PESO_ESTORBO = 0.12         # cuanto vale un tramo con estorbo frente a uno limpio (16-nov: con 0,35 el de 15 min metia
#                               9 veces en un minuto el hombro borroso con huipil: ahora queda bajo UMBRAL_PLANO y el
#                               armado prefiere repetir una toma buena o rellenar, como pide la regla del montaje)
ESTRICTO = os.environ.get("TRAILER_ESTRICTO", "1") != "0"     # (18-nov) reglas estrictas: nada dudoso aunque falte material
SIN_CABINA_HASTA_S = 180      # (20-dic, mejora 2377) hasta qué duración la cabina de fotos queda fuera del video
ESTORBO_DURO_HASTA_S = int(os.environ.get("TRAILER_ESTORBO_DURO_S", 99999 if ESTRICTO else 180))    # (16-nov) en las versiones de hasta 3 min el estorbo queda fuera del todo (solo lo limpio)


def objetivos_de_luz(items):
    """Luz tipica de cada momento (mediana de los videos), para igualar las tomas entre si."""
    res = {}
    for mom in ZONAS:
        luces = [_mediana([s[0] for s in i["color"]]) for i in items
                 if i["tipo"] != "foto" and i.get("momento") == mom and i.get("color")]
        res[mom] = _lim((_mediana(luces) if luces else 0.42) + LUZ_MAS, *LUZ_OBJETIVO)
    return res


def objetivo_de_saturacion(items):
    """Saturacion tipica de los videos del evento: cada toma se acerca a ESA, no a un numero fijo, para emparejar sin
    cambiarle el color a todo el evento."""
    sats = [_mediana([s[2] for s in i["color"]]) for i in items if i["tipo"] != "foto" and i.get("color")]
    sats = [x for x in sats if x > 0.02]
    return _lim(_mediana(sats), *SAT_OBJETIVO_LIMITES) if sats else SAT_OBJETIVO


def cdl_para(pieza, objetivo, sat_objetivo=None, fps=24.0):
    """CDL (slope / offset / saturacion) que empareja este plano con poco margen (son tomas Rec.709): exposicion hacia
    la luz tipica de su momento, negros limpios, balance de blancos con los grises y saturacion hacia la del evento."""
    v = pieza["item"]
    col = v.get("color") or []
    if not col or pieza["tipo"] == "foto":
        return None
    # (1.8.0, auditoria) el tramo de la toma que SE VE: en camara lenta (vel 0,4) se usa menos toma; antes se medía
    # 2,5 veces mas y un cambio de luz posterior podia entrar en la mediana del color. (1.9.1) Los tres tramos de un
    # speed ramp, con TODO su tramo: el mismo color (si no, se notaria el cambio a la mitad de la toma)
    ini_c, usa_s = pieza.get("rampa_tramo") or pieza.get("trozo_tramo") or (
        pieza["ini"], pieza["dur_f"] / float(fps or 24.0) * float(pieza.get("vel") or 1.0))   # (2015) los trozos, igual
    i0 = max(0, int(ini_c / PASO_CALIDAD))
    i1 = min(len(col), max(i0 + 1, int(math.ceil((ini_c + usa_s) / PASO_CALIDAD))))
    m = col[i0:i1] or col
    luz = _mediana([s[0] for s in m])
    negro = _mediana([s[1] for s in m])
    sat = _mediana([s[2] for s in m])
    grises = [s for s in m if s[6] >= 0.05 and min(s[3:6]) > 0.05]
    quem = _mediana(((v.get("vista") or {}).get("quem") or [])[i0:i1] or [0.0])     # luces reventadas de camara
    fuerza = FUERZA_EXPOSICION + (FUERZA_QUEMADA - FUERZA_EXPOSICION) * _lim(quem / 0.10, 0.0, 1.0)
    meta = luz + fuerza * (objetivo - luz)
    potencia = 1.0
    if meta < luz and 0.05 < luz < 0.98:
        # sobreexpuesta: baja los medios con gamma y deja el blanco donde esta (bajar la pendiente volvia grises las
        # luces quemadas y la toma seguia viendose reventada)
        potencia = _lim(math.log(max(meta, 0.02)) / math.log(luz), 1.0, POTENCIA_MAX)
        s = 1.0
        o = _lim(0.03 - negro, *DESPLAZO_LIMITES) if negro > NEGRO_LECHOSO else 0.0
    elif negro > NEGRO_LECHOSO:
        # (1.9.28, «neblina»; MEDIDO: el dron de la boda 14-nov trae negro 0,141 y luz 0,457; con «negro->0,03 y
        # luz->meta» la pendiente pedia 1,42, el tope la dejaba en 1,10 y el negro casi no bajaba) QUITANEBLINA: el negro
        # baja a 0,03 con el blanco ANCLADO (NEBLINA_ANCLA no se mueve: no quema) y la gamma lleva los medios a su meta
        s = _lim((NEBLINA_ANCLA - 0.03) / max(0.05, NEBLINA_ANCLA - negro), 1.0, NEBLINA_PENDIENTE_MAX)
        o = _lim(NEBLINA_ANCLA * (1.0 - s), *DESPLAZO_LIMITES)
        s = 1.0 - o / NEBLINA_ANCLA                    # si el desplazo topo, la pendiente se ajusta: el blanco no se mueve
        medio = luz * s + o
        if 0.03 < medio < 0.98 and meta > 0.03:
            potencia = _lim(math.log(min(meta, 0.95)) / math.log(medio), POTENCIA_OSCURA, POTENCIA_MAX)
    else:
        s = meta / max(0.02, luz)
        # si ya trae luces al tope no se aclara: se quemaria mas
        tope = 1.0 + (PENDIENTE_LIMITES[1] - 1.0) * max(0.0, 1.0 - quem / 0.01)     # (1.9.28: /0,03 -> /0,01)
        quiere = s
        s = _lim(s, PENDIENTE_LIMITES[0], tope)
        o = _lim(meta - luz * s, *DESPLAZO_LIMITES) if negro > NEGRO_LECHOSO else 0.0
        if s < quiere and 0.03 < luz < LUZ_OSCURA:
            # (1.8.7, MEDIDO: 6 planos OSCURO de noche en el de 15 min, medios 0,11-0,17 con 2-8 % quemado) la
            # pendiente no aclara sin quemar mas las luces: la gamma levanta los medios y el blanco se queda
            potencia = _lim(math.log(max(min(meta, 0.95), 0.02)) / math.log(max(luz * s, 0.02)), POTENCIA_OSCURA, 1.0)
    gan = [1.0, 1.0, 1.0]
    if len(grises) >= max(1, len(m) // 3):            # hay suficientes grises: corrige la dominante
        rgb = [sum(x[k] for x in grises) / len(grises) for k in (3, 4, 5)]
        prom = sum(rgb) / 3.0
        gan = [_lim(1 + FUERZA_BLANCOS * (prom / c - 1), *BLANCOS_LIMITES) for c in rgb]
        l = 0.2126 * gan[0] + 0.7152 * gan[1] + 0.0722 * gan[2]
        gan = [g / l for g in gan]
    # saturacion medida: la toma mas viva que lo tipico del evento (luces LED, flores) baja hacia eso (raiz =
    # correccion suave). NUNCA se sube: el color de camara ya viene terminado y la persona lo ve chillon.
    saturacion = _lim(((sat_objetivo or SAT_OBJETIVO) / sat) ** 0.5, *SAT_LIMITES) if sat > 0.02 else 1.0
    # (26-nov, la persona: «colores más vivos... resultados más bonitos») encima de eso, un poco más de color en TODAS
    # las tomas (VIVEZA): la que venía apagada sube un 10 %, la chillona (que arriba bajó a 0,90) queda como de cámara.
    # Cambia la regla de antes («nunca se sube»): lo pidió ella; el tope evita lo chillón.
    saturacion = min(SAT_TOPE_VIVO, saturacion * VIVEZA)
    pend = [s * g for g in gan]
    return {"NodeIndex": "1", "Slope": "%.4f %.4f %.4f" % tuple(pend), "Offset": "%.4f %.4f %.4f" % (o, o, o),
            "Power": "%.4f %.4f %.4f" % (potencia, potencia, potencia), "Saturation": "%.3f" % saturacion}


AJUSTE_ACTO_S = 5.0     # s: si el cambio de cancion (marcador ACTO) esta asi de cerca, el momento empieza ahi
ACTO_DE_ZONA = {"IGLESIA": ("CEREMONIA", "ROMANTICA"), "FIESTA": ("FIESTA",)}


# (3-dic, la persona: «demasiadas fotos y poco video; si no llegas a 30 minutos déjalo en 25 o 28», «no necesitas usar
# todas las fotos») VISTO en el de 30 min de la boda 14-nov: 42 % de fotos (756 s) y el último minuto, todo fotos.
# (7-dic, la persona: «no forzar tanto la media hora solo con fotos»; MEDIDO: con el tope de 25 min el de 30 de la boda
# 14-nov seguía con 38 % de fotos, 64 % en la fiesta) puede bajar hasta la mitad, sin dejar de ser un video largo.
LARGO_MIN_PARTE = 0.5         # el video largo puede quedar hasta en esto de su largo (30 -> 15 min; antes 0,83)
LARGO_MIN_S = 660             # y nunca de menos (11 min): sigue siendo largo (LARGO_DESDE_SEG) con su margen
LARGO_FOTOS_OK = 0.10         # parte de fotos que un capítulo largo lleva de por sí (FOTOS_PARTE_LARGO)
LARGO_ACORTAR_MIN_S = 30.0    # menos que esto no se acorta
PELICULA_RESUMEN_DESDE_S = 240.0   # (mejora 2001) el adelanto de la película, de los capítulos con al menos esto
PELICULA_ACORTAR_MIN_S = 8.0  # (mejora 2001) la película se queda donde no repite: desde 8 s de video repetido, más corta
# (mejora 2001; MEDIDO en la boda 5-dic: 3 vueltas la dejaban en 17:41 con 6 planos que repetían toma o escena —el
# último recurso de Planificador.zona— y 7 s de «video repetido» contados) la película se acorta hasta que NINGÚN
# plano repite (cualquier plano repetido, aunque sea 1 s), con más vueltas, sin bajar de PELICULA_MIN_S
PELICULA_VUELTAS = 8
PELICULA_VIVO_HOLGURA = 1.25  # (mejora 2512) un capítulo de la película no baja de sus momentos en vivo × esto
# (mejora 2001, «la fiesta más rápida que la ceremonia»; MEDIDO: plano mediano 7,6 s contra 7,0 s) los planos de la
# fiesta de la película, más cortos (los momentos en vivo con voz y el baile completo se quedan como están)
PELICULA_FIESTA_RITMO = 0.7


def pelicula_corte(ver, nombre):
    """(mejora 2001) El corte de un capítulo de la película: la FIESTA, PELICULA_FIESTA_RITMO del de la versión (sin
    bajar de LARGO_DESDE_S el más corto: sigue siendo un capítulo largo, con sus momentos en vivo)."""
    lo, hi = ver["corte"]
    if ver.get("sufijo") != PELICULA or nombre != "FIESTA":
        return ver["corte"]
    return (max(LARGO_DESDE_S, lo * PELICULA_FIESTA_RITMO), max(LARGO_DESDE_S + 1.0, hi * PELICULA_FIESTA_RITMO))


# {sufijo: {"seg": segundos, "zonas": [(nombre, cuadros)], "tope": {capítulo: cuadros}}} de las versiones largas
# acortadas en este armado
ACORTAR = {}


def video_repetido(zonas, fps, con_resumen=False):
    """(8-dic, la persona sobre Horizontal 3 y 4: «sin cortes repetidos de la misma toma») {capítulo: cuadros} de video
    que REPITE en los capítulos de un plan de 15/30: el trozo de una toma que ya salió en otro plano (lo que se pisa) y
    los planos de una toma que ya lleva MAX_USOS_TOMA. No cuentan el resumen (adelanto), los momentos en vivo, el
    final ni el pachangón (tiene su propio tope). VISTO en el plan de 30 min de la boda del 27-nov, sin fotos: el
    maquillaje (6,8 min grabados) llenaba 3:13 enseñando dos veces los mismos segundos de la 007, la 010, la 011 y
    la 017; acortar_largos solo contaba fotos de relleno y no acortaba nada."""
    fps_f = float(fps)
    vistos, usos, out = {}, {}, {}
    for nombre, _z0, _z1, piezas in sorted(zonas, key=lambda z: z[1]):
        if nombre not in ZONAS:
            # (mejora 2001) la película: lo del adelanto cuenta como uso (cada toma 2 veces en TODO el video)
            if con_resumen:
                for p in piezas:
                    r = (p.get("item") or {}).get("ruta")
                    if r and p.get("tipo") != "foto":
                        a = float(p.get("ini") or 0.0)
                        usos[r] = usos.get(r, 0) + 1
                        vistos.setdefault(r, []).append((a, a + p["dur_f"] / fps_f))
            continue
        for p in piezas:
            r = (p.get("item") or {}).get("ruta")
            if not r or p.get("tipo") == "foto":
                continue
            a = float(p.get("ini") or 0.0)
            b = a + p["dur_f"] / fps_f
            if not (set(p) - PIEZA_MOVIBLE - {"ini_exacto", "vel", "estabilizar"}) and not p.get("fiesta_ritmo"):
                pisa = sum(max(0.0, min(b, q1) - max(a, q0)) for q0, q1 in vistos.get(r, []))
                if pisa >= 0.5:
                    out[nombre] = out.get(nombre, 0) + int(min(b - a, pisa) * fps_f)
                elif usos.get(r, 0) >= MAX_USOS_TOMA:
                    out[nombre] = out.get(nombre, 0) + p["dur_f"]
            if not p.get("fiesta_ritmo"):
                usos[r] = usos.get(r, 0) + 1
            vistos.setdefault(r, []).append((a, b))
    return out


def repite_por_capitulo(zonas, plan, info_z, ver):
    """(mejora 2001) {capítulo: cuadros} de los planos del último recurso (Planificador.repetidas: repiten toma o
    escena) que siguen en el plan; los que ya no se encuentran (otro paso los cambió), a lo más corto del corte."""
    ids = {id(p) for p in getattr(plan, "repetidas", None) or []}
    out = {}
    for nombre, _z0, _z1, piezas in zonas:
        if nombre not in ZONAS:
            continue
        hay = [p for p in piezas if id(p) in ids]
        f = sum(p["dur_f"] for p in hay)
        falta = max(0, int((info_z.get(nombre) or {}).get("repetidos") or 0) - len(hay))
        f += falta * int(ver["corte"][0] * plan.fps)
        if f:
            out[nombre] = f
    return out


def acortar_largos(planes, fps, vuelta=0):
    """Mira el plan YA HECHO de cada versión de 15/30: las fotos de los capítulos que pasan de LARGO_FOTOS_OK son
    relleno porque no hubo video. (La cuenta previa del material no sirve: en la boda 14-nov daba 31:25 de video para
    25:47 de capítulos y el plan salió con 43 % de fotos: tomas repetidas, el mismo sujeto y lo malo no se ven antes.)
    Si el relleno pasa de LARGO_ACORTAR_MIN_S, la versión se acorta eso (hasta LARGO_MIN_PARTE de la plantilla) y hay
    que planear otra vez. Devuelve los sufijos de las versiones que cambiaron (ACORTAR; vacío: nada).
    (7-dic, la persona: «no forzar tanto la media hora solo con fotos»; MEDIDO en el de 30 min de la boda 14-nov: el
    corte al final se comía la fiesta y uno parejo achicaba la ceremonia, que tenía video de sobra) CADA capítulo se
    acorta lo de SUS fotos de relleno y en la vuelta siguiente no crece más que eso (`tope`: su video medido)."""
    cambio = set()
    for ver, _tpl, _intro, zonas in planes:
        if ver["seg"] < LARGO_DESDE_SEG:
            continue
        peli = ver["sufijo"] == PELICULA
        # (21-dic, mejora 2387; REGLA de la persona: «respeta las plantillas y sus tiempos: si dice 30 minutos son 30
        # minutos»; VISTO ese día: el de 15 min de la boda 19-dic salió de 13:47) el de 15 y el de 30 duran lo que
        # dicen: ya no se acortan aunque lleven relleno (fotos hasta FOTOS_PARTE_FALTA y, si no alcanza, video que
        # repite). La película sí: su largo es «lo que alcance sin repetir» (mejora 2001)
        if not peli and _mejora(2387):
            continue
        if vuelta >= 3 and not peli:             # (mejora 2001) las vueltas de más, solo para la película
            continue
        base = PELICULA_MAX_S if peli else (ver.get("seg_plantilla") or ver["seg"])
        de_mas, partes, quita = 0, [], {}
        try:                                     # (8-dic) y el video que REPITE (sin fotos, el relleno es ese)
            repite = video_repetido(zonas, fps, con_resumen=peli)
        except Exception:
            repite = {}
        if peli:                                 # (mejora 2001) y los planos del último recurso (repiten toma o
            for n_r, f_r in (ver.get("repite_f") or {}).items():    # escena): lo que de verdad se ve dos veces
                repite[n_r] = max(repite.get(n_r, 0), f_r)
        for nombre, z0, z1, piezas in zonas:
            if nombre not in ZONAS:
                continue
            fotos = sum(p["dur_f"] for p in piezas if p.get("tipo") == "foto" and not p.get("final") and not p.get("heroe"))
            sobra = max(0, fotos - int(LARGO_FOTOS_OK * (z1 - z0))) + repite.get(nombre, 0)
            if peli and _mejora(2512):
                # (21-dic, mejora 2512; VISTO en seco con la boda 19-dic: la IGLESIA de la película bajaba vuelta a
                # vuelta de 447 a 95 s por su video repetido y a los 114 s la ceremonia en vivo de la 023 —45 s con su
                # voz— dejaba su sitio a una toma de apoyo; REGLA de la persona: «las palabras, los votos, bendiciones y
                # sermones: es lo más importante») un capítulo no baja de lo que duran sus momentos en vivo más
                # PELICULA_VIVO_HOLGURA: antes que perderlos, un poco de video que repite
                vivo_f = sum(p["dur_f"] for p in piezas if p.get("en_vivo"))
                sobra = min(sobra, max(0, (z1 - z0) - int(vivo_f * PELICULA_VIVO_HOLGURA)))
            de_mas += sobra
            quita[nombre] = sobra
            partes.append("%s %s de fotos%s en %s" % (
                nombre, _min_seg(fotos / float(fps)),
                " y %s de video repetido" % _min_seg(repite[nombre] / float(fps)) if repite.get(nombre) else "",
                _min_seg((z1 - z0) / float(fps))))
        # (mejora 2001) la película: con UN plano que repite ya se acorta (lo que repite, aunque sea poco)
        if de_mas < (PELICULA_ACORTAR_MIN_S if peli else LARGO_ACORTAR_MIN_S) * fps and not (peli and de_mas > 0):
            continue
        piso = PELICULA_MIN_S if peli else max(int(base * LARGO_MIN_PARTE), min(int(base), LARGO_MIN_S))
        seg = max(piso, int(ver["seg"] - max(de_mas, fps) / float(fps)))   # (mejora 2001) la película, desde 10 min
        if seg >= ver["seg"] - 1:              # (la película ya en PELICULA_MIN_S: lo dice el aviso de planificar)
            continue
        k = min(1.0, (ver["seg"] - seg) * fps / float(max(1, de_mas)))       # con el piso, cada uno solo su parte
        largos = [(n, (z1 - z0) - int(quita.get(n, 0) * k)) for n, z0, z1, _p in sorted(zonas, key=lambda z: z[1])]
        print("%s: %s de relleno (%s): el video dura %s en vez de %s, con más video y menos fotos, sin repetir." % (
            ver["sufijo"], _min_seg(de_mas / float(fps)), ", ".join(partes), _min_seg(seg), _min_seg(base)))
        ACORTAR[ver["sufijo"]] = {"seg": seg, "zonas": largos, "tope": {n: l for n, l in largos if quita.get(n)}}
        cambio.add(ver["sufijo"])
    return cambio


def pelicula_base(ver, tls):
    """(mejora 2001) La línea del molde que se duplica para la película: la más corta de PELICULA_BASES en la que cabe
    (la de 15 min hasta 15:00; si dura más, la de 30), con seg_plantilla = lo que dura esa línea: lo de la plantilla que
    queda después del final se quita y la tarjeta y la música se corren, igual que en un largo acortado. Las plantillas
    TRAILER XV - * nunca se tocan (se duplican). Devuelve (ver, línea) o (ver, None) si no hay ninguna."""
    seg = int(ver["seg"])
    hay = [(n, l) for n, l in PELICULA_BASES if n in tls]
    if not hay:
        return ver, None
    nombre, largo = next(((n, l) for n, l in hay if seg <= l), hay[-1])
    return dict(ver, plantilla=nombre, seg_plantilla=largo, seg=min(seg, largo)), tls[nombre]


def marcas_a_escala(tpl, total_f, base_f):
    """(mejora 2390) Los marcadores de la línea del molde estirados a lo que dura el video (el de 45 min sobre la
    línea de 30): el mismo reparto de la historia. None si la línea no trae marcadores."""
    try:
        marcas = tpl.GetMarkers() or {}
    except Exception:
        return None
    if not marcas or not base_f:
        return None
    k = total_f / float(base_f)
    return {int(round(int(f) * k)): m for f, m in marcas.items()}


def pelicula_marcas(tls, total_f, fps):
    """(mejora 2001) Los marcadores de la de 15 min (dónde empieza cada capítulo) estirados o encogidos a lo que dura
    la película: el mismo reparto de la historia en 10 o en 20 min (luego repartir_zonas lo ajusta al material)."""
    t = tls.get(PELICULA_MARCAS)
    if t is None:
        return None
    largo = dict(PELICULA_BASES).get(PELICULA_MARCAS, 900) * fps
    k = total_f / float(largo)
    return {int(round(int(f) * k)): m for f, m in (t.GetMarkers() or {}).items()}


# (mejora 2001) la canción de cada capítulo de la película (musica_propia: la original del estilo de ese papel); el de
# la FIESTA, la del final (MUSICA_FINAL: fiesta si hay baile, épica si es tierno)
PAPEL_CAPITULO = {"APERTURA": "epica", "MAQUILLAJE": "romantica", "IGLESIA": "romantica", "FIESTA": "fiesta"}
PELICULA_MUSICA_DESDE = "ACTO 2"     # el primer capítulo suena desde ese marcador (antes, la canción de la intro)


def musica_capitulos(zonas_v, ver, tls, fps):
    """(mejora 2001, la persona: «su música») [(inicio_f, fin_f, papel, capítulo)]: un tramo de música por capítulo de
    la película, del inicio de cada capítulo al del siguiente (el primero, desde el marcador ACTO 2 de la plantilla,
    donde acaba la canción de la intro). musica_propia.plan_capitulos pone una canción en cada uno, cruzada con la de
    antes en el cambio (whoosh y luz caen ahí: whooshes, overlays)."""
    desde = None
    t = tls.get(PELICULA_MARCAS)
    if t is not None:
        largo = dict(PELICULA_BASES).get(PELICULA_MARCAS, 900) * fps
        for f, m in sorted((t.GetMarkers() or {}).items()):
            if str(m.get("name") or "").strip().upper().startswith(PELICULA_MUSICA_DESDE):
                desde = int(f) if int(f) < 60 * fps else int(round(int(f) * ver["seg"] * fps / float(largo)))
                break
    out = []
    for nombre, z0, z1 in zonas_v:
        papel = PAPEL_CAPITULO.get(nombre, "romantica")
        if nombre == "FIESTA" and ver.get("fiesta_modo"):
            papel = MUSICA_FINAL.get(ver["fiesta_modo"], papel)
        if not out and desde is not None and z0 < desde < z1 - 20 * fps:
            z0 = desde
        if z1 - z0 >= 10 * fps:
            out.append((int(z0), int(z1), papel, nombre))
        elif out:                                # un capítulo de segundos: sigue la canción del de antes
            out[-1] = (out[-1][0], int(z1), out[-1][2], out[-1][3])
    return out


def zonas_seguidas(largos, intro_f, total_f):
    """(7-dic) [(nombre, cuadros)] -> [(nombre, inicio_f, fin_f)] seguidas desde intro_f; la última llega a total_f."""
    out, a = [], intro_f
    for k, (n, l) in enumerate(largos):
        b = total_f if k == len(largos) - 1 else min(total_f, a + max(0, int(l)))
        if b > a:
            out.append((n, a, b))
        a = b
    return out


def seccion_musica(ver):
    """(3-dic) (cuadro, papel) desde donde la música es la del final (fiesta o épica), o None.
    (mejora 2021) Con el cierre de la boda: (cuadro, papel, cuadro del cierre) -> musica_propia._cierre_suave."""
    if ver.get("fiesta_f") and ver.get("fiesta_modo"):
        base = (int(ver["fiesta_f"]), MUSICA_FINAL.get(ver["fiesta_modo"], "fiesta"))
        return base + (int(ver["cierre_f"]),) if ver.get("cierre_f") else base
    return None


def marca_cierre(marcas, ver, fps):
    """El cuadro del CIERRE (foto final y tarjeta): el marcador de la plantilla, a la misma distancia del final si el
    video se acortó (acortar_largo)."""
    total_f = int(ver["seg"] * fps)
    c = marcas.get("CIERRE")
    if c is None:
        return total_f - 6 * fps
    if ver.get("seg_plantilla"):
        c -= int((ver["seg_plantilla"] - ver["seg"]) * fps)
    return min(c, total_f - 2 * fps)


def zonas_de(marcadores, total_f, intro_f, fps=24):
    """[(nombre, inicio_f, fin_f)]: APERTURA (fin de fotos -> 1er marcador) y las zonas de los marcadores.
    Si el marcador ACTO de la cancion de ese momento esta a menos de AJUSTE_ACTO_S, la zona empieza en el ACTO:
    asi la imagen, la cancion y el texto del acto cambian juntos."""
    marcas, actos = {}, []
    for f, m in sorted(marcadores.items()):
        n = (m.get("name") or "").strip().upper()
        if n in ZONAS and n not in marcas:
            marcas[n] = int(f)
        elif n.startswith("ACTO"):
            actos.append((int(f), n))
    for z, claves in ACTO_DE_ZONA.items():
        if z in marcas:
            cerca = [(abs(f - marcas[z]), f) for f, n in actos if any(c in n for c in claves)
                     and abs(f - marcas[z]) <= AJUSTE_ACTO_S * fps]
            if cerca:
                marcas[z] = min(cerca)[1]
    if len(marcas) < len(ZONAS):
        faltan = [z for z in ZONAS if z not in marcas]
        defecto = {"MAQUILLAJE": 0.12, "IGLESIA": 0.35, "FIESTA": 0.62}
        for z in faltan:
            marcas[z] = int(total_f * defecto.get(z, 0.5))
        aviso("Faltan los marcadores %s en la plantilla; se usan posiciones por defecto." % ", ".join(faltan))
    orden = sorted(marcas.items(), key=lambda x: x[1])
    cortes = [("APERTURA", intro_f)] + [(n, max(intro_f, min(f, total_f))) for n, f in orden]
    zonas = []
    for i, (n, ini) in enumerate(cortes):
        fin = cortes[i + 1][1] if i + 1 < len(cortes) else total_f
        if fin > ini:
            zonas.append((n, ini, fin))
    return zonas


INTRO_1MIN_S = 2.06        # (2-dic, la persona) la intro de fotos del de 1 min con su canción


def escalar_cortes(cortes, total):
    """Los mismos cortes (su forma: el zoom que acelera) estirados a `total` cuadros."""
    base = float(sum(cortes)) or 1.0
    out = [max(1, int(round(c * total / base))) for c in cortes]
    out[0] += total - sum(out)
    return out


FIESTA_LOCA_S = 27.0
FINAL_TOMA_S = 6.0         # (2-dic) el último plano del de 1 min con su canción: una toma entera, sin cortes       # (2-dic, la persona) en el de 1 min con su canción, la fiesta loca desde aquí (al golpe)


def zonas_1min(zonas, total_f, fps):
    """(2-dic, REGLA de la persona sobre su canción de 1 min: «el segundo 27 ya debes armarlo con tomas de baile, disco,
    la fiesta loca, y del 1 al 27 maquillaje, iglesia y vals») Con la canción de la persona (musica_propia.cancion_1min)
    los capítulos del de 1 min siguen SU música: las fotos de la intro hasta donde acaban (FIN INTRO), maquillaje hasta
    la mitad que queda antes del primer cambio de la canción (a compás), iglesia hasta ese cambio, y la FIESTA desde ahí:
    el vals primero y la fiesta loca desde el golpe más cercano a FIESTA_LOCA_S. Devuelve (zonas, cuadro de la fiesta
    loca) o (zonas sin tocar, None)."""
    try:
        ruta = _modulo("musica_propia").cancion_1min()
    except Exception:
        ruta = None
    if not ruta:
        return zonas, None, None
    try:
        import musica_ia
        r = musica_ia.analizar(ruta) or {}
    except Exception:
        r = {}
    golpes, comp = r.get("golpes") or [], r.get("compases") or []
    partes = [p[0] if isinstance(p, (list, tuple)) else p for p in r.get("partes") or []]
    if len(golpes) < 8 or len(comp) < 4:
        return zonas, None, None
    ini = next((z[1] for z in zonas if z[0] == "APERTURA"), None)
    if ini is None:
        ini = min(z[1] for z in zonas)
    ini_s = ini / float(fps)
    cambio = next((p for p in partes if p > ini_s + 8.0), None) or min(comp, key=lambda c: abs(c - 20.0))
    medio = min((c for c in comp if ini_s + 3.0 < c < cambio - 3.0), key=lambda c: abs(c - (ini_s + cambio) / 2.0),
                default=(ini_s + cambio) / 2.0)
    loca = min((g for g in golpes if g > cambio + 3.0), key=lambda g: abs(g - FIESTA_LOCA_S), default=None)
    if loca is None:
        return zonas, None, None
    f = lambda s: int(round(s * fps))
    # (2-dic, la persona: «el final hace cortes y no debe ser así: debe ser la toma del clip completa y al final un
    # fundido a oscuro») el último tramo es UNA toma entera: desde la última parte de la canción (54,2 s en la suya) o,
    # si no la hay, los últimos FINAL_TOMA_S
    fin_s = total_f / float(fps)
    final = max((p for p in partes if loca + 8.0 < p < fin_s - 3.0), default=None)
    if final is None or fin_s - final > 9.0:
        final = min(comp, key=lambda c: abs(c - (fin_s - FINAL_TOMA_S)))
    nuevas = [("MAQUILLAJE", ini, f(medio)), ("IGLESIA", f(medio), f(cambio)), ("FIESTA", f(cambio), total_f)]
    print("1min con tu canción: fotos hasta %.1f s · maquillaje hasta %.1f · iglesia hasta %.1f · vals y fiesta loca "
          "desde %.1f s · una sola toma desde %.1f s hasta el final." % (ini_s, medio, cambio, loca, final))
    return nuevas, f(loca), f(final)


def _es_vals(p):
    it = p.get("item") or {}
    a = float(p.get("ini") or 0.0)
    b = a + p.get("dur_f", 0) / 24.0 + 2.0
    claves = {str(k).lower() for t, k, *_ in ((it.get("ia_tomas") or {}).get("clave") or []) if a - 2.0 <= t <= b}
    etq = {e for x in ((it.get("ia") or {}).get("instantes") or []) if len(x) > 1 and a - 2.0 <= x[0] <= b
           for e in (x[1] or [])}
    return bool(claves & {"vals", "primer baile"} or etq & {"primer_baile", "vals"})


def _es_loca(p):
    it = p.get("item") or {}
    # (8-dic noche, mejora 19: «3:56 de 5:00 se ven bailando» contaba la mesa y las fotos posadas) si la IA grande dijo
    # en su campo cerrado qué hacen en la toma, eso manda: bailan o no (y no si quedó en duda contra las medidas)
    det = (it.get("ia") or {}).get("detalle") or {}
    if det.get("accion"):
        try:
            import mejoras
            if mejoras.activa(19):
                return det["accion"] == "bailan" and not det.get("duda")
        except Exception:
            pass
    if it.get("tipo") == "video" and _es_posado(it):     # (8-dic noche) posar para la foto no es bailar
        return False
    a = float(p.get("ini") or 0.0)
    b = a + p.get("dur_f", 0) / 24.0
    acc = [q for t, q in _acciones(it) if a - 1.0 <= t <= b + 1.0]
    etq = {e for x in ((it.get("ia") or {}).get("instantes") or []) if len(x) > 1 and a - 1.0 <= x[0] <= b + 1.0
           for e in (x[1] or [])}
    return bool(set(acc) & ACCION_BAILE) or bool(etq & {"baile", "risas"})


def _tramo_de(plan, que, dur_f, ya, minimo=None, sin_tope=False, evitar=None, final_limpia=False, cierre=False):
    """(2-dic) Un tramo LIBRE y bueno de una toma de la FIESTA donde se ve `que` («vals»: el primer baile de la IA o de
    CLIP; «loca»: X-CLIP «bailar» o la IA «baile/risas»), de dur_f cuadros, que no esté en `ya` (rutas). Pieza o None.
    evitar: {ruta: [(a, b)]} segundos de esa toma que ya salen en la versión (5-dic: la toma final del de 1 min volvía a
    pasar lo que se acababa de ver): el tramo no los pisa.
    final_limpia (mejora 2314): es la toma que cierra el video: nada de decoración sin gente ni un tramo con algo
    delante, de espaldas o borroso (lo que marcó la IA de la mejora 2313).
    cierre (mejora 2384): es la toma que CIERRA el video: gana el momento más bonito (Planificador.bonito multiplica el
    puntaje: beso, primer baile, risas… y un discurso vale la mitad) y «cualquiera» también prueba junto a cada uno."""
    l = dur_f / float(plan.fps)
    final_limpia = final_limpia and _mejora(2314)
    cierre = cierre and _mejora(2384)
    evitar = evitar or {}
    mejor = None
    for v in plan.vids:
        if v.get("tipo") != "video" or v["ruta"] in ya or (not sin_tope and plan.usos.get(v["ruta"], 0) >= MAX_USOS_TOMA):
            continue
        # solo tomas de la FIESTA (VISTO: la toma final del de 1 min salió del maquillaje)
        if v.get("momento") != "FIESTA" and not any(m == "FIESTA" for _, _, m in v.get("tramos") or []):
            continue
        # (8-dic noche, VISTO con la nota del plan del 1 min de la boda 27-nov: el final de la fiesta «tierno» cambiaba
        # 5 planos por posados en el trono —sonríen y se abrazan para la foto—, 4 seguidos, con el tope de posados del
        # reparto en 3) un posado no es un momento tierno ni de baile
        if que != "vals" and _es_posado(v):
            continue
        if final_limpia and _es_decoracion(v):
            continue
        if que == "vals":
            ts = [t for t, k, *_ in ((v.get("ia_tomas") or {}).get("clave") or []) if str(k).lower() in ("vals", "primer baile")]
            ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 1
                   and set(x[1] or []) & {"primer_baile", "vals"}]
        elif que == "cualquiera":
            ts = [(a + b) / 2.0 for a, b in plan.libres(v, ["FIESTA"])]
            if cierre:                           # (mejora 2384) y junto a lo más bonito que la IA vio en la toma
                ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 2 and x[2] is not False
                       and any(FINAL_BONITO.get(str(e), 0.0) >= 0.8 for e in (x[1] or []))]
        elif que == "tierno":                    # (3-dic) besos, abrazos y risas
            ts = [t for t, k, *_ in ((v.get("ia_tomas") or {}).get("clave") or []) if str(k).lower() in TIERNO_CLAVES]
            ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 1
                   and set(x[1] or []) & TIERNO_ETIQUETAS]
            ts += _tierno_xclip(v)
        else:
            ts = [t for t, q in _acciones(v) if q in ACCION_BAILE]
            ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 1
                   and set(x[1] or []) & {"baile"}]
        if not ts:
            continue
        usados = evitar.get(v["ruta"]) or []
        # (21-dic, mejora 2510; VISTO con storyboard en el 30 min de la boda 19-dic: los 4 planos «MALOS» de la nota
        # eran del cierre tierno —037 y 032 con «sin_cabeza» en su tramo—) gana un tramo sin instantes malos de la IA
        # (como _sin_malos_fiesta); uno con malos solo si la fiesta no tiene otro
        malos = ([float(x[0]) for x in ((v.get("ia") or {}).get("instantes") or [])
                  if len(x) > 2 and plan.malo_ia(v, x, v.get("tipo") == "dron")]
                 if _mejora(2510) and hasattr(plan, "malo_ia") else [])
        for a, b in plan.libres(v, ["FIESTA"]):
            # junto a cada instante pedido; si pisa lo ya usado, justo después de lo usado (o antes)
            xs = [max(a, min(t - l / 2.0, b - l)) for t in ts]
            xs += [ub for _, ub in usados if a <= ub <= b - l] + [ua - l for ua, _ in usados if a <= ua - l <= b - l]
            for x in xs:
                if x < a - 1e-6 or x + l > b + 1e-6:
                    continue
                if any(x < ub - 0.05 and x + l > ua + 0.05 for ua, ub in usados):
                    continue
                if final_limpia and plan.sucio_en(v, x, l):
                    continue
                sc = plan.puntaje(v, x, l)
                if sc < (umbral_plano(v) if minimo is None else minimo):
                    continue
                if cierre:
                    sc *= plan.bonito(v, x, l)
                limpio = not any(x - 0.5 <= t <= x + l + 0.5 for t in malos)
                if mejor is None or (limpio, sc) > (mejor[3], mejor[0]):
                    mejor = (sc, v, x, limpio)
    return plan._pieza(mejor[1], mejor[2], dur_f) if mejor else None


# (3-dic, la persona: «son 3 secciones: una música suavecita, elegante, y a partir del minuto 26 empieza el pachangón…
# mejor la nueva regla es del 20 al 30: 10 minutos de puro pachangón si el evento tiene muchas tomas de baile. Si no hay
# baile (bodas religiosas, más recatadas), un poquito de música más alegre, tranquila, de abrazos, besos»)
FIESTA_BAILE_MUCHO_S = 300.0  # baile visto en la fiesta desde el que el final es fiesta FIESTA_LARGA_S
FIESTA_BAILE_POCO_S = 90.0    # desde aqui, fiesta FIESTA_CORTA_S; menos: el final tierno (besos, abrazos, risas)
FIESTA_LARGA_S = 600.0        # 10 min (del 20 al 30); en el de 15 min, como mucho un tercio
FIESTA_CORTA_S = 300.0        # 5 min (del 25 al 30); en el de 15 min, como mucho un sexto
TIERNO_CLAVES = ("beso", "abrazo")
TIERNO_ETIQUETAS = {"beso", "risas", "lagrimas"}
TIERNO_ACCIONES = ("beso", "abrazo")   # (mejora 2023) lo que X-CLIP ve como tierno («a couple kissing», «two people hugging»)


def _tierno_xclip(v):
    """(mejora 2023, 16-dic) Segundos de la toma donde X-CLIP ve un beso o un abrazo seguro (_acciones: desde
    ACCION_SEGURA). Antes solo contaban las claves de ia_tomas y las etiquetas de la IA: en la boda 5-dic, 0 s de
    ternura en toda la fiesta."""
    if not _mejora(2023):
        return []
    return [t for t, q in _acciones(v) if q in TIERNO_ACCIONES]
MUSICA_FINAL = {"baile": "fiesta", "tierno": "epica"}     # papel de la musica del final (musica_propia)


def baile_visto_s(plan):
    """Segundos de la FIESTA donde se ve bailar (X-CLIP «bailar», la IA «baile» o CLIP), en cubos de 3 s por toma."""
    total = 0
    baile = _vectores_lo_que_se_ve().get("people dancing at a party")
    for v in plan.vids:
        if v.get("tipo") != "video" or (v.get("momento") != "FIESTA" and
                                        not any(m == "FIESTA" for _, _, m in v.get("tramos") or [])):
            continue
        if _sin_baile_ia(v):                     # (mejora 2373) la IA grande no ve baile: X-CLIP solo se equivoca
            continue
        ts = [t for t, q in _acciones(v) if q in ACCION_BAILE]
        ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 1 and "baile" in (x[1] or [])]
        # (3-dic) y lo que CLIP ve como baile en sus huellas (cada 2 s): sin X-CLIP ni la IA grande casi no se veía
        try:
            if plan.clip_en(v, 0.0) is not None and baile is not None:
                tiempos, m = plan._clip.get(plan._clip_ruta.get(v["ruta"]))
                ts += [float(t) for t, s in zip(tiempos, m @ baile) if s >= BAILE_CLIP_MIN]
        except Exception:
            pass
        if _mejora(2373) and ts and hasattr(plan, "reservado"):
            # (18-dic; VISTO en la película del XV 13-dic: casi todo el baile era coreografía —va entera y en vivo— y el
            # final «solo baile» se llenaba con la fogata de la 032 ocho veces) el baile de una coreografía no cuenta para
            # el pachangón: solo el baile suelto que sí se puede cortar al ritmo
            res = plan.reservado(v)
            ts = [x for x in ts if not any(a <= x <= b for a, b in res)]
        total += 3 * len({int(t // 3) for t in ts})
    return float(total)


def fiesta_larga_de(plan, total_f, fps):
    """(modo, cuadro desde el que va el final): «baile» (la fiesta: solo baile y música de fiesta) o «tierno» (besos,
    abrazos y risas con música épica, más alegre que la romántica)."""
    b = baile_visto_s(plan)
    if os.environ.get("TRAILER_FIESTA") == "baile":         # para probar: como si hubiera mucho baile
        b = max(b, FIESTA_BAILE_MUCHO_S)
    elif os.environ.get("TRAILER_FIESTA") == "tierno":
        b = 0.0
    total_s = total_f / float(fps)
    if b >= FIESTA_BAILE_MUCHO_S:
        modo, largo = "baile", min(FIESTA_LARGA_S, total_s / 3.0)
    elif b >= FIESTA_BAILE_POCO_S:
        modo, largo = "baile", min(FIESTA_CORTA_S, total_s / 6.0)
    else:
        modo, largo = "tierno", min(FIESTA_CORTA_S, total_s / 6.0)
    print("%s de baile en la fiesta: el final (%s) es %s, desde el %s." % (
        _min_seg(b), _min_seg(largo), "FIESTA, solo baile" if modo == "baile" else "tierno (besos, abrazos, risas)",
        _min_seg(total_s - largo)))
    return modo, total_f - int(largo * fps)


def _es_tierno(p):
    it = p.get("item") or {}
    if it.get("tipo") == "video" and _es_posado(it):     # (8-dic noche) la sonrisa a la cámara del posado no es ternura
        return False
    a = float(p.get("ini") or 0.0)
    b = a + p.get("dur_f", 0) / 24.0
    if any(a - 1.0 <= t <= b + 1.0 and str(k).lower() in TIERNO_CLAVES
           for t, k, *_ in ((it.get("ia_tomas") or {}).get("clave") or [])):
        return True
    if any(a - 1.0 <= t <= b + 1.0 for t in _tierno_xclip(it)):     # (mejora 2023) X-CLIP: beso o abrazo
        return True
    return any(len(x) > 1 and a - 1.0 <= x[0] <= b + 1.0 and set(x[1] or []) & TIERNO_ETIQUETAS
               for x in ((it.get("ia") or {}).get("instantes") or []))


def tierno_visto_s(plan):
    """(mejora 2001) Segundos de la FIESTA con besos, abrazos o risas de verdad (lo que _es_tierno reconoce: claves de
    ia_tomas o etiquetas de la IA), en cubos de 3 s por toma."""
    total = 0
    for v in plan.vids:
        if v.get("tipo") != "video" or _es_posado(v) or (v.get("momento") != "FIESTA" and
                                                         not any(m == "FIESTA" for _, _, m in v.get("tramos") or [])):
            continue
        ts = [t for t, k, *_ in ((v.get("ia_tomas") or {}).get("clave") or []) if str(k).lower() in TIERNO_CLAVES]
        ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 1 and set(x[1] or []) & TIERNO_ETIQUETAS]
        ts += _tierno_xclip(v)
        total += 3 * len({int(float(t) // 3) for t in ts})
    return float(total)


PELICULA_FINAL_MIN_S = 30.0     # (mejora 2001) menos que esto visto (baile o ternura): la película no lleva final aparte
PELICULA_FINAL_PARTE = 0.8      # y el final dura como mucho esta parte de lo visto (que sean momentos de verdad)


def pelicula_final(plan, total_f, fps):
    """(mejora 2001, «su final tiene que tener momentos de verdad»; VISTO con la boda 5-dic: 0:00 de baile y el de 30
    min con un final tierno de 4:29 sin un beso ni un abrazo) (modo, cuadro) como fiesta_larga_de, pero el final dura
    lo que de verdad se vio (baile o ternura, PELICULA_FINAL_PARTE) y sin nada visto no hay final aparte: (None, None)
    y la FIESTA acaba como todas, en su toma que se funde a negro."""
    total_s = total_f / float(fps)
    b = baile_visto_s(plan)
    if b >= FIESTA_BAILE_POCO_S:
        modo, largo = "baile", min(FIESTA_LARGA_S if b >= FIESTA_BAILE_MUCHO_S else FIESTA_CORTA_S, total_s / 4.0,
                                    b * PELICULA_FINAL_PARTE)
    else:
        t = tierno_visto_s(plan)
        if t < PELICULA_FINAL_MIN_S:
            print("%s de baile y %s de besos, abrazos o risas en la fiesta: la película no lleva final aparte (acaba "
                  "en una toma de la fiesta que se funde a negro)." % (_min_seg(b), _min_seg(t)))
            return None, None
        modo, largo = "tierno", min(FIESTA_CORTA_S, total_s / 6.0, t * PELICULA_FINAL_PARTE)
    print("%s de baile en la fiesta: el final de la película (%s) es %s, desde el %s." % (
        _min_seg(b), _min_seg(largo), "FIESTA, solo baile" if modo == "baile" else "tierno (besos, abrazos, risas)",
        _min_seg(total_s - largo)))
    return modo, total_f - int(largo * fps)


CIERRE_BODA_S = 45.0          # (mejora 2021) lo que dura el cierre de la boda en 15/30: tierno y con una romántica
CIERRE_BAILE_MIN_S = 60.0     # el baile con el mix suena al menos esto antes del cierre (si no, no hay cierre)


def _cierre_tierno(out, z0, fiesta_f, fps, plan, ya):
    """(mejora 2021, 16-dic; una pareja: «la selección musical al final del video no tiene ninguna relación con el estilo
    de nuestra boda y da la impresión de haber sido editado a la carrera») Los últimos CIERRE_BODA_S del 15/30 de una
    boda con final de baile: desde el corte más cercano (que no parta un momento en vivo) los planos de baile se cambian
    por besos, abrazos y risas (_tramo_de «tierno»; la toma final y el héroe quedan) y ahí la música pasa del mix a una
    romántica del estilo que acaba en su final natural (musica_propia._cierre_suave). Devuelve el cuadro del corte o
    None."""
    fin_v = z0 + sum(p["dur_f"] for p in out)
    meta = fin_v - int(CIERRE_BODA_S * fps)
    if meta - fiesta_f < CIERRE_BAILE_MIN_S * fps:
        return None
    pos, mejor = z0, None
    for k, p in enumerate(out[:-1]):
        pos += p["dur_f"]
        if p.get("en_vivo") or out[k + 1].get("en_vivo"):
            continue
        if mejor is None or abs(pos - meta) < abs(mejor[1] - meta):
            mejor = (k, pos)
    if mejor is None or abs(mejor[1] - meta) > 8 * fps:
        return None
    k0, c = mejor
    cambiadas = 0
    for k in range(k0 + 1, len(out)):
        p = out[k]
        if p.get("final") or p.get("heroe") or p.get("en_vivo") or p.get("dron_clave") or _es_tierno(p):
            continue
        q = _tramo_de(plan, "tierno", p["dur_f"], ya)
        if q is not None:
            ya.add(q["item"]["ruta"])
            out[k] = q
            cambiadas += 1
    n_t = sum(1 for p in out[k0 + 1:] if _es_tierno(p))
    print("Cierre de la boda: desde el %s, una romántica del estilo hasta el final (no el mix) y %d de %d planos con "
          "besos, abrazos o risas (%d cambiados)." % (_min_seg(c / float(fps)), n_t, len(out) - k0 - 1, cambiadas))
    return c


def fiesta_final(piezas, z0, fiesta_f, fps, plan, modo, info=None):
    """(3-dic) La FIESTA de 15/30: desde fiesta_f solo lo del final (baile, o besos/abrazos/risas): lo que no lo es se
    cambia por un tramo que sí (_tramo_de) y lo que no se pudo cambiar va antes de ese punto; la foto final y el héroe
    quedan al final. Un corte cae en fiesta_f si no parte un momento en vivo."""
    if piezas and fiesta_f <= z0 and info is not None and modo == "baile" and TIPO_EVENTO == "boda" and _mejora(2021):
        try:                                     # (mejora 2021) toda la FIESTA es ya el final: el cierre igual
            piezas = list(piezas)
            info["cierre_f"] = _cierre_tierno(piezas, z0, z0, fps, plan,
                                              {p["item"]["ruta"] for p in piezas if p.get("item")})
        except Exception as ex:
            print("Cierre de la boda: no se pudo (%s)" % ex)
    if not piezas or fiesta_f <= z0:
        return piezas
    es = _es_loca if modo == "baile" else _es_tierno
    que = "loca" if modo == "baile" else "tierno"
    fijo = lambda p: p.get("final") or p.get("heroe")
    ya = {p["item"]["ruta"] for p in piezas if p.get("item")}
    pos, nuevas, cambiadas = z0, [], 0
    for p in piezas:
        if pos + p["dur_f"] / 2.0 >= fiesta_f and not es(p) and not fijo(p) and not p.get("dron_clave") \
                and not p.get("en_vivo"):
            q = _tramo_de(plan, que, p["dur_f"], ya)
            if q is not None:
                ya.add(q["item"]["ruta"])
                p, cambiadas = q, cambiadas + 1
        nuevas.append(p)
        pos += nuevas[-1]["dur_f"]
    fin = [p for p in nuevas if fijo(p)]
    resto = [p for p in nuevas if not fijo(p)]
    # (3-dic) en la fiesta suena el mix: los momentos en vivo (con su sonido: el vals, un brindis) van ANTES
    vivo_antes = modo == "baile"
    si = sorted([p for p in resto if es(p) and not (vivo_antes and p.get("en_vivo"))],
                key=lambda p: str(p.get("orden") or ""))
    no = [p for p in resto if p not in si]
    antes, t = [], 0
    for p in no + si:
        if t >= fiesta_f - z0:
            break
        antes.append(p)
        t += p["dur_f"]
    despues = [p for p in no if p not in antes] + [p for p in si if p not in antes]
    # (6-dic, VISTO en el de 15 min de la boda 14-nov: lo en vivo pasa antes del baile y la 048 quedó junto a su momento
    # en vivo, de la misma toma; la persona: «los cortes tampoco») como en las zonas: se separan antes y después de
    # fiesta_f y lo que no se pueda va en un plano seguido
    for parte in (antes, despues):
        Planificador.separar(parte, dos=True)
        plan.fundidos = getattr(plan, "fundidos", 0) + plan._fundir_seguidas(parte)
        Planificador.separar(parte, atras=True)
    out = antes + despues + fin
    if modo == "baile":
        out = _fiesta_al_ritmo(out, z0, fiesta_f, fps, plan)
    pos, mejor = z0, None
    for k, p in enumerate(out[:-1]):
        pos += p["dur_f"]
        if not p.get("en_vivo") and not out[k + 1].get("en_vivo") and \
                (mejor is None or abs(pos - fiesta_f) < abs(mejor[1] - fiesta_f)):
            mejor = (k, pos)
    if mejor is not None and mejor[1] != fiesta_f and abs(mejor[1] - fiesta_f) < 3 * fps:
        _mover_corte(out, mejor[0], fiesta_f - mejor[1], fps)
    if info is not None and modo == "baile" and TIPO_EVENTO == "boda" and _mejora(2021):
        try:
            info["cierre_f"] = _cierre_tierno(out, z0, fiesta_f, fps, plan, ya)
        except Exception as ex:
            print("Cierre de la boda: no se pudo (%s)" % ex)
    n_si = sum(p["dur_f"] for p in out if es(p))
    print("Final de la fiesta (%s): %d planos cambiados; %s de %s se ven %s." % (
        modo, cambiadas, _min_seg(n_si / float(fps)), _min_seg((z0 + sum(p["dur_f"] for p in out) - fiesta_f) / float(fps)),
        "bailando" if modo == "baile" else "besos, abrazos o risas"))
    return out


FIESTA_CORTES_S = (2.0, 2.0, 4.0, 2.0, 3.0, 2.0, 4.0, 2.0)   # el pachangón: planos de 2-4 s (al_ritmo los lleva al golpe)


def _sin_baile_ia(v):
    """(18-dic, mejora 2373; VISTO en la película del XV 13-dic: la 032, gente alrededor de una fogata, 8 veces en el final
    «solo baile» porque X-CLIP veía «vals») La IA grande miró la toma (ia.detalle) y no ve baile en ella (ni acción
    «bailan» ni un instante «baile»): X-CLIP y CLIP solos no bastan para llamarla baile (como baile_de_verdad)."""
    if not _mejora(2373):
        return False
    ia = v.get("ia") or {}
    de = ia.get("detalle") or {}
    if not de.get("accion"):
        return False
    return de.get("accion") != "bailan" and not any(len(x) > 1 and "baile" in (x[1] or []) for x in ia.get("instantes") or [])


def _baile_ts(plan, v, baile=None):
    """Los segundos de la toma donde se ve bailar: X-CLIP «bailar», la IA «baile» y CLIP en sus huellas."""
    if _sin_baile_ia(v):
        return []
    ts = [t for t, q in _acciones(v) if q in ACCION_BAILE]
    ts += [x[0] for x in ((v.get("ia") or {}).get("instantes") or []) if len(x) > 1 and "baile" in (x[1] or [])]
    try:
        if baile is not None and plan.clip_en(v, 0.0) is not None:
            tiempos, m = plan._clip.get(plan._clip_ruta.get(v["ruta"]))
            ts += [float(t) for t, s in zip(tiempos, m @ baile) if s >= BAILE_CLIP_MIN]
    except Exception:
        pass
    return sorted(ts)


def _baile_libre(plan):
    """[(toma, [segundos de baile])] de la FIESTA, la que más baila primero (para los planos cortos del pachangón)."""
    baile = _vectores_lo_que_se_ve().get("people dancing at a party")
    out = []
    for v in plan.vids:
        if v.get("tipo") != "video" or (v.get("momento") != "FIESTA" and
                                        not any(m == "FIESTA" for _, _, m in v.get("tramos") or [])):
            continue
        ts = _baile_ts(plan, v, baile)
        if getattr(plan, "reservar", False) and ts:   # (mejora 2373) una coreografía no se trocea en el pachangón
            res = plan.reservado(v)
            ts = [x for x in ts if not any(a - 2.0 <= x <= b + 2.0 for a, b in res)]
        if ts:
            out.append((v, ts))
    return sorted(out, key=lambda x: -len(x[1]))


def _cerca_en_el_dia(fuentes, cerca):
    """(8-dic noche) las tomas de baile, la más cercana a esa hora del día primero (sin hora, como estaban)."""
    if cerca is None:
        return fuentes
    try:
        return sorted(fuentes, key=lambda x: abs((_hora(x[0], 0.0) - cerca).total_seconds()))
    except Exception:
        return fuentes


def _lejos_en_el_dia(v, cerca):
    """(8-dic noche) a cuántos cuartos de hora está la toma de esa hora del día (0-4; sin hora, 0)."""
    if cerca is None:
        return 0
    try:
        return min(4, int(abs((_hora(v, 0.0) - cerca).total_seconds()) // 900))
    except Exception:
        return 0


def _corte_de_baile(plan, fuentes, d_f, ultimas, cerca=None, estricto=None):
    """Un plano de d_f cuadros de baile: de la toma que baila que no esté entre las últimas, en un tramo útil (el
    criterio de los momentos en vivo: de noche con luces, la vista estricta casi no deja nada) sin lo ya usado,
    centrado en un segundo de baile. Las tomas se turnan (la menos usada primero). Pieza o None.
    (12-dic) Primero un trozo SIN cuadros que la IA marcó malos (_sin_malos_fiesta); si no hay ninguno, como antes.
    (16-dic, mejora 2012) estricto: True = solo lo que la vista da por bueno; False = el criterio de lo en vivo (puede
    caer en lo que la revisión marca RECORTAR); None = primero lo bueno y, si no hay, como antes."""
    if estricto is None:
        if _mejora(2012):
            q = _corte_de_baile(plan, fuentes, d_f, ultimas, cerca, True)
            if q is not None:
                return q
        estricto = False
    return (_corte_de_baile_en(plan, fuentes, d_f, ultimas, cerca, True, estricto)
            or _corte_de_baile_en(plan, fuentes, d_f, ultimas, cerca, False, estricto))


def _limpio_fiesta(plan, v, x, l, a, b, t, tope=None):
    """(12-dic) x si el trozo [x, x+l] está limpio; si no, el inicio limpio dentro de [a, b] más cercano al segundo de
    baile t (a `tope` s como mucho; por defecto 3 s o el largo del plano, como el corte); None si no hay."""
    tope = max(3.0, l) if tope is None else tope
    malos = [float(m[0]) for m in ((v.get("ia") or {}).get("instantes") or [])
             if len(m) > 2 and plan.malo_ia(v, m, v.get("tipo") == "dron")]
    if not any(x - 0.5 <= s <= x + l + 0.5 for s in malos):
        return x
    pasos = [a + 0.5 * k for k in range(int(max(0.0, b - l - a) / 0.5) + 1)]
    for y in sorted(pasos, key=lambda y: abs((y + l / 2.0) - t)):
        if abs((y + l / 2.0) - t) > tope:
            break
        if not any(y - 0.5 <= s <= y + l + 0.5 for s in malos):
            return y
    return None


def _corte_de_baile_en(plan, fuentes, d_f, ultimas, cerca, limpio, estricto=False):
    l = d_f / float(plan.fps)

    def tramos(v):                               # (mejora 2012) estricto: lo que la vista da por bueno
        return plan.utiles(v, ["FIESTA"]) if estricto else plan._tramos_vivo(v, ["FIESTA"])
    fuentes = _cerca_en_el_dia(fuentes, cerca)       # el orden se queda: entre las igual de usadas, la más cercana
    for v, ts in sorted(fuentes, key=lambda x: (_lejos_en_el_dia(x[0], cerca), plan.usos.get(x[0]["ruta"], 0))):
        if v["ruta"] in ultimas:
            continue
        libres = restar(tramos(v), plan.usados.get(v["ruta"], []))
        for t in ts:
            for a, b in libres:
                if b - a < l:
                    continue
                x = max(a, min(t - l / 2.0, b - l))
                if a - 1e-6 <= x and x + l <= b + 1e-6 and abs((x + l / 2.0) - t) <= max(3.0, l):
                    if limpio:
                        x = _limpio_fiesta(plan, v, x, l, a, b, t)
                        if x is None:
                            continue
                    p = plan._pieza(v, x, d_f)
                    p["fiesta_ritmo"] = True
                    return p
    # (VISTO en el XV 21-nov: cerca de los segundos marcados solo había 2:58 para 6:51) en una toma donde se baila, casi
    # toda es baile: cualquier parte libre de ella, la más cercana a su baile
    for v, ts in sorted(fuentes, key=lambda x: (_lejos_en_el_dia(x[0], cerca), plan.usos.get(x[0]["ruta"], 0))):
        if v["ruta"] in ultimas:
            continue
        for a, b in sorted(restar(tramos(v), plan.usados.get(v["ruta"], [])),
                           key=lambda ab: min(abs((ab[0] + ab[1]) / 2.0 - t) for t in ts)):
            if b - a >= l:
                c = min(ts, key=lambda t: abs(t - (a + b) / 2.0))
                x = max(a, min(c - l / 2.0, b - l))
                if limpio:
                    x = _limpio_fiesta(plan, v, x, l, a, b, c, tope=float("inf"))   # aquí vale cualquier parte
                    if x is None:
                        continue
                p = plan._pieza(v, x, d_f)
                p["fiesta_ritmo"] = True
                return p
    return None


def _fiesta_crece(plan, p, mas_f, fps, nuevas):
    """(8-dic) El plano p del pachangón dura mas_f cuadros más si su toma sigue ahí: dentro de su tramo bueno, sin
    llegar a otra parte usada de esa toma (ni a un plano suyo de más adelante) y sin pasar de FIESTA_PLANO_MAX_S."""
    fps_f = float(fps)
    v = p["item"]
    a = float(p.get("ini") or 0.0)
    b = a + p["dur_f"] / fps_f
    if p.get("tipo") != "video" or p["dur_f"] + mas_f > int(FIESTA_PLANO_MAX_S * fps_f):
        return False
    fin = max([u1 for u0, u1 in plan._tramos_vivo(v, ["FIESTA"]) if u0 - 0.05 <= a and b <= u1 + 0.05] or [0.0])
    fin = min(fin, float(v.get("dur") or 0.0) - 0.15)
    otros = [float(q.get("ini") or 0.0) for q in nuevas if q is not p and q["item"] is v]
    otros += [q0 for q0, _q1 in plan.usados.get(v["ruta"], [])]
    for q0 in otros:
        if q0 >= b - 0.05:
            fin = min(fin, q0 - SEPARACION)
    if b + mas_f / fps_f > fin + 1e-6:
        return False
    # (12-dic) sin crecer hacia un cuadro que la IA marcó malo (sin cabeza, al piso...): mejor otro corte de baile
    if any(b <= float(x[0]) <= b + mas_f / fps_f + 0.5 for x in ((v.get("ia") or {}).get("instantes") or [])
           if len(x) > 2 and plan.malo_ia(v, x, v.get("tipo") == "dron")):
        return False
    propias = plan.usados.get(v["ruta"]) or []
    j = next((j for j, w in enumerate(propias) if abs(w[0] - a) < 0.05 and abs(w[1] - b) < 0.05), None)
    p["dur_f"] += mas_f
    if j is not None:
        propias[j] = (a, a + p["dur_f"] / fps_f)
    return True


def _toca_malo(plan, v, a, largo, margen=0.5):
    """(mejora 2510) Si el trozo [a, a + largo] de v toca un instante malo de la IA (con el margen de nota_plan._malo)."""
    return any(a - margen <= float(x[0]) <= a + largo + margen for x in ((v.get("ia") or {}).get("instantes") or [])
               if len(x) > 2 and plan.malo_ia(v, x, v.get("tipo") == "dron"))


def _sin_malos_fiesta(plan, v, a, b, largo, paso=0.5, margen=0.5):
    """(12-dic, la persona: «que los videos sean mejor armados»; MEDIDO con nota_plan en la boda 27-nov: 4 de los 5
    planos del 30 min con cuadros que la IA marcó malos —sin cabeza, al piso, de cabeza— eran trozos de la fiesta al
    ritmo) El trozo de `largo` s de la toma v que empieza en `a` o más adelante (sin pasar de b) y no toca ningún
    instante malo de la IA (Planificador.malo_ia; con el margen de nota_plan._malo). Sin uno limpio, `a` como antes."""
    inst = [x for x in ((v.get("ia") or {}).get("instantes") or [])
            if len(x) > 2 and plan.malo_ia(v, x, v.get("tipo") == "dron")]
    if not inst or b - a < largo:
        return a
    ts = [float(x[0]) for x in inst]
    x = a
    while x + largo <= b + 1e-6:
        if not any(x - margen <= t <= x + largo + margen for t in ts):
            return x
        x += paso
    return a


def _tapadas_fiesta(nuevas, con_tope=True):
    """Las tomas que el pachangón no puede poner todavía: las de los últimos FIESTA_VUELVE_TRAS planos y (con_tope) las
    que ya salieron FIESTA_USOS_MAX veces."""
    cuenta = {}
    for x in nuevas:
        cuenta[x["item"]["ruta"]] = cuenta.get(x["item"]["ruta"], 0) + 1
    return [x["item"]["ruta"] for x in nuevas[-FIESTA_VUELVE_TRAS:]] + [r for r, n in cuenta.items()
                                                                       if con_tope and n >= FIESTA_USOS_MAX]


def _escala_fiesta(plan, total_f, fps, tomas=()):
    """(8-dic) Cuánto más largos van los planos del pachangón para que ninguna toma tenga que salir más de
    FIESTA_USOS_MAX veces: 1 si las tomas de baile alcanzan; hasta lo que deja FIESTA_PLANO_MAX_S si son pocas (VISTO en
    el de 30 min de la boda del 27-nov: 10 min de fiesta con 48 tomas = 208 planos de 2-4 s, la misma 17 veces)."""
    todas = {v["ruta"]: v for v, _ts in _baile_libre(plan)}
    todas.update({v["ruta"]: v for v in tomas})
    medio = sum(FIESTA_CORTES_S) / float(len(FIESTA_CORTES_S))
    tope = FIESTA_PLANO_MAX_S / max(FIESTA_CORTES_S)
    largos = [[b - a for a, b in plan._tramos_vivo(v, ["FIESTA"])] for v in todas.values()]
    escala = 1.0
    while escala < tope - 1e-6:                 # la menor con la que alcanza: cada toma da los planos que le caben
        l = medio * escala                       # (hasta FIESTA_USOS_MAX), no los que pediría una toma larga
        cabe = sum(min(FIESTA_USOS_MAX, sum(int((x + SEPARACION) // (l + SEPARACION)) for x in ls)) for ls in largos)
        if cabe * l >= total_f / float(fps) * 1.1:
            break
        escala += 0.1
    return min(tope, round(escala, 1))


def _limpiar_pachangon(nuevas, plan, fps):
    """(21-dic, mejora 2510; VISTO en seco en el 45 min de la boda 19-dic: con solo lo limpio no se llenaba la fiesta y
    la 2.ª vuelta dejaba 10 planos con «sin_cabeza») Ya armado el pachangón, cada plano que toca un instante malo de la
    IA se cambia por un trozo LIMPIO del mismo largo de otra toma de baile (_corte_de_baile_en con limpio=True; primero
    lo que la vista da por buena) que no sea de los FIESTA_VUELVE_TRAS planos de cada lado ni pase FIESTA_USOS_MAX.
    Mismo largo: los cortes no se mueven. Devuelve cuántos cambió."""
    fuentes = None
    n = 0
    for k, p in enumerate(nuevas):
        v = p.get("item") or {}
        if p.get("tipo") != "video" or not v.get("ruta"):
            continue
        a = float(p.get("ini") or 0.0)
        l = p["dur_f"] / float(fps)
        if not _toca_malo(plan, v, a, l):
            continue
        if fuentes is None:
            fuentes = _baile_libre(plan)
        cuenta = {}
        for x in nuevas:
            r = (x.get("item") or {}).get("ruta")
            cuenta[r] = cuenta.get(r, 0) + 1
        lejos = {(x.get("item") or {}).get("ruta") for x in nuevas[max(0, k - FIESTA_VUELVE_TRAS):k + FIESTA_VUELVE_TRAS + 1]
                 if x is not p}
        lejos |= {r for r, c in cuenta.items() if c >= FIESTA_USOS_MAX and r != v["ruta"]}
        antes = _estado_plan(plan)
        propias = plan.usados.get(v["ruta"]) or []
        plan.usados[v["ruta"]] = [(x, y) for x, y in propias if not (abs(x - a) < 0.05 and abs(y - (a + l)) < 0.05)]
        plan.usos[v["ruta"]] = max(0, plan.usos.get(v["ruta"], 0) - 1)
        q = (_corte_de_baile_en(plan, fuentes, p["dur_f"], list(lejos), None, True, True)
             or _corte_de_baile_en(plan, fuentes, p["dur_f"], list(lejos), None, True, False))
        if q is None or _toca_malo(plan, q["item"], float(q.get("ini") or 0.0), l):
            _estado_plan(plan, antes)
            continue
        nuevas[k] = q
        n += 1
    return n


def _avisa_limpios(nuevas, plan, fps):
    """(mejora 2510) _limpiar_pachangon con su línea en el registro (nunca tumba el armado)."""
    if not _mejora(2510):
        return
    try:
        n = _limpiar_pachangon(nuevas, plan, fps)
        quedan = sum(1 for p in nuevas if p.get("tipo") == "video" and (p.get("item") or {}).get("ruta")
                     and _toca_malo(plan, p["item"], float(p.get("ini") or 0.0), p["dur_f"] / float(fps)))
        if n or quedan:
            print("La fiesta al ritmo: %d plano%s con cuadros malos (sin cabeza, al piso…) cambiado%s por un trozo "
                  "limpio de otra toma de baile%s." % (n, "" if n == 1 else "s", "" if n == 1 else "s",
                                                       "; %d se queda%s: no había otro" % (quedan, "" if quedan == 1 else "n")
                                                       if quedan else ""))
    except Exception as ex:
        print("La fiesta al ritmo: sin repasar los cuadros malos (%s)" % ex)


_LIMPIO_PRIMERO = [True]       # (mejora 2510) _otro_de_baile busca primero lo limpio (la 2.ª vuelta de la fiesta, no)


def _estado_plan(plan, poner=None):
    """(mejora 2510) Lo que _pieza cambia en el plan (usados, usos, escenas, puestos_clip, claves_zona), copiado; con
    poner, lo devuelve a como estaba (para rehacer el pachangón desde el mismo punto)."""
    if poner is None:
        return {"usados": {k: list(v) for k, v in plan.usados.items()}, "usos": dict(plan.usos),
                "escenas": list(getattr(plan, "escenas", None) or []),
                "puestos_clip": list(getattr(plan, "puestos_clip", None) or []),
                "claves_zona": (set(plan.claves_zona) if getattr(plan, "claves_zona", None) is not None else None)}
    plan.usados = {k: list(v) for k, v in poner["usados"].items()}
    plan.usos = dict(poner["usos"])
    if hasattr(plan, "escenas"):
        plan.escenas = list(poner["escenas"])
    if hasattr(plan, "puestos_clip"):
        plan.puestos_clip = list(poner["puestos_clip"])
    if poner["claves_zona"] is not None:
        plan.claves_zona = set(poner["claves_zona"])
    return poner


def _otro_de_baile(plan, fuentes, d_f, nuevas, fps):
    """(8-dic, la persona sobre Horizontal 3 y 4: «sin cortes repetidos de la misma toma») VISTO en el plan de la boda
    del 27-nov: con pocas tomas de baile el pachangón volvía 16 veces a la del pastel y 16 a la mesa (A-B-A-B al
    agotarse las demás; en el de 30 min, tres veces la misma toma tras un corte). El plano que sigue es de una toma
    que no salió en los últimos FIESTA_VUELVE_TRAS planos ni lleva ya FIESTA_USOS_MAX; si no hay, el plano de antes
    DURA MÁS (menos cortes, no más de lo mismo; al_ritmo lleva luego cada corte al golpe); y solo si tampoco, como
    antes (la que no esté entre las dos últimas). Devuelve (pieza o None, creció el de antes).
    (16-dic, mejora 2012; VISTO por el QA en el 15 min de la boda 5-dic: 8 planos de la fiesta en tramos que la revisión
    marcó RECORTAR —«acomodando la cámara», «grabada sin querer», «desenfocada»—) antes de un tramo RECORTAR, otra toma
    buena (con sus topes), que el de antes dure más o una toma buena aunque pase su tope; lo RECORTAR, solo si no queda.
    (21-dic, mejora 2510; VISTO en seco en el 45 min de la boda 19-dic: 10 planos del pachangón con «sin_cabeza»: con
    los topes de siempre _corte_de_baile daba un trozo con cuadros malos antes de probar que el de antes durara más u
    otra toma con el tope relajado) primero TODO lo limpio (sin instantes malos de la IA), en el mismo orden; luego lo
    de antes."""
    if _mejora(2510) and _LIMPIO_PRIMERO[0]:
        ultimas2 = [x["item"]["ruta"] for x in nuevas[-2:]]
        for estricto in ((True, False) if _mejora(2012) else (False,)):
            for ult in (_tapadas_fiesta(nuevas), None, _tapadas_fiesta(nuevas, False), ultimas2):
                if ult is None:
                    if estricto and nuevas and _fiesta_crece(plan, nuevas[-1], d_f, fps, nuevas):
                        return None, True
                    continue
                q = _corte_de_baile_en(plan, fuentes, d_f, ult, None, True, estricto)
                if q is not None:
                    return q, False
    if _mejora(2012):
        for ult in (_tapadas_fiesta(nuevas), None, _tapadas_fiesta(nuevas, False),
                    [x["item"]["ruta"] for x in nuevas[-2:]]):
            if ult is None:
                if nuevas and _fiesta_crece(plan, nuevas[-1], d_f, fps, nuevas):
                    return None, True
                continue
            q = _corte_de_baile(plan, fuentes, d_f, ult, estricto=True)
            if q is not None:
                return q, False
    q = _corte_de_baile(plan, fuentes, d_f, _tapadas_fiesta(nuevas))
    if q is not None:
        return q, False
    if nuevas and _fiesta_crece(plan, nuevas[-1], d_f, fps, nuevas):
        return None, True
    q = _corte_de_baile(plan, fuentes, d_f, _tapadas_fiesta(nuevas, False))      # aunque pase su tope, lejos
    if q is not None:
        return q, False
    return _corte_de_baile(plan, fuentes, d_f, [x["item"]["ruta"] for x in nuevas[-2:]]), False


def revisar_completos(zonas, plan, fps):
    """(18-dic, mejora 2373; REGLA de la persona: «las coreografías siempre deben estar completas, igual que las palabras,
    los votos, bendiciones y sermones») Lo importante que entra en un largo, ¿entra ENTERO y con su sonido? Las prédicas,
    discursos, votos y brindis (pasajes) y las coreografías (Planificador.coreografias) de las tomas que salen en vivo:
    ([(qué, toma, a, b, lo que entra)] cortados, cuántos enteros). Lo que no entra (no cabía: completo o nada) no cuenta."""
    piezas = [p for _n, _a, _b, ps in zonas for p in ps]
    vivos, antes = {}, None
    for p in piezas:                             # dos piezas en vivo pegadas en la línea y en su toma cuentan como una
        if p.get("en_vivo") and not (p.get("vivo_mudo_fiesta") or p.get("vivo_mudo")):
            r = (p.get("item") or {}).get("ruta")
            x = float(p.get("ini") or 0.0)
            y = x + p["dur_f"] / float(fps)
            tr = vivos.setdefault(r, [])
            if antes is not None and antes[0] == r and tr and abs(tr[-1][1] - x) <= 0.15:
                tr[-1] = (tr[-1][0], y)
            else:
                tr.append((x, y))
            antes = (r, y)
        else:
            antes = None
    momentos = []
    for v in plan.vids:
        if v["ruta"] not in vivos:
            continue
        momentos += [(pa.get("tipo"), v, float(pa["ini"]), float(pa["fin"])) for pa in v.get("pasajes") or []
                     if pa.get("tipo") in VOZ_ENTERA_TIPOS + ("BRINDIS",) and pa["fin"] - pa["ini"] >= VOZ_VIVO_MIN_S]
    for g in plan.coreografias() if _mejora(2373) else []:
        momentos += [("COREOGRAFIA", w, a, b) for w, a, b, _h0, _h1 in g if w["ruta"] in vivos]
    cortados, enteros = [], 0
    for que, v, a, b in momentos:
        tr = vivos[v["ruta"]]
        if any(x <= a + 0.6 and y >= b - 0.6 for x, y in tr):
            enteros += 1
        elif any(x < b and y > a for x, y in tr):
            cortados.append((que, os.path.basename(v["ruta"]), a, b, [(x, y) for x, y in tr if x < b and y > a]))
    return cortados, enteros


def sin_lo_reservado(zonas, plan, fps, con_resumen=False):
    """(18-dic, mejora 2373) El repaso final de un largo: un plano suelto (no en vivo) que cae en lo que solo va ENTERO
    y en vivo (Planificador.reservado: una coreografía, también desde otra cámara, o lo que se dice importante) pasa a
    otra parte libre de su momento —de su toma o de otra, lo más cerca en la hora y nunca la de al lado—; el resumen del
    principio de 15/30 puede asomarlo (con_resumen=False: no se toca). (cambiados, se quedan: no había otra)."""
    if not getattr(plan, "reservar", False):
        return 0, 0
    n = queda = 0
    for nombre, _z0, _z1, piezas in zonas:
        if nombre == "APERTURA" and not con_resumen:
            continue
        for k, p in enumerate(piezas):
            it = p.get("item") or {}
            if p.get("tipo") != "video" or it.get("tipo") != "video" or p.get("en_vivo") or p.get("intro") \
                    or p.get("heroe") or p.get("final"):        # el plano de cierre (uno, en lento) no trocea nada
                continue
            a = float(p.get("ini") or 0.0)
            l = p["dur_f"] / float(fps) * float(p.get("vel") or 1.0)
            if not any(a < y and a + l > x for x, y in plan.reservado(it)):
                continue
            mom = p.get("momento") or it.get("momento")
            try:
                h = _hora(it, a + l / 2.0)
            except Exception:
                h = None
            al_lado = {(piezas[j].get("item") or {}).get("ruta") for j in (k - 1, k + 1) if 0 <= j < len(piezas)}
            mejor = None
            for w in sorted(plan.vids, key=lambda w: not plan.puede_usar(w)):
                if w.get("tipo") != "video" or w.get("descartar") or (w["ruta"] in al_lado and w is not it):
                    continue
                if mom and not (w.get("momento") == mom or any(m == mom for _a, _b, m in w.get("tramos") or [])):
                    continue
                if mejor is not None and mejor[3] and not plan.puede_usar(w):
                    break                               # ya hay una sin repetir: mejor que repetir
                usa = w is it or plan.puede_usar(w)
                for u0, u1 in plan.libres(w, [mom] if mom else None):
                    if u1 - u0 < l:
                        continue
                    x = u0
                    if h is not None:
                        try:
                            x = min(max(u0, (h - _hora(w)).total_seconds() - l / 2.0), u1 - l)
                        except Exception:
                            x = u0
                    try:
                        dt = abs((_hora(w, x + l / 2.0) - h).total_seconds()) if h is not None else 0.0
                    except Exception:
                        dt = 0.0
                    sc = float(plan.puntaje(w, x, l)) - 0.15 * min(1.0, dt / 900.0) - 0.12 * plan.usos.get(w["ruta"], 0)
                    if mejor is None or (usa, sc) > (mejor[3], mejor[0]):
                        mejor = (sc, w, x, usa)
            if mejor is None:
                queda += 1
                continue
            _sc, w, x, _usa = mejor
            plan.usados[it["ruta"]] = [(u, v) for u, v in plan.usados.get(it["ruta"], [])
                                      if not (abs(u - a) < 0.05 and abs(v - (a + l)) < 0.05)]
            plan.usos[it["ruta"]] = max(0, plan.usos.get(it["ruta"], 0) - 1)
            q = plan._pieza(w, x, int(round(l * fps)))
            nueva = dict(p)
            nueva.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
            nueva["sin_reservado"] = True
            piezas[k] = nueva
            n += 1
    return n, queda


def _fiesta_al_ritmo(out, z0, fiesta_f, fps, plan):
    """(3-dic, la persona: «más tomas al ritmo de música») Desde fiesta_f la fiesta se arma OTRA vez en planos cortos de
    baile (FIESTA_CORTES_S, sin repetir la toma de al lado; si no hay baile libre, otro tramo de la fiesta) hasta lo fijo
    del final; lo que estaba en vivo ahí queda mudo (suena el mix). Si no alcanza el material, lo de antes se queda."""
    pos, k0 = z0, None
    for k, p in enumerate(out):
        if pos >= fiesta_f - fps and k0 is None and not (p.get("final") or p.get("heroe")):
            k0 = k
        pos += p["dur_f"]
    if k0 is None:
        print("La fiesta al ritmo: nada después del %s." % _min_seg(fiesta_f / float(fps)))
        return out
    fin = [p for p in out[k0:] if p.get("final") or p.get("heroe")]
    # (7-dic, boda 27-nov: el discurso de la fiesta, la voz del celular con la imagen de la cámara grande encima,
    # caía después de fiesta_f y se rearmaba como baile: se perdía) lo que se HABLA no se rearma: va antes del baile
    # (18-dic, la persona: «me reportan que en las coreografías no está la música original y se corta; ya te había
    # dicho que lo dejes, son momentos especiales») un SHOW de baile en vivo (coreografía, vals, baile sorpresa:
    # _es_show) tampoco: va ENTERO, con su música original, antes del baile al ritmo (antes se partía en planos de 2-4 s
    # con el mix encima)
    habla = [p for p in out[k0:] if p not in fin and p.get("en_vivo")
             and (p.get("fondo_vivo") or p.get("votos") or p.get("show")
                  or (p.get("sonido_evento") and not p.get("show")))]
    viejo = [p for p in out[k0:] if p not in fin and p not in habla]
    total = sum(p["dur_f"] for p in viejo)
    # lo que se va a rearmar se SUELTA (VISTO en el XV 21-nov: dos bailes en vivo de 130 y 268 s ocupaban sus tomas y
    # no quedaba nada libre para los planos cortos)
    guardado = ({k: list(v) for k, v in plan.usados.items()}, dict(plan.usos))
    for p in viejo:
        it = p.get("item") or {}
        if it.get("ruta") and p.get("tipo") != "foto":
            a, b = float(p.get("ini") or 0.0), float(p.get("ini") or 0.0) + p["dur_f"] / float(fps)
            plan.usados[it["ruta"]] = [(x, y) for x, y in plan.usados.get(it["ruta"], [])
                                       if not (abs(x - a) < 0.05 and abs(y - b) < 0.05)]
            plan.usos[it["ruta"]] = max(0, plan.usos.get(it["ruta"], 0) - 1)
    nuevas, t, j, ultimas = [], 0, 0, []
    escala = _escala_fiesta(plan, total, fps, [p["item"] for p in viejo if p.get("tipo") == "video"])
    if escala > 1.0:
        print("La fiesta al ritmo: pocas tomas de baile para %s: los planos duran %.1f veces más (menos cortes, no "
              "más de lo mismo)." % (_min_seg(total / float(fps)), escala))
    # (3-dic, VISTO en el XV 21-nov: los dos bailes en vivo de 130 y 268 s llenaban el final) primero se cortan las
    # MISMAS tomas que ya estaban: planos de 2-4 s alternando entre ellas (como multicámara, cada una sigue su tiempo)
    viejo_v = [p for p in viejo if p.get("tipo") == "video" and p["dur_f"] >= 2 * fps]
    try:
        ventana = int(os.environ.get("TRAILER_FIESTA_VENTANA", FIESTA_VENTANA))
    except ValueError:
        ventana = FIESTA_VENTANA
    if ventana > 0:
        try:
            viejo_v.sort(key=lambda p: p["orden"])       # en el orden del día: la ventana avanza por la noche
        except Exception:
            ventana = 0
    fuentes_v = [[p["item"], float(p.get("ini") or 0.0), float(p.get("ini") or 0.0) + p["dur_f"] / float(fps)]
                 for p in viejo_v]
    if sum(b - a for _, a, b in fuentes_v) * fps >= total * 0.8:
        plan.usados, plan.usos = guardado        # siguen usadas las mismas partes: nada se suelta
        k, ultima, extra = 0, None, None
        while total - t >= int(1.5 * fps):
            d = min(int(FIESTA_CORTES_S[j % len(FIESTA_CORTES_S)] * escala * fps), total - t)
            j += 1
            l = d / float(fps)
            n_f, lo = len(fuentes_v), 0
            if 0 < ventana < n_f:                    # (8-dic noche) solo las vecinas en el día; avanza con el tiempo
                lo = min(n_f - ventana, int(t / float(total) * (n_f - ventana + 1)))
                en_ventana = range(lo, lo + ventana)
            else:
                en_ventana = range(n_f)
            orden_f = sorted(en_ventana, key=lambda i: (i == ultima, (i - k) % n_f))
            cerca = viejo_v[min(n_f - 1, lo + ventana // 2)].get("orden") if 0 < ventana < n_f else None
            tapadas = _tapadas_fiesta(nuevas)        # (8-dic) sin ida y vuelta ni la misma toma muchas veces
            i = next((i for i in orden_f if fuentes_v[i][2] - fuentes_v[i][1] >= l
                      and fuentes_v[i][0]["ruta"] not in tapadas), None)
            if i is None:                            # ninguna de las de antes puede volver todavía: otra toma de
                if extra is None:                    # baile; si no hay, el plano de antes dura más; si no, como antes
                    extra = _baile_libre(plan)
                q = _corte_de_baile(plan, extra, d, tapadas, cerca)
                if q is not None:
                    nuevas.append(q)
                    ultima = None
                    t += d
                    continue
                if nuevas and _fiesta_crece(plan, nuevas[-1], d, fps, nuevas):
                    if ultima is not None:
                        x_u = nuevas[-1]
                        fuentes_v[ultima][1] = max(fuentes_v[ultima][1],
                                                   float(x_u["ini"]) + x_u["dur_f"] / float(fps) + 0.5)
                    t += d
                    continue
                lejos = _tapadas_fiesta(nuevas, False)           # aunque pase su tope, que no acabe de salir
                i = next((i for i in orden_f if fuentes_v[i][2] - fuentes_v[i][1] >= l
                          and fuentes_v[i][0]["ruta"] not in lejos), None)
                if i is None:
                    q = _corte_de_baile(plan, extra, d, lejos, cerca)
                    if q is not None:
                        nuevas.append(q)
                        ultima = None
                        t += d
                        continue
                    r_ult = nuevas[-1]["item"]["ruta"] if nuevas else None
                    i = next((i for i in orden_f if fuentes_v[i][2] - fuentes_v[i][1] >= l
                              and fuentes_v[i][0]["ruta"] != r_ult), None)
                    if i is None:
                        i = next((i for i in orden_f if fuentes_v[i][2] - fuentes_v[i][1] >= l), None)
                    if i is None and len(orden_f) < n_f:     # la ventana se quedó sin largo: la más cercana en el día
                        i = next((i for i in sorted(range(n_f), key=lambda i: abs(i - lo - ventana // 2))
                                  if fuentes_v[i][2] - fuentes_v[i][1] >= l and fuentes_v[i][0]["ruta"] != r_ult), None)
            if i is None:
                break
            if i == ultima:                      # solo queda la misma: antes, un plano de otra toma de baile
                if extra is None:
                    extra = _baile_libre(plan)
                q = _corte_de_baile(plan, extra, d, [fuentes_v[i][0]["ruta"]], cerca)
                if q is not None:
                    nuevas.append(q)
                    ultima = None
                    t += d
                    continue
            v, a, b = fuentes_v[i]
            a = _sin_malos_fiesta(plan, v, a, b, l)
            if _mejora(2510) and _toca_malo(plan, v, a, l):
                # (21-dic, mejora 2510; VISTO con storyboard en el 30 min de la boda 19-dic: la 037 en 3 planos del
                # pachangón con «sin_cabeza» —su toma no tenía trozo limpio y se quedaba igual—) otra toma de la
                # ventana con un trozo limpio de ese largo (sin las tapadas: ni ida y vuelta ni de más)
                for i2 in orden_f:
                    v2, a2, b2 = fuentes_v[i2]
                    if i2 == i or b2 - a2 < l or v2["ruta"] in tapadas:
                        continue
                    x2 = _sin_malos_fiesta(plan, v2, a2, b2, l)
                    if not _toca_malo(plan, v2, x2, l):
                        i, v, a, b = i2, v2, x2, b2
                        break
                else:
                    # (21-dic, VISTO en seco en el 45 min de la boda 19-dic: 10 planos con «sin_cabeza», todos del
                    # pachangón —la IA marca uno cada 3-6 s en la pista y los trozos de las tomas de antes no tenían 4-8 s
                    # limpios—) ninguna de la ventana: un trozo LIMPIO de otra toma de baile (_corte_de_baile_en con
                    # limpio=True: primero lo que la vista da por bueno); si tampoco, se queda el de antes
                    if extra is None:
                        extra = _baile_libre(plan)
                    q = (_corte_de_baile_en(plan, extra, d, tapadas, cerca, True, True)
                         or _corte_de_baile_en(plan, extra, d, tapadas, cerca, True, False))
                    if q is not None:
                        nuevas.append(q)
                        ultima = None
                        t += d
                        continue
            q = plan._pieza(v, a, d, marcar=False)
            q["fiesta_ritmo"] = True
            nuevas.append(q)
            # la que vuelve, un poco más adelante (no es la continuación exacta); (21-dic, mejora 2515; VISTO en seco en
            # la película de la boda 19-dic: la 041 volvía 0,5 s después, tres planos más allá, y se veía casi igual
            # —cámara quieta en la pista—) FIESTA_VUELVE_SALTO_S más adelante: se nota que pasó el tiempo
            fuentes_v[i][1] = a + l + (FIESTA_VUELVE_SALTO_S if _mejora(2515) else 0.5)
            ultima, k = i, i + 1
            t += d
        if total - t < int(1.5 * fps) or t >= total * 0.8:
            # lo que falta: más planos de baile de otras tomas de la fiesta; lo último, repartido entre los planos de
            # antes (cada uno crece hasta 0,5 s: su toma sigue ahí)
            fuentes = _baile_libre(plan)
            while total - t >= int(1.5 * fps):
                d = min(int(FIESTA_CORTES_S[j % len(FIESTA_CORTES_S)] * escala * fps), total - t)
                j += 1
                q, crecio = _otro_de_baile(plan, fuentes, d, nuevas, fps)
                if crecio:
                    t += d
                    continue
                if q is None:
                    break
                nuevas.append(q)
                t += d
            falta, k_r = total - t, len(nuevas) - 1
            while falta > 0 and k_r >= 0:
                x = nuevas[k_r]
                mas = min(falta, int(0.5 * fps), max(0, int((float(x["item"].get("dur") or 0) - float(x["ini"])) * fps)
                                                    - x["dur_f"]))
                x["dur_f"] += mas
                falta -= mas
                k_r -= 1
            if falta > 0 and nuevas:
                nuevas[-1]["dur_f"] += falta
            print("La fiesta al ritmo: %d planos de %d tomas de baile desde el %s." % (
                len(nuevas), len({id(x["item"]) for x in nuevas}), _min_seg(fiesta_f / float(fps))))
            _avisa_limpios(nuevas, plan, fps)
            return out[:k0] + habla + nuevas + fin
        nuevas, t, j = [], 0, 0
        for p in viejo:                          # no alcanzó: se suelta y se busca baile en toda la fiesta
            it = p.get("item") or {}
            if it.get("ruta") and p.get("tipo") != "foto":
                a, b = float(p.get("ini") or 0.0), float(p.get("ini") or 0.0) + p["dur_f"] / float(fps)
                plan.usados[it["ruta"]] = [(x, y) for x, y in plan.usados.get(it["ruta"], [])
                                           if not (abs(x - a) < 0.05 and abs(y - b) < 0.05)]
                plan.usos[it["ruta"]] = max(0, plan.usos.get(it["ruta"], 0) - 1)
    fuentes = _baile_libre(plan)
    # (21-dic, mejora 2510; VISTO en seco en el 45 min de la boda 19-dic: buscando solo lo limpio se troceaban las tomas
    # de baile y no llegaba —3:18 de 4:53—: la fiesta quedaba sin cortes al ritmo) primero lo limpio; si no llena, otra
    # vez desde el mismo punto como antes (lo que se puso en la primera vuelta se devuelve)
    base = _estado_plan(plan)
    for limpio_1 in ((True, False) if _mejora(2510) else (False,)):
        _estado_plan(plan, base)
        nuevas, t, j, ultimas = [], 0, 0, []
        _LIMPIO_PRIMERO[0] = limpio_1
        try:
            while total - t >= int(1.5 * fps):
                d = min(int(FIESTA_CORTES_S[j % len(FIESTA_CORTES_S)] * escala * fps), total - t)
                j += 1
                q, crecio = _otro_de_baile(plan, fuentes, d, nuevas, fps)
                if crecio:
                    t += d
                    continue
                if q is None:
                    break
                nuevas.append(q)
                ultimas = (ultimas + [q["item"]["ruta"]])[-2:]
                t += d
        finally:
            _LIMPIO_PRIMERO[0] = True
        if t >= total * 0.8:
            break
    if t < total * 0.8:                          # no hubo material para armarla de nuevo: queda lo de antes
        print("La fiesta al ritmo: solo hubo %s de baile libre para %s: queda como estaba." % (
            _min_seg(t / float(fps)), _min_seg(total / float(fps))))
        plan.usados, plan.usos = guardado
        for p in viejo:
            if p.get("en_vivo"):
                p["vivo_mudo_fiesta"] = True
        return out
    if nuevas and total > t:
        nuevas[-1]["dur_f"] += total - t
    print("La fiesta al ritmo: %d planos de baile desde el %s." % (len(nuevas), _min_seg(fiesta_f / float(fps))))
    _avisa_limpios(nuevas, plan, fps)
    return out[:k0] + habla + nuevas + fin


def vals_y_fiesta_loca(piezas, z0, loca_f, fps, plan=None, final_f=None, z1=None):
    """(2-dic) La FIESTA del de 1 min con la canción de la persona: hasta loca_f el vals (primer baile) y desde ahí la
    fiesta loca (baile, disco: X-CLIP «bailar», la IA «baile/risas») y lo demás de la fiesta. Un corte cae justo en
    loca_f (es un golpe de la canción: al_ritmo lo deja ahí)."""
    if not piezas or loca_f <= z0:
        return piezas
    if plan is not None:
        # (2-dic, VISTO en el plan de la boda 14-nov: después del 27 salían el pastel, letreros y decoración) primero se
        # BUSCAN tomas del vals y de baile entre todo lo de la fiesta: cada plano que no lo es se cambia por uno que sí
        ya = {p["item"]["ruta"] for p in piezas if p.get("item")}
        pos, nuevas = z0, []
        for p in piezas:
            antes_loca = pos + p["dur_f"] / 2.0 < loca_f
            ok = _es_vals(p) if antes_loca else _es_loca(p)
            if not ok and not p.get("dron_clave") and not p.get("final") and not p.get("heroe"):
                q = _tramo_de(plan, "vals" if antes_loca else "loca", p["dur_f"], ya)
                if q is not None:
                    ya.add(q["item"]["ruta"])
                    p = q
            nuevas.append(p)
            pos += nuevas[-1]["dur_f"]
        piezas = nuevas
    vals = [p for p in piezas if p.get("tipo") != "foto" and _es_vals(p)]
    resto = [p for p in piezas if p not in vals]
    loca = sorted([p for p in resto if _es_loca(p)], key=lambda p: p.get("orden") or 0)
    otras = [p for p in resto if p not in loca]
    hasta = loca_f - z0
    antes, tiempo = [], 0
    for p in sorted(vals, key=lambda p: p.get("orden") or 0) + otras:     # el vals; si falta, lo más tranquilo
        if tiempo >= hasta:
            break
        antes.append(p)
        tiempo += p["dur_f"]
    despues = loca + [p for p in otras + vals if p not in antes and p not in loca]
    if plan is not None and not vals and antes:
        antes = _fotos_sin_video(plan, antes)
    # (6-dic, MEDIDO con la canción de la persona: el orden del día dejaba juntos los dos planos de cada toma —en la boda
    # 14-nov la 048 cuatro veces seguida, en el XV 21-nov seis pares—; la persona: «los cortes tampoco») como en las
    # zonas: se separan y lo que no se pueda va en un plano seguido
    for parte in (antes, despues):
        Planificador.separar(parte, dos=plan is not None)
        if plan is not None:
            plan.fundidos = getattr(plan, "fundidos", 0) + plan._fundir_seguidas(parte)
            Planificador.separar(parte, atras=True)
    out = antes + despues
    # el corte justo en loca_f: el borde más cercano se mueve ahí
    pos, mejor = z0, None
    for k, p in enumerate(out[:-1]):
        pos += p["dur_f"]
        if mejor is None or abs(pos - loca_f) < abs(mejor[1] - loca_f):
            mejor = (k, pos)
    if mejor is not None and mejor[1] != loca_f:
        _mover_corte(out, mejor[0], loca_f - mejor[1], fps)
    if plan is not None and final_f and z1 and z0 < final_f < z1:
        out = _toma_final(out, z0, final_f, z1, plan)
    return out


# (3-dic, la persona: «el video de un minuto no es como un resumen, dejas fuera muchas tomas importantes») VISTO en el
# de 1 min del XV 21-nov: sin video del vals ni del brindis (solo fotos), antes del 27 salían gente comiendo y el salón
# vacío. Si el vals no tiene video, ese tramo lleva SUS fotos y las del brindis (la única excepción a «fotos solo en la
# intro»: sin ellas el momento no sale), cada una en el lugar de un plano (los cortes siguen en los golpes).
CORTO_FOTOS_CLAVE = (("vals", 3), ("primer baile", 3), ("brindis", 2))


def _fotos_sin_video(plan, antes):
    """Cambia planos del tramo del vals (antes del 27) por fotos de los momentos clave sin video, en orden."""
    fotos, ya = [], set(getattr(plan, "fotos_usadas", ()) or ())
    for clave, n in CORTO_FOTOS_CLAVE:
        r = plan.fotos_de_clave(clave, ("FIESTA",), n, ya)
        if r:
            fotos += [(clave, f) for f in r[0]]
            ya |= r[1]
    if not fotos:
        return antes
    fotos = fotos[:len(antes)]
    out = list(antes)
    for k, (clave, f) in enumerate(fotos):        # las fotos al final del tramo (justo antes del baile), en orden
        i = len(out) - len(fotos) + k
        out[i] = {"tipo": "foto", "item": f, "dur_f": out[i]["dur_f"], "orden": _hora(f), "momento": f.get("momento"),
                  "relleno": True, "bloque_clave": clave, "hash": int(f["dhash"], 16) if f.get("dhash") else None}
        plan.fotos_usadas.add(f["ruta"])
    print("  sin video del vals: antes del baile van %d fotos (%s)." % (
        len(fotos), ", ".join(sorted({c for c, _ in fotos}, key=lambda c: [x[0] for x in CORTO_FOTOS_CLAVE].index(c)))))
    return out


def _hacer_sitio(piezas, sobra, igual=None):
    """(6-dic, VISTO en la hoja de 1 min de la boda 14-nov: la fiesta eran 8 planos de letreros y mesas, y el pastel y
    el baile, que por la hora van al final, eran justo lo que salía para hacerle sitio al plano final) Lo que no cabe
    antes del final (`sobra` cuadros) sale primero de la DECORACIÓN: la segunda vez de una misma toma y después la
    demás (quedan DECO_FINAL_MIN); nunca saca más de lo que sobra. Devuelve otra lista (no toca la que recibe).
    igual (7-dic, VISTO en el de 3 min de la boda 14-nov: salió el letrero que separaba las letras LOVE de la 043 y de la
    044, dos tomas que se ven como el mismo plano, y quedaron con uno en medio): dos planos que se ven iguales
    (Planificador.se_ven_iguales) cuentan como la misma toma para «la segunda vez» y no se dejan seguidas ni con uno en
    medio."""
    if sobra <= 0:
        return list(piezas)
    deco = [p for p in piezas if p.get("tipo") == "video" and not p.get("dron_clave")
            and _es_decoracion(p.get("item") or {})]
    veces = {id(p): sum(1 for q in deco if q["item"] is p["item"] or (igual is not None and igual(p, q))) for p in deco}
    fuera = set()

    def junta_iguales(p):
        """(6-dic, VISTO en el de 3 min de la boda 14-nov: salió la segunda 050 y quedaron seguidas la 084 en 9,5 y en
        18,9) Sacarla dejaría seguidas dos de la misma toma."""
        k = next(i for i, q in enumerate(piezas) if q is p)
        antes = [q for q in reversed(piezas[:k]) if id(q) not in fuera][:2]
        despues = [q for q in piezas[k + 1:] if id(q) not in fuera][:2]
        if antes and despues and antes[0].get("tipo") != "foto" and antes[0].get("item") is despues[0].get("item"):
            return True
        # (7-dic) ni dos que se ven como el mismo plano: seguidas o con uno en medio
        return igual is not None and any(igual(a, b) for i, a in enumerate(antes) for j, b in enumerate(despues)
                                         if i + j <= 1)
    for repetidas, junto_ok in ((True, False), (False, False), (False, True)):
        for p in reversed(deco):
            if id(p) in fuera or p["dur_f"] > sobra or len(deco) - len(fuera) <= DECO_FINAL_MIN or \
                    (repetidas and veces[id(p)] < 2) or (not junto_ok and junta_iguales(p)):
                continue
            fuera.add(id(p))
            for q in deco:                       # la otra vez de esa toma (o de lo que se ve igual) ya no se repite
                if q["item"] is p["item"] or (igual is not None and igual(p, q)):
                    veces[id(q)] -= 1
            sobra -= p["dur_f"]
    return [p for p in piezas if id(p) not in fuera]


FIJAS_AL_FINAL = ("sincro", "en_vivo", "multicam", "rampa", "heroe", "final", "dron_clave", "cobertura", "reaccion",
                  "toma_final")


def _absorber_antes_final(out, q, plan):
    """(6-dic, VISTO en el de 1 min de la boda civil CC: antes del final la 017 en su segundo 55,5 y el final de esa
    misma toma desde el 49,7: un corte a la misma toma, hacia atras; la persona: «los cortes tampoco») El plano de
    antes es de la misma toma que la final: la final empieza antes y lo absorbe (si ese tramo de la toma es bueno y
    no se uso) o, si no, el plano anterior a ese dura mas. Si nada se puede, queda como estaba. True si lo quito."""
    fps = float(plan.fps)
    p = out[-1]
    d = p["dur_f"]

    def tramo(pz):
        return (round(pz["ini"], 3), round(pz["ini"] + pz["dur_f"] / fps, 3))

    def libre(pz, a, b):
        """[a, b] de la toma de pz es bueno y no lo usa otro plano (ni pz ni p cuentan)."""
        propios = {tramo(pz), tramo(p)}
        otros = [w for w in plan.usados.get(pz["item"]["ruta"], []) if (round(w[0], 3), round(w[1], 3)) not in propios]
        return a >= 0 and any(x0 <= a + 1e-6 and b <= x1 + 1e-6 for x0, x1 in restar(plan.utiles(pz["item"]), otros))

    def cambiar(pz, ini, dur_f):
        """pz pasa a [ini, ini + dur_f] y p sale: lo usado de sus tomas, al dia."""
        for x in (pz, p):
            us = plan.usados.get(x["item"]["ruta"]) or []
            t = tramo(x)
            k = next((k for k, w in enumerate(us) if (round(w[0], 3), round(w[1], 3)) == t), None)
            if k is not None:
                us.pop(k)
        pz["ini"], pz["dur_f"] = ini, dur_f
        plan.usados.setdefault(pz["item"]["ruta"], []).append((ini, ini + dur_f / fps))
        out.pop()
        return True

    a = q["ini"] - d / fps
    if libre(q, a, q["ini"] + q["dur_f"] / fps):          # la final empieza antes
        return cambiar(q, a, q["dur_f"] + d)
    if len(out) >= 2:                             # o el de antes dura mas (no un plano que va en su instante)
        r = out[-2]
        if r.get("tipo") != "foto" and r.get("item") is not q["item"] and not any(r.get(c) for c in FIJAS_AL_FINAL) \
                and libre(r, r["ini"], r["ini"] + (r["dur_f"] + d) / fps):
            return cambiar(r, r["ini"], r["dur_f"] + d)
    return False


def _apartar_de_final(out, q):
    """(7-dic, VISTO en el de 1 min de la boda 14-nov: la 084 justo antes de la final 084 y sin tramo libre para que la
    final la absorba ni para alargar el de antes) El plano de antes de la final es de su misma toma: cambia de lugar con
    el anterior si ninguno va en su instante (FIJAS_AL_FINAL) ni es de un bloque de fotos y no junta otro par. True si
    los cambio."""
    if len(out) < 2 or out[-1].get("tipo") == "foto" or out[-1].get("item") is not q.get("item"):
        return False
    p, r = out[-1], out[-2]
    if r.get("item") is q.get("item") or any(x.get(c) for x in (p, r) for c in FIJAS_AL_FINAL) or \
            p.get("bloque_clave") or r.get("bloque_clave"):
        return False
    if len(out) >= 3 and Planificador._parecidas(out[-3], p):
        return False
    out[-2], out[-1] = p, r
    return True


# (16-dic, mejoras 1641, 1644 y 1613 de las 1000, «el oficio del editor») el final desacelera, cada capítulo tiene
# entrada y un paso del día no se corta antes de su remate. Solo se quitan o se corren cortes: los que quedan siguen en
# su golpe, y ningún plano pide un trozo de su toma que sea malo o que ya use otro plano
RITARDANDO_S = ((60, 5.0), (180, 8.0))       # (seg del video, segundos antes del plano final); más largos: 10 s
RITARDANDO_RAZON = 0.85                      # un plano que dura menos que esto por el de antes acelera
RITARDANDO_MAX_S = ((60, 3.0), (180, 4.5))   # el plano que se alarga no pasa de esto (más largos: 10 s)
RITARDANDO_QUEDAN = 2                        # el capítulo conserva al menos 2 planos además del final
ENTRADA_MIN_S = ((60, 1.5), (180, 2.5))      # el primer plano de un capítulo sin compases medidos; más largos: 4 s
ENTRADA_COMPASES = ((180, 1),)               # con compases medidos: 1 en 1 y 3 min; 2 en 15/30
ENTRADA_MAX_X = 2.5                          # al juntar el segundo plano, el primero no pasa de esto × el mínimo
REMATE_S = 1.0                               # (1613) lo que se ve del paso después de la última vez que CLIP lo vio
REMATE_JUNTOS_S = 2.5                        # dos vistas del mismo paso a menos de esto son la misma acción
REMATE_MOVER_MAX_S = 3.0                     # el plano se corre como mucho esto en su toma (no cambia de momento)
REMATE_PLANO_MIN_S = 2.0                     # un plano de ráfaga (más corto) no cuenta una acción: no se corre
ACCIONES_REMATE = {"IGLESIA": ("anillos", "arras", "lazo", "beso", "firma"),
                   "FIESTA": ("ramo", "pastel", "brindis", "liga", "beso", "velas")}
FIJAS_RITMO = ("sincro", "habla", "en_vivo", "multicam", "rampa", "cortes_vivo", "reaccion", "cobertura", "bloque_clave",
               "dron_clave", "intro", "ini_exacto")


def _por_largo(tabla, seg, resto):
    for tope, x in tabla:
        if seg <= tope:
            return x
    return resto


def _fuente(p, fps):
    """(a, b) de la toma que enseña el plano p, con su velocidad."""
    a = float(p.get("ini") or 0.0)
    return a, a + p["dur_f"] / float(fps) * float(p.get("vel") or 1.0)


def _es_propio(w, pa, pb):
    return min(w[1], pb) - max(w[0], pa) > 0.5 * max(1e-6, min(w[1] - w[0], pb - pa))


def _tramo_libre(plan, p, a, b, fps):
    """[a, b] de la toma del plano p es bueno (utiles) y no lo usa OTRO plano (el uso del propio p no cuenta)."""
    it = p.get("item") or {}
    if p.get("tipo") == "foto" or not it.get("ruta"):
        return False
    if a < 0.0 or b > float(it.get("dur") or 0.0) - 0.15:
        return False
    pa, pb = _fuente(p, fps)
    otros = [w for w in plan.usados.get(it["ruta"], []) if not _es_propio(w, pa, pb)]
    return any(x0 <= a + 1e-6 and b <= x1 + 1e-6 for x0, x1 in restar(plan.utiles(it), otros))


def _mover_uso(plan, p, a, b, fps):
    """El tramo que usa el plano p pasa a ser [a, b] (plan.usados al día; p['ini'] lo cambia quien llama)."""
    r = (p.get("item") or {}).get("ruta")
    if p.get("tipo") == "foto" or not r:
        return
    pa, pb = _fuente(p, fps)
    us = plan.usados.setdefault(r, [])
    k = next((k for k, w in enumerate(us) if _es_propio(w, pa, pb)), None)
    if k is not None:
        us.pop(k)
    us.append((a, b))


def _quitar_uso(plan, p, fps):
    """El plano p ya no va: su toma recupera ese uso y esos segundos."""
    r = (p.get("item") or {}).get("ruta")
    if p.get("tipo") == "foto" or not r:
        return
    pa, pb = _fuente(p, fps)
    us = plan.usados.get(r) or []
    k = next((k for k, w in enumerate(us) if _es_propio(w, pa, pb)), None)
    if k is not None:
        us.pop(k)
        if plan.usos.get(r, 0) > 0:
            plan.usos[r] -= 1


def _alargar_en_su_toma(plan, p, mas_f, fps):
    """El plano p dura mas_f cuadros más siguiendo en su toma (hacia delante o, si no, empezando antes). True si pudo."""
    if p.get("tipo") == "foto" or any(p.get(c) for c in FIJAS_RITMO):
        return False
    a, b = _fuente(p, fps)
    extra = mas_f / float(fps) * float(p.get("vel") or 1.0)
    # el tramo nuevo contiene al de antes: primero sigue hacia delante, luego empieza cada vez un poco antes
    pasos = max(1, int(math.ceil(extra / 0.25)))
    for na in [a] + [a - extra * j / float(pasos) for j in range(1, pasos + 1)]:
        nb = na + (b - a) + extra
        if _tramo_libre(plan, p, na, nb, fps):
            _mover_uso(plan, p, na, nb, fps)
            p["ini"] = round(na, 3)
            p["dur_f"] += mas_f
            return True
    return False


def _es_final(p):
    return bool(p.get("heroe") or p.get("toma_final") or p.get("final"))


def _juntarian_iguales(plan, a, b):
    """Quitar el plano de en medio dejaría juntos a y b, que son la misma toma o se ven como el mismo plano."""
    if a.get("tipo") == "foto" or b.get("tipo") == "foto":
        return a.get("item") is b.get("item")
    try:
        return Planificador._parecidas(a, b) or plan.se_ven_iguales(a, b)
    except Exception:
        return a.get("item") is b.get("item")


def ritardando(piezas, plan, fps, seg):
    """(16-dic, mejora 1641 de las 1000: «el final desacelera») En los últimos RITARDANDO_S antes del plano final
    ningún plano dura menos que el de antes: el que acelera se junta con el de antes (que sigue en su toma) o con el de
    después (que empieza antes en la suya, también la toma final). Se quita un corte; los demás siguen en su golpe.
    Devuelve cuántos cortes quitó."""
    if len(piezas) < 3 or not _es_final(piezas[-1]):
        return 0
    ventana = int(_por_largo(RITARDANDO_S, seg, 10.0) * fps)
    quitados, probados = 0, set()
    while True:
        desde = sum(p["dur_f"] for p in piezas[:-1]) - ventana
        pos, cand = 0, []
        for k, p in enumerate(piezas[:-1]):
            if k > 0 and pos + p["dur_f"] > desde and id(p) not in probados and p.get("tipo") != "foto" \
                    and p["dur_f"] < piezas[k - 1]["dur_f"] * RITARDANDO_RAZON:
                cand.append(k)
            pos += p["dur_f"]
        if not cand:
            return quitados
        k = min(cand, key=lambda i: piezas[i]["dur_f"])
        p = piezas[k]
        probados.add(id(p))
        # (VISTO en el de 3 min: la fiesta quedaba en 2 planos y un cartel de decoración de 6,3 s) el capítulo no se
        # queda sin planos, no se pierde un paso del día que solo ese plano muestra y no se alarga decoración
        if len(piezas) - 1 <= RITARDANDO_QUEDAN or any(p.get(c) for c in FIJAS_RITMO) or \
                _juntarian_iguales(plan, piezas[k - 1], piezas[k + 1]) or _paso_unico(plan, piezas, k, fps):
            continue
        for q in (piezas[k - 1], piezas[k + 1]):
            if q.get("item") is p.get("item") and q.get("tipo") != "foto":
                continue                         # sería otro trozo de la misma toma: no se junta
            if q["dur_f"] + p["dur_f"] > _por_largo(RITARDANDO_MAX_S, seg, 10.0) * fps and not _es_final(q):
                continue
            if _es_decoracion(q.get("item") or {}):
                continue
            if _alargar_en_su_toma(plan, q, p["dur_f"], fps):
                _quitar_uso(plan, p, fps)
                del piezas[k]
                quitados += 1
                break


DROP_HASTA_S = 180          # (mejora 1633) solo en 1 y 3 min: en 15/30 mandan los momentos en vivo
DROP_MOVER = 0.5           # el corte más cercano se corre a la subida si está a medio compás o menos
DROP_SOSTENER = 0.9        # antes de la subida, el último plano dura al menos esto de un compás (sin cortes)
DROP_PLANO_MAX = 2.2       # y no pasa de esto en compases


def _fijo(p):
    return p.get("tipo") == "foto" or _es_final(p) or any(p.get(c) for c in FIJAS_RITMO)


def sostener_drop(zonas, plan, fps, subidas, compases):
    """(16-dic, mejora 1633 de las 1000: «sostener antes del drop») En la subida fuerte de la canción (musica_ia
    «subida», ritmo.ULTIMO["subidas"]) cae un corte —el más cercano se corre ahí si está a medio compás o menos— y el
    plano que llega a ella se sostiene casi un compás sin cortes: se junta con el de antes, que sigue en su toma. Tensión
    y descarga. Los planos fijos (en vivo, voz, el final...) no se tocan. Devuelve cuántas subidas quedaron así."""
    if not subidas:
        return 0
    pasos = sorted(b - a for a, b in zip(compases or (), list(compases or ())[1:]) if b > a)
    c_len = pasos[len(pasos) // 2] if pasos else int(2.0 * fps)
    hechos = 0
    for S in subidas:
        for nombre, z0, z1, ps in zonas:
            if nombre not in ZONAS or not z0 < S < z1 or len(ps) < 3:
                continue
            pos = [z0]
            for p in ps:
                pos.append(pos[-1] + p["dur_f"])
            k = min(range(1, len(ps)), key=lambda i: abs(pos[i] - S))
            A, B = ps[k - 1], ps[k]
            delta = int(S - pos[k])
            if _fijo(A) or _fijo(B) or abs(delta) > DROP_MOVER * c_len:
                break
            cambio = delta != 0
            if delta > 0:                        # el corte va más tarde: A sigue en su toma, B empieza más tarde
                if B["dur_f"] - delta < max(int(1.0 * fps), B["dur_f"] // 2) or \
                        not _alargar_en_su_toma(plan, A, delta, fps):
                    break
                qa, qb = _fuente(B, fps)
                nqa = qa + delta / float(fps) * float(B.get("vel") or 1.0)
                _mover_uso(plan, B, nqa, qb, fps)
                B["ini"] = round(nqa, 3)
                B["dur_f"] -= delta
            elif delta < 0:                      # el corte va antes: A acaba antes, B empieza antes
                d = -delta
                if A["dur_f"] - d < int(1.0 * fps) or not _alargar_en_su_toma(plan, B, d, fps):
                    break
                qa, qb = _fuente(A, fps)
                _mover_uso(plan, A, qa, qb - d / float(fps) * float(A.get("vel") or 1.0), fps)
                A["dur_f"] -= d
            # sostener: el plano que llega a la subida empieza casi un compás antes
            while k >= 2:
                P, Q = ps[k - 1], ps[k - 2]
                if P["dur_f"] >= DROP_SOSTENER * c_len or _fijo(P) or _fijo(Q) or \
                        P["dur_f"] + Q["dur_f"] > DROP_PLANO_MAX * c_len or _es_decoracion(P.get("item") or {}) or \
                        (k >= 3 and _juntarian_iguales(plan, ps[k - 3], P)) or _paso_unico(plan, ps, k - 2, fps) or \
                        not _alargar_en_su_toma(plan, P, Q["dur_f"], fps):
                    break
                _quitar_uso(plan, Q, fps)
                del ps[k - 2]
                k -= 1
                cambio = True
            hechos += 1 if cambio else 0         # la que ya caía en un corte y sin cortes antes no cuenta
            break
    return hechos


def _paso_unico(plan, piezas, k, fps):
    """True si el plano k muestra un paso del día (CLIP seguro) que ningún otro plano del capítulo muestra."""
    def pasos(p):
        it = p.get("item") or {}
        if p.get("tipo") == "foto" or not it.get("ruta"):
            return set()
        a, b = _fuente(p, fps)
        try:
            return {c for t, c in plan._claves_seguras(it) if a <= t <= b}
        except Exception:
            return set()
    suyos = pasos(piezas[k])
    if not suyos:
        return False
    otros = set()
    for j, q in enumerate(piezas):
        if j != k:
            otros |= pasos(q)
    return bool(suyos - otros)


def entrada_de_capitulo(piezas, plan, fps, seg, z0, z1, golpes=None, compases=()):
    """(16-dic, mejora 1644 de las 1000: «el primer plano de cada capítulo, dos compases como mínimo») Ningún capítulo
    abre con un plano de un golpe: el primero dura al menos 1 compás en 1 y 3 min y 2 en 15/30 (sin compases medidos,
    ENTRADA_MIN_S). El corte se corre al primer golpe desde ahí (el segundo plano empieza más tarde en su toma) o, si el
    segundo plano es corto, el primero lo absorbe. True si cambió."""
    if len(piezas) < 3:
        return False
    p, q = piezas[0], piezas[1]
    if p.get("tipo") == "foto" or q.get("tipo") == "foto" or _es_final(q) or \
            any(p.get(c) or q.get(c) for c in FIJAS_RITMO):
        return False
    minimo = int(_por_largo(ENTRADA_MIN_S, seg, 4.0) * fps)
    cs = sorted(c for c in (compases or ()) if z0 <= c <= z1)
    if len(cs) >= 3:
        pasos = sorted(b - a for a, b in zip(cs, cs[1:]))
        minimo = int(pasos[len(pasos) // 2] * _por_largo(ENTRADA_COMPASES, seg, 2) * 0.9)
    if p["dur_f"] >= minimo:
        return False
    corte = z0 + minimo
    g = next((g for g in (golpes or ()) if corte <= g < z0 + p["dur_f"] + q["dur_f"]), None)
    delta = (g if g is not None else corte) - (z0 + p["dur_f"])
    if q["dur_f"] - delta >= max(int(1.0 * fps), q["dur_f"] // 2):
        if _alargar_en_su_toma(plan, p, delta, fps):        # el segundo empieza más tarde en su toma
            qa, qb = _fuente(q, fps)
            nqa = qa + delta / float(fps) * float(q.get("vel") or 1.0)
            _mover_uso(plan, q, nqa, qb, fps)
            q["ini"] = round(nqa, 3)
            q["dur_f"] -= delta
            return True
    if p["dur_f"] + q["dur_f"] <= ENTRADA_MAX_X * minimo and q.get("item") is not p.get("item") and \
            not _juntarian_iguales(plan, p, piezas[2]) and not _paso_unico(plan, piezas, 1, fps):
        d_q = q["dur_f"]
        if _alargar_en_su_toma(plan, p, d_q, fps):
            _quitar_uso(plan, q, fps)
            del piezas[1]
            return True
    return False


def _vistas_de(it, momento):
    """[(segundo, paso)] de los pasos con remate (ACCIONES_REMATE de su momento) que CLIP vio en la toma."""
    acc = ACCIONES_REMATE.get(momento) or ()
    out = []
    for c in (it.get("ia_tomas") or {}).get("clave") or []:
        try:
            t, k = float(c[0] or 0.0), str(c[1]).lower()
        except (TypeError, ValueError, IndexError):
            continue
        if k in acc:
            out.append((t, k))
    return sorted(out)


def con_remate(zonas, plan, fps):
    """(16-dic, mejora 1613 de las 1000: «acciones con desenlace») Un plano que enseña un paso del día con remate (el
    ramo, el pastel, el brindis, la liga, el beso, los anillos...) no se corta antes de que acabe: si CLIP lo sigue
    viendo después del final del plano, el plano se corre en su toma (mismo largo, mismos cortes) hasta REMATE_S después
    de la última vez que se ve, sin dejar fuera la vista que tenía. Devuelve cuántos planos corrió."""
    n = 0
    for nombre, _z0, _z1, piezas in zonas:
        if nombre not in ZONAS:                  # el resumen del principio devuelve lo que usa: no se toca
            continue
        for p in piezas:
            it = p.get("item") or {}
            if p.get("tipo") == "foto" or not it.get("ruta") or _es_final(p) or any(p.get(c) for c in FIJAS_RITMO) \
                    or p["dur_f"] < REMATE_PLANO_MIN_S * fps:
                continue
            vistas = _vistas_de(it, it.get("momento") or nombre)
            if not vistas:
                continue
            a, b = _fuente(p, fps)
            dentro = [(t, k) for t, k in vistas if a - 0.5 <= t <= b + 0.5]
            if not dentro:
                continue
            t0, k0 = dentro[-1]
            ultima = t0
            for t, k in vistas:                  # la acción: las vistas seguidas del mismo paso
                if k == k0 and t >= ultima and t - ultima <= REMATE_JUNTOS_S:
                    ultima = t
            mover = min(ultima + REMATE_S, float(it.get("dur") or 0.0) - 0.2, b + REMATE_MOVER_MAX_S) - b
            # corrido, el plano sigue enseñando el paso (alguna vista dentro)
            if mover <= 0.25 or not any(k == k0 and a + mover - 0.5 <= t <= b + mover + 0.5 for t, k in vistas) \
                    or not _tramo_libre(plan, p, a + mover, b + mover, fps):
                continue
            _mover_uso(plan, p, a + mover, b + mover, fps)
            p["ini"] = round(a + mover, 3)
            n += 1
    return n


CIERRE_EMO = 0.5             # (mejora 1608) la emoción de cara (HSEmotion, ia_tomas) desde la que un capítulo cierra «en una mirada»
CIERRE_MEJORA = 0.15         # lo que tiene que subir para correr el plano
CIERRE_MOVER_S = 4.0         # el último plano se corre como mucho esto en su toma (mismo momento, mismo orden del día)
CIERRE_PUNTAJE = 0.9         # y no baja de esta parte de su puntaje (nitidez, luz, lo que vio la IA)


def _mirada_en(it, a, b):
    """(mejora 1608) La emoción de cara más alta (0-1) que se ve en [a, b] de la toma, con gente en cuadro y un poco
    más si es la festejada (ia_tomas: emo, gente y festejada cada `paso` s). None si no se sabe."""
    t = it.get("ia_tomas") or {}
    emo, paso = t.get("emo") or [], float(t.get("paso") or 0.0)
    if not emo or paso <= 0:
        return None
    gente, fest = t.get("gente") or [], t.get("festejada") or []
    mejor = 0.0
    for i in range(max(0, int(math.ceil(a / paso))), min(len(emo), int(b / paso) + 1)):
        e = emo[i] if isinstance(emo[i], (int, float)) else 0.0
        g = gente[i] if i < len(gente) and isinstance(gente[i], (int, float)) else 1.0
        f = fest[i] if i < len(fest) and isinstance(fest[i], (int, float)) else 0.0
        if g >= 0.5:
            mejor = max(mejor, e * (0.75 + 0.25 * f))
    return mejor


SALIR_PICO = 0.4              # (1628) el plano enseña un momento: su cara con emoción llega a esto...
SALIR_CAIDA = 0.5             # ...y en su último segundo cae a menos de esta parte (se voltea, sale de cuadro)
SALIR_MOVER_S = 4.0           # el plano se corre antes en su toma como mucho esto (mismo largo, mismos cortes; la
#                               emoción de cara va cada 2 s: con menos casi nunca alcanza la medida de antes)
SALIR_PLANO_MIN_S = 3.0       # solo planos de al menos esto (en los cortos no da tiempo a deshacerse)


def _se_deshace(it, a, b):
    """(mejora 1628) (pico, final) de la emoción de cara de [a, b] de la toma: el pico antes del último 1,5 s y lo que
    queda en su último segundo (el paso de ia_tomas, 2 s, se mira con el que cae más cerca). None si no se sabe."""
    t = it.get("ia_tomas") or {}
    paso = float(t.get("paso") or 0.0)
    if not t.get("emo") or paso <= 0 or b - a < SALIR_PLANO_MIN_S:
        return None
    pico = _mirada_en(it, a, b - 1.5)
    fin_a = b - max(1.0, 0.75 * paso)
    if pico is None or int(math.ceil(fin_a / paso)) > int((b - 0.1) / paso):
        return None                              # ninguna medida en el final: no se sabe
    return pico, _mirada_en(it, fin_a, b - 0.1) or 0.0


def salir_a_tiempo(zonas, plan, fps):
    """(16-dic, mejora 1628 de las 1000: «salir cuando el momento se deshace») Un plano cuya cara con emoción (una
    sonrisa, una lágrima) se deshace en su último segundo —se voltea, se tapa, sale de cuadro— se corre ANTES en su toma
    (mismo largo, mismos cortes, sin pisar otro plano ni salir de lo bueno) para cortar mientras el momento sigue vivo.
    El último plano de cada capítulo lo arregla cierre_en_mirada (1608). Devuelve cuántos planos corrió."""
    n = 0
    ventana = _modulo("nota_plan").ventana       # lo que SE VE (lo de 30 c/s en la línea de 24 va al 80 %, lo lento centrado)
    for nombre, _z0, _z1, piezas in zonas:
        if nombre not in ZONAS:
            continue
        for p in piezas[:-1]:
            it = p.get("item") or {}
            if p.get("tipo") != "video" or not it.get("ruta") or _es_final(p) or any(p.get(c) for c in FIJAS_RITMO) \
                    or p["dur_f"] < SALIR_PLANO_MIN_S * fps:
                continue
            a, b = _fuente(p, fps)
            va, vl = ventana(p, fps)
            m = _se_deshace(it, va, va + vl)
            if not m or m[0] < SALIR_PICO or m[1] >= SALIR_CAIDA * m[0]:
                continue
            largo, base = b - a, plan.puntaje(it, a, b - a)
            for k in range(1, int(SALIR_MOVER_S / 0.5) + 1):
                na = a - 0.5 * k
                m2 = _se_deshace(it, va - 0.5 * k, va - 0.5 * k + vl)
                if m2 and m2[1] >= SALIR_CAIDA * m[0] and _tramo_libre(plan, p, na, na + largo, fps) \
                        and plan.puntaje(it, na, largo) >= CIERRE_PUNTAJE * base:
                    _mover_uso(plan, p, na, na + largo, fps)
                    p["ini"] = round(na, 3)
                    n += 1
                    break
    return n


ORDEN_SALTO_S = 60.0          # (2010) volver atrás menos que esto no cuenta (relojes de cámaras distintas)


def _clave_de(p):
    """(2010) ¿El plano enseña un paso clave del día (el pastel, los anillos, el brindis...)?"""
    it = p.get("item") or {}
    c = ((it.get("ia") or {}).get("detalle") or {}).get("clave") or ""
    return bool(p.get("clave_vivo") or (c and c != "ninguno"))


def _saltos_atras(piezas):
    """(2010) Lo que la zona vuelve atrás en el tiempo, plano a plano: 1 por salto, 2 si el que llega es un paso clave;
    y 10 por cada corte a la MISMA toma seguida (MEDIDO: sin esto el de 30 min de datos_real juntaba 18 y bajaba a 76)."""
    rs = [(p.get("item") or {}).get("ruta") for p in piezas if p.get("tipo") != "foto"]
    n = 10 * sum(1 for a, b in zip(rs, rs[1:]) if a and a == b)
    antes = None
    for p in piezas:
        o = p.get("orden")
        if o is None or (p.get("item") or {}).get("reloj") == "dudoso":
            continue
        if antes is not None and (antes - o).total_seconds() > ORDEN_SALTO_S:
            n += 2 if _clave_de(p) else 1
        antes = o
    return n


def _cabe_en(plan, p, a, b, fuera):
    """(2010) [a, b] de la toma de p es bueno y libre sin contar los usos `fuera` [(a, b)] (los que se cambian)."""
    it = p.get("item") or {}
    if a < 0.0 or b > float(it.get("dur") or 0.0) - 0.15:
        return False
    otros = [w for w in plan.usados.get(it["ruta"], []) if not any(_es_propio(w, x, y) for x, y in fuera)]
    return any(x0 <= a + 1e-6 and b <= x1 + 1e-6 for x0, x1 in restar(plan.utiles(it), otros))


def orden_de_huecos(zonas, plan, fps):
    """(16-dic, mejora 2010, la persona: «plantea mejor el armado, un video súper profesional»; VISTO en el de 15 min de
    datos_real: el pastel, 20:16, salía después del show de las 20:32) Dentro de cada capítulo lo que pasó antes sale
    antes: se cambia el CONTENIDO de dos huecos (la toma y su parte, cada una con el largo del hueco al que va), no los
    huecos: los cortes y la música no se mueven. Nunca un momento en vivo, lo sincronizado, el final, lo cortado al
    ritmo de la fiesta ni lo fijo (FIJAS_RITMO); un paso clave fuera de orden pesa el doble. Solo si baja lo que la zona
    vuelve atrás y las dos partes caben en lo bueno de su toma sin pisar otro plano. Devuelve cuántos cambió."""
    n = 0
    for nombre, _z0, _z1, piezas in zonas:
        if nombre not in ZONAS:
            continue
        mov = [k for k, p in enumerate(piezas)
               if p.get("tipo") in ("video", "foto") and (p.get("item") or {}).get("ruta") and p.get("orden") is not None
               and (p.get("item") or {}).get("reloj") != "dudoso" and not _es_final(p) and not p.get("fiesta_ritmo")
               and not p.get("clave_vivo") and not any(p.get(c) for c in FIJAS_RITMO if c != "cobertura")]
        for _vuelta in range(len(mov) * 2):
            base, mejor = _saltos_atras(piezas), None
            if not base:
                break
            for x, i in enumerate(mov):
                for j in mov[x + 1:]:
                    p, q = piezas[i], piezas[j]
                    if (p["orden"] - q["orden"]).total_seconds() <= ORDEN_SALTO_S:
                        continue
                    nuevo = _cambio_de_hueco(plan, p, q, fps)
                    if nuevo is None:
                        continue
                    prueba = list(piezas)
                    prueba[i], prueba[j] = nuevo
                    s_n = _saltos_atras(prueba)
                    if s_n < base and (mejor is None or s_n < mejor[0]):
                        mejor = (s_n, i, j, nuevo)
            if mejor is None:
                break
            _s, i, j, (np_i, np_j) = mejor
            for viejo in (piezas[i], piezas[j]):    # fuera los usos viejos de los dos...
                if viejo.get("tipo") != "foto":
                    us = plan.usados.setdefault(viejo["item"]["ruta"], [])
                    va, vb = _fuente(viejo, fps)
                    k = next((k for k, w in enumerate(us) if _es_propio(w, va, vb)), None)
                    if k is not None:
                        us.pop(k)
            for k, nuevo_p in ((i, np_i), (j, np_j)):    # ...y los nuevos (el mismo objeto de hueco: otros lo apuntan)
                if nuevo_p.get("tipo") != "foto":
                    plan.usados.setdefault(nuevo_p["item"]["ruta"], []).append(_fuente(nuevo_p, fps))
                piezas[k].clear()
                piezas[k].update(nuevo_p)
            n += 1
    return n


def _cambio_de_hueco(plan, p, q, fps):
    """(2010) (lo que queda en el hueco de p, lo que queda en el de q): el contenido de q con el largo del hueco de p y al
    revés; None si alguna parte no cabe en lo bueno de su toma."""
    fuera = [_fuente(x, fps) for x in (p, q) if x.get("tipo") != "foto"]
    out = []
    for hueco, cont in ((p, q), (q, p)):
        nuevo = {k: v for k, v in cont.items() if k != "dur_f"}
        nuevo["dur_f"] = hueco["dur_f"]
        if cont.get("tipo") != "foto":
            a0 = float(cont.get("ini") or 0.0)
            l_viejo, l = cont["dur_f"] / float(fps), hueco["dur_f"] / float(fps)
            sobra = max(0.0, l - l_viejo)        # desde donde empezaba, terminando donde terminaba o entre medio
            for a in [a0, a0 + l_viejo - l] + [a0 - 0.5 * k for k in range(1, int(sobra / 0.5) + 1)]:
                if _cabe_en(plan, cont, a, a + l, fuera):
                    break
            else:
                return None
            nuevo["ini"] = round(a, 3)
            nuevo["orden"] = _hora(cont["item"], a)
        out.append(nuevo)
    a, b = out
    if a.get("tipo") != "foto" and b.get("tipo") != "foto" and a["item"].get("ruta") == b["item"].get("ruta"):
        (x0, x1), (y0, y1) = _fuente(a, fps), _fuente(b, fps)
        if min(x1, y1) - max(x0, y0) > 0.0:
            return None                          # la misma toma: las dos partes nuevas no se pisan
    return a, b


def orden_en_toma(zonas, plan, fps):
    """(16-dic, mejora 2008, la persona: «un video súper profesional para entregar») Dos planos de la MISMA toma en un
    capítulo van en el orden en que pasó: si el de después enseña una parte anterior de la toma (VISTO en el de 30 min de
    datos_real: la 009 del maquillaje en el segundo 11 y luego en el 1 —el maquillaje «se deshace»—), se cambian las
    partes entre los dos planos (cada uno con su largo; los cortes y la música no se mueven), si las dos caben en lo
    bueno de la toma sin pisar otro plano. Ni en vivo, ni lo sincronizado, ni el final. Devuelve cuántos cambió."""
    n = 0
    for nombre, _z0, _z1, piezas in zonas:
        if nombre not in ZONAS:
            continue
        por = {}
        for p in piezas:
            it = p.get("item") or {}
            if p.get("tipo") != "video" or not it.get("ruta") or _es_final(p) or any(p.get(c) for c in FIJAS_RITMO) \
                    or p.get("ini_exacto") or p.get("rampa") or p.get("en_vivo") or p.get("sincro"):
                continue
            por.setdefault(it["ruta"], []).append(p)
        for ruta, ps in por.items():
            for _vuelta in range(len(ps) * len(ps)):
                par = next(((p, q) for i, p in enumerate(ps) for q in ps[i + 1:]
                            if _fuente(q, fps)[0] < _fuente(p, fps)[0] - 0.5), None)
                if par is None:
                    break
                p, q = par
                (a1, b1), (a2, b2) = _fuente(p, fps), _fuente(q, fps)
                c2 = max(a1, a2 + (b1 - a1))      # el de después, justo tras el de antes si se pisarían
                n1, n2 = (a2, a2 + (b1 - a1)), (c2, c2 + (b2 - a2))
                us = plan.usados.setdefault(ruta, [])
                otros = [w for w in us if not _es_propio(w, a1, b1) and not _es_propio(w, a2, b2)]
                libre = restar(plan.utiles(p["item"]), otros)
                if n1[1] > n2[0] + 1e-6 or n2[1] > float(p["item"].get("dur") or 0.0) - 0.15 or not all(
                        any(x0 <= x + 1e-6 and y <= x1 + 1e-6 for x0, x1 in libre) for x, y in (n1, n2)):
                    ps.remove(q)                 # no cabe: ese par se queda como estaba
                    continue
                plan.usados[ruta] = otros + [n1, n2]
                p["ini"], q["ini"] = round(n1[0], 3), round(n2[0], 3)
                n += 1
    return n


def cierre_en_mirada(zonas, plan, fps):
    """(16-dic, mejora 1608 de las 1000: «cerrar cada capítulo en una mirada») El último plano de cada capítulo (no el
    final del video) se corre en su toma, con su mismo largo y sus cortes, para que sus últimos 2 s enseñen la cara con
    más emoción que haya cerca (una lágrima, una sonrisa) y no un plano de paso; sin salir del trozo bueno ni pisar otro
    plano. Devuelve cuántos capítulos cambió."""
    n = 0
    for nombre, _z0, _z1, piezas in zonas:
        if nombre not in ZONAS or not piezas:
            continue
        p = piezas[-1]
        it = p.get("item") or {}
        if p.get("tipo") != "video" or _es_final(p) or any(p.get(c) for c in FIJAS_RITMO):
            continue
        a, b = _fuente(p, fps)
        ahora = _mirada_en(it, b - 2.0, b)
        if ahora is None:
            continue
        largo = b - a
        base = plan.puntaje(it, a, largo)
        mejor = None
        for k in range(1, int(CIERRE_MOVER_S / 0.5) + 1):
            for d in (-0.5 * k, 0.5 * k):
                na = a + d
                m = _mirada_en(it, na + largo - 2.0, na + largo) or 0.0
                if m < max(CIERRE_EMO, ahora + CIERRE_MEJORA) or (mejor and m <= mejor[0]):
                    continue
                if _tramo_libre(plan, p, na, na + largo, fps) and plan.puntaje(it, na, largo) >= CIERRE_PUNTAJE * base:
                    mejor = (m, na)
        if mejor:
            _mover_uso(plan, p, mejor[1], mejor[1] + largo, fps)
            p["ini"] = round(mejor[1], 3)
            n += 1
    return n


FINAL_VECINO_MAX_S = 4.0   # (mejora 2315) el vecino con gente que se queda con el tiempo del plano que sale, hasta esto


def _final_con_prioridad(piezas, z0, final_f, necesita, plan, evitar):
    """(mejora 2315, 16-dic, VISTO en DaVinci con el 1 min de la boda 14-nov: la única parte limpia de los novios en la
    fiesta —la 086 de 6,5 a 7,9 s; a los 7,9 s cruza el celular de un invitado— ya salía ANTES en ese mismo minuto a
    velocidad normal, así que el final no podía usarla —ni repetir segundos ni pasar de 2 usos— y cerraba en la mesa
    del pastel, la 087) El final manda: la parte limpia en lento (heroe firme) como si los planos de esta zona no
    estuvieran puestos; los de la zona que enseñan esos mismos segundos pasan a otra toma de la fiesta (sin pisar lo ya
    visto ni pasar de MAX_USOS_TOMA). Cambia `piezas` en su sitio y devuelve la pieza final, o None (todo como estaba)."""
    fps = float(plan.fps)
    zona, pos = [], z0
    for k, p in enumerate(piezas):
        if pos >= final_f:
            break
        if p.get("tipo") != "foto" and (p.get("item") or {}).get("ruta"):
            zona.append(k)
        pos += p["dur_f"]
    if not zona:
        return None
    usos0 = dict(plan.usos)
    for k in zona:                      # como si los planos de esta zona aún no estuvieran puestos
        r = piezas[k]["item"]["ruta"]
        plan.usos[r] = max(0, plan.usos.get(r, 0) - 1)
    try:
        h = (plan.heroe(necesita, momentos=("FIESTA",), con_caras=True, firme=True) or
             plan.heroe(necesita, momentos=("FIESTA",), prota=False, con_caras=True, firme=True))
    finally:
        plan.usos.clear()
        plan.usos.update(usos0)
    if h is None:
        return None
    r_h = h["item"]["ruta"]
    largo = necesita / fps
    medio = float(h["ini"]) + largo / 2.0          # colocar() centra lo que se ve en [ini, ini + largo]
    visto = (medio - largo * float(h.get("vel") or 1.0) / 2.0, medio + largo * float(h.get("vel") or 1.0) / 2.0)
    pisan = []
    for k in zona:
        p = piezas[k]
        if p["item"]["ruta"] != r_h:
            continue
        a = float(p.get("ini") or 0.0)
        b = a + p["dur_f"] / fps * float(p.get("vel") or 1.0)
        if a < visto[1] - 0.05 and b > visto[0] + 0.05:
            if any(p.get(c) for c in FIJAS_AL_FINAL) or p.get("bloque_clave") or p.get("trozo_k"):
                return None                 # ese plano va en su instante: no se toca
            pisan.append(k)
    if usos0.get(r_h, 0) - len(pisan) + 1 > MAX_USOS_TOMA:
        return None
    # lo que cambia en el plan, para dejarlo como estaba si algún plano no encuentra con qué cambiarse
    antes = ({r: list(u) for r, u in plan.usados.items()}, dict(plan.usos), len(plan.escenas), len(plan.puestos_clip),
             set(getattr(plan, "claves_zona", None) or ()))
    evitar2 = {r: list(u) for r, u in evitar.items()}
    evitar2.setdefault(r_h, []).append(visto)
    ya = {piezas[k]["item"]["ruta"] for k in zona if k not in pisan}
    nuevas, alargados = {}, []          # alargados: (plano, ini, dur_f) de antes, por si hay que volver atrás

    def alargar(j, d, atras, deco_ok, tope_s):
        """El plano j, vecino del que sale, se queda también con sus d cuadros (atras: empieza antes en su toma; si no,
        sigue después: los cortes de antes y de después no se mueven del golpe), si esos segundos de su toma son buenos
        y no salen ya en otro plano; deco_ok: aunque sea decoración sin gente; tope_s: sin pasar de ese largo. True si
        se pudo."""
        if j not in zona or j in pisan or j in nuevas:
            return False
        w = piezas[j]
        v = w.get("item") or {}
        if w.get("tipo") == "foto" or not v.get("ruta") or float(w.get("vel") or 1.0) != 1.0 or \
                any(w.get(c) for c in FIJAS_AL_FINAL) or w.get("bloque_clave") or w.get("trozo_k") or \
                (not deco_ok and _es_decoracion(v)) or (tope_s and (w["dur_f"] + d) / fps > tope_s):
            return False
        a = float(w.get("ini") or 0.0)
        b = a + w["dur_f"] / fps
        na, nb = (a - d / fps, b) if atras else (a, b + d / fps)
        us = plan.usados.get(v["ruta"]) or []
        propio = min(range(len(us)), key=lambda i: abs(us[i][0] - a), default=None)
        otros = [u for i, u in enumerate(us) if i != propio or abs(us[i][0] - a) >= 0.05]
        otros += [u for u in evitar2.get(v["ruta"]) or [] if not (abs(u[0] - a) < 0.05)]
        if na < 0 or not any(x0 <= na + 1e-6 and nb <= x1 + 1e-6 for x0, x1 in restar(plan.utiles(v), otros)):
            return False
        if propio is not None and abs(us[propio][0] - a) < 0.05:
            us[propio] = (na, nb)
        alargados.append((w, w.get("ini"), w["dur_f"]))
        w["ini"], w["dur_f"] = na, w["dur_f"] + d
        evitar2.setdefault(v["ruta"], []).append((na, nb))
        return True

    for k in pisan:
        p = piezas[k]
        plan.usos[r_h] = max(0, plan.usos.get(r_h, 0) - 1)
        a = float(p.get("ini") or 0.0)
        us = plan.usados.get(r_h) or []
        j = min(range(len(us)), key=lambda i: abs(us[i][0] - a), default=None)
        if j is not None and abs(us[j][0] - a) < 0.05:
            us.pop(j)
        q = (_tramo_de(plan, "loca", p["dur_f"], ya | {r_h}, evitar=evitar2) or
             _tramo_de(plan, "loca", p["dur_f"], {r_h}, evitar=evitar2) or
             _tramo_de(plan, "cualquiera", p["dur_f"], ya | {r_h}, evitar=evitar2) or
             _tramo_de(plan, "cualquiera", p["dur_f"], {r_h}, evitar=evitar2))
        if q is None and any(alargar(j, p["dur_f"], atras, deco_ok, tope_s)      # primero un vecino con gente
                             for deco_ok, tope_s in ((False, FINAL_VECINO_MAX_S), (True, None))
                             for j, atras in ((k - 1, False), (k + 1, True))):
            nuevas[k] = None                 # sale: su vecino se queda con su tiempo
            continue
        if q is None:
            for w, ini_w, dur_w in reversed(alargados):
                w["ini"], w["dur_f"] = ini_w, dur_w
            plan.usados.clear()
            plan.usados.update(antes[0])
            plan.usos.clear()
            plan.usos.update(antes[1])
            del plan.escenas[antes[2]:]
            del plan.puestos_clip[antes[3]:]
            if getattr(plan, "claves_zona", None) is not None:
                plan.claves_zona.clear()
                plan.claves_zona.update(antes[4])
            return None
        for c in ("_cap", "orden_dia"):
            if c in p:
                q[c] = p[c]
        ya.add(q["item"]["ruta"])
        r_q = q["item"]["ruta"]
        a_q = float(q["ini"])
        evitar2.setdefault(r_q, []).append((a_q, a_q + q["dur_f"] / fps))
        nuevas[k] = q
    for k in sorted(nuevas, reverse=True):
        if nuevas[k] is None:
            piezas.pop(k)
        else:
            piezas[k] = nuevas[k]
    plan.usos[r_h] = plan.usos.get(r_h, 0) + 1
    plan.usados.setdefault(r_h, []).append(visto)
    n_fuera = sum(1 for q in nuevas.values() if q is None)
    print("  la toma final: la parte limpia de %s (%.1f-%.1f s) va al final en lento; de antes, %d plano(s) que la "
          "enseñaban pasan a otra toma de la fiesta y %d sale(n) (su vecino dura más)." % (
              h["item"].get("nombre") or os.path.basename(r_h), visto[0], visto[1], len(pisan) - n_fuera, n_fuera))
    return h


def _toma_final(piezas, z0, final_f, z1, plan):
    """(2-dic) Desde final_f hasta z1 (el final del video) UNA sola toma entera de baile (o, si no hay, la mejor toma
    libre de la fiesta): los planos de antes se quedan hasta final_f y lo que pasaba de ahí sale."""
    necesita = z1 - final_f
    # (5-dic) lo que ya sale antes del final en este tramo: primero una toma que no salga; si no hay, otra parte de una
    # ya usada pero SIN pisar sus segundos ya vistos (VISTO en la boda 21-nov: la final volvía a pasar 3,4-9,9 s de la
    # toma 020 justo después de tres planos de esos mismos segundos); solo al final, como antes
    evitar, pos, previa = {}, z0, None
    for p in piezas:
        if pos >= final_f:
            break
        it = p.get("item") or {}
        if p.get("tipo") != "foto" and it.get("ruta"):
            ini = float(p.get("ini") or 0.0)
            evitar.setdefault(it["ruta"], []).append((ini, ini + p["dur_f"] / float(plan.fps) * float(p.get("vel") or 1.0)))
        previa = it.get("ruta") if p.get("tipo") != "foto" else None
        pos += p["dur_f"]
    ya = set(evitar)
    # (21-dic, VISTO con la prueba en seco al compilar la 1.9.133, boda 19-dic: el 1 min cerraba con la 033 —el primer
    # baile, lo más bonito— justo después de un plano de la MISMA 033: dos cortes seguidos a la misma toma) otra parte de
    # una toma ya usada vale, pero nunca la del plano de justo antes; solo el último recurso la admite
    no_previa = {previa} if previa else set()

    def cadena(**fl):
        # otra parte (libre) de una toma ya usada también vale: lo que importa es que sea baile y entera
        fl["cierre"] = True                      # (mejora 2384) es la que cierra el video: el momento más bonito
        return _tramo_de(plan, "loca", necesita, ya, **fl) or _tramo_de(plan, "loca", necesita, no_previa, evitar=evitar, **fl) \
            or _tramo_de(plan, "loca", necesita, no_previa, sin_tope=True, evitar=evitar, **fl) \
            or _tramo_de(plan, "loca", necesita, no_previa, **fl) \
            or _tramo_de(plan, "loca", necesita, no_previa, sin_tope=True, **fl) \
            or _tramo_de(plan, "cualquiera", necesita, no_previa, sin_tope=True, evitar=evitar, **fl) \
            or _tramo_de(plan, "cualquiera", necesita, no_previa, sin_tope=True, **fl) \
            or _tramo_de(plan, "loca", necesita, set(), sin_tope=True, **fl) \
            or _tramo_de(plan, "cualquiera", necesita, set(), sin_tope=True, **fl) \
            or _tramo_de(plan, "cualquiera", necesita, set(), minimo=0.0, sin_tope=True, **fl)
    q = None
    if _mejora(2314):
        # (mejora 2314, 16-dic, VISTO en DaVinci con el 1 min de la boda 14-nov: cerraba 5,8 s en la mesa del pastel —la
        # 087, decoración sin gente— porque la fiesta no tenía 5,8 s seguidos de baile limpios: la 086 tiene el celular
        # de un invitado en 7,9-8,4 s y la 085 tiembla) primero una toma con gente y sin nada delante; si no hay, la parte
        # limpia de la mejor toma con caras, más lenta y con Speed Warp (heroe firme, como el final del 3 min, que en
        # DaVinci salió bien: la 086 6,5-7,9 s sin el celular); la decoración solo si no queda otra
        q = cadena(final_limpia=True)
        if q is None:
            q = (plan.heroe(necesita, momentos=("FIESTA",), evitar=evitar, con_caras=True, firme=True) or
                 plan.heroe(necesita, momentos=("FIESTA",), prota=False, evitar=evitar, con_caras=True, firme=True))
            if q is not None:
                print("  la toma final: ninguna de la fiesta tiene %.1f s seguidos limpios: va la parte limpia en lento."
                      % (necesita / float(plan.fps)))
        if q is None and _mejora(2315):
            q = _final_con_prioridad(piezas, z0, final_f, necesita, plan, evitar)
    q = q or cadena()
    if q is None:
        largos = sorted(((b - a, v.get("nombre")) for v in plan.vids if v.get("momento") == "FIESTA"
                         for a, b in plan.libres(v, ["FIESTA"])), reverse=True)[:3]
        print("  la toma final: ninguna toma de la fiesta tiene %.1f s seguidos buenos (las más largas: %s)" % (
            necesita / float(plan.fps), ", ".join("%s %.1f s" % (n, l) for l, n in largos)))
        return piezas
    piezas = _hacer_sitio(piezas, sum(p["dur_f"] for p in piezas) - (final_f - z0), plan.se_ven_iguales)
    out, pos = [], z0
    for p in piezas:
        if pos >= final_f:
            break
        if pos + p["dur_f"] > final_f:
            resto = final_f - pos
            if resto < int(0.8 * plan.fps) and out:
                out[-1]["dur_f"] += resto
            else:
                p["dur_f"] = resto
                out.append(p)
            pos = final_f
            break
        out.append(p)
        pos += p["dur_f"]
    q["toma_final"] = True
    if out and out[-1].get("tipo") != "foto" and out[-1].get("item") is q["item"]:
        # (mejora 2315) una final en lento no absorbe el plano de antes (esa cuenta es a velocidad normal)
        if (float(q.get("vel") or 1.0) < 1.0 and _mejora(2315)) or not _absorber_antes_final(out, q, plan):
            _apartar_de_final(out, q)            # (7-dic) si no, cambia de lugar con el de antes
    out.append(q)
    print("  la toma final: %s desde su segundo %.1f, %.1f s sin cortes." % (
        q["item"].get("nombre") or os.path.basename(q["item"]["ruta"]), q["ini"], necesita / float(plan.fps)))
    return out


def acortar_resumen(zonas, fps, tope_s=RESUMEN_LARGO_S, capacidad=None):
    """(1.9.34, propuesta 7: «resumen inicial más corto») En 15/30 el resumen del principio (APERTURA) dura como mucho
    tope_s, como un trailer; lo que sobra va a la FIESTA (o al ultimo capitulo): las zonas de en medio se corren.
    (7-dic, la persona: «no forzar tanto la media hora solo con fotos»; MEDIDO en el de 30 min de la boda 14-nov: la
    fiesta, con 4 min de video bueno, crecía 160 s y salía con 64 % de fotos, y a la ceremonia le sobraba video) con
    `capacidad` (lo que da el material de cada momento) va al capítulo al que más video le SOBRA."""
    zs = sorted(zonas, key=lambda z: z[1])
    k_a = next((i for i, z in enumerate(zs) if z[0] == "APERTURA"), None)
    if k_a is None:
        return zonas
    d = (zs[k_a][2] - zs[k_a][1]) - int(tope_s * fps)
    if d <= int(fps):
        return zonas
    k_f = next((i for i, z in enumerate(zs) if z[0] == "FIESTA"), None)
    if k_f is None or k_f <= k_a:
        k_f = max((i for i, z in enumerate(zs) if z[0] in ZONAS), default=None)
    if k_f is None or k_f <= k_a:
        return zonas
    if capacidad:
        sobra = [(capacidad.get(z[0], 0) - (z[2] - z[1]), i) for i, z in enumerate(zs) if i > k_a and z[0] in ZONAS]
        if sobra:
            k_f = max(sobra)[1]
    out = []
    for i, (n, a, b) in enumerate(zs):
        if i == k_a:
            out.append((n, a, b - d))
        elif k_a < i < k_f:
            out.append((n, a - d, b - d))
        elif i == k_f:
            out.append((n, a - d, b))
        else:
            out.append((n, a, b))
    print("Resumen del principio: %.0f -> %.0f s; %s crece %.0f s." % (
        (zs[k_a][2] - zs[k_a][1]) / float(fps), tope_s, zs[k_f][0], d / float(fps)))
    return out


RESUMEN_NUEVA_PARTE = 0.85    # (2014) la toma sin usar vale al menos esto del plano que reemplaza (nunca peor de verdad)
RESUMEN_NUEVA_BITS = 10       # (2014) ni casi la misma imagen (dHash) que un plano a menos de 4 en el resumen


def resumen_sin_pasar_usos(zonas, plan, fps):
    """(21-dic, mejora 2514; VISTO en seco en el 3 min de la boda 19-dic: la 026 en el resumen, en la fiesta y cerrando
    en lento —el único cierre con caras y sin temblor—: 3 usos, la regla es 2 por toma) En 1 y 3 min, ya puesto el
    cierre: el plano del RESUMEN cuya toma pasa de MAX_USOS_TOMA usos en la versión pasa a otra toma del mismo momento
    que aún no llegó a MAX_USOS_TOMA, con un tramo libre de su largo y puntaje de plano bueno, que no sea la de al lado
    ni se vea casi igual que sus vecinos. Misma duración. Devuelve cuántos cambió."""
    fps_f = float(fps)
    k_ap = next((i for i, z in enumerate(zonas) if z[0] == "APERTURA"), None)
    if k_ap is None:
        return 0
    ap = zonas[k_ap][3]
    cuenta = {}
    for _n, _a, _b, ps in zonas:
        for p in ps:
            r = (p.get("item") or {}).get("ruta") if p.get("tipo") != "foto" else None
            if r:
                cuenta[r] = cuenta.get(r, 0) + 1
    hechos = 0
    for i, p in enumerate(ap):
        v = p.get("item") or {}
        if i == 0 or p.get("tipo") != "video" or cuenta.get(v.get("ruta"), 0) <= MAX_USOS_TOMA \
                or set(p) - PIEZA_MOVIBLE - {"estabilizar"} or abs(float(p.get("vel") or 1.0) - 1.0) > 1e-6:
            continue
        l = p["dur_f"] / fps_f
        mom = p.get("momento") or v.get("momento")
        al_lado = {(ap[j].get("item") or {}).get("ruta") for j in (i - 1, i + 1) if 0 <= j < len(ap)}
        vecinos = [q.get("hash") for q in ap[max(0, i - 4):i] + ap[i + 1:i + 5] if q.get("hash") is not None]
        mejor = None
        for w in plan.vids:
            if w.get("tipo") != "video" or w.get("descartar") or w["ruta"] in al_lado \
                    or cuenta.get(w["ruta"], 0) >= MAX_USOS_TOMA or (mom and w.get("momento") != mom) \
                    or w.get("horizontal", True) != v.get("horizontal", True):
                continue
            for u0, u1 in plan.libres(w, [mom] if mom else None):
                x = u0
                while x + l <= u1 + 1e-6:
                    s = plan.puntaje(w, x, l)
                    if s >= umbral_plano(w) and (mejor is None or s > mejor[0]) and not _toca_malo(plan, w, x, l):
                        h = plan.huella(w, x + l / 2.0)
                        if h is None or all(bin(int(h) ^ int(o)).count("1") > RESUMEN_NUEVA_BITS for o in vecinos):
                            mejor = (s, w, x)
                    x += 0.5
        if mejor is None:
            continue
        _s, w, x = mejor
        a = float(p.get("ini") or 0.0)
        plan.usados[v["ruta"]] = [(u, z) for u, z in plan.usados.get(v["ruta"], [])
                                  if not (abs(u - a) < 0.05 and abs(z - (a + l)) < 0.05)]
        plan.usos[v["ruta"]] = max(0, plan.usos.get(v["ruta"], 0) - 1)
        q = plan._pieza(w, x, p["dur_f"])
        p.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
        cuenta[v["ruta"]] -= 1
        cuenta[w["ruta"]] = cuenta.get(w["ruta"], 0) + 1
        hechos += 1
    return hechos


def resumen_con_tomas_nuevas(zonas, plan, fps):
    """(15-dic, mejora 2014; MEDIDO en el de 30 min de la boda 5-dic: nota 92 solo por repetir —129 planos de 70 tomas—:
    29 de los 39 planos del resumen enseñaban tomas que salen después en su capítulo, y 22 tomas buenas no salían en
    ninguna parte —19 de la iglesia, cortas o de una escena que ya llenó su 40 %—) Un plano del resumen cuya toma sale
    en un capítulo pasa a una toma BUENA que no sale en ninguna parte (ni de apoyo en vivo), del mismo momento, con un
    tramo bueno de su largo que valga al menos RESUMEN_NUEVA_PARTE del suyo y no se vea casi igual que sus vecinos; los
    más flojos primero, cada toma nueva una vez. El resumen enseña más del día y repite menos. Devuelve cuántos."""
    fps_f = float(fps)
    k_ap = next((i for i, z in enumerate(zonas) if z[0] == "APERTURA"), None)
    if k_ap is None:
        return 0
    ap = zonas[k_ap][3]
    usadas, fuera = set(), set()
    for n, _a, _b, ps in zonas:
        for p in ps:
            r = (p.get("item") or {}).get("ruta")
            usadas.add(r)
            if n != "APERTURA":
                fuera.add(r)
            for _o, q in p.get("cortes_vivo") or []:
                usadas.add((q.get("item") or {}).get("ruta"))
                fuera.add((q.get("item") or {}).get("ruta"))
    libres = [v for v in plan.vids if v.get("ruta") not in usadas and v.get("tipo") == "video"]
    if not libres:
        return 0
    cand = []
    for i, p in enumerate(ap):
        v = p.get("item") or {}
        if i == 0 or p.get("tipo") != "video" or v.get("ruta") not in fuera or set(p) - PIEZA_MOVIBLE - {"estabilizar"} \
                or abs(float(p.get("vel") or 1.0) - 1.0) > 1e-6:
            continue
        l = p["dur_f"] / fps_f
        cand.append((plan.puntaje(v, float(p.get("ini") or 0.0), l), i))
    hechos = 0
    for pu, i in sorted(cand):
        p = ap[i]
        v = p["item"]
        l = p["dur_f"] / fps_f
        mom = p.get("momento") or v.get("momento")
        vecinos = [q.get("hash") for q in ap[max(0, i - 4):i] + ap[i + 1:i + 5] if q.get("hash") is not None]
        mejor = None
        for w in libres:
            if (mom and w.get("momento") != mom) or w.get("horizontal", True) != v.get("horizontal", True):
                continue
            tope = max(umbral_plano(w), RESUMEN_NUEVA_PARTE * pu)
            for u0, u1 in plan.utiles(w, [mom] if mom else None):
                x = u0
                while x + l <= u1 + 1e-6:
                    s = plan.puntaje(w, x, l)
                    if s >= tope and (mejor is None or s > mejor[0]):
                        h = plan.huella(w, x + l / 2.0)
                        if h is None or all(bin(int(h) ^ int(o)).count("1") > RESUMEN_NUEVA_BITS for o in vecinos):
                            mejor = (s, w, x, h)
                    x += 0.5
        if mejor is None:
            continue
        _s, w, x, h = mejor
        libres.remove(w)
        p["item"] = w
        p["ini"] = x
        p["hash"] = h
        p["momento"] = mom
        p.pop("estabilizar", None)               # lo decide el temblor de la toma nueva (_tiembla)
        try:
            p["orden"] = _hora(w, x)
        except Exception:
            p.pop("orden", None)
        hechos += 1
    return hechos


FAMILIA_CON = ("novia", "novio", "festejada")   # (2016) la familia posando CON los protagonistas
FAMILIA_HORA_S = 120          # (2016) el puesto: entre la hora de sus vecinos, con este margen


def _es_familia(v):
    """(2016) La toma es la familia reunida posando con los protagonistas (la IA grande: «posan», con «familia» y la
    novia, el novio o la festejada). Un invitado con su bebé o los novios sentados con la familia al fondo, no."""
    ia = (v or {}).get("ia") or {}
    e = set(ia.get("etiquetas") or [])
    return (v or {}).get("tipo") == "video" and (ia.get("detalle") or {}).get("accion") == "posan" \
        and "familia" in e and bool(e & set(FAMILIA_CON))


def familia_una_vez(zonas, plan, fps):
    """(15-dic, mejora 2016: la 621 de las 1000, «la familia junta una vez»; MEDIDO en la boda 5-dic: la 025 «un grupo
    de invitados y la familia posan» —5,5 s buenos— y otras dos de la familia posando no salían ni en 3, ni en 15 ni en
    30 min; sí cuatro posados de los padrinos) Si ningún plano (ni de apoyo en vivo) enseña a la familia reunida, la
    mejor toma de la familia entra en SU capítulo en el puesto de un plano movible de la misma hora (entre la de sus
    vecinos): primero otro posado, luego uno cuya toma sale en otro sitio (no se pierde ninguna), luego el más cercano;
    con un tramo bueno de su largo y sin verse casi igual que sus vecinos. Devuelve el nombre de la toma o None."""
    fps_f = float(fps)
    cuenta = collections.Counter()
    for _n, _a, _b, ps in zonas:
        for p in ps:
            cuenta[(p.get("item") or {}).get("ruta")] += 1
            for _o, q in p.get("cortes_vivo") or []:
                cuenta[(q.get("item") or {}).get("ruta")] += 1
    fams = [v for v in plan.vids if _es_familia(v)]
    if not fams or any(cuenta.get(v.get("ruta")) for v in fams):
        return None

    def seg(o, h):
        try:
            return abs((o - h).total_seconds())
        except Exception:
            return None

    mejor = None
    for n, _a, _b, ps in zonas:
        if n == "APERTURA":
            continue
        for i in range(1, len(ps) - 1):
            p = ps[i]
            v = p.get("item") or {}
            if p.get("tipo") != "video" or set(p) - PIEZA_MOVIBLE - {"estabilizar"} or Planificador._protegida(p) \
                    or abs(float(p.get("vel") or 1.0) - 1.0) > 1e-6:
                continue
            mom = p.get("momento") or v.get("momento")
            l = p["dur_f"] / fps_f
            vecinos = [q.get("hash") for q in ps[max(0, i - 4):i] + ps[i + 1:i + 5] if q.get("hash") is not None]
            for w in fams:
                if w.get("momento") != mom or w.get("horizontal", True) != v.get("horizontal", True):
                    continue
                try:
                    hw = _hora(w)
                except Exception:
                    continue
                # el puesto: su hora cae entre la de los vecinos (el día sigue en orden) y cerca de la del plano
                d_ant, d_sig = ps[i - 1].get("orden"), ps[i + 1].get("orden")
                try:
                    if (d_ant is not None and (hw - d_ant).total_seconds() < -FAMILIA_HORA_S) or \
                            (d_sig is not None and (d_sig - hw).total_seconds() < -FAMILIA_HORA_S):
                        continue
                except Exception:
                    continue
                cerca = seg(p.get("orden"), hw)
                clave = (0 if _clase_pieza(p) == "posado" else 1, 0 if cuenta.get(v.get("ruta"), 0) > 1 else 1,
                         cerca if cerca is not None else 1e9)
                if mejor is not None and clave >= mejor[0]:
                    continue
                tope = umbral_plano(w)
                hallado = None
                for u0, u1 in plan.utiles(w, [mom] if mom else None):
                    x = u0
                    while x + l <= u1 + 1e-6:
                        s = plan.puntaje(w, x, l)
                        if s >= tope and (hallado is None or s > hallado[0]):
                            h = plan.huella(w, x + l / 2.0)
                            if h is None or all(bin(int(h) ^ int(o)).count("1") > RESUMEN_NUEVA_BITS for o in vecinos):
                                hallado = (s, x, h)
                        x += 0.5
                if hallado:
                    mejor = (clave, p, w, hallado[1], hallado[2])
    if mejor is None:
        return None
    _c, p, w, x, h = mejor
    p["item"] = w
    p["ini"] = x
    p["hash"] = h
    p.pop("estabilizar", None)                   # lo decide el temblor de la toma nueva (_tiembla)
    try:
        p["orden"] = _hora(w, x)
    except Exception:
        p.pop("orden", None)
    return w.get("nombre") or os.path.basename(w.get("ruta") or "")


def resumen_sin_pisar(zonas, plan, fps):
    """(8-dic, la persona sobre Horizontal 3 y 4: «sin cortes repetidos de la misma toma») El resumen del principio de
    15/30 es un adelanto y sus planos no gastan usos: VISTO en el plan de la boda del 27-nov, 26 de sus 46 planos
    enseñaban el MISMO trozo que luego sale en su capítulo. Cada uno pasa a otra parte buena de su toma que no salga en
    ningún otro plano de la versión (la que mejor se ve, lo más cerca de donde estaba); si la toma no tiene otra parte
    libre, se queda (se dice cuántos). Devuelve (cambiados, quedan)."""
    fps_f = float(fps)
    ap = next((ps for n, _a, _b, ps in zonas if n == "APERTURA"), None)
    if not ap:
        return 0, 0

    def tramo(p):
        a = float(p.get("ini") or 0.0)
        return a, a + p["dur_f"] / fps_f

    fuera, en_ap = {}, {}
    for n, _a, _b, ps in zonas:
        for p in ps:
            r = (p.get("item") or {}).get("ruta")
            if r and p.get("tipo") != "foto":
                (en_ap if n == "APERTURA" else fuera).setdefault(r, []).append(tramo(p))
    cambiados = quedan = 0
    for p in ap:
        v = p.get("item") or {}
        r = v.get("ruta")
        if not r or p.get("tipo") == "foto" or r not in fuera:
            continue
        a, b = tramo(p)
        if not any(a < q1 - 0.2 and b > q0 + 0.2 for q0, q1 in fuera[r]):
            continue
        if set(p) - PIEZA_MOVIBLE:
            quedan += 1
            continue
        l = b - a
        otros = fuera[r] + [t for t in en_ap.get(r, []) if abs(t[0] - a) > 1e-6]
        mom = [p["momento"]] if p.get("momento") else None
        mejor = None
        for u0, u1 in restar(plan.utiles(v, mom), [(q0 - 0.3, q1 + 0.3) for q0, q1 in otros]):
            x = u0
            while x + l <= u1 + 1e-6:
                clave = (round(plan.puntaje(v, x, l), 2), -abs(x - a))
                if mejor is None or clave > mejor[0]:
                    mejor = (clave, x)
                x += 0.5
        if mejor is None:
            quedan += 1
            continue
        x = mejor[1]
        en_ap[r] = [t for t in en_ap.get(r, []) if abs(t[0] - a) > 1e-6] + [(x, x + l)]
        p["ini"] = x
        p["hash"] = plan.huella(v, x + l / 2.0)
        cambiados += 1
    return cambiados, quedan


DISCURSO_HOLGURA_S = 600.0     # (mejora 2383) la toma que entra en vez de un discurso seguido: a ≤ 10 min de sus vecinos


MISMA_TOMA_SUELTA = {"alargado", "estabilizar"}      # lo que puede llevar de más un plano «normal» de esa pareja


def misma_toma_separada(zonas):
    """(21-dic, mejora 2392; VISTO en el plan de 45 min de la boda 19-dic: la 023 dos veces seguida —478 s y 437 s de la
    toma— con una foto de relleno justo después; apartar_iguales no la movía porque uno de los dos venía alargado) En
    los videos largos, dos planos seguidos de la MISMA toma se separan con el plano de RELLENO que tienen al lado (pasa
    en medio). Solo se mueve relleno (nunca lo en vivo, con voz ni protegido), los dos de la pareja tienen que ser
    planos normales (un momento en vivo partido no se toca) y no puede quedar otra pareja igual. Los largos no cambian:
    solo el orden de dos vecinos. Devuelve cuántas parejas separó.
    (21-dic, mejora 2508; VISTO en seco en el de 30 y 45 min de la boda 19-dic: la 023 EN VIVO —la ceremonia, 1-37 s—
    y justo detrás otro plano de la 023 —194 s—, con la 023 otra vez dos planos después: el en vivo no se mueve y el
    vecino de relleno dejaba otra pareja) Con la mejora encendida, uno de la pareja puede ser en vivo o protegido (se
    queda quieto) y el relleno puede venir de hasta SEPARAR_HASTA planos: se prueba cada cambio de un plano normal de
    la pareja con un relleno cercano y se queda el que deja menos parejas (y, a igualdad, menos planos de una toma
    fuera del orden en que pasó)."""
    def normal(p):
        return (isinstance(p, dict) and p.get("tipo") != "foto" and p.get("item") is not None
                and not Planificador._protegida(p) and not (set(p) - PIEZA_MOVIBLE - MISMA_TOMA_SUELTA))

    def relleno(p):
        return (isinstance(p, dict) and p.get("relleno") and not Planificador._protegida(p)
                and not (set(p) - PIEZA_MOVIBLE))

    def item(ps, i):
        return ps[i].get("item") if 0 <= i < len(ps) and isinstance(ps[i], dict) else None
    n = 0
    for _m, _a, _b, ps in zonas:
        for k in range(1, len(ps)):
            a, b = ps[k - 1], ps[k]
            if not (normal(a) and normal(b) and a.get("item") is b.get("item")):
                continue
            if k + 1 < len(ps) and relleno(ps[k + 1]) and item(ps, k + 1) is not a.get("item") \
                    and item(ps, k + 2) is not b.get("item"):
                ps[k], ps[k + 1] = ps[k + 1], ps[k]              # a · relleno · b
                n += 1
            elif k >= 2 and relleno(ps[k - 2]) and item(ps, k - 2) is not a.get("item") \
                    and item(ps, k - 3) is not a.get("item"):
                ps[k - 2], ps[k - 1] = ps[k - 1], ps[k - 2]      # a · relleno · b
                n += 1
    if _mejora(2508):
        n += _separar_lejos(zonas, normal, relleno)
    return n


CLAVE_FOTO_MIN = 0.6       # (mejora 2511) lo seguro que CLIP vio el paso en la foto para ponerla por él


def claves_por_foto(zonas, plan, fps):
    """(21-dic, mejora 2511; VISTO en seco en el 30 min de la boda 19-dic: «pasos del día que el material tiene y no
    salen: liga» —la liga solo está en 5 fotos (CLIP 0,61-0,78), en ningún video, y en 15/30 las fotos son relleno—) En
    los videos largos, cada paso del día que el material tiene (nota_plan.claves_en_material) y el plan no enseña entra
    con su mejor FOTO (CLIP ≥ CLAVE_FOTO_MIN, no usada): toma el sitio de la foto de RELLENO de su momento más cercana
    en la hora. Misma duración: los cortes no se mueven. Devuelve los pasos puestos."""
    import nota_plan
    fotos = list(getattr(plan, "fotos", None) or [])
    if not fotos:
        return []
    hay = nota_plan.claves_en_material(list(plan.vids) + fotos, TIPO_EVENTO)
    vistas = set(nota_plan.medidas(zonas, fps).get("claves") or [])
    usadas = {(p.get("item") or {}).get("ruta") for _n, _a, _b, ps in zonas for p in ps if isinstance(p, dict)}
    puestos = []
    for k in [k for k in nota_plan.CLAVES_HISTORIA if k in hay and k not in vistas]:
        momentos = nota_plan.CLAVE_MOMENTO.get(k)
        cands = []
        for f in fotos:
            if f.get("ruta") in usadas or f.get("descartar") or not nota_plan.clave_en_su_momento(k, f.get("momento"),
                                                                                                  TIPO_EVENTO):
                continue
            sc = max([float(c[2]) for c in (f.get("ia_tomas") or {}).get("clave") or []
                      if len(c) > 2 and str(c[1]).lower() == k] or [0.0])
            if sc >= CLAVE_FOTO_MIN:
                cands.append((sc, f))
        if not cands:
            continue
        _sc, f = max(cands, key=lambda x: x[0])
        try:
            h_f = _hora(f, 0.0)
        except Exception:
            h_f = None
        mejor = None
        for nombre, _a, _b, ps in zonas:
            if momentos and nombre not in momentos:
                continue
            for j, p in enumerate(ps):
                if not (isinstance(p, dict) and p.get("tipo") == "foto" and p.get("relleno")) \
                        or Planificador._protegida(p) or set(p) - PIEZA_MOVIBLE:
                    continue
                try:
                    dt = abs((_hora(p["item"], 0.0) - h_f).total_seconds()) if h_f is not None else 0.0
                except Exception:
                    dt = 0.0
                if mejor is None or dt < mejor[0]:
                    mejor = (dt, ps, j)
        if mejor is None:
            continue
        _dt, ps, j = mejor
        nueva = dict(ps[j])
        nueva["item"] = f
        nueva["orden"] = h_f if h_f is not None else ps[j].get("orden")
        try:
            nueva["hash"] = plan.huella(f, 0.0)
        except Exception:
            nueva["hash"] = None
        ps[j] = nueva
        usadas.add(f.get("ruta"))
        puestos.append(k)
    return puestos


def claves_en_video(plan):
    """(mejora 2513) {clave: archivos} de los pasos del día que se pueden enseñar con VIDEO: en 1 y 3 min los que ven
    los videos (nota_plan.CLAVE_HAY_MIN); en la película (sin fotos) los que el material tiene contando las fotos
    —que confirman el paso— y que al menos un video enseña."""
    import nota_plan
    if not plan.es_largo():
        return nota_plan.claves_en_material(list(plan.vids), TIPO_EVENTO)
    hay = nota_plan.claves_en_material(list(plan.vids) + list(getattr(plan, "fotos", None) or []), TIPO_EVENTO)
    en_v = {k for v in plan.vids for _t, k in nota_plan.claves_de(v)}
    return {k: n for k, n in hay.items() if k in en_v}


def claves_por_video(zonas, plan, fps):
    """(21-dic, mejora 2513; VISTO en seco en el 3 min de la boda 19-dic: «pasos del día que el material tiene y no
    salen: sorpresa» —en 4 videos de la fiesta, la 039 con CLIP 0,92—) En 1 y 3 min (las fotos solo en la intro), cada
    paso del día que los VIDEOS tienen (nota_plan.claves_en_material) y el plan no enseña entra: un instante SEGURO del
    paso (Planificador._claves_seguras) en una toma que aún se puede usar, en su parte buena y sin cuadros malos, con
    puntaje de plano bueno, toma el sitio del plano NORMAL de su momento más cercano en la hora (no en vivo, ni
    protegido, ni el cierre, ni uno que ya enseña otro paso, ni junto a la misma toma). Misma duración: los cortes no se
    mueven. Devuelve los pasos puestos."""
    import nota_plan
    hay = claves_en_video(plan)
    vistas = set(nota_plan.medidas(zonas, fps).get("claves") or [])
    puestos = []
    for k in [k for k in nota_plan.CLAVES_HISTORIA if k in hay and k not in vistas]:
        momentos = nota_plan.CLAVE_MOMENTO.get(k)
        cands = []
        for v in plan.vids:                      # (las que ya no se pueden usar, solo para correr su propio plano)
            if v.get("tipo") != "video" or v.get("descartar"):
                continue
            cands += [(v, t) for t, kk in plan._claves_seguras(v) if kk == k]
        if not cands:
            continue
        cuenta_c = {}                            # cuántos planos enseñan cada paso (como lo cuenta nota_plan)
        for _n, _a, _b, ps in zonas:
            for p in ps:
                if isinstance(p, dict) and p.get("item"):
                    a_c, l_c = float(p.get("ini") or 0.0), p.get("dur_f", 0) / float(fps)
                    for kk in {kk for t, kk in nota_plan.claves_de(p["item"])
                               if p.get("tipo") == "foto" or a_c - 0.5 <= t <= a_c + l_c + 0.5}:
                        cuenta_c[kk] = cuenta_c.get(kk, 0) + 1
        mejor = None
        for nombre, _a, _b, ps in zonas:
            # (VISTO en el 3 min: el único sitio de la sorpresa en la fiesta era el plano que enseña el primer baile) el
            # RESUMEN del principio cuenta el día entero: también sirve, después de los planos de su capítulo
            resumen = nombre == "APERTURA"
            if momentos and nombre not in momentos and not resumen:
                continue
            for j, p in enumerate(ps):
                if not isinstance(p, dict) or p.get("tipo") != "video" or p.get("en_vivo") or p.get("final") \
                        or p.get("heroe") or p.get("intro") or Planificador._protegida(p) or set(p) - PIEZA_MOVIBLE:
                    continue
                if resumen and momentos and (p.get("momento") or (p.get("item") or {}).get("momento")) not in momentos:
                    continue                     # en el resumen, en lugar de un plano de ese mismo momento
                it_p = p.get("item") or {}
                a_p = float(p.get("ini") or 0.0)
                l = p["dur_f"] / float(fps)
                if l < 1.0 or any(cuenta_c.get(kk, 0) <= 1 for t, kk in nota_plan.claves_de(it_p)
                                  if a_p - 0.5 <= t <= a_p + l + 0.5):
                    continue                     # el ÚNICO plano que enseña otro paso del día: no se quita
                vecinas = {(ps[i].get("item") or {}).get("ruta") for i in (j - 1, j + 1)
                           if 0 <= i < len(ps) and isinstance(ps[i], dict)}
                mom_l = list(momentos) if (resumen and momentos) else [nombre]   # el resumen: lo libre de su momento
                for v, t in cands:
                    # (VISTO en el 3 min: la 039 ya salía 2 veces —en un trozo sin la sorpresa— y su sorpresa segura a
                    # los 116 s quedaba fuera) el plano de esa misma toma se puede CORRER a su paso: no gasta otro uso
                    if v is not it_p and (v["ruta"] in vecinas or not plan.puede_usar(v)):
                        continue
                    if v is it_p:
                        propias = plan.usados.get(v["ruta"]) or []
                        plan.usados[v["ruta"]] = [(u, w) for u, w in propias
                                                  if not (abs(u - a_p) < 0.05 and abs(w - (a_p + l)) < 0.05)]
                        try:
                            libres_v = plan.libres(v, mom_l)
                        finally:
                            plan.usados[v["ruta"]] = propias
                    else:
                        libres_v = plan.libres(v, mom_l)
                    for u0, u1 in libres_v:
                        if u1 - u0 < l or not (u0 <= t <= u1):
                            continue
                        x = max(u0, min(t - l / 2.0, u1 - l))
                        if not (x + 0.3 <= t <= x + l - 0.3) or _toca_malo(plan, v, x, l):
                            continue
                        sc = float(plan.puntaje(v, x, l))
                        if sc < umbral_plano(v):
                            continue
                        try:
                            dt = abs((_hora(v, t) - _hora(it_p, a_p + l / 2.0)).total_seconds())
                        except Exception:
                            dt = 0.0
                        clave_m = (resumen, dt, -sc)
                        if mejor is None or clave_m < mejor[0]:
                            mejor = (clave_m, ps, j, v, x)
        if mejor is None:
            continue
        _c, ps, j, v, x = mejor
        p = ps[j]
        it_p, a_p = p.get("item") or {}, float(p.get("ini") or 0.0)
        l = p["dur_f"] / float(fps)
        plan.usados[it_p.get("ruta")] = [(u, w) for u, w in plan.usados.get(it_p.get("ruta"), [])
                                         if not (abs(u - a_p) < 0.05 and abs(w - (a_p + l)) < 0.05)]
        plan.usos[it_p.get("ruta")] = max(0, plan.usos.get(it_p.get("ruta"), 0) - 1)
        q = plan._pieza(v, x, p["dur_f"])
        nueva = dict(p)
        nueva.update({kk: q[kk] for kk in ("tipo", "item", "ini", "orden", "momento", "hash")})
        ps[j] = nueva
        puestos.append(k)
    return puestos


SEPARAR_HASTA = 3          # (mejora 2508) a cuántos planos puede estar el relleno que separa dos de la misma toma


def _separar_lejos(zonas, normal, relleno):
    """(mejora 2508) Lo que misma_toma_separada no separó con el vecino: por cada pareja que queda, el plano NORMAL de
    la pareja (el otro puede ser en vivo) se cambia por un relleno a SEPARAR_HASTA planos o menos; vale el cambio que
    baja el costo de la zona (10 por pareja + 1 por plano de una toma antes que otro anterior de la misma toma)."""
    def ruta(p):
        return ((p.get("item") or {}).get("ruta") or "") if isinstance(p, dict) else ""

    def costo(ps):
        parejas = sum(1 for x, y in zip(ps, ps[1:]) if ruta(x) and ruta(x) == ruta(y)
                      and not (isinstance(y, dict) and y.get("abre_con_apoyo")))
        vistos, fuera = {}, 0
        for p in ps:
            r = ruta(p)
            if not r or not isinstance(p, dict) or p.get("tipo") == "foto":
                continue
            t = float(p.get("ini") or 0.0)
            fuera += sum(1 for u in vistos.get(r, ()) if u > t + 0.5)
            vistos.setdefault(r, []).append(t)
        return 10 * parejas + fuera
    n = 0
    for _m, _a, _b, ps in zonas:
        for _vuelta in range(len(ps)):
            base = costo(ps)
            if base < 10:
                break
            mejor = None
            for k in range(1, len(ps)):
                if not (ruta(ps[k]) and ruta(ps[k]) == ruta(ps[k - 1])) or ps[k].get("abre_con_apoyo"):
                    continue
                for m in (k - 1, k):
                    if not normal(ps[m]):
                        continue
                    for j in range(max(0, m - SEPARAR_HASTA), min(len(ps), m + SEPARAR_HASTA + 1)):
                        if j in (k - 1, k) or not relleno(ps[j]):
                            continue
                        ps[m], ps[j] = ps[j], ps[m]
                        c = costo(ps)
                        ps[m], ps[j] = ps[j], ps[m]
                        if c // 10 < base // 10 and (mejor is None or (c, abs(j - m)) < mejor[:2]):
                            mejor = (c, abs(j - m), m, j)
            if mejor is None:
                break
            _c, _d, m, j = mejor
            ps[m], ps[j] = ps[j], ps[m]
            n += 1
    return n


def discursos_separados(zonas, plan, fps):
    """(20-dic, mejora 2383; VISTO en el storyboard del 1 min de la boda 27-nov: 068 · 069 · 070, la mesa de los novios
    con alguien de pie hablando, tres planos seguidos casi iguales —CLIP 0,96 y 0,90—, y 075 · 076 otra vez; el tope del
    20 % de la fiesta se cumplía, 5 de 21) En 1 y 3 min, dos DISCURSOS de tomas distintas nunca van seguidos: de cada
    tanda se queda el primero y los demás pasan al mejor tramo libre de otra toma de su momento que no sea discurso,
    posado ni decoración, grabada entre sus vecinos o a no más de DISCURSO_HOLGURA_S de ellos (antes la que cae justo
    entre los dos y la que aún no sale en la versión: el día sigue en orden); mismo
    largo, los cortes no se mueven. Va con la fiesta ya definitiva (vals_y_fiesta_loca la rehace después de
    variar_por_imagen: MEDIDO, ahí la tanda aún no existía) y ANTES de orden_de_huecos, que deja el día en orden.
    Sin otra toma, el plano se queda. Devuelve cuántos cambió."""
    fps_f = float(fps)
    todas = [q for _m, _a, _b, ps_v in zonas for q in ps_v]
    en_version = {}
    for q in todas:
        r_q = (q.get("item") or {}).get("ruta")
        if r_q and q.get("tipo") != "foto":
            a_q = float(q.get("ini") or 0.0)
            en_version.setdefault(r_q, []).append((a_q - 0.3, a_q + q["dur_f"] / fps_f + 0.3))
    n = 0
    for _n, _z0, _z1, ps in zonas:
        clases = [_clase_pieza(q) for q in ps]           # como llegan: de cada tanda se queda el PRIMERO
        for i in range(1, len(ps)):
            p, ant = ps[i], ps[i - 1]
            v0 = p.get("item") or {}
            if clases[i] != "discurso" or clases[i - 1] != "discurso" or not v0.get("ruta") \
                    or v0.get("ruta") == (ant.get("item") or {}).get("ruta") or set(p) - PIEZA_MOVIBLE:
                continue
            try:
                if plan._protegida(p):
                    continue
            except Exception:
                pass
            mom = p.get("momento") or v0.get("momento")
            l = p["dur_f"] / fps_f
            k0 = next(j for j, q in enumerate(todas) if q is p)
            vecinos = [todas[j] for j in (k0 - 1, k0 + 1) if 0 <= j < len(todas) and todas[j].get("tipo") != "foto"]
            rutas_vec = {(q.get("item") or {}).get("ruta") for q in vecinos}
            t_a = todas[k0 - 1].get("orden") if k0 > 0 else None
            t_b = todas[k0 + 1].get("orden") if k0 + 1 < len(todas) else None
            mejor = None
            for v in plan.vids:
                if v.get("tipo") != "video" or v["ruta"] == v0["ruta"] or v["ruta"] in rutas_vec \
                        or _clase_toma(v) or _es_decoracion(v) or plan.usos.get(v["ruta"], 0) >= MAX_USOS_TOMA:
                    continue
                if v.get("reloj") == "dudoso":
                    continue
                if mom and v.get("momento") != mom:          # (MEDIDO: sin esto entraba la salida de la ceremonia —059—
                    continue                                 # en medio de la fiesta: utiles no mira de qué momento es)
                try:
                    libres = restar(plan.utiles(v, [mom] if mom else None), en_version.get(v["ruta"], []))
                except Exception:
                    continue
                for u0, u1 in libres:
                    x = u0
                    while x + l <= u1 + 1e-6:
                        sc = plan.puntaje(v, x, l)
                        if sc >= umbral_plano(v):
                            # (MEDIDO: sin exigir la hora entraba el pastel —21:25— tras el discurso de las 19:55, y
                            # orden_de_huecos no lo arregla: la fiesta va cortada al ritmo) la que entra es de ESOS
                            # minutos: entre sus vecinos o a no más de DISCURSO_HOLGURA_S de ellos; de reloj fiable
                            try:
                                h_x = _hora(v, x)
                                fuera = max((t_a - h_x).total_seconds() if t_a is not None else 0.0,
                                            (h_x - t_b).total_seconds() if t_b is not None else 0.0, 0.0)
                            except Exception:
                                fuera = None
                            if fuera is None or fuera > DISCURSO_HOLGURA_S:
                                x += 0.5
                                continue
                            clave = (fuera == 0.0, v["ruta"] not in en_version,
                                     round(sc + (0.1 if v.get("prota") else 0.0), 2))
                            if (mejor is None or clave > mejor[0]) and not any(
                                    _juntarian_iguales(plan, plan._pieza(v, x, p["dur_f"], marcar=False), q)
                                    for q in vecinos):
                                mejor = (clave, v, x)
                        x += 0.5
            if mejor is None:
                continue
            try:
                plan._soltar(p)
            except Exception:
                pass
            ps[i] = plan._pieza(mejor[1], mejor[2], p["dur_f"])
            todas[k0] = ps[i]
            en_version.setdefault(mejor[1]["ruta"], []).append((mejor[2] - 0.3, mejor[2] + l + 0.3))
            n += 1
    return n


def apertura_con_gente(zonas, plan, fps):
    """(16-dic, mejora 1617 de las 1000) El primer plano de video, el que sigue a la intro de fotos, no es decoración sin
    gente: VISTO en la boda 14-nov, el 1 min abría con la 023 y el 3 min con la 009 (detalles del maquillaje). Ese hueco
    pasa al mejor tramo libre de una toma con gente de su mismo momento del día (antes la que no sale en la versión y la
    que no adelanta la hora del plano siguiente); mismo largo, los cortes no se mueven. Devuelve la toma que entra o None."""
    fps_f = float(fps)
    for _n, _z0, _z1, ps in zonas:
        vids = [i for i, p in enumerate(ps) if p.get("tipo") != "foto"]
        if not vids:
            continue
        p0 = ps[vids[0]]
        v0 = p0.get("item") or {}
        if not v0.get("ruta") or not _es_decoracion(v0) or set(p0) - PIEZA_MOVIBLE:
            return None
        mom = p0.get("momento") or v0.get("momento")
        l = p0["dur_f"] / fps_f
        sig = ps[vids[1]].get("orden") if len(vids) > 1 else None
        # (16-dic, VISTO en el de 15 min: «FALLA seguidas=1») la que entra no es la toma del plano de al lado ni se ve
        # como él: quedaba un corte a la misma toma
        todas = [q for _m, _a, _b, ps_v in zonas for q in ps_v]      # el vecino puede estar en el capítulo de al lado
        k0 = next(i for i, q in enumerate(todas) if q is p0)
        vecinos = [todas[j] for j in (k0 - 1, k0 + 1) if 0 <= j < len(todas) and todas[j].get("tipo") != "foto"]
        rutas_vec = {(q.get("item") or {}).get("ruta") for q in vecinos}
        en_version = {}
        for _m, _a, _b, ps_v in zonas:
            for q in ps_v:
                r_q = (q.get("item") or {}).get("ruta")
                if r_q and q.get("tipo") != "foto":
                    a_q = float(q.get("ini") or 0.0)
                    en_version.setdefault(r_q, []).append((a_q - 0.3, a_q + q["dur_f"] / fps_f + 0.3))
        mejor = None
        for v in plan.vids:
            if v.get("tipo") != "video" or v["ruta"] == v0["ruta"] or _es_decoracion(v) or _es_posado(v) \
                    or plan.usos.get(v["ruta"], 0) >= MAX_USOS_TOMA or v["ruta"] in rutas_vec:
                continue
            for u0, u1 in restar(plan.utiles(v, [mom] if mom else None), en_version.get(v["ruta"], [])):
                x = u0
                while x + l <= u1 + 1e-6:
                    sc = plan.puntaje(v, x, l)
                    if sc >= umbral_plano(v):
                        try:
                            en_orden = sig is None or _hora(v, x) <= sig
                        except Exception:
                            en_orden = True
                        clave = (en_orden, v["ruta"] not in en_version, round(sc + (0.1 if v.get("prota") else 0.0), 2))
                        if (mejor is None or clave > mejor[0]) and not any(
                                _juntarian_iguales(plan, plan._pieza(v, x, p0["dur_f"], marcar=False), q)
                                for q in vecinos):
                            mejor = (clave, v, x)
                    x += 0.5
        if mejor is None:
            return None
        ps[vids[0]] = plan._pieza(mejor[1], mejor[2], p0["dur_f"])
        return mejor[1]
    return None


def avisar_material(plan, zonas, fps, sufijo):
    """(1.9.34, propuesta 8: aviso de material que falta) Por capitulo: cuanto video util hay de ese momento y cuanto
    dura el capitulo. Si el video no llega a la mitad, se avisa (saldra con fotos de acento y planos largos)."""
    for n, a, b in zonas:
        if n not in ZONAS:
            continue
        dur = (b - a) / float(fps)
        vid = 0.0
        for v in plan.vids:
            if v.get("tipo") == "video" and (v.get("momento") == n or any(m == n for _, _, m in v.get("tramos") or [])):
                vid += sum(y - x for x, y in plan.utiles(v, [n], False))
        if dur >= 20 and vid < 0.5 * dur:
            aviso("%s: de %s solo hay %.1f min de video para un capitulo de %.1f min; con mas tomas de ese momento saldria "
                  "mas video y menos fotos." % (sufijo, n.lower(), vid / 60.0, dur / 60.0))


def descontar_resumen(capacidad, zonas, apertura, corte, fps):
    """(6-dic, VISTO en el de 3 min del XV 21-nov: el resumen del principio se llevaba usos de las 6 tomas del
    maquillaje y su capitulo, de 27 s, repetia 3 planos: el vestido 4 veces en 33 s) En 1 y 3 min el resumen SI gasta
    los usos de cada toma (para no repetir planos), pero capacidad_f los contaba todos para el capitulo. Lo que el
    resumen se lleva de cada momento (su parte, RESUMEN_PESO, en planos de su corte medio; cada uno, un plano de los que
    cuenta capacidad_f) se descuenta, sin bajar de la cuarta parte. La capacidad para el reparto (repartir_zonas).
    (6-dic, VISTO en el de 3 min de la boda: la fiesta, con 50 s de planos distintos y tomas largas, bajaba a 17 s y la
    ceremonia subia a 95 repitiendo 3 planos) el momento que alcanzaba la MITAD de su zona no baja de ella: es el piso
    de siempre de repartir_zonas (la historia equilibrada)."""
    ap = sum(z1 - z0 for n, z0, z1 in zonas if n == "APERTURA")
    con = [m for m in ZONAS if capacidad.get(m, 0) > 0]
    if ap <= 0 or len(con) < 2:
        return capacidad
    total_p = sum(RESUMEN_PESO[m] for m in con)
    corte_ap = (apertura[0] + apertura[1]) / 2.0
    pieza_f = (corte[0] + corte[1]) / 2.0 * fps
    out = dict(capacidad)
    for m in con:
        planos = ap * RESUMEN_PESO[m] / total_p / (corte_ap * fps)
        mitad = sum(z1 - z0 for n, z0, z1 in zonas if n == m) // 2
        piso = mitad if capacidad[m] >= mitad else capacidad[m] // 4
        out[m] = max(piso, int(capacidad[m] - planos * pieza_f))
    return out


FRASE_COMPASES = 4         # (8-dic, mejora 38) media frase musical (4 compases; la frase entera son 8)
FRASE_TOL_S = 3.0          # hasta aqui se mueve un limite de capitulo para caer en una frase
COMPAS_TOL_S = 1.5         # si no hay frase tan cerca, al «uno» de un compas


def zonas_al_compas(zonas_v, zonas_t, compases, fps, fijos=()):
    """(8-dic, mejora 38) Un capitulo que el reparto movio (repartir_zonas, acortar) empieza donde caiga; la musica
    cambia de frase cada 4/8 compases y un capitulo que entra ahi se siente «a tiempo». Cada limite ENTRE dos zonas
    que no es el de la plantilla (ese ya lo puso la persona con su musica) se lleva al inicio de media frase mas
    cercano (cada FRASE_COMPASES compases desde el primero) a menos de FRASE_TOL_S, o al «uno» de un compas a menos de
    COMPAS_TOL_S; ninguna zona baja de la mitad. Devuelve (zonas, cuantos limites movio)."""
    comp = sorted(compases or ())
    if len(comp) < 2 * FRASE_COMPASES or len(zonas_v) < 2:
        return zonas_v, 0
    frases = comp[::FRASE_COMPASES]
    puestos = {z[1] for z in zonas_t} | {z[2] for z in zonas_t} | {f for f in fijos if f}
    zs, movidos = [list(z) for z in zonas_v], 0
    for k in range(1, len(zs)):
        b = zs[k][1]
        if b in puestos or zs[k - 1][2] != b or zs[k - 1][0] == "APERTURA":
            continue
        lo_ = zs[k - 1][1] + (b - zs[k - 1][1]) // 2
        hi_ = zs[k][2] - (zs[k][2] - b) // 2
        nuevo = None
        for lista, tol in ((frases, FRASE_TOL_S), (comp, COMPAS_TOL_S)):
            cand = [c for c in lista if abs(c - b) <= tol * fps and lo_ <= c <= hi_]
            if cand:
                nuevo = min(cand, key=lambda c: abs(c - b))
                break
        if nuevo is not None and nuevo != b:
            zs[k - 1][2] = zs[k][1] = nuevo
            movidos += 1
    return [tuple(z) for z in zs], movidos


def repartir_zonas(zonas, capacidad, fps, bruto=None, techo_x=1.5, corto=False):
    """(1.5.7, la persona: «aplica todo»: zonas segun el material) Las zonas de los momentos duran lo que marca la
    plantilla; si un momento no tiene material para su zona (la boda del 7-nov: 5,6 min de iglesia para una zona de
    ~8 min en la version de 30, y nada de preparativos), su zona se achica a lo que alcanza sin repetir tomas y lo que
    sobra pasa a las zonas con material de sobra (la fiesta), segun su holgura. El largo total no cambia; un momento sin
    nada desaparece (ni su capitulo). La apertura no se toca.
    (1.8.7, NUESTRA BODA: en el de 30 min la ceremonia pasaba a 20 min y la fiesta a 3) Cada momento queda entre la
    MITAD y 1,5 VECES lo que marca la plantilla: la historia sigue equilibrada aunque a todos les falte material (lo que
    falta lo llenan planos mas largos y fotos de ese momento).
    (1.9.1, la persona: «en los videos largos hazlo mejor»; XV 2026-11-15, sin ceremonia en iglesia) el tiempo de la
    IGLESIA, que no tenia nada, se iba al unico capitulo que aun «podia crecer», el MAQUILLAJE, aunque su material daba
    para 70 s: 249 s en el de 15 min y 498 en el de 30, llenos de la misma toma; la fiesta, con material de sobra, se
    quedaba en su 1,5x. Ahora: (1) si un momento no tiene NADA, los demas pueden crecer en proporcion (su 1,5x se
    escala: un XV sin iglesia tiene la ceremonia en el salon); (2) lo que sobra va primero a los que tienen planos
    distintos de sobra (capacidad) y luego segun el material bueno que les QUEDA (bruto: Planificador.material_f, sin
    el tope de 2 planos por toma; con la capacidad, que en el de 15 min usa cortes cortos, la fiesta contaba 193 s y el
    maquillaje se llevaba 141 s de sus 8 videos), asi el que ya no tiene material casi no crece; (3) (la persona: «sí,
    que baje») el momento que no tiene planos distintos ni para la mitad de su zona baja hasta lo que tiene (como
    mucho a un cuarto) y no crece, salvo que asi otro pasara su 1,5x (NUESTRA BODA: entonces la mitad, como antes).
    (6-dic, boda civil CC) en 1 y 3 min (corto: las fotos no rellenan los capitulos) baja aunque otro pase su 1,5x si
    ese otro tiene video bueno para su nuevo largo (bruto): si no, el que no tiene repetia el mismo trozo."""
    mov = [(n, a, b) for n, a, b in zonas if n in capacidad]
    if len(mov) < 2:
        return zonas
    bruto = dict(capacidad, **(bruto or {}))
    largo = {n: b - a for n, a, b in mov}
    total = sum(largo.values())
    vacios = {n for n in largo if capacidad[n] <= 0}
    if len(vacios) == len(largo):
        return zonas
    llenos = [n for n in largo if n not in vacios]
    escala = total / float(max(1, total - sum(largo[n] for n in vacios)))      # (1.9.1) sin un momento, crecen
    # (1.9.34) en 15/30 techo_x = TECHO_LARGO: el capitulo con video de sobra crece mas y el que no, se achica
    techo = {n: 0 if n in vacios else int(largo[n] * techo_x * escala) for n in largo}

    def calcular(relajar):
        """El largo de cada momento. relajar (1.9.1, la persona: «sí, que baje»): el que no tiene planos distintos ni
        para la mitad de su zona baja hasta lo que tiene (como mucho a un cuarto) y no crece; su tiempo va a los demas."""
        piso = {n: 0 if n in vacios else largo[n] // 2 for n in largo}
        bajos = set()
        if relajar:
            for n in llenos:
                p = max(capacidad[n], largo[n] // 4)
                if p < piso[n]:
                    piso[n] = p
                    bajos.add(n)
        nuevo = {n: min(techo[n], max(piso[n], capacidad[n])) for n in largo}

        def dar(dif, crecen, peso, limite):
            """Reparte dif entre `crecen` segun su peso, sin pasar `limite` (None: sin limite). Devuelve lo que falta."""
            for _ in range(6):
                vivos = [n for n in crecen if limite is None or nuevo[n] < limite[n]]
                if dif < fps or not vivos:
                    break
                pt = float(sum(peso[n] for n in vivos)) or 1.0
                dado = 0
                for n in vivos:
                    x = int(dif * peso[n] / pt)
                    if limite is not None:
                        x = min(x, limite[n] - nuevo[n])
                    nuevo[n] += x
                    dado += x
                dif -= dado
                if dado <= 0:
                    break
            return dif
        dif = total - sum(nuevo.values())
        if dif >= fps:               # sobra tiempo: a los que tienen planos distintos de sobra, luego segun el material
            crecen = [n for n in llenos if n not in bajos] or llenos        # bueno que les queda (hasta su techo) y,
            con_sobra = [n for n in crecen if capacidad[n] > nuevo[n]]      # si todos estan en su techo, a todos
            # (6-dic, VISTO en el de 3 min del XV 21-nov: la iglesia con 18 s de sus 60, la fiesta en su 1,5x y lo que
            # sobraba se lo llevaba el maquillaje, 39 s con planos distintos para 25: la 008 tres veces, la 009 dos) en 1
            # y 3 min (corto) el que tiene planos DISTINTOS de sobra crece hasta ellos aunque pase su 1,5x, antes de
            # darselo al que solo tiene «bruto» (cuenta tramos sueltos y lo que ya uso la apertura) y lo llenaria repitiendo
            dif = dar(dif, con_sobra, {n: max(1, capacidad[n] - nuevo[n]) for n in llenos},          # (como antes)
                      {n: capacidad[n] if corto else min(techo[n], capacidad[n]) for n in llenos})
            # (6-dic) y luego segun el video bueno que les queda: en 1 y 3 min hasta ese video aunque pasen su 1,5x (la
            # fiesta con 300 s de baile en su techo y el maquillaje, sin nada nuevo, se llevaba lo que sobraba)
            dif = dar(dif, crecen, {n: max(1, bruto[n] - nuevo[n]) for n in llenos},
                      {n: bruto[n] for n in llenos} if corto else techo)
            dar(dif, crecen, {n: max(1, bruto[n] - nuevo[n], largo[n] // 4) for n in llenos}, None)
        for _ in range(4):           # el material da para mas: los que pasan su largo vuelven hacia el
            dif = total - sum(nuevo.values())
            if dif > -fps:
                break
            exceso = {n: nuevo[n] - largo[n] for n in largo if nuevo[n] > largo[n]}
            if not exceso:
                exceso = {n: nuevo[n] - piso[n] for n in largo if nuevo[n] > piso[n]}
            et = float(sum(exceso.values())) or 1.0
            for n, e in exceso.items():
                nuevo[n] -= min(e, int(-dif * e / et))
        return nuevo
    nuevo = calcular(True)
    pasan = [n for n in llenos if nuevo[n] > techo[n] + fps]
    # (6-dic, VISTO en el de 3 min de la boda civil CC: el maquillaje con 7 s buenos de UNA toma en 21 s salia la 006
    # seis veces seguidas —2,5 / 2,6 / 2,7 / 2,7 / 2,8 / 2,9— y la iglesia, el mismo dron diez veces) en 1 y 3 min
    # (corto) las fotos ya no rellenan los capitulos: si el que pasa su 1,5x tiene video bueno para ese largo, se queda
    # asi, en vez de repetir lo mismo en los que no tienen
    if pasan and not (corto and all(nuevo[n] <= bruto[n] for n in pasan)):
        # bajar uno haria que otro pase su 1,5x (NUESTRA BODA: la ceremonia a 20 min y la fiesta a 3): la mitad de
        # siempre como minimo, como antes
        nuevo = calcular(False)
    nuevo[mov[-1][0]] += total - sum(nuevo.values())          # lo que quedo por redondeo
    if all(abs(nuevo[n] - largo[n]) < fps for n in largo):
        return zonas
    fijas = [z for z in zonas if z[0] not in capacidad]
    pos, out = mov[0][1], []
    for n, _, _ in mov:
        if nuevo[n] >= int(fps):
            out.append((n, pos, pos + nuevo[n]))
            pos += nuevo[n]
        elif out:                                      # menos de 1 s: se suma a la anterior
            out[-1] = (out[-1][0], out[-1][1], out[-1][2] + nuevo[n])
            pos += nuevo[n]
    cambios = ["%s %.0f→%.0f s" % (n, largo[n] / float(fps), nuevo[n] / float(fps)) for n in largo
               if abs(nuevo[n] - largo[n]) >= fps]
    if cambios:
        print("Zonas segun el material que hay: " + " · ".join(cambios))
    return sorted(fijas + out, key=lambda z: z[1])


def de_cabeza(it):
    """(1.8.7) La toma se ve de cabeza en DaVinci y hay que girarla 180: lo dice la orientacion medida de lo que se ve
    (it['girar'], analisis/orientacion.py); sin medida, la rotacion de 180 del archivo (el celular la marca mal)."""
    g = (it or {}).get("girar")
    if g is not None:
        return g == 180
    try:
        return abs(int(float((it or {}).get("rotacion") or 0))) % 360 == 180
    except (TypeError, ValueError):
        return False


# (3-dic, la persona eligió la propuesta 5: «la historia por capítulos») la pantalla de trabajo enseña el video que se
# arma como sus capítulos en el orden real del día (la intro, los preparativos, la ceremonia, el vals, el brindis, la
# fiesta), cada uno con su portada real; se encienden mientras colocar() pone sus planos en DaVinci
CAP_MIN_PARTE = 0.04     # un trozo de un momento del día más corto que el 4 % del video (4 a 25 s) se une al de al lado
CAP_MAX = 12             # tarjetas como mucho: se juntan los trozos más cortos de un mismo momento
CAP_ZONA = {"APERTURA": "El resumen"}
CAP_DICHO = {"bendicion": "la bendición", "anillos": "los anillos", "entrada": "la entrada", "brindis": "el brindis",
             "pastel": "el pastel", "vals": "el vals", "primer baile": "el primer baile", "primer_baile": "el primer baile",
             "baile": "bailan", "discurso": "unas palabras", "maquillaje": "el maquillaje", "beso": "un beso",
             "abrazo": "abrazos", "votos": "los votos", "sorpresa": "la sorpresa"}


def capitulos_de(intro, zonas, fps, perfil=None):
    """[{t, a, b, vivo, portada, fotos, n, seg}] del video, en orden; cada pieza queda con su «_cap» (colocar avisa
    con él). t = título, a/b = las dos líneas de abajo, portada = el archivo de su tarjeta, fotos = el abanico de un
    momento que solo tiene fotos. Un trozo corto que se une a un momento clave cuenta para su avance, no para su texto."""
    caps_p = (perfil or {}).get("capitulos") or {}

    def de_zona(z):
        x = caps_p.get(z)
        return (x[0] if isinstance(x, (list, tuple)) and x else x if isinstance(x, str) else "") \
            or CAP_ZONA.get(z) or str(z).title()

    def de_clave(c):
        return (TITULO_VIVO_BODA.get(c) if TIPO_EVENTO == "boda" else None) or TITULO_VIVO.get(c)

    grupos = [{"c": "intro", "t": "La intro", "clave": True, "ps": list(intro), "extra": [], "z": "INTRO"}] if intro else []
    for zona, _z0, _z1, piezas in zonas:
        corta = not any(p.get("en_vivo") or p.get("bloque_clave") for p in piezas)
        for p in piezas:
            if p.get("bloque_clave"):
                c = BLOQUE_TITULO.get(p["bloque_clave"], p["bloque_clave"])
            elif p.get("en_vivo"):
                c = "mensajes" if p.get("mensaje") else (p.get("clave_vivo") or "")
            elif corta and zona == "FIESTA" and _es_vals(p):     # el de 1 y 3 min: el vals de su canción
                c = "vals"
            else:
                c = ""
            t = de_clave(c) if c else None
            clave, titulo = (c, t) if t else (zona, de_zona(zona))
            if grupos and grupos[-1]["c"] == clave:
                grupos[-1]["ps"].append(p)
            else:
                grupos.append({"c": clave, "t": titulo, "clave": bool(t), "ps": [p], "extra": [], "z": zona})

    def seg(g, todo=True):
        return sum(p.get("dur_f", 0) for p in g["ps"] + (g["extra"] if todo else [])) / float(fps or 24)

    def unir(k, con):                            # el grupo k se une al de al lado (con = k - 1 o k + 1)
        g, d = grupos[k], grupos[con]
        if d["clave"] and not g["clave"]:        # a un momento clave: solo cuenta para su avance
            d["extra"] += g["ps"] + g["extra"]
        else:
            d["ps"] += g["ps"]
            d["extra"] += g["extra"]
        del grupos[k]

    def trozos():                                # los de un momento del día que aparecen más de una vez
        cuenta = collections.Counter(g["c"] for g in grupos)
        return [k for k, g in enumerate(grupos) if not g["clave"] and cuenta[g["c"]] > 1]

    def vecino(k):                               # mejor al trozo del mismo momento o a uno que no es clave
        cand = [j for j in (k - 1, k + 1) if 0 <= j < len(grupos)]
        return min(cand, key=lambda j: (grupos[j]["c"] != grupos[k]["c"], grupos[j]["clave"], j > k))

    corto_s = max(4.0, min(25.0, sum(seg(g) for g in grupos) * CAP_MIN_PARTE))
    while len(grupos) > 1:
        cortos = [k for k in trozos() if seg(grupos[k]) < corto_s]
        if not cortos and len(grupos) > CAP_MAX:
            cortos = sorted(trozos(), key=lambda k: seg(grupos[k]))[:1]
        if not cortos:
            break
        unir(cortos[0], vecino(cortos[0]))
        k = 1                                    # y los iguales que quedan juntos, en uno
        while k < len(grupos):
            if grupos[k]["c"] == grupos[k - 1]["c"]:
                unir(k, k - 1)
            else:
                k += 1
    out, vistos = [], set()
    for k, g in enumerate(grupos):
        clave, titulo, ps = g["c"], g["t"], g["ps"]
        if not g["clave"] and clave in vistos:   # el mismo momento del día otra vez (después del vals): «Sigue …»
            titulo = "Sigue " + titulo[:1].lower() + titulo[1:]
        vistos.add(clave)
        vids = [p for p in ps if p.get("tipo") != "foto"]
        fotos = [p for p in ps if p.get("tipo") == "foto"]
        s = seg(g, todo=False)
        vivo_s = sum(p.get("dur_f", 0) for p in ps if p.get("en_vivo")) / float(fps or 24)
        vivo = vivo_s > 0 and vivo_s >= 0.5 * s
        if clave == "intro":
            a, b = "%d foto%s" % (len(fotos), "" if len(fotos) == 1 else "s"), "tus mejores fotos"
        elif vivo:
            a, b = "en vivo", "con su sonido"
        elif clave == "APERTURA":
            a, b = "%d toma%s" % (len(vids), "" if len(vids) == 1 else "s"), "lo mejor del día"
        elif not vids:
            a = "%d foto%s" % (len(fotos), "" if len(fotos) == 1 else "s")
            b = "no hubo video" if any(p.get("bloque_clave") for p in ps) or g["clave"] else _min_seg(s)
        else:
            a = "%d toma%s" % (len(vids), "" if len(vids) == 1 else "s")
            visto = collections.Counter()
            for p in ps:
                try:
                    visto.update(x for x in claves_pieza(p, fps) if x in CAP_DICHO and x != clave)
                except Exception:
                    pass
            dicho = [CAP_DICHO[x] for x, _n in visto.most_common(3)]
            b = next((d for d in dicho if d.lower() not in titulo.lower()), "") or _min_seg(s)
        if vids:
            portada = max(vids, key=lambda p: (bool(p.get("en_vivo")), p.get("dur_f", 0)))
        else:
            portada = fotos[len(fotos) // 2] if fotos else None
        abanico = []
        if not vids and fotos:
            for p in (fotos[0], fotos[len(fotos) // 2], fotos[-1]):
                n_f = os.path.basename((p.get("item") or {}).get("ruta") or "")
                if n_f and n_f not in abanico:
                    abanico.append(n_f)
        n = 0
        for p in ps + g["extra"]:
            p["_cap"] = k
            n += 1
            for _off, q in p.get("cortes_vivo") or []:
                q["_cap"] = k
                n += 1
        # (4-dic) «h» = la hora del día en que empezó (la primera toma con reloj fiable; la intro no tiene): la franja
        # del día en la ventana
        horas = []
        if clave != "intro":
            for p in ps:
                it = p.get("item") or {}
                if it.get("hora") and it.get("reloj") != "dudoso":
                    try:
                        horas.append(_hora(it))
                    except Exception:
                        pass
        # (5-dic) «tomas» = los archivos de sus planos, en el orden en que van (sin repetir, 9 como mucho): la fila del
        # capítulo en la página de armado enseña CADA toma real que entra, no solo la portada
        tomas = []
        # (7-dic, la persona: «les falta la portada»: el cuadro del render y las tarjetas enseñaban el piso borroso) «ts»
        # = el segundo de cada VIDEO que de verdad entra (su «ini» + un cuarto de lo que dura: dentro del tramo aunque
        # vaya en cámara lenta); la ventana saca su miniatura de ahí y no del 40 % del archivo
        ts = {}
        for p in ps:
            n_f = os.path.basename((p.get("item") or {}).get("ruta") or "")
            if n_f and n_f not in tomas:
                tomas.append(n_f)
                if p.get("tipo") != "foto" and p.get("ini") is not None:
                    ts[n_f] = round(float(p["ini"]) + 0.25 * p.get("dur_f", 0) / float(fps or 24), 2)
        # (4-dic) «z» = el momento del día (INTRO, APERTURA, MAQUILLAJE, IGLESIA, FIESTA): su color en la línea de tiempo
        n_portada = os.path.basename(((portada or {}).get("item") or {}).get("ruta") or "")
        out.append({"t": titulo, "a": a, "b": b, "vivo": vivo, "n": n, "seg": round(seg(g), 1), "fotos": abanico,
                    "tomas": tomas[:9], "ts": {x: ts[x] for x in tomas[:9] + [n_portada] if x in ts},
                    "portada": n_portada,
                    "z": g.get("z", ""), "h": min(horas).strftime("%H:%M") if horas else ""})
    return out


def _sitio(x):
    """(mejora 2024) (pista, cuadro de inicio) de un clip de la línea, o None."""
    try:
        tt = x.GetTrackTypeAndIndex() or []
        return (int(tt[1]) if len(tt) > 1 else None, int(x.GetStart()))
    except Exception:
        return None


def emparejar(mp, devueltos, pedidos, reintentar=True):
    """(mejora 2024, 16-dic, la persona: «mejora la comunicación con DaVinci… aún más») Lo que devuelve
    AppendToTimeline con su pedido [(clipInfo, pieza)] POR SU SITIO (pista y cuadro), no por el orden: si DaVinci no pone
    uno del lote (MEDIDO en DaVinci 21.2.1: un rango al revés) deja None en su lugar de la lista y, por orden, ajustar(None)
    tumbaba la versión entera; una pista que no existe la pone en la 1 (aquí se reconoce por su cuadro). Lo que no puso se pide otra vez solo; lo que ni
    así entra queda fuera y se dice. Devuelve [(clip, (clipInfo, pieza))] en el orden del pedido."""
    devueltos = list(devueltos or [])
    if not _mejora(2024):
        return list(zip(devueltos, pedidos))
    sitios = {}
    for x in devueltos:
        k = _sitio(x)
        if k is not None:
            sitios.setdefault(k, x)
            sitios.setdefault((None, k[1]), x)
    if not sitios and len(devueltos) == len(pedidos):      # DaVinci no dijo dónde quedó: como antes
        return list(zip(devueltos, pedidos))
    pares, faltan = [], []
    for info, p in pedidos:
        x = sitios.pop((info.get("trackIndex"), int(info["recordFrame"])), None) or \
            sitios.pop((None, int(info["recordFrame"])), None)
        if x is not None:
            pares.append((x, (info, p)))
        else:
            faltan.append((info, p))
    perdidos = []
    for info, p in faltan:
        x = None
        if reintentar:
            try:
                r = mp.AppendToTimeline([info]) or []
                x = r[0] if r else None
            except Exception:
                x = None
        if x is not None:
            pares.append((x, (info, p)))
        else:
            perdidos.append(p)
    if faltan:
        dichos = [os.path.basename(str((q.get("item") or {}).get("ruta") or "?")) for q in perdidos]
        dichos = [d if len(d) <= 48 else d[:45] + "…" for d in dichos]
        print("DaVinci no puso %d de %d clips del lote: %d entraron al pedirlos solos%s." % (
            len(faltan), len(pedidos), len(faltan) - len(perdidos),
            "; quedan fuera: " + ", ".join(dichos[:4]) + ("…" if len(dichos) > 4 else "") if perdidos else ""))
        if perdidos:
            aviso("%d plano%s no entr%s a la línea (DaVinci no los aceptó): %s" % (
                len(perdidos), "s" if len(perdidos) > 1 else "", "aron" if len(perdidos) > 1 else "ó",
                ", ".join(dichos[:4])))
    orden = {id(p): k for k, (_, p) in enumerate(pedidos)}
    pares.sort(key=lambda t: orden.get(id(t[1][1]), 0))
    return pares


def _rehallar(info):
    """(16-dic, VISTO en DaVinci 21.2.1 con el 3 min de la boda 14-nov, 4 intentos seguidos: «Trimming item on V1
    because it overlaps previous items» y luego «Unable to perform action 'Clip de video … 067'»: el clip anterior
    del lote pasaba 1 cuadro por redondeo, DaVinci rehízo el 067 y el que había devuelto ya no valía —GetDuration()
    None— y ajustar() tumbaba la versión) el clip que quedó en la pista y el cuadro del pedido (±2 cuadros; primero
    el de la misma toma), o None."""
    try:
        tl_ = resolve.GetProjectManager().GetCurrentProject().GetCurrentTimeline()
        pista, cuadro = int(info.get("trackIndex") or 1), int(info["recordFrame"])
        try:
            nombre = info["mediaPoolItem"].GetName()
        except Exception:
            nombre = None
        cerca = [y for y in tl_.GetItemListInTrack("video", pista) or []
                 if abs(int(y.GetStart() or -99) - cuadro) <= 2 and y.GetDuration() is not None]
        cerca.sort(key=lambda y: (y.GetName() != nombre, abs(int(y.GetStart()) - cuadro)))
        return cerca[0] if cerca else None
    except Exception:
        return None


FPS_ESTANDAR = (23.976, 24.0, 25.0, 29.97, 30.0, 47.952, 48.0, 50.0, 59.94, 60.0, 100.0, 119.88, 120.0)
_FPS_CLIP = {}


def fps_de(c, it):
    """(18-dic, la persona: «siempre ve si el material es de 24 o 30») Los cuadros por segundo con que DaVinci cuenta los
    cuadros de ESE clip (su propiedad FPS), para pasar segundos de la toma a cuadros de la fuente. Antes se usaba el fps
    MEDIDO al analizar (cuadros / duración: 59,707 en una toma de 59,94): en un momento en vivo de 4 min la imagen y la
    voz caían ~1 s antes de lo planeado y la última palabra podía quedar fuera. Sin DaVinci, el estándar más cercano
    (24, 29,97, 30, 59,94, 60…) si está a menos del 1 %."""
    k = (id(c), str((it or {}).get("ruta") or "")) if c is not None else None
    if k is not None and k in _FPS_CLIP:
        return _FPS_CLIP[k]
    v = 0.0
    try:
        m = re.match(r"\s*([\d.]+)", str(c.GetClipProperty("FPS") or "")) if c is not None else None
        v = float(m.group(1)) if m else 0.0
    except Exception:
        v = 0.0
    if v <= 0:
        medido = float((it or {}).get("fps") or 30.0)
        cerca = min(FPS_ESTANDAR, key=lambda s: abs(s - medido))
        v = cerca if abs(cerca - medido) / cerca < 0.01 else medido
    if k is not None:
        _FPS_CLIP[k] = v
    return v


def colocar(mp, secuencia, pool, fps):
    """Coloca [(pista, frame, pieza)] en orden. Devuelve [(pieza, timeline_item)].
    Las fotos se ponen de una en una y se recortan (Resolve les da duracion fija). Los videos van en
    lotes y se ajustan al frame exacto (mezclar 29.97 y 24 fps los deja 1 frame cortos)."""
    puestos, lote = [], []
    # (3-dic, propuesta 5) cuántos planos de cada capítulo (capitulos_de) van puestos: la pantalla los enciende
    tot_cap = collections.Counter(p.get("_cap") for _, _, p in secuencia if p.get("_cap") is not None)
    hechos_cap, cap_dicho = collections.Counter(), {"k": None, "i": 0}

    def contar(p):
        k = p.get("_cap")
        if k is None or not tot_cap:
            return
        hechos_cap[k] += 1
        i, n = hechos_cap[k], tot_cap[k]
        if k != cap_dicho["k"] or i - cap_dicho["i"] >= max(1, n // 4) or i == n:
            cap_dicho.update(k=k, i=i)
            print("capitulo %d | %d/%d" % (k, i, n))

    def ajustar(x, d):
        if x.GetDuration() != d:
            x.SetRightOffset(x.GetDuration() + _der(x) - d)

    def vaciar():
        if lote:
            r = mp.AppendToTimeline([i for i, _ in lote]) or []
            for x, (info_x, p) in emparejar(mp, r, lote):    # (mejora 2024) por su sitio, no por el orden
                if x.GetDuration() is None:          # (16-dic) DaVinci lo rehízo: el que quedó en su sitio
                    x = _rehallar(info_x)
                    if x is None:
                        aviso("DaVinci no dejó tocar un plano de %s: queda como lo puso" % os.path.basename(
                            str((p.get("item") or {}).get("ruta") or "?"))[:60])
                        continue
                if p.get("vel", 1.0) < 1.0:
                    p["lento_ok"] = poner_lento(x, p)
                elif p.get("vel", 1.0) > 1.0:            # (1.9.1) el tramo rapido de un speed ramp
                    p["rapido_ok"] = poner_rapido(x, p)
                ajustar(x, p["dur_f"])
                if de_cabeza(p.get("item")):
                    # (1.8.7, NUESTRA BODA: 4 planos salian al reves) el celular grabado de cabeza trae «rotacion
                    # -180» y DaVinci no la aplica (la de 90 si): se gira aqui
                    try:
                        x.SetProperty("RotationAngle", 180.0)
                    except Exception:
                        pass
                puestos.append((p, x))
                if not p.get("trozo_k"):          # (2015) un plano partido cuenta una vez
                    contar(p)
            del lote[:]

    for pista, pos, p in secuencia:
        c = pool.get(os.path.normcase(p["item"]["ruta"]))
        if c is None:
            continue
        d = p["dur_f"]
        if p["tipo"] == "foto":
            vaciar()
            r = mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": 0, "endFrame": d - 1,
                                      "mediaType": 1, "trackIndex": pista, "recordFrame": pos}]) or []
            if r:
                ajustar(r[0], d)
                if p.get("relleno"):            # foto dentro del video: zoom lento para que no quede quieta
                    try:
                        r[0].SetProperty("DynamicZoomEnabled", True)
                        r[0].SetProperty("DynamicZoomEase", resolve.DYNAMIC_ZOOM_EASE_IN_AND_OUT)
                    except Exception:
                        pass
                puestos.append((p, r[0]))
                contar(p)
        else:
            vf = fps_de(c, p["item"])
            vel = p.get("vel", 1.0)
            if p.get("sincro"):                  # se le ve hablar con su voz: a velocidad real
                vel = 1.0
                p.pop("vel", None)
            elif CONFORMAR_30_A_24 and vel >= 1.0 and fps == 24 and 28.0 <= float(vf or 0) <= 31.0 and \
                    not p.get("rampa"):              # (1.9.1) los tramos de un speed ramp van a su velocidad
                vel = p["vel"] = fps / float(vf)     # 30 c/s en 24: al 80 % se ven todos los cuadros, sin saltos
                p["conformado"] = True
            # lento: Resolve conserva el largo en la timeline y usa menos fuente (desde el inicio); se centra la
            # parte que se ve en el medio de la ventana elegida. (1.9.1) Los tramos de un speed ramp, justo donde
            # dicen (van seguidos en la toma)
            if p.get("ini_exacto"):
                s = int(round(p["ini"] * vf))
            else:
                s = int(round((p["ini"] + d / float(fps) * (1.0 - vel) / 2.0) * vf))
            s = max(0, s)       # (6-dic) nunca antes del primer cuadro (un plano fundido lleva su ventana al borde)
            n = max(1, int(math.ceil(d * vf / float(fps) - 1e-6)))
            # (1.9.46) el tramo rescatado (Motion Deblur de DaVinci: motor.rescatar_movidas): si el plano cae dentro,
            # va la copia nitida, que empieza en el segundo «a» de la toma
            base_toma = 0                        # (15-dic) cuadro de la toma original donde empieza la copia usada
            resc = (p.get("item") or {}).get("rescate")
            if resc:
                c2 = pool.get(os.path.normcase(resc.get("ruta") or ""))
                a_r, b_r = int(round(float(resc["a"]) * vf)), int(round(float(resc["b"]) * vf))
                if c2 is not None and a_r <= s and s + n <= b_r:
                    c, s = c2, s - a_r
                    p["rescatada"] = True
                    base_toma = a_r
            # (30-nov, VISTO en el de 30 min de la boda: «pantallazos negros»: un hueco de 4 cuadros en 13:39) si el
            # plano pide cuadros despues del final de la toma, DaVinci lo corta y queda negro: se corre hacia atras lo
            # justo (hasta medio segundo; nunca donde se le ve hablar: perderia la sincronia con su voz)
            if not p.get("sincro"):
                try:
                    tot = int(float(c.GetClipProperty("Frames") or 0))
                except Exception:
                    tot = 0
                if tot and s + n > tot and s + n - tot <= int(vf * 0.5) + 1:
                    s = max(0, tot - n)
            # (15-dic, la persona: «no estabiliza bien los videos y sale todo gelatinoso, tambalea todo»; MEDIDO en el
            # 15 min de la boda 5-dic: el temblor del video entregado era 1,3-2 veces el de la toma SIN tocar) el clip no
            # empieza en p["ini"]: a 30 c/s en una línea de 24 va al 80 % y se CENTRA en su ventana (arriba), y al final
            # de la toma se corre hacia atrás. Lo que sigue cuadro a cuadro (estabilizador, franja 9:16) usaba p["ini"] y
            # quedaba 0,2-1,5 s corrido: la corrección no quitaba el temblor, sumaba otro. Aquí queda el segundo REAL.
            p["ini_visto"] = (s + base_toma) / float(vf)
            partes = _partir_para_estabilizar(p, c, s, base_toma, vf, vel, pista, pos, fps)
            if partes:
                lote.extend(partes)
            else:
                lote.append(({"mediaPoolItem": c, "startFrame": s, "endFrame": s + n - 1,
                              "mediaType": 1, "trackIndex": pista, "recordFrame": pos}, p))
            if len(lote) >= 60:
                vaciar()
    vaciar()
    if tot_cap:
        print("capitulos puestos | %d" % len(puestos))
    return puestos


def _fps_exacto(f):
    """29,97 / 59,94 / 23,976 -> 30000/1001, 60000/1001, 24000/1001 (lo que usa DaVinci); los demás, tal cual."""
    f = float(f)
    for n in (24, 30, 48, 60, 120):
        if abs(f - n / 1.001) < 0.006:
            return n / 1.001
    return f


def inicios_trozos(s, offs, vf, vel, fps):
    """(2015) Cuadro de la toma donde empieza cada trozo (offs: dónde empieza cada uno en cuadros de la línea; el primero
    0) para que en DaVinci cada trozo siga EXACTO donde acabó el anterior. DaVinci guarda el inicio de un clip en cuadros
    ENTEROS de la línea, izq = piso(inicio / r) (MEDIDO en el 15 min de prueba: 14 de 14 cortes; redondear cada trozo por
    su lado dejaba 3 corridos un cuadro), así que hace falta izq_k = izq_0 + offs[k] (se acumula en enteros de la línea):
    de los cuadros enteros de la toma que caen en ese cuadro de la línea con margen (con 29,97 y con 30000/1001) se toma
    el más cercano a donde seguiría la toma sin cortar; el primero, si cae en un borde, se corre al medio (menos de un
    cuadro). 1:1 (r = 1: conformado al 80 % o mismos fps) DaVinci guarda el cuadro de la toma tal cual: inicio + offs."""
    s = int(s)
    rs = [float(vf) * float(vel) / float(fps), _fps_exacto(vf) * float(vel) / float(fps)]
    if min(abs(x - 1.0) for x in rs) < 1e-6:
        return [s + int(o) for o in offs]
    ancho = int(math.ceil(max(rs))) + 2

    def cae(m, L, eps):
        return all(L + eps <= m / x < L + 1 - eps for x in rs)

    def elegir(x, L):
        for eps in (0.01, 0.0):
            cands = [m for m in range(int(math.floor(x)) - ancho, int(math.ceil(x)) + ancho + 1)
                     if m >= 0 and cae(m, L, eps)]
            if cands:
                return min(cands, key=lambda m: (abs(m - x), m))
        return max(0, int(round(x)))

    L0 = int(math.floor(s / rs[1] + 1e-9))
    s0 = s if cae(s, L0, 0.25) else elegir((L0 + 0.5) * rs[1], L0)
    return [elegir(s0 + int(o) * rs[1], L0 + int(o)) if o else s0 for o in offs]


def _partir_para_estabilizar(p, c, s, base_toma, vf, vel, pista, pos, fps):
    """(2015) Los clips de un plano largo partido en trozos (trozos_estab), o None si va entero: cada trozo empieza en el
    cuadro de la toma donde acaba el anterior y lleva trozo_id (sin transición entre ellos), trozo_tramo (todo lo que se
    ve: mismo color y misma franja 9:16), trozo_grupo (los unidos por cortes a la vista: mismo acercamiento y corrección
    empalmada) y estabilizar (los que se ven). Solo si el plano se iba a estabilizar o algún trozo tiembla."""
    if not _trozos_activos():
        return None
    try:
        r = float(vf) * float(vel) / float(fps)
        # solo donde se sabe seguir exacto (inicios_trozos): 1:1 o a velocidad real con más cuadros que la línea
        if not (abs(r - 1.0) < 1e-3 or (abs(float(vel) - 1.0) < 1e-6 and r > 1.0)):
            return None
        trozos = trozos_estab(p, r, fps)
        if not trozos:
            return None
        tid = "t%d_%d" % (pista, pos)
        tramo = (p["ini_visto"], p["dur_f"] / float(fps) * float(vel))
        qs, g = [], 0
        inicios = inicios_trozos(s, [t_[0] for t_ in trozos], vf, vel, fps)
        for k, (o, dk, a_vista, se_ve) in enumerate(trozos):
            if k and not a_vista:
                g += 1
            sk = inicios[k]
            q = dict(p, dur_f=dk, ini=float(p.get("ini") or 0.0) + (sk - s) / float(vf),
                     ini_visto=(sk + base_toma) / float(vf), trozo_id=tid, trozo_k=k, trozo_grupo="%s_%d" % (tid, g),
                     trozo_tramo=tramo, trozo_a_vista=a_vista, trozo_se_ve=se_ve)
            q.pop("cortes_vivo", None)
            qs.append((q, sk, o))
        if not any(q["trozo_se_ve"] for q, _, _ in qs):
            return None                          # todo tapado por los planos de apoyo: no se ve, no hace falta
        if not p.get("estabilizar"):
            sin = [dict(q) for q, _, _ in qs]
            for q in sin:
                q.pop("estabilizar", None)
            if not any(_tiembla(q, fps) for q in sin):
                return None
        # un grupo (cortes a la vista) va entero aunque un trozo no se vea; uno escondido por los dos lados y sin nada
        # a la vista, sin estabilizar
        vistos = collections.Counter(q["trozo_grupo"] for q, _, _ in qs if q["trozo_se_ve"])
        tam = collections.Counter(q["trozo_grupo"] for q, _, _ in qs)
        for q, _, _ in qs:
            q["estabilizar"] = bool(vistos[q["trozo_grupo"]])
            q["trozo_en_grupo"] = tam[q["trozo_grupo"]]
        try:
            tot = int(float(c.GetClipProperty("Frames") or 0))
        except Exception:
            tot = 0
        out = []
        for q, sk, o in qs:
            nk = max(1, int(math.ceil(q["dur_f"] * vf / float(fps) - 1e-6)))
            if tot and sk + nk > tot:
                nk = max(1, tot - sk)            # el último no pide cuadros después del final de la toma
            out.append(({"mediaPoolItem": c, "startFrame": sk, "endFrame": sk + nk - 1, "mediaType": 1,
                         "trackIndex": pista, "recordFrame": pos + o}, q))
        return out
    except Exception as ex:
        aviso("No se pudo partir un plano largo para estabilizarlo (%s); va entero." % ex)
        return None


def poner_lento(x, p):
    """Camara lenta de Resolve Studio: velocidad p['vel'] y, si el video es de 24-30 fps, Speed Warp (IA) para
    inventar los cuadros que faltan; con 60 fps alcanza con los cuadros reales."""
    try:
        ok = bool(x.SetSpeed({"Percentage": round(p["vel"] * 100.0, 2), "PitchCorrection": False,
                              "StretchKeyframesToFit": False, "RippleTimeline": False}))
    except Exception:
        ok = False
    # (mejora 2313) también una de 48 c/s o más si va tan lenta que le faltan cuadros (el final sin lo sucio)
    if ok and ((p["item"].get("fps") or 30) < 48 or p.get("warp")) and not p.get("conformado"):
        try:
            x.SetProperty("RetimeProcess", resolve.RETIME_OPTICAL_FLOW)
            x.SetProperty("MotionEstimation", resolve.MOTION_EST_SPEED_WARP_BETTER if SPEED_WARP_MEJOR else
                          getattr(resolve, "MOTION_EST_SPEED_WARP_FASTER", resolve.MOTION_EST_SPEED_WARP_BETTER))
        except Exception:
            pass
    return ok


def marcar_rampas(zonas, fps, ver, golpes, plan):
    """(1.9.1, la persona: «agrega la opción en Tráiler de speed ramp»; eligio «en los videos» y «pocas, en momentos
    clave») SPEED RAMP: en unas pocas tomas de accion (la entrada, el baile, el brindis...) el plano va a velocidad
    normal, se ACELERA de golpe y cae en CAMARA LENTA justo en un golpe de la musica, como en los trailers de boda de
    ahora. DaVinci no deja curvas de velocidad por script (TimelineItem.SetSpeed es UNA velocidad por clip): el plano
    se parte en tres tramos SEGUIDOS de la misma toma (normal / RAMPA_RAPIDO con mezcla de cuadros / lento como la
    camara lenta de siempre), sin fundidos entre ellos (transiciones), sin acercamientos ni estabilizador distintos, con
    el mismo color (cdl_para) y la misma franja 9:16 (adaptar_vertical): se ve como una sola toma que cambia de
    velocidad. Si el plano es corto (los de 1 y 3 min duran 1-2 s) se junta con el siguiente y la camara lenta empieza
    en el corte que habia, que ya cae en un golpe (al_ritmo). Solo en tomas firmes (Speed Warp deforma lo que tiembla)
    con material bueno de sobra. Va despues de marcar_efectos. Devuelve cuantas puso."""
    if not SPEED_RAMP:
        return 0
    cuantas = RAMPAS_POR_VERSION.get(ver["sufijo"], 2)
    separacion = int(float(ver["seg"]) / (cuantas + 1) / 2.0 * fps)      # que no queden juntas
    golpes = sorted(golpes or [])
    def rango(p):
        """Lo que ocupa el plano en su toma (un lento, toda su ventana: lo que se ve va centrado en ella)."""
        ini = float(p.get("ini") or 0.0)
        return (ini, ini + p["dur_f"] / float(fps) * max(1.0, float(p.get("vel") or 1.0)))
    usados = {}                                    # ruta -> [(ini, fin)] de todos los planos de la version
    for _n, _a, _b, piezas in zonas:
        for p in piezas:
            if p.get("tipo") != "foto" and p.get("item"):
                usados.setdefault(p["item"]["ruta"], []).append(rango(p))

    def libre(v, a, b, propio):
        """El tramo [a, b] de la toma es bueno (utiles) y ningun otro plano de la version lo usa."""
        if not any(u0 <= a + 1e-3 and b <= u1 + 1e-3 for u0, u1 in plan.utiles(v)):
            return False
        return not any(x0 < b and a < x1 for x0, x1 in usados.get(v["ruta"], []) if (x0, x1) not in propio)

    def no_sirve(p):
        # (un plano que iba en camara lenta tambien sirve: la rampa termina en esa misma camara lenta)
        return (p.get("tipo") != "video" or p.get("sincro") or p.get("habla") or p.get("heroe")
                or p.get("final") or p.get("intro") or p.get("rampa") or p.get("multicam") or p.get("estabilizar")
                or p.get("dron_clave") or de_cabeza(p.get("item")) or _lenta_grabada(p.get("item")))
    cand = []
    for zi, (nombre, z0, _z1, piezas) in enumerate(zonas):
        if nombre not in RAMPA_ZONAS:
            continue
        inicios = _inicios(piezas, z0)
        for k, p in enumerate(piezas):
            if no_sirve(p) or (k + 1 < len(piezas) and piezas[k + 1].get("multicam")):
                continue
            v = p["item"]
            D, junta = p["dur_f"], 0
            if D < RAMPA_MIN_S * fps:                     # corto: se junta con el siguiente (un plano menos)
                q = piezas[k + 1] if k + 1 < len(piezas) else None
                if q is None or q.get("sincro") or q.get("habla") or q.get("final") or q.get("heroe") or \
                        q.get("rampa") or q.get("multicam") or q.get("intro") or \
                        (k + 2 < len(piezas) and piezas[k + 2].get("multicam")):
                    continue
                D, junta = D + q["dur_f"], 1
            if not (RAMPA_MIN_S * fps <= D <= RAMPA_MAX_S * fps):
                continue
            # donde empieza la camara lenta: el corte que habia (si se junto: ya cae en un golpe) o un golpe entre el
            # 40 y el 70 % del plano
            if junta:
                lento_desde, al_golpe = p["dur_f"], True
            else:
                lo_f, hi_f = int(D * RAMPA_LENTO_DESDE[0]), int(D * RAMPA_LENTO_DESDE[1])
                en_golpe = [g - inicios[k] for g in golpes if lo_f <= g - inicios[k] <= hi_f]
                lento_desde = min(en_golpe, key=lambda x: abs(x - D * 0.52)) if en_golpe else int(D * 0.52)
                al_golpe = bool(en_golpe)
            d2 = int(round(min(RAMPA_RAPIDO_S[1], max(RAMPA_RAPIDO_S[0], lento_desde / float(fps) * 0.3)) * fps))
            d1, d3 = lento_desde - d2, D - lento_desde
            if d1 < int(0.35 * fps) or d3 < int(0.8 * fps):
                continue
            vf = float(v.get("fps") or 30)
            vel3 = 0.4 if vf >= 48 else 0.5
            ini1 = float(p.get("ini") or 0.0)
            ini2 = ini1 + d1 / float(fps)
            ini3 = ini2 + d2 / float(fps) * RAMPA_RAPIDO
            fin = ini3 + d3 / float(fps) * vel3
            propio = {rango(p)}
            if not libre(v, ini1, fin, propio):
                continue
            # la camara lenta en una toma firme (con Speed Warp, lo que tiembla o barre se deforma)
            natural = vf >= 48
            pan = [math.hypot(x[0], x[1]) for x in (v.get("vista") or {}).get("pan") or []]
            if plan.media(v.get("temblor") or [], ini3, fin - ini3) > (LENTO_TEMBLOR_MAX if natural else LENTO_TEMBLOR_WARP) \
                    or plan.media(pan, ini3, fin - ini3) > (BARRIDO_MAX / 2.0 if natural else LENTO_BARRIDO_WARP):
                continue
            ia = v.get("ia") or {}
            clave = bool(set(ia.get("etiquetas") or []) & RAMPA_ETIQUETAS)
            puntos = plan.media(plan.emocion(v), ini1, fin - ini1) + (0.6 if clave else 0.0) + \
                (0.3 if v.get("prota") else 0.0) + 0.2 * float(ia.get("belleza") or 5) / 10.0 + \
                (0.2 if al_golpe else 0.0)
            cand.append((puntos, zi, k, junta, d1, d2, d3, vel3, ini1, ini2, ini3, fin, inicios[k]))
    puestas, donde = 0, []
    for puntos, zi, k, junta, d1, d2, d3, vel3, ini1, ini2, ini3, fin, pos in sorted(cand, key=lambda c: -c[0]):
        if puestas >= cuantas:
            break
        if any(abs(pos - x) < separacion for x in donde):
            continue
        nombre, z0, z1, piezas = zonas[zi]
        # (al partir otro plano de la zona los indices cambian, las posiciones en la linea no): se busca de nuevo
        ins = _inicios(piezas, z0)
        k = next((i for i, p in enumerate(piezas) if ins[i] == pos and not p.get("rampa")
                  and abs(float(p.get("ini") or 0) - ini1) < 1e-6), None)
        if k is None:
            continue
        p = piezas[k]
        if junta:
            q = piezas[k + 1] if k + 1 < len(piezas) else None
            if q is None or any(q.get(c) for c in ("rampa", "sincro", "habla", "final", "heroe", "multicam", "intro")):
                continue
        # lo que ya tomo otra rampa de la misma toma
        if not libre(p["item"], ini1, fin, {rango(p)}):
            continue
        usados.setdefault(p["item"]["ruta"], []).append((ini1, fin))
        rid = "r%d_%d" % (zi, pos)
        tramo = (ini1, fin - ini1)
        base = {c: p[c] for c in p if c not in ("vel", "zoom", "estabilizar", "lento_natural", "conformado")}
        comun = {"rampa_id": rid, "rampa_tramo": tramo, "ini_exacto": True, "estabilizar": False}
        partes = [dict(base, dur_f=d1, ini=ini1, rampa=1, **comun),
                  dict(base, dur_f=d2, ini=ini2, vel=RAMPA_RAPIDO, rampa=2, **comun),
                  dict(base, dur_f=d3, ini=ini3, vel=vel3, rampa=3, **comun)]
        piezas[k:k + 1 + junta] = partes
        donde.append(pos)
        puestas += 1
    return puestas


def poner_rapido(x, p):
    """(1.9.1) El tramo rapido de un speed ramp: velocidad p['vel'] (2,5x) con mezcla de cuadros (deja la estela del
    movimiento, como un barrido) en vez de saltar cuadros. Como la camara lenta: DaVinci conserva el largo del clip en
    la linea y usa mas toma desde su inicio."""
    try:
        ok = bool(x.SetSpeed({"Percentage": round(p["vel"] * 100.0, 2), "PitchCorrection": False,
                              "StretchKeyframesToFit": False, "RippleTimeline": False}))
    except Exception:
        ok = False
    if ok:
        try:
            x.SetProperty("RetimeProcess", resolve.RETIME_FRAME_BLEND)
        except Exception:
            pass
    return ok


LENTO_AGRANDADA_MAX = 1.25    # (mejora 1676) agrandada más que esto en la línea, la toma no va en lento inventado


def _agrandada(v):
    """(16-dic, mejora 1676 de las 1000: «el lento no se suma al zoom digital») Cuánto se agranda la toma en la línea:
    en el 9:16, una horizontal (no el dron) llena los 1920 de alto con su lado corto (1080p: ×1,78). 1 si no se
    agranda. Una cámara lenta inventada (Speed Warp) sobre una imagen agrandada sale blanda y con artefactos."""
    if not VERTICAL or v.get("tipo") == "dron" or not v.get("horizontal", True) or v.get("ladeada"):
        return 1.0
    corto = min(float(v.get("ancho") or 0), float(v.get("alto") or 0))
    return 1920.0 / corto if corto > 0 else 1.0


def marcar_acercados(zonas):
    """Pone p['zoom'] = ACERCAR en uno de cada dos planos que salen del MISMO video dentro de una zona (el 2.o, el
    4.o...). Los de dron, las fotos y los que van sincronizados con una voz no se tocan. Devuelve cuantos."""
    n = 0
    for nombre, _, _, piezas in zonas:
        veces = {}
        for p in piezas:
            it = p["item"]
            if p["tipo"] != "video" or p.get("sincro") or p.get("rampa") or (it.get("ancho") or 0) < ACERCAR_ANCHO_MIN:
                continue                         # (1.9.1) un speed ramp no cambia de encuadre a la mitad
            if VERTICAL and it.get("horizontal", True) and \
                    min(float(it.get("ancho") or 0), float(it.get("alto") or 0)) * 9.0 / 16.0 / ACERCAR < 1080:
                continue                         # (1.9.1) en 9:16 ya se ve un tercio: acercar mas lo estiraria
            k = veces.get(it["ruta"], 0)
            veces[it["ruta"]] = k + 1
            if k % 2 == 1:
                p["zoom"] = ACERCAR
                n += 1
    return n


def acercar(puestos):
    """Aplica el acercamiento marcado (despues de estabilizar, que puede tocar el encuadre)."""
    n = 0
    for p, x in puestos:
        e = p.get("encuadre")                    # (1.8.7) quien habla enfocado / la aerea centrada
        if e:
            try:
                z, pan, tilt = e
                n += bool(x.SetProperty("ZoomX", z) and x.SetProperty("ZoomY", z))
                x.SetProperty("Pan", float(pan))
                x.SetProperty("Tilt", float(tilt))
            except Exception:
                pass
            continue
        z = p.get("zoom")
        if not z:
            continue
        try:
            n += bool(x.SetProperty("ZoomX", z) and x.SetProperty("ZoomY", z))
        except Exception:
            pass
    return n


# ResolveFX que llena las franjas con la propia imagen ampliada y desenfocada. Su nombre Y su id cambian con el idioma
# de DaVinci (visto el 2026-11-16: «Resolve FX/ResolveFX – Estilizado/Relleno»); en otro idioma no se encuentra y los
# verticales siguen recortados + Smart Reframe.
RELLENO_LADOS = ("blanking fill", "relleno")


def _efecto_relleno():
    """Id del ResolveFX «Blanking Fill» («Relleno») en este DaVinci, o None."""
    try:
        for e in resolve.GetEffectsList("video") or []:
            if e.get("category") == "ofx" and (e.get("name") or "").strip().lower() in RELLENO_LADOS:
                return e.get("id")
    except Exception:
        pass
    return None


GIRO_LADEADA = {90: 90.0, 270: -90.0}        # it["ladeada"] (grados antihorarios para verla derecha) -> RotationAngle


def enderezar(p, x):
    """(26-nov) Una toma grabada con el celular ACOSTADO que el archivo marca como vertical (it['ladeada'] = 90 | 270,
    analisis/orientacion.py): DaVinci la ve como un clip vertical con la imagen acostada. Se ajusta entera al alto de
    la linea (Scaling = FIT: 607 x 1080 en 1920 x 1080), se gira y se agranda alto/ancho de la linea x largo/corto de
    la toma (16/9 x ... = lo justo para llenar el cuadro, sin recortar nada en un 16:9). Sin acercar ni estabilizar
    (como los verticales vestidos). True si quedo."""
    it = p["item"]
    tl_w, tl_h = 16.0, 9.0                       # solo se llama en la linea horizontal
    try:
        w, h = float(it.get("ancho") or 16), float(it.get("alto") or 9)
        largo, corto = max(w, h), min(w, h)
        # ajustada al alto mide (tl_h * corto / largo) x tl_h; girada, tl_h x (tl_h * corto / largo): para llenar
        z = max(tl_w / tl_h, tl_h / (tl_h * corto / largo))
        if not x.SetProperty("Scaling", resolve.SCALE_FIT):
            x.SetProperties({"Scaling": resolve.SCALE_FIT})
        ok = bool(x.SetProperty("RotationAngle", GIRO_LADEADA.get(int(it["ladeada"]), 0.0)))
        ok = bool(x.SetProperty("ZoomX", z) and x.SetProperty("ZoomY", z)) and ok
        p["vestido"] = p["enderezado"] = True
        p["estabilizar"] = False
        p.pop("zoom", None)
        p.pop("encuadre", None)
        return ok
    except Exception:
        return False


def vestir_verticales(puestos):
    """Lo grabado en vertical dentro de la linea horizontal entra ENTERO (ajustado al alto: no se le corta la cabeza
    ni los pies a nadie) y los lados se llenan con su propia imagen ampliada y desenfocada (ResolveFX Blanking Fill),
    como se hace a mano con un video de celular. A esos planos no se les acerca ni se les estabiliza (se moveria el
    recuadro). Devuelve cuantos vistio; si DaVinci no trae el efecto, quedan como estaban (llenando el cuadro)."""
    efecto, n = None, 0
    for p, x in puestos:
        if p["item"].get("horizontal", True):
            continue
        if p["tipo"] != "foto" and p["item"].get("ladeada"):
            enderezar(p, x)
            continue
        if efecto is None:
            efecto = _efecto_relleno() or ""
        if not efecto:
            break
        try:
            if x.AddEffect("ofx", efecto) is None:
                continue
            if not x.SetProperty("Scaling", resolve.SCALE_FIT):
                x.SetProperties({"Scaling": resolve.SCALE_FIT})
            p["vestido"] = True
            p["estabilizar"] = False
            p.pop("zoom", None)
            n += 1
        except Exception:
            pass
    return n


def reencuadrar(project, puestos, limite_s=180.0):
    """Videos verticales en la linea horizontal que NO se pudieron vestir (vestir_verticales): llenan la pantalla
    recortados (SCALE_FILL) y el reencuadre inteligente de Resolve Studio (Smart Reframe) sigue a la persona para
    que el recorte no le corte la cabeza. Devuelve cuantos se reencuadraron."""
    t0, n = time.time(), 0
    for p, x in puestos:
        if p["tipo"] == "foto" or p["item"].get("horizontal", True) or p.get("vestido") \
                or time.time() - t0 > limite_s:
            continue
        try:
            if x.SmartReframe():
                fin = time.time() + 30.0
                while time.time() < fin:                 # trabaja en segundo plano: se espera a que termine
                    est = project.GetSmartReframeStatus() or {}
                    if str(est.get("JobStatus", "")).lower() not in ("running", "queued", "inprogress", "in progress"):
                        break
                    time.sleep(0.3)
                n += 1
        except Exception:
            pass
    return n


VELO_PLANTILLA = 0.30             # oscuridad del velo bajo los titulos propios de la plantilla (0 = sin velo)


def velos_plantilla(tl, mp, png, fps, intro_f=0):
    """Los titulos propios de la plantilla (la firma, el titulo grande, la frase de la intro) son de trazo fino y
    blancos: sobre un vestido claro o un cielo no se leen. No se pueden redisenar (son macros de titulos), asi que
    en la linea del evento se baja un poco la luz de la imagen MIENTRAS estan en pantalla: un velo oscuro en la
    pista TEXTOS, que queda por debajo de ellos y por encima del video. La plantilla no se toca.
    Devuelve cuantos velos puso."""
    if png is None or VELO_PLANTILLA <= 0:
        return 0
    st = tl.GetStartFrame()
    pt = pista(tl, "video", PISTA_TEXTOS, 3)
    tl.SetTrackLock("video", pt, False)
    ocupado = [(x.GetStart() - st, x.GetEnd() - st) for x in tl.GetItemListInTrack("video", pt) or []]
    tramos = []
    for t in range(pt + 1, tl.GetTrackCount("video") + 1):
        nombre_pista = (tl.GetTrackName("video", t) or "").upper()
        if "TITULO" not in nombre_pista and "TEXTO" not in nombre_pista:
            continue                                         # barras de cine, brillos, ajustes: no son textos
        for x in tl.GetItemListInTrack("video", t) or []:
            a, b = x.GetStart() - st, x.GetEnd() - st
            if x.GetMediaPoolItem() is not None or not x.GetClipEnabled() or a < intro_f or b - a < fps:
                continue
            tramos.append((a, b))
    tramos.sort()
    juntos = []
    for a, b in tramos:                                      # titulos seguidos: un solo velo
        if juntos and a - juntos[-1][1] <= fps:
            juntos[-1] = (juntos[-1][0], max(b, juntos[-1][1]))
        else:
            juntos.append((a, b))
    n = 0
    for a, b in juntos:
        a, b = max(0, a - int(0.25 * fps)), b + int(0.25 * fps)
        if any(x0 < b and a < x1 for x0, x1 in ocupado):
            continue
        r = mp.AppendToTimeline([{"mediaPoolItem": png, "startFrame": 0, "endFrame": b - a - 1, "trackIndex": pt,
                                  "recordFrame": st + a, "mediaType": 1}])
        it = r[0] if r else None
        if it is None:
            continue
        if it.GetDuration() != b - a:
            it.SetRightOffset(_der(it) + it.GetDuration() - (b - a))
        try:
            it.SetName("VELO PLANTILLA")
        except Exception:
            pass
        comp = it.GetFusionCompByIndex(1) or it.AddFusionComp()
        if comp is None:
            continue
        comp.Lock()
        try:
            velo = comp.FindTool("Velo") or comp.AddTool("Background", -32768, -32768)
            velo.SetAttrs({"TOOLS_Name": "Velo"})
            velo.SetInput("UseFrameFormatSettings", 1)
            for k, v in (("TopLeftRed", 0.0), ("TopLeftGreen", 0.0), ("TopLeftBlue", 0.0),
                         ("TopLeftAlpha", VELO_PLANTILLA)):
                velo.SetInput(k, v)
            comp.FindTool("MediaOut1").ConnectInput("Input", velo)
        finally:
            comp.Unlock()
        try:
            it.SetFades({"FadeIn": int(0.4 * fps), "FadeOut": int(0.4 * fps)})
        except Exception:
            pass
        ocupado.append((a, b))
        n += 1
    return n


def legibilidad_plantilla(tl):
    """Los textos PROPIOS de la plantilla (la firma, el titulo grande, la frase de la intro) son de trazo fino y se
    pierden sobre un vestido claro o un cielo. En la linea del evento (la plantilla no se toca) se les enciende un
    halo oscuro suave con los elementos de sombreado del propio Text+. Devuelve cuantos textos se tocaron."""
    n = 0
    for t in range(1, tl.GetTrackCount("video") + 1):
        if (tl.GetTrackName("video", t) or "").strip().upper() in (PISTA_VIDEOS, PISTA_FOTOS, PISTA_TEXTOS):
            continue
        for it in tl.GetItemListInTrack("video", t) or []:
            try:
                comp = it.GetFusionCompByIndex(1)
            except Exception:
                comp = None
            if comp is None:
                continue
            for herr in (comp.GetToolList(False, "TextPlus") or {}).values():
                try:
                    if not isinstance(herr.GetInput("StyledText"), str) or not herr.GetInput("StyledText").strip():
                        continue
                    herr.SetInput("Enabled3", 1)             # elemento 3: halo oscuro centrado
                    herr.SetInput("ElementShape3", 0)
                    for k in ("Red3", "Green3", "Blue3"):
                        herr.SetInput(k, 0.0)
                    herr.SetInput("Opacity3", 0.7)
                    herr.SetInput("SoftnessX3", 7.0)
                    herr.SetInput("SoftnessY3", 7.0)
                    herr.SetInput("Offset3", {1: 0.0, 2: 0.0, 3: 0.0})
                    n += 1
                except Exception:
                    pass
    return n


ZOOM_TITULO_VERTICAL = 1.5        # cuanto se agrandan en 9:16 los titulos de la plantilla ya ajustados al ancho
# (18-nov, boda vista cuadro a cuadro) con 1,5 para todos «NUESTRA BODA» (mayusculas, ocupa el ancho del 16:9) se salia
# por los lados y «Un sueño que empieza» / «Cindy & Dereck» (manuscrita, un tercio del ancho) quedaban diminutos
ZOOM_TITULO_V_ANCHO = 1.12        # titulos en MAYUSCULAS (ocupan todo el ancho): enteros dentro del 9:16
# frases y nombres (minusculas / manuscrita): segun su largo, que ocupen ~88 % del ancho. MEDIDO en DaVinci (boda):
# «Un sueño que empieza» (20 letras) a 2,3 ocupaba 1,15 del ancho y se cortaba -> ancho = 0,025 x letras x zoom
ANCHO_POR_LETRA_V = 0.025
ANCHO_FRASE_V = 0.88
# titulos propios (disenar_titulo) en 9:16: el Size de Text+ va contra el ANCHO del cuadro. MEDIDO (boda): «Cindy &
# Dereck» (14 letras) a 0,30 ocupaba ~105 % del ancho (se salia) -> ancho = 0,25 x letras x tamano
ANCHO_SCRIPT_V = 0.25
TAM_V_MAX = 0.30
SUB_V = 1.6                       # el subtitulo en mayusculas espaciadas, tambien mas grande en 9:16
FRASE_UNA_LINEA_V = 20            # frase mas larga que esto: en dos lineas en 9:16
Y_FRASE_V = 0.27                  # altura de las frases en 9:16 (0,19 quedaba bajo los botones del celular)
ZOOM_TITULO_V_MIN = 1.0
ZOOM_TITULO_V_MAX = 2.2


def _zoom_vertical(comp):
    """Cuanto agrandar en 9:16 un titulo de la plantilla segun su texto (ver ZOOM_TITULO_V_*)."""
    textos = []
    try:
        for herr in (comp.GetToolList(False, "TextPlus") or {}).values():
            txt = herr.GetInput("StyledText")
            if isinstance(txt, str) and txt.strip():
                textos.append(txt.strip())
    except Exception:
        pass
    if not textos:                  # macros (mWedding): el texto esta en una entrada «...StyledText» de la macro
        try:
            for herr in (comp.GetToolList(False) or {}).values():
                for inp in (herr.GetInputList() or {}).values():
                    iid = (inp.GetAttrs() or {}).get("INPS_ID", "")
                    if iid.endswith("StyledText"):
                        txt = herr.GetInput(iid)
                        if isinstance(txt, str) and txt.strip():
                            textos.append(txt.strip())
        except Exception:
            pass
    if not textos:
        return ZOOM_TITULO_VERTICAL
    principal = max(textos, key=len)
    letras = [c for c in principal if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) > 0.8 * len(letras):
        return ZOOM_TITULO_V_ANCHO
    z = ANCHO_FRASE_V / (ANCHO_POR_LETRA_V * max(1, len(principal)))
    return max(ZOOM_TITULO_V_MIN, min(ZOOM_TITULO_V_MAX, z))


ZOOM_MULTITEXT_V = 1.6            # (18-nov, mirado en DaVinci) «UN FILM DE / CINEMA PRODUCTIONS» a ~75 % del ancho
ESPACIO_LINEAS_V = 0.037          # entre las lineas apiladas del MultiText (en 16:9 iban desplazadas de lado)
SIN_EN_VERTICAL = ("CINE BARS",)  # franjas de cine 2,39:1: en 9:16 dejaban la imagen en una franja delgada


def _multitext_a_vertical(it):
    """El credito de la intro (macro MultiText: «UN FILM DE» a la izquierda y «CINEMA PRODUCTIONS» a la derecha, zoom
    0,5 y corrido de lado): en 9:16 salia chico y torcido. Sus lineas se apilan centradas (en su orden de arriba abajo),
    sin corrimiento y mas grandes. Devuelve True si lo cambio."""
    comp = it.GetFusionCompByIndex(1) if it.GetFusionCompCount() else None
    h = comp.FindTool("Template") if comp is not None else None
    if h is None:
        return False
    lineas = []
    for k in range(1, 9):
        txt = h.GetInput("Text%d.StyledText" % k)
        c = h.GetInput("Text%d.Center" % k)
        if not isinstance(txt, str) or not txt.strip() or not isinstance(c, dict):
            continue
        lineas.append((float(c.get(2, 0.5)), k, txt))
    if not lineas:
        return False
    lineas.sort(reverse=True)                          # la de mas arriba primero
    y0 = 0.5 + ESPACIO_LINEAS_V * (len(lineas) - 1) / 2.0
    for n, (_, k, txt) in enumerate(lineas):
        h.SetInput("Text%d.StyledText" % k, txt.strip())
        h.SetInput("Text%d.Center" % k, {1: 0.5, 2: y0 - n * ESPACIO_LINEAS_V, 3: 0.0})
    for prop, v in (("Pan", 0.0), ("Tilt", 0.0), ("ZoomX", ZOOM_MULTITEXT_V), ("ZoomY", ZOOM_MULTITEXT_V)):
        it.SetProperty(prop, v)
    return True


def titulos_a_vertical(tl):
    """Los titulos propios de la plantilla (macros mWedding: «MIS XV», las frases de la intro) llevan dentro un
    «mLetterbox» que adapta su diseno 16:9 al cuadro. Los que estan en modo llenar (1) salen en 9:16 tres veces mas
    grandes y cortados por los lados (visto el 2026-11-16); en modo ajustar (0) caben enteros. En la linea vertical
    del evento se pasan todos a ajustar y el clip se agranda un poco para que se lea en el celular. La plantilla no
    se toca. Solo se pide a Fusion ese tipo de herramienta (recorrer la macro entera es lentisimo). Devuelve cuantos."""
    n = 0
    for t in range(1, tl.GetTrackCount("video") + 1):
        if (tl.GetTrackName("video", t) or "").strip().upper() in (PISTA_VIDEOS, PISTA_FOTOS, PISTA_TEXTOS):
            continue
        for it in tl.GetItemListInTrack("video", t) or []:
            try:
                nombre_it = (it.GetName() or "").strip().upper()
                if nombre_it in SIN_EN_VERTICAL:
                    it.SetClipEnabled(False)
                    n += 1
                    continue
                if nombre_it == "MULTITEXT":
                    n += bool(_multitext_a_vertical(it))
                    continue
                comp = it.GetFusionCompByIndex(1) if it.GetFusionCompCount() else None
                cajas = (comp.GetToolList(False, "Letterbox") or {}) if comp is not None else {}
                if not cajas:
                    continue
                for caja in cajas.values():
                    caja.SetInput("Mode", 0)
                if abs(float(it.GetProperty("ZoomX") or 1.0) - 1.0) < 0.01:      # sin zoom propio en la plantilla
                    z = _zoom_vertical(comp)
                    it.SetProperty("ZoomX", z)
                    it.SetProperty("ZoomY", z)
                n += 1
            except Exception:
                pass
    return n


def sfx_propios(mp, root):
    """Los efectos de sonido propios del programa (recursos/sfx/XV_*.wav) en el media pool (06 EFECTOS\\SFX PROPIOS):
    {"XV_GOLPE": MediaPoolItem, ...}. Los importa la primera vez. (1.9.0) Tambien los propios hechos con un sonido de
    la biblioteca con licencia (rutas.AUDIO/XV_*.wav, hacer_sfx.CON_LICENCIA: la rampa de la intro «Zoom»); con el
    mismo nombre en los dos, manda ese. Por el nombre EXACTO: buscar_clip busca un pedazo y «XV_RAMPA» podia dar
    XV_RAMPA_ZOOM."""
    wavs = {}
    # (30-nov, la persona: los SFX «pocos o repetidos, suenan baratos») y los que la persona ponga en DATOS/sfx (sus
    # whoosh, impactos, risers con licencia): no van en el programa publico, se usan tal cual y se turnan
    for carpeta, solo_xv in ((os.path.join(rutas.RECURSOS, "sfx"), False), (rutas.AUDIO, True),
                             (os.path.join(rutas.DATOS, "sfx"), False)):
        try:
            nombres = sorted(os.listdir(carpeta))
        except OSError:
            continue
        for f in nombres:
            if f.lower().endswith((".wav", ".mp3", ".aif", ".aiff")) and (not solo_xv or f.upper().startswith("XV_")):
                wavs[os.path.splitext(f)[0]] = os.path.join(carpeta, f)
    if not wavs:
        return {}
    hay = {}
    pila = [root]
    while pila:                                    # un solo recorrido del media pool (antes, uno por sonido)
        car = pila.pop()
        for c in car.GetClipList() or []:
            hay.setdefault(os.path.splitext(c.GetName() or "")[0].lower(), c)
        pila.extend(car.GetSubFolderList() or [])
    res, faltan = {}, []
    for clave, ruta in sorted(wavs.items()):
        c = hay.get(clave.lower())
        if c is not None:
            res[clave] = c
        else:
            faltan.append(ruta)
    if faltan:
        efe = carpeta_raiz(mp, root, "EFECTOS")
        dest = next((x for x in efe.GetSubFolderList() or [] if x.GetName() == "SFX PROPIOS"), None) or \
            mp.AddSubFolder(efe, "SFX PROPIOS")
        mp.SetCurrentFolder(dest)
        for c in mp.ImportMedia(faltan) or []:
            res[os.path.splitext(c.GetName() or "")[0]] = c
    return res


ESTAB_MAX_S = 20.0           # (2-dic) planos más largos no se estabilizan (keyframe por cuadro: Fusion se ahogaba)
ESTAB_PARALELO = 8          # planos que se miden a la vez (ffmpeg con la GPU + numpy; DaVinci no se toca mientras)
#                              (18-nov, medido: 4 a la vez con el procesador 1,0 s por plano; 8 con la tarjeta, ~0,45)
# (15-dic, mejora 2015: «momentos en vivo largos sin estabilizar») un plano de más de ESTAB_MAX_S que tiembla se parte en
# TROZOS de hasta ESTAB_MAX_S (colocar): cortes invisibles en el mismo punto de la toma —cada trozo empieza en el cuadro
# EXACTO donde acaba el anterior; el sonido no va en estos clips (va aparte: poner_voces)—, de preferencia escondidos
# debajo de un plano de apoyo (cortes_vivo). Cada trozo lleva su estabilizador (≤ 480 keyframes por curva, como
# cualquier plano); los que se ven a cada lado de un corte a la vista llevan el MISMO acercamiento y la corrección
# empalmada (_empalmar_trozos), y van todos o ninguno.
ESTAB_TROZO_MIN_S = 4.0      # ningún trozo más corto que esto
ESTAB_TROZO_MARGEN_S = 2.0   # cada trozo se mide con esto de más a cada lado: las dos correcciones casi coinciden en el corte
ESTAB_EMPALME_S = 1.0        # y lo que queda de diferencia se reparte en este tiempo después del corte (sin salto)
ESTAB_TAPADO_F = 12          # un corte escondido cae al menos a estos cuadros de los bordes del plano de apoyo (fundidos)
ESTAB_EXACTO = 0.02          # fracción de cuadro de la toma que se acepta en un corte (29,97 en 24: no todo cuadro cae justo)


def _trozos_activos():
    """(2015) Apagado de fábrica hasta probarlo en DaVinci: sin registrar en mejoras.py va APAGADO (no encendido)."""
    try:
        import mejoras
        if os.environ.get("TRAILER_MEJORA_2015") not in ("0", "1") and 2015 not in mejoras.TABLA:
            return False
        return bool(mejoras.activa(2015))
    except Exception:
        return False


def trozos_estab(p, r, fps):
    """(2015) Dónde partir un plano largo para estabilizarlo: [(desde, cuadros, corte_a_la_vista, se_ve)] en cuadros de la
    línea, o None si no va partido. r = cuadros de la toma por cuadro de la línea (29,97 a velocidad real en 24: 1,249;
    al 80 %: 1). Los cortes van, si se puede, debajo de un plano de apoyo del momento en vivo (a ESTAB_TAPADO_F de sus
    bordes: ahí no se ve nada); los que quedan a la vista, donde desde × r cae casi en un cuadro entero de la toma
    (ESTAB_EXACTO; a 29,97 en 24 hay pocos: hasta 0,1, que es lo que ya baila la cadencia 29,97 -> 24). Se elige el
    reparto con MENOS cortes a la vista y luego menos trozos; cada trozo mide de ESTAB_TROZO_MIN_S a ESTAB_MAX_S."""
    d = int(p.get("dur_f") or 0)
    maxf = int(ESTAB_MAX_S * fps)
    it = p.get("item") or {}
    if d <= maxf or p.get("tipo") != "video" or it.get("tipo", "video") != "video" or not it.get("horizontal", True) \
            or p.get("estabilizar") is False or p.get("vestido") or p.get("rampa") or p.get("rampa_id") \
            or p.get("intro") or p.get("enderezado") or _lento_de_verdad(p) or r <= 0:
        return None
    minf = int(ESTAB_TROZO_MIN_S * fps)
    tapas, cubre = [], []
    for off, q in p.get("cortes_vivo") or []:
        a, b = int(off), int(off) + int(q.get("dur_f") or 0)
        # los mismos que pone la secuencia encima (los demás no se ponen)
        if (0 < a and b < d) or (q.get("fondo_vivo") and 0 <= a and b <= d):
            cubre.append((a, b))
            if b - a > 2 * ESTAB_TAPADO_F:
                tapas.append((a + ESTAB_TAPADO_F, b - ESTAB_TAPADO_F))

    # candidatos: escondidos (cada 2 cuadros dentro de un plano de apoyo) y a la vista (donde casi cae un cuadro entero)
    escondido = set()
    for a, b in tapas:
        escondido.update(range(max(minf, a), min(d - minf, b) + 1, 2))
    tol = ESTAB_EXACTO
    while True:
        vista = [f for f in range(minf, d - minf + 1) if abs(f * r - round(f * r)) <= tol + 1e-9]
        if len(vista) * 8 >= d - 2 * minf or tol >= 0.12:
            break
        tol += 0.02
    cand = sorted(escondido | set(vista[::2]) | {d})
    # el reparto con menos cortes a la vista y luego menos trozos (programación dinámica sobre los candidatos)
    mejor = {0: ((0, 0), None)}
    hechos = [0]
    import bisect
    for v in cand:
        costo_v = 0 if (v in escondido or v == d) else 1
        mejor_v = None
        i0 = bisect.bisect_left(hechos, v - maxf)
        for u in hechos[i0:]:
            if v - u < minf:
                break
            (cv, nt), _ = mejor[u]
            c = (cv + costo_v, nt + 1)
            if mejor_v is None or c < mejor_v[0] or (c == mejor_v[0] and u > mejor_v[1]):
                mejor_v = (c, u)
        if mejor_v is not None:
            mejor[v] = mejor_v
            hechos.append(v)
    if d not in mejor:
        return None
    cortes, v = [], mejor[d][1]
    while v:
        cortes.append(v)
        v = mejor[v][1]
    if not cortes:
        return None
    bordes = [0] + sorted(cortes) + [d]

    def tapado(f):
        return any(a <= f < b for a, b in cubre)
    out = []
    for k in range(len(bordes) - 1):
        o, e = bordes[k], bordes[k + 1]
        a_vista = k > 0 and not (tapado(o - 1) and tapado(o))
        se_ve = any(not tapado(f) for f in range(o, e))
        out.append((o, e - o, a_vista, se_ve))
    return out


def _lento_de_verdad(p):
    """Camara lenta elegida (Speed Warp o 60 fps), NO el ajuste de 30 a 24 fps: ese pone vel = 0,8 con «conformado»
    (cada cuadro de la toma en un cuadro de la linea) y va a velocidad casi real. (16-nov: confundirlos dejo los planos
    sin estabilizar y con un encadenado en cada corte.)"""
    return p.get("vel", 1.0) < 0.99 and not p.get("conformado")
# (16-nov) profundidad con IA en las tomas protagonistas: APAGADO. Probado en DaVinci 21.2: un comp de clip con la
# herramienta Depth Map de Fusion no se renderiza (sale el clip sin el comp, ni con el mapa directo a la salida), asi
# que no se pone algo que no se ve. Queda el codigo (profundidad.py) por si una version de DaVinci lo arregla.
ENFOQUE_CINE = bool(globals().get("ENFOQUE_CINE", False))


def enfoque_cine(puestos):
    """(16-nov) En las tomas protagonistas (camara lenta, el heroe y la imagen final) el fondo se desenfoca y baja un
    poco de luz con el Depth Map de DaVinci Studio (profundidad.py): los novios o la festejada se separan del fondo.
    Devuelve en cuantos planos se puso."""
    try:
        prof = _modulo("profundidad")
    except Exception as ex:
        aviso("No se pudo cargar el enfoque de cine (%s)" % ex)
        return 0
    n = 0
    for p, x in puestos:
        if p.get("vestido") or not (_lento_de_verdad(p) or p.get("final") or p.get("heroe")):
            continue
        n += bool(prof.aplicar(x, log=aviso))
    return n


def hacer_intro_clip(puestos, fps, texto=None):
    """(9-dic) La intro de composición elegida (INTRO_CLIP) hecha con las fotos de la intro de ESTA línea, en su orden
    y con su largo (intro_fotos.hacer: un MP4 y su SFX en DATOS/intros_fotos; con las mismas fotos no se rehace).
    Devuelve lo hecho o None (entonces la intro queda como la «zoom»)."""
    fotos = [(p, x) for p, x in puestos if p.get("intro") and p["tipo"] == "foto"]
    rutas_f = [p["item"]["ruta"] for p, _ in fotos if p.get("item") and p["item"].get("ruta")]
    if not rutas_f:
        return None
    try:
        bordes = [0]
        for p, _ in fotos:
            bordes.append(bordes[-1] + int(p["dur_f"]))
        m = _modulo("intro_fotos")
        if VERTICAL:                                 # (18-dic, mejora 2376) a 1080x1920, con su diseño vertical
            m = m.vertical()
        return m.hacer(INTRO_CLIP, rutas_f, fps, bordes[-1], print,
                       marcas=bordes if len(bordes) == 9 else None, texto=texto)
    except Exception as ex:
        aviso("Intro «%s»: no se pudo hacer con las fotos (%s); queda la de zoom." % (INTRO_CLIP, ex))
        return None


def zoom_rapido(puestos, tipo=None):
    """(1.9.0, la persona: «la intro está fatal» y «crea una intro rapid zoom»; referencia: «Efecto de alejamiento
    rápido en DaVinci Resolve», 0-6 s; de 5 propuestas eligio la «Continuo») Cada foto de la intro se ALEJA a
    velocidad pareja (ZOOM_INTRO_VEL por cuadro, de 1 + VEL x cuadros hasta su encuadre) con el desenfoque de
    movimiento del propio Transform (obturador ZOOM_INTRO_OBTURADOR) y una viñeta fija (ZOOM_INTRO_BORDES); como los
    cortes van 7-6-5-5-5-4-4-4, se siente que acelera sin tirones. Un Transform de Fusion («ZOOM_RAPIDO», un keyframe
    por cuadro, como el estabilizador: va ANTES del primer render del clip). (1.9.28) Con tipo «destello» o «byn» el
    mismo comp lleva su movimiento y su look (_intro_comp). Devuelve cuantas fotos quedaron."""
    tipo = tipo or INTRO_TIPO
    n = 0
    for p, x in puestos:
        if p.get("intro") and p["tipo"] == "foto":
            try:
                n += bool(_intro_comp(x, int(p["dur_f"]), tipo))
            except Exception as ex:
                aviso("Intro (%s) en una foto: %s" % (tipo, ex))
    return n


def _sale(u):
    u = min(1.0, max(0.0, u))
    return 1.0 - (1.0 - u) ** 3


def _tamano_intro(tipo, f, dur):
    """El acercamiento de una foto de la intro en su cuadro f (0 = el primero), como en las propuestas que eligio la
    persona (datos/pruebas/propuestas_intros_2)."""
    if tipo == "destello":                    # se aleja suave de 1,09 a su encuadre (frena al final)
        return 1.0 + 0.09 * (1.0 - _sale((f + 1.0) / (dur + 3.0)))
    if tipo == "byn":                         # golpe de zoom al entrar (3 cuadros) y luego empuja despacio
        f = max(0.0, f)
        return 1.0 + 0.06 * (1.0 - _sale(f / 3.0)) + 0.004 * f
    ini = 1.0 + ZOOM_INTRO_VEL * dur          # «zoom»: lineal, la misma velocidad en todas las fotos
    u = min(1.0, max(0.0, f / float(dur)))
    return ini + (1.0 - ini) * u


def _zoom_rapido(item, dur):
    return _intro_comp(item, dur, "zoom")


def _intro_comp(item, dur, tipo="zoom"):
    comp = item.GetFusionCompByIndex(1) if item.GetFusionCompCount() else None
    comp = comp or item.AddFusionComp()
    if comp is None:
        return False
    bordes = ZOOM_INTRO_BORDES if tipo == "zoom" else 0.28
    comp.Lock()
    try:
        mi, mo = comp.FindTool("MediaIn1"), comp.FindTool("MediaOut1")
        if mi is None or mo is None:
            return False
        tr = comp.FindTool("ZOOM_RAPIDO")
        nuevo = tr is None
        if nuevo:                                 # detras de lo que ya llegara a MediaOut (si otro paso puso algo)
            tr = comp.AddTool("Transform", -32768, -32768)
            tr.SetAttrs({"TOOLS_Name": "ZOOM_RAPIDO"})
            antes = mo.Input.GetConnectedOutput()
            tr.ConnectInput("Input", antes.GetTool() if antes is not None else mi)
        tr.SetInput("MotionBlur", 1)              # el desenfoque del zoom: de su propio movimiento
        tr.SetInput("Quality", 8 if tipo == "zoom" else 5)
        tr.SetInput("ShutterAngle", float(ZOOM_INTRO_OBTURADOR))
        ultimo, oscuro = tr, comp.FindTool("ZOOM_OSCURO")
        if nuevo and tipo == "byn":               # (1.9.28) blanco y negro con un poco mas de contraste y grano
            try:
                bn = comp.AddTool("BrightnessContrast", -32768, -32768)
                bn.SetAttrs({"TOOLS_Name": "INTRO_BN"})
                bn.ConnectInput("Input", tr)
                bn.SetInput("Saturation", 0.0)
                bn.SetInput("Contrast", 0.12)
                ultimo = bn
                gr = comp.AddTool("FilmGrain", -32768, -32768)
                if gr is not None:
                    gr.SetAttrs({"TOOLS_Name": "INTRO_GRANO"})
                    gr.ConnectInput("Input", bn)
                    for k, v in (("Monochrome", 1), ("Strength", 0.12), ("Size", 1.4)):
                        try:
                            gr.SetInput(k, v)
                        except Exception:
                            pass
                    ultimo = gr
            except Exception as ex:
                aviso("Intro B/N: el blanco y negro no se pudo poner (%s)" % ex)
        if nuevo and bordes > 0:                  # la viñeta: una elipse suave e invertida oscurece los bordes
            try:
                el = comp.FindTool("ZOOM_BORDE") or comp.AddTool("EllipseMask", -32768, -32768)
                el.SetAttrs({"TOOLS_Name": "ZOOM_BORDE"})
                el.SetInput("Width", 1.2)         # (Fusion: ancho y alto de la mascara, en anchos de imagen)
                el.SetInput("Height", 1.2 * (16.0 / 9.0 if VERTICAL else 9.0 / 16.0))
                el.SetInput("SoftEdge", 0.35)
                el.SetInput("Invert", 1)
                oscuro = comp.FindTool("ZOOM_OSCURO") or comp.AddTool("BrightnessContrast", -32768, -32768)
                oscuro.SetAttrs({"TOOLS_Name": "ZOOM_OSCURO"})
                oscuro.ConnectInput("Input", ultimo)
                oscuro.ConnectInput("EffectMask", el)
                ultimo = oscuro
            except Exception:
                oscuro = None
        if nuevo:
            mo.ConnectInput("Input", ultimo)
        # el cuadro 0 del comp es el primero del clip en la linea (como en estabilizar.aplicar); keys de -1 a dur+1:
        # el desenfoque de movimiento mira medio cuadro antes y despues de cada uno
        f0 = int((comp.GetAttrs() or {}).get("COMPN_RenderStart", 0) or 0)
        ks = {f0 + f: {1: _tamano_intro(tipo, f, dur)} for f in range(-1, dur + 2)}
        tr.Size = comp.BezierSpline()
        tr.Size.GetConnectedOutput().GetTool().SetKeyFrames(ks, True)
        if oscuro is not None:
            oscuro.SetInput("Gain", 1.0 - bordes)
    finally:
        comp.Unlock()
    # (1.9.0, MEDIDO en DaVinci 21.2, proyecto «PRUEBA ZOOM») lo armado por script en un comp NO llega al render: el comp
    # queda «no modificado» (COMPB_Modified) y DaVinci renderiza el que creo vacio (ni un Transform fijo a 3x se veia,
    # en foto ni en video, ni con LoadFusionCompByName). Exportarlo y volver a importarlo lo hace suyo: ahi si se ve.
    import tempfile
    ruta = os.path.join(tempfile.gettempdir(), "trailer_zoom_%d_%d.comp" % (os.getpid(), id(item) % 100000))
    try:
        if not item.ExportFusionComp(ruta, 1) or item.ImportFusionComp(ruta) is None:
            aviso("Intro: DaVinci no tomó el comp de una foto (queda quieta).")
            return False
        return True
    finally:
        try:
            os.remove(ruta)                       # (el .comp temporal es nuestro, no material)
        except OSError:
            pass


def _tiembla(p, fps):
    """(30-nov, MEDIDO en el video final de 30 min de la boda: los 14 segundos que MAS temblaban eran planos de 3 a 14 s
    sin estabilizador —la voz original, los ambientes con aplausos, la escena continua— porque se agregan DESPUES del
    reparto que marca «estabilizar») Un plano de video que tiembla en su tramo, aunque no venga marcado. Mismos limites
    del reparto; nunca lo que se eligio sin tocar (rampa, intro, dron, de cabeza, estabilizar False a proposito)."""
    if p.get("tipo") in ("foto", "dron") or "estabilizar" in p or p.get("rampa_id") or p.get("intro") \
            or p.get("vestido") or p.get("enderezado"):
        return False
    it = p.get("item") or {}
    try:
        if de_cabeza(it):
            return False
    except Exception:
        pass
    serie = it.get("temblor") or []
    if not serie:
        return False
    a = _ini_visto(p)
    l = p["dur_f"] / float(fps) * p.get("vel", 1.0)
    i0 = min(len(serie) - 1, max(0, int(a / PASO_CALIDAD)))
    i1 = min(len(serie), max(i0 + 1, int(math.ceil((a + l) / PASO_CALIDAD))))
    m = sum(serie[i0:i1]) / float(i1 - i0)
    return UMBRAL_TEMBLOR <= m <= TEMBLOR_ESTABILIZAR_MAX


def _ini_visto(p):
    """(15-dic) Segundo de la toma donde EMPIEZA lo que se ve del plano (lo pone poner_planos al meter el clip: centrado
    en su ventana si va al 80 % o en lento, corrido si toca el final de la toma). Sin eso, el de la ventana elegida."""
    v = p.get("ini_visto")
    return float(v) if v is not None else float(p.get("ini") or 0.0)


PAGINA_ESPERA_S = float(os.environ.get("TRAILER_PAGINA_ESPERA_S", 90))


def _pagina(nombre, espera=None):
    """(14-dic, VISTO 2 veces el 12-dic en la línea de 15 min: al pasar a la página Media con 161 planos recién cargados
    con UltraNR, DaVinci dejó de contestar —su registro: «Main view page is changed»—, el vigía lo cerró a los 20 s y el
    armado rehízo proyecto, media pool y metadatos: 6-7 min perdidos; cuando lo dejan, vuelve solo a los ~38 s) Cambia de
    página dándole al vigía PAGINA_ESPERA_S sin contestar SOLO durante el cambio (lo demás sigue con sus 20 s)."""
    import contextlib
    try:
        # el MISMO módulo que usa motor (import normal): con _modulo sería otra copia y sus secciones pisarían las del
        # armado en secciones.json
        import vigia_davinci
        ctx = vigia_davinci.vigilar("cambiar a la página %s" % nombre, tope=None,
                                    espera=PAGINA_ESPERA_S if espera is None else espera)
    except Exception:
        ctx = contextlib.nullcontext()
    with ctx:
        return resolve.OpenPage(nombre)


def estabilizar(puestos, fps=24, limite_s=None):
    """(16-nov) Estabilizador PROPIO (estabilizar.py) en los planos que tiemblan: mide el movimiento del tramo, quita
    solo el temblor (los paneos quedan), acerca lo minimo (hasta estabilizar.ZOOM_MAX) y lo pone como un Transform de
    Fusion «ESTABILIZADOR» con un keyframe por cuadro (se ve y se retoca en la pagina Fusion). Reemplaza al
    estabilizador de Resolve, que en las tomas movidas recortaba y deformaba («no apuntan a nada, tal vez el error es
    al estabilizarlo»). La camara lenta no se toca (ya se elige firme). Si un plano no se pudo medir, queda como esta.
    Devuelve cuantos se estabilizaron."""
    try:
        est = _modulo("estabilizar")
    except Exception as ex:
        aviso("No se pudo cargar el estabilizador (%s)" % ex)
        return 0
    if est.apagado():                            # (mejora 2503) ninguna toma se estabiliza: ni zoom ni gelatina
        print("Sin estabilizar las tomas (mejora 2503): van como se grabaron.", flush=True)
        return 0
    # (2-dic, VISTO 3 veces en la línea de 30 min: DaVinci «sin responder» en este paso hasta que el vigía lo cerraba;
    # esa línea lleva momentos en vivo ENTEROS de hasta 7 min y el Transform lleva un keyframe por cuadro: ~11.000 por
    # curva en un plano así, y Fusion se ahogaba. La de 3 min, 11 planos cortos en 5 s) solo planos de hasta
    # ESTAB_MAX_S: lo largo (un discurso, un baile entero) queda como se grabó
    orden = [(p, x) for p, x in puestos if (p.get("estabilizar") or _tiembla(p, fps)) and p["tipo"] != "foto"
             and not p.get("vestido") and not _lento_de_verdad(p) and p["dur_f"] / float(fps) <= ESTAB_MAX_S]
    if not orden:
        return 0
    t0 = time.time()

    velocidades = [est.velocidad(x) for _, x in orden]     # 29,97 fps en una linea de 24: al 80 % (cuadro a cuadro)
    # (15-dic) el segundo de la toma donde empieza el clip, comprobado con DaVinci: la corrección tiene que caer en el
    # MISMO cuadro que corrige. GetLeftOffset va en cuadros de la LÍNEA a la velocidad del clip (MEDIDO casando cuadros
    # del render con la toma, correlación 0,99, al 50, 80 y 100 %): segundo de la toma = izq × vel / fps de la línea
    # (al 80 % de una toma de 29,97 en una línea de 24 da lo mismo que izq / 29,97)
    inicios, n_corr = [], 0
    for (p, x), vel in zip(orden, velocidades):
        ini_e = _ini_visto(p)
        try:
            izq, vf = x.GetLeftOffset(), float(p["item"].get("fps") or 0)
            if izq is not None and vf > 0 and vel > 0 and not p.get("rescatada"):
                real = float(izq) * vel / float(fps)
                if abs(real - ini_e) > 1.5 / vf:
                    n_corr += 1
                ini_e = real
        except Exception:
            pass
        inicios.append(ini_e)
    if n_corr:
        aviso("Estabilizador: %d planos empezaban en otro cuadro que el planeado: se corrige desde donde empiezan "
              "de verdad." % n_corr)

    def medir(par):
        (p, _), vel, ini_e = par
        try:
            if p.get("trozo_id"):                # (2015) un trozo de un plano largo: con margen, para empalmar
                a = max(0.0, ini_e - ESTAB_TROZO_MARGEN_S)
                return est.calcular(p["item"]["ruta"], a, ini_e - a + p["dur_f"] / float(fps) * vel +
                                    ESTAB_TROZO_MARGEN_S, p["item"].get("dur"))
            return est.calcular(p["item"]["ruta"], ini_e, p["dur_f"] / float(fps) * vel, p["item"].get("dur"))
        except Exception:
            return None
    with ThreadPoolExecutor(ESTAB_PARALELO) as ex:
        medidas = list(ex.map(medir, zip(orden, velocidades, inicios)))
    if any(p.get("trozo_grupo") for p, _ in orden):
        medidas = _empalmar_trozos(orden, medidas, inicios, est)
    try:
        est.guardar()                            # (18-nov) lo medido queda para el proximo armado
    except Exception:
        pass
    n, antes, despues, zooms = 0, [], [], []
    # (5-dic, MEDIDO en plantillas: DaVinci se caía al hacer suyo el comp —export/import— con el visor de la línea
    # dibujando el clip, tras «Cut page playhead should not be in sub frame!») en la página Media, sin visor de la línea
    sin_visor = os.environ.get("TRAILER_FUSION_SIN_VISOR", "1") != "0" and any(medidas) and not DRY_RUN
    if sin_visor:
        try:
            _pagina("media")
        except Exception as ex:
            if type(ex).__name__ == "Trabado":
                raise
            sin_visor = False
    grupos_hechos, grupos_mal = set(), set()
    try:
        for (p, x), c, vel, ini_e in zip(orden, medidas, velocidades, inicios):
            g = p.get("trozo_grupo") if p.get("trozo_en_grupo", 1) > 1 else None
            # (2015) los trozos unidos por un corte a la vista van todos o ninguno (el tope de tiempo, al empezar)
            if not c or (limite_s and time.time() - t0 > limite_s and g not in grupos_hechos):
                continue
            if est.aplicar(x, c, fps, ini_e, vel, log=aviso):
                n += 1
                if g:
                    grupos_hechos.add(g)
                p["estab_zoom"] = c["zoom"]      # (1.9.1) la franja 9:16 lo tiene en cuenta (adaptar_vertical)
                antes.append(c["antes"])
                despues.append(c["despues"])
                zooms.append(c["zoom"])
            elif g and g not in grupos_mal:
                grupos_mal.add(g)
                aviso("Estabilizador: un trozo de un plano largo (%s, %.0f s de la toma) no se pudo: el corte entre "
                      "trozos puede notarse." % (os.path.basename(p["item"]["ruta"]), ini_e))
    finally:
        if sin_visor:
            try:
                _pagina("edit")
            except Exception:
                pass
    if n:
        print("Estabilizados %d planos con el estabilizador propio en %.0f s: temblor %.2f -> %.2f, acercamiento "
              "medio %.0f%% (maximo %.0f%%)." % (n, time.time() - t0, sum(antes) / n, sum(despues) / n,
                                                 100 * (sum(zooms) / n - 1), 100 * (max(zooms) - 1)))
    return n


def _empalmar_trozos(orden, medidas, inicios, est):
    """(2015) Las correcciones de los trozos de un plano largo unidos por cortes a la vista (trozo_grupo): todos medidos
    o ninguno; el MISMO acercamiento (el mayor, y lo que pida el empalme, sin pasar del tope de la toma) y, en cada
    corte, lo que aún difiere la corrección del trozo que entra de la del que sale se reparte en ESTAB_EMPALME_S (sin
    salto). Las medidas guardadas no se tocan (se copian)."""
    grupos = collections.OrderedDict()
    for i, (p, _x) in enumerate(orden):
        if p.get("trozo_grupo") and p.get("trozo_en_grupo", 1) > 1:
            grupos.setdefault(p["trozo_grupo"], []).append(i)
    medidas = list(medidas)
    for idx in grupos.values():
        idx.sort(key=lambda i: orden[i][0].get("trozo_k", 0))
        ks = [orden[i][0].get("trozo_k", 0) for i in idx]
        if len(idx) != orden[idx[0]][0].get("trozo_en_grupo") or ks != list(range(ks[0], ks[0] + len(ks))) or \
                any(not medidas[i] for i in idx):
            for i in idx:
                medidas[i] = None
            continue
        cs = [dict(medidas[i], cx=list(medidas[i]["cx"]), cy=list(medidas[i]["cy"]), ang=list(medidas[i]["ang"]))
              for i in idx]
        for a, b, ib in zip(cs, cs[1:], idx[1:]):
            t_c = inicios[ib]
            dl = [u - v for u, v in zip(est._valor(a, t_c), est._valor(b, t_c))]
            for j in range(len(b["cx"])):
                t = b["t0"] + j / float(b["fps"])
                w = 1.0 if t <= t_c else max(0.0, 1.0 - (t - t_c) / ESTAB_EMPALME_S)
                if w > 0:
                    b["cx"][j] += dl[0] * w
                    b["cy"][j] += dl[1] * w
                    b["ang"][j] += dl[2] * w
        it = orden[idx[0]][0]["item"]
        z = max(c["zoom"] for c in cs)
        try:
            w_, h_ = float(it.get("ancho") or 1920), float(it.get("alto") or 1080)
            np_ = est.np
            pide = max(est.zoom_para(np_.asarray(c["cx"]) * w_, np_.asarray(c["cy"]) * h_,
                                     np_.radians(np_.asarray(c["ang"])), w_, h_) for c in cs) * 1.003
            z = max(z, min(pide, est.zoom_max(it["ruta"]) * 1.003))
        except Exception:
            pass
        for i, c in zip(idx, cs):
            c["zoom"] = round(float(z), 4)
            medidas[i] = c
    return medidas


TIPOS_VOZ = ("VOTOS", "DECLARACION")    # frases sueltas que tambien valen como voz (el "si, acepto" de una boda)
VOZ_PARTE_ZONA = 0.55         # como mucho esta parte de una zona lleva voz encima (1.8.7: 0,35 -> 0,55)
VOZ_ESCENA_PARTE = 0.25       # (1.8.7) y la voz de UNA escena continua (la bendicion en casa), esta parte
VOZ_AISLAR = 60               # aislamiento de voz de Resolve Studio (0-100): quita musica y murmullo de fondo (1.8.7:
#                               70 -> 60, queda un poco del lugar y la voz no suena «de estudio»)
VOZ_FUNDIDOS = (6, 12)        # cuadros de entrada y salida de cada voz
# (1.8.7, la persona: «mejora la voz de fondo para los de 15 a 30») MEDIDO en el de 15 min: con el aislamiento al 60 %
# se colaba la musica del DJ y el murmullo del microfono de la camara, y la voz entraba y salia de golpe (6 / 12
# cuadros). En los largos: aislamiento mas fuerte y fundidos mas largos (la voz aparece y se va suave).
VOZ_AISLAR_LARGO = 75          # (con 60 se colaba el DJ; 85 ya suena a estudio)
VOZ_FUNDIDOS_LARGO = (12, 24)
# (1.8.7, la persona: «con la voz del audio original pasando tomas encima de la voz, algo bonito») como en una pelicula
# de bodas: la voz entra un poco ANTES de ver a quien habla (corte J), se le ve decir la frase, luego tomas de ese mismo
# momento (otra camara en el mismo instante, reacciones) y la voz termina sobre otra toma (corte L); los cortes bajo la
# voz caen en las pausas entre oraciones (no a media palabra).
VOZ_ADELANTO_S = 1.2          # s que la voz se oye antes de ver a quien habla
VOZ_SALE_ANTES_S = 0.9        # s antes del final de la voz en que ya no se ve a quien habla (no mueve los labios sin voz)
VOZ_PAUSA_TOL_S = 1.0         # un corte bajo la voz se mueve hasta esto para caer en una pausa
VOZ_HABLA_MAX_S = 6.5         # (1.8.7) si se ve a quien habla mas que esto, a la mitad se pasa a otra camara en el mismo
#                               instante o a una foto de ese momento (reacciones), y la voz sigue
VOZ_CIERRE_TRAS_S = 1.2       # la frase de cierre termina este tiempo despues de que entra la imagen final
RAMPA_VOZ_SUBE = 30           # cuadros en que la musica vuelve a subir tras una voz en los videos largos (sin golpe)
VOZ_GANANCIA = 4.0            # dB de salida del nivelador de dialogo (0-6)
MUSICA_BAJO_VOZ = -16.0       # dB que baja la musica debajo de la voz (1.8.7: -11 -> -16, la voz por delante)
RAMPA_VOZ = 14                # cuadros que tarda la musica en bajar y en volver a subir (sin escalon)
PISTA_MUSICA_BAJA = "MUSICA BAJA (voz)"
CRUCE_CANCIONES_S = 2.5       # s que se alarga la cancion que sale para cruzarse con la que entra
CRUCE_ENTRA_S = 2.5           # s de entrada de la cancion nueva
CRUCE_SALE_S = 4.0            # s de salida de la cancion que termina (mas largo: asi no hay "hueco" de volumen)
CRUCE_RETRASO_MAX = 60.0      # s que como mucho se retrasa una cancion que se acaba antes de que entre la siguiente.
#                               Es acumulado hacia atras: cada una termina donde entra la otra, y la primera (a la que
#                               le sobra musica) se alarga. La entrada de la cancion de la fiesta no se mueve.


def voz_activa(sufijo):
    """Si esta version lleva la voz original: siempre en el video largo; en las demas, lo que diga Ajustes (VOZ) o
    lo que viene por defecto (activada en el de 15 minutos)."""
    # (2-dic, REGLA de la persona: «en el armado de 1 minuto no debe tener voz original de nada… ni el video de 3
    # minutos») el de 1 y el de 3 min (también los verticales) nunca, aunque esté encendida en Ajustes
    if sufijo == PLANTILLA_VOZ:                  # (mejora 2385) las horizontales automáticas de ~3 min: encendida,
        elegido = globals().get("VOZ")           # salvo que en Ajustes se apague la voz del de 3 min
        return _mejora(2385) and not (isinstance(elegido, dict) and elegido.get("3min") is False)
    if str(sufijo).split()[-1] in ("1min", "3min"):
        return False
    if sufijo in VOZ_SIEMPRE:
        return True
    elegido = globals().get("VOZ")
    if isinstance(elegido, dict) and sufijo in elegido:
        return bool(elegido[sufijo])
    return VOZ_DEFECTO.get(sufijo, False)


# (2-dic, la persona: «la voz original se corta lo que dice») NUNCA a media oracion: una oracion algo mas larga que el
# tope del trozo entra ENTERA (hasta hi x LARGO_FRASE_X); mas larga no se usa. Antes se cortaba a hi segundos («con el
# fundido no se nota»: si se notaba, se iba la palabra). Y cada voz empieza VOZ_CABEZA_S antes de la primera palabra y
# termina despues de la ultima con lo que dura su fundido de salida (cola), sin meterse en la oracion siguiente: el
# fundido cae en el silencio, no sobre lo que dice (poner_voces acorta el fundido si no hay silencio)
LARGO_FRASE_X = 1.6
VOZ_CABEZA_S = 0.12
VOZ_COLA_EXTRA_S = 0.15


def _cola_voz(sufijo, fps):
    """Segundos que se dejan despues de la ultima palabra: el fundido de salida de la voz y un poco mas."""
    fo = (VOZ_FUNDIDOS_LARGO if sufijo in ("15min", "30min", PELICULA, LARGO_45) else VOZ_FUNDIDOS)[1]
    return fo / float(fps or 24) + VOZ_COLA_EXTRA_S


def _con_margen(a, b, ors, i, j, cola, dur=None):
    """(a, b) de las oraciones i..j-1 con su margen: antes de la primera palabra y despues de la ultima, sin pisar la
    oracion de antes ni la de despues."""
    antes = ors[i - 1][1] if i > 0 else None
    despues = ors[j][0] if j < len(ors) else None
    a2 = max(0.0, a - VOZ_CABEZA_S) if antes is None else max(min(a, antes + 0.02), a - VOZ_CABEZA_S)
    lim = b + cola if despues is None else min(b + cola, despues - 0.02)
    if dur:
        lim = min(lim, float(dur) - 0.05)
    return round(a2, 3), round(max(b, lim), 3)


_FV = []


def _frases_voz():
    """armado/frases_voz.py (cargado una vez): frases enteras y si dicen algo."""
    if not _FV:
        _FV.append(_modulo("frases_voz"))
        try:
            _FV[0].poner_nombres(" ".join(str(x or "") for x in (NOMBRE_XV, globals().get("EVENTO"))))
        except Exception:
            pass
    return _FV[0]


def _trozos(pasaje, lo, hi, cola=0.0, dur=None, arranques=None):
    """Parte un pasaje de habla en trozos de lo..hi segundos cortados en limites de FRASE: [(ini, fin, palabras)],
    con su margen (_con_margen). Una frase mas larga que hi entra entera si no pasa de hi x LARGO_FRASE_X; si pasa,
    no se usa (cortarla corta lo que dice).
    (2-dic, la persona: «la voz se corta y no dice nada importante») las «oraciones» guardadas son segmentos de Whisper,
    no frases («…y espíritu | santo descienda…»): frases_voz las junta en frases, y un trozo solo empieza en una frase
    que empieza de verdad (no con la camara ya grabando a alguien a media frase), acaba en una que acaba de verdad y
    dice algo (frases_voz.importa: nada de charla suelta, muletillas ni letra de cancion)."""
    fv = _frases_voz()
    # (21-dic, mejora 2439) arranques = frases_voz.arranques_de(item): la frase que la transcripción cortó a media
    # oración empieza donde el audio dice que empieza (el silencio de antes), en vez de descartarse
    us = fv.unidades(pasaje.get("oraciones") or [], dur, arranques)
    if us and any(len(o) > 3 and str(o[3]).strip() for o in pasaje.get("oraciones") or []):
        tope = hi * LARGO_FRASE_X
        res, i = [], 0
        while i < len(us):
            if not us[i][4]:
                i += 1
                continue
            a, ks, j = us[i][0], [], i
            while j < len(us) and (us[j][1] - a <= hi or (j == i and us[j][1] - a <= tope)):
                if us[j][5]:
                    ks.append(j)
                j += 1
            hecho = None
            for k in reversed(ks):               # el mas largo que acaba en frase y dice algo
                texto = " ".join(u[3] for u in us[i:k + 1])
                if us[k][1] - a >= lo and fv.importa(texto, pasaje.get("tipo")) >= fv.IMPORTA_MIN:
                    hecho = k
                    break
            if hecho is None:
                i += 1
                continue
            a2, b2 = _con_margen(a, us[hecho][1], us, i, hecho + 1, cola, dur)
            res.append((a2, b2, sum(u[2] for u in us[i:hecho + 1])))
            i = hecho + 1
        return res
    ors = pasaje.get("oraciones") or [[pasaje["ini"], pasaje["fin"], pasaje.get("palabras", 0)]]
    tope = hi * LARGO_FRASE_X
    res, i = [], 0
    while i < len(ors):
        a, pal, j = ors[i][0], 0, i
        while j < len(ors) and ors[j][1] - a <= hi:
            pal += ors[j][2]
            j += 1
        if j == i:                               # una sola oracion ya pasa de hi: entera o nada
            if ors[i][1] - a > tope:
                i += 1
                continue
            pal, j = ors[i][2], i + 1
        b = ors[j - 1][1]
        if b - a >= lo:
            a2, b2 = _con_margen(a, b, ors, i, j, cola, dur)
            res.append((a2, b2, pal))
        i = j
    if not res and lo <= pasaje["fin"] - pasaje["ini"] <= tope and not pasaje.get("oraciones"):
        a2, b2 = _con_margen(pasaje["ini"], pasaje["fin"], [], 0, 0, cola, dur)
        res.append((a2, b2, pasaje.get("palabras", 0)))
    return res


def elegir_voces(items, sufijo, zonas, fps, excluir=()):
    """La voz original que va sobre la musica: SOLO lo importante. Pasajes donde alguien habla de corrido (la palabra
    del pastor, un brindis, un discurso) en la ceremonia o en la fiesta, mas los votos de una boda. Nada de ruidos ni
    voces sueltas del publico.
    (1.8.7, la persona: «arma una historia bonita») En los videos largos la IA local (guion_voz) lee los trozos como
    una editora y elige la frase de APERTURA (al empezar el primer capitulo, como adelanto, sobre los preparativos), las
    de la HISTORIA (en el momento en que se dijeron) y la de CIERRE (sobre la ultima aerea y la imagen final). Sin IA:
    la mas emotiva y corta abre y la mejor de la fiesta cierra.
    Devuelve [{item, ini, fin, zona, tipo, texto, oraciones, papel}] en orden."""
    n = VOCES.get(sufijo, 1)
    if n <= 0 or not voz_activa(sufijo):
        return []
    lo, hi = VOZ_LARGO.get(sufijo, (4.0, 9.0))
    cola = _cola_voz(sufijo, fps)                # (2-dic) el fundido de salida cae despues de la ultima palabra
    de_zona = {z[0]: z for z in zonas}
    # quien habla (lo dice la transcripcion de DaVinci): el pastor, quien brinda o da el discurso hablan MUCHO a lo
    # largo del evento; una voz que aparece una sola vez unos segundos es alguien del publico
    habla = {}
    for it in items:
        for pa in it.get("pasajes") or []:
            if pa.get("hablante"):
                habla[pa["hablante"]] = habla.get(pa["hablante"], 0.0) + (pa["fin"] - pa["ini"])
    mas_habla = max(habla.values()) if habla else 0.0
    cand = []
    for it in items:
        if it["tipo"] != "video" or it.get("descartar") or it["nombre"] in excluir:
            continue
        for pa in it.get("pasajes") or []:
            mom = Planificador.momento_en(it, (pa["ini"] + pa["fin"]) / 2.0)
            if mom not in ("IGLESIA", "FIESTA") or mom not in de_zona:
                continue
            if mom == "FIESTA" and pa["tipo"] == "DISCURSO" and pa.get("claves", 0) < 2:
                continue                         # en la fiesta suena musica con letra: eso no es un discurso
            trozos = sorted(_trozos(pa, lo, hi, cola, it.get("dur"), _frases_voz().arranques_de(it)),
                            key=lambda t: -(t[2] / max(0.1, t[1] - t[0])))
            voz = 0.7 + 0.3 * (habla.get(pa.get("hablante"), 0.0) / mas_habla if mas_habla > 0 else 1.0)
            for k, (a, b, pal) in enumerate(trozos):
                ritmo = min(1.0, pal / max(0.1, b - a) / 2.5)          # habla clara y seguida
                ors = [o for o in pa.get("oraciones") or [] if o[0] >= a - 0.05 and o[1] <= b + 0.05]
                texto = " ".join(str(o[3]) for o in ors if len(o) > 3).strip() or pa.get("texto") or ""
                cand.append((pa["puntaje"] * voz * (0.6 + 0.4 * ritmo) * (0.85 ** k), it, pa["tipo"], a, b, mom,
                             ors, texto))
        if TIPO_EVENTO == "boda" and not it.get("pasajes") and it.get("momento") == "IGLESIA" and "IGLESIA" in de_zona:
            for fr in it.get("frases") or []:    # boda sin pasajes: los votos y "los declaro" (frases cortas)
                if fr["tipo"] in TIPOS_VOZ and 1.2 <= fr["fin"] - fr["ini"] <= 9.0:
                    # (2-dic) la frase ENTERA (o nada): la frase clave guardada podia empezar a media idea
                    ent = _frases_voz().frase_entera(it, fr["ini"], fr["fin"], fr.get("texto") or "", fr["tipo"])
                    if ent is None:
                        continue
                    a_, b_ = _con_margen(ent[0], ent[1], [], 0, 0, cola, it.get("dur"))
                    cand.append((fr["puntaje"] * 0.9, it, fr["tipo"], a_, b_, "IGLESIA", [], ent[2]))
    # (2-dic) solo la prédica; (21-dic, mejora 2385) en las plantillas de 3 min, también los votos (es_voz_clave)
    vale_voz = es_voz_clave if sufijo == PLANTILLA_VOZ else es_predica
    cand = [c for c in cand if vale_voz(c[1], c[2], c[3], c[4], c[5])]
    cand.sort(key=lambda t: -t[0])
    largo_v = n >= 4                             # los videos largos (15 y 30 min) cuentan una historia con la voz
    pool = []                                    # sin dos trozos pegados del mismo momento
    for c in cand:
        if any(e[1] is c[1] and c[3] < e[4] + 6.0 and c[4] > e[3] - 6.0 for e in pool):
            continue
        pool.append(c)
        if len(pool) >= (max(12, 3 * n + 6) if largo_v else 4 * n):
            break
    primera = next((z for z in ZONAS if z in de_zona), None)
    ultima = next((z for z in reversed(ZONAS) if z in de_zona), None)
    # (2-dic, la persona: «aprende de Plotline, aplica todo») en una película de bodas la historia ABRE en una frase
    # («cold open on a line»): en 15/30 la frase de apertura va al empezar el resumen, justo después de las fotos, no
    # después, sobre el maquillaje
    abre = "APERTURA" if largo_v and "APERTURA" in de_zona else primera
    papeles, orden = {}, list(range(len(pool)))
    if largo_v and len(pool) >= 3:
        g = None
        try:
            mins = int(re.sub(r"\D", "", str(sufijo)) or 15)
            g = _modulo("guion_voz").elegir([{"momento": c[5], "tipo": c[2], "dur": c[4] - c[3], "texto": c[7]}
                                             for c in pool], n, TIPO_EVENTO, mins, print)
        except Exception as ex:
            aviso("La IA editora de la voz no pudo elegir (%s); se elige como siempre." % ex)
        if g:
            # (1.8.7) apertura y cierre primero: con la historia antes, el tope de voces se llenaba y el cierre (la
            # frase sobre la imagen final) no entraba nunca (NUESTRA BODA: 6 voces sin cierre en el de 15)
            orden = [i for i in [g["apertura"], g["cierre"]] + list(g["historia"]) if i is not None]
            if g["apertura"] is not None:
                papeles[g["apertura"]] = "apertura"
            if g["cierre"] is not None:
                papeles[g["cierre"]] = "cierre"
            minimo = max(2, n // 2)              # si eligio muy pocas, se completa con las de mas puntaje que la IA
            notas = g.get("notas") or []         # no descarto (nota NOTA_RELLENO o mas: se entienden)
            if len(orden) < minimo:
                # (30-nov, la persona con el de 30 min de la boda 14-nov ZONA 11: «no escucho la voz de nadie en
                # original»: la IA aprobo 2 de 7 frases -> 4 voces, 85 s en 30 min y 15 min seguidos sin nadie
                # hablando) en los largos entra todo lo que se entiende (VOZ_NOTA_LARGO), en el orden de la IA
                orden += [i for i in range(len(pool)) if i not in orden and i < len(notas)
                          and notas[i] >= VOZ_NOTA_LARGO][:minimo - len(orden)]
            # (30-nov, la persona: «la voz original sale muy poco». VISTO en la boda 14-nov: los votos («Prometo
            # buscar a Dios contigo...», el pasaje con mas puntaje del evento) no entraron porque la IA aprobo 2 de 7)
            # en los largos los votos de una boda entran SIEMPRE, justo despues de la apertura y el cierre
            votos = [i for i, c in enumerate(pool) if c[2] in TIPOS_VOZ and i not in orden]
            if votos:
                pos = sum(1 for i in orden if papeles.get(i) in ("apertura", "cierre"))
                orden[pos:pos] = votos
        else:                                    # sin IA: abre la mas emotiva y corta, cierra la mejor de la fiesta
            ap = next((i for i, c in enumerate(pool) if c[4] - c[3] <= 15.0 and c[2] in ("VOTOS", "DECLARACION", "AMOR")),
                      None)
            if ap is None:
                ap = next((i for i, c in enumerate(pool) if c[4] - c[3] <= 15.0), None)
            ci = next((i for i, c in enumerate(pool) if i != ap and c[5] == "FIESTA" and c[2] in ("BRINDIS", "DISCURSO")),
                      None)
            for i, papel in ((ap, "apertura"), (ci, "cierre")):
                if i is not None:
                    papeles[i] = papel
            orden = [i for i in (ap, ci) if i is not None] + [i for i in range(len(pool)) if i not in (ap, ci)]
    # (1.8.7, MEDIDO en NUESTRA BODA 30 min: 13 bendiciones seguidas, 5,5 min de voz de la MISMA escena en la casa, y
    # casi no quedaba fiesta) la voz de una escena continua (tomas sin pausa de mas de ESCENA_PAUSA_S) no pasa de
    # VOZ_ESCENA_PARTE del capitulo: quedan las mejores, que la IA editora ya puso primero
    escena_de = {}
    try:
        n_esc, fin_esc = 0, None
        for v_ in sorted((x for x in items if x.get("tipo") in ("video", "dron") and x.get("ruta")),
                         key=lambda x: _hora(x)):
            ini_v = _hora(v_)
            if fin_esc is not None and (ini_v - fin_esc).total_seconds() > ESCENA_PAUSA_S:
                n_esc += 1
            escena_de[v_["ruta"]] = n_esc
            fin_v = _hora(v_, v_.get("dur", 0))
            fin_esc = fin_v if fin_esc is None or fin_v > fin_esc else fin_esc
    except Exception:
        escena_de = {}
    elegidas, tiempo, tiempo_esc = [], {}, {}
    for i in orden:
        if len(elegidas) >= n:
            break
        _, it, tipo, a, b, mom, ors, texto = pool[i]
        papel = papeles.get(i, "historia")
        zona = abre if papel == "apertura" else ultima if papel == "cierre" else mom
        if zona not in de_zona:
            continue
        z = de_zona[zona]
        if tiempo.get(zona, 0.0) + (b - a) > VOZ_PARTE_ZONA * (z[2] - z[1]) / float(fps):
            continue
        esc = (zona, escena_de.get(it.get("ruta")))
        if papel == "historia" and esc[1] is not None and \
                tiempo_esc.get(esc, 0.0) + (b - a) > VOZ_ESCENA_PARTE * (z[2] - z[1]) / float(fps):
            continue
        if any(e["item"] is it and a < e["fin"] + 6.0 and b > e["ini"] - 6.0 for e in elegidas):
            continue                             # no dos trozos pegados del mismo momento
        elegidas.append({"item": it, "ini": a, "fin": b, "zona": zona, "tipo": tipo, "texto": texto,
                         "oraciones": ors, "papel": papel, "momento_voz": mom})
        tiempo[zona] = tiempo.get(zona, 0.0) + (b - a)
        tiempo_esc[esc] = tiempo_esc.get(esc, 0.0) + (b - a)
    minimo = min(n, VOZ_MINIMO.get(sufijo, 1))
    if len(elegidas) < minimo:                   # (29-nov) interruptor encendido = SIEMPRE algo de voz, si la hay
        for _, it, tipo, a, b, zona, ors, texto in _voces_respaldo(items, de_zona, primera, lo, hi, fps, excluir,
                                                                    cola):
            if len(elegidas) >= minimo:
                break
            z = de_zona[zona]
            cabe = VOZ_PARTE_RESPALDO * (z[2] - z[1]) / float(fps) - tiempo.get(zona, 0.0)
            if b - a > cabe:                     # no cabe entero: hasta la ultima oracion que cabe
                enteras = [k for k, o in enumerate(ors) if o[1] - a <= cabe]
                if not enteras:                  # (2-dic) ni una oracion entera: nada (antes se cortaba a media frase)
                    continue
                k = enteras[-1]
                b = _con_margen(a, ors[k][1], ors, 0, k + 1, cola, it.get("dur"))[1]
                ors = ors[:k + 1]
                texto = " ".join(str(o[3]) for o in ors if len(o) > 3).strip() or texto
            if b - a < VOZ_RESPALDO_MIN_S:
                continue
            if any(e["item"] is it and a < e["fin"] + 6.0 and b > e["ini"] - 6.0 for e in elegidas):
                continue
            elegidas.append({"item": it, "ini": a, "fin": b, "zona": zona, "tipo": tipo, "texto": texto,
                             "oraciones": ors, "papel": "historia", "momento_voz": zona, "respaldo": True})
            tiempo[zona] = tiempo.get(zona, 0.0) + (b - a)
    pesos_papel = {"apertura": 0, "historia": 1, "cierre": 2}
    elegidas.sort(key=lambda e: (_orden_zona(e["zona"]), pesos_papel[e["papel"]], _hora(e["item"], e["ini"])))
    return elegidas


# (29-nov, la persona, con «Voz original» encendida: «si activo esto de verdad debe poner fragmentos de la voz original
# de un momento importante en los videos») MEDIDO en el XV 21-nov: un solo pasaje «de corrido» en todo el evento -> una
# voz por version y, sin ese pasaje, ninguna y sin avisar. Con el interruptor encendido cada version lleva al menos
# VOZ_MINIMO voces: si los discursos de corrido no alcanzan, entra lo mejor que haya de un momento importante.
VOZ_MINIMO = {"1min": 1, "3min": 2, "15min": 5, "30min": 9}      # (30-nov: 15 3 -> 5, 30 4 -> 9)
VOZ_MINIMO[PLANTILLA_VOZ] = 1
VOZ_NOTA_LARGO = 2            # (30-nov) nota de la IA editora (0-10) desde la que una frase que se entiende entra en los
#                               largos para llegar al minimo (antes 4: en la boda 14-nov quedaban 2 de 7)
VOZ_PARTE_RESPALDO = 0.8      # una voz de respaldo puede llenar hasta esta parte de su capitulo (la normal: VOZ_PARTE_ZONA)
VOZ_RESPALDO_MIN_S = 2.0      # s minimos de una voz de respaldo
OIDO_HABLA = 0.6              # (0-1 del oido) desde aqui «alguien habla»...
OIDO_MUSICA = 0.35            # ...y la musica por debajo de esto (si no, es una cancion)
ETIQUETAS_HABLA = ("sacerdote", "votos", "brindis")       # la IA local vio a alguien que habla a los demas


def _voces_respaldo(items, de_zona, primera, lo, hi, fps, excluir=(), cola=0.0):
    """Lo mejor que hay cuando no alcanzan los pasajes de corrido, de mas a menos fiable:
      1) pasajes que las reglas normales dejaron fuera (su momento no tiene capitulo, o no cabian enteros);
      2) «cortos»: habla seguida que no llega a pasaje (escenas_ia.cortos_de);
      3) frases clave sueltas (votos, «los declaro», brindis, felicidades...);
      4) sin transcripcion: donde el oido oye HABLA sin musica en una toma en que la IA vio a quien habla.
    NUNCA la letra de una cancion: en una toma que DaVinci clasifico como musica solo vale lo que trae palabras de
    discurso (claves) o es un brindis/votos/pastor; y del oido, solo con la musica baja.
    Devuelve [(puntaje, item, tipo, ini, fin, zona, oraciones, texto)] de mejor a peor."""
    cand = []
    lo = min(lo, 3.0)
    for it in items:
        if it.get("tipo") != "video" or it.get("descartar") or it.get("nombre") in excluir:
            continue
        musica = "music" in str(it.get("categoria_audio") or "").lower()

        def zona_de(t):
            mom = Planificador.momento_en(it, t)
            return mom if mom in de_zona else primera if mom == "MAQUILLAJE" else None

        for peso, grupo in ((1.0, it.get("pasajes") or []), (0.7, it.get("cortos") or [])):
            for pa in grupo:
                zona = zona_de((pa["ini"] + pa["fin"]) / 2.0)
                if zona is None:
                    continue
                if pa["tipo"] == "DISCURSO" and pa.get("claves", 0) < (2 if musica else 1):
                    continue                     # letra de cancion o charla sin nada que decir
                for a, b, pal in _trozos(pa, min(lo, pa["fin"] - pa["ini"]), hi, cola, it.get("dur"))[:2]:
                    ors = [o for o in pa.get("oraciones") or [] if o[0] >= a - 0.05 and o[1] <= b + 0.05]
                    texto = " ".join(str(o[3]) for o in ors if len(o) > 3).strip() or pa.get("texto") or ""
                    cand.append((peso * pa.get("puntaje", 0.5), it, pa["tipo"], a, b, zona, ors, texto))
        for fr in it.get("frases") or []:
            zona = zona_de(fr["ini"])
            if zona is None or not 1.2 <= fr["fin"] - fr["ini"] <= 9.0:
                continue
            if musica and fr["tipo"] in ("AMOR", "DISCURSO", "XV"):
                continue                         # «te amo», «para siempre», «felicidades»: tambien lo dicen las canciones
            # (2-dic) la frase ENTERA (o nada): la frase clave guardada podia empezar a media idea («te sostenga y te
            # bendiga a mí y la bendición de»)
            ent = _frases_voz().frase_entera(it, fr["ini"], fr["fin"], fr.get("texto") or "", fr["tipo"])
            if ent is None:
                continue
            a_, b_ = _con_margen(ent[0], ent[1], [], 0, 0, cola, it.get("dur"))
            cand.append((0.6 * fr.get("puntaje", 0.5), it, fr["tipo"], a_, b_, zona, [], ent[2]))
        o = it.get("oido") or {}
        paso, ven = float(o.get("paso") or 0.0), float(o.get("ventana") or 0.0)
        etiquetas = (it.get("ia") or {}).get("etiquetas") or []
        # (2-dic) sin transcripcion no se sabe si dice algo ni donde acaba la frase: solo si NO se pudo transcribir (si se
        # transcribio y no quedo nada, es que no dijo nada que valga)
        if paso and not it.get("transcrita") and not it.get("pasajes") and not it.get("cortos")                 and any(e in etiquetas for e in ETIQUETAS_HABLA):
            habla, mus = o.get("habla") or [], o.get("musica") or []
            k = 0
            while k < len(habla):                # tramos seguidos de ventanas con habla y sin musica
                j = k
                while j < len(habla) and habla[j] >= OIDO_HABLA and (mus[j] if j < len(mus) else 0.0) <= OIDO_MUSICA:
                    j += 1
                if j > k:
                    a = k * paso + (ven - paso) / 2.0 if k else 0.0
                    b = min(float(it.get("dur") or 0.0), (j - 1) * paso + ven)
                    if b - a > hi * LARGO_FRASE_X:
                        # (2-dic) sin transcripcion no se sabe donde acaba una frase: se corta en la ventana con
                        # menos habla entre lo y el tope (la pausa mas probable), no a hi segundos justos
                        m = [(habla[q], q) for q in range(k, j) if lo <= (q * paso + ven / 2.0) - a <= hi * LARGO_FRASE_X]
                        if m:
                            b = min(b, min(m)[1] * paso + ven / 2.0)
                        else:
                            b = min(b, a + hi)
                    zona = zona_de((a + b) / 2.0)
                    if zona is not None and b - a >= lo:
                        cand.append((0.4 * sum(habla[k:j]) / (j - k), it, "HABLA", a, b, zona, [], ""))
                k = max(j, k + 1)
    cand.sort(key=lambda c: -c[0])
    return [c for c in cand if es_predica(c[1], c[2], c[3], c[4], c[5])]


# (2-dic, REGLA de la persona: «la voz original tiene muchos detalles: SOLO voz si alguien está dando una prédica, no
# conversaciones, ya que al principio del video lo está guiando el fotógrafo y se escucha eso»; VISTO en el de 30 min
# de la boda 14-nov: «si quieres hoy vamos a hacer una toma así» en el maquillaje, clasificado DISCURSO) la voz original
# encima de la música es SOLO la prédica: el pastor (o el padre) hablando de corrido en la ceremonia. Nada del
# maquillaje (ahí habla quien graba), ni votos sueltos, brindis, «cortos» ni lo que solo oye el oído
PREDICA_TIPOS = ("PASTOR",)
PREDICA_DISCURSO_MIN_S = 12.0    # un DISCURSO en la iglesia cuenta como prédica si alguien habla de corrido tanto


VOZ_CLAVE_DISCURSO_MIN_S = 4.0   # (mejora 2385) en la ceremonia, alguien que habla de corrido al menos esto


def es_voz_clave(it, tipo, a, b, zona):
    """(21-dic, mejora 2385; la persona: «en las plantillas de 3 minutos las voces, en boda, pueden ser los votos o las
    palabras del pastor: voces clave con sentido; no cortes el audio sin sentido») Lo que puede sonar sobre la música en
    una horizontal automática de 3 min: la prédica (como es_predica), los VOTOS y el «sí, acepto» (TIPOS_VOZ), y en la
    CEREMONIA quien habla de corrido VOZ_CLAVE_DISCURSO_MIN_S o más (el rito: «…que no falte lo necesario en nuestro
    hogar»). Nunca en el maquillaje (ahí habla el fotógrafo) ni los discursos y brindis de la fiesta. La frase va
    siempre entera (_trozos / frases_voz.frase_entera)."""
    if zona == "MAQUILLAJE" or (it or {}).get("momento") == "MAQUILLAJE":
        return False
    if tipo in PREDICA_TIPOS or tipo in TIPOS_VOZ:
        return True
    if tipo == "DISCURSO" and zona == "IGLESIA":
        for pa in (it or {}).get("pasajes") or []:
            if pa.get("tipo") in ("DISCURSO", "PASTOR") and pa["ini"] <= a + 0.5 and pa["fin"] >= b - 0.5:
                return pa["fin"] - pa["ini"] >= VOZ_CLAVE_DISCURSO_MIN_S
    return False


def es_predica(it, tipo, a, b, zona):
    if zona == "MAQUILLAJE" or (it or {}).get("momento") == "MAQUILLAJE":
        return False
    if tipo in PREDICA_TIPOS:
        return True
    if tipo == "DISCURSO" and zona == "IGLESIA":
        for pa in (it or {}).get("pasajes") or []:
            if pa.get("tipo") in ("DISCURSO", "PASTOR") and pa["ini"] <= a + 0.5 and pa["fin"] >= b - 0.5:
                return pa["fin"] - pa["ini"] >= PREDICA_DISCURSO_MIN_S
    return False


def _inicios(piezas, z0):
    out, pos = [], z0
    for p in piezas:
        out.append(pos)
        pos += p["dur_f"]
    return out


def _mover_corte(piezas, k, delta, fps, minimo_s=0.8):
    """(1.8.7) Corre el corte entre el plano k y el k+1 `delta` cuadros (positivo: el k dura mas y el k+1 empieza
    despues). El largo de la zona no cambia. El plano k+1 corre su toma lo mismo (si estaba en sincronia, sigue).
    False si alguno quedaria muy corto o su toma no da para eso."""
    if not delta:
        return True
    if k + 1 >= len(piezas):
        return False
    a, b = piezas[k], piezas[k + 1]
    if b.get("rampa"):                  # (1.9.1) un tramo de speed ramp empieza donde sigue la toma: no se corre
        return False
    if any(x.get("final") or x.get("heroe") for x in (a, b)):
        return False
    if a["dur_f"] + delta < minimo_s * fps or b["dur_f"] - delta < minimo_s * fps:
        return False
    if delta > 0 and a["tipo"] != "foto" and a["ini"] + (a["dur_f"] + delta) / float(fps) > a["item"]["dur"] - 0.2:
        return False
    if b["tipo"] != "foto":
        nuevo = b["ini"] + delta / float(fps)
        if nuevo < 0.2 or nuevo + (b["dur_f"] - delta) / float(fps) > b["item"]["dur"] - 0.2:
            return False
        b["ini"] = nuevo
    a["dur_f"] += delta
    b["dur_f"] -= delta
    return True


def _sincronizar(v, piezas, z0, j, lead, largo, plan, fps):
    """(1.8.7) El plano j pasa a ser el de quien habla, sincronizado con su voz (entra `lead` cuadros despues de que
    empieza la voz: corte J). Deja de verse antes de que la voz termine (corte L): si el plano dura mas, el corte se
    adelanta y el siguiente plano se alarga. True si quedo en sincronia."""
    p, c = piezas[j], v["item"]
    a = v["ini"] + lead / float(fps)                     # lo que se oye cuando entra el plano
    resto = (largo - lead) / float(fps) - VOZ_SALE_ANTES_S
    if resto < 1.5:
        return False
    if p["dur_f"] / float(fps) > resto:
        quiero = int(round(resto * fps))
        if not _mover_corte(piezas, j, quiero - p["dur_f"], fps):
            # se le veria hablar sin voz: no, salvo que el plano se pueda partir (la segunda mitad son reacciones)
            if p["dur_f"] / float(fps) > resto + VOZ_SALE_ANTES_S and p["dur_f"] / float(fps) <= VOZ_HABLA_MAX_S:
                return False
    d = p["dur_f"] / float(fps)
    malos = plan.vista(c)[0] if plan is not None else []
    if a + d > c["dur"] - 0.15 or any(x < a + d and y > a for x, y in malos):
        return False
    p.update({"tipo": c["tipo"], "item": c, "ini": a, "sincro": True, "habla": 1, "voz_tipo": v.get("tipo"),
              "voz_momento": v.get("momento_voz"),
              "momento": Planificador.momento_en(c, a + d / 2.0),
              "hash": plan.huella(c, a + d / 2.0) if plan is not None else None})
    for clave in ("vel", "relleno", "lento_natural", "conformado"):
        p.pop(clave, None)
    v["sincro"] = True
    return True


def _otra_vez_quien_habla(v, piezas, z0, largo, plan, fps):
    """(1.8.7, la persona: «la persona que habla, un par de tomas que la enfoque para dar contexto») Hacia el final de
    la voz se vuelve a ver a quien habla, mas cerca y en sincronia (corte L: deja de verse antes de que termine). True
    si quedo."""
    if plan is None:
        return False
    c = v["item"]
    ini = _inicios(piezas, z0)
    fin_v = v["pos"] + largo
    ya = [ini[k] + p["dur_f"] for k, p in enumerate(piezas) if p.get("sincro") and p.get("item") is c
          and ini[k] < fin_v and ini[k] + p["dur_f"] > v["pos"]]
    desde = (max(ya) if ya else v["pos"]) + int(HABLA_OTRA_VEZ_S * fps)
    hasta = fin_v - int(VOZ_SALE_ANTES_S * fps)
    malos = plan.vista(c)[0]
    for k in sorted(range(len(piezas)), key=lambda k: -ini[k]):           # la mas cercana al final primero
        p = piezas[k]
        if ini[k] < desde or ini[k] + p["dur_f"] > hasta or p["dur_f"] < int(HABLA_OTRA_VEZ_S * fps) or \
                p.get("final") or p.get("heroe") or p.get("sincro") or p.get("dron_clave") or p.get("rampa"):
            continue
        t = v["ini"] + (ini[k] - v["pos"]) / float(fps)
        d = p["dur_f"] / float(fps)
        if t < 0.2 or t + d > c["dur"] - 0.15 or any(x < t + d and y > t for x, y in malos):
            continue
        p.update({"tipo": c["tipo"], "item": c, "ini": t, "sincro": True, "habla": 2, "voz_tipo": v.get("tipo"),
                  "voz_momento": v.get("momento_voz"),
                  "momento": Planificador.momento_en(c, t + d / 2.0), "hash": plan.huella(c, t + d / 2.0)})
        for clave in ("vel", "relleno", "lento_natural", "conformado", "zoom"):
            p.pop(clave, None)
        return True
    return False


def _corto(it):
    """El lado corto de la toma (px)."""
    return min(float(it.get("ancho") or 1920), float(it.get("alto") or 1080))


LINEA_V = [1080, 1920]           # (1.9.1) el tamaño de la linea 9:16 (lo pone poner_vertical)


def _a_unidad_pan(pan_tilt, it):
    """(18-dic; VISTO en el VERTICAL de 1 min del XV 13-dic, 1,8 s en NEGRO con una tira de la carpa a la derecha: el dron
    corrido 1166 px se movía 3684) encuadre.acercar da píxeles de la línea, y en la 9:16 el Pan/Tilt de DaVinci va en
    otra unidad (vertical.unidad_pan: 3,16 px por unidad con un 16:9), como ya hacían vertical.pan_para y
    armar_ref._centrar_aereo. (pan, tilt) en la unidad de DaVinci."""
    import vertical as _vt
    w, h = float(it.get("ancho") or 1920), float(it.get("alto") or 1080)
    u = _vt.unidad_pan(w, h, LINEA_V[0], LINEA_V[1]) or 1.0
    return round(pan_tilt[0] / u, 1), round(pan_tilt[1] / u, 1)


def _linea_v(it):
    """(ancho, alto, proporcion de la toma) para encuadre.acercar en la linea 9:16."""
    w, h = float(it.get("ancho") or 1920), float(it.get("alto") or 1080)
    prop = max(w, h) / max(1.0, min(w, h)) if it.get("horizontal", True) else min(w, h) / max(1.0, max(w, h))
    return LINEA_V[0], LINEA_V[1], prop


def adaptar_vertical(puestos, fps, items):
    """(1.9.1, la persona: «si escojo plantillas, igual armas con lo de video en horizontal adaptado a vertical...; pule
    más eso y en los videos largos hazlo mejor») En 9:16, cada toma HORIZONTAL se ve por la franja de lo importante
    (vertical.py): la festejada al centro y ninguna cara cortada por el borde. En los planos largos que lo necesitan
    (vertical.MOVER_MIN_S) la franja la SIGUE: un Transform «REENCUADRE» de Fusion detras del estabilizador (la camara
    lenta queda fija). Los que ya centro enfocar (quien habla, aereas) no se tocan. Devuelve (fijas, que siguen)."""
    if not VERTICAL:
        return 0, 0
    orden = [(p, x) for p, x in puestos if p["tipo"] == "video" and p["item"].get("horizontal", True)
             and not p.get("encuadre") and not de_cabeza(p["item"])]
    if not orden:
        return 0, 0
    try:
        vt = _modulo("vertical")
        est = _modulo("estabilizar")
    except Exception as ex:
        aviso("Sin encuadre vertical (%s)" % ex)
        return 0, 0
    t0 = time.time()
    vt.preparar(log=print)                      # la IA de vista en la GPU (si cabe) y su presupuesto de tiempo
    ps = vt.protas(items, TIPO_EVENTO)
    ancho_l, alto_l = LINEA_V
    vels = [est.velocidad(x) for _, x in orden]

    def tramo(p, vel):
        # (1.9.1) los tres tramos de un speed ramp se miden juntos (todo su tramo): la misma franja fija en los tres
        if p.get("rampa_tramo"):
            return tuple(p["rampa_tramo"])
        if p.get("trozo_tramo"):                 # (2015) los trozos de un plano partido: la misma franja fija
            return tuple(p["trozo_tramo"])
        return (_ini_visto(p), p["dur_f"] / float(fps) * vel)

    claves = {}
    for (p, _x), vel in zip(orden, vels):
        claves.setdefault((p["item"]["ruta"],) + tramo(p, vel), p["item"])

    def medir(par):
        clave, it = par
        try:
            return clave, vt.medir(it, clave[1], clave[2], ps, TIPO_EVENTO)
        except Exception:
            return clave, None
    with ThreadPoolExecutor(ESTAB_PARALELO) as ex:
        medidas = dict(ex.map(medir, claves.items()))
    cams = []
    for (p, _x), vel in zip(orden, vels):
        it = p["item"]
        try:
            fr = vt.franja(float(it.get("ancho") or 1920), float(it.get("alto") or 1080), ancho_l, alto_l,
                           float(p.get("zoom") or 1.0))
            cams.append(vt.camino(medidas.get((it["ruta"],) + tramo(p, vel)), fr, p["dur_f"] / float(fps),
                                  mover=not _lento_de_verdad(p) and not p.get("rampa") and not p.get("trozo_id")))
        except Exception:
            cams.append(None)
    vt.guardar()
    fijas = siguen = parejas = 0
    for ((p, x), vel), cam in zip(zip(orden, vels), cams):
        if not cam:
            continue
        it = p["item"]
        w, h = float(it.get("ancho") or 1920), float(it.get("alto") or 1080)
        z, zs = float(p.get("zoom") or 1.0), float(p.get("estab_zoom") or 1.0)
        if (p.get("toma_final") or p.get("final")) and z <= 1.0 and zs <= 1.0 and _mejora(2316) and abrir_pareja(
                p, x, vt.pareja(medidas.get((it["ruta"],) + tramo(p, vel)), vt.franja(w, h, ancho_l, alto_l)), w, h):
            parejas += 1
            continue
        if "fija" in cam:
            p["encuadre"] = (z, vt.pan_para(cam["fija"], w, h, ancho_l, alto_l, z, zs), 0.0)    # lo pone acercar()
            fijas += 1
        elif vt.aplicar_camino(x, cam, fps, _ini_visto(p), vel, zs, z,
                               vt.franja(w, h, ancho_l, alto_l), aviso):
            siguen += 1
    print("9:16: %d tomas horizontales en %.0f s: %s%s." % (len(orden), time.time() - t0, vt.resumen(cams),
                                                         "; el final abierto para los dos novios" if parejas else ""))
    return fijas, siguen


def abrir_pareja(p, x, pj, w, h):
    """(mejora 2316) El final en 9:16 con los novios lejos uno del otro (vertical.pareja): un comp de Fusion en el clip
    (vertical.aplicar_pareja) los deja enteros a los dos, con la toma desenfocada y oscura arriba y abajo. El clip queda
    sin acercar ni correr (la linea recorta el centro del comp). Si DaVinci no lo toma, queda la franja de siempre.
    True si quedo abierto."""
    if not pj or not _modulo("vertical").aplicar_pareja(x, pj, w, h, aviso):
        return False
    p["encuadre"] = (1.0, 0.0, 0.0)                       # lo pone acercar(): ni zoom ni Pan sobre el comp
    p["vestido"] = p["pareja_916"] = True                 # sin enfoque de cine (el Depth Map veria el fondo)
    p["estabilizar"] = False
    return True


def aereas_antes(planes, fps):
    """(2-dic, MEDIDO: casi 3 min de la línea de 15 min con la IA mirando las aéreas mientras DaVinci ocupaba la tarjeta)
    En el plan previo —sin DaVinci, con la tarjeta libre— la IA mira lo importante de cada plano de dron planeado; en el
    armado enfocar() ya lo encuentra en la memoria de encuadre (vale lo visto a menos de 1 s). Devuelve cuántos miró."""
    try:
        enc = _modulo("encuadre")
    except Exception:
        return 0
    t0, n = time.time(), 0
    for _ver, _tpl, _intro, zonas in planes:
        for _nombre, _z0, _z1, piezas in zonas:
            for p in piezas:
                it = p.get("item") or {}
                if p.get("tipo") != "dron" or not it.get("ruta"):
                    continue
                try:
                    enc.sujeto_aereo(it["ruta"], float(p.get("ini") or 0.0) + p["dur_f"] / (2.0 * fps))
                    n += 1
                except Exception:
                    pass
    if n and time.time() - t0 >= 2.0:
        print("Aéreas: lo importante de %d planos de dron, visto antes de abrir DaVinci (%s)." % (
            n, _min_seg(time.time() - t0)))
    return n


def enfocar(zonas, fps):
    """(1.8.7) El encuadre de quien habla (su cara, con la IA de caras: algo acercado la primera vez, mas cerca la
    segunda) y de las aereas (lo importante al centro, con la IA de vista). Pone p['encuadre'] = (zoom, pan, tilt);
    acercar() lo aplica en DaVinci. Devuelve (caras, aereas)."""
    try:
        enc = _modulo("encuadre")
    except Exception as ex:
        aviso("Sin encuadre automatico (%s)" % ex)
        return 0, 0
    n_c = n_a = 0
    for _nombre, _z0, _z1, piezas in zonas:
        for p in piezas:
            it = p.get("item") or {}
            # (18-dic, mejoras 2370 y 2374) el acercamiento de un discurso sin otra toma va a la cara de QUIEN HABLA
            # (LR-ASD; si no, la boca que se mueve), no al centro; si no se sabe quién, queda al centro como estaba
            for _o, q in p.get("cortes_vivo") or []:
                if q.get("acercado_vivo") and not q.get("encuadre") and not VERTICAL:
                    try:
                        c = enc.quien_habla(q["item"]["ruta"], float(q.get("ini") or 0.0) + q["dur_f"] / (2.0 * fps))
                        if c:
                            z = float(q.get("zoom") or VIVO_ACERCAR_HD)
                            pan, tilt = enc.acercar(c[0], c[1], z, (0.5, 0.42))
                            q["encuadre"] = (z, pan, tilt)
                            n_c += 1
                    except Exception:
                        pass
            if p["tipo"] == "foto" or not it.get("horizontal", True) or p.get("final") or p.get("heroe"):
                continue
            medio = float(p.get("ini") or 0.0) + p["dur_f"] / (2.0 * fps)      # el centro de la ventana (tambien en lento)
            try:
                if p.get("habla"):
                    # (1.8.7, MEDIDO) la cara mas grande era a veces el padrino, no el sacerdote que hablaba: se
                    # centra la cara de QUIEN HABLA (la boca que se mueve; si no, la IA de vista); si no se sabe quien
                    # es, el plano queda abierto (da mas contexto que acercarse a una cara cualquiera)
                    c = None
                    if p.get("voz_momento") == "IGLESIA" and p.get("voz_tipo") in ("PASTOR", "DISCURSO"):
                        c = enc.el_sacerdote(it["ruta"], medio)      # (1.8.7) el sermon es del sacerdote, no del novio
                    if c is None:
                        c = enc.quien_habla(it["ruta"], medio)
                    if c:
                        z = ZOOM_HABLA[1] if p["habla"] == 2 else ZOOM_HABLA[0]
                        # (2-dic, la persona: «no se ve bien») lo que la toma da nitido: una de 1920 (Full HD) se
                        # acercaba hasta 1,38x y quien hablaba salia blando; ahora hasta ZOOM_HABLA_HD (4K, hasta 2x)
                        z_tope = min(ZOOM_HABLA_MAX, max(ZOOM_HABLA_HD, float(it.get("ancho") or 1920) / 1920.0))
                        if c[2] > 0.30:                  # la cara ya ocupa mucho: no tanto
                            z = min(1.0 + (z - 1.0) * 0.5, z_tope)
                        else:
                            # (1.8.7, visto en NUESTRA BODA: con 1,12x quien hablaba al borde se quedaba al borde y en la
                            # casa las caras eran de 5 % del alto) que su cara quede de plano medio la 1.a vez y medio
                            # corto la 2.a, y lo bastante para traerla al centro, sin pasar de lo que la toma da nitido
                            # (4K en una linea de 1080: hasta 2x)
                            z_max = min(z_tope, ZOOM_HABLA_MAX if c[2] >= CARA_HABLA_SEGURA else 1.5)
                            z = max(z, CARA_HABLA[1 if p["habla"] == 2 else 0] / max(c[2], 0.01))
                            lejos = abs(c[0] - 0.5) * 2.0
                            if lejos < 0.95:
                                z = max(z, 1.0 / (1.0 - lejos))
                            z = round(min(z, z_max), 3)
                        if VERTICAL:
                            # (1.9.1) en 9:16 la franja ya es un tercio del ancho (como un 3x a lo ancho): no se acerca
                            # la 1.a vez y la 2.a un poco, si la toma lo da nitido; se corre hasta su cara
                            z = 1.0 if p["habla"] != 2 or _corto(it) * 9.0 / 16.0 / ZOOM_HABLA[0] < 1080 \
                                else ZOOM_HABLA[0]
                            pan, tilt = _a_unidad_pan(enc.acercar(c[0], c[1], z, (0.5, 0.42), *_linea_v(it)), it)
                        else:
                            pan, tilt = enc.acercar(c[0], c[1], z, (0.5, 0.42))
                        p["encuadre"] = (z, pan, tilt)
                        n_c += 1
                elif p["tipo"] == "dron":
                    s = enc.sujeto_aereo(it["ruta"], medio)
                    if VERTICAL:
                        # (1.9.1) en 9:16 la franja de la aerea se corre a lo importante sin acercar (como en las
                        # plantillas, armar_ref._centrar_aereo): antes salia con la cuenta del 16:9 y casi no se movia
                        if s and abs(s[0] - 0.5) > 0.03:
                            pan, _t = _a_unidad_pan(enc.acercar(s[0], 0.5, 1.0, (0.5, 0.5), *_linea_v(it)), it)
                            p["encuadre"] = (1.0, pan, 0.0)
                            n_a += 1
                    elif s and (abs(s[0] - 0.5) > 0.12 or abs(s[1] - 0.5) > 0.12):
                        pan, tilt = enc.acercar(s[0], s[1], ZOOM_AEREO)
                        p["encuadre"] = (ZOOM_AEREO, pan, tilt)
                        n_a += 1
            except Exception:
                continue
    try:                                     # (2-dic) lo que no se preguntó a la IA por su tope de tiempo (encuadre)
        if enc.saltados():
            print("   encuadre: %d planos sin preguntar a la IA (tope de %.0f s por versión): quedan abiertos." % (
                enc.saltados(), enc.IA_TOPE_S))
    except Exception:
        pass
    return n_c, n_a


def _partir_habla(v, piezas, z0, j, plan, fps):
    """(1.8.7) Si se ve a quien habla mas de VOZ_HABLA_MAX_S, el plano se parte en una pausa cerca de la mitad: la
    segunda parte es otra camara en el mismo instante (sincronia) o, si no hay, una foto de ese momento (la novia, los
    invitados: reacciones), y la voz sigue sonando encima. True si lo partio."""
    if plan is None:
        return False
    p, c = piezas[j], v["item"]
    if p["dur_f"] / float(fps) <= VOZ_HABLA_MAX_S:
        return False
    ini = _inicios(piezas, z0)
    medio = ini[j] + p["dur_f"] // 2
    pausas = []
    ors = v.get("oraciones") or []
    for o1, o2 in zip(ors, ors[1:]):
        if o2[0] - o1[1] >= 0.12:
            pausas.append(v["pos"] + int(round(((o1[1] + o2[0]) / 2.0 - v["ini"]) * fps)))
    cerca = [x for x in pausas if ini[j] + int(2.5 * fps) <= x <= ini[j] + p["dur_f"] - int(2.0 * fps)]
    corte = min(cerca, key=lambda x: abs(x - medio)) if cerca else medio
    d1 = corte - ini[j]
    d2 = p["dur_f"] - d1
    t_c = v["ini"] + (corte - v["pos"]) / float(fps)      # el instante de la voz en el corte
    nueva = None
    por_ruta = {x["ruta"]: x for x in plan.vids}
    for s_ in c.get("simultaneas") or []:
        b = por_ruta.get(s_.get("ruta"))
        if b is None or b is c or not s_.get("audio") or not plan.puede_usar(b):
            continue
        tb = t_c - s_["desde"]
        if any(a0 <= tb and tb + d2 / float(fps) <= a1 for a0, a1 in plan.utiles(b)):
            nueva = plan._pieza(b, tb, d2)
            nueva.update({"sincro": True, "multicam": True, "reaccion": True})
            break
    if nueva is None and plan.sin_fotos():               # (mejora 2001) la película: sin fotos, el plano sigue entero
        return False
    if nueva is None:                                     # una foto de ese momento, la mas cercana en el tiempo
        try:
            hora = _hora(c, t_c)
            fotos = [f for f in plan.fotos if f["ruta"] not in plan.fotos_usadas
                     and f.get("momento") == Planificador.momento_en(c, t_c) and (f.get("ia") or {}).get("util") is not False
                     and f.get("caras")]
            f = min(fotos, key=lambda f: abs((_hora(f) - hora).total_seconds())) if fotos else None
        except Exception:
            f = None
        if f is None or abs((_hora(f) - hora).total_seconds()) > 900:
            return False
        plan.fotos_usadas.add(f["ruta"])
        nueva = {"tipo": "foto", "item": f, "dur_f": d2, "orden": _hora(f), "momento": f.get("momento"),
                 "relleno": True, "reaccion": True, "hash": int(f["dhash"], 16) if f.get("dhash") else None}
    p["dur_f"] = d1
    piezas.insert(j + 1, nueva)
    return True


def _reaccion(v, piezas, z0, j, largo, plan, fps):
    """(1.8.7) Despues de ver a quien habla, OTRA camara en el MISMO instante (las «simultaneas» que confirmo el
    sonido): la novia escuchando, los invitados... reacciones de verdad, en sincronia. True si puso una."""
    if plan is None or j + 1 >= len(piezas):
        return False
    if _partir_habla(v, piezas, z0, j, plan, fps):
        return True
    c = v["item"]
    ini = _inicios(piezas, z0)
    k = j + 1
    if ini[k] >= v["pos"] + largo - int(1.0 * fps) or piezas[k].get("final") or piezas[k].get("heroe"):
        return False
    t_c = v["ini"] + (ini[k] - v["pos"]) / float(fps)     # el instante de la voz cuando entra el plano k
    d = piezas[k]["dur_f"] / float(fps)
    por_ruta = {x["ruta"]: x for x in plan.vids}
    for s_ in c.get("simultaneas") or []:
        b = por_ruta.get(s_.get("ruta"))
        if b is None or b is c or not s_.get("audio") or not plan.puede_usar(b):
            continue
        tb = t_c - s_["desde"]
        if any(a0 <= tb and tb + d <= a1 for a0, a1 in plan.utiles(b)):
            nueva = plan._pieza(b, tb, piezas[k]["dur_f"])
            nueva.update({"sincro": True, "multicam": True, "reaccion": True})
            piezas[k] = nueva
            return True
    return False


def _misma_toma_en_sincro(v, piezas, z0, largo, fps):
    """(1.8.7) Bajo la voz, otro plano de la MISMA toma (otra parte de quien habla) se le veria mover los labios con
    otras palabras: se pone en el instante que suena (sincronia)."""
    c, n = v["item"], 0
    ini = _inicios(piezas, z0)
    fin_v = v["pos"] + largo
    for k, p in enumerate(piezas):
        if p.get("sincro") or p["tipo"] == "foto" or p.get("item") is not c:
            continue
        if ini[k] + p["dur_f"] <= v["pos"] or ini[k] >= fin_v:
            continue
        t = v["ini"] + (ini[k] - v["pos"]) / float(fps)
        if 0.2 <= t and t + p["dur_f"] / float(fps) <= c["dur"] - 0.2:
            p["ini"] = t
            p["sincro"] = True
            for clave in ("vel", "lento_natural", "conformado"):
                p.pop(clave, None)
            n += 1
    return n


def _cortes_en_pausas(v, piezas, z0, largo, fps):
    """(1.8.7) Bajo la voz los cortes caen en las PAUSAS entre oraciones (no a media palabra): cada corte se mueve a
    la pausa mas cercana si esta a menos de VOZ_PAUSA_TOL_S. Devuelve cuantos movio."""
    ors = v.get("oraciones") or []
    pausas = []
    for o1, o2 in zip(ors, ors[1:]):
        if o2[0] - o1[1] >= 0.12:
            pausas.append(v["pos"] + int(round(((o1[1] + o2[0]) / 2.0 - v["ini"]) * fps)))
    if not pausas:
        return 0
    fin_v = v["pos"] + largo
    tol = int(VOZ_PAUSA_TOL_S * fps)
    movidos, pos = 0, z0
    for k in range(len(piezas) - 1):
        pos += piezas[k]["dur_f"]                        # el corte entre k y k+1
        if pos <= v["pos"] + int(0.5 * fps) or pos >= fin_v - int(0.3 * fps):
            continue
        cerca = min(pausas, key=lambda x: abs(x - pos))
        delta = cerca - pos
        if 0 < abs(delta) <= tol and _mover_corte(piezas, k, delta, fps):
            pos += delta
            movidos += 1
    return movidos


def elegir_ambientes(items, sufijo, zonas, fps, voces=(), excluir=()):
    """(30-nov) Las tomas largas CON SU SONIDO (lo que oyo el oido: aplausos, vitores, risas, llanto) que suenan solas un
    rato en los de 15 y 30, como una voz mas (papel «ambiente»: se ve la toma en sincronia, despues otra camara o una
    foto de ese momento, y el sonido sigue). Nunca donde suena la musica del DJ (chocaria con la cancion del video).
    Devuelve [{item, ini, fin, zona, tipo, papel, ...}] como elegir_voces."""
    n = AMBIENTES.get(sufijo, 0)
    if n <= 0 or not voz_activa(sufijo):
        return []
    de_zona = {z[0]: z for z in zonas}
    lo, hi = AMBIENTE_S
    cand = []
    for it in items:
        if it.get("tipo") != "video" or it.get("descartar") or it.get("nombre") in excluir:
            continue
        o = it.get("oido") or {}
        paso, ven = float(o.get("paso") or 0.0), float(o.get("ventana") or 0.0)
        dur = float(it.get("dur") or 0.0)
        if not paso or not ven or dur < lo + 2 * MARGEN:
            continue
        mus = o.get("musica") or []
        ia = it.get("ia_tomas") or {}
        claves = [x[0] for x in ia.get("clave") or []]
        emo, paso_e = ia.get("emo") or [], float(ia.get("paso") or 0.0)
        for g in AMBIENTE_SONIDOS:
            for j, p in enumerate(o.get(g) or []):
                if p < max(AMBIENTE_MIN, OIDO_EMOCION.get(g, (0.3, 0))[0]):
                    continue
                if j < len(mus) and mus[j] > AMBIENTE_MUSICA_MAX:
                    continue
                pico = j * paso + ven / 2.0
                a = max(MARGEN, pico - AMBIENTE_ANTES_S)
                b = min(dur - MARGEN, a + hi)
                if b - a < lo:
                    continue
                mom = Planificador.momento_en(it, (a + b) / 2.0)
                if mom not in de_zona:
                    continue
                # (2-dic, la persona: «no pongas conversaciones sin sentido») si alguien platica encima del aplauso o
                # la risa (o la frase queda cortada por el tramo), este sonido no va
                if _frases_voz().charla_en(it, a, b, p):
                    continue
                # (2-dic, «solo voz si es una prédica, no conversaciones»: el fotógrafo guiando en el maquillaje) en el
                # maquillaje no suena nada de la toma, y en ningún momento un aplauso con alguien hablando encima
                if mom == "MAQUILLAJE" or _frases_voz().charla_tramos(it, a, b, permitido=lambda pa: False):
                    continue
                e = max([emo[k] for k in range(len(emo)) if paso_e and a <= k * paso_e <= b] or [0.0])
                sc = p * (1.2 if any(a <= t <= b for t in claves) else 1.0) * (1.0 + 0.3 * e)
                cand.append((sc, it, g, a, b, mom))
    cand.sort(key=lambda t: -t[0])
    elegidas, tiempo = [], {}
    for sc, it, g, a, b, mom in cand:
        if len(elegidas) >= n:
            break
        if any(e["item"] is it and a < e["fin"] + 8.0 and b > e["ini"] - 8.0 for e in list(voces) + elegidas):
            continue
        z = de_zona[mom]
        if tiempo.get(mom, 0.0) + (b - a) > AMBIENTE_PARTE_ZONA * (z[2] - z[1]) / float(fps):
            continue
        elegidas.append({"item": it, "ini": a, "fin": b, "zona": mom, "tipo": "AMBIENTE", "sonido": g, "texto": "",
                         "oraciones": [], "papel": "ambiente", "momento_voz": mom})
        tiempo[mom] = tiempo.get(mom, 0.0) + (b - a)
    return elegidas


# (3-dic, la persona: «las tomas de b-roll —el pastel, las mesas, las tomas cortas— no deben tener audio; todo sin audio.
# Los videos largos con sonido —bailes, votos, el pastor, la mamá o el papá hablando, un discurso— van en video largo»)
SONIDO_VIVO_CLAVES = ("vals", "baile", "votos", "discurso")
EN_VIVO_MUDO_MAX_S = 45.0     # una toma de apoyo larga (sin razón para sonar) entra hasta esto, sin su audio
BAILE_CLIP_MIN = 0.21         # CLIP: «people dancing at a party» desde aquí (fotos de la boda 14-nov: baile 0,20-0,23,
#                               lo común 0,13)
SONIDO_VIVO_HABLA = ("VOTOS", "DECLARACION", "DISCURSO", "PASTOR", "BRINDIS")
# (4-dic, la persona: «en tomas del pastel se escucha la voz de la gente; en tomas del vestido, el ruido del ambiente; no
# debe agarrar el audio original de los B-rolls: el análisis debe detectar que es un B-roll») VISTO en el de 30 min de la
# boda 14-nov: 071 (entrada de la novia, vestido), 081 (los novios posan en el jardín) y 087 («Decoración de mesa con
# pastel y luces», 72 s) iban en vivo como «show» porque el oído oía la música del lugar más que las voces; X-CLIP ve
# «baile» hasta en el vestido colgado (11 de 15 ventanas) y CLIP «votos» sin que nadie hable. Ahora un BAILE es baile solo
# si Gemma lo dice en su escena (o una etiqueta de baile concreta) o la IA de las tomas lo ve segura (CLAVE_VIVO_MIN), y
# nunca en una toma de detalle; «votos»/«discurso» vistos sin voz de corrido solo suenan si el oído oye hablar.
BAILE_ESCENA = ("bail", "vals", "danza", "coreograf")
BAILE_ETIQUETAS = ("primer_baile", "vals", "coreografia", "baile_sorpresa", "danza")
APOYO_ESCENA = ("decoraci", "decorad", "colgad", "adorno", "letrero", "señal", "exhibici", "arreglo", "pastel",
                "mesa", "detalle", "flores", "zapato", "anillo", "invitaci", "recuerdo")
SONIDO_HABLA_OIDO = 0.5       # el oído oye hablar (0-1, media del tramo) para que «votos» o «discurso» vistos suenen


def _texto_ia(v):
    ia = v.get("ia") or {}
    return str(ia.get("escena") or "").lower(), [str(e).lower() for e in ia.get("etiquetas") or []]


def es_toma_de_detalle(v):
    """(4-dic) B-roll de detalle según Gemma: el pastel, las mesas, la decoración, el vestido colgado, letreros, flores."""
    escena, etiquetas = _texto_ia(v)
    return "detalle" in etiquetas or any(w in escena for w in APOYO_ESCENA)


def baile_de_verdad(v, a, b):
    """(4-dic) ¿En el tramo [a, b] se baila de verdad? Gemma lo dice (escena o etiqueta concreta) o la IA de las tomas lo
    ve segura; nunca en una toma de detalle. La música del lugar o X-CLIP solos no bastan (se equivocan)."""
    if es_toma_de_detalle(v):
        return False
    escena, etiquetas = _texto_ia(v)
    if any(w in escena for w in BAILE_ESCENA) or any(e in BAILE_ETIQUETAS for e in etiquetas):
        return True
    for t, k, *r in ((v.get("ia_tomas") or {}).get("clave") or []):
        if a <= t <= b and any(c in str(k).lower() for c in EN_VIVO_SHOW) and \
                not (r and isinstance(r[0], (int, float)) and r[0] < CLAVE_VIVO_MIN):
            return True
    return False


def habla_que_suena(pa, zona):
    """(4-dic) Un pasaje de la transcripción que SÍ se oye en un momento en vivo (como en voces_en_vivo): la prédica, los
    votos, o un discurso o brindis de corrido (en la iglesia o de PREDICA_DISCURSO_MIN_S o más). Lo demás (el fotógrafo
    dirigiendo, una plática) se calla, y sin eso de la toma solo quedaría el ruido del lugar."""
    t = pa.get("tipo")
    if t in PREDICA_TIPOS or t in ("VOTOS", "DECLARACION"):
        return True
    if t in ("DISCURSO", "BRINDIS"):
        return zona == "IGLESIA" or pa["fin"] - pa["ini"] >= PREDICA_DISCURSO_MIN_S
    return False


def _habla_oido(v, a, b):
    """Cuánto se habla (0-1, el oído) en el tramo [a, b] de la toma; 0 si no se sabe."""
    o = v.get("oido") or {}
    paso = float(o.get("paso") or 0.0)
    if paso <= 0:
        return 0.0
    i0 = int(a / paso)
    h = [x for x in (o.get("habla") or [])[i0:max(i0 + 1, int(b / paso))] if isinstance(x, (int, float))]
    return sum(h) / len(h) if h else 0.0


def voz_de_corrido(v):
    """(7-dic) ¿La toma tiene un pasaje de voz de corrido (votos, prédica, discurso) de VOZ_VIVO_MIN_S o más, fuera
    del maquillaje (ahí habla el fotógrafo) y con sonido?"""
    if v.get("momento") == "MAQUILLAJE" or v.get("audio_pista") is False or toma_muda(v):
        return False
    return any(pa.get("tipo") in VOZ_ENTERA_TIPOS and pa["fin"] - pa["ini"] >= VOZ_VIVO_MIN_S
               for pa in v.get("pasajes") or [])


def toma_muda(v):
    """(7-dic, boda del 27-nov: la cámara grande grabó en silencio digital, -91 dB) ¿La toma no grabó sonido? (sin
    pista, o todo su audio medido por debajo de MUDA_DB)"""
    if v.get("audio_pista") is False:
        return True
    niv = [x for x in (v.get("audio") or []) if isinstance(x, (int, float))]
    return bool(niv) and max(niv) <= MUDA_DB


def razon_de_sonido(v, a, b, zona, claves=(), show=False):
    """¿El tramo [a, b] de la toma tiene RAZÓN para ir en vivo con su sonido? Alguien habla de corrido (votos, el
    pastor, la mamá, el papá, un discurso o un brindis: pasajes de la transcripción), un baile o show, o la IA vio ahí
    vals, baile, votos o discurso. En el maquillaje, nada (4-dic). Lo demás es toma de apoyo (B-roll): sin audio."""
    # (4-dic, «tomas del vestido... se escucha el ruido del ambiente») VISTO en la boda 14-nov: la 051 (la novia con el
    # vestido) tenía un «DISCURSO» que era el fotógrafo dirigiéndola; en vivo esa charla se calla y solo quedaba el ruido
    # del lugar. En los preparativos nada suena, y la voz que da razón es solo la que voces_en_vivo deja oír
    if zona == "MAQUILLAJE" or v.get("momento") == "MAQUILLAJE":
        return False
    z = zona or v.get("momento") or ""
    if any(habla_que_suena(pa, z) and pa["ini"] < b and pa["fin"] > a for pa in v.get("pasajes") or []):
        return True
    if show:
        return True
    # (4-dic) un B-roll (el pastel, la mesa, la decoración, el vestido) sin nadie hablando de corrido: nunca suena
    if es_toma_de_detalle(v):
        return False
    ks = [str(k).lower() for k in claves]
    if any(c in k for k in ks for c in ("vals", "baile")) and baile_de_verdad(v, a, b):
        return True
    return any(c in k for k in ks for c in ("votos", "discurso")) and _habla_oido(v, a, b) >= SONIDO_HABLA_OIDO


def sonido_en_vivo(p, zona, fps):
    """(3-dic, la persona: «está poniendo sonido en tomas que no deben tener; en tomas b-roll le pones sonido») VISTO en
    el de 30 min de la boda 14-nov: el maquillaje (024, 036, la 048 de 2,5 min, 055) y tomas de la ceremonia sin nadie
    hablando (066, 071, 081) iban «en vivo» con su audio. Un momento en vivo suena solo si hay RAZÓN: votos, prédica o
    discurso en el tramo (pasajes), un show o un baile, una clave de la IA (SONIDO_VIVO_CLAVES) o aplausos, vítores o
    risas que oye el oído. En el maquillaje, solo una prédica o discurso. Si no, es toma de apoyo: su imagen, sin su audio."""
    if p.get("vivo_mudo_fiesta"):                # (3-dic) en la fiesta suena el mix
        return False
    if p.get("sonido_evento") or p.get("fondo_vivo"):     # (7-dic) el evento sin sonido: el de este clip es el real
        return True
    it = p.get("item") or {}
    # (16-dic, mejora 2013, VISTO en la prueba de la boda 5-dic: el vals 071 no grabó sonido —silencio digital de
    # principio a fin— y salió 2:43 «en vivo con su sonido» con la música casi fuera: el vals MUDO) una toma muda va en
    # vivo con su imagen y la música de siempre (vivo_mudo), como una toma de apoyo larga; el plan no cambia
    if _mejora(2013) and toma_muda(it):
        return False
    a0 = float(p.get("ini") or 0.0)
    b0 = a0 + p["dur_f"] / float(fps)
    return bool(p.get("votos")) or razon_de_sonido(it, a0, b0, zona, [p.get("clave_vivo") or ""], p.get("show"))


def voces_en_vivo(zonas, fps):
    """(1.9.34) Los momentos en vivo del plan (piezas en_vivo) como «voces» de papel «vivo»: su propio audio, en
    sincronia con su imagen (pos = donde empieza el plano), sin aislar la voz (es el baile, la musica del DJ, la gente)
    y con la musica del video casi fuera debajo (MUSICA_EN_VIVO)."""
    out = []
    for nombre, z0, z1, piezas in zonas:
        ini = _inicios(piezas, z0)
        for k, p in enumerate(piezas):
            if not p.get("en_vivo") or p.get("tipo") != "video":
                continue
            if not sonido_en_vivo(p, nombre, fps):
                p["vivo_mudo"] = True            # (3-dic) toma de apoyo larga: su imagen, con la música
                continue
            dur_s = p["dur_f"] / float(fps)
            # (propuesta 4) el aplauso y la gente siguen sonando un poco despues del plano, antes que la cancion
            cola = max(0.0, min(EN_VIVO_COLA_S, float(p["item"].get("dur") or 0.0) - float(p["ini"]) - dur_s - 0.1))
            dur_s += cola
            a0, b0 = float(p["ini"]), float(p["ini"]) + dur_s
            # (2-dic, la persona: «no pongas conversaciones sin sentido») lo que se platica sin sentido (o la frase
            # que el borde del plano parte) se calla: el audio en vivo va en pedazos y en el hueco vuelve la musica;
            # la imagen no cambia. Pedazos de menos de VIVO_PEDAZO_MIN_S, fuera.
            try:
                # (2-dic, «solo voz si alguien está dando una prédica, no conversaciones») en vivo se oye la prédica y
                # los votos (el momento mismo); toda otra charla se calla (el baile y la gente siguen sonando)
                # (2-dic, «los videos de votos se cortan»: el voto del novio, «Denise, mi amor…», salía como DISCURSO de
                # 10 s y se callaba) en la ceremonia todo lo que se dice en el momento en vivo se oye
                # (4-dic) un brindis de corrido (la mamá, el papá) también se oye, como da razón en razon_de_sonido
                malos = _frases_voz().charla_tramos(p["item"], a0, b0, permitido=lambda pa, z=nombre: (
                    habla_que_suena(pa, z) or (pa.get("tipo") == "DISCURSO" and p.get("votos"))))
            except Exception:
                malos = []
            # (8-dic, la persona: «jamás se corta el audio de esas tomas»; VISTO en el de 15 min de la boda 27-nov: la
            # bendición —V014, 15 s— salió en 5 s y el discurso de la fiesta —V033, 17 s— en pedazos de 2-3 s) los votos
            # y la voz del celular con la imagen de la cámara grande encima (_fondo_vivo) suenan enteros
            if p.get("votos") or p.get("fondo_vivo"):
                malos = []
            # (17-dic, REGLA de la persona: «todos los discursos o palabras o bendiciones o cosas importantes deben estar
            # completos»; VISTO en el de 30 min del XV 13-dic: en «Unas palabras» se callaban las frases ENTRE los
            # pasajes del pastor —70 de 155 s en la toma de 479 s, 64 de 88 en la de 144 s— y en cada hueco la música
            # volvía a subir: la voz «se cortaba» y la música sonaba encima) si en el momento en vivo hay prédica,
            # discurso, votos, bendición o brindis, suena ENTERO; solo un momento sin nada de eso calla la charla
            elif _mejora(2363) and any(habla_que_suena(pa, nombre) and float(pa["ini"]) < b0 and float(pa["fin"]) > a0
                                       for pa in p["item"].get("pasajes") or []):
                malos = []
            pedazos, t = [], a0
            for ma, mb in malos + [(b0, b0)]:
                if ma - t >= VIVO_PEDAZO_MIN_S or (not malos and ma > t):
                    pedazos.append((t, ma, ma >= b0 - 0.01))
                t = max(t, mb)
            for pa, pb, ultimo in pedazos:
                out.append({"item": p["item"], "ini": pa, "fin": pb, "zona": nombre,
                            "tipo": "EN VIVO", "texto": "", "oraciones": [], "papel": "vivo", "momento_voz": nombre,
                            "show": bool(p.get("show")),       # (mejora 2396) un baile: suena con la música del salón
                            "pos": ini[k] + int(round((pa - a0) * fps)), "cola_vivo": cola if ultimo else 0.3,
                            "sin_charla": len(malos)})
    return out


VIVO_PEDAZO_MIN_S = 1.5
VOZ_ENTERA_TIPOS = ("VOTOS", "DECLARACION", "DISCURSO", "PASTOR")
VOZ_CLUSTER_S = 15.0         # (mejora 2367) lo que se dice con pausas de menos de esto va en el mismo momento en vivo
VOZ_CLUSTER_ANTES_S, VOZ_CLUSTER_DESPUES_S = 1.0, 1.5


def tramos_de_voz(tramos, voz):
    """(18-dic, mejora 2367; la persona: «que sean clips completos de las locuciones, del sermón… los mejores momentos de
    los sermones»; VISTO en el de 30 min del XV 13-dic: el momento en vivo del pastor eran 248 s de su toma y la
    transcripción solo tenía su prédica en 62) Los tramos de una toma CON voz de corrido (votos, prédica, discurso) se
    vuelven los grupos de lo que se dice (pausas de menos de VOZ_CLUSTER_S), desde un poco antes de la primera palabra
    hasta un poco después de la última; cada grupo es un momento en vivo posible (el armado elige los mejores según lo
    que quepa). Los tramos sin voz, igual (bailes, shows)."""
    out = []
    for a, b in tramos:
        dentro = sorted((max(a, p0), min(b, p1)) for p0, p1 in voz if p0 < b and p1 > a)
        if not dentro:
            out.append((a, b))
            continue
        grupos = [list(dentro[0])]
        for p0, p1 in dentro[1:]:
            if p0 - grupos[-1][1] <= VOZ_CLUSTER_S:
                grupos[-1][1] = max(grupos[-1][1], p1)
            else:
                grupos.append([p0, p1])
        out += [(max(a, g0 - VOZ_CLUSTER_ANTES_S), min(b, g1 + VOZ_CLUSTER_DESPUES_S)) for g0, g1 in grupos]
    return out


VOZ_ENTERA_HUECO_S = 6.0      # lo que se dice a menos de esto (el voto de la novia tras el del novio) va junto
VOZ_ENTERA_ANTES_S = 0.6      # antes de la primera palabra
VOZ_ENTERA_COLA_S = 1.0       # despues de la ultima
VOZ_ENTERA_MAX_X = 2.0        # como mucho 2 veces el largo maximo de un momento en vivo
VOZ_VIVO_MIN_S = 6.0          # (7-dic) una toma con tanta voz de corrido (votos, prédica…) va en vivo aunque sea corta


def cubrir_voces(voces, zonas, plan, fps):
    """(30-nov) Bajo cada voz de la historia y cada ambiente, los planos que no son de quien habla (ni sus reacciones
    en sincronia, ni la imagen final) pasan a ser de ESE momento: alternando una foto y una toma cercanas en la hora y
    parecidas a lo que se oye (Planificador.cobertura). Los planos de video que ya son de ese momento se quedan.
    Devuelve (fotos, tomas) puestas."""
    if plan is None:
        return 0, 0
    de_zona = {z[0]: z for z in zonas}
    n_f = n_v = 0
    for v in voces:
        if v.get("pos") is None or v.get("papel") not in ("historia", "ambiente") or v.get("zona") not in de_zona:
            continue
        _, z0, z1, piezas = de_zona[v["zona"]]
        largo = int(round((v["fin"] - v["ini"]) * fps))
        mom = v.get("momento_voz") or v["zona"]
        try:
            hv = _hora(v["item"], (v["ini"] + v["fin"]) / 2.0)
        except Exception:
            hv = None
        ref = plan.clip_en(v["item"], (v["ini"] + v["fin"]) / 2.0)
        plan.dice = plan.huella_dice(v.get("texto") or plan.lo_que_dice(v["item"], v["ini"], v["fin"]))
        ini = _inicios(piezas, z0)
        foto_toca, hubo_foto = True, False
        for k, p in enumerate(piezas):
            if ini[k] < v["pos"] or ini[k] + p["dur_f"] > v["pos"] + largo + int(1.0 * fps):
                continue
            if p.get("sincro") or p.get("reaccion") or p.get("final") or p.get("heroe") or p.get("intro") or \
                    p.get("dron_clave") or p.get("multicam") or p.get("cobertura") or p.get("rampa"):
                continue
            if p["dur_f"] < COBERTURA_MIN_S * fps:
                continue
            ya_cerca = False
            if p.get("tipo") == "video" and p.get("momento") == mom and hv is not None and p.get("orden"):
                try:
                    ya_cerca = abs((p["orden"] - hv).total_seconds()) <= COBERTURA_CERCA_S
                except Exception:
                    ya_cerca = False
            if p.get("tipo") == "foto" and p.get("momento") == mom:
                hubo_foto, foto_toca = True, False
                continue
            if ya_cerca and not (foto_toca and not hubo_foto):
                foto_toca = True
                continue
            # (8-dic noche, VISTO con la nota del plan del 1 min de la boda 27-nov: bajo la voz del brindis entraban 5
            # posados en el trono, 4 seguidos —lo más cercano en la hora—, con el tope de posados del reparto en 3) la
            # toma de apoyo bajo una voz nunca es un posado (sin_posados)
            if plan.es_largo() or not FOTOS_PARTE_CORTO:     # (1.9.34) en 15/30, bajo la voz solo tomas de apoyo,
                nueva = plan.cobertura(mom, hv, ref, p["dur_f"], foto=False, sin_posados=True)   # nunca fotos (3-dic: en todas)
            else:
                nueva = plan.cobertura(mom, hv, ref, p["dur_f"], foto=foto_toca, sin_posados=True) or \
                    plan.cobertura(mom, hv, ref, p["dur_f"], foto=not foto_toca, sin_posados=True)
            if nueva is None:
                continue
            nueva["voz_momento"] = mom
            piezas[k] = nueva
            if nueva["tipo"] == "foto":
                n_f += 1
                hubo_foto = True
            else:
                n_v += 1
            foto_toca = nueva["tipo"] != "foto"
        plan.dice = None
        if v.get("papel") == "ambiente":                 # el sonido es de la toma, no hay a quien enfocar la boca
            for p in piezas:
                if p.get("item") is v["item"] and p.get("habla"):
                    p.pop("habla", None)
                    p["ambiente"] = True
    return n_f, n_v


RESPIRO_TIPOS = ("VOTOS", "DECLARACION")
RESPIRO_PUNTAJE = 0.85
RESPIRO_GRANDE_S = 6.0        # s solo con música tras una frase grande (las demás: 3 s)


def ubicar_voces(voces, zonas, plan, fps):
    """A cada voz su lugar en la linea. (1.8.7) Como en una pelicula de bodas:
      - HISTORIA: donde el video cuenta ESE momento (la hora real de la voz: las tomas de alrededor son de ahi). La voz
        entra VOZ_ADELANTO_S antes de ver a quien habla (corte J), se le ve decirlo en sincronia, luego otra camara en el
        mismo instante (reacciones) y tomas de ese momento; deja de verse antes de que termine la voz (corte L).
      - APERTURA: al empezar el primer capitulo, sobre los preparativos, sin ver a quien habla (adelanto).
      - CIERRE: termina poco despues de que entra la imagen final (sobre la ultima aerea y la foto final).
    Bajo cada voz los cortes caen en las pausas entre oraciones. Pone v['pos'] (cuadros desde el inicio de la linea)
    y devuelve las que caben."""
    puestas = []
    # (1.8.7, MEDIDO en NUESTRA BODA 30 min: la toma del sacerdote se vio 5 veces en 100 s, una por frase) quien habla se
    # ve como mucho HABLA_MAX_TOMA veces por toma y por version; sus otras frases van sobre otras tomas (ya se sabe
    # quien es: la persona, «no repitas más de 2 veces una toma ni de la misma escena»)
    vistas = {}
    for nombre, z0, z1, piezas in zonas:
        vs = [v for v in voces if v["zona"] == nombre]
        if not vs:
            continue
        tope = z1 - int(2.0 * fps)
        for v in [v for v in vs if v.get("papel") == "cierre"]:
            largo = int(round((v["fin"] - v["ini"]) * fps))
            ini = _inicios(piezas, z0)
            k_fin = next((k for k, p in enumerate(piezas) if p.get("final") or p.get("heroe")), None)
            fin_v = min((ini[k_fin] if k_fin is not None else z1 - int(4.0 * fps)) + int(VOZ_CIERRE_TRAS_S * fps),
                        z1 - int(0.5 * fps))
            if fin_v - largo >= z0 + int(2.0 * fps):
                v["pos"] = fin_v - largo
                tope = min(tope, v["pos"] - int(3.0 * fps))
        libre = z0 + int(2.0 * fps)
        for v in vs:
            largo = int(round((v["fin"] - v["ini"]) * fps))
            papel = v.get("papel", "historia")
            ini = _inicios(piezas, z0)
            if papel == "cierre":
                if v.get("pos") is None:
                    continue
            elif papel == "apertura":            # sobre la aerea que abre el capitulo (no hace falta un corte)
                if z0 + int(2.0 * fps) + largo > tope:
                    continue
                v["pos"] = z0 + int(2.0 * fps)
            else:
                cand = [j for j, x in enumerate(ini) if libre <= x and x + largo <= tope
                        and not piezas[j].get("final") and not piezas[j].get("heroe")]
                if not cand:
                    continue
                try:
                    hv = _hora(v["item"], v["ini"])
                    j = min(cand, key=lambda j: abs((piezas[j]["orden"] - hv).total_seconds())
                            if piezas[j].get("orden") else 1e9)
                except Exception:
                    quiero = z0 + int((len(puestas) % 3 + 0.5) / 3.0 * (z1 - z0)) - largo // 2
                    j = min(cand, key=lambda j: abs(ini[j] - quiero))
                lead = int(round(VOZ_ADELANTO_S * fps))
                if j == 0 or ini[j] - lead < libre or piezas[j - 1].get("sincro") or \
                        piezas[j - 1]["dur_f"] < lead + int(0.6 * fps):
                    lead = 0
                v["pos"] = ini[j] - lead
                ruta_v = v["item"].get("ruta")
                if vistas.get(ruta_v, 0) < HABLA_MAX_TOMA and _sincronizar(v, piezas, z0, j, lead, largo, plan, fps):
                    vistas[ruta_v] = vistas.get(ruta_v, 0) + 1
                    _reaccion(v, piezas, z0, j, largo, plan, fps)
            _misma_toma_en_sincro(v, piezas, z0, largo, fps)
            ruta_v = v["item"].get("ruta")
            if papel == "historia" and v.get("sincro") and vistas.get(ruta_v, 0) < HABLA_MAX_TOMA and \
                    _otra_vez_quien_habla(v, piezas, z0, largo, plan, fps):
                vistas[ruta_v] = vistas.get(ruta_v, 0) + 1
            # (1.8.7) quien habla no se ve mas de VOZ_HABLA_MAX_S seguidos: a la mitad, reacciones (otra camara o foto)
            ini2 = _inicios(piezas, z0)
            for k, q in enumerate(piezas):
                if q.get("sincro") and q.get("item") is v["item"] and q["dur_f"] > VOZ_HABLA_MAX_S * fps and                         ini2[k] < v["pos"] + largo and ini2[k] + q["dur_f"] > v["pos"]:
                    _partir_habla(v, piezas, z0, k, plan, fps)
                    break
            _cortes_en_pausas(v, piezas, z0, largo, fps)
            # (2-dic, Plotline: «holds the pause after a big line») tras los votos, el «los declaro» o una frase muy
            # emotiva, unos segundos SOLO con la música antes de la siguiente voz: el momento respira
            grande = v.get("tipo") in RESPIRO_TIPOS or float(v.get("puntaje") or 0.0) >= RESPIRO_PUNTAJE
            libre = v["pos"] + largo + int((RESPIRO_GRANDE_S if grande else 3.0) * fps)
            puestas.append(v)
    return puestas


REACCION_TRAS_S = 4.0         # (1.8.7) s despues de la frase en que se busca la reaccion del publico
REACCION_MIN = 0.4            # cuanto tiene que oirse (0-1 del oido: aplausos, vitores, risas)


def _reaccion_real(tl, mp, c, it, v, x, fps):
    """(1.8.7) Si despues de la frase la gente aplaudio, grito o se rio (lo oyo el oido), ESE sonido entra justo al
    terminar la voz (en la pista del ambiente, sin aislar), mientras la musica vuelve a subir."""
    o = it.get("oido") or {}
    paso, ven = float(o.get("paso") or 0.0), float(o.get("ventana") or 0.0)
    if not paso:
        return False
    fin = v["fin"]
    mejor = max([p for g in ("aplausos", "vitores", "risas") for k, p in enumerate(o.get(g) or [])
                 if k * paso < fin + REACCION_TRAS_S and k * paso + ven > fin + 0.5] or [0.0])
    dur = min(REACCION_TRAS_S, float(it.get("dur") or 0.0) - fin - 0.2)
    if mejor < REACCION_MIN or dur < 1.5:
        return False
    pista = next((t for t in range(1, tl.GetTrackCount("audio") + 1)
                  if (tl.GetTrackName("audio", t) or "").strip().upper() == "EXTRA AUDIO 1"), None)
    if pista is None:
        return False
    vf = fps_de(c, it)
    rec = x.GetEnd() - int(0.3 * fps)
    largo = int(round((dur + 0.3) * fps))
    if any(y.GetStart() < rec + largo and rec < y.GetEnd() for y in tl.GetItemListInTrack("audio", pista) or []):
        return False
    tl.SetTrackLock("audio", pista, False)
    s0 = int(round((fin - 0.3) * vf))
    r = mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": s0, "endFrame": s0 + int(round((dur + 0.3) * vf)),
                              "mediaType": 2, "trackIndex": pista, "recordFrame": rec}]) or []
    if not r:
        return False
    try:
        r[0].SetProperty("AudioVolume", -4.0)
        r[0].SetFades({"FadeIn": int(0.25 * fps), "FadeOut": int(1.2 * fps)})
    except Exception:
        pass
    try:                                         # (mejoras 2003 y 2004) el canal vivo a los dos lados
        _modulo("canales_audio").arreglar(r[0], it)
    except Exception:
        pass
    return True


def pista_voz(tl):
    """La pista de voz de la plantilla ("VOZ NATURAL"); si no hay ninguna que empiece con VOZ, crea "VOZ"."""
    for t in range(1, tl.GetTrackCount("audio") + 1):
        if (tl.GetTrackName("audio", t) or "").strip().upper().startswith("VOZ"):
            return t
    if not tl.AddTrack("audio", "stereo"):
        return None
    t = tl.GetTrackCount("audio")
    tl.SetTrackName("audio", t, "VOZ")
    return t


def pulir_voz(x, aislar=None):
    """Voz limpia y pareja con la IA de Resolve Studio, clip por clip: aislamiento de voz (quita musica y murmullo)
    y nivelador de dialogo (sube lo bajo, baja lo fuerte). Devuelve True si se pudo aislar."""
    ok = False
    try:
        ok = bool(x.SetProperty("AudioVoiceIsolationEnabled", True)) and \
            bool(x.SetProperty("AudioVoiceIsolationAmount", aislar or VOZ_AISLAR))
    except Exception:
        pass
    try:
        if x.SetProperty("AudioDialogueLevelerEnabled", True):
            x.SetProperty("AudioDialogueLevelerMode", resolve.DIALOGUE_LEVELER_MODE_OPTIMIZE_MODERATE_LEVELS)
            x.SetProperty("AudioDialogueLevelerReduceLoudDialogue", True)
            x.SetProperty("AudioDialogueLevelerLiftSoftDialogue", True)
            x.SetProperty("AudioDialogueLevelerBackgroundReduction", True)
            x.SetProperty("AudioDialogueLevelerOutputGain", VOZ_GANANCIA)
    except Exception:
        pass
    return ok


# (21-dic, mejora 2396; la persona: «mejora los SFX y la música»; MEDIDO en su video de 15 min de la boda 19-dic con
# ebur128: la música de fondo va a -15,3 LUFS y el primer baile EN VIVO —138 s con la música del salón— a -11,5: 3,8 LU
# más fuerte, con un salto de +6 LU en un segundo al entrar y -5 al salir) un baile en vivo es música, no voz: queda a
# unos 2 LU sobre la música de fondo (como la voz aislada, mezcla.VOZ_DAVINCI) y entra en 1,2 s en vez de 0,5 (los 0,5 s
# eran para no comerse las primeras palabras de un discurso). Los discursos y votos en vivo no cambian.
VIVO_SHOW_BAJA_DB = 2.0
VIVO_SHOW_ENTRA_S = 1.2
VIVO_SHOWS = set()            # el cuadro donde empieza cada baile en vivo de la línea que se está armando


def bajar_shows(tl):
    """(mejora 2396) Tras nivelar: cada baile en vivo (VIVO_SHOWS), VIVO_SHOW_BAJA_DB más bajo. Devuelve cuántos."""
    n = 0
    if not VIVO_SHOWS or not _mejora(2396):
        return 0
    for t in range(1, int(tl.GetTrackCount("audio") or 0) + 1):
        if "VOZ" not in str(tl.GetTrackName("audio", t) or "").upper():
            continue
        for x in tl.GetItemListInTrack("audio", t) or []:
            if x.GetStart() not in VIVO_SHOWS:
                continue
            try:
                vol = float(x.GetProperty("AudioVolume") or 0.0)
                g = round(vol - VIVO_SHOW_BAJA_DB, 1)
                n += bool(x.SetProperty("AudioVolume", g) or x.SetProperty("Volume", g))
            except Exception:
                pass
    return n


def poner_voces(tl, mp, pool, voces, fps):
    """Pone cada voz ya ubicada (v['pos']) en la pista VOZ (solo el audio), con fundidos y pulida (aislamiento de voz
    y nivelador de dialogo). Devuelve [(inicio, fin, voz)] en frames de timeline (para bajar la musica debajo)."""
    voces = [v for v in voces if v.get("pos") is not None]
    if not voces:
        return []
    t = pista_voz(tl)
    if t is None:
        aviso("No se pudo crear la pista VOZ.")
        return []
    tl.SetTrackLock("audio", t, False)
    st = tl.GetStartFrame()
    tramos, aisladas = [], 0
    VIVO_SHOWS.clear()
    # (8-dic, mejora 14) todas las voces en UNA llamada a DaVinci (antes una por voz); cada clip puesto se reconoce
    # por donde empieza (en la pista VOZ no se enciman). La que DaVinci no puso se salta, como antes
    pedidos = []
    for v in voces:
        it = v["item"]
        c = pool.get(os.path.normcase(it["ruta"]))
        if c is None:
            continue
        vf = fps_de(c, it)
        s = int(round(v["ini"] * vf))
        e = s + int(round((v["fin"] - v["ini"]) * vf))
        pedidos.append((v, {"mediaPoolItem": c, "startFrame": s, "endFrame": e, "mediaType": 2,
                            "trackIndex": t, "recordFrame": st + v["pos"]}))
    puestos = {}
    if pedidos:
        for x in mp.AppendToTimeline([d for _, d in pedidos]) or []:
            try:
                puestos.setdefault(int(x.GetStart()), x)
            except Exception:
                pass
    try:                                         # (mejoras 2003 y 2004) el canal vivo a los dos lados
        canales = _modulo("canales_audio")
    except Exception:
        canales = None
    arreglos = {}
    for v, d in pedidos:
        x = puestos.get(int(d["recordFrame"]))
        if x is None:
            continue
        it = v["item"]
        c = d["mediaPoolItem"]
        if canales is not None:
            canales.arreglar(x, it, arreglos)
        largo = (tl.GetEndFrame() - st) / float(fps) >= LARGO_DESDE_SEG
        try:
            fi, fo = VOZ_FUNDIDOS_LARGO if largo else VOZ_FUNDIDOS
            ors = [o for o in v.get("oraciones") or [] if len(o) > 1]
            if ors:
                # (2-dic, «se corta lo que dice») los fundidos solo en el silencio de antes de la primera palabra y
                # de despues de la ultima (_trozos dejo ese margen); sin silencio, un fundido cortito en el limite
                libre_ini = max(0.0, min(o[0] for o in ors) - v["ini"])
                libre_fin = max(0.0, v["fin"] - max(o[1] for o in ors))
                fi = max(2, min(fi, int(libre_ini * fps)))
                fo = max(2, min(fo, int(libre_fin * fps)))
            x.SetFades({"FadeIn": fi, "FadeOut": fo})
        except Exception:
            pass
        if v.get("papel") == "vivo":
            # (1.9.34) un momento en vivo: su sonido tal cual (sin aislar ni nivelar). (2-dic) Entra en 0,5 s —con 2 s
            # el discurso empezaba con sus primeras palabras casi mudas— y sale en hasta 2 s dentro de su cola
            try:
                sale = min(2.0, max(0.3, float(v.get("cola_vivo", 2.0))))
                entra = 0.5
                if v.get("show") and _mejora(2396):  # (mejora 2396) un baile no tiene «primeras palabras»: entra suave
                    entra = min(VIVO_SHOW_ENTRA_S, max(0.5, (x.GetEnd() - x.GetStart()) / float(fps) / 4.0))
                    VIVO_SHOWS.add(x.GetStart())
                x.SetFades({"FadeIn": int(entra * fps), "FadeOut": int(sale * fps)})
            except Exception:
                pass
            tramos.append((x.GetStart(), x.GetEnd(), v))
            continue
        if v.get("papel") == "ambiente":
            # (30-nov) el sonido real de la toma (aplausos, risas): sin aislar la voz (lo quitaria) ni nivelador
            tramos.append((x.GetStart(), x.GetEnd(), v))
            continue
        aisladas += bool(pulir_voz(x, VOZ_AISLAR_LARGO if largo else VOZ_AISLAR))
        tramos.append((x.GetStart(), x.GetEnd(), v))
        try:                                     # (1.8.7) los aplausos o risas de verdad que vinieron despues
            if _reaccion_real(tl, mp, c, it, v, x, fps):
                v["reaccion_real"] = True
        except Exception:
            pass
    if arreglos:
        print(canales.texto(arreglos))
    n_voz = sum(1 for _, _, v in tramos if v.get("papel") not in ("ambiente", "vivo"))    # (30-nov) el ambiente no se aisla
    if n_voz and aisladas < n_voz:               # sin aislamiento por clip: el de la pista entera
        try:
            tl.SetVoiceIsolationState(t, {"isEnabled": True, "amount": VOZ_AISLAR})
        except Exception:
            pass
    return tramos


def _pistas_musica(tl):
    return [t for t in range(1, tl.GetTrackCount("audio") + 1)
            if "MUSICA" in (tl.GetTrackName("audio", t) or "").upper()
            and "BAJA" not in (tl.GetTrackName("audio", t) or "").upper()]


def _niveles_db(ruta, ini_s, dur_s, paso=0.25):
    """Volumen (dB RMS) de cada `paso` segundos de un tramo de un archivo de audio. [] si no se puede leer."""
    import array
    import subprocess
    if dur_s <= 0 or not ruta or not os.path.exists(ruta):
        return []
    try:
        crudo = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error", "-ss", "%.3f" % max(0.0, ini_s),
                                "-t", "%.3f" % dur_s, "-i", ruta, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                               capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA).stdout
    except Exception:
        return []
    m = array.array("h")
    m.frombytes(crudo[:len(crudo) // 2 * 2])
    n = int(8000 * paso)
    res = []
    for i in range(0, len(m) - n + 1, n):
        s = 0
        for x in m[i:i + n]:
            s += x * x
        res.append(10.0 * math.log10(s / float(n) / 1073741824.0 + 1e-12))
    return res


def _final_de_cancion(x, fps, ventana=24.0, paso=0.25):
    """Segundos ANTES del final del clip en que la cancion deja de sonar de verdad (se acaba sola, se va apagando o
    el archivo trae silencio). 0 = suena hasta el corte. Mira los ultimos `ventana` segundos."""
    mpi = x.GetMediaPoolItem()
    ruta = mpi.GetClipProperty("File Path") if mpi else ""
    dur = x.GetDuration() / float(fps)
    v = min(ventana, dur)
    niv = _niveles_db(ruta, x.GetLeftOffset() / float(fps) + dur - v, v, paso)
    if len(niv) < 8:
        return 0.0
    ref = _mediana(niv[:len(niv) // 2])                  # lo normal de la cancion, antes del final
    ultimo = -1
    for i, d in enumerate(niv):
        if d >= ref - 10.0:
            ultimo = i
    return max(0.0, (len(niv) - 1 - ultimo) * paso)


def _entrada_de_cancion(x, fps, ventana=12.0, paso=0.25):
    """Segundos desde el inicio del clip hasta que la cancion se empieza a oir (silencio o entrada muy baja)."""
    mpi = x.GetMediaPoolItem()
    ruta = mpi.GetClipProperty("File Path") if mpi else ""
    v = min(ventana, x.GetDuration() / float(fps))
    niv = _niveles_db(ruta, x.GetLeftOffset() / float(fps), v, paso)
    if len(niv) < 8:
        return 0.0
    ref = _mediana(niv[len(niv) // 3:])
    for i, d in enumerate(niv):
        if d >= ref - 18.0:
            return i * paso
    return 0.0


def _mover_cancion(tl, mp, x, pista_n, d, fps):
    """Mueve una cancion `d` cuadros (positivo = mas tarde) sin cambiarle el punto donde empieza ni el largo. Resolve
    no mueve clips por script: se quita y se vuelve a poner. Devuelve el clip nuevo, o None si no se pudo mover."""
    mpi = x.GetMediaPoolItem()
    if mpi is None or not d:
        return None
    r0, r1 = x.GetStart(), x.GetEnd()
    try:
        s0 = x.GetSourceStartFrame()
        fades = x.GetFades() or {}
        vol = x.GetProperty("AudioVolume")
    except Exception:
        return None
    k = float(mpi.GetClipProperty("FPS") or fps) / float(fps)
    fin = s0 + int(round((r1 - r0) * k))                 # en audio el cuadro final no se incluye (probado)
    if not tl.DeleteClips([x], False):
        return None
    movido = True
    nuevo = mp.AppendToTimeline([{"mediaPoolItem": mpi, "startFrame": s0, "endFrame": fin, "mediaType": 2,
                                  "trackIndex": pista_n, "recordFrame": r0 + d}]) or []
    if not nuevo:                                        # no se pudo: se deja donde estaba
        movido = False
        nuevo = mp.AppendToTimeline([{"mediaPoolItem": mpi, "startFrame": s0, "endFrame": fin, "mediaType": 2,
                                      "trackIndex": pista_n, "recordFrame": r0}]) or []
    if not nuevo:
        return None
    y = nuevo[0]
    try:
        if vol is not None:
            y.SetProperty("AudioVolume", float(vol))
        y.SetFades({"FadeIn": int(fades.get("FadeIn", 0)), "FadeOut": int(fades.get("FadeOut", 0))})
    except Exception:
        pass
    return y if movido else None


def cruces_de_musica(tl, mp, fps):
    """Cambio de cancion que no se note. Midiendo el sonido de cada cancion, de la ULTIMA hacia la primera (la entrada
    de la cancion de la fiesta es la que mas importa que caiga en su sitio):
    - La que SALE se acaba antes de que entre la siguiente (termina, se va apagando, el archivo trae silencio o es mas
      corta que su sitio en la plantilla): quedaban huecos casi en silencio de varios segundos. Si le queda cancion,
      se alarga; si no, se RETRASA entera para que termine justo donde entra la otra. El retraso se acumula hacia
      atras hasta una cancion a la que si le sobra musica (la primera), que se alarga.
    - La que sale sigue sonando hasta el corte: en la plantilla se cruzan 2 s con dos fundidos iguales y en el medio
      el volumen hace un hueco. La que sale se alarga y se apaga despacio mientras la otra ya subio.
    Devuelve cuantos cambios arreglo."""
    clips = []
    for t in _pistas_musica(tl):
        if "INTRO" in (tl.GetTrackName("audio", t) or "").upper():
            continue
        tl.SetTrackLock("audio", t, False)
        for x in tl.GetItemListInTrack("audio", t) or []:
            if x.GetDuration() and x.GetDuration() > 8 * fps:
                clips.append([x, t])
    clips.sort(key=lambda c: c[0].GetStart())
    n = 0
    for i in range(len(clips) - 2, -1, -1):
        (a, ta), b = clips[i], clips[i + 1][0]
        cruce = a.GetEnd() - b.GetStart()
        if not -(CRUCE_RETRASO_MAX + 20) * fps <= cruce <= 6 * fps:      # ni se tocan ni estan cerca
            continue
        try:
            # (17-nov, medido en el de 15 min: 2,5 s de silencio) dos pistas PROPIAS del mismo papel puestas seguidas
            # (musica_propia las encadena: una acaba en su final y la otra entra en su primer golpe) no son un «cambio
            # de cancion» que arreglar: alargar la que sale la metia en su cola de silencio y la otra entraba 4 s tarde
            ra = os.path.normcase(a.GetMediaPoolItem().GetClipProperty("File Path") or "")
            rb = os.path.normcase(b.GetMediaPoolItem().GetClipProperty("File Path") or "")
            propia = os.path.normcase(os.path.join(rutas.RECURSOS, "musica"))
            if abs(cruce) <= 2 and ra.startswith(propia) and rb.startswith(propia) and any(
                    p in os.path.basename(ra).upper() and p in os.path.basename(rb).upper()
                    for p in ("FIESTA", "ROMANTICA", "EPICA")):
                continue
        except Exception:
            pass
        try:
            cola = _final_de_cancion(a, fps)                         # s finales en que la que sale ya no suena
            # cuadros que le faltan a la que sale para sonar hasta 1,5 s despues de entrar la otra
            entra = _entrada_de_cancion(b, fps) if cola > 0.75 or cruce < 0 else 0.0     # la otra puede entrar muy bajito
            hasta = b.GetStart() + int((1.5 + min(entra, 4.0)) * fps)
            falta = hasta - (a.GetEnd() - int(round(cola * fps)))
            if falta > int(0.5 * fps):
                if cola <= 0.75:                                     # le queda cancion: se alarga
                    extra = int(min(falta + int(CRUCE_SALE_S * fps * 0.5), max(0, _der(a))))
                    if extra > 0 and a.SetRightOffset(_der(a) - extra):
                        cola = _final_de_cancion(a, fps)
                        falta = hasta - (a.GetEnd() - int(round(cola * fps)))
                if falta > int(0.5 * fps):                           # se acabo: entera mas tarde
                    nuevo = _mover_cancion(tl, mp, a, ta, int(min(falta, CRUCE_RETRASO_MAX * fps)), fps)
                    if nuevo is not None:
                        a = clips[i][0] = nuevo
                fa, fb = a.GetFades() or {}, b.GetFades() or {}
                a.SetFades({"FadeIn": int(fa.get("FadeIn", 0)),
                            "FadeOut": int(min(CRUCE_SALE_S, max(2.0, cola + 1.0)) * fps)})
                b.SetFades({"FadeIn": int(min(CRUCE_ENTRA_S, 1.5) * fps), "FadeOut": int(fb.get("FadeOut", 0))})
                n += 1
                continue
            extra = int(min(CRUCE_CANCIONES_S * fps, max(0, _der(a))))
            if cola <= 0.75 and extra > 0 and a.SetRightOffset(_der(a) - extra):
                cruce = a.GetEnd() - b.GetStart()
            if cruce < fps:                      # ni asi se cruzan: se quedan como estaban
                continue
            fa, fb = a.GetFades() or {}, b.GetFades() or {}
            sale = int(min(CRUCE_SALE_S * fps, cruce, a.GetDuration() // 3))
            entra_f = int(min(CRUCE_ENTRA_S * fps, cruce, b.GetDuration() // 3))
            a.SetFades({"FadeIn": int(fa.get("FadeIn", 0)), "FadeOut": sale})
            b.SetFades({"FadeIn": entra_f, "FadeOut": int(fb.get("FadeOut", 0))})
            n += 1
        except Exception:
            pass
    return n


def bajar_musica(tl, mp, tramos, fps, db=MUSICA_BAJO_VOZ):
    """Baja la musica debajo de cada voz, SIN escalon. Resolve no deja poner keyframes de volumen por script, asi
    que el tramo bajo va en otra pista (PISTA_MUSICA_BAJA) con la misma cancion en el mismo punto: la de arriba se
    apaga en RAMPA_VOZ cuadros mientras la baja entra, y al terminar la voz al reves. Como son la misma senal en
    fase, la suma es una rampa de volumen. Si no se puede crear la pista, corta en la misma pista como antes."""
    if not tramos:
        return 0
    margen_a, margen_b = int(0.7 * fps), int(0.6 * fps)
    zonas = []
    for a, b, _ in sorted((t[0], t[1], 0) for t in tramos):
        a, b = a - margen_a, b + margen_b
        if zonas and a - zonas[-1][1] < int(2.0 * fps):          # dos voces casi seguidas: la musica no sube entre ellas
            zonas[-1] = (zonas[-1][0], max(b, zonas[-1][1]))
        else:
            zonas.append((a, b))
    baja = None
    for t in range(1, tl.GetTrackCount("audio") + 1):
        if (tl.GetTrackName("audio", t) or "").strip().upper() == PISTA_MUSICA_BAJA.upper():
            baja = t
    if baja is None and tl.AddTrack("audio", "stereo"):
        baja = tl.GetTrackCount("audio")
        tl.SetTrackName("audio", baja, PISTA_MUSICA_BAJA)
    R = RAMPA_VOZ if baja else 2
    # (1.8.7) en los videos largos la musica vuelve a subir mas despacio tras la voz (sin golpe de volumen): la subida
    # empieza donde siempre y dura RAMPA_VOZ_SUBE cuadros
    try:
        largo_tl = (tl.GetEndFrame() - tl.GetStartFrame()) / float(fps)
    except Exception:
        largo_tl = 0.0
    R2 = RAMPA_VOZ_SUBE if baja and largo_tl > 200 else R
    if R2 != R:
        zonas = [(a, b + (R2 - R)) for a, b in zonas]
    n = 0
    for t in _pistas_musica(tl):
        tl.SetTrackLock("audio", t, False)
        for x in list(tl.GetItemListInTrack("audio", t) or []):
            r0, r1 = x.GetStart(), x.GetEnd()
            tocan = [(max(a, r0), min(b, r1)) for a, b in zonas if a < r1 and b > r0]
            tocan = [(a, b) for a, b in tocan if b - a > 2 * R]
            if not tocan:
                continue
            try:
                vol = float(x.GetProperty("AudioVolume") or 0.0)
            except Exception:
                vol = 0.0
            if all(a <= r0 and b >= r1 for a, b in tocan):          # todo el clip queda bajo la voz
                n += bool(x.SetProperty("AudioVolume", vol + db))
                continue
            mpi = x.GetMediaPoolItem()
            if mpi is None:
                continue
            try:
                s0 = x.GetSourceStartFrame()
                fades = x.GetFades() or {}
            except Exception:
                continue
            k = float(mpi.GetClipProperty("FPS") or fps) / float(fps)
            # (pista, inicio, fin, volumen, fundido de entrada, fundido de salida)
            cortes, cur = [], r0
            for a, b in sorted(tocan):
                if a > cur:                      # tramo a volumen normal: se apaga R cuadros dentro del tramo bajo
                    cortes.append((t, cur if (cur == r0 or not baja) else cur - R2, a + R if baja else a, vol,
                                   int(fades.get("FadeIn", 0)) if cur == r0 else R2, R))
                cortes.append((baja or t, a, b, vol + db, R if a > r0 else int(fades.get("FadeIn", 0)),
                               R2 if b < r1 else int(fades.get("FadeOut", 0))))
                cur = b
            if cur < r1:
                cortes.append((t, cur - R2 if baja else cur, r1, vol, R2, int(fades.get("FadeOut", 0))))
            if not tl.DeleteClips([x], False):
                continue
            for pista_n, a, b, v, fin_, fout in cortes:
                ini = s0 + int(round((a - r0) * k))
                fin = s0 + int(round((b - r0) * k))          # en audio el cuadro final no se incluye (probado)
                nuevo = mp.AppendToTimeline([{"mediaPoolItem": mpi, "startFrame": ini, "endFrame": fin, "mediaType": 2,
                                              "trackIndex": pista_n, "recordFrame": a}]) or []
                if not nuevo:
                    continue
                y = nuevo[0]
                y.SetProperty("AudioVolume", v)
                try:
                    y.SetFades({"FadeIn": fin_, "FadeOut": fout})
                except Exception:
                    pass
            n += 1
    return n


def _der(x):
    """GetRightOffset() sin vacío. (2-dic, MEDIDO en un armado de la persona: un título de Fusion devuelve None y el
    armado se caía en titulos() con «'>' not supported between NoneType and int» en los dos intentos.)"""
    try:
        v = x.GetRightOffset()
    except Exception:
        v = None
    return int(v) if v is not None else 0


def pista(tl, tipo, nombre, defecto):
    for t in range(1, tl.GetTrackCount(tipo) + 1):
        if (tl.GetTrackName(tipo, t) or "").strip().upper() == nombre:
            return t
    return defecto


# (1.9.39, la persona: «ya no uses transiciones genéricas, usa esas») el rol de cada transicion generica en el pack de
# la persona (packs.py: mWedding): fundido -> desenfoque, cambio de momento -> prisma con destello, final -> al oscuro
ROL_PACK = {"Cross Dissolve": "suave", "Dip To Color Dissolve": "capitulo"}


_PACKS = {}
_PACK_DICHO = set()            # (2-dic) títulos del pack que no van y ya se dijo por qué


def _packs():
    """packs.py UNA vez (_modulo lo vuelve a cargar en cada llamada: perderia lo leido del .drfx y el turno)."""
    if "m" not in _PACKS:
        try:
            _PACKS["m"] = _modulo("packs")
            print("Efectos: %s" % _PACKS["m"].resumen())
        except Exception:
            _PACKS["m"] = None
    return _PACKS["m"]


def poner_transicion(item, tipo, dur, posicion, alineaciones=("center", "right", "left"), rol=None):
    try:
        pk = _packs()
        if pk is not None and pk.instalado():
            # (1.9.39, «ya no uses ninguna de las transiciones viejas, usa solo estas») con el pack: SOLO la suya; si
            # DaVinci no la acepta, False (el que llama reintenta; si no, corte seco), nunca la generica
            return bool(pk.poner(item, rol or ROL_PACK.get(tipo, "suave"), dur, posicion, alineaciones))
    except Exception:
        pass
    for al in alineaciones:
        try:
            if item.AddTransition({"type": tipo, "category": "simple", "position": posicion,
                                   "alignment": al, "duration": int(dur)}):
                return True
        except Exception:
            pass
    return False


SALTO_LUZ = 0.15              # diferencia de luz media (0-1) entre dos planos seguidos que ya pide encadenado


def _luz_pieza(p, fps):
    """Luz media (0-1) del tramo de la toma que usa el plano (lo medido por el analizador cada medio segundo)."""
    col = (p.get("item") or {}).get("color") or []
    if not col or p.get("tipo") == "foto":
        return (p.get("item") or {}).get("brillo", 0.4)
    i0 = int(p.get("ini", 0.0) / PASO_CALIDAD)
    i1 = max(i0 + 1, int((p.get("ini", 0.0) + p.get("dur_f", 0) / float(fps or 24) * p.get("vel", 1.0)) / PASO_CALIDAD))
    tramo = [c[0] for c in col[i0:i1]] or [col[min(i0, len(col) - 1)][0]]
    return sum(tramo) / len(tramo)


TRANSICIONES_PUESTAS = []     # (5-dic) [(cuadro del corte desde el inicio, motivo)] de la última línea (transiciones)


def transiciones(tl, pv, zonas, ver, puestos=()):
    tr = ver["tr"]
    st = tl.GetStartFrame()
    try:
        fps = float(tl.GetSetting("timelineFrameRate") or 24)
    except Exception:
        fps = 24.0
    items = sorted([x for x in tl.GetItemListInTrack("video", pv) or [] if x.GetMediaPoolItem() is not None],
                   key=lambda x: x.GetStart())          # sin transiciones (Resolve las lista como items)
    inicios = {st + z0: n for n, z0, _, _ in zonas}
    pieza_en = {}
    for p, x in puestos:
        try:
            pieza_en[x.GetStart()] = p
        except Exception:
            pass
    n_ok = 0
    fallan = []
    del TRANSICIONES_PUESTAS[:]
    for a, b in zip(items, items[1:]):
        if a.GetDuration() is None or b.GetDuration() is None:
            continue
        corte = b.GetStart()
        motivo = None
        zona = None
        for n, z0, _, _ in zonas:
            if st + z0 <= corte:
                zona = n
        pa, pb = pieza_en.get(a.GetStart()), pieza_en.get(corte)
        if pa and pb and pa.get("rampa_id") and pa.get("rampa_id") == pb.get("rampa_id"):
            continue                    # (1.9.1) dentro de un speed ramp: es la misma toma, sin fundido
        if pa and pb and pa.get("trozo_id") and pa.get("trozo_id") == pb.get("trozo_id"):
            continue                    # (2015) entre los trozos de un plano largo partido: corte invisible, sin nada
        if pa and pb and pa.get("intro") and pb.get("intro"):
            continue                                     # (1.9.0) entre las fotos de la intro, corte seco: van al ritmo
        rol_t = None
        if corte in inicios and inicios[corte] != "APERTURA":
            # (2-dic, la persona: «que no exista ningún cuadro negro») el cambio de capítulo ya no pasa por negro (Dip To
            # Color): fundido entre las dos tomas; con el pack, su prisma de capítulo
            tipo, dur, rol_t, motivo = "Cross Dissolve", tr["zona"], "capitulo", "capitulo"
        elif tr["suave"] and zona in tr["suaves_en"]:
            tipo, dur, motivo = "Cross Dissolve", tr["suave"], "suave"
        elif pa and pb and (pa.get("relleno") or pb.get("relleno")):
            # una foto entre videos entra y sale fundida; la imagen final, mas despacio
            tipo, dur, motivo = "Cross Dissolve", (FUNDIDO_FOTO * 2 if pb.get("final") else FUNDIDO_FOTO), "foto"
        elif pa and pb and zona != "APERTURA" and (_lento_de_verdad(pa) or _lento_de_verdad(pb)):
            tipo, dur = "Cross Dissolve", tr["suave"]         # (16-nov) la camara lenta entra y sale suave
            motivo = "lento" if _lento_de_verdad(pb) else "suave"
        elif pa and pb and zona != "APERTURA" and abs(_luz_pieza(pa, fps) - _luz_pieza(pb, fps)) >= SALTO_LUZ:
            tipo, dur, motivo = "Cross Dissolve", tr["suave"], "luz"  # (16-nov) de oscuro a claro: sin fogonazo
        elif pa and pb and zona != "APERTURA" and Planificador._parecidas(pa, pb):
            tipo, dur, motivo = "Cross Dissolve", FUNDIDO_SALTO, "parecidas"  # casi iguales: fundido corto, no salto
        elif zona == "APERTURA" and tr.get("apertura"):
            tipo, dur, motivo = "Cross Dissolve", tr["apertura"], "apertura"  # (1.5.7) la apertura va al ritmo
        else:
            continue
        dur = max(2, min(dur, a.GetDuration() // 2, b.GetDuration() // 2))
        TRANSICIONES_PUESTAS.append((corte - st, motivo))   # (5-dic) para el diseño sonoro (banco_sfx.disenar)
        if poner_transicion(b, tipo, dur, "start", rol=rol_t):
            n_ok += 1
        else:
            fallan.append((b, tipo, dur, rol_t))
    # (1.8.1, MEDIDO en DaVinci) con el estabilizador ya guardado (9 s en vez de 95) la linea del 15 min salio con 0
    # transiciones de 142: recien puestos los 128 comps de Fusion, la linea no esta «asentada» y AddTransition da False.
    # Las que fallan se reintentan tras una pausa (hasta ~20 s)
    for espera in (2, 4, 6, 8):
        if not fallan:
            break
        time.sleep(espera)
        quedan = []
        for b, tipo, dur, rol_t in fallan:
            if poner_transicion(b, tipo, dur, "start", rol=rol_t):
                n_ok += 1
            else:
                quedan.append((b, tipo, dur, rol_t))
        fallan = quedan
    if fallan:
        aviso("%s: %d transiciones no se pudieron poner (DaVinci no las aceptó)." % (ver.get("sufijo", ""), len(fallan)))
    # (2-dic, «que no exista ningún cuadro negro») sin fundido a negro al final: la imagen final se queda hasta el último
    # cuadro (antes: Cross Dissolve al final o, con el pack, su Dim)
    return n_ok


FINAL_NEGRO_DESDE_S = 58.0     # (2-dic, la persona: «el final del fundido en el segundo 58… 58 a 60»)


FINAL_NEGRO_LARGO_S = 4.0     # (3-dic) el fundido a negro del último plano del video largo (la música se apaga con él)
FINAL_NEGRO_CORTO_S = 3.0     # (3-dic) y el del de 3 min (musica_propia.FINAL_FUNDIDO_CORTO_S igual)


def final_a_negro(tl, pv, fps, fin_f=None, negro_s=None):
    """(2-dic, la persona sobre el de 1 min con su canción: «elimina el final, se ve muy feo; mejor un fundido en negro y
    fundido en la música con eco para que se termine épico… del 58 a 60») Fuera la tarjeta final y los textos del cierre
    (la fecha), y el último plano se funde a NEGRO desde FINAL_NEGRO_DESDE_S hasta el final (la música hace su eco en
    musica_propia._con_eco). Devuelve los cuadros del fundido o 0."""
    st = tl.GetStartFrame()
    fin = fin_f if fin_f else tl.GetEndFrame() - st
    desde = int(FINAL_NEGRO_DESDE_S * fps) if negro_s is None else fin - int(negro_s * fps)
    if fin - desde < int(0.5 * fps):
        desde = max(0, fin - 2 * int(fps))
    textos = []
    for v in range(1, tl.GetTrackCount("video") + 1):
        for x in tl.GetItemListInTrack("video", v) or []:
            if (x.GetName() or "").upper().startswith("TEXTO") and x.GetStart() - st >= fin - 8 * fps:
                textos.append(x)
    if textos:
        tl.DeleteClips(textos, False)
    items = sorted([x for x in tl.GetItemListInTrack("video", pv) or [] if x.GetMediaPoolItem() is not None
                    and x.GetStart() - st < fin], key=lambda x: x.GetStart())
    if not items:
        return 0
    ult = items[-1]
    dur = int(ult.GetEnd() - st - desde)
    if dur < 2:
        return 0
    for al in ("left", "center"):
        try:
            if ult.AddTransition({"type": "Cross Dissolve", "category": "simple", "position": "end", "alignment": al,
                                  "duration": min(dur, max(2, ult.GetDuration() - 1))}):
                print("Final: fundido a negro del %.1f al %.1f s (sin tarjeta%s)." % (
                    desde / float(fps), (ult.GetEnd() - st) / float(fps), ", %d textos fuera" % len(textos)
                    if textos else ""))
                return dur
        except Exception:
            pass
    return 0


def disenar_titulo(it, principal, secundario, frase=False, abajo=False):
    """Titulo con diseno: letra script grande con empuje lento + subtitulo en mayusculas espaciadas,
    halo oscuro y sombra para que se lea sobre cualquier toma. frase=True: frase en script mas pequena en
    el tercio inferior (sin subtitulo), para no tapar la accion. abajo=True: el titulo entero en el tercio
    inferior (la tarjeta final va sobre un retrato: en el centro le tapaba la cara)."""
    comp = it.GetFusionCompByIndex(1)
    if comp is None:
        return False
    d = max(2, it.GetDuration())
    if frase:
        secundario = ""
    comp.Lock()
    try:
        t1 = comp.FindTool("Template")
        if t1 is None:
            return False
        if frase:
            tam = 0.088 if len(principal) <= 26 else 0.076 if len(principal) <= 34 else 0.066
            y = 0.19
        else:
            tam = 0.15 if len(principal) <= 12 else 0.11 if len(principal) <= 24 else 0.085
            y = 0.545 if secundario else 0.5
            if abajo:
                tam *= 0.86
                y -= 0.275
        sube_abajo = 0.26                  # cuanto baja el subtitulo de la tarjeta final
        if VERTICAL:                       # (18-nov) en 9:16 el mismo tamano quedaba diminuto: ~80 % del ancho
            if frase and len(principal) > FRASE_UNA_LINEA_V and "\n" not in principal:
                # «El amor es paciente, el amor es bondadoso» en una linea salia diminuta: en dos, por el espacio mas
                # cercano a la mitad
                medio = len(principal) // 2
                cortes = [i for i, ch in enumerate(principal) if ch == " "]
                if cortes:
                    i = min(cortes, key=lambda k: abs(k - medio))
                    principal = principal[:i].rstrip() + "\n" + principal[i + 1:].lstrip()
            largo = max(len(l) for l in principal.split("\n"))
            tam = max(tam, min(TAM_V_MAX, (0.70 if frase else 0.80) / (ANCHO_SCRIPT_V * max(1, largo))))
            if frase:
                y = Y_FRASE_V                  # sobre los botones de Reels / TikTok, que tapan lo de abajo
            if abajo:
                y += 0.075                     # la fecha quedaba casi en el borde de abajo
                sube_abajo = 0.185
        t1.SetInput("StyledText", principal)
        t1.SetInput("Font", FUENTE_TITULO)
        t1.SetInput("Style", "Regular")
        t1.SetInput("Center", {1: 0.5, 2: y, 3: 0.0})
        escritura = max(int(ESCRITURA_S[0] * 24), min(int(ESCRITURA_S[1] * 24), int(d * 0.25)))   # se escribe
        try:                                                  # empuje lento del nombre
            t1.AddModifier("Size", "BezierSpline")
            t1.SetInput("Size", tam, 0)
            t1.SetInput("Size", tam * 1.045, d)
        except Exception:
            t1.SetInput("Size", tam)
        try:                                                  # el nombre se escribe letra por letra
            t1.AddModifier("End", "BezierSpline")
            t1.SetInput("End", 0.0, 1)
            t1.SetInput("End", 1.0, escritura)
        except Exception:
            pass
        t2 = comp.FindTool("Subtitulo")
        if t2 is None:
            t2 = comp.AddTool("TextPlus", -32768, -32768)
            t2.SetAttrs({"TOOLS_Name": "Subtitulo"})
        t2.SetInput("StyledText", secundario.upper())
        t2.SetInput("Font", FUENTE_SUB)
        t2.SetInput("Style", ESTILO_SUB)
        t2.SetInput("Size", 0.031 * (SUB_V if VERTICAL else 1.0))
        t2.SetInput("Center", {1: 0.5, 2: 0.405 - (sube_abajo if abajo else 0.0), 3: 0.0})
        try:                                                  # el subtitulo se va abriendo
            t2.AddModifier("CharacterSpacing", "BezierSpline")
            t2.SetInput("CharacterSpacing", 1.22, 0)
            t2.SetInput("CharacterSpacing", 1.42, d)
        except Exception:
            t2.SetInput("CharacterSpacing", 1.3)
        # Halo y sombra con los elementos de sombreado del propio Text+ (ligeros). NO usar la herramienta
        # Shadow de Fusion: con suavizado alto pide buffers de decenas de GB y tumba Resolve.
        for t, (halo_suave, sombra_suave, halo_op) in ((t1, (9.0, 2.0, 0.85)), (t2, (6.0, 1.0, 0.9))):
            t.SetInput("Enabled3", 1)                       # elemento 3: "Black Shadow" -> halo centrado
            t.SetInput("ElementShape3", 0)
            t.SetInput("Red3", 0.0)
            t.SetInput("Green3", 0.0)
            t.SetInput("Blue3", 0.0)
            t.SetInput("Opacity3", halo_op)
            t.SetInput("SoftnessX3", halo_suave)
            t.SetInput("SoftnessY3", halo_suave)
            t.SetInput("Offset3", {1: 0.0, 2: 0.0, 3: 0.0})
            t.SetInput("Enabled5", 1)                       # elemento 5: sombra corta abajo a la derecha
            t.SetInput("ElementShape5", 0)
            t.SetInput("Red5", 0.0)
            t.SetInput("Green5", 0.0)
            t.SetInput("Blue5", 0.0)
            t.SetInput("Alpha5", 1.0)
            t.SetInput("Opacity5", 0.75)
            t.SetInput("SoftnessX5", sombra_suave)
            t.SetInput("SoftnessY5", sombra_suave)
            t.SetInput("Offset5", {1: 0.002, 2: -0.003, 3: 0.0})
            try:
                t.SetInput("PriorityBack5", t.GetInput("PriorityBack3"))
            except Exception:
                pass
        m = comp.FindTool("MezclaTitulo")
        if m is None:
            m = comp.AddTool("Merge", -32768, -32768)
            m.SetAttrs({"TOOLS_Name": "MezclaTitulo"})
        fondo = t1
        if VELO_TITULO > 0:                                   # velo eliptico suave: el texto se lee sobre blancos
            velo = comp.FindTool("Velo") or comp.AddTool("Background", -32768, -32768)
            velo.SetAttrs({"TOOLS_Name": "Velo"})
            velo.SetInput("UseFrameFormatSettings", 1)
            for k, v in (("TopLeftRed", 0.0), ("TopLeftGreen", 0.0), ("TopLeftBlue", 0.0),
                         ("TopLeftAlpha", VELO_TITULO)):
                velo.SetInput(k, v)
            forma = comp.FindTool("VeloForma") or comp.AddTool("EllipseMask", -32768, -32768)
            forma.SetAttrs({"TOOLS_Name": "VeloForma"})
            forma.SetInput("Width", 1.15 if frase else 0.9)
            forma.SetInput("Height", 0.17 if frase else 0.27 if secundario else 0.2)
            forma.SetInput("SoftEdge", 0.16)
            forma.SetInput("Center", {1: 0.5, 2: 0.19 if frase else (0.47 if secundario else 0.5) - (0.265 if abajo else 0.0)})
            velo.ConnectInput("EffectMask", forma)
            mv = comp.FindTool("MezclaVelo") or comp.AddTool("Merge", -32768, -32768)
            mv.SetAttrs({"TOOLS_Name": "MezclaVelo"})
            mv.ConnectInput("Background", velo)
            mv.ConnectInput("Foreground", t1)
            fondo = mv
        m.ConnectInput("Background", fondo)
        m.ConnectInput("Foreground", t2)
        try:                                                  # el subtitulo entra cuando el nombre ya casi esta
            m.AddModifier("Blend", "BezierSpline")
            m.SetInput("Blend", 0.0, int(escritura * 0.6))
            m.SetInput("Blend", 1.0, escritura + 10)
        except Exception:
            pass
        comp.FindTool("MediaOut1").ConnectInput("Input", m)
        for viejo in ("HaloTitulo", "SombraTitulo"):         # restos de versiones anteriores
            x = comp.FindTool(viejo)
            if x is not None:
                x.Delete()
    finally:
        comp.Unlock()
    return True


def _alargar_texto(it, quiero, hasta):
    """(1.8.7) Alarga un texto de la plantilla hasta `quiero` cuadros (y no mas alla de `hasta`) con lo que su titulo
    da de si (su largo de fuente: 5,2 s en las plantillas; SetRightOffset, medido)."""
    try:
        d = min(quiero, hasta, it.GetDuration() + max(0, _der(it)))
        if d > it.GetDuration():
            it.SetRightOffset(it.GetDuration() + _der(it) - d)
    except Exception:
        pass


def titulos(tl, ver, fps, fecha_txt, perfil, anio):
    st = tl.GetStartFrame()
    total_f = int(ver["seg"] * fps)
    pt = pista(tl, "video", PISTA_TEXTOS, 3)
    tl.SetTrackLock("video", pt, False)
    actos = sorted((int(f), (m.get("name") or "").upper()) for f, m in (tl.GetMarkers() or {}).items()
                   if (m.get("name") or "").upper().startswith("ACTO"))

    def fmt(s):
        return (s or "").replace("{nombre}", NOMBRE_XV).replace("{fecha}", fecha_txt).replace("{anio}", str(anio))
    nombre = NOMBRE_XV or fmt(perfil["titulo"])
    frase = fmt(FRASE) or (fmt(perfil["frase"]) if NOMBRE_XV else "")
    n_ok = 0
    for it in tl.GetItemListInTrack("video", pt) or []:
        n = (it.GetName() or "").upper()
        rel = it.GetStart() - st
        if n.startswith("TEXTO NOMBRE"):
            p1, p2 = nombre, frase
            if ver["seg"] >= LARGO_DESDE_SEG:
                _alargar_texto(it, int(TEXTO_PLANTILLA_S * fps), total_f - rel - int(0.5 * fps))
        elif n.startswith("TEXTO FINAL"):
            p1, p2 = nombre, fmt(FECHA_LUGAR) or fecha_txt
            d = min(int(6 * fps), total_f - rel - int(0.5 * fps),        # tarjeta final de hasta 6 s
                    it.GetDuration() + max(0, _der(it)))      # (lo que el titulo permita alargar)
            if d > it.GetDuration():
                it.SetRightOffset(it.GetDuration() + _der(it) - d)
        elif n.startswith("TEXTO ACTO"):
            etiqueta = ([e for f, e in actos if f <= rel + fps] or [""])[-1]
            clave = next((k for k in ORDEN_ACTOS if k in etiqueta and k in perfil["actos"]), None)
            p1, p2 = [fmt(x) for x in perfil["actos"][clave]] if clave else ("", "")
            if not p1:
                continue
            if ver["seg"] >= LARGO_DESDE_SEG:
                _alargar_texto(it, int(TEXTO_PLANTILLA_S * fps), total_f - rel - int(0.5 * fps))
        else:
            continue
        if n.startswith("TEXTO NOMBRE") and intro_pack(tl, it, p1, p2):
            n_ok += 1
            continue
        if titulo_pack(it, n, p1, p2):           # (1.9.39) el titulo del pack, con su animacion
            n_ok += 1
            continue
        if disenar_titulo(it, p1, p2, abajo=n.startswith("TEXTO FINAL")):
            n_ok += 1
            poner_transicion(it, "Cross Dissolve", 12, "start", ("right",))
            poner_transicion(it, "Cross Dissolve", 12, "end", ("left",))
    return n_ok


# texto de la plantilla -> clave de "plantilla" en el perfil (el primero que coincida; los mas largos primero)
TEXTOS_FIJOS = [("MIS XV AÑOS", "titulo_largo"), ("MIS XV", "titulo"), ("UN SUEÑO QUE EMPIEZA", "frase1"),
                ("TE ELIJO", "intro")]


def _junto(s):
    return "".join(ch for ch in str(s or "").upper() if ch.isalnum())


def textos_plantilla(tl, perfil, ya_dicho=None):
    """Cambia los textos fijos de la plantilla (titulo grande 'MIS XV', frase de la intro) por los del
    tipo de evento. Solo en la timeline del evento: la plantilla no se toca.
    ya_dicho: (12-dic, VISTO en el de 15 min con «Polaroids»: «Nuestra boda» en la intro y «NUESTRA BODA» 3 s después)
    el título que ya dijo el caption de la intro de composición: el título grande que diría lo mismo se apaga."""
    reemplazos = perfil.get("plantilla") or {}
    if not reemplazos:
        return 0
    n = 0
    dicho = _junto(ya_dicho)
    for t in range(1, tl.GetTrackCount("video") + 1):
        if (tl.GetTrackName("video", t) or "").strip().upper() in (PISTA_VIDEOS, PISTA_FOTOS, PISTA_TEXTOS):
            continue
        for it in tl.GetItemListInTrack("video", t) or []:
            try:
                comp = it.GetFusionCompByIndex(1)
            except Exception:
                comp = None
            if comp is None:
                continue
            # (1.9.3, MEDIDO: recorrer cada entrada con GetAttrs eran 20.945 llamadas y 3 s al rearmar) el texto de Text+
            # y Text3D esta siempre en «StyledText»: una llamada por herramienta (None en las demas)
            for herr in (comp.GetToolList(False) or {}).values():
                for iid in ("StyledText",):
                    try:
                        actual = herr.GetInput(iid)
                    except Exception:
                        actual = None
                    if not isinstance(actual, str):
                        continue
                    for clave_txt, clave in TEXTOS_FIJOS:
                        if clave_txt in actual.upper():
                            nuevo = reemplazos.get(clave)
                            if nuevo:
                                herr.SetInput(iid, nuevo.upper() if actual.isupper() else nuevo)
                                n += 1
                                nj = _junto(nuevo)       # («Mis XV años» en la intro = «MIS XV» de la plantilla)
                                if dicho and nj and clave in ("titulo", "titulo_largo") and (nj in dicho or dicho in nj):
                                    try:
                                        it.SetClipEnabled(False)
                                        print("  El título «%s» ya lo dice la intro: el de la plantilla, apagado."
                                              % nuevo)
                                    except Exception:
                                        pass
                            break
    return n


# ------------------------------------------------------------------ textos nuevos (capitulos, frases, gracias)
TEXTO_PNG = os.path.join(rutas.RECURSOS, "TEXTO_TRANSPARENTE.png")
TEXTO_PNG_VERTICAL = os.path.join(rutas.RECURSOS, "TEXTO_VERTICAL.png")
# (1.5.7, la persona: «los captions pasan muy rápido y no están bien distribuidos»): mas tiempo en pantalla, mas
# separacion, menos frases y repartidas en lo que queda de cada momento despues de su capitulo
DUR_CAPITULO, DUR_FRASE, DUR_GRACIAS = 6.0, 7.5, 7.5      # s en pantalla (antes 3,2 / 4 / 4,5; 1.8.6: 5 / 6 / 6,5)
SEPARACION_TEXTOS = 12.0                                  # s minimos entre dos textos (antes 2; 1.8.6: 4)
# (1.8.7, la persona: «que los captions no salgan muy rápido entre cada uno y animaciones más fluidas») menos frases en
# los largos (una cada 150 / 200 s de momento), escritura de 1,5 s, fundidos de 1 s y nunca encima de la voz original
CADA_FRASE = [(60, 30.0), (180, 55.0), (900, 150.0), (1e9, 200.0)]   # (hasta s de version, s de momento por frase)
FUNDIDO_TEXTO = (1.2, 1.5)                                # s de entrada y salida de cada texto (1.8.7: 1,0 / 1,2)
ESCRITURA_S = (1.2, 2.2)                                  # s en que el texto se escribe (1.8.7: 0,9-1,6)
# (1.8.7, la persona: «pule más los captions, pasan muy rápidos y seguidos en el de 15 y 30») MEDIDO en NUESTRA BODA: el
# titulo y los «actos» de la plantilla duraban 3 s (con la escritura y el fundido se leian menos de 1 s), un acto
# entraba 18 s despues del capitulo y «gracias» 12 s antes de la tarjeta final. En los largos: mas tiempo en pantalla,
# 30 s de aire entre dos textos y el capitulo manda sobre el acto de la plantilla que le quede pegado.
TEXTOS_LARGOS = {"capitulo": 7.5, "frase": 9.0, "gracias": 8.5, "separacion": 30.0}
# (8-dic, la persona: «no quiero que salgan capítulos, solo palabras bonitas») ni «Capítulo I» ni «Los preparativos» en
# ningún video (textos_extra y armar_ref.captions_propios): solo las frases del perfil; el aire va a ellas
CAPITULOS_EN_VIDEO = False
TEXTO_PLANTILLA_S = 6.0                                  # hasta aqui se alargan titulo y actos (lo que el titulo de)
LARGO_DESDE_SEG = 600                                     # versiones de 10 min o mas: las de 15 y 30
CALIDAD_KBPS = 25000      # (1.9.28) YA NO SE USA: VideoQuality por la API no funciona en DaVinci 21.2; la calidad la pone el preajuste (entrega/preajuste.py, 25 Mb/s)
TRAS_CORTE_S = 0.3                                        # el texto entra un poco despues del corte, no con el


def png_texto(mp, root, vertical=False):
    """Clip transparente 1920x1080 (06 EFECTOS\\GRAFICOS): base de los textos nuevos de la pista TEXTOS. En el formato
    vertical es de 1080x1920: el texto se compone ya en 9:16 (misma proporcion respecto al ancho, mas aire arriba y
    abajo) en vez de quedar en una franja al centro."""
    nombre = "TEXTO_VERTICAL" if vertical else "TEXTO_TRANSPARENTE"
    ruta = TEXTO_PNG_VERTICAL if vertical else TEXTO_PNG
    c = buscar_clip(root, nombre)
    if c is not None:
        return c
    if not os.path.exists(ruta):
        import subprocess
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "color=c=black@0.0:s=%s,format=rgba" % ("1080x1920" if vertical else "1920x1080"),
                        "-frames:v", "1", ruta], creationflags=rutas.SIN_VENTANA)
    efe = carpeta_raiz(mp, root, "EFECTOS")
    gra = next((f for f in efe.GetSubFolderList() or [] if f.GetName() == "GRAFICOS"), None) or \
        mp.AddSubFolder(efe, "GRAFICOS")
    mp.SetCurrentFolder(gra)
    r = mp.ImportMedia([ruta]) if os.path.exists(ruta) else None
    return r[0] if r else None


def poner_vertical(tl):
    """La linea duplicada pasa a 9:16 (1920x1080 -> 1080x1920) con sus propios ajustes: la plantilla y el proyecto no
    se tocan. Lo que no sea vertical llena el cuadro recortado. Devuelve (ancho, alto) o None si Resolve no lo acepto."""
    try:
        w, h = int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))
    except Exception:
        w, h = 1920, 1080
    if h > w:
        return w, h
    tl.SetSetting("useCustomSettings", "1")
    ok = True
    for clave, valor in (("timelineResolutionWidth", h), ("timelineResolutionHeight", w),
                         ("timelineOutputResolutionWidth", h), ("timelineOutputResolutionHeight", w)):
        ok = bool(tl.SetSetting(clave, str(valor))) and ok
    try:
        tl.SetSetting("timelineInputResMismatchBehavior", "scaleToCrop")
    except Exception:
        pass
    try:
        ok = int(tl.GetSetting("timelineResolutionHeight")) > int(tl.GetSetting("timelineResolutionWidth"))
    except Exception:
        pass
    return (h, w) if ok else None


# (1.9.39, la persona: «ni captions feos, usa esos»; «aprovecha todo el pack, desde los iconos hasta los títulos, y Date
# para las fechas») los textos con los titulos del pack (packs.py, mWedding): el dato de cada linea, de aqui
DATOS_PACK = {}
PALABRA_MOMENTO = {"MAQUILLAJE": "Preparativos", "IGLESIA": "Bendición", "FIESTA": "Celebración", "APERTURA": "Amor"}


def _rol_texto(nombre):
    n = (nombre or "").upper()
    if n.startswith("TEXTO FRASE"):
        return "frase"
    if n.startswith("TEXTO GRACIAS"):
        return "gracias"
    if n.startswith("TEXTO FINAL"):
        return "final"
    if n.startswith("TEXTO NOMBRE"):
        return "nombres"
    return "capitulo"          # TEXTO CAPITULO / MOMENTO / ACTO


def titulo_pack(it, nombre, p1, p2):
    """El titulo del pack en ese clip de texto (PNG transparente o titulo de la plantilla). True si quedo."""
    pk = _packs()
    if pk is None or not pk.instalado():
        return False
    rol = _rol_texto(nombre)
    try:
        t = pk.titulo(rol, it.GetDuration())      # (2-dic) uno que sirva: sus letras y su animación caben
    except TypeError:
        t = pk.titulo(rol)
    for n_, motivo in sorted((getattr(pk, "OMITIDOS", None) or {}).items()):
        if n_ not in _PACK_DICHO:                   # una vez por título: por qué no va
            _PACK_DICHO.add(n_)
            print("Título del pack «%s» no se usa: %s (va otro o el diseño propio)." % (n_, motivo))
    if not t:
        return False
    momento = next((k for k in PALABRA_MOMENTO if k in (nombre or "").upper()), "APERTURA")
    datos = dict(DATOS_PACK, principal=p1 or "", secundario=p2 or "", frase=p1 or "",
                 palabra=PALABRA_MOMENTO.get(momento, "Amor"))
    if rol in ("nombres", "final"):
        datos["principal"] = DATOS_PACK.get("nombres") or p1 or ""
        datos["secundario"] = p2 or DATOS_PACK.get("subtitulo") or ""
    if rol == "gracias":
        datos["secundario"] = "GRACIAS"
    return pk.titulo_en_item(it, t, datos) is not None


def intro_pack(tl, it_nombre, p1, p2):
    """(1.9.39, «tiene hasta intros») la intro de mWedding 2 (nombres, fecha, anio) sobre la toma de V1 que esta debajo
    del titulo del nombre de la plantilla, y ese titulo se apaga. Solo si la toma dura 2,5 s o mas. True si quedo."""
    pk = _packs()
    if pk is None or not pk.instalado():
        return False
    try:
        fps_ = float(tl.GetSetting("timelineFrameRate") or 24)
        ini = it_nombre.GetStart()
        # la toma de V1 debajo del nombre o, si es corta, la mas larga que empiece a +-3 s (la tarjeta de la intro
        # dura ~2 s y luego abre a la toma: con menos de 2,5 s no se veria la toma)
        cerca = [v for v in tl.GetItemListInTrack("video", 1) or [] if v.GetMediaPoolItem()
                 and (v.GetStart() <= ini < v.GetEnd() or abs(v.GetStart() - ini) <= 3 * fps_)]
        x = max(cerca, key=lambda v: v.GetDuration(), default=None)
        if x is None or x.GetDuration() < 2.5 * fps_:
            return False
        datos = dict(DATOS_PACK, principal=DATOS_PACK.get("nombres") or p1 or "",
                     secundario=(p2 or DATOS_PACK.get("subtitulo") or ""))
        if not pk.efecto(resolve, x, pk.efecto_de("intro"), datos):
            return False
        it_nombre.SetClipEnabled(False)
        return True
    except Exception:
        return False


def nuevo_texto(tl, mp, png, pt, ini, dur, nombre, p1, p2, frase, fps):
    st = tl.GetStartFrame()
    r = mp.AppendToTimeline([{"mediaPoolItem": png, "startFrame": 0, "endFrame": dur - 1, "trackIndex": pt,
                              "recordFrame": st + ini, "mediaType": 1}])
    it = r[0] if r else None
    if it is None:
        return False
    if it.GetDuration() != dur:              # las imagenes entran con duracion fija: se ajusta
        it.SetRightOffset(_der(it) + it.GetDuration() - dur)
    try:
        it.SetName(nombre)
    except Exception:
        pass
    if titulo_pack(it, nombre, p1, p2):        # (1.9.39) el del pack: entra y sale con su propia animacion
        return True
    comp = it.GetFusionCompByIndex(1) or it.AddFusionComp()
    if comp is None:
        return False
    if comp.FindTool("Template") is None:
        t = comp.AddTool("TextPlus", -32768, -32768)
        t.SetAttrs({"TOOLS_Name": "Template"})
    ok = disenar_titulo(it, p1, p2, frase)
    try:
        it.SetFades({"FadeIn": int(FUNDIDO_TEXTO[0] * fps), "FadeOut": int(FUNDIDO_TEXTO[1] * fps)})
    except Exception:
        pass
    return ok


# (1.9.28, 1-dic, la persona: «verifica que los captions no estén montados uno encima del otro y que estén bien espaciados
# de tiempo, ya que muy seguidos y muchos»). MEDIDO en el de 1 min de la boda 14-nov: 8 textos en 60 s y 6 en los primeros
# 21 s (el bloque de la intro de la plantilla, 0-13 s, y 2,7 s despues el nombre del programa). Separacion minima entre
# el FINAL de un texto y el inicio del siguiente; el bloque de la plantilla (titulos seguidos a menos de 1,5 s) cuenta
# como uno. Si un texto del programa queda mas pegado, se apaga (la tarjeta final nunca).
SEPARACION_TEXTOS_S = {"1min": 8.0, "3min": 10.0, "15min": 30.0, "30min": 30.0}


def espaciar_textos(tl, ver, fps):
    """Apaga los textos del PROGRAMA (pista TEXTOS: nombre, actos, capitulos, frases, gracias) que empiezan a menos de
    SEPARACION_TEXTOS_S del final del texto anterior (de la plantilla o del programa) o que lo pisan. Sin nombres
    escritos (NOMBRE_XV vacio), el «TEXTO NOMBRE» repite el titulo de la plantilla: fuera. Devuelve cuantos apago."""
    st = tl.GetStartFrame()
    minimo = int(SEPARACION_TEXTOS_S.get(ver.get("sufijo"), 10.0) * fps)
    items = []
    for t in range(1, tl.GetTrackCount("video") + 1):
        pista_n = (tl.GetTrackName("video", t) or "").strip().upper()
        if pista_n not in (PISTA_TEXTOS, "TITULOS"):
            continue
        for it in tl.GetItemListInTrack("video", t) or []:
            n = (it.GetName() or "").upper()
            if "FUNDIDO" in n or "VELO" in n or "TRANSIC" in n or "DISSOLVE" in n:
                continue
            items.append((it.GetStart() - st, it.GetEnd() - st, pista_n, n, it))
    items.sort(key=lambda x: x[0])
    apagados, fin_prev = 0, None
    for a, b, pista_n, n, it in items:
        del_programa = pista_n == PISTA_TEXTOS and n.startswith("TEXTO") and not n.startswith("TEXTO FINAL")
        apagar = False
        if del_programa and n.startswith("TEXTO NOMBRE") and not NOMBRE_XV:
            apagar = True
        elif del_programa and n.startswith("TEXTO NOMBRE"):
            apagar = False                       # con los nombres escritos, el nombre siempre queda
        elif del_programa and fin_prev is not None and a - fin_prev < minimo:
            apagar = True
        if apagar:
            try:
                if it.SetClipEnabled(False):
                    apagados += 1
                    continue
            except Exception:
                pass
        if fin_prev is None or b > fin_prev:
            fin_prev = b
    if apagados:
        print("Textos: %d apagados por quedar pegados o repetidos (minimo %.0f s entre uno y otro)." % (
            apagados, minimo / float(fps)))
    return apagados


# ------------------------------------------------------------------ (15-dic) cada texto, legible (1723, 1725, 1730, 2105)
# VISTO en la revision de editor del 15 min de PRUEBA de la boda 5-dic: «Te elijo hoy, mañana y siempre» cruzaba los
# ojos de la novia y «Para siempre» le tapaba la boca (cada titulo en su sitio fijo, sin mirar caras), dos titulos de la
# plantilla de 1,4 y 1,6 s seguidos no se alcanzaban a leer, «Dos almas, un mismo camino» y «Que la fiesta nunca
# termine» salian diminutos y «EL AMOR ES PACIENTE…» blanco sobre fondo claro se lavaba. Lo que no toca DaVinci (cuanto
# se tarda en leer, caras y luz de un cuadro, la altura que no tapa) esta en analisis/sitio_texto.py.
# Cada titulo del pack a su tamaño de fabrica, MEDIDO en ese render (1920 x 1080): centro de sus letras ANTES de su
# ContentXf (x, y desde abajo), alto de las letras, ancho por letra, ancho minimo, alto de la letra y alto del bloque
# entero (con sus adornos; partes del cuadro)
MEDIDAS_PACK = {
    "mWedding 2 Title 03": (0.5, 0.585, 0.26, 0.022, 0.2, 0.065, 0.26),        # «Para siempre» con el año encima
    "mWedding 2 Title 04": (0.5, 0.495, 0.09, 0.021, 0.2, 0.05, 0.09),         # «Te elijo hoy, mañana y siempre»
    "mWedding 2 Title 06": (0.5, 0.43, 0.33, 0.02, 0.2, 0.05, 0.33),           # «Gracias por ser parte…» y «GRACIAS»
    "mWedding 2 Title 07": (0.5, 0.49, 0.09, 0.0215, 0.2, 0.05, 0.09),         # «EL AMOR ES PACIENTE…»
    "mWedding Title 13": (0.615, 0.5, 0.06, 0.0, 0.31, 0.02, 0.55),            # «Dos almas…» chica; «Bendición» de pie
    "mWedding 2 Description 01": (0.5, 0.5, 0.05, 0.0093, 0.1, 0.022, 0.05),   # «Cada detalle pensado…» (Center 0,125)
    "mWedding 2 Description 02": (0.5, 0.5, 0.05, 0.0088, 0.1, 0.018, 0.05),   # «QUE LA FIESTA NUNCA…» (Center 0,14)
}
MEDIDA_PACK_OTRA = (0.5, 0.5, 0.12, 0.021, 0.2, 0.0, 0.12)   # un titulo sin medir: ni se mueve ni se agranda (solo halo)
LETRA_MIN = 0.036              # (1730) alto minimo de la letra en horizontal (39 px en 1080)
ESCALA_TEXTO_MAX = 2.0         # lo mas que se agranda un titulo
BLOQUE_MAX = 0.80              # agrandado, el bloque entero cabe en el area segura
MUESTRAS_TEXTO = (0.2, 0.5, 0.8)   # (1725) donde se mira lo que hay debajo (partes de lo que dura el texto)
HALO_CLARO = (0.85, 9.0)       # (2105) sobre fondo claro: halo oscuro de la propia letra (opacidad, suavizado)
SOMBRA_PACK = (0.9, 0.8, 0.012)    # (2105) la Drop Shadow del pack sobre fondo claro: fuerza, suavidad, corrimiento
#                                    (de fabrica 0,5 / 0,55 / 0,05 y apagada)


def _texto_de(comp):
    """El texto mas largo de las herramientas de una composicion ('' si no tiene): una llamada por herramienta."""
    mejor = ""
    try:
        herrs = list((comp.GetToolList(False) or {}).values())
    except Exception:
        herrs = []
    for h in herrs:
        try:
            s = h.GetInput("StyledText")
        except Exception:
            s = None
        if isinstance(s, str) and len(s.strip()) > len(mejor):
            mejor = s.strip()
    return mejor


def _textos_en_linea(tl):
    """Los textos encendidos de la linea (pistas que no son de tomas ni fotos), por inicio:
    [{it, a, b (cuadros desde el inicio), texto, comp, nombre, pista}]."""
    st = tl.GetStartFrame()
    out = []
    for t in range(1, tl.GetTrackCount("video") + 1):
        pista_n = (tl.GetTrackName("video", t) or "").strip().upper()
        if pista_n in (PISTA_VIDEOS, PISTA_FOTOS):
            continue
        for it in tl.GetItemListInTrack("video", t) or []:
            n = (it.GetName() or "").upper()
            if any(k in n for k in ("VELO", "FUNDIDO", "SOMBRA", "TRANSIC", "DISSOLVE")):
                continue
            try:
                if it.GetClipEnabled() is False or not it.GetFusionCompCount():
                    continue
                comp = it.GetFusionCompByIndex(1)
            except Exception:
                continue
            texto = _texto_de(comp) if comp is not None else ""
            if texto:
                out.append({"it": it, "a": it.GetStart() - st, "b": it.GetEnd() - st, "texto": texto, "comp": comp,
                            "nombre": n, "pista": pista_n})
    out.sort(key=lambda x: x["a"])
    return out


def leer_a_tiempo(tl, ver, fps):
    """(mejora 1723) Ningun texto en pantalla menos de lo que se tarda en leer (sitio_texto.lectura_s: 0,35 s por
    palabra + 1 s, al menos 2 s). El corto se alarga (SetEnd: un titulo de Fusion no da su largo con GetRightOffset)
    hasta 0,25 s antes del texto siguiente; si no cabe y va pegado a otro, queda el de mas palabras sobre los dos tramos
    y el otro se apaga; una frase (3 palabras o mas) que ni asi llega a 3/4 de su lectura, fuera. El nombre y la tarjeta
    final nunca se apagan. Va antes de los velos de la plantilla (siguen a los textos). Devuelve (alargados, apagados)."""
    if not _mejora(1723):
        return 0, 0
    import sitio_texto as sx
    st = tl.GetStartFrame()
    fin_linea = int(ver["seg"] * fps) - int(0.5 * fps)
    aire, pegado, tol = int(0.25 * fps), int(0.5 * fps), int(0.25 * fps)
    textos = _textos_en_linea(tl)
    cuenta = {"alargados": 0, "apagados": 0}

    def fijo(x):
        return x["nombre"].startswith(("TEXTO NOMBRE", "TEXTO FINAL"))

    def siguiente(x):
        return next((y for y in textos if y is not x and y["a"] > x["a"]), None)

    def alargar(x, quiero):
        y = siguiente(x)
        b = min(x["a"] + quiero, fin_linea, (y["a"] - aire) if y else fin_linea)
        if b <= x["b"]:
            return False
        try:
            if x["it"].SetEnd(st + b):
                x["b"] = x["it"].GetEnd() - st
                return True
        except Exception:
            pass
        return False

    def apagar(x, por):
        try:
            x["it"].SetClipEnabled(False)
        except Exception:
            pass
        textos.remove(x)
        cuenta["apagados"] += 1
        print("  Texto «%s» (%.1f s en %s): %s." % (x["texto"][:40], (x["b"] - x["a"]) / float(fps),
                                                   _tc(x["a"], fps), por))

    for x in list(textos):
        if x not in textos:
            continue
        quiero = int(round(sx.lectura_s(x["texto"]) * fps))
        if x["b"] - x["a"] >= quiero - tol:
            continue
        if alargar(x, quiero) and x["b"] - x["a"] >= quiero - tol:
            cuenta["alargados"] += 1
            continue
        y = siguiente(x)
        if y is not None and y["a"] - x["b"] <= pegado and not (fijo(x) and fijo(y)):
            # seguidos y sin sitio para los dos: queda el de mas palabras (a igual, el primero) sobre los dos tramos
            if fijo(y) or (not fijo(x) and sx.palabras(y["texto"]) > sx.palabras(x["texto"])):
                a = x["a"]
                apagar(x, "no se alcanzaba a leer junto al siguiente; queda «%s»" % y["texto"][:30])
                try:
                    if y["it"].SetStart(st + a):        # el que queda empieza donde empezaba el otro
                        y["a"] = y["it"].GetStart() - st
                except Exception:
                    pass
                textos.sort(key=lambda z: z["a"])
                continue                                # (el que queda se mira en su turno)
            apagar(y, "no se alcanzaba a leer junto al anterior; queda «%s»" % x["texto"][:30])
            if alargar(x, quiero):
                cuenta["alargados"] += 1
        if x in textos and not fijo(x) and sx.palabras(x["texto"]) >= 3 and x["b"] - x["a"] < 0.75 * quiero:
            apagar(x, "no se alcanza a leer (pide %.1f s)" % (quiero / float(fps)))
    if cuenta["alargados"] or cuenta["apagados"]:
        print("Textos a tiempo de leer: %d alargados, %d apagados." % (cuenta["alargados"], cuenta["apagados"]))
    return cuenta["alargados"], cuenta["apagados"]


def _tc(f, fps):
    s = f / float(fps)
    return "%d:%04.1f" % (s // 60, s % 60)


def _punto(v, defecto=(0.5, 0.5)):
    """(x, y) de un Center de Fusion (dict {1: x, 2: y} o lista)."""
    try:
        if isinstance(v, dict):
            return float(v.get(1, v.get(1.0, defecto[0]))), float(v.get(2, v.get(2.0, defecto[1])))
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return float(v[0]), float(v[1])
    except Exception:
        pass
    return defecto


def _halo_claro(comp, propio):
    """(2105) Fondo claro: sombra suave pegada a la letra. En los titulos del pack, su propia «Drop Shadow» (la
    ResolveFX DropShadow de cada macro, apagada de fabrica con Blend 0: es el control «Drop Shadow» del pack; NO es la
    herramienta Shadow de Fusion): encendida, mas fuerte, mas suave y casi sin corrimiento (un halo). (15-dic, VISTO en
    DaVinci: el elemento 3 de los Text+ de los macros, encendido, no se ve: su letra sale de un Follower y se arma con
    varios Text+.) Sin esa DropShadow (Title 13, diseño propio): el halo del elemento 3 de cada Text+, como
    legibilidad_plantilla. Y el velo del titulo al maximo."""
    op, suave = HALO_CLARO
    try:
        ds = comp.FindTool("DropShadow")
    except Exception:
        ds = None
    if ds is not None:
        try:
            for k, v in (("Blend", 1.0), ("shadowStrength", SOMBRA_PACK[0]), ("shadowBlur", SOMBRA_PACK[1]),
                         ("ShadowDistance", SOMBRA_PACK[2])):
                ds.SetInput(k, v)
            velo = comp.FindTool("Velo")
            if velo is not None:
                velo.SetInput("TopLeftAlpha", 1.0)
            return
        except Exception:
            pass
    try:
        herrs = list((comp.GetToolList(False, "TextPlus") or {}).values())
    except Exception:
        herrs = []
    for h in herrs:
        try:
            h.SetInput("Enabled3", 1)
            h.SetInput("ElementShape3", 0)
            for k in ("Red3", "Green3", "Blue3"):
                h.SetInput(k, 0.0)
            h.SetInput("Opacity3", 1.0 if propio else op)
            h.SetInput("SoftnessX3", suave)
            h.SetInput("SoftnessY3", suave)
            h.SetInput("Offset3", {1: 0.0, 2: 0.0, 3: 0.0})
        except Exception:
            pass
    try:
        velo = comp.FindTool("Velo")
        if velo is not None:
            velo.SetInput("TopLeftAlpha", 1.0)
    except Exception:
        pass


def textos_a_su_sitio(tl, fps):
    """(mejoras 1725, 1730 y 2105) Los titulos del pack (y los propios de disenar_titulo) segun lo que hay debajo:
    con las caras y la luz de 2-3 cuadros de lo que se ve mientras estan (sitio_texto.mirar: un cuadro con ffmpeg y
    YuNet, guardado) van a la altura que no tapa caras dentro del area segura (1725); el que sale diminuto se agranda
    hasta LETRA_MIN (1730) y, si el fondo sigue claro, lleva halo oscuro (2105). Los textos de diseño de la plantilla
    (sin ContentXf) no se mueven; en 9:16 nada (lo ajusta titulos_a_vertical). Devuelve (movidos, agrandados, halos)."""
    m25, m30, m05 = _mejora(1725), _mejora(1730), _mejora(2105)
    if VERTICAL or not (m25 or m30 or m05):
        return 0, 0, 0
    import sitio_texto as sx
    st = tl.GetStartFrame()
    try:
        ancho_l = float(tl.GetSetting("timelineResolutionWidth") or 1920)
        alto_l = float(tl.GetSetting("timelineResolutionHeight") or 1080)
    except Exception:
        ancho_l, alto_l = 1920.0, 1080.0
    planos = []                                      # tomas y fotos encendidas; la pista de arriba primero
    for t in range(tl.GetTrackCount("video"), 0, -1):
        if (tl.GetTrackName("video", t) or "").strip().upper() not in (PISTA_VIDEOS, PISTA_FOTOS):
            continue
        for x in tl.GetItemListInTrack("video", t) or []:
            try:
                if x.GetMediaPoolItem() is not None and x.GetClipEnabled() is not False:
                    planos.append([x.GetStart() - st, x.GetEnd() - st, x, None])
            except Exception:
                pass

    def muestra(f):
        """(ruta, segundo de la toma, leer, zoom, pan, tilt) de lo que se ve en el cuadro f, o None."""
        p = next((p for p in planos if p[0] <= f < p[1]), None)
        if p is None:
            return None
        x = p[2]
        if p[3] is None:                             # una vez por plano
            try:
                ruta = x.GetMediaPoolItem().GetClipProperty("File Path") or ""
                foto = os.path.splitext(ruta)[1].lower() in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic")
                vel = float((x.GetSpeed() or {}).get("Percentage", 100.0)) / 100.0 if not foto else 0.0
                izq = float(x.GetLeftOffset() or 0) if not foto else 0.0
                prox = rutas.ruta_proxy(ruta) if not foto else ""
                p[3] = (ruta, foto, vel, izq, prox if prox and os.path.isfile(prox) else None,
                        float(x.GetProperty("ZoomX") or 1.0), float(x.GetProperty("Pan") or 0.0),
                        float(x.GetProperty("Tilt") or 0.0))
            except Exception:
                p[3] = ("",)
        if not p[3][0]:
            return None
        ruta, foto, vel, izq, prox, zoom, pan, tilt = p[3]
        seg = 0.0 if foto else round((izq + (f - p[0])) * vel / float(fps), 1)   # (como el estabilizador)
        return ruta, seg, prox, zoom, pan, tilt

    trabajo = []
    for x in _textos_en_linea(tl):
        comp = x["comp"]
        try:
            xf = comp.FindTool("ContentXf")
            # el diseño propio solo en los textos del programa (la plantilla tambien trae Text+ «Template»: MultiText)
            propio = xf is None and x["pista"] == PISTA_TEXTOS and x["nombre"].startswith("TEXTO")
            t1 = comp.FindTool("Template") if propio else None
        except Exception:
            continue
        if xf is None and t1 is None:
            continue                                 # un texto con el diseño de la plantilla: se queda como esta
        ms = [muestra(x["a"] + int(k * (x["b"] - x["a"]))) for k in MUESTRAS_TEXTO]
        trabajo.append((x, xf, t1, [m for m in ms if m]))
    pedidos = {(m[0], m[1]): m[2] for _, _, _, ms in trabajo for m in ms}
    medidas = {}
    if pedidos and (m25 or m05):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as ex:
            for k, v in zip(pedidos, ex.map(lambda k: sx.mirar(k[0], k[1], pedidos[k]), list(pedidos))):
                medidas[k] = v
        sx.guardar()
    movidos = agrandados = halos = 0
    for x, xf, t1, ms in trabajo:
        comp = x["comp"]
        try:
            if xf is not None:                       # titulo del pack: el bloque segun lo medido de su macro
                med = next((v for k, v in MEDIDAS_PACK.items() if comp.FindTool(k.replace(" ", "_"))),
                           MEDIDA_PACK_OTRA)
                mover = med is not MEDIDA_PACK_OTRA
                xi, yi, alto_b, por_letra, ancho_min, letra, total_b = med
                cx, cy = _punto(xf.GetInput("Center"))
                s0 = float(xf.GetInput("Size") or 1.0)
                ancho0 = max(ancho_min, len(x["texto"]) * por_letra) * s0
                f = 1.0
                if m30 and letra:
                    f = min(ESCALA_TEXTO_MAX, max(1.0, LETRA_MIN / (letra * s0)), BLOQUE_MAX / (total_b * s0),
                            max(1.0, 0.9 / max(ancho0, 1e-3)))
                    f = max(1.0, f)
                s1 = s0 * f
                y0 = cy + (yi - 0.5) * s0
                xc = cx + (xi - 0.5) * s1
                alto, ancho, total = alto_b * s1, ancho0 * f, total_b * s1
                xc_ok = (min(max(xc, 0.05 + ancho / 2.0), 0.95 - ancho / 2.0) if ancho < 0.9 else 0.5) if mover else xc
            else:                                    # diseño propio (disenar_titulo): su Text+ «Template»
                cx, y0 = _punto(t1.GetInput("Center"))
                tam = float(t1.GetInput("Size") or 0.08)
                alto, ancho = tam * (ancho_l / alto_l) * 0.9, min(0.95, len(x["texto"]) * 0.25 * tam)
                f, s1, xc_ok, xc, mover, total = 1.0, None, cx, cx, True, None
            vistas = []
            for ruta, seg, _prox, zoom, pan, tilt in ms:
                md = medidas.get((ruta, seg))
                if not md:
                    continue
                caras_p = [sx.a_pantalla(c, md["ar"], zoom, pan, tilt, ancho_l, alto_l) for c in md["caras"]]
                vistas.append((caras_p, (lambda caja, md=md, z=zoom, p=pan, ti=tilt:
                                         sx.luz_bajo(caja, md, z, p, ti, ancho_l, alto_l))))
            y1, tapa0, tapa1, luz0, luz1 = sx.elegir_y(y0, alto, ancho, vistas, sx.ALTURAS if (m25 and mover) else (),
                                                       xc_ok, total)
            if xf is not None:
                if f > 1.001:
                    xf.SetInput("Size", s1)
                    agrandados += 1
                if abs(y1 - y0) > 0.005 or abs(xc_ok - xc) > 0.005 or f > 1.001:
                    xf.SetInput("Center", {1: cx + (xc_ok - xc), 2: y1 - (yi - 0.5) * s1, 3: 0.0})
            elif abs(y1 - y0) > 0.005:
                for nm in ("Template", "Subtitulo", "VeloForma"):
                    h = comp.FindTool(nm)
                    if h is not None:
                        hx, hy = _punto(h.GetInput("Center"))
                        h.SetInput("Center", {1: hx, 2: hy + (y1 - y0), 3: 0.0})
            if abs(y1 - y0) > 0.005:
                movidos += 1
                print("  Texto «%s» (%s): de %.2f a %.2f de alto (tapaba caras %.2f -> %.2f)." % (
                    x["texto"][:36], _tc(x["a"], fps), y0, y1, tapa0, tapa1))
            if m05 and luz1 is not None and luz1 >= sx.LUZ_CLARA:
                _halo_claro(comp, xf is None)
                halos += 1
        except Exception as ex:
            print("  Texto «%s»: no se pudo acomodar (%s)." % (x["texto"][:36], ex))
    if movidos or agrandados or halos:
        print("Textos: %d movidos para no tapar caras, %d agrandados (letra minima %.1f %% del alto), %d con halo por "
              "fondo claro." % (movidos, agrandados, LETRA_MIN * 100, halos))
    return movidos, agrandados, halos


# (1.9.41, la persona: «hay captions con incoherencias: dices "mi primer vals" y muestras un pastel») Una frase que
# NOMBRA un momento solo va sobre planos donde se ve ese momento (lo que vieron CLIP/X-CLIP y la IA local, o el momento
# en vivo de la pieza) y nunca sobre un plano que se ve claramente como OTRO momento (el pastel); las generales, con todo.
FRASE_MOMENTO = ((r"\bvals\b", {"vals", "primer baile", "primer_baile"}),
                 (r"\bbail", {"vals", "primer baile", "primer_baile", "baile"}),
                 (r"\bpastel\b", {"pastel"}), (r"\bbrindis\b", {"brindis"}), (r"\banillo", {"anillos"}),
                 (r"\bbes[oa]", {"beso"}), (r"\babraz", {"abrazo"}), (r"\bvotos\b", {"votos"}),
                 (r"lagrim|\bllor", {"llanto", "lagrimas"}), (r"\baplau", {"aplausos"}))
CLAVES_CONCRETAS = {"vals", "primer baile", "primer_baile", "baile", "pastel", "brindis", "anillos", "beso", "votos"}


def _sin_tildes(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


def claves_pieza(p, fps):
    """(1.9.41) Los momentos que se ven en ese plano: claves de CLIP/X-CLIP (ia_tomas) y de la IA local (ia.instantes)
    en el tramo usado de la toma (±1 s), y la clave del momento en vivo. En una foto, las de la foto entera."""
    it = p.get("item") or {}
    out = set()
    if p.get("clave_vivo"):
        out.add(str(p["clave_vivo"]).lower())
    if p.get("tipo") == "foto" or p.get("ini") is None:
        a, b = -1e9, 1e9
    else:
        a = float(p.get("ini") or 0.0) - 1.0
        b = float(p.get("ini") or 0.0) + p.get("dur_f", 0) / float(fps or 30) + 1.0
    for x in (it.get("ia_tomas") or {}).get("clave") or []:
        try:
            if a <= float(x[0]) <= b and float(x[2]) >= 0.65:
                out.add(str(x[1]).lower())
        except (TypeError, ValueError, IndexError):
            pass
    for x in (it.get("ia") or {}).get("instantes") or []:
        try:
            if a <= float(x[0]) <= b and x[2] is not False:
                out |= {str(e).lower() for e in x[1] or []}
        except (TypeError, ValueError, IndexError):
            pass
    try:                                         # (8-dic) lo que la IA grande dice que pasa en la toma (pulido_ia)
        import pulido_ia
        out |= pulido_ia.claves_de_la_ia(it)
    except Exception:
        pass
    return out


def frase_para(lista, usadas, vistas):
    """(1.9.41) La primera frase sin usar que va con lo que se ve (vistas = claves de los planos de debajo): las que
    nombran un momento («Mi primer vals»), solo sobre ese momento y no sobre otro (el pastel); las generales, donde
    sea. None si ninguna encaja (mejor sin frase que una que contradice la imagen)."""
    concretas = {v for v in vistas if v in CLAVES_CONCRETAS}
    for f in lista:
        if f in usadas:
            continue
        pide = set()
        for patron, claves in FRASE_MOMENTO:
            if re.search(patron, _sin_tildes(f)):
                pide |= claves
        if pide:
            if vistas & pide and not (concretas - pide):
                return f
            continue
        return f                                 # una frase general («Una noche para recordar») va con todo
    return None


def textos_extra(tl, mp, png, zonas, fps, perfil, ver, cortes, evitar=()):
    """Capitulo al empezar cada momento, frases repartidas dentro de cada momento (mas en las versiones
    largas) y 'gracias' antes de la tarjeta final (3 min o mas). Nunca encima de otro texto. evitar (1.8.7): los tramos
    de la voz original [(ini, fin)] en cuadros desde el inicio: las frases no van mientras alguien habla."""
    if png is None:
        return 0
    st = tl.GetStartFrame()
    pt = pista(tl, "video", PISTA_TEXTOS, 3)
    tl.SetTrackLock("video", pt, False)
    ocupado = []
    for t in range(1, tl.GetTrackCount("video") + 1):     # textos y titulos que ya hay (V3, V5...)
        if (tl.GetTrackName("video", t) or "").strip().upper() in (PISTA_VIDEOS, PISTA_FOTOS):
            continue
        for x in tl.GetItemListInTrack("video", t) or []:
            if t == pt or x.GetMediaPoolItem() is None:
                ocupado.append((x.GetStart() - st, x.GetEnd() - st))
    largo = ver["seg"] >= LARGO_DESDE_SEG
    dur_cap = TEXTOS_LARGOS["capitulo"] if largo else DUR_CAPITULO
    dur_frase = TEXTOS_LARGOS["frase"] if largo else DUR_FRASE
    dur_gracias = TEXTOS_LARGOS["gracias"] if largo else DUR_GRACIAS
    m = int((TEXTOS_LARGOS["separacion"] if largo else SEPARACION_TEXTOS) * fps)
    voz = [(int(a), int(b)) for a, b in evitar or ()]
    # los «actos» de la plantilla (frases cortas en sus marcadores): si quedan pegados a un capitulo, se quitan
    actos = [x for x in tl.GetItemListInTrack("video", pt) or [] if (x.GetName() or "").upper().startswith("TEXTO ACTO")]

    def quitar_actos(a, b):
        """Quita los actos de la plantilla a menos de `m` de [a, b]. True si quito alguno."""
        quitar = [(x, x.GetStart() - st, x.GetEnd() - st) for x in actos]
        quitar = [q for q in quitar if not (b + m <= q[1] or a >= q[2] + m)]
        # (los tramos se leen ANTES de borrar: un clip borrado devuelve None en GetStart)
        if not quitar or not tl.DeleteClips([q[0] for q in quitar], False):
            return False
        for x, x0, x1 in quitar:
            actos.remove(x)
            # (MEDIDO) sus fundidos encadenados tambien salen en la pista como piezas sueltas (sin clip): se iban con
            # el acto pero seguian contando como ocupado, y el capitulo no entraba
            ocupado[:] = [o for o in ocupado if not (x0 <= o[0] and o[1] <= x1)]
        return True

    def libre(a, b, sin_voz=False):
        return all(b + m <= x0 or a >= x1 + m for x0, x1 in ocupado) and \
            (not sin_voz or all(b <= x0 or a >= x1 for x0, x1 in voz))

    def al_corte(f, margen=1.5):
        cerca = [c for c in cortes if abs(c - f) <= margen * fps]
        return min(cerca, key=lambda c: abs(c - f)) if cerca else int(f)
    n = 0
    caps = (perfil.get("capitulos") or {}) if CAPITULOS_EN_VIDEO else {}     # (8-dic) solo frases
    frases = perfil.get("frases") or {}
    cada = next(s for hasta, s in CADA_FRASE if ver["seg"] <= hasta)
    marcas = {(mk.get("name") or "").strip().upper(): int(f) for f, mk in (tl.GetMarkers() or {}).items()}
    cierre = marca_cierre(marcas, ver, fps)
    titulos_puestos = set()                      # (1.9.34) el titulo de cada momento, una sola vez por version
    for nombre, z0, z1, piezas in zonas:
        if nombre not in ZONAS:
            continue
        # (1.5.7) el evento no tiene ese momento (una boda sin preparativos: la zona se llena con la llegada a la
        # iglesia): ni su capitulo («Los preparativos») ni sus frases
        if piezas and not any((p.get("item") or {}).get("momento") == nombre for p in piezas):
            continue
        z1 = min(z1, cierre)
        d = int(dur_cap * fps)
        a = z0 + int(0.4 * fps)
        if nombre in caps and a + d < z1 - fps and not libre(a, a + d) and largo:
            quitar_actos(a, a + d)
        if nombre in caps and a + d < z1 - fps and libre(a, a + d):
            p1, p2 = (caps[nombre] + [""])[:2]
            if nuevo_texto(tl, mp, png, pt, a, d, "TEXTO CAPITULO " + nombre, p1, p2, False, fps):
                ocupado.append((a, a + d))
                n += 1
        # (1.9.34, propuesta 1) cada momento en vivo abre con su titulo («El vals», «El brindis»): un show, sobre sus
        # primeros segundos; un discurso, justo antes (nunca encima de la voz)
        if largo:
            ini_p = _inicios(piezas, z0)
            for k_p, p in enumerate(piezas):
                c = p.get("clave_vivo") if (p.get("en_vivo") or p.get("bloque_clave")) else ""
                if not c or c in titulos_puestos:
                    continue
                titulo = (TITULO_VIVO_BODA.get(c) if TIPO_EVENTO == "boda" else None) or TITULO_VIVO.get(c)
                d_t = int(TITULO_VIVO_S * fps)
                encima = (p.get("show") or p.get("bloque_clave")) and not p.get("mensaje")   # un show o fotos: encima
                a_t = ini_p[k_p] + int(0.5 * fps) if encima else ini_p[k_p] - d_t - int(0.3 * fps)
                if titulo and a_t > z0 and a_t + d_t < z1 - fps and libre(a_t, a_t + d_t, sin_voz=not encima):
                    if nuevo_texto(tl, mp, png, pt, a_t, d_t, "TEXTO MOMENTO " + c.upper(), titulo, "", False, fps):
                        ocupado.append((a_t, a_t + d_t))
                        titulos_puestos.add(c)
                        n += 1
        lista = frases.get(nombre) or []
        cuantas = min(len(lista), int((z1 - z0) / float(cada * fps) + 0.5))
        d = int(dur_frase * fps)
        k = 0
        # (1.5.7) repartidas en lo que queda del momento DESPUES de su capitulo (antes podian quedar pegadas a el)
        u0 = z0 + int(dur_cap * fps) + m if nombre in caps else z0
        ini_z = _inicios(piezas or [], z0)
        usadas = set()
        for j in range(cuantas):
            centro = u0 + (j + 0.5) * (z1 - u0) / float(cuantas)
            for desv in sorted(range(-int((z1 - u0) / (2.0 * (cuantas + 1))), int((z1 - u0) / (2.0 * (cuantas + 1))) + 1,
                                     max(1, fps // 2)), key=abs):
                a = al_corte(centro + desv - d / 2) + int(TRAS_CORTE_S * fps)
                if u0 <= a and a + d <= z1 - fps and libre(a, a + d, sin_voz=True):
                    # (1.9.41) la frase, segun lo que se ve debajo: «Mi primer vals» solo sobre el vals
                    vistas = set()
                    for p, i0 in zip(piezas or [], ini_z):
                        if i0 < a + d and i0 + p.get("dur_f", 0) > a:
                            vistas |= claves_pieza(p, fps)
                    texto = frase_para(lista, usadas, vistas)
                    if texto is None:
                        continue                 # aqui no encaja ninguna: se prueba un poco mas alla
                    if nuevo_texto(tl, mp, png, pt, a, d, "TEXTO FRASE %s %d" % (nombre, k + 1), texto, "", True, fps):
                        ocupado.append((a, a + d))
                        usadas.add(texto)
                        n += 1
                        k += 1
                    break
    gracias = perfil.get("gracias")
    if gracias and ver["seg"] >= 180:
        d = int(dur_gracias * fps)
        final = [x.GetStart() - st for x in tl.GetItemListInTrack("video", pt) or []
                 if (x.GetName() or "").upper().startswith("TEXTO FINAL")]
        a = min(final + [cierre]) - m - d                # justo antes de la tarjeta final
        if libre(a, a + d):
            if nuevo_texto(tl, mp, png, pt, a, d, "TEXTO GRACIAS", gracias, "", False, fps):
                n += 1
    return n


WHOOSH_INTRO_S = 15.0         # (1.8.7) hasta aqui llega el bloque de intro de la plantilla (sus whoosh se quedan)


_PICOS = {}


def _pico_s(clip):
    """(30-nov, la persona: los SFX «fuera de tiempo») El segundo del archivo donde el whoosh suena mas fuerte (su
    «pasada»): se pone para que ESE punto caiga en el corte. Antes entraba siempre 0,8 s antes, fuera donde fuera su
    pico. None si no se puede medir."""
    try:
        ruta = clip.GetClipProperty("File Path") or ""
    except Exception:
        return None
    if ruta in _PICOS:
        return _PICOS[ruta]
    pico = None
    try:
        import subprocess
        import numpy as np
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-t", "8", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                           capture_output=True, timeout=30, creationflags=rutas.SIN_VENTANA)
        a = np.frombuffer(r.stdout, np.float32)
        if len(a) > 800:
            ven = 400                                   # 50 ms
            env = np.sqrt(np.convolve(a * a, np.ones(ven) / ven, "same"))
            pico = round(float(np.argmax(env)) / 8000.0, 2)
    except Exception:
        pico = None
    _PICOS[ruta] = pico
    return pico


_BANCO_SFX = {}


def _banco_sfx():
    """banco_sfx UNA vez por armado (guarda qué sonidos ya sonaron: cada versión del evento estrena los suyos)."""
    if "m" not in _BANCO_SFX:
        try:
            import banco_sfx
            banco_sfx.reiniciar(NOMBRE_XV or None)
            banco_sfx.banco(print)
            _BANCO_SFX["m"] = banco_sfx
        except Exception as ex:
            print("Banco de SFX: no disponible (%s)" % ex)
            _BANCO_SFX["m"] = None
    return _BANCO_SFX["m"]


def _carpeta_banco(mp, root):
    efe = carpeta_raiz(mp, root, "EFECTOS")
    return next((x for x in efe.GetSubFolderList() or [] if x.GetName() == "SFX BANCO"), None) or \
        mp.AddSubFolder(efe, "SFX BANCO")


def _diseno_sonoro(bsfx, tl, mp, root, fps, ver, ini_fotos, tramos_voz, final_negro=None, fiesta_z=None):
    """(5-dic) La capa de diseño sonoro con sonidos reales (banco_sfx.disenar): golpe grave en el nombre, subida y golpe
    al entrar a la fiesta, golpe suave al entrar cada cámara lenta y al fundirse el final, aire suave en los fundidos y
    un obturador de verdad en cada foto de la intro."""
    st = tl.GetStartFrame()
    titulo = None
    for v in range(1, tl.GetTrackCount("video") + 1):
        for it in tl.GetItemListInTrack("video", v) or []:
            if (it.GetName() or "").upper().startswith("TEXTO NOMBRE"):
                c = it.GetStart() - st
                titulo = c if titulo is None else min(titulo, c)
    marcas = sorted((int(f), (m.get("name") or "").strip().upper()) for f, m in (tl.GetMarkers() or {}).items())
    fiesta = next((f for f, n in marcas if n.startswith("ACTO") and "FIESTA" in n), None)
    if fiesta_z is not None:                     # (7-dic) 15/30: donde entra el capítulo de la fiesta (whooshes)
        fiesta = int(fiesta_z)
    fin = tl.GetEndFrame() - st
    final = fin - int(final_negro) if final_negro else None
    return bsfx.disenar(tl, mp, _carpeta_banco(mp, root), fps, float(ver.get("seg") or fin / float(fps)),
                        transiciones=list(TRANSICIONES_PUESTAS), titulo=titulo, fiesta=fiesta, final=final,
                        fotos=ini_fotos, evitar=tramos_voz, log=print)


def whooshes(tl, mp, zonas, fps, clip, sobrio=False, extra=(), banco=None, carpeta_banco=None, fiesta_z=None):
    """Un whoosh en cada cambio de capitulo. (30-nov, la persona: los SFX «se oyen poco, pocos o repetidos, fuera de
    tiempo, suenan baratos») Se turnan todos los whoosh que haya (el de siempre y los de DATOS/sfx: sfx_propios) y el
    PICO de cada uno cae justo en el corte (_pico_s). (5-dic) Con el banco de SFX reales (banco_sfx), uno distinto en
    cada capítulo, de sus ~60 whoosh. fiesta_z (7-dic): donde va la subida + golpe de la fiesta si no es el marcador."""
    clips = [c for c in [clip] + list(extra or []) if c is not None]
    clips = [c for k, c in enumerate(clips) if c not in clips[:k]]
    if banco is not None and carpeta_banco is not None and banco.hay():
        st = tl.GetStartFrame()
        pa = pista(tl, "audio", PISTA_WHOOSH, 7)
        tl.SetTrackLock("audio", pa, False)
        if sobrio:
            viejos = [x for x in tl.GetItemListInTrack("audio", pa) or [] if x.GetStart() - st >= int(WHOOSH_INTRO_S * fps)]
            if viejos:
                tl.DeleteClips(viejos, False)
        ocupado = [(x.GetStart() - st, x.GetEnd() - st) for x in tl.GetItemListInTrack("audio", pa) or []]
        # la entrada a la fiesta lleva subida + golpe (banco_sfx.disenar): ahí, sin whoosh encima
        fiesta = [int(f) - st if int(f) >= st else int(f) for f, m in (tl.GetMarkers() or {}).items()
                  if (m.get("name") or "").strip().upper().startswith("ACTO") and "FIESTA" in (m.get("name") or "").upper()]
        if fiesta_z is not None:
            fiesta = [int(fiesta_z)]
        n = 0
        for nombre, z0, _, _ in zonas:
            if nombre == "APERTURA" or any(abs(z0 - f) <= fps for f in fiesta):
                continue
            if banco.poner(tl, mp, carpeta_banco, pa, "whoosh", z0, fps, ocupado, largo_max=2.5):
                n += 1
        if n:
            return n
    if not clips:
        return 0
    clip = clips[0]
    st = tl.GetStartFrame()
    pa = pista(tl, "audio", PISTA_WHOOSH, 7)
    tl.SetTrackLock("audio", pa, False)
    if sobrio:
        # (1.8.7, MEDIDO: 10 whoosh iguales en el de 15 min) los de la plantilla caen donde ELLA tenia sus cortes, no
        # donde estan los de este video: en los largos se quitan (menos los de la intro) y queda uno por capitulo
        viejos = [x for x in tl.GetItemListInTrack("audio", pa) or [] if x.GetStart() - st >= int(WHOOSH_INTRO_S * fps)]
        if viejos:
            tl.DeleteClips(viejos, False)
    ocupado = [(x.GetStart(), x.GetEnd()) for x in tl.GetItemListInTrack("audio", pa) or []]
    n = 0
    for nombre, z0, _, _ in zonas:
        if nombre == "APERTURA":
            continue
        clip = clips[n % len(clips)]
        pico = _pico_s(clip)
        pico = 0.8 if pico is None or not (0.1 <= pico <= 4.0) else pico
        dur = int((pico + 1.6) * fps)
        f = st + z0 - int(round(pico * fps))
        if any(a < f + dur and f < b for a, b in ocupado):
            continue
        nuevo = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": dur - 1, "mediaType": 2,
                                      "trackIndex": pa, "recordFrame": f}])
        if nuevo:
            try:                                 # (1.5.7, «mejora los sfx»): entra y sale suave, no de golpe
                nuevo[0].SetFades({"FadeIn": int(0.25 * fps), "FadeOut": int(0.6 * fps)})
            except Exception:
                pass
            ocupado.append((f, f + dur))
            n += 1
    return n


_INDICE_CLIPS = {}      # id de la carpeta -> [(nombre en minusculas, clip)] en el orden de siempre (carpeta y luego hijas)


def _indice_clips(carpeta):
    out = []

    def recorrer(f):
        for c in f.GetClipList() or []:
            out.append(((c.GetName() or "").lower(), c))
        for s in f.GetSubFolderList() or []:
            recorrer(s)
    recorrer(carpeta)
    return out


def buscar_clip(carpeta, clave):
    """El primer clip (la carpeta y luego sus hijas) cuyo nombre lleva `clave`. (23-nov, MEDIDO en DaVinci: cada
    busqueda recorria el media pool entero, 21.737 GetName y 3,9 s por armado) El recorrido se guarda por carpeta
    mientras dura este armado; si no aparece ahi, se recorre otra vez (pudo importarse despues)."""
    clave = clave.lower()
    try:
        uid = carpeta.GetUniqueId()
    except Exception:
        uid = None
    fresco = uid is None or uid not in _INDICE_CLIPS
    if fresco:
        _INDICE_CLIPS[uid] = _indice_clips(carpeta)
    for vuelta in range(2):
        for n, c in _INDICE_CLIPS[uid]:
            if clave in n:
                return c
        if fresco:
            break
        _INDICE_CLIPS[uid] = _indice_clips(carpeta)
        fresco = True
    return None


def fuente(i):
    if i["tipo"] == "dron" or i.get("origen_hora") == "dji":
        return "DRON"
    return "CELULAR" if i.get("origen_hora") == "iphone" else "CAMARA"


def instalar_dctl(project):
    """Copia los DCTL de la skill a la carpeta de LUTs de Resolve si faltan."""
    import shutil
    origen = os.path.join(SKILL_DIR, "dctl")
    destino = os.path.join(DIR_LUT, "MCP")
    try:
        os.makedirs(destino, exist_ok=True)
        for f in os.listdir(origen):
            o, d = os.path.join(origen, f), os.path.join(destino, f)
            if not os.path.isfile(o) or f.startswith(".") or f.lower() == "desktop.ini":
                continue                         # .cf y desktop.ini son el icono de la carpeta, no DCTL
            if not os.path.exists(d) or open(o, "rb").read() != open(d, "rb").read():
                shutil.copy2(o, destino)                     # copia los que faltan o cambiaron
        project.RefreshLUTList()
    except Exception as ex:
        aviso("No se pudieron instalar los DCTL de color/ruido (%s)" % ex)


def preparar_grupo(grupo, ver=None):
    """Grupo de color de la version: PRE-CLIP = correccion de color universal, POST-CLIP = LOOK.
    El look es el _REC709 (a media fuerza, ver herramientas/suavizar_looks.py): las tomas ya vienen en Rec.709 y el
    look entero les sube demasiado el contraste y la saturacion."""
    try:
        pre, post = grupo.GetPreClipNodeGraph(), grupo.GetPostClipNodeGraph()
        if SIN_COLOR:               # (1.9.39) sin base ni look: los dos nodos del grupo, apagados
            pre.SetNodeLabel(1, "SIN COLOR")
            pre.SetNodeEnabled(1, False)
            post.SetNodeLabel(1, "SIN LOOK")
            post.SetNodeEnabled(1, False)
            return
        pre.SetLUT(1, DCTL_COLOR)
        pre.SetNodeLabel(1, "1 BASE (TODAS LAS TOMAS)")         # (1.8.1) numerados en el orden de la cadena
        pre.SetNodeEnabled(1, True)
        if ACTIVAR_LUT:
            look = LOOK_REC709.get((ver or {}).get("sufijo"))
            if look and os.path.exists(os.path.join(DIR_LUT, look.replace("/", os.sep))):
                if not post.SetLUT(1, look):
                    aviso("Grupo %s: no se pudo poner el look suave (%s); queda el look entero." % (grupo.GetName(), look))
                else:
                    nombre_look = re.sub(r"^XV_\w+?min_|_REC709\.cube$", "", os.path.basename(look)).replace("_", " ")
                    post.SetNodeLabel(1, "3 LOOK %s (SIN QUEMAR NI SATURAR)" % nombre_look)
            post.SetNodeEnabled(1, True)
        else:                       # (1.9.28) natural limpio: el look que traiga el grupo (plantilla, eventos viejos) apagado
            post.SetNodeLabel(1, "3 LOOK APAGADO (NATURAL LIMPIO)")
            post.SetNodeEnabled(1, False)
    except Exception as ex:
        aviso("Grupo %s: no se pudo preparar el color (%s)" % (grupo.GetName(), ex))


# Carpetas principales del media pool, numeradas para que salgan siempre en este orden.
CARPETAS_RAIZ = {"PLANTILLAS": "01 PLANTILLAS", "EVENTOS": "02 EVENTOS", "VIDEO": "03 VIDEO",
                 "FOTOS": "04 FOTOS", "MUSICA": "05 MUSICA", "EFECTOS": "06 EFECTOS"}
ALIAS_RAIZ = {"EVENTOS": ("SECUENCIAS",)}          # nombres de versiones anteriores


def carpeta_raiz(mp, root, clave, crear=True):
    """Carpeta principal por clave ('VIDEO', 'EVENTOS'...), con o sin numero delante."""
    nombres = (clave,) + ALIAS_RAIZ.get(clave, ())
    for f in root.GetSubFolderList() or []:
        if re.sub(r"^\d+\s+", "", f.GetName()) in nombres:
            return f
    return mp.AddSubFolder(root, CARPETAS_RAIZ.get(clave, clave)) if crear else None


def _clip_viejo(c, ruta, item):
    """(30-nov) True si el clip del media pool ya NO es el archivo que hoy tiene esa ruta. Pasa al renombrar el material
    en su sitio entre un armado y otro: «FOTO 243» era antes otra foto; DaVinci guarda la imagen y el tamaño de cuando la
    importo y la de ahora salia metida en ese marco (VISTO en la boda: un niño acostado en el de 30 min; 89 de 247 clips
    asi). Fotos: tamaño y fecha de la foto (EXIF) contra lo que guardo DaVinci; videos: tamaño y duracion."""
    try:
        res = (c.GetClipProperty("Resolution") or "").lower()
        if "x" not in res:
            return False
        cw, ch = [int(x) for x in res.split("x")[:2]]
        ext = os.path.splitext(ruta)[1].lower()
        if ext in (".jpg", ".jpeg", ".png", ".tif", ".tiff"):
            from PIL import Image
            with Image.open(ruta) as im:
                w, h = im.size
                fecha = (im.getexif().get_ifd(0x8769) or {}).get(36867) or im.getexif().get(306)
            if (cw, ch) != (w, h):
                return True
            dav = (c.GetClipProperty("Date Recorded") or "").strip()
            return bool(fecha and dav and str(fecha).strip()[:19] != dav[:19])
        if item.get("tipo") in ("video", "dron"):
            w, h = item.get("ancho") or item.get("w"), item.get("alto") or item.get("h")
            if w and h and {cw, ch} != {int(w), int(h)}:
                return True
            fps = float(c.GetClipProperty("FPS") or 0)
            frames = float(c.GetClipProperty("Frames") or 0)
            dur = float(item.get("dur") or 0)
            return bool(fps and frames and dur and abs(frames / fps - dur) > 1.0)
    except Exception:
        return False
    return False


def lotes_sin_secuencia(fotos, tam=100):
    """Resolve junta en UNA «secuencia de imagenes» las fotos con numeros seguidos (IMG_1001.JPG, IMG_1002.JPG...: los
    nombres que pone la camara) cuando entran en la misma llamada, y entonces ninguna sirve para la intro. Repartidas por
    la paridad de su ultimo numero nunca van dos seguidas juntas (con saltos de 2 las deja sueltas)."""
    pares = ([], [])
    for r in fotos:
        nums = re.findall(r"\d+", os.path.splitext(os.path.basename(r))[0])
        pares[int(nums[-1]) % 2 if nums else 0].append(r)
    return [lote[j:j + tam] for lote in pares for j in range(0, len(lote), tam)]


def importar_fotos(mp, dest, faltan):
    """Importa las fotos como fotos sueltas (ver lotes_sin_secuencia) y, si alguna no quedo (Resolve armo una secuencia
    de todos modos), la importa sola: de una en una nunca hace secuencia.
    OJO: aqui no se borra nada del media pool. mp.DeleteClips justo despues de importar cerro DaVinci (2026-11-13: al
    borrar cambia un instante a la pagina Medios y ahi se cayo); una secuencia vieja se queda, no estorba."""
    for lote in lotes_sin_secuencia(faltan):
        mp.SetCurrentFolder(dest)
        mp.ImportMedia(lote)
    hay = {os.path.normcase(c.GetClipProperty("File Path") or "") for c in dest.GetClipList() or []}
    for r in faltan:
        if os.path.normcase(r) not in hay:
            mp.SetCurrentFolder(dest)
            mp.ImportMedia([r])


def organizar_pool(mp, root, evento, items):
    """Media pool profesional: 04 FOTOS\\<EVENTO>\\01 MAQUILLAJE ... y 03 VIDEO\\<EVENTO>\\01 MAQUILLAJE\\CAMARA|
    CELULAR|DRON, cada clip con el color de su momento (morado / verde / rosa). Mueve lo ya importado y solo
    importa lo que falte. Devuelve {ruta: MediaPoolItem}."""
    def sub(padre, nombre, crear=True):
        if padre is root:
            return carpeta_raiz(mp, root, nombre, crear)
        for f in padre.GetSubFolderList() or []:
            if f.GetName() == nombre:
                return f
        return mp.AddSubFolder(padre, nombre) if crear else None

    existentes = {}
    # (30-nov, la persona: «hay tomas al revés») las fotos verticales guardadas de lado (EXIF Orientation): DaVinci no
    # lee ese giro; se importa una copia derecha (fotos_derechas) y el pool sigue respondiendo por la ruta original
    try:
        fd = _modulo("fotos_derechas")
        n_g = fd.preparar([i["ruta"] for i in items if i["tipo"] == "foto"], print)
        if n_g:
            print("%d fotos verticales guardadas de lado: van derechas a DaVinci." % n_g)
    except Exception as ex:
        aviso("No se pudieron enderezar las fotos de lado (%s)" % ex)
        fd = None

    def a_davinci(r):
        return fd.derecha(r) if fd is not None else r
    refrescados = [0]

    def recorrer(f):
        for c in f.GetClipList() or []:
            r = c.GetClipProperty("File Path")
            if r:
                existentes.setdefault(os.path.normcase(r), (c, f))
        for s in f.GetSubFolderList() or []:
            recorrer(s)
    for top in ("FOTOS", "VIDEO", "DRON"):               # lo ya importado en este u otro evento se MUEVE
        f = sub(root, top, False)
        if f:
            ev = sub(f, evento, False)
            if ev:
                recorrer(ev)                              # primero el evento actual (prioridad)
            for otro in f.GetSubFolderList() or []:
                if otro.GetName() != evento:
                    recorrer(otro)
    pool = {}
    for top, tipos in (("FOTOS", ("foto",)), ("VIDEO", ("video", "dron"))):
        for mom in ZONAS + ["DESCARTADOS"]:
            sel = [i for i in items if i["tipo"] in tipos and
                   ("DESCARTADOS" if i.get("descartar") else i.get("momento")) == mom]
            if not sel:
                continue
            carpeta_mom = sub(sub(sub(root, top), evento), CARPETAS_MOMENTO[mom])
            por_destino = {}
            for i in sel:
                por_destino.setdefault(fuente(i) if top == "VIDEO" else "", []).append(i)
            for nombre_dest, grupo_sel in sorted(por_destino.items()):
                dest = sub(carpeta_mom, nombre_dest) if nombre_dest else carpeta_mom
                mover = [existentes[k][0] for k in (os.path.normcase(a_davinci(i["ruta"])) for i in grupo_sel)
                         if k in existentes and existentes[k][1].GetUniqueId() != dest.GetUniqueId()]
                if mover:
                    mp.MoveClips(mover, dest)
                faltan = [a_davinci(i["ruta"]) for i in grupo_sel
                          if os.path.normcase(a_davinci(i["ruta"])) not in existentes]
                mp.SetCurrentFolder(dest)
                if top == "FOTOS":
                    importar_fotos(mp, dest, faltan)
                else:
                    for j in range(0, len(faltan), 100):
                        if not mp.ImportMedia(faltan[j:j + 100]):
                            mp.ImportMedia([{"FilePath": r} for r in faltan[j:j + 100]])
                color = COLORES.get(mom, "Brown")
                por_ruta = {os.path.normcase(a_davinci(i["ruta"])): i for i in grupo_sel}
                # (14-dic) lo recién importado es el archivo de hoy: no hace falta mirar si es «otro con el mismo
                # nombre» (abría cada foto con PIL y pedía 2-3 datos a DaVinci; en un proyecto desde cero, TODOS)
                recien = {os.path.normcase(r) for r in faltan}
                for c in dest.GetClipList() or []:
                    r = c.GetClipProperty("File Path")
                    if r:
                        i_r = por_ruta.get(os.path.normcase(r))
                        if i_r is not None and os.path.normcase(r) not in recien and _clip_viejo(c, r, i_r):
                            # (30-nov, VISTO en la boda: «tiene fotos al revés») el nombre ahora es OTRO archivo
                            # (renombrado en su sitio): DaVinci seguia con la foto de antes y su tamaño. Se vuelve a leer
                            if c.ReplaceClip(r):
                                refrescados[0] += 1
                        if fd is not None and top == "FOTOS":
                            orig = fd.original_de(r)
                            if orig == r and os.path.normcase(a_davinci(r)) != os.path.normcase(r):
                                continue                 # la foto de lado importada antes: ya va la copia derecha
                            r = orig
                        pool[os.path.normcase(r)] = c
                        # (19-nov, medido) SetClipColor tarda 65 ms aunque ya tenga ese color (GetClipColor 0,1 ms):
                        # con 450 clips eran ~30 s en cada armado
                        if c.GetClipColor() != color:
                            c.SetClipColor(color)

    def vaciar_viejas(f):                            # quita carpetas que quedaron vacias
        for s in f.GetSubFolderList() or []:
            vaciar_viejas(s)
        if not (f.GetClipList() or []) and not (f.GetSubFolderList() or []):
            mp.DeleteFolders([f])
    for top in ("FOTOS", "VIDEO", "DRON"):
        f = sub(root, top, False)
        for ev in (f.GetSubFolderList() or []) if f else []:
            vaciar_viejas(ev)
        if top == "DRON" and f and not (f.GetClipList() or []) and not (f.GetSubFolderList() or []):
            mp.DeleteFolders([f])
    if refrescados[0]:
        print("Media pool: %d clips eran de otro archivo con el mismo nombre (material renombrado): vueltos a leer."
              % refrescados[0])
    return pool


def metadatos_davinci(pool, items):
    """(18-nov, la persona: «deberían estar los metadatos») Lo que se entiende de cada toma, en el panel Metadatos de
    su clip en DaVinci: Descripción (qué pasa), Comentarios (momento · escena · belleza · si sirve), Palabras clave y
    Escena (el momento). Sirve para buscar en el media pool. Solo escribe lo que cambió. Devuelve cuántos clips."""
    try:
        mt = _modulo("metadatos")
    except Exception:
        return 0
    voces, esc = {}, None
    try:
        esc = _modulo("escenas_ia")
        voces = esc.leer_cache() or {}
    except Exception:
        pass
    n = 0
    usar = [i for i in items if pool.get(os.path.normcase(i["ruta"])) is not None and (i.get("ia") or i.get("momento"))]

    def leer_uno(i):
        try:
            return mt.leer(i["ruta"])
        except Exception:
            return {}
    # (14-dic, MEDIDO en la boda del 14-nov: leer lo escrito en el archivo 15-25 ms por clip, 885 clips ~13 s de uno en
    # uno con DaVinci esperando) los archivos se leen a la vez, antes de hablar con DaVinci
    with ThreadPoolExecutor(8) as ex_l:
        escritos = list(ex_l.map(leer_uno, usar))
    for i, escrito in zip(usar, escritos):
        c = pool.get(os.path.normcase(i["ruta"]))
        try:
            campos = mt.campos_de(i, voces.get(esc._clave(i["ruta"])) if esc else None)
            # lo que el analisis dejo en el archivo (con la receta): lo mismo aqui
            if escrito.get("comentario"):
                campos["comentario"] = escrito["comentario"]
            nuevo = {"Description": campos["titulo"], "Comments": campos["comentario"],
                     "Keywords": campos["etiquetas"].replace("; ", ","), "Scene": campos["descripcion"]}
            if (c.GetMetadata("Comments") or "") == nuevo["Comments"]:
                continue
            if c.SetMetadata(nuevo):
                n += 1
        except Exception:
            pass
    return n


def sanear_pool(mp, pool, items):
    """(17-nov, vertical del XV 8-nov: huecos en NEGRO) Clips del media pool que DaVinci cree de otro largo que el
    archivo que hay hoy en esa ruta (aqui: «VIDEO VERTICAL 035» decia 206 cuadros y el archivo tiene 897; venian de un
    armado anterior del mismo evento, con otros nombres, reenlazados). El plan se hace con el largo real y DaVinci
    recorta con el suyo: el plano sale mas corto y queda un hueco.
    NO se borran del media pool: los usan otras lineas del proyecto y al quitarlos (primer intento, 17-nov) DaVinci se
    quedo 45 minutos colgado invalidando la cache de todas. Aqui solo se le dice al plan cuanto mide de verdad cada
    clip PARA DAVINCI: la toma se usa hasta el menor de los dos largos (queda en i["dur"] solo durante este armado).
    Devuelve cuantas tomas ajusto."""
    n = 0
    for i in items:
        c = pool.get(os.path.normcase(i["ruta"]))
        if c is None or i["tipo"] == "foto" or not i.get("dur"):
            continue
        if rutas.clip_al_dia(c, i["ruta"]):          # (1.9.10) era el video de OTRO evento con este nombre: releído
            n += 1
            continue
        try:
            cuadros, fps_c = float(c.GetClipProperty("Frames") or 0), float(c.GetClipProperty("FPS") or 0)
        except Exception:
            continue
        if cuadros > 0 and fps_c > 0 and abs(cuadros / fps_c - i["dur"]) > max(0.6, 0.03 * i["dur"]):
            # (1.8.2, MEDIDO en el XV 8-nov: 42 clips asi por el renumerado viejo) DaVinci RELEE el archivo de esa ruta
            # (ReplaceClip, 0,02 s): toma su largo y su codigo de tiempo de verdad y su proxy ya no se rechaza.
            # Si no puede, como antes: el plan usa el largo menor
            try:
                if c.ReplaceClip(i["ruta"]):
                    cuadros, fps_c = float(c.GetClipProperty("Frames") or 0), float(c.GetClipProperty("FPS") or 0)
                    if cuadros > 0 and fps_c > 0 and abs(cuadros / fps_c - i["dur"]) <= max(0.6, 0.03 * i["dur"]):
                        n += 1
                        continue
            except Exception:
                pass
            corto = min(float(i["dur"]), cuadros / fps_c)
            if corto < i["dur"]:
                i["dur_real"] = i["dur"]
                i["dur"] = round(corto, 2)
                for clave in ("calidad", "audio"):       # las series por medio segundo, hasta ahi
                    if isinstance(i.get(clave), list):
                        i[clave] = i[clave][:max(1, int(corto / PASO_CALIDAD))]
            n += 1
    return n


# ------------------------------------------------------------------ todo junto
# (2-dic, la persona: «se queda pensando y no hace nada… que sea más realista de lo que está haciendo exactamente»)
# Cada paso de cada versión se anota con lo que tardó (si pasa de FASE_MIN_S) y, mientras dura, el hilo «fases» avisa
# cada FASE_AVISO_S en qué está: el registro y la ventana dicen QUÉ espera, no solo «DaVinci tarda en responder».
FASE_MIN_S, FASE_AVISO_S = 4.0, 30.0
_FASE = {"nombre": "", "t0": 0.0, "version": "", "avisado": 0.0, "fin": False, "tiempos": []}


def fase(texto, version=None):
    ahora = time.time()
    if _FASE["nombre"]:
        dur = ahora - _FASE["t0"]
        _FASE["tiempos"].append((_FASE["version"], _FASE["nombre"], round(dur, 1)))
        if dur >= FASE_MIN_S:
            print("   %s: %s en %s." % (_FASE["version"], _FASE["nombre"], _min_seg(dur)))
    if version is not None:
        _FASE["version"] = rutas.nombre_video(version) if version else ""
    _FASE.update(nombre=texto, t0=ahora, avisado=ahora)


def _vigilar_fases():
    while not _FASE["fin"]:
        time.sleep(2.0)
        n = _FASE["nombre"]
        if n and not _FASE["fin"] and time.time() - _FASE["avisado"] >= FASE_AVISO_S:
            _FASE["avisado"] = time.time()
            print("   %s: sigue %s (%s)…" % (_FASE["version"], n, _min_seg(time.time() - _FASE["t0"])))


def decir_veredictos(plan, items):
    """(3-dic, la persona: «cómo decide qué toma es buena o mala, todo en tiempo real») Lo que el armado decide de cada
    toma y de cada foto, para la pantalla de trabajo: «toma NOMBRE | sirve: … | {"m": mapa, "d": segundos}»."""
    # (5-dic) con el mapa de la toma (qué pedazo queda fuera y por qué: mapa_toma) y, también, las tomas que el
    # análisis ya había dejado fuera enteras y las FOTOS que no entran («foto NOMBRE | fuera: ojos cerrados | {...}»)
    # (16-dic, mejora 1800 de las 1000) y una línea para quien grabó: por qué se perdieron tomas y segundos
    fuera_t, perdidos = collections.Counter(), collections.Counter()
    for v in list(plan.vids) + list(plan.vids_accidentales):
        try:
            que, texto = plan.veredicto(v, accidental=v in plan.vids_accidentales)
            print("  toma %s | %s: %s | %s" % (v.get("nombre") or os.path.basename(v["ruta"]), que, texto, json.dumps(
                {"m": plan.mapa_toma(v), "d": round(float(v.get("dur") or 0.0), 1)}, separators=(",", ":"))))
            if que == "fuera":
                fuera_t[texto] += 1
            elif "fuera:" in texto:
                for s, mot in re.findall(r"(\d+(?:,\d+)?) s ([^,()]+)", texto.split("fuera:", 1)[1]):
                    perdidos[mot.strip()] += float(s.replace(",", "."))
        except Exception:
            pass
    if _mejora(1800) and (fuera_t or perdidos) and not globals().get("_DICHO_PROXIMO"):
        globals()["_DICHO_PROXIMO"] = True       # (VISTO en DaVinci: salía una vez por cada vez que se planea, 4)
        print("  para el próximo evento | %d toma%s fuera%s | segundos perdidos: %s" % (
            sum(fuera_t.values()), "" if sum(fuera_t.values()) == 1 else "s",
            " (%s)" % ", ".join("%s %d" % kv for kv in fuera_t.most_common(4)) if fuera_t else "",
            ", ".join("%s %d s" % (k, round(s)) for k, s in perdidos.most_common(5)) or "ninguno"))
    try:
        for v in items:
            if v.get("tipo") != "foto" and v.get("descartar"):
                # «ia: gente sin cabeza en el 100%» -> «gente sin cabeza» (el motivo, como se lee en la pantalla)
                print("  toma %s | fuera: %s" % (v.get("nombre") or os.path.basename(v["ruta"]), re.sub(
                    r" en el \d+ ?%", "", str(v.get("por_descarte") or "la quitaste tú").replace("ia: ", ""))[:60]))
        fuera = [f for f in plan.fotos_todas if f["ruta"] in plan.fotos_fuera]
        # una por una, primero las que tienen un motivo que se ve (las repetidas son muchas y todas iguales)
        fuera.sort(key=lambda f: plan.fotos_fuera[f["ruta"]].startswith(("repetida", "copia")))
        cuenta = collections.Counter()
        for n, f in enumerate(fuera):
            que, texto, extra = plan.veredicto_foto(f)
            cuenta[texto] += 1
            if n < FOTOS_FUERA_LINEAS:
                print("  foto %s | %s: %s | %s" % (f.get("nombre") or os.path.basename(f["ruta"]), que, texto,
                                                 json.dumps(extra, separators=(",", ":"), ensure_ascii=False)))
        if plan.fotos_todas:
            print("  fotos | %d sirven · %d fuera | %s" % (len(plan.fotos_todas) - len(fuera), len(fuera), json.dumps(
                dict(cuenta.most_common()), separators=(",", ":"), ensure_ascii=False)))
    except Exception:
        pass


def main():
    pm = resolve.GetProjectManager()
    project = pm.GetCurrentProject()
    if project is None:
        aviso("No hay proyecto abierto en Resolve.")
        return
    if not DRY_RUN:
        # (2-dic, VISTO en un armado de la persona: 30 min de línea con DaVinci «sin responder» 20 min y la tarjeta al 78 %)
        # en la página Color, con las gráficas abiertas, cada cambio del armado vuelve a calcular el cuadro con el ruido y
        # la nitidez de IA (UltraNR, UltraSharpen) y redibuja las gráficas: el armado va en Edición, como siempre
        try:
            if resolve.GetCurrentPage() not in ("edit", "media"):
                print("DaVinci estaba en la página «%s»: paso a Edición para armar más rápido." % resolve.GetCurrentPage())
                resolve.OpenPage("edit")
        except Exception:
            pass
    analisis = globals().get("ANALISIS") or _modulo("analizar_material").analizar(BASE, log=print)
    items = decisiones(analisis.get("items") or [])
    analisis = dict(analisis, items=items)
    if not any(i["tipo"] == "foto" for i in items) or not any(i["tipo"] != "foto" for i in items):
        aviso("Faltan fotos o videos en las carpetas.")
        return
    perfil = cargar_perfil(TIPO_EVENTO)
    evento = EVENTO or "%s %s" % (perfil["prefijo"], analisis["fecha"])
    reporte["evento"] = evento
    reporte["tipo"] = TIPO_EVENTO
    reporte["formato"] = FORMATO
    util_v = 0.0
    if VERTICAL:                                     # lo vertical y (1.9.1) lo horizontal recortado a lo importante
        def _util(i):
            return max(0.0, i.get("dur", 0) - sum(b - a for a, b in i.get("oscuros") or []))
        vids = [i for i in items if i["tipo"] != "foto" and not i.get("descartar")]
        vert = [i for i in vids if not i.get("horizontal", True)]
        horiz = [i for i in vids if i.get("horizontal", True) and (HORIZONTAL_EN_VERTICAL or i["tipo"] == "dron")]
        util_v = sum(_util(i) for i in vert) + sum(_util(i) for i in horiz)
        if not vert and not horiz:
            aviso("El formato vertical no tiene videos que usar en el material.")
            return
        print("Formato vertical (9:16): %d videos verticales (%s) y %d horizontales recortados a lo importante (%s)."
              % (len(vert), _min_seg(sum(_util(i) for i in vert)), len(horiz), _min_seg(sum(_util(i) for i in horiz))))
    f = datetime.date.fromisoformat(analisis["fecha"])
    fecha_txt = "%02d · %02d · %d" % (f.day, f.month, f.year)
    for i, z in enumerate(ZONAS, 1):                 # carpetas del media pool con los nombres del perfil
        CARPETAS_MOMENTO[z] = "%02d %s" % (i, perfil["momentos"].get(z, z).upper())

    tls = {}
    for i in range(1, project.GetTimelineCount() + 1):
        t = project.GetTimelineByIndex(i)
        tls[t.GetName()] = t
    pendientes = []
    for ver in VERSIONES:
        if SOLO and ver["sufijo"] not in SOLO:
            continue
        if ver["sufijo"] == PELICULA and (not SOLO or VERTICAL or not _mejora(2001)):
            continue                             # (mejora 2001) la película solo si se pide, y en horizontal
        if ver["sufijo"] == LARGO_45 and (not SOLO or VERTICAL or not _mejora(2390)):
            continue                             # (mejora 2390) el de 45 min, igual: solo si se pide
        if VERTICAL and util_v < ver["seg"] * VERTICAL_MATERIAL_MIN:
            aviso("%s no se arma: hay %s de video que sirve en 9:16 y hacen falta al menos %s." % (
                etiqueta(ver), _min_seg(util_v), _min_seg(ver["seg"] * VERTICAL_MATERIAL_MIN)))
            continue
        if ver["plantilla"] not in tls:
            aviso("No existe la plantilla '%s' en el proyecto." % ver["plantilla"])
        else:
            pendientes.append((ver, tls[ver["plantilla"]]))
    if not pendientes:
        return
    try:
        fps = int(round(float(pendientes[0][1].GetSetting("timelineFrameRate"))))
    except Exception:
        fps = 24
    intro_f = sum(INTRO_CORTES)
    ritmo = _modulo("ritmo") if CORTAR_AL_RITMO and not globals().get("SIN_RESOLVE") else None   # el plan previo: sin musica

    # ---------- plan (con lo que Resolve entendio de cada escena: votos, brindis, el beso...) ----------
    ia = _modulo("escenas_ia")
    ia.aplicar(items)                            # lo ya escuchado en otros armados (cache)
    protas, huella_personas = ia.aplicar_personas(items, None, TIPO_EVENTO)   # y las personas ya reconocidas

    def planificar(solo=None, antes=None):
        """Planea cada versión pendiente. (mejora 2005) Con `solo` (los sufijos que acortar_largos cambió) y `antes`
        ((planes, reporte["versiones"]) de la vuelta anterior), las demás versiones se quedan como estaban: cada
        vuelta de acortar ya no vuelve a planear las que no cambiaron (al armar todas juntas, la película daba hasta 8
        vueltas de las 5 versiones)."""
        previos = {}
        if solo and antes and _mejora(2005):
            previos = {pl[0]["sufijo"]: (pl, rv) for pl, rv in zip(antes[0], antes[1])
                       if pl[0]["sufijo"] not in solo}
        reporte["versiones"] = []
        globals()["PLANIFICADAS"] = globals().get("PLANIFICADAS", 0) + 1   # (9-dic, mejora 103) cuántas veces se planeó
        plan = Planificador(items, fps)
        planes = []
        # (3-dic) el veredicto de cada toma, para la pantalla de trabajo («toma NOMBRE | sirve: ...» / «| fuera: ...»)
        decir_veredictos(plan, items)
        largo_planos = factor_planos()
        try:                                     # (2-dic, Plotline «Your style») tus videos terminados: tu ritmo
            est = _modulo("estilo")
            est.aprender(print, tope_s=est.MEDIR_AL_ARMAR_S)
        except Exception as ex:
            est = None
            aviso("tu estilo: no se pudo leer (%s)" % ex)
        for k, (ver, tpl) in enumerate(pendientes):
            if ver["sufijo"] in previos:         # (mejora 2005) no cambió: el plan de antes, tal cual
                planes.append(previos[ver["sufijo"]][0])
                reporte["versiones"].append(previos[ver["sufijo"]][1])
                continue
            if est is not None:
                try:
                    ver, dicho = est.ajustar(ver, VERTICAL)
                    if dicho:
                        print("%s: %s" % (ver["sufijo"], dicho))
                except Exception as ex:
                    aviso("%s: tu estilo no se aplicó (%s)" % (ver["sufijo"], ex))
            if abs(largo_planos - 1.0) > 0.01:          # (18-nov) el slider «Cuántas tomas» de «Qué entra al video»
                ver = dict(ver, corte=tuple(x * largo_planos for x in ver["corte"]),
                           apertura=tuple(x * largo_planos for x in ver["apertura"]))
            rng = random.Random(2000 + k)
            total_f = int(ver["seg"] * fps)
            golpes = []
            plan.poner_estorbo_duro(ver["seg"] <= ESTORBO_DURO_HASTA_S)
            plan.poner_sin_cabina(ver["seg"] <= SIN_CABINA_HASTA_S)
            # (1.9.28, MEDIDO en la boda 14-nov: armando 1, 15 y 30 min juntos, el de 30 repetia 119 planos; solo, 25) las
            # fotos ya usadas no pasan de una version a otra: cada version elige de TODO el material
            plan.fotos_usadas = set()
            # (2-dic, la persona: «la intro de 2.06 segundos para un rapid zoom de las fotos») el de 1 min con SU canción:
            # las 8 fotos duran INTRO_1MIN_S (el mismo zoom que acelera, estirado); los demás, como siempre
            plan.intro_cortes = None
            if ver["seg"] <= 90:
                try:
                    if _modulo("musica_propia").cancion_1min():
                        plan.intro_cortes = escalar_cortes(INTRO_CORTES, int(round(INTRO_1MIN_S * fps)))
                except Exception:
                    plan.intro_cortes = None
            intro_f_v = sum(plan.intro_cortes or INTRO_CORTES)
            intro = plan.intro(k)
            plan.usados = {}                     # cada version elige de TODO el material: la larga no se queda con las sobras
            plan.usos, plan.escenas, plan.repetidos = {}, [], 0      # (1.8.7) tope de 2 por toma y por escena
            plan.repetidas = [] if ver["sufijo"] == PELICULA else None  # (mejora 2001) los planos que repiten
            plan.huellas_version = []            # (1.9.28) lo que ya se vio en esta version (variar_por_imagen)
            plan.sujeto_max = SUJETO_MAX.get(ver["sufijo"], SUJETO_MAX_DEFECTO)
            plan.sufijo = ver["sufijo"]          # (1.9.34) 15/30: momentos en vivo y pocas fotos (Planificador.es_largo)
            zonas, info_z, al_golpe = [], {}, 0
            capacidad = {m: plan.capacidad_f(m, ver["corte"]) for m in ZONAS}
            bruto = {m: plan.material_f(m) for m in ZONAS}          # (1.9.1) todo el material bueno de cada momento
            aco = ACORTAR.get(ver["sufijo"]) if plan.es_largo() else None
            if aco:                              # (3-dic) sin video para todo: más corto (acortar_largos)
                ver = dict(ver, seg=aco["seg"], seg_plantilla=ver["seg"])
                total_f = int(ver["seg"] * fps)
                for n_t, l_t in (aco.get("tope") or {}).items():    # (7-dic) lo que SU video aguantó: no crece más
                    if n_t in capacidad:
                        capacidad[n_t] = min(capacidad[n_t], l_t)
                        bruto[n_t] = min(bruto.get(n_t, l_t), l_t)
            es_peli = ver["sufijo"] == PELICULA
            if es_peli:                          # (mejora 2001) la película: la línea de 15 o 30 min que la contiene
                ver, tpl_p = pelicula_base(ver, tls)
                tpl = tpl_p or tpl
                total_f = int(ver["seg"] * fps)
            es_45 = ver["sufijo"] == LARGO_45
            if es_45 and not ver.get("seg_plantilla"):   # (mejora 2390) más largo que su línea del molde
                ver = dict(ver, seg_plantilla=LARGO_45_BASE_S)
            if plan.es_largo():                  # (3-dic) el final: la fiesta (baile) o tierno, con su musica
                try:
                    modo_f, fiesta_f = (pelicula_final if es_peli else fiesta_larga_de)(plan, total_f, fps)
                    if modo_f:
                        ver = dict(ver, fiesta_f=fiesta_f, fiesta_modo=modo_f)
                except Exception as ex:
                    aviso("%s: no se pudo medir el baile (%s)" % (ver["sufijo"], ex))
            if ritmo and not es_peli:            # (la película: sus golpes, con la canción de cada capítulo, abajo)
                try:
                    # (17-nov) con musica propia el ritmo es el de ESA musica, no el de la cancion de la plantilla
                    fin_v = total_f if ver.get("seg_plantilla") else None
                    golpes = ritmo.golpes(tpl, fps, BASE, log=print, tramos=_modulo("musica_propia").tramos_ritmo(
                        tpl, fps, TIPO_EVENTO, ritmo.tramos_musica(tpl, fps), fin_v, seccion_musica(ver)))
                except Exception as ex:
                    aviso("%s: no se pudo leer el ritmo (%s)" % (ver["sufijo"], ex))
                if golpes:                       # (15-dic, mejora 335) los compases, para marcarlos en la línea
                    ver = dict(ver, compases_f=list(ritmo.ULTIMO.get("compases") or []))
                    _ritmo_a_pantalla(ver, ritmo)
            zonas_t = zonas_de((pelicula_marcas(tls, total_f, fps) if es_peli else
                                marcas_a_escala(tpl, total_f, LARGO_45_BASE_S * fps) if es_45 else None)
                               or tpl.GetMarkers() or {},
                               total_f, intro_f_v, fps)
            if aco and aco.get("zonas"):         # (7-dic) acortado: cada capítulo con lo que su video aguantó (no se
                zonas_t = zonas_seguidas(aco["zonas"], intro_f_v, total_f)  # come el final, la fiesta)
            # (6-dic) en 1 y 3 min el resumen gasta los usos de las tomas: lo que se lleva no cuenta para el capitulo
            cap_rep = capacidad if plan.es_largo() else descontar_resumen(capacidad, zonas_t, ver["apertura"],
                                                                          ver["corte"], fps)
            zonas_v = repartir_zonas(zonas_t, cap_rep, fps, bruto, TECHO_LARGO if plan.es_largo() else 1.5,
                                     corto=not plan.es_largo())
            if plan.es_largo():
                zonas_v = acortar_resumen(zonas_v, fps, capacidad=cap_rep)
                avisar_material(plan, zonas_v, fps, ver["sufijo"])
                if ver.get("fiesta_f"):          # (3-dic) la FIESTA empieza a más tardar donde empieza el final
                    k_f = next((k for k, z in enumerate(zonas_v) if z[0] == "FIESTA"), None)
                    if k_f and zonas_v[k_f][1] > ver["fiesta_f"] and zonas_v[k_f - 1][1] < ver["fiesta_f"] - 60 * fps:
                        n_a, a0, _ = zonas_v[k_f - 1]
                        zonas_v[k_f - 1] = (n_a, a0, ver["fiesta_f"])
                        zonas_v[k_f] = ("FIESTA", ver["fiesta_f"], zonas_v[k_f][2])
            if es_peli:                          # (mejora 2001) una canción por capítulo: la música sigue a la historia
                try:
                    ver = dict(ver, musica_capitulos=musica_capitulos(zonas_v, ver, tls, fps))
                    if ritmo:
                        golpes = ritmo.golpes(tpl, fps, BASE, log=print, tramos=_modulo("musica_propia").tramos_capitulos(
                            ver["musica_capitulos"], fps, TIPO_EVENTO))
                        if golpes:
                            ver = dict(ver, compases_f=list(ritmo.ULTIMO.get("compases") or []))
                            _ritmo_a_pantalla(ver, ritmo)
                except Exception as ex:
                    aviso("%s: no se pudo poner una canción por capítulo (%s)" % (ver["sufijo"], ex))
            elif ver["seg"] > 90 and ritmo and ritmo.ULTIMO.get("compases"):
                try:                             # (8-dic, mejora 38) los capitulos movidos, en una frase musical
                    zonas_v, n_fr = zonas_al_compas(zonas_v, zonas_t, ritmo.ULTIMO["compases"], fps,
                                                           (ver.get("fiesta_f"),))
                    if n_fr:
                        print("%s: %d capítulos empiezan ahora en una frase de la música." % (ver["sufijo"], n_fr))
                except Exception as ex:
                    aviso("%s: no se pudieron llevar los capítulos a la música (%s)" % (ver["sufijo"], ex))
            loca_f = final_f = None
            if ver["seg"] <= 90:                         # (2-dic) el de 1 min con la canción de la persona
                zonas_v, loca_f, final_f = zonas_1min(zonas_v, total_f, fps)
            # (mejora 2373) en los largos lo importante (coreografías, lo que se dice) solo entra entero y en vivo
            plan.reservar = _mejora(2373) and ver["seg"] > 180
            for nombre, z0, z1 in zonas_v:
                fundidos_0 = getattr(plan, "fundidos", 0)
                repetidos_0 = getattr(plan, "repetidos", 0) or 0
                if nombre == "APERTURA":
                    # el resumen inicial muestra los mejores momentos: en las versiones largas NO los reserva,
                    # porque luego se cuentan completos en su zona (en 1 y 3 min si, para no repetir planos)
                    reservados = {k: list(v) for k, v in plan.usados.items()}
                    usos_antes = (dict(plan.usos), list(plan.escenas))
                    fotos_antes = set(plan.fotos_usadas)
                    if ver["seg"] > 180:                 # (1.8.7) en el adelanto de los largos, cada toma una vez
                        plan.tope_toma = 1
                        # (mejora 2373) el adelanto puede asomar la coreografía o un discurso (luego va entero): el
                        # de 15/30 no gasta nada; el de la película, eso tampoco (abajo)
                        plan.reservar = False
                    # (18-nov, la persona: «mejora el armado para crear historias») el resumen tambien cuenta el dia
                    # EN ORDEN: una parte de preparativos, otra de ceremonia y otra de fiesta (segun lo que haya de
                    # cada una), no «lo mejor de todo» junto (abria con el pastel y luego volvia al maquillaje)
                    con = [m for m in ZONAS if capacidad.get(m, 0) > 0]
                    if es_peli:                  # (mejora 2001) el adelanto de la película gasta usos: solo de los
                        sobra_c = [m for m in con if capacidad.get(m, 0) >= PELICULA_RESUMEN_DESDE_S * fps]
                        con = sobra_c if len(sobra_c) >= 2 else con     # capítulos con video de sobra
                    if len(con) >= 2:
                        peso = RESUMEN_PESO
                        total_p = sum(peso[m] for m in con)
                        piezas, reusos, queda = [], 0, z1 - z0
                        for n_m, m in enumerate(con):
                            parte = queda if n_m == len(con) - 1 else int(round((z1 - z0) * peso[m] / total_p))
                            if parte < int(ver["apertura"][0] * fps):
                                continue
                            p_m, r_m = plan.zona([m], parte, ver["apertura"], rng, n_m == 0, fundir=True)
                            piezas += p_m
                            reusos += r_m
                            queda -= sum(p["dur_f"] for p in p_m)
                    else:
                        piezas, reusos = plan.zona(ZONAS, z1 - z0, ver["apertura"], rng, True, fundir=True)
                    if ver["seg"] > 180 and not es_peli:   # (mejora 2001) en la película el adelanto SÍ gasta sus
                        plan.usados = reservados             # usos: cada toma, 2 veces en todo el video
                        # (1.8.7) el resumen es un ADELANTO de lo que luego se cuenta completo: sus planos no gastan
                        # los 2 usos de cada toma (con ellos el de 30 min se quedaba sin video para los capitulos)
                        plan.usos, plan.escenas = usos_antes
                        # (30-nov, boda 14-nov ZONA 11, de 30 min: el resumen se llevaba 55 fotos y la FIESTA, con 71
                        # buenas, puso 9 y repitio 31 planos de video) las fotos del adelanto tampoco se gastan
                        plan.fotos_usadas = fotos_antes
                    else:                                # (mejora 344) los capitulos prefieren otras tomas
                        plan.en_apertura = {p["item"]["ruta"] for p in piezas
                                            if p.get("tipo") != "foto" and (p.get("item") or {}).get("ruta")}
                    plan.tope_toma = None
                    plan.reservar = _mejora(2373) and ver["seg"] > 180
                    if plan.reservar and es_peli:        # (mejora 2373) lo que asoma de lo que va entero, sin gastar
                        for p_ap in piezas:
                            it_ap = p_ap.get("item") or {}
                            if p_ap.get("tipo") != "video" or not it_ap.get("ruta"):
                                continue
                            a_ap = float(p_ap.get("ini") or 0.0)
                            b_ap = a_ap + p_ap["dur_f"] / float(fps)
                            if any(a_ap < y and b_ap > x for x, y in plan.reservado(it_ap)):
                                plan.usados[it_ap["ruta"]] = [
                                    (u, w) for u, w in plan.usados.get(it_ap["ruta"], [])
                                    if not (abs(u - a_ap) < 0.05 and abs(w - b_ap) < 0.05)]
                    lo = ver["apertura"][0]
                else:
                    antes_u = {k: list(v) for k, v in plan.usados.items()}
                    antes_c = (dict(plan.usos), list(plan.escenas), plan.repetidos)
                    # (1.8.7) en los videos largos TODOS los capitulos abren desde el aire (si hay dron de ese momento)
                    abre_dron = nombre != "MAQUILLAJE" or ver["seg"] > 180
                    # (6-dic, VISTO en el de 1 min con la cancion de la boda civil CC, ya con su ceremonia bien puesta: la
                    # fiesta, casi sin video bueno, llenaba sus 40 s fijos por la cancion alternando dos drones y
                    # repitiendo 25 planos) en 1 y 3 min el capitulo que no tiene planos distintos ni para la cuarta
                    # parte de su zona toma tambien las tomas del momento de antes, con su tope de usos, antes que repetir
                    mom_z = [nombre]
                    k_z = ZONAS.index(nombre) if nombre in ZONAS else 0
                    if not plan.es_largo() and k_z > 0 and cap_rep.get(nombre, 0) < (z1 - z0) // 4:
                        mom_z.append(ZONAS[k_z - 1])
                    corte_z = pelicula_corte(ver, nombre)    # (mejora 2001) la fiesta de la película, más rápida
                    piezas, reusos = plan.zona(mom_z, z1 - z0, corte_z, rng, abre_dron,
                                               ver["sufijo"] in RELLENO_FOTOS, fundir=True)
                    if reusos and plan.estorbo_duro and not ESTRICTO:
                        # (17-nov) en 1 y 3 min el «estorbo» (alguien delante, pegado al lente) queda fuera, pero la
                        # vista lo marca de mas (328 de 1368 cuadros; de 12 mirados, la mitad eran tomas buenas): si
                        # sin esas tomas hay que REPETIR, entran (con su peso bajo) antes que repetir
                        con_u = plan.usados
                        con_c = (plan.usos, plan.escenas, plan.repetidos)
                        plan.usados = antes_u
                        plan.usos, plan.escenas, plan.repetidos = dict(antes_c[0]), list(antes_c[1]), antes_c[2]
                        plan.poner_estorbo_duro(False)
                        p2, r2 = plan.zona(mom_z, z1 - z0, corte_z, rng, abre_dron,
                                           ver["sufijo"] in RELLENO_FOTOS, fundir=True)
                        plan.poner_estorbo_duro(True)
                        if r2 < reusos:
                            piezas, reusos = p2, r2
                        else:
                            plan.usados = con_u
                            plan.usos, plan.escenas, plan.repetidos = con_c
                    lo = corte_z[0]
                try:                             # (30-nov) que no se vea lo mismo tres veces seguidas (CLIP)
                    # (1.9.28, VISTO en el de 30 min de la boda 14-nov: el resumen del principio con el vestido colgado y
                    # las sillas vacias una y otra vez) tambien en el resumen de los largos: lo que use se devuelve al
                    # terminarlo (usados, usos y fotos_usadas vuelven a como estaban), asi que no falta luego
                    resumen_largo = nombre == "APERTURA" and ver["seg"] > 180 and not es_peli
                    if resumen_largo:            # lo que cambie aqui no se gasta: se devuelve como en el resumen
                        guardado = ({k: list(v) for k, v in plan.usados.items()}, dict(plan.usos), list(plan.escenas),
                                    set(plan.fotos_usadas))
                        # (6-dic, VISTO en el de 15 min de la boda 14-nov: el mismo trozo de la 016 dos veces en 8 s;
                        # «2 planos repiten video ya usado») lo del resumen ya se devolvio: mientras se varia, lo que
                        # va en el resumen cuenta como usado para no ponerlo otra vez (luego se devuelve todo)
                        for q in piezas:
                            r_q = (q.get("item") or {}).get("ruta")
                            if not r_q:
                                continue
                            if q.get("tipo") == "foto":
                                plan.fotos_usadas.add(r_q)
                                continue
                            a_q = float(q.get("ini") or 0.0)
                            plan.usados.setdefault(r_q, []).append((a_q, a_q + q["dur_f"] / float(fps)))
                            plan.usos[r_q] = plan.usos.get(r_q, 0) + 1
                        plan.tope_toma = 1               # y en el adelanto cada toma una vez (1.8.7), tambien aqui
                    try:
                        # en el resumen del principio (va rapido) ninguna foto mas larga que 1,5 veces su corte mas largo
                        n_var = plan.variar_por_imagen(piezas,
                                                       ver["apertura"][1] * 1.5 if nombre == "APERTURA" else None)
                    finally:
                        if resumen_largo:
                            plan.usados, plan.usos, plan.escenas, plan.fotos_usadas = guardado
                            plan.tope_toma = None
                    if n_var:
                        print("%s %s: %d planos cambiados por otros del momento que se ven distintos."
                              % (ver["sufijo"], nombre, n_var))
                except Exception as ex:
                    aviso("%s %s: no se pudo variar por imagen (%s)" % (ver["sufijo"], nombre, ex))
                if ver["seg"] > 180:             # (8-dic) 15/30: otra vez el orden del día y cada toma en UN plano
                    try:
                        n_mov, n_jun = plan.orden_del_dia(piezas, [nombre] if nombre in ZONAS else None,
                                                          fundir=nombre != "APERTURA")
                        if n_mov or n_jun:
                            print("%s %s: en el orden del día (%d planos cambiaron de sitio)%s." % (
                                ver["sufijo"], nombre, n_mov,
                                "; %d cortes a la misma toma quitados: van en un plano seguido" % n_jun if n_jun else ""))
                    except Exception as ex:
                        aviso("%s %s: no se pudo ordenar el capítulo (%s)" % (ver["sufijo"], nombre, ex))
                if nombre == "FIESTA" and loca_f:        # (2-dic) el de 1 min con su canción: vals y luego la fiesta loca
                    piezas = vals_y_fiesta_loca(piezas, z0, loca_f, fps, plan, final_f, z1)
                if nombre == "FIESTA" and ver.get("fiesta_f"):     # (3-dic) 15/30: el final de baile o tierno
                    try:
                        ver.pop("cierre_f", None)
                        piezas = fiesta_final(piezas, z0, ver["fiesta_f"], fps, plan, ver["fiesta_modo"], info=ver)
                    except Exception as ex:
                        aviso("%s: no se pudo armar el final de la fiesta (%s)" % (ver["sufijo"], ex))
                try:                                 # (7-dic) dos tomas que se ven como el mismo plano, no seguidas
                    n_ap, n_quedan = plan.apartar_iguales(piezas)
                    if n_ap or n_quedan:
                        print("%s %s: %d planos que se veian igual al de al lado (o el mismo sujeto sin gente), apartados%s." % (
                            ver["sufijo"], nombre, n_ap, " (quedan %d pares: no hay con que)" % n_quedan
                            if n_quedan else ""))
                except Exception as ex:
                    aviso("%s %s: no se pudo apartar lo que se ve igual (%s)" % (ver["sufijo"], nombre, ex))
                multicam = plan.multicamara(piezas)
                al_golpe += al_ritmo(piezas, z0, z1, golpes, fps, lo,
                                     (ritmo.ULTIMO.get("compases") if ritmo else None) or ())
                if nombre in ZONAS and _mejora(1644):    # (mejora 1644 de las 1000) el capítulo abre con un plano que sitúa
                    try:
                        if entrada_de_capitulo(piezas, plan, fps, ver["seg"], z0, z1, golpes,
                                               (ritmo.ULTIMO.get("compases") if ritmo and golpes else None) or ()):
                            print("%s %s: el primer plano abre el capítulo con %.1f s (no de un golpe)." % (
                                ver["sufijo"], nombre, piezas[0]["dur_f"] / float(fps)))
                    except Exception as ex:
                        aviso("%s %s: el primer plano sin alargar (%s)" % (ver["sufijo"], nombre, ex))
                zonas.append((nombre, z0, z1, piezas))
                info_z[nombre] = {"seg": round((z1 - z0) / float(fps), 1),
                                  "videos": sum(1 for p in piezas if p["tipo"] != "foto"),
                                  "dron": sum(1 for p in piezas if p["tipo"] == "dron"),
                                  "fotos": sum(1 for p in piezas if p["tipo"] == "foto"),
                                  "relleno_dron": plan.relleno["dron"], "reutilizados": reusos,
                                  "multicamara": multicam}
                # (14-dic, mejora 403; VISTO en la prueba en DaVinci del 1 min: 14 «repiten video ya usado» que eran casi
                # todos OTRA parte, sin usar, de una toma que había salido una vez: lo que permite la regla de 2 usos)
                # el aviso, solo cuando de verdad se repite (Planificador.repetidos: el último recurso, sin tope)
                rep_z = max(0, (getattr(plan, "repetidos", 0) or 0) - repetidos_0) if _mejora(403) else reusos
                info_z[nombre]["repetidos"] = rep_z
                if rep_z:
                    aviso("%s %s: %d planos repiten video ya usado (falta material)." % (ver["sufijo"], nombre, rep_z))
                if reusos - rep_z > 0:
                    print("%s %s: %d planos son otra parte de una toma que ya salió (como mucho %d por toma)." % (
                        ver["sufijo"], nombre, reusos - rep_z, MAX_USOS_TOMA))
                if getattr(plan, "fundidos", 0) > fundidos_0:
                    print("%s %s: %d cortes a la misma toma quitados: esos planos van seguidos, en uno (no había otra "
                          "toma con que separarlos)." % (ver["sufijo"], nombre, plan.fundidos - fundidos_0))
            if ver["seg"] > 180 and _mejora(2014):   # (2014) antes, tomas buenas que no salen en ninguna parte
                try:
                    n_nu = resumen_con_tomas_nuevas(zonas, plan, fps)
                    if n_nu:
                        print("%s: %d planos del resumen pasan a tomas buenas que no salían en ninguna parte (repite "
                              "menos)." % (ver["sufijo"], n_nu))
                except Exception as ex:
                    aviso("%s: no se pudo variar el resumen (%s)" % (ver["sufijo"], ex))
            if ver["seg"] > 180:                 # (8-dic) el resumen de 15/30 no enseña el trozo que sale después
                try:
                    n_res, n_que = resumen_sin_pisar(zonas, plan, fps)
                    if n_res or n_que:
                        print("%s: %d planos del resumen pasan a otra parte de su toma (no repiten el trozo que sale "
                              "en su capítulo)%s." % (ver["sufijo"], n_res,
                                                      "; %d se quedan: su toma no tiene otra parte buena" % n_que
                                                      if n_que else ""))
                except Exception as ex:
                    aviso("%s: no se pudo revisar el resumen (%s)" % (ver["sufijo"], ex))
            if ver["seg"] >= 150 and _mejora(2016):  # (2016) la familia reunida sale una vez en 3, 15 y 30 min
                try:
                    fam = familia_una_vez(zonas, plan, fps)
                    if fam:
                        print("%s: la familia reunida entra una vez (%s)." % (ver["sufijo"], fam[:60]))
                except Exception as ex:
                    aviso("%s: no se pudo poner a la familia (%s)" % (ver["sufijo"], ex))
            try:                                 # el FINAL: un solo plano, el mejor, en camara lenta
                marcas = {(m.get("name") or "").strip().upper(): int(f) for f, m in (tpl.GetMarkers() or {}).items()}
                antes = FINAL_ANTES_S if ver["seg"] > 60 else 0.5       # en el de 1 minuto cada segundo cuenta
                c0 = marca_cierre(marcas, ver, fps) - int(antes * fps)
                # (2-dic, la persona: «elimina el final, se ve muy feo; mejor un fundido en negro… del 58 a 60») el de 1
                # min con su canción no lleva foto final ni tarjeta: la fiesta sigue hasta el final (final_a_negro)
                if zonas and c0 > zonas[-1][1] + 2 * fps and not loca_f:
                    nombre_z, z0, z1, piezas = zonas[-1]
                    # (3-dic, la persona: «el final del video largo se va en una toma de clip con un fundido final,
                    # igual con la música») en 15/30 el último plano es una TOMA (el héroe), no la foto final
                    # (3-dic, la persona: «el final de los de 3 minutos es igual: un clip sin corte y un fundido en
                    # negro») en TODAS las versiones el último plano es una toma entera que se funde a negro
                    # (3-dic, la persona: «los videos deben terminar en fiesta: el de 1, 3, 15 y 30 minutos») esa
                    # toma es de la FIESTA (con la festejada; si no, cualquiera de la fiesta); la iglesia solo si no hay
                    # (5-dic) VISTO en el de 1 min de la boda 21-nov: el final volvía a pasar los segundos 3,4-9,9 de la
                    # toma 020 justo después de tres planos de esos mismos segundos. Primero sin repetir lo ya visto
                    # en esta versión; si no hay, como antes
                    con_sitio = _hacer_sitio(piezas, sum(p["dur_f"] for p in piezas) - (c0 - z0),   # (6-dic)
                                             plan.se_ven_iguales)
                    vistos, recientes, pos_v, previa_v = {}, {}, z0, None
                    for p in con_sitio:
                        if pos_v >= c0:
                            break
                        it_v = p.get("item") or {}
                        # el plano que de verdad queda justo antes del final: el que cruza c0 se queda si le quedan 0,8 s
                        # o más; si no, se lo come el de antes (como al armar «quedan» abajo)
                        if not (pos_v + p["dur_f"] > c0 and c0 - pos_v < int(0.8 * fps) and previa_v is not None):
                            previa_v = it_v.get("ruta") if p.get("tipo") != "foto" else ""
                        if p.get("tipo") != "foto" and it_v.get("ruta"):
                            a_v = float(p.get("ini") or 0.0)
                            tramo_v = (a_v, a_v + p["dur_f"] / float(fps) * float(p.get("vel") or 1.0))
                            vistos.setdefault(it_v["ruta"], []).append(tramo_v)
                            if pos_v + p["dur_f"] > c0 - int(FINAL_RECIENTE_S * fps):
                                recientes.setdefault(it_v["ruta"], []).append(tramo_v)
                        pos_v += p["dur_f"]
                    # (6-dic, VISTO en el de 15 min de la boda 14-nov: acababa en camara lenta sobre el letrero
                    # «Encuentra tu mesa», lo unico de la fiesta sin ver) primero con caras y sin repetir; luego con
                    # caras sin repetir lo del ultimo minuto (los novios bailando otra vez, en lento, cierran bien);
                    # luego como antes
                    # (mejora 2310) primero, con caras, un tramo sin golpes (va en lento: VISTO el vals 085 de la boda
                    # 14-nov con temblor 6 cerrando el 1 min; sin caras cerraba el 3 min en una mesa decorada); si no
                    # hay ninguno, como antes
                    # (21-dic, VISTO con la prueba en seco al compilar la 1.9.133, boda 19-dic: el 1 min cerraba en lento
                    # con la 033 —el primer baile— justo después de un plano de la MISMA 033: dos cortes seguidos a la
                    # misma toma) la toma del plano de justo antes queda fuera entera, salvo en el último recurso
                    # (21-dic, mejora 2514; VISTO en seco en el 3 min de la boda 19-dic: la 026 en el resumen, en la fiesta
                    # y otra vez cerrando en lento: 3 usos, la regla es 2 por toma) en 1 y 3 min primero un cierre de una
                    # toma que aún no salió MAX_USOS_TOMA veces; si no hay ninguno, como antes
                    llenas = {}
                    if not plan.es_largo() and _mejora(2514):
                        cuenta_t = {r_v: len(tr_v) for r_v, tr_v in vistos.items()}
                        for _nz, _az, _bz, ps_z in zonas[:-1]:      # y los capítulos de antes (el resumen también)
                            for p in ps_z:
                                r_z = (p.get("item") or {}).get("ruta") if p.get("tipo") != "foto" else None
                                if r_z:
                                    cuenta_t[r_z] = cuenta_t.get(r_z, 0) + 1
                        llenas = {r_v: [(-1.0, 1e9)] for r_v, n_v in cuenta_t.items() if n_v >= MAX_USOS_TOMA}
                    if previa_v:
                        vistos = dict(vistos, **{previa_v: [(-1.0, 1e9)]})
                        recientes = dict(recientes, **{previa_v: [(-1.0, 1e9)]})

                    def _cadena_final(firme=False):
                        fm = {"firme": True} if firme else {}
                        if llenas:                       # (mejora 2514) sin pasar de 2 usos por toma, con caras
                            ev = dict(vistos, **llenas)
                            h_ = (plan.heroe(z1 - c0, momentos=("FIESTA",), evitar=ev, con_caras=True, **fm) or
                                  plan.heroe(z1 - c0, momentos=("FIESTA",), prota=False, evitar=ev, con_caras=True, **fm))
                            if h_ is not None:
                                return h_
                        h_ = (plan.heroe(z1 - c0, momentos=("FIESTA",), evitar=vistos, con_caras=True, **fm) or
                              plan.heroe(z1 - c0, momentos=("FIESTA",), prota=False, evitar=vistos, con_caras=True, **fm) or
                              plan.heroe(z1 - c0, momentos=("FIESTA",), evitar=recientes, con_caras=True, **fm) or
                              plan.heroe(z1 - c0, momentos=("FIESTA",), prota=False, evitar=recientes, con_caras=True,
                                         **fm))
                        if h_ is not None or firme:
                            return h_
                        return (plan.heroe(z1 - c0, momentos=("FIESTA",), evitar=vistos) or
                                plan.heroe(z1 - c0, momentos=("FIESTA",), prota=False, evitar=vistos) or
                                plan.heroe(z1 - c0, momentos=("FIESTA",)) or
                                plan.heroe(z1 - c0, momentos=("FIESTA",), prota=False))
                    h = (_cadena_final(firme=True) if _mejora(2310) else None) or _cadena_final() or \
                        plan.heroe(z1 - c0) or plan.foto_final(z1 - c0)
                    if h is not None:
                        pos, quedan = z0, []
                        for p in con_sitio:
                            if pos >= c0:
                                break
                            if pos + p["dur_f"] > c0:    # el plano que cruza el final se acorta hasta ahi
                                if c0 - pos < int(0.8 * fps) and quedan:
                                    quedan[-1]["dur_f"] += c0 - pos
                                    pos = c0
                                    break
                                p["dur_f"] = c0 - pos
                            quedan.append(p)
                            pos += p["dur_f"]
                        if pos < c0 and quedan:
                            quedan[-1]["dur_f"] += c0 - pos
                        # (1.8.7, «tomas aéreas en momentos claves») en los videos largos el video se despide desde el
                        # aire: el ultimo plano antes de la imagen final es la mejor aerea de ese momento (si queda)
                        if ver["seg"] > 180 and quedan and quedan[-1]["tipo"] != "dron":
                            adios = (plan.dron_clave([nombre_z], quedan[-1]["dur_f"])
                                     if quedan[-1]["dur_f"] >= int(3.0 * fps) else None)
                            if adios is not None:
                                quedan[-1] = adios
                            elif ver["seg"] >= LARGO_DESDE_SEG and h.get("tipo") == "foto":
                                # (1.8.7, la persona: «mejora el final») sin aerea de ese momento (la fiesta, de noche)
                                # el ultimo plano era cualquiera (MEDIDO en el de 15 min: espaldas en la pista de baile):
                                # ahora los novios en camara lenta, el plano mas emotivo y firme del evento (heroe), de
                                # al menos FINAL_NOVIOS_S, y despues la foto final con su tarjeta
                                k, largo_k = len(quedan), 0
                                while k > 1 and largo_k < int(FINAL_NOVIOS_S * fps):
                                    k -= 1
                                    largo_k += quedan[k]["dur_f"]
                                antes_k = []
                                if largo_k > int(FINAL_NOVIOS_MAX * fps):   # (un plano largo: se queda su parte)
                                    sobra = largo_k - int(FINAL_NOVIOS_S * fps)
                                    if quedan[k]["dur_f"] - sobra >= 0 and sobra >= int(2.0 * fps):
                                        antes_k = [dict(quedan[k], dur_f=sobra)]
                                        largo_k -= sobra
                                novios = plan.heroe(largo_k) if largo_k >= int(3.0 * fps) else None
                                if novios is not None:
                                    quedan = quedan[:k] + antes_k + [novios]
                        _apartar_de_final(quedan, h)    # (7-dic) no la misma toma justo antes de la final
                        zonas[-1] = (nombre_z, z0, z1, quedan + [h])
            except Exception as ex:
                aviso("%s: no se pudo preparar el plano final (%s)" % (ver["sufijo"], ex))
            if _mejora(1641) and zonas:          # (mejora 1641 de las 1000) el final desacelera
                try:
                    n_rit = ritardando(zonas[-1][3], plan, fps, ver["seg"])
                    if n_rit:
                        print("%s: %d corte%s menos antes del plano final: los planos se alargan hacia el cierre." % (
                            ver["sufijo"], n_rit, "" if n_rit == 1 else "s"))
                except Exception as ex:
                    aviso("%s: el final sin desacelerar (%s)" % (ver["sufijo"], ex))
            if _mejora(1633) and golpes and ritmo and ver["seg"] <= DROP_HASTA_S:   # (mejora 1633) antes del drop
                try:
                    n_drop = sostener_drop(zonas, plan, fps, ritmo.ULTIMO.get("subidas") or (),
                                           ritmo.ULTIMO.get("compases") or ())
                    if n_drop:
                        print("%s: en la subida de la canción entra un corte y el plano de antes se sostiene (%d)." % (
                            ver["sufijo"], n_drop))
                except Exception as ex:
                    aviso("%s: la subida de la canción sin preparar (%s)" % (ver["sufijo"], ex))
            if _mejora(1617):                    # (mejora 1617) tras la intro, gente (no decoración)
                try:
                    v_ap = apertura_con_gente(zonas, plan, fps)
                    if v_ap is not None:
                        print("%s: el primer plano era decoración sin gente: entra %s." % (
                            ver["sufijo"], v_ap.get("nombre") or os.path.basename(v_ap["ruta"])))
                except Exception as ex:
                    aviso("%s: el primer plano sin cambiar (%s)" % (ver["sufijo"], ex))
            if ver["seg"] <= SIN_CABINA_HASTA_S and _mejora(2383):   # (mejora 2383) dos discursos nunca seguidos
                try:
                    n_dis = discursos_separados(zonas, plan, fps)
                    if n_dis:
                        print("%s: %d discurso%s seguido%s de otro cambiado%s por otra toma de su momento." % (
                            ver["sufijo"], n_dis, "" if n_dis == 1 else "s", "" if n_dis == 1 else "s",
                            "" if n_dis == 1 else "s"))
                except Exception as ex:
                    aviso("%s: los discursos seguidos sin separar (%s)" % (ver["sufijo"], ex))
            movidos = aplicar_orden(zonas, ("V " if VERTICAL else "") + str(ver["sufijo"]), fps)
            if movidos:
                print("%s: %d planos en el orden que pusiste a mano." % (ver["sufijo"], movidos))
            if not plan.es_largo() and _mejora(2514):   # (mejora 2514) 2 usos por toma: el resumen cede
                try:
                    n_us = resumen_sin_pasar_usos(zonas, plan, fps)
                    if n_us:
                        print("%s: %d plano%s del resumen pasa%s a otra toma: la suya ya salía %d veces." % (
                            ver["sufijo"], n_us, "" if n_us == 1 else "s", "" if n_us == 1 else "n", MAX_USOS_TOMA))
                except Exception as ex:
                    aviso("%s: el resumen sin revisar los usos por toma (%s)" % (ver["sufijo"], ex))
            if _mejora(2010):                    # (mejora 2010) en cada capítulo, lo que pasó antes sale antes
                try:
                    n_hue = orden_de_huecos(zonas, plan, fps)
                    if n_hue:
                        print("%s: %d cambio%s de contenido entre huecos para contar el día en orden (los cortes y la "
                              "música no se mueven)." % (ver["sufijo"], n_hue, "" if n_hue == 1 else "s"))
                except Exception as ex:
                    aviso("%s: el orden del día dentro de cada capítulo sin revisar (%s)" % (ver["sufijo"], ex))
            if _mejora(2008):                    # (mejora 2008) los planos de una misma toma, en el orden en que pasó
                try:
                    n_ord = orden_en_toma(zonas, plan, fps)
                    if n_ord:
                        print("%s: %d par%s de planos de la misma toma en el orden en que pasó." % (
                            ver["sufijo"], n_ord, "" if n_ord == 1 else "es"))
                except Exception as ex:
                    aviso("%s: el orden dentro de cada toma sin revisar (%s)" % (ver["sufijo"], ex))
            if plan.es_largo() and _mejora(2392):    # (mejora 2392) la misma toma, nunca dos veces seguida
                try:
                    n_sep = misma_toma_separada(zonas)
                    if n_sep:
                        print("%s: %d pareja%s de planos seguidos de la misma toma, con otro plano en medio." % (
                            ver["sufijo"], n_sep, "" if n_sep == 1 else "s"))
                except Exception as ex:
                    aviso("%s: la misma toma seguida sin separar (%s)" % (ver["sufijo"], ex))
            if _mejora(1628):                    # (mejora 1628 de las 1000) cortar antes de que el momento se deshaga
                try:
                    n_sal = salir_a_tiempo(zonas, plan, fps)
                    if n_sal:
                        print("%s: %d plano%s corrido%s antes en su toma para cortar mientras la sonrisa sigue (no "
                              "cuando se voltea o sale de cuadro)." % (ver["sufijo"], n_sal, "" if n_sal == 1 else "s",
                                                                       "" if n_sal == 1 else "s"))
                except Exception as ex:
                    aviso("%s: los finales de plano sin revisar (%s)" % (ver["sufijo"], ex))
            if _mejora(1608):                    # (mejora 1608 de las 1000) cada capítulo cierra en una mirada
                try:
                    n_mir = cierre_en_mirada(zonas, plan, fps)
                    if n_mir:
                        print("%s: %d capítulo%s cierra%s en la cara con más emoción de su último plano." % (
                            ver["sufijo"], n_mir, "" if n_mir == 1 else "s", "" if n_mir == 1 else "n"))
                except Exception as ex:
                    aviso("%s: los cierres de capítulo sin revisar (%s)" % (ver["sufijo"], ex))
            if _mejora(1613):                    # (mejora 1613 de las 1000) ningún paso del día cortado antes del remate
                try:
                    n_rem = con_remate(zonas, plan, fps)
                    if n_rem:
                        print("%s: %d plano%s corrido%s en su toma para que el paso se vea entero (el trago, el ramo "
                              "atrapado, el beso)." % (ver["sufijo"], n_rem, "" if n_rem == 1 else "s",
                                                        "" if n_rem == 1 else "s"))
                except Exception as ex:
                    aviso("%s: los pasos del día sin revisar su remate (%s)" % (ver["sufijo"], ex))
            try:                                 # (mejora 2373) nada troceado de una coreografía o de lo que se dice
                n_rs, q_rs = sin_lo_reservado(zonas, plan, fps)
                if n_rs or q_rs:
                    print("%s: %d plano%s que troceaba%s una coreografía o lo que se dice (eso va entero y en vivo) "
                          "cambiado%s por otra parte de su momento%s." % (
                              ver["sufijo"], n_rs, "" if n_rs == 1 else "s", "" if n_rs == 1 else "n",
                              "" if n_rs == 1 else "s", "; %d se queda%s: no había otra" % (q_rs, "" if q_rs == 1 else "n")
                              if q_rs else ""))
            except Exception as ex:
                aviso("%s: sin revisar lo que va entero (%s)" % (ver["sufijo"], ex))
            if plan.es_largo() and _mejora(2511):   # (mejora 2511) el paso del día que no se ve, con su mejor foto
                try:
                    k_f = claves_por_foto(zonas, plan, fps)
                    if k_f:
                        print("%s: %s, que no se veía%s, con su mejor foto en el sitio de una foto de relleno." % (
                            ver["sufijo"], ", ".join(k_f), "" if len(k_f) == 1 else "n"))
                except Exception as ex:
                    aviso("%s: los pasos del día en fotos sin revisar (%s)" % (ver["sufijo"], ex))
            # (mejora 2513) y en 1 y 3 min y la película (sin fotos), con un trozo de su video
            if (not plan.es_largo() or ver["sufijo"] == PELICULA) and _mejora(2513):
                try:
                    k_v = claves_por_video(zonas, plan, fps)
                    if k_v:
                        print("%s: %s, que no se veía%s, con su momento en video en el sitio de otro plano de ese "
                              "momento." % (ver["sufijo"], ", ".join(k_v), "" if len(k_v) == 1 else "n"))
                except Exception as ex:
                    aviso("%s: los pasos del día en video sin revisar (%s)" % (ver["sufijo"], ex))
            lentos, estab = plan.marcar_efectos(zonas, fps, LENTOS.get(ver["sufijo"], 2),
                                                LENTO_NATURAL.get(ver["sufijo"], 0.0),
                                                (ritmo.ULTIMO.get("partes") if ritmo and golpes else None))
            rampas = 0
            try:                                 # (1.9.1) speed ramp en unas pocas tomas de accion (Tráilers)
                rampas = marcar_rampas(zonas, fps, ver, golpes, plan)
                if SPEED_RAMP:
                    print("%s: %d speed ramp%s (normal, rapido y camara lenta en el golpe)." % (
                        ver["sufijo"], rampas, "" if rampas == 1 else "s"))
            except Exception as ex:
                aviso("%s: no se pudo poner el speed ramp (%s)" % (ver["sufijo"], ex))
            if es_peli:                          # (mejora 2001) lo que repite, por capítulo, para acortar_largos
                ver = dict(ver, repetidos=plan.repetidos or 0, repite_f=repite_por_capitulo(zonas, plan, info_z, ver))
            if plan.repetidos and es_peli and ver["seg"] <= PELICULA_MIN_S + 1:
                aviso("%s: %d planos repiten toma o escena (más de 2 veces) aun en %s, lo más corto: falta material."
                      % (ver["sufijo"], plan.repetidos, _min_seg(ver["seg"])))
            elif plan.repetidos:
                aviso("%s: %d planos pasan de 2 veces la misma toma (no alcanzaron ni las fotos)."
                      % (ver["sufijo"], plan.repetidos))
            if ver["seg"] > 180:
                try:                             # (mejora 2373) lo importante, ¿entero? (se dice con el plan final)
                    ver = dict(ver, completos=revisar_completos(zonas, plan, fps))
                except Exception as ex:
                    aviso("%s: sin revisar lo importante (%s)" % (ver["sufijo"], ex))
            planes.append((ver, tpl, intro, zonas))
            if _mejora(347) and not plan.es_largo():         # (mejora 347) la otra versión corta elige otros trozos
                for _n, _a, _b, ps_v in zonas:
                    for p in ps_v:
                        r_p = (p.get("item") or {}).get("ruta")
                        if r_p and p.get("tipo") != "foto":
                            a_p = float(p.get("ini") or 0.0)
                            plan.de_otra_version.setdefault(r_p, []).append((a_p, a_p + p["dur_f"] / float(fps)))
            reporte["versiones"].append({"timeline": rutas.nombre_linea(evento, etiqueta(ver)), "zonas": info_z,
                                         "fotos_intro": len(intro), "cortes_al_ritmo": al_golpe,
                                         "camara_lenta": lentos, "estabilizar": estab, "speed_ramp": rampas})
            # (mejora 327 de las 200) en seco no se lee la cancion (ritmo = None): «0 cortes al ritmo» no era un fallo
            print("%s: %s | %s | %d en camara lenta | %d a estabilizar" % (ver["sufijo"], ", ".join(
                "%s %d" % (n, z["videos"]) for n, z in info_z.items()),
                "%d cortes al ritmo" % al_golpe if ritmo else "sin la cancion (en seco no se mide el ritmo)", lentos, estab))
            try:                                 # (5-dic, mejora 43) la nota del plan en el registro, antes de armar
                import nota_plan

                def _malo_nota(v, x):            # (6-dic) lo que el ARMADO da por malo (no el dron hacia abajo ni la
                    if len(x) < 3 or x[2] is not False:   # pista de baile en tripie: piso_falso) y la gente delante
                        return False
                    return (len(x) > 3 and x[3] in IA_BLANDOS) or plan.malo_ia(v, x, v.get("tipo") == "dron")
                # (15-dic, mejora 320) y los pasos del día que tiene el material y no salen («falta el beso»)
                # en 1 y 3 min las fotos solo van en la intro: cuentan los pasos que hay en VIDEO
                hay_c = nota_plan.claves_en_material(list(plan.vids) + (list(plan.fotos) if plan.es_largo() else []),
                                                     TIPO_EVENTO) if _mejora(320) else None
                if hay_c and ver["sufijo"] == PELICULA and _mejora(2513):
                    hay_c = claves_en_video(plan)    # (mejora 2513) la película no lleva fotos: lo que solo está en fotos
                    # (la liga de la boda 19-dic) no lo puede enseñar y no cuenta como «falta»
                hay_cerca = _mejora(320) and any(i.get("cercano") and not i.get("prota") for i in plan.vids)
                print(nota_plan.texto_nota(ver["sufijo"], zonas, getattr(plan, "fps", 24.0) or 24.0,
                                           es_malo=_malo_nota, claves_hay=hay_c, cercanos_hay=hay_cerca))
            except Exception:
                pass
        return plan, planes
    if globals().get("SOLO_PREPARAR"):           # (9-dic, mejora 103) armar_ref._planes_de: lo de arriba (personas,
        globals()["PLANES"] = []                 # caras, frases de cada toma) SIN planear las 4 versiones (14 s): el
        globals()["PLAN"] = None                 # plano final ya lo dejó el plan adelantado de este mismo armado
        # (VISTO al comparar: una toma dudosa —la IA ve preparativos sin que quede claro— cambia de momento CADA vez que
        # se hace un Planificador, Planificador.__init__ «preparativos que se ven») las mismas veces que el plan entero,
        # para que las tomas queden exactamente como las habría dejado él
        for _vez in range(int(globals().get("VECES_PLAN") or 0)):
            Planificador(items, fps)
        return
    ACORTAR.clear()                              # (7-dic) solo lo medido en ESTE armado
    plan, planes = planificar()
    # (3-dic) el largo que no tiene video para todo, más corto (7-dic: 3; mejora 2001: la película, hasta PELICULA_VUELTAS)
    vueltas = PELICULA_VUELTAS if any(v["sufijo"] == PELICULA for v, _t, _i, _z in planes) else 3
    for _vuelta in range(vueltas):
        try:
            cambiadas = acortar_largos(planes, fps, _vuelta)
            if not cambiadas:
                break
        except Exception as ex:
            aviso("no se pudo acortar el video largo (%s)" % ex)
            break
        plan, planes = planificar(cambiadas, (planes, list(reporte.get("versiones") or [])))
    for ver_c, _t, _i, _z in planes:            # (mejora 2373) lo importante del plan FINAL de cada largo
        cortados, enteros = ver_c.get("completos") or ([], 0)
        for que, nom, a_c, b_c, tr in cortados:
            aviso("%s: %s de %s (%.1f-%.1f s) entra CORTADO: solo %s." % (
                ver_c["sufijo"], que.lower(), nom[:40], a_c, b_c, ", ".join("%.1f-%.1f" % (x, y) for x, y in tr)))
        if enteros and not cortados:
            print("%s: lo importante, entero y con su sonido: %d (prédicas, discursos, votos, brindis y coreografías)."
                  % (ver_c["sufijo"], enteros))
    globals()["PLANES"] = planes                 # para las pruebas: el plan sin tocar Resolve
    globals()["PLAN"] = plan                     # (30-nov) y el planificador (voces, ambientes y cobertura sin Resolve)
    if plan.accidentales:
        reporte["accidentales"] = plan.accidentales
    if DRY_RUN:
        if globals().get("SIN_RESOLVE") and not globals().get("SOLO_DEFINIR"):
            aereas_antes(planes, fps)            # (2-dic) el plan previo: la IA mira las aéreas antes de abrir DaVinci
        return

    # ---------- respaldo ----------
    # (1.8.1, MEDIDO: exportar EVENTOS CINEMA entero = 14,4 s y 63 MB en CADA armado) Solo hace falta cuando el armado
    # va a REEMPLAZAR lineas de este evento (rearmar: lo retocado a mano se perderia). Un evento nuevo solo AGREGA lineas.
    try:
        ya_armado = any((project.GetTimelineByIndex(i).GetName() or "").startswith(evento + " - ")
                        for i in range(1, project.GetTimelineCount() + 1)) if evento else True
    except Exception:
        ya_armado = True
    # (23-nov, MEDIDO: el pase vertical exportaba el proyecto OTRA vez minutos despues del horizontal, 2,3 s en el de
    # prueba y 14,4 s en EVENTOS CINEMA) un respaldo por armado (motor._armar_todo pone rutas._armado_id): el del
    # primer pase ya guarda las lineas como estaban antes de tocar nada
    marca = (project.GetName(), getattr(rutas, "_armado_id", None))
    try:
        _guardar_proyecto(pm)
        if ya_armado and not (marca[1] and getattr(rutas, "_respaldo_armado", None) == marca):
            dir_r = rutas.RESPALDOS
            os.makedirs(dir_r, exist_ok=True)
            if pm.ExportProject(project.GetName(), os.path.join(
                    dir_r, "%s_%s.drp" % (project.GetName(), datetime.datetime.now().strftime("%Y-%m-%d_%H%M"))),
                    False):
                rutas._respaldo_armado = marca
    except Exception as ex:
        aviso("No se pudo respaldar el proyecto (%s)" % ex)

    # ---------- media pool clasificado por colores ----------
    mp = project.GetMediaPool()
    root = mp.GetRootFolder()
    instalar_dctl(project)
    rd = _modulo("ruido")
    ruido_n = int(RUIDO) if RUIDO is not None else rd.DEFECTO
    try:                                        # DCTL de ruido con la intensidad elegida
        rd.escribir(ruido_n, os.path.join(rutas.DATOS, "dctl"))
        project.RefreshLUTList()
    except Exception as ex:
        aviso("No se pudo escribir la reduccion de ruido (%s)" % ex)
    reporte["ruido"] = ruido_n
    ruidos = {}                                  # ruta -> ruido medido (el mismo proceso para cualquier video)
    drx_ruido = rd.drx_activo(ruido_n)           # el ruido de DaVinci que la persona dejo guardado (o None)
    if drx_ruido:
        print("Ruido: el ajuste de DaVinci guardado (UltraNR + temporal) %s." % (
            "en las tomas con ruido (las limpias, el filtro liviano) y la nitidez IA solo en las blandas"
            if rd.SOLO_DONDE_HACE_FALTA else "en TODAS las tomas de video"))
    elif ruido_n <= 0:
        print("Ruido: «Quitar ruido» apagado, ninguna toma lleva reducción de ruido.")
    try:
        rt = _modulo("ruido_tomas")
    except Exception as ex:
        rt = None
        aviso("No se pudo cargar el medidor de ruido (%s); todas las tomas van con el nivel normal." % ex)
    objetivos = objetivos_de_luz(items)
    sat_evento = objetivo_de_saturacion(items)
    reporte["luz_objetivo"] = {k: round(v, 3) for k, v in objetivos.items()}
    try:                                         # (4-dic) Whisper escucha de fondo mientras DaVinci carga (escenas_ia)
        ia.adelantar_voces(items, print)
    except Exception as ex:
        print("Aviso: Whisper no pudo escuchar de fondo (%s): escucha después, como antes." % ex)
    pool = organizar_pool(mp, root, evento, items)
    for it_r in items:                           # (1.9.46) las tomas rescatadas (Motion Deblur), al pool
        resc = it_r.get("rescate")
        if resc and resc.get("ruta") and os.path.normcase(resc["ruta"]) not in pool and os.path.isfile(resc["ruta"]):
            try:
                nuevo_r = mp.ImportMedia([resc["ruta"]]) or []
                if nuevo_r:
                    pool[os.path.normcase(resc["ruta"])] = nuevo_r[0]
            except Exception:
                pass
    try:
        viejos_pool = sanear_pool(mp, pool, items)
        if viejos_pool:
            print("Media pool: %d clips medían para DaVinci distinto que su archivo: DaVinci los volvió a leer (los que "
                  "no pudo, el plan los usa con el largo menor)." % viejos_pool)
    except Exception as ex:
        aviso("No se pudo revisar el largo de los clips del media pool (%s)" % ex)
    print("Media pool: %d archivos en carpetas MAQUILLAJE / IGLESIA / FIESTA con colores" % len(pool))
    # (1-dic, la persona eligio la conversion «suave») los videos HDR (HLG del iPhone) entran convertidos a Rec.709:
    # Input LUT del clip, antes de todo el color (hdr.py; el analisis ya los midio convertidos)
    try:
        _hdr = _modulo("hdr")
        n_hdr = sum(1 for i in items if i["tipo"] != "foto" and i.get("hdr") == "HLG"
                    and _hdr.entrada(pool.get(os.path.normcase(i["ruta"])), i))
        if n_hdr:
            print("HDR: %d videos HLG entran convertidos a Rec.709 (LUT de entrada %s)" % (n_hdr, _hdr.LUT))
    except Exception as ex:
        aviso("No se pudo poner la conversión de los videos HDR (%s)" % ex)
    try:
        # (2-dic) al continuar un armado ya están en el proyecto: 15 s menos en cada reintento
        n_meta = 0 if YA_HECHAS else metadatos_davinci(pool, items)    # (ya hay versiones en este proyecto: los tiene)
        if n_meta:
            print("Metadatos en DaVinci: %d clips con su descripción, comentarios, palabras clave y escena." % n_meta)
    except Exception as ex:
        aviso("No se pudieron poner los metadatos en DaVinci (%s)" % ex)
    otra_vez = bool(locals().get("viejos_pool"))     # cambiaron largos: el plan se hace otra vez con ellos
    try:                                         # la IA de Resolve reconoce a las personas (IntelliSearch con caras)
        pares_p = [(pool[os.path.normcase(i["ruta"])], i) for i in items
                   if not i.get("descartar") and os.path.normcase(i["ruta"]) in pool]
        cache_p = ia.reconocer(pares_p, print, renderizando=project.IsRenderingInProgress, raiz=root)
        protas, huella = ia.aplicar_personas(items, cache_p, TIPO_EVENTO)
        otra_vez = otra_vez or huella != huella_personas
        vid = [i for i in items if i["tipo"] == "video" and i.get("caras") is not None]
        fot = [i for i in items if i["tipo"] == "foto" and i.get("caras") is not None]
        reporte["personas"] = {"protagonistas": len(protas), "videos_con_ella": sum(1 for i in vid if i.get("prota")),
                               "videos_sin_caras": sum(1 for i in vid if not i["caras"]),
                               "fotos_con_ella": sum(1 for i in fot if i.get("prota"))}
        if protas:
            print("Personas (IA de DaVinci): la persona festejada sale en %d fotos y %d videos; %d videos sin nadie de frente."
                  % (reporte["personas"]["fotos_con_ella"], reporte["personas"]["videos_con_ella"],
                     reporte["personas"]["videos_sin_caras"]))
    except Exception as ex:
        aviso("No se pudo reconocer a las personas con la IA de DaVinci (%s)" % ex)
    try:                                         # la IA de Resolve escucha los videos: votos, brindis, discursos
        pares = [(pool[os.path.normcase(i["ruta"])], i) for i in items
                 if i["tipo"] == "video" and i.get("audio_pista", True) and not i.get("descartar")
                 and os.path.normcase(i["ruta"]) in pool]
        antes = ia.aplicar(items)
        cache_ia = ia.entender(resolve, project, pares, print)
        if ia.aplicar(items, cache_ia) != antes or otra_vez:
            otra_vez = False
            plan, planes = planificar()          # con las frases nuevas el plan cambia
    except Exception as ex:
        aviso("No se pudo escuchar los videos con la IA de DaVinci (%s)" % ex)
    if otra_vez:                                 # personas nuevas y la escucha fallo: igual se vuelve a planificar
        plan, planes = planificar()
    if _mejora(399):                             # (15-dic, mejora 399) al rearmar: qué cambió respecto al armado anterior
        try:
            import nota_plan
            for ver_c, _tpl_c, _intro_c, zonas_c in planes:
                t_c = nota_plan.cambios(rutas.nombre_linea(evento, etiqueta(ver_c)), zonas_c, fps)
                if t_c:
                    print(t_c)
        except Exception as ex:
            aviso("no se pudo comparar con el armado anterior (%s)" % ex)
    whoosh = buscar_clip(root, WHOOSH)
    png = png_texto(mp, root, VERTICAL)
    try:
        propios = sfx_propios(mp, root)
    except Exception as ex:
        propios = {}
        aviso("No se pudieron cargar los efectos de sonido propios (%s)" % ex)
    grupos = {g.GetName(): g for g in project.GetColorGroupsList() or []}

    def carpeta_tl():                           # 02 EVENTOS\<EVENTO>: las timelines armadas
        padre = carpeta_raiz(mp, root, "EVENTOS")
        for x in padre.GetSubFolderList() or []:
            if x.GetName() == evento:
                return x
        return mp.AddSubFolder(padre, evento)
    dir_tl = carpeta_tl()
    salida = rutas.videos_terminados(evento)        # Escritorio/EVENTO TERMINADO - <evento>/VIDEO TERMINADO (1.5.7)

    for (ver, tpl, intro, zonas), info in zip(planes, reporte["versiones"]):
        nombre = info["timeline"]
        if nombre in YA_HECHAS and nombre in tls:    # (2-dic) armada antes del corte: sigue la siguiente
            print("%s ya estaba armada antes del corte: sigue la siguiente versión." % nombre)
            continue
        # (1.5.7) la misma version con el nombre de antes («BODA - 1min»): se reemplaza igual (y no quedan dos)
        for vieja in [n for n in tls if n != nombre and n.startswith(evento + " - ")
                      and rutas.etiqueta_de(n) == rutas.etiqueta_de(nombre)]:
            if REHACER:
                project.SetCurrentTimeline(tpl)
                if mp.DeleteTimelines([tls[vieja]]):
                    del tls[vieja]
            elif nombre not in tls:
                nombre = vieja
        if nombre in tls:
            if not REHACER:
                aviso("%s ya existe; no se toca (REHACER = True para volver a armarla)." % nombre)
                continue
            project.SetCurrentTimeline(tpl)         # Resolve no borra la timeline abierta
            if not mp.DeleteTimelines([tls[nombre]]):
                aviso("No se pudo borrar la version anterior de %s; ciérrala en Resolve y vuelve a armar." % nombre)
                continue
            del tls[nombre]
        mp.SetCurrentFolder(dir_tl)
        tl = None
        for intento in range(4):                # justo despues de borrar, Resolve a veces tarda en liberar el nombre
            tl = tpl.DuplicateTimeline(nombre)
            if tl:
                break
            time.sleep(1.5)
            project.SetCurrentTimeline(tpl)
        if not tl:
            aviso("No se pudo duplicar %s (vuelve a pulsar Armar)" % ver["plantilla"])
            continue
        tls[nombre] = tl
        try:
            mp.MoveClips([tl.GetMediaPoolItem()], dir_tl)
        except Exception:
            pass
        project.SetCurrentTimeline(tl)
        time.sleep(1.0)            # Resolve solo cambia el estado de los clips de la timeline activa y ya asentada
        tl = project.GetCurrentTimeline() or tl
        try:                                    # (17-nov) musica original del tipo de evento en vez de la de la plantilla
            mus = carpeta_raiz(mp, root, "MUSICA")
            propia = next((f for f in mus.GetSubFolderList() or [] if f.GetName() == "MUSICA PROPIA"), None) \
                or mp.AddSubFolder(mus, "MUSICA PROPIA")
            info_musica = _modulo("musica_propia").aplicar(tl, mp, propia, fps, TIPO_EVENTO, print,
                                                           int(ver["seg"] * fps) if ver.get("seg_plantilla") else None,
                                                           seccion_musica(ver),
                                                           capitulos=ver.get("musica_capitulos"))   # (mejora 2001)
        except Exception as ex:
            info_musica = 0
            aviso("Música propia: no se pudo cambiar (%s); queda la de la plantilla." % ex)
        mp.SetCurrentFolder(dir_tl)
        tam_v = None
        if VERTICAL:                            # la copia pasa a 9:16; la plantilla sigue como estaba
            tam_v = poner_vertical(tl)
            if tam_v:
                LINEA_V[:] = [int(tam_v[0]), int(tam_v[1])]
            if not tam_v:
                aviso("%s: DaVinci no dejo poner la linea en vertical; no se arma." % nombre)
                project.SetCurrentTimeline(tpl)
                mp.DeleteTimelines([tl])
                del tls[nombre]
                continue
            time.sleep(0.5)
        for t in range(1, tl.GetTrackCount("video") + 1):
            for it in tl.GetItemListInTrack("video", t) or []:
                if (it.GetName() or "").strip().upper() in ACTIVAR_SIEMPRE and not it.GetClipEnabled():
                    tl.SetTrackLock("video", t, False)
                    it.SetClipEnabled(True)
        st = tl.GetStartFrame()
        pv, pf = pista(tl, "video", PISTA_VIDEOS, 1), pista(tl, "video", PISTA_FOTOS, 2)
        for t in (pv, pf):
            tl.SetTrackLock("video", t, False)
            viejos = tl.GetItemListInTrack("video", t) or []
            if viejos:
                tl.DeleteClips(viejos, False)

        try:                                     # (3-dic, propuesta 5) sus capítulos, para la pantalla de trabajo
            print("capitulos %s | %s" % (nombre, json.dumps(capitulos_de(intro, zonas, fps, perfil),
                                                            ensure_ascii=False)))
        except Exception as ex:
            print("capitulos ? | sin contar: %s" % ex)
        fase("eligiendo la voz original y los momentos en vivo", nombre)
        voces_plan = []
        try:                                    # la voz original (pastor, brindis, discursos): donde va cada una
            elegidas_v = elegir_voces(items, ver["sufijo"], zonas, fps, plan.accidentales)
            try:                                 # (30-nov) las tomas con su sonido real (aplausos, risas...)
                amb = elegir_ambientes(items, ver["sufijo"], zonas, fps, elegidas_v, plan.accidentales)
            except Exception as ex:
                amb = []
                aviso("%s: no se pudo elegir el sonido ambiente (%s)" % (nombre, ex))
            if amb:
                orden_p = {"apertura": 0, "historia": 1, "ambiente": 1, "cierre": 2}
                elegidas_v = sorted(elegidas_v + amb, key=lambda e: (_orden_zona(e["zona"]), orden_p[e["papel"]],
                                                                     _hora(e["item"], e["ini"])))
            voces_plan = ubicar_voces(elegidas_v, zonas, plan, fps)
            try:                                 # (30-nov) fotos y tomas de ESE momento bajo cada voz
                n_f, n_v = cubrir_voces(voces_plan, zonas, plan, fps)
                n_a = sum(1 for v in voces_plan if v.get("papel") == "ambiente" and v.get("pos") is not None)
                if n_f or n_v or n_a:
                    print("%s: bajo la voz, %d fotos y %d tomas de ese momento; %d tomas con su sonido real."
                          % (nombre, n_f, n_v, n_a))
            except Exception as ex:
                aviso("%s: no se pudo cubrir la voz con su momento (%s)" % (nombre, ex))
        except Exception as ex:
            aviso("%s: no se pudo elegir la voz (%s)" % (nombre, ex))
        try:                                     # (1.9.34) los momentos en vivo, con su sonido
            vivos = voces_en_vivo(zonas, fps)
            if vivos:
                margen = int(1.0 * fps)
                tramos_v = [(v["pos"] - margen, v["pos"] + int(round((v["fin"] - v["ini"]) * fps)) + margen)
                            for v in vivos]
                antes = len(voces_plan)
                voces_plan = [v for v in voces_plan if v.get("pos") is None or not any(
                    v["pos"] < b and v["pos"] + int(round((v["fin"] - v["ini"]) * fps)) > a for a, b in tramos_v)]
                voces_plan += vivos
                print("%s: %d momentos en vivo con su sonido (%.0f s)%s." % (
                    nombre, len(vivos), sum(v["fin"] - v["ini"] for v in vivos),
                    "; %d voces que caian encima, fuera" % (antes - (len(voces_plan) - len(vivos)))
                    if antes > len(voces_plan) - len(vivos) else ""))
                n_ch = sum(1 for v in vivos if v.get("sin_charla") and v.get("cola_vivo") != 0.3)
                if n_ch:                         # (2-dic) cuantos momentos en vivo llevaban charla sin sentido
                    print("%s: charla sin sentido callada en %d momentos en vivo." % (nombre, n_ch))
        except Exception as ex:
            aviso("%s: no se pudieron poner los momentos en vivo (%s)" % (nombre, ex))
        if voz_activa(ver["sufijo"]) and VOCES.get(ver["sufijo"], 1) > 0:      # (29-nov) nunca en silencio
            con_pos = [v for v in voces_plan if v.get("pos") is not None]
            de_resp = sum(1 for v in con_pos if v.get("respaldo"))
            if not con_pos:
                aviso("%s: no encontré a nadie hablando en el material: el video sale sin voz original." % nombre)
            elif de_resp or len(con_pos) < min(VOCES.get(ver["sufijo"], 1), VOZ_MINIMO.get(ver["sufijo"], 1)):
                print("%s: voz original: %d fragmento%s (%d de respaldo): en el material no hay más discursos de "
                      "corrido que se entiendan." % (nombre, len(con_pos), "" if len(con_pos) == 1 else "s", de_resp))
        fase("encuadrando a quien habla y las aéreas")
        marcar_acercados(zonas)
        n_av = sum(1 for _n, _a, _b, ps in zonas for p in ps for _o, q in p.get("cortes_vivo") or []
                   if q.get("acercado_vivo"))
        if n_av:                                 # (mejora 2370)
            print("%s: %d corte%s de apoyo en lo que se dice largo son la misma toma acercada (no quedaba otra toma de "
                  "ese momento)." % (nombre, n_av, "" if n_av == 1 else "s"))
        try:                                     # (1.8.7) quien habla, enfocado; las aereas, centradas en lo importante
            n_c, n_a = enfocar(zonas, fps)
            if n_c or n_a:
                print("%s: encuadre automatico: %d planos de quien habla enfocados, %d aereas centradas."
                      % (nombre, n_c, n_a))
        except Exception as ex:
            aviso("%s: no se pudo calcular el encuadre (%s)" % (nombre, ex))
        secuencia, pos = [], st
        for p in intro:
            secuencia.append((pf, pos, p))
            pos += p["dur_f"]
        for _, z0, _, piezas in zonas:
            pos = st + z0
            for p in piezas:
                secuencia.append((pv, pos, p))
                # (1.9.34) un discurso en vivo: sus tomas o fotos de ese momento ENCIMA (su voz sigue debajo)
                for off, q in p.get("cortes_vivo") or []:
                    # (7-dic) la imagen de fondo (_fondo_vivo) tapa el plano ENTERO: desde su primer cuadro y hasta el último
                    if (0 < off and off + q["dur_f"] < p["dur_f"]) or \
                            (q.get("fondo_vivo") and 0 <= off and off + q["dur_f"] <= p["dur_f"]):
                        secuencia.append((pf, pos + off, q))
                pos += p["dur_f"]
        secuencia.sort(key=lambda t: t[1])
        fase("poniendo %d planos en la línea de DaVinci" % len(secuencia))
        puestos = colocar(mp, secuencia, pool, fps)
        info["clips"] = len(puestos)
        if len(puestos) < len(secuencia):
            aviso("%s: se pidieron %d clips y se colocaron %d." % (nombre, len(secuencia), len(puestos)))

        fase("midiendo el ruido y el color de cada plano")
        grupo = grupos.get(ver["grupo"])
        try:                                    # ruido de cada video de esta version (cada video se mide una sola vez)
            sin_medir = [(p["item"]["ruta"], p["item"].get("dur")) for p, _ in puestos
                         if p["tipo"] != "foto" and os.path.normcase(p["item"]["ruta"]) not in ruidos]
            # (1.9.6) se mide tambien con el ruido de DaVinci guardado: va solo a las tomas con ruido medio o mas
            if rt and sin_medir and ruido_n > 0:
                ruidos.update(rt.medir_varios(sin_medir, print))
        except Exception as ex:
            aviso("No se pudo medir el ruido de los videos (%s); van con el nivel normal." % ex)
        niveles_ruido = {}
        # (1.8.1) un cuadro real del tramo de cada plano, para MEDIR el color antes de ponerlo (color_guardia)
        guardia, img_planos, look_local, vigilados, vigilados_cdl = None, {}, None, {}, {}
        if IGUALAR:
            try:
                guardia = _modulo("color_guardia")
                pedidos = {id(p): (p["item"]["ruta"], round(float(p["trozo_tramo"][0]) + float(p["trozo_tramo"][1]) / 2.0, 1)
                                   if p.get("trozo_tramo") else      # (2015) los trozos: el mismo cuadro, el mismo color
                                   round(float(p.get("ini") or 0.0) + p["dur_f"] / float(fps) *
                                         float(p.get("vel") or 1.0) / 2.0, 1))
                           for p, _ in puestos if p["tipo"] != "foto" and p.get("item", {}).get("ruta")}
                hechas = guardia.cuadros(list(pedidos.values()))
                img_planos = {k: hechas.get(v) for k, v in pedidos.items()}
                lk = LOOK_REC709.get(ver.get("sufijo")) if ACTIVAR_LUT else None
                look_local = os.path.join(SKILL_DIR, "dctl", os.path.basename(lk)) if lk else None
                # el CDL de cada plano y su revision, todos a la vez antes de tocar DaVinci
                trabajos = {}
                for p, _ in puestos:
                    if id(p) in img_planos and img_planos[id(p)] is not None:
                        c0 = cdl_para(p, objetivos.get((p.get("momento") or p["item"].get("momento")), 0.42),
                                      sat_evento, fps)
                        if c0:
                            trabajos[id(p)] = (c0, img_planos[id(p)])
                vigilados_cdl = guardia.vigilar_varios(trabajos, look_local)
            except Exception as ex:
                guardia = None
                aviso("%s: no se pudo medir el color de los planos (%s); va el color calculado." % (nombre, ex))
        fase("poniendo ruido, nitidez y color en %d planos" % len(puestos))
        for p, x in puestos:                    # llenar cuadro, color del momento, grupo, ruido e igualacion
            try:                                # fotos 3:2 o videos 4:3 llenan el 16:9 sin franjas negras
                if not x.SetProperties({"Scaling": resolve.SCALE_FILL}):
                    x.SetProperty("Scaling", resolve.SCALE_FILL)
            except Exception:
                pass
            try:
                col = COLORES.get((p.get("momento") or p["item"].get("momento")), "Brown")
                if x.GetClipColor() != col:          # (19-nov) 65 ms aunque ya lo tenga
                    x.SetClipColor(col)
                # (1.9.28, la persona: «a las fotos no les pongas nada… nada de color, ya están bien editadas») las fotos
                # NO van al grupo de color (su PRE-CLIP corrige y su POST-CLIP pone el look): quedan como vienen
                if p["tipo"] == "foto":
                    try:
                        x.RemoveFromColorGroup()
                    except Exception:
                        pass
                elif grupo:
                    x.AssignToColorGroup(grupo)
                if p["tipo"] != "foto":
                    medida = ruidos.get(os.path.normcase(p["item"]["ruta"]))
                    blanda = plano_blando(plan, p, fps)
                    if blanda:
                        info["nitidez_fuerte"] = info.get("nitidez_fuerte", 0) + 1
                    nv = rd.aplicar(x, ruido_n, medida, drx_ruido, blanda=blanda)
                    if nv is not None:
                        niveles_ruido[nv] = niveles_ruido.get(nv, 0) + 1
                    # el grado guardado de UN nodo trae el color del clip donde se capturo (con los dos nodos de
                    # drx_nodos solo va su reduccion de ruido: nada que limpiar)
                    if nv == "davinci" and not IGUALAR and rd.nodo_color(x) == 1:
                        x.SetCDL({"NodeIndex": "1", "Slope": "1.0 1.0 1.0", "Offset": "0.0 0.0 0.0",
                                  "Power": "1.0 1.0 1.0", "Saturation": "1.0"})
                    if IGUALAR and nv != "persona":     # (1.9.39) su grado de dos nodos: su color no se toca
                        cdl = cdl_para(p, objetivos.get((p.get("momento") or p["item"].get("momento")), 0.42), sat_evento,
                                       fps)
                        if cdl and id(p) in vigilados_cdl:
                            # (1.8.1) medido con forma de onda / vectorscopio: si estropeaba el plano, va suavizado
                            cdl, fallas, _t = vigilados_cdl[id(p)]
                            for f_ in fallas:
                                vigilados[f_] = vigilados.get(f_, 0) + 1
                            if fallas:
                                vigilados["suavizados"] = vigilados.get("suavizados", 0) + 1
                        if cdl:                  # (1.9.39) en el nodo «2 COLOR» (el 1 es el del ruido); (2-dic) o en
                            cdl = dict(cdl, NodeIndex=str(rd.nodo_color(x)))     # el «3 COLOR» de la persona
                        if cdl and x.SetCDL(cdl):
                            info["igualados"] = info.get("igualados", 0) + 1
                        if NODO3 and rd.nodo_color(x) == 3:
                            # (2-dic) y el DCTL de la receta (verdes, piel cuidada, contraste, luces protegidas)
                            if "dctl_nodo3" not in info:
                                info["dctl_nodo3"] = rd.asegurar_dctl_nodo3(
                                    resolve.GetProjectManager().GetCurrentProject())
                            x.GetNodeGraph().SetLUT(3, info["dctl_nodo3"])
            except Exception:
                pass
        if grupo:
            preparar_grupo(grupo, ver)
        if guardia is not None:
            print("   color medido plano por plano (forma de onda y vectorscopio): %d planos, %d con la corrección "
                  "suavizada%s." % (len(img_planos), vigilados.get("suavizados", 0), (" (" + ", ".join(
                      "%s %d" % (k, v) for k, v in sorted(vigilados.items()) if k != "suavizados") + ")")
                                     if vigilados.get("suavizados") else ""))
        info["ruido"] = rd.resumen(niveles_ruido)
        info["camara_lenta"] = sum(1 for p, _ in puestos if p.get("lento_ok") and not p.get("conformado"))
        info["fotos_relleno"] = sum(1 for p, _ in puestos if p.get("relleno"))
        if not VERTICAL:                                # lo vertical, entero y con los lados llenos
            info["verticales_enteros"] = vestir_verticales(puestos)
        fase("estabilizando las tomas que tiemblan")
        info["estabilizados"] = estabilizar(puestos, fps)
        if VERTICAL:                                    # (1.9.1) lo horizontal en 9:16: la franja de lo importante
            try:
                info["horizontales_9_16"] = adaptar_vertical(puestos, fps, items)
            except Exception as ex:
                aviso("%s: no se pudo encuadrar lo horizontal en 9:16 (%s); queda al centro." % (nombre, ex))
        fase("intro, acercamientos y transiciones")
        if INTRO_CLIP:                                  # (9-dic) intro de composición: un clip hecho con las 8 fotos
            fase("haciendo la intro con las fotos")
            try:                                        # (9-dic) su caption de apertura: el nombre o el título del
                txt_i = _modulo("intro_fotos").texto_apertura(   # tipo de evento, como el TEXTO NOMBRE
                    NOMBRE_XV or (perfil.get("titulo") or "").replace("{nombre}", "").replace("{anio}", str(f.year)),
                    FRASE, (perfil.get("frase") or "").replace("{nombre}", NOMBRE_XV).replace(
                        "{fecha}", "").replace("{anio}", str(f.year)), f.year)
            except Exception:
                txt_i = None
            info["intro_clip"] = hacer_intro_clip(puestos, fps, txt_i)
            if info["intro_clip"] and txt_i and os.environ.get("TRAILER_INTRO_TEXTO") != "0":
                info["intro_titulo"] = txt_i[0]          # (12-dic) para no repetirlo en el título grande
            if not info["intro_clip"]:
                info["intro_zoom"] = zoom_rapido(puestos, "zoom")
        if INTRO_FUSION:                                # (1.9.0) la intro «Zoom» (Continuo): cada foto se aleja parejo
            info["intro_zoom"] = zoom_rapido(puestos)   # (1.9.28) y las de Destello y B/N, su comp por foto
        if ENFOQUE_CINE:
            info["enfoque_cine"] = enfoque_cine(puestos)
        info["acercados"] = acercar(puestos)
        if USAR_VIDEOS_VERTICALES and not VERTICAL:     # en 9:16 los verticales ya entran enteros
            info["reencuadrados"] = reencuadrar(project, puestos)
        info["transiciones"] = transiciones(tl, pv, zonas, ver, puestos)
        con_cancion = False
        if ver["seg"] <= 90:
            try:
                con_cancion = bool(_modulo("musica_propia").cancion_1min())
                if con_cancion:
                    info["final_negro"] = final_a_negro(tl, pv, fps)
            except Exception as ex:
                aviso("%s: no se pudo poner el fundido a negro del final (%s)" % (nombre, ex))
        if ver["seg"] < LARGO_DESDE_SEG and not con_cancion:    # (3-dic) el de 3 min (y el de 1 sin su canción)
            try:                                                  # igual: su toma final se funde a negro
                info["final_negro"] = final_a_negro(tl, pv, fps, int(ver["seg"] * fps), FINAL_NEGRO_CORTO_S)
            except Exception as ex:
                aviso("%s: no se pudo poner el fundido a negro del final (%s)" % (nombre, ex))
        elif ver["seg"] >= LARGO_DESDE_SEG:     # (3-dic) el largo termina en una toma que se funde a negro
            try:
                info["final_negro"] = final_a_negro(tl, pv, fps, int(ver["seg"] * fps), FINAL_NEGRO_LARGO_S)
            except Exception as ex:
                aviso("%s: no se pudo poner el fundido a negro del final (%s)" % (nombre, ex))
        DATOS_PACK.update(nombres=NOMBRE_XV or perfil.get("titulo", "").replace("{nombre}", "").strip(), fecha=f,
                          lugar=(FECHA_LUGAR.split("·")[-1].strip() if "·" in FECHA_LUGAR else FECHA_LUGAR),
                          subtitulo=(perfil.get("frase") or "").replace("{nombre}", NOMBRE_XV).strip())
        fase("poniendo los títulos y textos")
        info["titulos"] = titulos(tl, ver, fps, fecha_txt, perfil, f.year)
        info["textos_plantilla"] = textos_plantilla(tl, perfil, info.get("intro_titulo"))
        if VERTICAL:                                    # los titulos de la plantilla, enteros dentro del 9:16
            try:
                info["titulos_vertical"] = titulos_a_vertical(tl)
            except Exception as ex:
                aviso("%s: no se pudieron ajustar los titulos de la plantilla al formato vertical (%s)" % (nombre, ex))
        try:                                     # (1723) ningun texto menos de lo que se tarda en leer (antes de los velos)
            info["textos_a_tiempo"] = leer_a_tiempo(tl, ver, fps)
        except Exception as ex:
            aviso("%s: no se pudo dar a cada texto su tiempo de lectura (%s)" % (nombre, ex))
        try:
            info["textos_con_halo"] = legibilidad_plantilla(tl)
            info["velos_plantilla"] = velos_plantilla(tl, mp, png, fps, intro_f)
        except Exception as ex:
            aviso("%s: no se pudo dar contraste a los textos de la plantilla (%s)" % (nombre, ex))
        cortes = sorted(x.GetStart() - st for p_, x in puestos if not p_.get("trozo_k"))   # (2015) un trozo no es un corte
        try:                                     # capitulos, frases y gracias
            info["textos_nuevos"] = textos_extra(tl, mp, png, zonas, fps, perfil, ver, cortes,
                                                 [(v["pos"], v["pos"] + int(round((v["fin"] - v["ini"]) * fps)))
                                                  for v in voces_plan or [] if v.get("pos") is not None])
        except Exception as ex:
            aviso("%s: no se pudieron poner los textos nuevos (%s)" % (nombre, ex))
        try:                                     # (1.9.28) ningun texto encima de otro ni pegado al anterior
            info["textos_espaciados"] = espaciar_textos(tl, ver, fps)
        except Exception as ex:
            aviso("%s: no se pudieron espaciar los textos (%s)" % (nombre, ex))
        try:                                     # (1725, 1730, 2105) sin tapar caras, de tamaño legible y con contraste
            info["textos_sitio"] = textos_a_su_sitio(tl, fps)
        except Exception as ex:
            aviso("%s: no se pudieron acomodar los textos (%s)" % (nombre, ex))
        try:                                     # (1.6.0) los titulos de los capitulos para YouTube (capitulos.py)
            _modulo("capitulos").guardar_titulos(
                nombre, " · ".join(x for x in (NOMBRE_XV, FRASE or perfil.get("titulo", "")) if x) or "Inicio",
                {z: (v[0] if isinstance(v, (list, tuple)) and v else str(v))
                 for z, v in (perfil.get("capitulos") or {}).items()})
        except Exception as ex:
            aviso("%s: no se pudieron guardar los capitulos (%s)" % (nombre, ex))
        fase("capítulos listos; whoosh, efectos de sonido y luces")
        # (2-dic, la persona: «en el de 1 y 3 min mejora la música y SFX»; VISTO: 0 whoosh en el de 1 min: los de la
        # plantilla caían donde ELLA cortaba y no dejaban sitio a los de los capítulos de este video) en todos, los de la
        # plantilla después de la intro se quitan y va uno por capítulo, con su pico en el corte
        bsfx = _banco_sfx()
        # (7-dic) en 15/30 el capítulo de la FIESTA ya no empieza en el marcador ACTO FIESTA de la plantilla (el resumen
        # corto y el largo acortado lo corren): la subida + golpe va donde ENTRA la fiesta, con su título
        fiesta_z = next((z[1] for z in zonas if z[0] == "FIESTA"), None) if ver["seg"] >= LARGO_DESDE_SEG else None
        info["whoosh"] = whooshes(tl, mp, zonas, fps, whoosh, True, fiesta_z=fiesta_z,
                                  extra=[c for k, c in sorted((propios or {}).items())
                                         if re.search(r"whoosh|woosh|swoosh|transici", k, re.I)],
                                  banco=bsfx, carpeta_banco=_carpeta_banco(mp, root) if bsfx else None)
        # (1.8.0, auditoria) donde va la voz original (pastor, brindis): los SFX no la tapan
        tramos_voz = [(v["pos"], v["pos"] + int(round((v["fin"] - v["ini"]) * fps)))
                      for v in voces_plan or [] if v.get("pos") is not None]
        try:                                     # SFX segun el momento (campanas en la iglesia, vitores en la fiesta)
            info["sfx"] = _modulo("sfx").sonorizar(tl, mp, lambda k: buscar_clip(root, k),
                                                   [(n, a, b) for n, a, b, _ in zonas], fps, cortes, print,
                                                   evitar=tramos_voz)
        except Exception as ex:
            aviso("%s: no se pudieron colocar los SFX (%s)" % (nombre, ex))
        try:                                     # los momentos fuertes: subida y golpe a la fiesta, destellos, clics
            ini_fotos, pos_f = [], 0
            for p in intro:
                ini_fotos.append(pos_f)
                pos_f += p["dur_f"]
            propios_m = propios
            if info.get("intro_clip"):                   # (9-dic) la intro de composición trae su sonido ya mezclado:
                try:                                     # va en vez de la rampa y de los clics por foto
                    c_intro = _modulo("intro_fotos").clip_sfx(mp, carpeta_raiz(mp, root, "EFECTOS"), info["intro_clip"])
                    if c_intro is not None:
                        propios_m = dict(propios or {}, XV_INTRO_FOTOS=c_intro)
                except Exception as ex:
                    aviso("%s: el sonido de la intro no entró (%s); suena la rampa." % (nombre, ex))
            info["momentos"] = _modulo("sfx").momentos(tl, mp, propios_m, fps, ini_fotos, print,
                                                       con_banco=bool(bsfx and bsfx.hay()))
            if propios_m is not propios:
                ini_fotos = []                           # y el diseño sonoro no pone obturadores sobre ella
        except Exception as ex:
            aviso("%s: no se pudieron colocar los momentos (%s)" % (nombre, ex))
        try:                                     # (5-dic, «mejora los SFX, están muy simples») sonidos REALES del banco
            if bsfx is not None and bsfx.hay():
                info["diseno_sonoro"] = _diseno_sonoro(bsfx, tl, mp, root, fps, ver, ini_fotos, tramos_voz,
                                                       info.get("final_negro"), fiesta_z=fiesta_z)
        except Exception as ex:
            aviso("%s: no se pudo poner el diseño sonoro (%s)" % (nombre, ex))
        try:                                     # (17-nov) overlays de luz propios: destello en cada cambio de momento
            efe_ov = carpeta_raiz(mp, root, "EFECTOS")           # y brillos sobre el nombre y la tarjeta final
            dir_ov = next((x for x in efe_ov.GetSubFolderList() or [] if x.GetName() == "OVERLAYS"), None) or \
                mp.AddSubFolder(efe_ov, "OVERLAYS")
            cambios_ov = [z[1] for z in zonas if z[0] in ZONAS][1:]
            ocupar_ov = []
            if INTRO_TIPO in ("destello", "byn"):        # (1.9.28) los destellos de esa intro, sobre sus fotos
                ini_intro = [x.GetStart() - tl.GetStartFrame() for p, x in puestos if p.get("intro")]
                if ini_intro and _modulo("overlays").intro(resolve, tl, mp, dir_ov, INTRO_TIPO, VERTICAL,
                                                           min(ini_intro), print):
                    info["intro_destellos"] = True
                    ocupar_ov.append((min(ini_intro), min(ini_intro) + 48))
            elif info.get("intro_clip"):                 # (9-dic) la intro de composición, encima de sus 8 fotos
                ini_intro = [x.GetStart() - tl.GetStartFrame() for p, x in puestos if p.get("intro")]
                ifo = _modulo("intro_fotos")
                if ini_intro and ifo.poner(resolve, tl, mp, dir_ov, info["intro_clip"], min(ini_intro), print):
                    info["intro_clip_puesta"] = True
                    ocupar_ov.append((min(ini_intro), min(ini_intro) + info["intro_clip"]["cuadros"] + ifo.DESTELLO_F))
                else:
                    aviso("%s: la intro «%s» no se pudo poner en la línea; quedan las fotos solas." % (nombre, INTRO_CLIP))
            if _mejora(362) and cambios_ov:
                # (15-dic, mejora 362 de las 200: «destellos de luz solo en planos oscuros o de noche», en su versión
                # suave: MEDIDO en la boda 14-nov, de día, la luz media de las tomas va de 0,29 a 0,51; quitarlos de todo
                # lo que no es oscuro dejaba sin luces a cualquier evento de día) sobre un plano ya muy claro
                # (LUZ_OVERLAY_MAX) la luz lo quema: ese cambio de capítulo va sin destello
                st_o = tl.GetStartFrame()
                p_de = {x.GetStart() - st_o: p for p, x in puestos}

                def _muy_clara(c):
                    p = p_de.get(c) or next((p_de[k] for k in sorted(p_de) if 0 <= k - c <= int(fps)), None)
                    if not p or p.get("tipo") == "foto":
                        return False
                    col = p["item"].get("color") or []
                    i0 = int(float(p.get("ini") or 0.0) / PASO_CALIDAD)
                    xs = [c_[0] for c_ in col[i0:i0 + max(1, int(p["dur_f"] / float(fps) / PASO_CALIDAD))] if c_]
                    return bool(xs) and sum(xs) / len(xs) >= LUZ_OVERLAY_MAX
                claras = [c for c in cambios_ov if _muy_clara(c)]
                if claras:
                    cambios_ov = [c for c in cambios_ov if c not in claras]
                    print("%s: %d cambios de capítulo sin destello de luz (el plano ya es muy claro)." % (nombre, len(claras)))
            info["overlays"] = _modulo("overlays").poner(resolve, tl, mp, dir_ov, fps, TIPO_EVENTO, VERTICAL,
                                                         cambios_ov, print, ocupar=ocupar_ov)
            pk = _packs()
            if pk is not None and pk.instalado() and not VERTICAL:
                # (1.9.39, «aprovecha los efectos de mWedding») la primera toma de cada capitulo, con una luz del pack
                st_ = tl.GetStartFrame()
                v1 = {x.GetStart() - st_: x for x in tl.GetItemListInTrack("video", 1) or [] if x.GetMediaPoolItem()}
                n_luz = 0
                for c in cambios_ov:
                    x = v1.get(c) or next((v1[k] for k in sorted(v1) if 0 <= k - c <= int(fps)), None)
                    try:                         # la toma con la intro del pack no lleva otra luz (la reemplaza)
                        ya = bool(x.GetEffects("fusion")) if x is not None else False
                    except Exception:
                        ya = False
                    if x is not None and not ya and pk.efecto(resolve, x, pk.efecto_de("luz")):
                        n_luz += 1
                if n_luz:
                    print("Efectos del pack: %d luces al empezar los capítulos." % n_luz)
            mp.SetCurrentFolder(dir_tl)
        except Exception as ex:
            aviso("%s: no se pudieron poner los overlays de luz (%s)" % (nombre, ex))
        amb_mod = None
        try:                                     # (17-nov) los gritos, aplausos y risas DE VERDAD de ese plano, bajo la musica
            amb_mod = _modulo("ambiente")
            info["ambiente"] = amb_mod.poner(tl, mp, pool, puestos, fps, print, evitar=tramos_voz,
                                             # (2-dic, «solo voz si es una prédica, no conversaciones»: el
                                             # fotógrafo guiando sonaba en el maquillaje) sin la charla
                                             con_habla=False)
        except Exception as ex:
            aviso("%s: no se pudo poner el ambiente real (%s)" % (nombre, ex))
        try:                                     # (18-nov) SFX de emocion donde la IA vio el beso, el pastel, los anillos...
            info["emocion"] = _modulo("sfx").emocion(tl, mp, lambda k: buscar_clip(root, k), puestos, fps,
                                                     propios, print, evitar=tramos_voz)
        except Exception as ex:
            aviso("%s: no se pudieron poner los SFX de emoción (%s)" % (nombre, ex))
        fase("el nombre detrás de la persona")
        try:                                     # (17-nov) el nombre DETRAS de la persona (recorte local, sin Mascara
            pd_mod = _modulo("persona_delante")  # Magica): solo si tapa una parte de las letras; en 9:16 aun no
            if pd_mod.activo() and not VERTICAL:
                efe_pd = carpeta_raiz(mp, root, "EFECTOS")
                dir_pd = next((x for x in efe_pd.GetSubFolderList() or [] if x.GetName() == "RECORTES"), None) or \
                    mp.AddSubFolder(efe_pd, "RECORTES")
                info["texto_detras"] = pd_mod.aplicar(resolve, project, tl, mp, dir_pd, print)
                mp.SetCurrentFolder(dir_tl)
                if resolve.GetCurrentPage() != "edit":       # el render del tramo deja a DaVinci en Entrega
                    resolve.OpenPage("edit")
                    time.sleep(1.0)
                project.SetCurrentTimeline(tl)
        except Exception as ex:
            aviso("%s: no se pudo poner el texto detrás de la persona (%s)" % (nombre, ex))
        voces = []
        fase("voces y mezcla del sonido")
        try:                                     # la palabra del pastor, brindis y discursos sobre la musica
            voces = poner_voces(tl, mp, pool, voces_plan, fps)
            info["voces"] = ["%s%s %.0f s%s%s «%s»" % ("" if v.get("papel", "historia") == "historia"
                                                      else v["papel"].upper() + " · ", v["tipo"], v["fin"] - v["ini"],
                                                      " (se le ve hablar)" if v.get("sincro") else "",
                                                      " + aplausos reales" if v.get("reaccion_real") else "",
                                                      v["texto"][:60])
                             for _, _, v in voces]
            try:                                 # (1.8.7) un destello suave al terminar las frases que abren y cierran
                info["destellos_voz"] = _modulo("sfx").tras_voces(tl, mp, propios, voces, fps, print)
            except Exception as ex:
                aviso("%s: no se pudieron poner los destellos de la voz (%s)" % (nombre, ex))
        except Exception as ex:
            aviso("%s: no se pudo poner la voz (%s)" % (nombre, ex))
        try:                                     # cruce entre canciones sin hueco de volumen
            info["cruces_musica"] = cruces_de_musica(tl, mp, fps)
        except Exception as ex:
            aviso("%s: no se pudieron suavizar los cruces de musica (%s)" % (nombre, ex))
        try:                                     # (1.8.7) cruces_de_musica puede atrasar la cancion que sigue al
            if _modulo("sfx").brillo_titulo_sin_hueco(tl, mp, propios, fps):     # titulo: el destello, a su sitio
                print("%s: el destello del titulo termina cuando entra la musica (sin silencio)." % nombre)
        except Exception as ex:
            aviso("%s: no se pudo acomodar el destello del titulo (%s)" % (nombre, ex))
        try:                                     # mezcla medida: canciones, SFX y voz a su nivel (LUFS)
            info["mezcla"] = _modulo("mezcla").nivelar(tl, fps, BASE, print)
        except Exception as ex:
            aviso("%s: no se pudo nivelar el sonido (%s)" % (nombre, ex))
        try:                                     # (mejora 2396) los bailes en vivo, sin salto sobre la música de fondo
            n_sh = bajar_shows(tl)
            if n_sh:
                print("%s: %d baile%s en vivo %.0f dB más cerca de la música de fondo (sin salto al entrar)." % (
                    nombre, n_sh, "" if n_sh == 1 else "s", VIVO_SHOW_BAJA_DB))
        except Exception as ex:
            aviso("%s: los bailes en vivo sin acercar a la música (%s)" % (nombre, ex))
        try:                                     # (5-dic) el diseño sonoro, a su distancia de la música ya nivelada
            if _banco_sfx() is not None:
                _banco_sfx().ajustar(tl, fps, print)
        except Exception as ex:
            aviso("%s: no se pudo ajustar el diseño sonoro (%s)" % (nombre, ex))
        try:                                     # (1.9.46) y las voces, medidas por DaVinci ya aisladas (21.2.1)
            _modulo("mezcla").voces_davinci(tl, print)
        except Exception as ex:
            aviso("%s: DaVinci no midió las voces (%s)" % (nombre, ex))
        try:                                     # la musica baja debajo de cada voz
            natural = [(x, y, None) for x, y in (amb_mod.ULTIMOS.get("habla") if amb_mod else None) or []]
            todos = list(voces) + natural
            en_vivo = [t for t in todos if isinstance(t[2], dict) and t[2].get("papel") == "vivo"]
            info["musica_bajada"] = bajar_musica(tl, mp, [t for t in todos if t not in en_vivo], fps)
            if en_vivo:                          # (1.9.34) bajo un momento en vivo se oye el evento, no la cancion
                info["musica_bajada"] += bajar_musica(tl, mp, en_vivo, fps, MUSICA_EN_VIVO)
        except Exception as ex:
            aviso("%s: no se pudo bajar la musica bajo la voz (%s)" % (nombre, ex))

        # (mejoras 2025-2027, 16-dic, la persona: «más ordenado… una estructura de video más profesional») pistas con
        # nombre, marcadores de capítulo donde quedó cada uno y la toma en vivo enlazada con su sonido (orden_linea.py)
        try:
            fase("ordenando la línea: pistas, capítulos y tomas en vivo")
            extra_m = []
            if ver.get("fiesta_f"):
                extra_m.append((int(ver["fiesta_f"]), "FINAL DE BAILE" if ver.get("fiesta_modo") == "baile"
                                else "FINAL TIERNO", "Desde aquí, el final de la fiesta y su música."))
            if ver.get("cierre_f"):
                extra_m.append((int(ver["cierre_f"]), "CIERRE", "Una romántica del estilo hasta el final (mejora 2021)."))
            try:
                zonas_m = list(zonas_v)
            except NameError:
                zonas_m = None
            _modulo("orden_linea").ordenar(tl, fps, zonas_m, extra_m, None, print)
        except Exception as ex:
            aviso("%s: no se pudo ordenar la línea (%s)" % (nombre, ex))

        fase("dejando el render en cola y la plantilla editable")
        total_f = int(ver["seg"] * fps)
        if ver.get("seg_plantilla"):             # (3-dic) acortado: lo de la plantilla que quedó después del final, fuera
            quitados = 0
            for tipo_p in ("video", "audio", "subtitle"):
                for t_p in range(1, (tl.GetTrackCount(tipo_p) or 0) + 1):
                    tarde = [x for x in tl.GetItemListInTrack(tipo_p, t_p) or [] if x.GetStart() >= st + total_f]
                    if tarde:
                        try:
                            tl.SetTrackLock(tipo_p, t_p, False)
                            if tl.DeleteClips(tarde, False):
                                quitados += len(tarde)
                        except Exception:
                            pass
            print("%s: acortado a %s; %d clips de la plantilla después del final, quitados." % (
                nombre, _min_seg(ver["seg"]), quitados))
        tl.SetMarkInOut(st, st + total_f - 1, "all")
        if ENCOLAR_RENDER:
            try:
                os.makedirs(salida, exist_ok=True)
                for job in project.GetRenderJobList() or []:
                    if job.get("TimelineName") == nombre:
                        project.DeleteRenderJob(job.get("JobId"))
                ajustes = {"SelectAllFrames": False, "MarkIn": st, "MarkOut": st + total_f - 1,
                           "TargetDir": salida, "CustomName": rutas.nombre_entrega(nombre)}   # (1.9.41) «TRAILER FINAL ANA»
                if tam_v:                        # el archivo sale en 9:16, del tamano de la linea
                    ajustes.update({"FormatWidth": tam_v[0], "FormatHeight": tam_v[1]})
                # (1.9.3, Ajustes > «Entregar en 4K», MEDIDO: el mismo tiempo de render, 6,7 veces el peso y mas
                # detalle en una pantalla 4K; DaVinci re-muestrea desde el original) el doble de cada lado
                k4 = False
                try:
                    import motor as _motor
                    k4 = bool(_motor.leer_estado().get("entrega_4k"))
                except Exception:
                    pass
                if k4:
                    w0, h0 = (tam_v[0], tam_v[1]) if tam_v else (1920, 1080)
                    ajustes.update({"FormatWidth": w0 * 2, "FormatHeight": h0 * 2})
                # (1.9.28) el preajuste de entrega (H.265 Main10, 25 Mb/s VBR; entrega/preajuste.py) ANTES de los
                # ajustes de esta linea: VideoQuality por la API no funciona en DaVinci 21.2
                info["preajuste"] = _modulo("preajuste").poner(resolve, project, k4, aviso)
                project.SetRenderSettings(ajustes)
                # (30-nov, la persona: «se ve de muy baja calidad, exporta a la máxima calidad y nitidez sin que pese
                # o que sea tardado») MEDIDO con NVENC H.265 1080p en una toma de la ceremonia: la calidad automatica
                # salia a 9,5 Mb/s (SSIM 0,954); a 18 Mb/s 0,970 con el mismo tiempo de render y 1,9 veces el peso.
                # Aparte: si DaVinci no la acepta (otro codificador), el render sigue con la de siempre
                info["render_en_cola"] = bool(project.AddRenderJob())
                if tam_v or k4:                  # la pagina Entrega vuelve al tamano horizontal de siempre
                    project.SetRenderSettings({"FormatWidth": 1920, "FormatHeight": 1080})
            except Exception as ex:
                aviso("%s: no se pudo encolar el render (%s)" % (nombre, ex))
        if _mejora(335) and ver.get("compases_f"):
            # (15-dic, mejora 335 de las 200, APAGADA de fábrica: «cientos de marcadores pueden estorbar al retocar») un
            # marcador azul en cada compás de la música: para retocar a mano cortando en el tiempo fuerte
            try:
                n_m = sum(1 for f in ver["compases_f"] if tl.AddMarker(int(f), "Sky", "COMPÁS", "", 1))
                print("%s: %d marcadores de compás en la línea." % (nombre, n_m))
            except Exception as ex:
                aviso("%s: no se pudieron marcar los compases (%s)" % (nombre, ex))
        if EDITABLE:                             # la plantilla de DaVinci de este video: EVENTO TERMINADO/PLANTILLAS DE LOS VIDEOS
            try:
                carpeta_ed = rutas.plantillas_evento(evento)
                os.makedirs(carpeta_ed, exist_ok=True)
                ruta_ed = os.path.join(carpeta_ed, rutas.nombre_video(nombre) + ".drt")
                info["editable"] = ruta_ed if tl.Export(ruta_ed, resolve.EXPORT_DRT) else None
            except Exception as ex:
                aviso("%s: no se pudo guardar la plantilla editable (%s)" % (nombre, ex))
        try:                                     # (5-dic) para verla con doble clic antes del render
            import vista_previa
            vista_previa.anotar(tl, nombre, print)
        except Exception:
            pass
        print("%s lista: %d clips, %d igualados en color, %d transiciones, %d titulos + %d textos nuevos, %d whoosh, "
              "%d SFX por momento, %d sonidos nivelados, %d en camara lenta, %d estabilizados, %d voces" % (
                  nombre, len(puestos), info.get("igualados", 0), info["transiciones"], info["titulos"],
                  info.get("textos_nuevos", 0), info["whoosh"], len(info.get("sfx") or []), info.get("mezcla", 0),
                  info.get("camara_lenta", 0), info.get("estabilizados", 0), len(info.get("voces") or [])))
        for v in info.get("voces") or []:
            print("   voz: %s" % v)
        if info.get("ruido"):
            print("   ruido quitado segun cada toma: %s" % info["ruido"])
        if info.get("nitidez_fuerte") and rd.nitidez_activa():
            print("   nitidez fuerte en %d planos un poco blandos (los demas, la media)" % info["nitidez_fuerte"])
        fase("guardando el proyecto")
        if _motor_c is not None and not DRY_RUN:     # (2-dic) guardada en DaVinci y anotada: un corte ya no la pierde
            try:
                _guardar_proyecto(pm)
                _motor_c._anotar_en("versiones", nombre)
            except Exception as ex:
                aviso("%s: no se pudo anotar como lista (%s)" % (nombre, ex))
    _guardar_proyecto(pm)


def _medidas_pelicula():
    """(mejora 2001) La película lleva las medidas por versión del de 15 min (lentos, voces, momentos en vivo, mensajes,
    rampas, separación de textos...) salvo las que tenga propias; BLOQUE_FOTOS no: va sin fotos."""
    for d in (RAMPAS_POR_VERSION, LENTOS, LENTO_NATURAL, VOCES, VOZ_DEFECTO, VOZ_LARGO, SUJETO_MAX, AMBIENTES, EN_VIVO,
              EN_VIVO_MUDA, MENSAJES, LOOK_REC709, VOZ_MINIMO, SEPARACION_TEXTOS_S):
        if PELICULA_COMO in d:
            d.setdefault(PELICULA, d[PELICULA_COMO])


_medidas_pelicula()


def _medidas_45():
    """(mejora 2390) El de 45 min lleva las medidas por versión del de 30: las que cuentan cosas (voces, lentos, rampas,
    momentos en vivo, fotos por bloque, mensajes), × LARGO_45_X; las demás, iguales."""
    x = LARGO_45_X
    for d in (RAMPAS_POR_VERSION, LENTOS, VOCES, BLOQUE_FOTOS, VOZ_MINIMO, AMBIENTES):
        if LARGO_45_COMO in d:
            d.setdefault(LARGO_45, int(round(d[LARGO_45_COMO] * x)))
    for d in (LENTO_NATURAL, VOZ_DEFECTO, VOZ_LARGO, SUJETO_MAX, LOOK_REC709, SEPARACION_TEXTOS_S):
        if LARGO_45_COMO in d:
            d.setdefault(LARGO_45, d[LARGO_45_COMO])
    if LARGO_45_COMO in EN_VIVO:
        mn, mx, parte, n = EN_VIVO[LARGO_45_COMO]
        EN_VIVO.setdefault(LARGO_45, (mn, mx, parte, int(round(n * x))))
    if LARGO_45_COMO in EN_VIVO_MUDA:
        EN_VIVO_MUDA.setdefault(LARGO_45, (EN_VIVO_MUDA[LARGO_45_COMO][0], int(round(EN_VIVO_MUDA[LARGO_45_COMO][1] * x))))
    if LARGO_45_COMO in MENSAJES:
        MENSAJES.setdefault(LARGO_45, (int(round(MENSAJES[LARGO_45_COMO][0] * x)), MENSAJES[LARGO_45_COMO][1]))


_medidas_45()
if not globals().get("SOLO_DEFINIR"):     # (18-nov) receta.tramos_fuera usa las cuentas (Planificador.vista) sin armar nada
    if not DRY_RUN:
        import threading as _th_fases
        _th_fases.Thread(target=_vigilar_fases, daemon=True, name="fases").start()
    try:
        main()
    finally:
        fase("")                              # el ultimo paso anotado y el hilo se calla
        _FASE["fin"] = True
result = reporte

# -*- coding: utf-8 -*-
"""mejoras.py - Un interruptor por mejora (8-dic-2026, las «100 mejoras de análisis y rapidez», la 100).

La persona: «aplica todo». Cada mejora de velocidad o de análisis que cambia lo que el programa hace lleva aquí su
número, para poder volver atrás si en un evento real sale peor, sin tocar el código:

    TRAILER_MEJORA_<n>=0   la apaga (o =1 la enciende) en esa corrida
    DATOS/mejoras.json     {"9": false, ...} la deja así en ese equipo (lo que no esté, como viene de fábrica)

`mejoras.activa(9)` lo dice. Es liviano a propósito (lo importa la ventana): nada de numpy ni de IA.
La lista entera, con lo que hace cada una y cómo quedó medida: PROGRAMA/docs/100_MEJORAS_ANALISIS_Y_RAPIDEZ.md.
"""
import json
import os

# número: (nombre corto, encendida de fábrica, qué cambia)
TABLA = {}


def registrar(n, nombre, de_fabrica, que):
    TABLA[int(n)] = (nombre, bool(de_fabrica), que)


_guardado = None


def _del_equipo():
    """Lo que la persona dejó en DATOS/mejoras.json (se lee una vez)."""
    global _guardado
    if _guardado is None:
        _guardado = {}
        try:
            import rutas
            ruta = os.path.join(rutas.DATOS, "mejoras.json")
            if os.path.isfile(ruta):
                with open(ruta, encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict):
                    _guardado = {str(k): bool(v) for k, v in d.items()}
        except Exception:
            _guardado = {}
    return _guardado


_LLAVES = {}                    # {n: la clave de su variable tal como la guarda os.environ}
_ENTORNO = getattr(os.environ, "_data", None)


def _variable(n):
    """«0», «1»… de TRAILER_MEJORA_n, o None. (24-dic, MEDIDO: un plan vertical pregunta 1,3 millones de veces si algo está
    encendido, y armar el nombre y codificarlo cada vez era lo que costaba) la clave se arma una vez; el valor, siempre fresco."""
    try:
        k = _LLAVES.get(n)
        if k is None:
            k = _LLAVES[n] = os.environ.encodekey("TRAILER_MEJORA_%d" % n)
        v = _ENTORNO.get(k)
        return v if v is None or isinstance(v, str) else os.environ.decodevalue(v)
    except Exception:
        return os.environ.get("TRAILER_MEJORA_%d" % n)


def activa(n):
    """True si la mejora n va encendida: la variable manda, luego lo guardado en el equipo, luego la fábrica."""
    n = int(n)
    v = _variable(n)
    if v in ("0", "1"):
        return v == "1"
    g = _del_equipo()
    if str(n) in g:
        return g[str(n)]
    return TABLA.get(n, ("", True, ""))[1]


def resumen():
    """[(n, nombre, encendida, de fábrica, qué)] para el registro y para la herramienta de pruebas."""
    return [(n, t[0], activa(n), t[1], t[2]) for n, t in sorted(TABLA.items())]


def apagadas():
    """«9 (cuadros escogidos), 84 (ruido solo donde hay)» de las que NO van como de fábrica, o ''."""
    return ", ".join("%d (%s)" % (n, nom) for n, nom, on, fab, _ in resumen() if on != fab)


# --- las que cambian lo que se hace (las demás de la lista son herramientas, avisos o arreglos sin vuelta atrás) ---
registrar(1, "menos cuadros en tomas cortas", True,
          "el pase de detalle de la 12B mira 4 cuadros en tomas de menos de 3 s y 5 en las de menos de 5 s (antes 6)")
registrar(2, "no gastar a la 12B en lo ya malo", False,
          "la toma que las medidas dan por mala de punta a punta no pasa por el pase de detalle (la persona pidió que "
          "la 12B mire todo: apagada de fábrica)")
registrar(4, "respuesta más corta", True, "«que_pasa» de 8 a 13 palabras (antes 10 a 18): escribir es lo que más tarda")
registrar(5, "lotes por peso en la IA grande", True,
          "el servidor de la 12B junta hasta 12 preguntas cortas (un cuadro) en una pasada; las largas, las que quepan")
registrar(11, "primero las tomas que el video va a querer", True, "el pase de detalle mira antes lo no descartado y lo más bonito")
registrar(8, "detalle solo donde hay duda", False,
          "las tomas firmes y cortas ya vistas por la primera vista no pasan por el detalle (la persona pidió mirar "
          "cada toma: apagada de fábrica)")
registrar(9, "un cuadro por vista distinta", False,
          "del medio de la toma el detalle mira un cuadro por vista distinta (huellas de cada medio segundo). MEDIDO "
          "en la boda del 27-nov: 28 cuadros menos de 1 362 (2 %): no vale el riesgo, apagada de fábrica")
registrar(3, "menos casillas por imagen en el detalle", False,
          "TRAILER_DETALLE_CASILLAS=140. MEDIDO: 10 % más rápido pero el veredicto coincide en 16 de 20 en vez de 19")
registrar(17, "respuesta de un cuadro en una línea", False,
          "en la revisión cuadro por cuadro la IA grande contesta 8 valores en una línea en vez de un JSON (4 veces "
          "menos palabras que escribir). MEDIDO: 3 veces más rápida pero pierde etiquetas de momentos en 1 de cada 6 "
          "cuadros")
registrar(19, "campos cerrados: acción, posa, mejor segundo, quién habla", True,
          "la 12B contesta además qué hacen (bailan/posan/comen/hablan…), si posan, el mejor segundo y si alguien habla")
registrar(27, "segunda pregunta solo cuando duda", True,
          "si el detalle de la 12B se contradice (buena con la mitad de los cuadros mal, mala con casi todos bien), "
          "deja sin decir veredicto, papel o quién, o «qué pasa» es vago, se pregunta otra vez con otros cuadros del "
          "medio y se queda la respuesta que convence (vision_ia.duda, _mejor_de_dos)")
registrar(44, "emoción con más de un cuadro", True,
          "la emoción de las caras de cada 2 s pasa por una mediana de 3 al armar: una mueca suelta no cuenta como "
          "risa (build_trailers.emo_suave, sobre lo ya analizado)")
registrar(28, "contexto de las tomas vecinas", True, "la pregunta del detalle dice qué eran la toma anterior y la siguiente")
registrar(31, "tope de discursos en la fiesta corta", True,
          "en 1 y 3 min los discursos de la fiesta (la IA dice «hablan») llenan como mucho el 20 % de la fiesta")
registrar(63, "tomas de medio segundo fuera", True, "un video de 0,5 s o menos queda fuera con su porqué y no gasta la IA")
registrar(73, "Speed Warp solo si faltan cuadros", True,
          "en las plantillas, la cámara lenta de una toma de 48 c/s o más usa sus cuadros reales (sin Speed Warp)")
registrar(85, "Render: los cortos primero y los largos al final", True,
          "Dos órdenes de render: primero los videos de menos de 10 min y después los largos (renderizar.LARGO_CUADROS). "
          "VISTO el 8-dic: 5 cortos tardaron 12 min después del de 15 min (solos ~4,5).")
registrar(6, "la IA grande en GGUF con llama.cpp", True,
          "si DATOS/ia tiene el modelo en GGUF (gguf/gemma_12b_qat) y el motor (llama_cpp/<versión>/llama-server.exe), "
          "la IA grande va por analisis/servidor_llama.py en vez de bitsandbytes (vision_ia.gemma_gguf). MEDIDO "
          "(banco_ia, 8-dic): de principio a fin 17,6 -> 10,2-11,1 s por toma, cuadro por cuadro 3,15 -> 2,79 s; "
          "coincide con la de antes en 15 de 20 veredictos (da por buenas tomas que la otra daba por desenfocadas: en "
          "las 3 miradas a ojo, estaban bien). Sin esos archivos no cambia nada.")
registrar(101, "Revisión antes del render: no volver a pedir un video ya visto bien", True,
          "un video que DaVinci ya enseñó con imagen no se le pide otra vez (ni en otra línea ni al rearmar): "
          "revision_previa._vistos, datos/analisis/revision_previa_vistos.json. MEDIDO antes: 174 s por 5 líneas.")
registrar(102, "El plan de las plantillas a la vez que DaVinci abre y arma lo demás", True,
          "motor._plan_a_la_vez lanza plan_adelantado en su proceso al empezar el armado; lo medido (temblor) queda "
          "guardado y las plantillas solo se ponen. MEDIDO antes: 117 s de temblor en Horizontal 1 y 2.")
registrar(103, "Plantillas: sin repetir el plan previo en el armado", True,
          "la primera plantilla de cada formato ya no planea otra vez los 4 videos del programa (15 s cada vez) solo "
          "para saber el plano final: lo deja el plan adelantado de ese mismo armado (armar_ref._planes_de, "
          "datos/analisis/plan_previo_final.json con la ficha del armado). Sin el plan adelantado (102) no cambia nada.")
registrar(104, "IA en GGUF: la pregunta fija de cada cuadro, antes de la imagen", True,
          "el motor recuerda el texto (siempre el mismo) y solo lee la imagen: 1,29 → 1,09 s por cuadro, mismos "
          "aciertos contra la referencia (68-69 de 80; antes 67). Solo cuadro por cuadro: en la toma entera no ayuda.")

# (14-dic) «Aplica todo» sobre la lista de 200 (docs/200_MEJORAS_ANALIZAR_EDITAR_ARMAR.md): el número es 200 + el de la lista
registrar(212, "Horas imposibles: una toma lejos de todo lo demás queda «dudosa»", True,
          "una toma de video con menos de 3 archivos a una hora de ella mientras su cámara tiene 3 o más dentro del día "
          "se ubica por lo que se ve (analizar_material._horas_sueltas). VISTO: dos tomas con la hora UTC, 18:39 y 19:28.")
registrar(216, "Copias de una foto: queda la de más calidad", True,
          "la misma foto en dos archivos (misma hora al segundo, dHash a 2 o menos, mismas medidas) deja la del archivo "
          "más grande (Planificador._sin_repetidas, _copia_foto). VISTO: FINAL 8 MB y FINAL\\export 2,4 MB.")
registrar(290, "Carpeta FAVORITAS: lo de ahí entra antes", True,
          "las tomas y fotos dentro de una carpeta «FAVORITAS», «FAVORITOS» o «MEJORES» suben en el puntaje de cada "
          "tramo y entran primero en la intro de fotos (build_trailers._favorita).")
registrar(291, "Carpeta NO USAR: lo de ahí no entra", True,
          "las carpetas «NO USAR», «DESCARTES» y parecidas dentro del material no se leen (analizar_material._no_usar).")
registrar(305, "Decoración en Iglesia y Fiesta: menos sitio", True,
          "las tomas de decoración (sin gente) en IGLESIA y FIESTA cuentan con el 35 % de su sitio (Planificador._cap_deco).")
registrar(344, "Lo de la apertura pesa menos en su capítulo", True,
          "una toma usada en la APERTURA de 1 y 3 min pesa el 35 % en el resto del video (PESO_EN_APERTURA).")
registrar(391, "Revisión final con la vista ligera si la IA grande no cabe", True,
          "con DaVinci llenando la tarjeta, los cuadros del video final los mira la vista ligera (CLIP + caras): solo "
          "avisa de lo que decide segura (de cabeza, techo, piso) y confirmado en otro cuadro (revision_ia._con_vista_ligera).")
registrar(217, "Copias de una foto: gana la retocada", True,
          "entre dos copias de la misma foto gana la que pasó por un programa de retoque (EXIF «Software»: Lightroom, "
          "Photoshop, DxO...) y luego la más grande (build_trailers._retocada, _calidad_copia).")
registrar(223, "Intro: 8 fotos distintas entre sí", True,
          "dos fotos de la intro que CLIP ve casi iguales (0,92 o más): la segunda se cambia por la más cercana en la "
          "hora que no se parezca a ninguna (Planificador._intro_variada). Las favoritas no se cambian.")
registrar(227, "Capturas y fotos de WhatsApp fuera", True,
          "una foto sin cámara en el EXIF y de menos de 2 MP queda fuera con su porqué (build_trailers._foto_de_redes).")
registrar(228, "La misma foto en dos tamaños: la grande", True,
          "la copia para redes (otro tamaño, la misma forma) cuenta como copia y queda la de más píxeles.")
registrar(230, "Las estrellas de la persona mandan", True,
          "XMP Rating de Lightroom, Bridge o el Explorador (en la foto o en su .xmp): 4-5 = favorita, -1 = fuera. Las que "
          "escribe el propio programa (metadatos.py, trailer:estrellas) no cuentan (build_trailers._estrellas).")
registrar(243, "La misma toma seguida se aparta", True,
          "dos trozos movibles de la misma toma seguidos se separan si hay con qué (apartar_iguales). MEDIDO en la boda "
          "14-nov: el de 15 min pasó de 92 a 97 (la 087 dos veces seguida en el resumen).")
registrar(248, "Sin ida y vuelta A-B-A de la misma toma", True,
          "la misma toma a dos planos de distancia se aparta si hay con qué (VISTO: 081-076-081 en el de 3 min).")
registrar(294, "La festejada en cada capítulo", True,
          "en un capítulo de gente donde sus tomas pesan menos del 30 %, suben hasta ese 30 % (como mucho x2).")
registrar(351, "No más de 3 cámaras lentas seguidas", True,
          "de una racha más larga, el de menos emoción vuelve a velocidad real (MEDIDO: el de 15 min tenía 5 seguidas).")
registrar(401, "Vertical: lo horizontal no queda «flojo» por su forma", True,
          "el peso de lo horizontal en 9:16 (0,6 / 0,3) sigue eligiendo lo vertical primero, pero ya no baja la nota de "
          "calidad contra el umbral de un plano bueno (build_trailers.umbral_plano): sin él, el 1 min vertical de una "
          "boda sin tomas verticales repetía 14 planos con tomas buenas sin usar.")
registrar(402, "Los cortes largos, a las tomas con tramos largos", True,
          "al repartir los planos de un capítulo, el corte más largo va a la toma con el tramo libre más largo: antes "
          "tocaban al azar y un corte de 4 s en una toma con tramos de 3,5 s no cabía y se repetía otra toma.")
registrar(403, "«Repiten video» solo cuando se repite de verdad", True,
          "otra parte sin usar de una toma que ya salió una vez (la regla deja 2 por toma) va como nota; el AVISO «planos "
          "repiten video ya usado» queda para el último recurso, cuando sí se repite.")
registrar(347, "El 1 y el 3 min, con otros trozos", True,
          "lo que salió en una versión corta (1 o 3 min) pesa menos en la otra: la misma toma puede salir, con otra parte "
          "(en la boda 14-nov 20 de los 35 planos del 1 min eran el mismo trozo en el 3 min).")
registrar(320, "La nota del plan dice qué pasos del día faltan", True,
          "«pasos del día que el material tiene y no salen: beso, pastel» (lo que CLIP vio en 3 archivos o más) y «no "
          "salen los papás ni los padrinos» si hay tomas de ellos (nota_plan.claves_en_material).")
registrar(399, "Al rearmar, qué cambió respecto al armado anterior", True,
          "cada línea se compara con su último armado: «12 de 35 planos iguales; entran 023, 041; salen 016» "
          "(nota_plan.cambios; se guarda en DATOS/analisis/planes_anteriores).")
registrar(404, "El plano de un paso del día, sobre ese instante", True,
          "si una toma tiene un paso del día seguro (el beso, los anillos, el pastel: CLIP 0,85 o más, en su momento) que "
          "el capítulo aún no enseña, su plano va sobre ese instante (antes el beso de la 081 estaba en el segundo 2 y el "
          "plano salía del 10).")
registrar(394, "El render dura lo que su línea", True,
          "al salir cada video del render se compara lo que dura con su línea en DaVinci (MarkIn-MarkOut del trabajo): si "
          "falta o sobra más de medio segundo lo avisa («el render salió cortado», masterizar.revisar_duracion).")
registrar(405, "Sin marcador de «al revés» si el archivo está derecho", True,
          "si el video terminado parece boca abajo pero el archivo está derecho y DaVinci no lo gira, no puede salir al "
          "revés: se quita el marcador morado y lo dice (antes quedaba «revísalo» con un cuadro derecho).")
registrar(328, "Cámara lenta donde la música baja", True,
          "con la energía de cada parte de la canción (la IA del ritmo): en lo más fuerte (0,8 o más) los planos van a "
          "velocidad real y, entre momentos parecidos, el lento va donde la música está más suave.")
registrar(273, "Aviso de canción con derechos", True,
          "si en un video suena una canción con derechos (las que llevan « - » y su título en el nombre) avisa que en "
          "Instagram, Facebook o YouTube pueden silenciar o bloquear el video (musica_propia.avisar_derechos).")
registrar(355, "La nota del plan ve las imágenes casi iguales", True,
          "cuenta los planos que se ven casi iguales (huella de imagen, 6 bits o menos) a uno de los 4 de antes aunque "
          "sean de otra toma, y los nombra (nota_plan.medidas).")
registrar(335, "Marcadores de compás en la línea", False,
          "APAGADA de fábrica (pueden estorbar al retocar): un marcador azul en cada compás de la música de cada video, "
          "para cortar a mano en el tiempo fuerte.")
registrar(362, "Sin destello de luz sobre un plano ya muy claro", True,
          "los destellos y luces del cambio de capítulo no van sobre un plano con luz media de 0,55 o más (lo quemarían); "
          "en un evento de día normal no cambia nada (la boda 14-nov va de 0,29 a 0,51).")
registrar(1431, "Pasos de otro tipo de evento, fuera", True,
          "una clave de CLIP que no es de ese evento (corona, muñeca o velas en una boda; arras, lazo, liga, ramo o "
          "firma en unos XV) no sube la emoción, no cuenta como paso del día ni en la nota (nota_plan.CLAVE_NO_ES_DE).")
registrar(1433, "Una clave en un solo cuadro y poco segura no sube la emoción", True,
          "si CLIP vio un paso del día en un solo cuadro (sin otra vista a 2,5 s) y con menos de 0,85, no sube la emoción "
          "del plano.")
registrar(1442, "X-CLIP no cuenta en los pasos quietos", True,
          "X-CLIP ve acciones: en anillos, firma, lazo, arras y corona su clave no cuenta como paso seguro.")
registrar(1444, "Fotos impresas y pantallas no son la festejada", True,
          "ia_tomas: 3 frases negativas más para la festejada (foto enmarcada, foto en la mano, pantalla); se recalcula con "
          "la huella guardada, sin volver a mirar. MEDIDO en la boda 14-nov: 39 de 40 cuadros que dejan de contar eran "
          "anillos, letreros y la mesa con la foto de los novios.")
registrar(1475, "Una canción no es habla", True,
          "escenas_ia.aplicar: en la fiesta, una frase AMOR/XV/DISCURSO con música del oído de 0,6 o más y por encima del "
          "habla no va de voz original.")
registrar(1484, "Sin groserías en la voz", True,
          "escenas_ia.aplicar: frases, pasajes y cortos con groserías no van de voz original.")
registrar(1564, "Glosario de ropa, peinado y lugar al traducir", False,
          "APAGADA: ia_local.traducir con más glosario para Qwen3; sin medir (Qwen3 no está en esta PC).")
registrar(1614, "Pulso por capítulo en la nota", True,
          "la nota del plan avisa si en 15/30 la fiesta no va más rápida que la ceremonia (sin los momentos en vivo); no resta.")
registrar(1629, "Planos de menos de 6 cuadros, contados", True,
          "la nota del plan cuenta y nombra los planos de video de menos de 6 cuadros; no resta.")
registrar(1636, "Cortes en 8 s, contados", True, "la nota del plan avisa si hay más de 12 cortes en 8 s seguidos; no resta.")
registrar(1617, "Tras la intro, gente", True,
          "si el primer plano de video es decoración sin gente, entra el mejor tramo libre de una toma con gente de su "
          "momento (mismo largo); build_trailers.apertura_con_gente.")
registrar(1667, "Quien habla, nunca en lento", True,
          "un plano donde el oído oye hablar (más de 0,45) no va en cámara lenta, ni Speed Warp ni lento natural.")
registrar(1800, "Para el próximo evento", True,
          "el plan dice cuántas tomas quedaron fuera y los segundos perdidos por motivo, para quien grabó.")
registrar(1943, "Estrellas de los videos por su .xmp", True,
          "un video con 4-5 estrellas en su .xmp de al lado es favorito (no cuentan las que anotó el programa).")
registrar(1808, "Solapes imposibles en una cámara", True,
          "aviso si dos videos de un grupo se pisan con su reloj (dos aparatos iguales o la hora del final); no mueve nada.")
registrar(1815, "Día por el nombre de la carpeta, solo desempate", True,
          "si los dos días más votados quedan a 10 % o menos y la carpeta dice uno («14 NOV»), gana ese.")
registrar(1816, "Más nombres con hora (material nuevo)", True,
          "al medir: «2026-11-14 18.30.05», «Screenrecorder-…-18-30-05», «signal-…-183005».")
registrar(1838, "Aviso de tomas 360 sin exportar", True, ".insv/.360 en el material: cuántas y que se exporten.")
registrar(1839, "La cola cuenta solo videos que se analizan", True, "motor.VIDEO_EXT sin .lrv ni .insv, con .mxf/.m4v/.wmv.")
registrar(1877, "Foto JPG cortada fuera", True, "«image file is truncated» al medir: error con su porqué, no entra.")
registrar(1878, "Aviso de archivos solo en la nube", True, "atributo «solo en línea» de OneDrive/Drive: aviso, no se abren.")
registrar(1940, "EXIF completo de las fotos (material nuevo)", True,
          "subseg, zona_horaria, serie, lente, focal35, diafragma, exposicion, iso, flash, id_imagen, autor, gps sí/no.")
registrar(1954, "Más datos de ffprobe en los videos (material nuevo)", True,
          "rango, primarios, transferencia, matriz, pix_fmt, orden_campos, sar, perfil_codec, bitrate, tc, codificador, "
          "handler, video_dur/audio_dur, audio_canales, fps_captura, claves de Apple, gps sí/no.")
registrar(1956, "Hora del XMP si falta el EXIF (material nuevo)", True,
          "xmp:CreateDate / photoshop:DateCreated / exif:DateTimeOriginal antes del nombre.")
registrar(1972, "No pisar título ni comentario que el video ya traía", True,
          "título ajeno se queda; comentario y descripción «suyo · nuestro»; palabras sumadas; lo ya pisado vuelve desde "
          ".trailer/original.")
registrar(1980, "Imagen de la foto idéntica al escribir metadatos", True, "si el escaneo JPEG cambiara un byte, no se escribe.")
registrar(1981, "material.csv junto a la ficha", True,
          ".trailer/material.csv por carpeta: momento, fuera y porqué, horas, cámara, medidas.")
registrar(1699, "Lento natural de 15/30 sin pisar", True,
          "la variable del bucle de marcar_efectos ya no pisa la parte de lento natural (0,30 / 0,35 en 15/30): antes salía "
          "en todos los planos de 60 c/s o en ninguno según la última toma mirada.")
registrar(1271, "DirectML o procesador, decidido una vez", True,
          "rendimiento.sesion_onnx guarda por modelo y equipo lo que midió (TransNetV2 4,6 -> 0,4 s al crear la sesión).")
registrar(1324, "Masterizar sin leer el video una tercera vez", True,
          "LUFS y pico con ebur128 en la misma pasada que pone el audio (mismo audio, mismos LUFS); el pico es el de antes "
          "del AAC.")
registrar(1339, "Proxies: lo difícil y lo grande primero", True, "4:2:2/10 bits primero y luego por tamaño, de mayor a menor.")
registrar(1344, "Proxies: una ffprobe por archivo", True,
          "duración, fps, timecode, rotación y audio de una sola ffprobe (297 -> 41 en 42 videos, 40 s -> 5,5 s).")
registrar(1400, "Pausas del recolector en el registro", True,
          "las de 20 ms o más con su generación y su hilo; como mucho 30 por proceso (registro.vigilar_recolector).")
# --- 1000 mejoras, 2.ª tanda (15-dic) ---
registrar(1006, "Piezas QML con el ratón quieto", True,
          "las piezas QML del arranque y las fotos de _preparar_fotos se crean con el ratón 1 s quieto (tope 10 s); "
          "un aviso antes de su turno arma ya el popup QML.")
registrar(1008, "Fotos de fondo en su hilo", True,
          "fondo_app.jpg y la foto del mosaico se leen en el hilo «fondos» mientras se arma la ventana.")
registrar(1017, "Una sola escala al abrir", True,
          "con el sitio guardado, la escala al abrir sale de ese tamaño: no se re-aplica el estilo a los 350 ms.")
registrar(1152, "Esc en el armado pregunta", True,
          "Esc durante el armado abre «¿Cancelar el trabajo?» con «Seguir» por defecto.")
registrar(1807, "Hora del final de la toma", True,
          "si una cámara se pisa con su hora como inicio y no como final, la hora pasa al inicio (menos la duración).")
registrar(1814, "Fotos y videos del mismo aparato, mismo reloj", False,
          "los videos de una cámara alineada por sus fotos toman su corrimiento; empeoró 15/30 min (93/87/97).")
registrar(1871, "Videos reenviados o exportados", True,
          "nombre de WhatsApp o codificador de editor con poca calidad: aviso para poner el original.")
registrar(1874, "El mismo video dos veces", True,
          "misma duración, luz y sonido: queda la de más calidad y la otra fuera con su porqué.")
registrar(1995, "Archivos que faltan desde el análisis", True,
          "lo del último análisis del evento que ya no existe: aviso con cuántos y cuáles.")
registrar(1996, "Ficha en DATOS si la carpeta no deja escribir", True,
          "tarjeta con candado o red sin permiso: la ficha va a DATOS/fichas y se lee de ahí.")
registrar(1342, "Proxies girados en la tarjeta", True,
          "los videos de celular girados 90/270 también hacen su proxy todo en la tarjeta (transpose_cuda + scale_cuda); "
          "si no queda de pie, el camino de siempre (6 girados: 10,1/7,9 s -> 8,3/5,2 s).")
registrar(1608, "Cierre en una mirada", True,
          "el último plano de cada capítulo se corre en su toma (hasta 4 s, mismo largo) para acabar en la cara con más "
          "emoción (HSEmotion >= 0,5).")
registrar(1613, "Acciones con remate", True,
          "un plano de 2 s o más con un paso del día se corre en su toma hasta 1 s después de la última vez que CLIP lo "
          "ve (como mucho 3 s, mismo largo).")
registrar(1641, "El final desacelera", False,
          "en los últimos 5/8/10 s antes del plano final, el plano que acelera se junta con su vecino (tope 3/4,5/10 s; "
          "nunca decoración; el capítulo conserva 3 planos). APAGADA: sin música (en seco) no se pudo medir.")
registrar(1644, "Entrada de capítulo", True,
          "el primer plano de cada capítulo dura al menos 1 compás en 1 y 3 min y 2 en 15/30 (sin compases: "
          "1,5/2,5/4 s).")
registrar(1676, "Sin lento inventado agrandado", True,
          "en el 9:16 una horizontal agrandada más de 1,25x no va en cámara lenta inventada; solo lento natural.")
registrar(1460, "Sin emoción donde no hay gente", True,
          "la emoción de las caras vale 0 en los cuadros donde CLIP no ve gente (fotos impresas, el cuadro del difunto).")
registrar(1541, "La 12B condiciona a CLIP en su toma", True,
          "si la 12B dice que en la toma no pasa ningún momento, lo que ella podía nombrar necesita 0,9 en CLIP (fuera la "
          "mesa de tarjetas como firma y los letreros como beso).")
registrar(1551, "Anillos, letreros y pastel no son la festejada", True,
          "negativas nuevas de CLIP y tope 0,45 si la 12B dice que la toma es un objeto o el lugar sin momento clave.")
registrar(1558, "Cosas que CLIP veía como gente", False,
          "negativas para la gente (anillos en caja, mesa puesta, letras, letreros); APAGADA: el plan cambiaba tomas de la "
          "novia por detalles. Con ella, en los preparativos los objetos sin la festejada pesan 0,4 y llenan como mucho "
          "un tercio de los planos (TOPE_OBJETOS_PREPARA).")
registrar(1633, "Sostener antes del drop", True,
          "en 1 y 3 min, en la subida fuerte de la canción entra un corte (el más cercano se corre si está a medio "
          "compás o menos) y el plano de antes se sostiene casi un compás sin cortes.")
registrar(1810, "Capítulos de GoPro en hora", True,
          "GH01/GH02… o GOPR/GP01 con la misma hora: cada capítulo empieza donde acaba el anterior.")
registrar(1817, "Cámara lenta hecha: duración real", True,
          "capture.fps mayor que los c/s del archivo: relojes y solapes con la duración real; marca lenta_grabada.")
registrar(1883, "Sonido de un solo lado o en contrafase", True,
          "estéreo a 2 canales (mismo nivel): marca el canal mudo o la contrafase (y la mide bien), con aviso.")
registrar(1932, "Live Photos del iPhone fuera", True,
          "un .MOV de 3,6 s o menos con el número de una foto es su Live Photo: no entra como toma, con aviso.")
registrar(1459, "Caras partidas se unen a los protagonistas", True,
          "los grupos de cara partidos (perfil, velo) se unen a la festejada o al novio (>= 5 archivos, parecido de "
          "centros >= 0,50 ArcFace / 0,60 SFace): tomas con «prota» que la 12B ve como novia 5/12 -> 10/12.")
registrar(1462, "Ella sin cara: lo dicen dos", True,
          "una toma sin cara reconocida cuenta como la festejada solo si lo dicen la 12B y CLIP a la vez.")
registrar(1469, "Caras chicas en las verticales", True,
          "el tamaño mínimo de cara se mide contra el lado corto (en 43 verticales: 111 -> 165 caras, todas reales).")
registrar(1103, "Ajustes quieta no se rehace", True,
          "la página QML rehace su lienzo solo al volver a verse (no con cada dato nuevo) y las pilas de Material con la "
          "ventana angosta dan como mucho 6 vueltas sin re-encajar Ajustes (CPU con datos nuevos 43-143 % -> 2-4 %).")
registrar(1127, "Aviso de actualización tras el armado", True,
          "el aviso de versión nueva de la búsqueda de cada 4 h espera a que termine el armado; «Buscar» a mano sale siempre.")
registrar(2101, "Giros: cuadros en la tarjeta", True,
          "la revisión de tomas al revés del video terminado elige los cuadros en la tarjeta antes de bajarlos (mismos "
          "píxeles; 13 min: 43-50 s -> 21 s); sin NVIDIA, como antes.")
registrar(2102, "Giros: caras en 3 hilos", True,
          "las caras de cada cuadro del video terminado se miran en 3 hilos (2 en el liviano) mientras ffmpeg sigue "
          "leyendo (mismos votos).")
registrar(1329, "Hojas de contacto: cuadros en la tarjeta", True,
          "la hoja de contacto elige sus cuadros clave en la tarjeta antes de bajarlos: la misma hoja, más rápido.")
registrar(1325, "Plantillas a MP4 a la vez", True,
          "las copias a MP4 de las plantillas van a la vez (3 como mucho): los mismos MP4 en la mitad de tiempo.")
registrar(2001, "Película (Horizontal 5)", True,
          "TRAILER PLANTILLA 8: un largo que dura lo que dé el material (10-20 min, se acorta mientras repita), una "
          "canción por capítulo cruzada en el cambio, momentos en vivo con su voz, sin fotos después de la intro y "
          "final de baile o ternura solo si de verdad se vieron.")
registrar(1983, "Ruido: lo medido sigue al archivo renombrado", True,
          "el ruido de un video renombrado al armar y con los metadatos escritos no se vuelve a medir (boda 5-dic: 89 de "
          "97 videos 4K se medían dos veces, unos 4,5 s cada uno).")
registrar(1987, "material.json sin sangría", True,
          "el análisis se guarda sin sangría: 7,4 MB en vez de 11,5 (boda 5-dic); cada lectura 13 ms menos y cada "
          "guardado 22 ms menos.")
registrar(1805, "El timecode confirma la hora", True,
          "una toma con la hora «suelta» que cae entre la anterior y la siguiente de su cámara por timecode se queda con "
          "su hora (boda 5-dic: 2 tomas del maquillaje ya no se reubican fuera de orden).")
registrar(2002, "Cámara lenta grabada: no se ralentiza", True,
          "la toma que ya es cámara lenta grabada (lenta_grabada, mejora 1817) va a su velocidad: sin Speed Warp, lento "
          "natural ni speed ramp, en tráilers y plantillas; el plano final, a velocidad real.")
registrar(2003, "Sonido de un lado: a los dos", True,
          "la toma con un canal mudo (audio_un_lado, mejora 1883): cuando entra su audio (voz, en vivo, aplausos, sonido "
          "natural), el canal vivo va a los dos lados.")
registrar(2004, "Contrafase: un canal a los dos lados", True,
          "la toma en contrafase (audio_contrafase): su audio entra con un solo canal a los dos lados y en mono ya no se "
          "anula (la API no invierte la fase).")
registrar(2005, "Acortar: solo se vuelve a planear lo que cambió", True,
          "cada vuelta de acortar_largos vuelve a planear solo las versiones que cambiaron (las 5 juntas en datos_real: "
          "20 s -> 10 s).")
registrar(1595, "Alarma de deriva de la IA de las tomas", True,
          "al terminar la IA de las tomas compara claves por minuto, caras con emoción, festejada y dispersión de la nota "
          "con los últimos eventos (DATOS/analisis/ia_normal.json); si algo sale 5 veces más alto o más bajo avisa "
          "«¿Cambió o se rompió un modelo?». Solo aviso.")
registrar(1976, "Las capturas de la intro, en la hora de su toma", True,
          "una captura sacada antes de corregir el reloj de su video toma la hora corregida de esa toma (boda 5-dic: 6 "
          "de 9 capturas caían en otro momento).")
registrar(1176, "Capturas con su origen", True,
          "cada captura de la intro guarda de qué video y qué segundo sale (CAPTURAS/.capturas_origen.json y el EXIF); "
          "el análisis le pone la hora de hoy de ese video y solo si falta la deduce por el reloj.")
registrar(1430, "El lazo solo donde se ve", True,
          "CLIP compara la misma escena con y sin lazo; sin lazo a la vista la marca sale (clave_fuera). Boda 5-dic: "
          "260 marcas en 15 tomas -> 22 en las 2 donde se ve; aplausos y firma igual.")
registrar(1866, "El tramo bueno, medido como lo corta el armado", True,
          "una toma con media toma mala se queda si le quedan 4 s buenos medidos como el armado (medio paso por cuadro "
          "malo, hasta el final real): boda 27-nov, la novia en el vestido colgado (3,0 -> 4,6 s).")
registrar(1867, "El número del archivo confirma la hora", True,
          "una toma «suelta» cuya hora sigue el orden del contador de su cámara (FX30-2789, IMG_2325) no se mueve: "
          "BODA 27, la última de la noche ya no cae a las 00:22 ni sale aviso falso.")
registrar(2103, "Lento contra lo parecido", True,
          "el aviso de etapa lenta compara con trabajos del mismo tamaño y no culpa a la tarjeta del render si lo lento "
          "fue armar.")
registrar(1427, "Anillos solo donde se ve el intercambio", True,
          "CLIP compara «manos poniendo el anillo» con «los anillos en su caja» (ia_tomas.COSAS, con el lazo): boda "
          "14-nov de 71 marcas en 8 tomas quedan 7 en 1; las demás claves igual.")
registrar(2006, "Detalle bueno según la IA: no es accidental", True,
          "una toma que el detalle de la IA local da por «buena» con >= 80 % de cuadros «bien» (anillos, zapatos) y que "
          "la vista dejaba sin 4 s buenos seguidos: no es accidental ni cae por enfoque o «grabada sin querer» (lo "
          "movido y el arranque siguen fuera); si era accidental, al reparto solo le suma lo bueno.")
registrar(1628, "Cortar antes de que el momento se deshaga", True,
          "un plano cuya cara con emoción cae en su último segundo se corre hasta 4 s antes en su toma (mismo largo y "
          "cortes).")
registrar(2007, "Cámara lenta de 8 s como mucho", True,
          "un plano de más de 8 s en pantalla va a su velocidad: el lento se arrastra (30 min de la boda 5-dic: 273 s "
          "-> 92 s de lento).")
registrar(2008, "Una toma, en el orden en que pasó", True,
          "dos planos de la misma toma en un capítulo intercambian sus partes para no volver atrás en el tiempo (cortes "
          "y música igual).")
registrar(1869, "El ruido de la vertical, a la escala de su línea", True,
          "una toma vertical se mide a 1080x1920 como la horizontal a 1920x1080: el mismo video con y sin giro daba "
          "sombra 5,5 contra 28,2 (nivel 2 contra 5); ahora 5,5 y 5,5.")
registrar(1496, "Gelatina del obturador medida por plano", True,
          "el estabilizador guarda en estabilizar.json la «gel» de cada plano (lo que el fondo se aparta del movimiento "
          "rígido): solo mide, la corrección no cambia. La FX30 4K lee la imagen en ~0,45 de cuadro.")
registrar(1884, "Cada toma medida a su proporción (21:9 sin aplastar)", True,
          "lo que no es 16:9 se mide con el lado corto en 108 px y su proporción real: un celular 2520x1080 a 252x108 "
          "(antes 192x108). Nitidez como su recorte 16:9. Solo material nuevo.")
registrar(1885, "La nitidez por zonas, de pie en las verticales", True,
          "en una toma de pie la rejilla de nitidez por zonas va en 4x3, no 3x4, para medir lo mismo que acostada "
          "(13,6 contra 16,3 antes).")
registrar(1886, "La llegada va con la ceremonia", True,
          "lo grabado en los 10 min antes de la ceremonia, justo tras una pausa de 20 min o más y sin nada de "
          "maquillaje, va con la IGLESIA (27-nov: la novia llegando 18:01-18:03 quedaba en el maquillaje).")
registrar(1031, "El nombre cambia con cruce", True,
          "el nombre del evento en la barra del Inicio cambia con un fundido cruzado.")
registrar(1034, "«Empezar» nace en su sitio", True,
          "«Empezar» crece como píldora desde su sitio, el texto aparece al caber y da un latido.")
registrar(1052, "Los números suben al llegar", True,
          "las fichas de la sala cuentan de 0 a lo que trae cada carpeta en 450 ms (solo repinta su ficha).")
registrar(1102, "Interruptor con resorte", True,
          "la perilla llega con un resorte corto y cambia de color mientras va; con «menos movimiento», sin resorte.")
registrar(1113, "Clic fuera del aviso", True,
          "clic fuera cierra el aviso de un solo botón y sin formulario; si hay que elegir, la tarjeta da un respingo.")
registrar(2201, "Astrolabio sin cortes al soltar", True,
          "el astrolabio sigue a su hueco al soltar o quitar carpetas (antes quedaba cortado con una raya recta sobre "
          "el título): se achica de golpe y crece suave.")
registrar(2009, "Menos gelatina: se prefiere otro tramo", True,
          "el medio segundo con gelatina del obturador (gel medido >= 0,25; sin medir, en 4K, temblor del análisis "
          ">= 1,55 o el «antes» guardado) vale x0,85: el armado elige otro tramo si lo hay (30 min de la boda 5-dic: "
          "6 -> 2 planos gelatinosos).")
registrar(2010, "El día en orden dentro de cada capítulo", True,
          "se cambia el contenido de dos huecos (no los huecos: cortes y música igual) para que lo que pasó antes salga "
          "antes; nunca en vivo, ni el final, ni dos cortes seguidos a la misma toma (15 min: el pastel antes del show).")
registrar(2011, "En vivo: tapar lo movido y lo grabado sin querer", True,
          "los momentos en vivo tapan con tomas de apoyo (la voz sigue) también lo que la vista da por movido o grabado "
          "sin querer, desde que empieza (15 min de la boda 5-dic: 27 s movidos sin tapar -> 1,5 s).")
registrar(2012, "Fiesta: RECORTAR solo si no queda nada", True,
          "el corte de baile busca primero un tramo bueno; si no hay, alarga el plano de antes o repite una toma buena; "
          "un tramo RECORTAR solo al final.")
registrar(1887, "Sin cabeza no saca una toma de un lugar o un objeto", True,
          "la cabeza cortada de alguien que pasa no saca entera una toma que la 12B ve de un lugar o un objeto, buena y "
          "con todos sus cuadros bien (MAZATE: la fuente de la recepción; 27-nov: el pastel). La novia sin cabeza "
          "sigue fuera.")
registrar(1888, "Las capturas de la intro, solo de lo que la 12B ve bien", True,
          "ninguna captura para la intro de una toma que la 12B da por mala entera, de sus puntas malas ni de ±1 s de "
          "un cuadro desenfocado o al piso (bodas guardadas: 5 de 80 candidatas cambian, todas a cuadros que vio bien).")
registrar(2013, "Una toma muda en vivo suena con la música", True,
          "un momento en vivo cuya toma no grabó sonido (silencio digital) va con su imagen y la música de siempre, no "
          "«con su sonido» y la música bajada (prueba de la boda 5-dic: el vals 071 salía 2:43 casi mudo).")
registrar(2104, "Aviso de tramo callado", True,
          "al terminar avisa (con marcadores) si el video casi no suena 4 s o más: 26 dB bajo su nivel normal, no solo el "
          "silencio digital que ya veía el oído (en el 15 min de prueba: 8:23, 2:43 a -49 dB).")
registrar(2014, "Resumen con tomas que no salen", True,
          "un plano del resumen de 15/30 cuya toma sale en su capítulo pasa a una toma buena que no salía en ninguna "
          "parte, del mismo momento y al menos el 85 % de buena, sin verse casi igual que sus vecinos (boda 5-dic: 30 "
          "min 92 -> 93, 15 min 97 -> 100).")
registrar(2015, "En vivo largo: estabilizado por trozos", False,
          "un plano de más de 20 s que tiembla se parte en trozos de hasta 20 s con cortes invisibles (mismo cuadro de "
          "la toma, sin transición, mismo color y franja; si se puede, bajo un plano de apoyo) y cada trozo lleva su "
          "estabilizador con el acercamiento y la corrección empalmados. Apagado hasta probarlo en DaVinci (boda 5-dic: "
          "15/30 min, 336/514 s de vivo sin estabilizar -> 0).")
registrar(2204, "Empezar sin re-acomodar la fila", True,
          "el hueco de «Empezar» va fuera de la fila del Inicio: se ve igual y la fila no se re-acomoda en cada cuadro.")
registrar(2205, "Horizontal sin plantillas", True,
          "sin ninguna automática aún se ve la pantalla de subir (antes, el texto sin su pantalla) y sin el punto suelto.")
# (16-dic) textos: apagados hasta verlos en DaVinci (SetStart/SetEnd en títulos de Fusion, ContentXf dentro del macro,
# halo de Text+ dentro de los macros)
registrar(1723, "Ningún texto menos de lo que se tarda en leer", False,
          "0,35 s por palabra + 1 s (mínimo 2 s): se alarga o, pegado a otro, queda el de más palabras y el otro se "
          "apaga (build_trailers.leer_a_tiempo).")
registrar(1725, "Los textos no tapan caras", False,
          "mira las caras de 3 cuadros bajo cada título del pack y lo sube o baja dentro del área segura "
          "(textos_a_su_sitio, sitio_texto.elegir_y).")
registrar(1730, "Un tamaño mínimo de letra", False,
          "los títulos del pack diminutos se agrandan hasta letra de 3,6 % del alto (x2 como mucho, MEDIDAS_PACK).")
registrar(2105, "Halo sobre fondo claro", False,
          "con lo claro detrás del texto >= 0,58: halo oscuro de la propia letra (Text+ elemento 3) y velo al máximo.")
registrar(1497, "Guardián del estabilizador: solo si el fondo queda más quieto", True,
          "simula la corrección sobre los cuadros chicos y mide el temblor del fondo con flujo denso (bandas del borde); "
          "si no baja 15 %, media fuerza o sin estabilizar (bailes llenos de gente sin fondo a la vista). Solo en lo que "
          "se mide nuevo: lo ya guardado se usa tal cual (40 planos de 2 bodas: 3 sin estabilizar, 1 a media fuerza, "
          "36 idénticos; +0,2 s por plano).")
registrar(2106, "DaVinci que se cierra solo a mitad del render", True,
          "durante el render se mira que Resolve.exe siga vivo antes de cada llamada a la API; si se cerró solo (16-dic: "
          "RawFlow/Retouch4me llenó la tarjeta) se dice quién la ocupaba, se espera hasta 10 min a que haya sitio (sin "
          "cerrar nada ajeno), se abre DaVinci con el proyecto y se renderiza solo lo que faltaba; 2 veces como mucho, "
          "luego un mensaje con qué hacer (renderizar._Pulso, _tras_caida).")
registrar(2206, "Ayuda del plan solo con tomas", True,
          "en Material, «Clic en una toma…» solo sale si el plan ya tiene tomas.")
registrar(2207, "Pestaña escondida sin píldora", True,
          "en Material/Textos la píldora de las pestañas se apaga en su sitio y al volver aparece sin deslizarse.")
registrar(1128, "Velo de los popups neutro", True,
          "el velo de piezas.Popup pasa del verdoso al negro al 62 %, como Popup.qml.")
registrar(1030, "Título que respira", True,
          "el oro del título y el rombo de los adornos se encienden en su sitio, sin la luz que cruza.")
registrar(1036, "El lápiz invita una vez", True,
          "con «Pon el nombre», al entrar al Inicio el lápiz gira 8° y vuelve, una sola vez.")
registrar(1042, "Logo que responde", True,
          "el logo de arriba se aclara con el ratón encima y se hunde un poco al apretarlo (piezas.BotonLogo).")
registrar(1156, "Puntos con 24 px de clic", True,
          "los puntos del carrusel de Tráilers tienen una zona de clic de 24 px como mínimo.")
registrar(1177, "Esquina de estirar visible", True,
          "con el ratón encima, la esquina de abajo a la derecha muestra tres rayitas de agarre.")
registrar(1498, "Estabilizador: el mismo ritmo que entrega ffmpeg (teléfonos VFR)", True,
          "estabilizar cuenta los cuadros al r_frame_rate con que ffmpeg los entrega (no al promedio): en los teléfonos "
          "de ritmo variable la corrección ya no cae estirada ni corrida (066, 070, 072 de 14-nov empeoraban y ahora "
          "mejoran); lo guardado se recoloca sin leer el video. Las cámaras, idénticas.")
registrar(2016, "La familia reunida, una vez", True,
          "en 3, 15 y 30 min, si ningún plano enseña a la familia posando con los protagonistas, su mejor toma entra en "
          "su capítulo en el puesto de un plano de la misma hora (boda 5-dic: entra en el 3 y el 15 min, nota igual).")
registrar(2017, "Vertical: mejor subir que barrer de lado", True,
          "en el 9:16, una toma horizontal con paneo lateral rápido pesa menos (hasta la mitad) y la que sube o baja, un "
          "poco más (boda 5-dic: paneo lateral rápido del 18 % al 8 % del 1 min vertical, nota 100).")
registrar(2018, "Cada frase de la canción remata arriba", True,
          "en las automáticas, el último plano de cada frase de 4 compases es el que más emociona de esa frase y de su "
          "momento (nunca deja la misma toma seguida).")
registrar(2019, "Intro del vertical con fotos verticales", True,
          "en el 9:16 la intro usa fotos verticales; si no alcanzan, cada una entra en vez de la horizontal de su hora.")
registrar(1035, "«Empezar» espera a la cuenta", True,
          "mientras la sala cuenta lo que trae cada carpeta, «Empezar» lleva un arco que gira y no arma (tope 15 s).")
registrar(1047, "Ficha sin material en ámbar", True,
          "carpeta sin nada que sirva: filo ámbar y «!»; si ninguna trae video, las de fotos dicen «· sin videos».")
registrar(1061, "Fichas desde donde se soltó", True,
          "al soltar, las fichas de la sala salen del punto de caída, la más cercana primero.")
registrar(1139, "El final no visto se repite", True,
          "si terminó con la ventana minimizada o en otro programa, al volver se repiten una vez el destello y las tarjetas.")
registrar(1143, "Pestañas vuelven en cascada", True,
          "al volver del armado, las pestañas aparecen una tras otra (40 ms) y la píldora llega al final.")
registrar(1019, "Cerrar con fundido", True,
          "sin trabajo, la ventana se funde en 140 ms antes del cierre de siempre (no con la página del armado a la vista).")
registrar(1499, "Estabilizador a velocidad real: los cuadros de la toma", True,
          "el comp de Fusion de un clip va en cuadros de la TOMA (medido en DaVinci: 458 cuadros al 100 % de 29,97 = comp "
          "de 571): la corrección y la franja 9:16 se ponen a 1/fps de la toma por cuadro, en todo el clip y desde su cuadro 0 (no desde el margen que trae el comp ya hecho suyo: -3 a -12 cuadros; al 80 % en un comp nuevo no cambia nada).")
registrar(1165, "Un clic en la miniatura abre", True,
          "en el final, un clic en la miniatura con play de un video listo lo abre; el doble clic en toda la tarjeta sigue igual.")
registrar(2020, "Intro con el mismo revelado", True,
          "las 8 fotos de la intro con luz y saturación parecidas: la que se aleja de las demás (saturación > 0,08 o luz > 0,10 de "
          "la mediana) pasa a la parecida más cercana en hora, de la misma forma (no toca el color).")
registrar(2021, "Boda: el video largo cierra con su música", True,
          "en 15/30 de una boda con final de baile, los últimos 45 s dejan el mix de la fiesta: una romántica del estilo "
          "(de piano si la hay) entra cruzándose 4 s y acaba en su final natural con el fundido a negro, sobre besos, "
          "abrazos y risas (una pareja: «la música del final no tiene relación con el estilo de nuestra boda»).")
registrar(2022, "Avisar si la cámara grabó sin sonido", True,
          "al analizar, si ningún video trae sonido (o una cámara casi ninguno: pista vacía o sin pista) se avisa primero "
          "en Material: los votos, discursos y lo en vivo necesitan el audio de otro aparato (boda 5-dic: 95 de 95).")
registrar(2023, "Lo tierno también con X-CLIP", True,
          "besos y abrazos que X-CLIP ve seguros («a couple kissing», «two people hugging», desde 0,45) cuentan como "
          "ternura: el final tierno y el cierre de la boda los encuentran (antes solo las claves y etiquetas de la IA).")
registrar(2107, "Render siempre con «H.265 Master»", True,
          "todo video sale con el preajuste «H.265 Master» de DaVinci (la persona: «SIEMPRE USA ESTE»), a 1920x1080 "
          "o 3840x2160 con «Entregar en 4K» y el vertical a su tamaño; si DaVinci no lo tiene, el de antes "
          "(TRAILER AUTOMATICO 1080p/4K).")
registrar(2024, "Cada clip con su plano (DaVinci)", True,
          "lo que DaVinci pone de un lote se empareja por su pista y cuadro, no por el orden: si rechaza uno, los "
          "siguientes ya no reciben el largo, la cámara lenta o el giro del vecino; lo que falta se pide solo y se avisa.")
registrar(2025, "Pistas con nombre", True,
          "al final del armado, toda pista sin nombre se llama por lo que lleva (TOMAS, FOTOS, TEXTOS, AJUSTE, EFECTOS, "
          "VOZ, MUSICA, MUSICA DE LA PLANTILLA, SFX); las de la plantilla de la persona no se tocan.")
registrar(2026, "Marcadores de capítulo donde quedó cada uno", True,
          "los marcadores MAQUILLAJE/IGLESIA/FIESTA de la plantilla se quitan de la línea del evento y van donde empieza "
          "cada capítulo de verdad, con su color y su largo; más el final de la fiesta y el cierre de la boda.")
registrar(2027, "Toma en vivo enlazada con su sonido", True,
          "la toma que suena con su voz queda enlazada con su imagen en la línea: al retocarla se mueven juntas.")
registrar(2028, "Toma de reloj dudoso en su hora del día", True,
          "en las plantillas automáticas, una toma con la hora dudosa se queda en su hora si cae dentro de su momento (si no, "
          "al medio, con su espacio entre ellas) y cada momento empieza "
          "cuando acabó el anterior (la decoración del salón grabada en la mañana ya no adelanta la fiesta): VISTO en "
          "Horizontal 2, el baile de las 15:37 caía entre los preparativos y la ceremonia.")
registrar(2029, "Apoyo de ida y vuelta, cerca de su hora", True,
          "en las plantillas automáticas, la toma de apoyo que abre un plano largo se graba a 20 min o menos de él (si no "
          "hay, a 1 h; si tampoco, a cualquier hora de su momento antes que salir más de 2 veces): VISTO en Horizontal 2, "
          "la decoración de las 12:03 se abría con el baile de las 16:15.")
registrar(2030, "Cambiar un plano por otro momento, solo hasta su parte", True,
          "en las plantillas automáticas, un plano que se cambia (sin los novios, o la misma toma dos veces seguidas) por "
          "uno de OTRO momento, solo a uno que no pase de su parte; si no, se queda o se une a su toma: VISTO en "
          "Horizontal 2, la ceremonia se iba a los preparativos (la caja de los anillos 8 veces: 40 % del video).")
registrar(2031, "La toma que entra, sin lo que se ve mal", True,
          "en las plantillas automáticas, un plano no enseña lo que se ve mal en medio de su toma (al piso, movida, sin "
          "gente): la toma que entra lo evita y al final se corre a su parte buena; la fiesta de noche, como antes. VISTO en "
          "Horizontal 2: 5 s de pasto de la 070 en plena ceremonia.")
registrar(2032, "Una frase en blanco y negro", True,
          "en las horizontales automáticas, la parte más suave de la canción en la ceremonia o los preparativos, con las "
          "tomas que más emocionan o su momento clave (votos, anillos, entrada), va en blanco y negro (una frase; dos en "
          "videos de 2:30 o más). Es de la edición: sale también sin color. La fiesta, a color.")
registrar(2033, "Planos al ritmo de la fuerza de la canción", True,
          "en las plantillas automáticas, el largo de los planos sigue la fuerza de cada frase de la canción: donde pega, "
          "planos más cortos (y el doble corte de medio compás solo ahí); donde baja, más largos (hasta 7 s). "
          "MEDIDO en Horizontal 1: el largo y la fuerza no tenían nada que ver (Spearman -0,07); ahora -0,51.")
registrar(2035, "Lo más suave de la canción, planos de hasta 10 s", True,
          "en las plantillas automáticas, en las frases más suaves de la canción los planos pueden durar hasta ~10 s sin "
          "cortarse en ida y vuelta (la persona: «sí, hasta ~10 s en lo suave»); lo demás sigue con 7 s como mucho. "
          "MEDIDO: el largo contra la fuerza de la canción, de -0,04/+0,08 a -0,19/-0,08 en Horizontal 1 y 2.")
registrar(2034, "Cada toma con la energía de su parte de la canción", True,
          "en las plantillas automáticas, con lo que mide el análisis (movimiento de la imagen, acciones, aplausos y "
          "vítores, la cámara según la IA): en lo fuerte de la canción, el tramo que se mueve o la fiesta; en lo suave, lo "
          "quieto o el detalle. Primero otro tramo de la MISMA toma; si no lo tiene, otra toma de su momento grabada "
          "entre las de al lado. MEDIDO en Horizontal 2: la energía de la toma y la de la canción, Spearman -0,06.")
registrar(2301, "Palabras de lo que se ve (SigLIP 2)", True,
          "al analizar, SigLIP 2 pone en español lo que ve en cada toma (anillos, vestido, letras LOVE, velo…) en las "
          "Palabras clave del clip de DaVinci y en el archivo de buscar.py; medido mejor que IntelliSearch para buscar en español.")
registrar(2302, "SigLIP 2 grande para lo que se ve", True,
          "con tarjeta NVIDIA y el modelo grande bajado (so400m, 4,5 GB), la calidad de cada cuadro y las palabras de lo "
          "que se ve salen de SigLIP 2 grande: medido, encuentra en español 88 % con una o dos palabras (la base 67 %). "
          "Solo en el material nuevo: lo ya analizado no se vuelve a mirar.")
registrar(2303, "X-CLIP grande junto con el de siempre", True,
          "con tarjeta NVIDIA y el modelo grande bajado (2,3 GB), lo que pasa en cada tramo de 4 s (bailan, entran al "
          "altar, discurso…) es la media de X-CLIP base y grande: medido en 60 tramos de una boda, lo que da por seguro "
          "acierta 77 % (antes 62 %) y los «vals» falsos bajan de 12 a 4. Solo en el material nuevo.")
registrar(2304, "Mismo sitio y ángulo con DINOv2", True,
          "con tarjeta NVIDIA y DINOv2 bajado (330 MB), cada toma guarda también la huella de DINOv2 y el armado no pone "
          "seguidos dos planos del mismo sitio y ángulo (el peinado, el vestido, la mesa de las tarjetas desde otra toma): "
          "medido en 42 pares seguidos revisados a ojo, encuentra 14 de 19 repeticiones sin ningún falso (con CLIP, 8 de "
          "19). Solo en el material nuevo; sin su huella, como antes.")
registrar(2305, "Plantillas: ni dos planos seguidos desde el mismo sitio", True,
          "en las plantillas, al final, dos planos seguidos de tomas distintas que se ven igual (o desde el mismo sitio "
          "según DINOv2) -> uno pasa a otra toma buena de su momento; en las automáticas, grabada entre el plano de antes "
          "y el de después (el orden del día no se rompe). VISTO: el orden cronológico juntaba el peinado desde tres "
          "tomas seguidas y la caja de los anillos dos veces.")
registrar(2306, "Plantillas automáticas: el inicio es un avance de todo el día", True,
          "los primeros planos tras las fotos de la intro (~9 % de la plantilla, hasta una frase de la canción) llevan lo "
          "que más emociona de cada momento (preparativos, ceremonia, fiesta), en orden del día y sin repetir lo que sale "
          "después (la persona: «un poquito de maquillaje, un poquito del vals… para hacer la intro junto con las fotos»). "
          "VISTO: en Horizontal 1 los primeros 17 s eran solo preparativos, la caja de los anillos 6 veces.")
registrar(2307, "Plantillas: no el mismo tema una y otra vez", True,
          "en cada 5 planos seguidos, como mucho 2 de tomas distintas del mismo tema (otra toma del vestido colgado, de la "
          "caja de los anillos: CLIP de la toma entera >= 0,86); el que pasa va a otra toma de su momento, a su hora. "
          "VISTO: en Horizontal 1, unos 40 s alternando el vestido colgado y la caja de los anillos. Y nunca más de 2 "
          "planos de decoración (sin gente) seguidos (VISTO: 6 de lugar preparado en la ceremonia).")
registrar(2308, "Plantillas: ningún plano en lo que se ve mal de su toma", True,
          "al ordenar por la hora, una toma que pasa a un hueco más largo toma su parte buena (no se estira hasta lo "
          "movido, al piso o desenfocado); y al final, el plano que aún enseña más de 0,5 s de lo malo se corre a lo "
          "bueno de su toma o va a otra toma de su momento, a su hora. VISTO: 7 planos así en Horizontal 1 y 8 en "
          "Horizontal 2 (la 070 al pasto, la 067 barriendo al piso, la 073 desenfocada).")
registrar(2309, "Ni una cámara que arranca o para a medio plano", True,
          "un tramo donde la cámara pasa de quieta a moverse (o al revés) dentro del plano vale menos (×0,6): gana el "
          "tramo todo quieto o todo en movimiento, también en el dron (la persona: «que no esté quieta en un paneo de "
          "un dron y luego en el segundo tal haga un paneo»). VISTO: 7 de 21 planos malos en la boda 14-nov.")
registrar(2310, "Baile y cámara lenta sin golpes", True,
          "el baile aguanta menos barrido y temblor (5,5 y 4,2 en vez de 6,5 y 4,8; medio segundo movido suelto se perdona hasta 1,3 veces, antes 2) y en cámara lenta —también el plano "
          "final del 1 y 3 min— ningún medio segundo pasa de temblor 2 ni barrido 3 (antes solo la media). VISTO: el "
          "vals 085 de la boda 14-nov cerraba el 1 min en lento con temblor 6.")
registrar(2311, "Ni un tirón en un plano quieto", True,
          "un barrido corto (hasta 1,5 s) con la cámara quieta antes y después es un tirón: fuera ese tramo. VISTO: la "
          "075 (novios, plano fijo) y la 087 (pastel) en la boda 14-nov.")
registrar(2312, "Ni un destello ni desenfoque de un momento", True,
          "si el enfoque cae a 2/3 del de alrededor y a la vez baja el contraste o sube la luz (sol que lava la imagen, "
          "alguien que cruza), fuera ese medio segundo; antes solo con la caída a menos de la mitad. VISTO: la 024 a los "
          "26 s en la boda 14-nov.")
registrar(2313, "La IA revisa cada medio segundo lo que puede ir en cámara lenta", True,
          "al analizar material nuevo, la IA grande (Gemma 4 12B) mira cada medio segundo firme de cada toma (lo que "
          "puede ir en lento o de plano final): algo borroso que cruza delante (un celular, una mano, alguien pegado al "
          "lente), la persona de espaldas o borrosa. Eso no va en cámara lenta ni de plano final. "
          "Tarda más (~0,6 s por cuadro). VISTO: el celular de un invitado en el final del 1 y 3 min de la boda 14-nov.")
registrar(2314, "La toma final del 1 min, con gente y sin nada delante", True,
          "en el de 1 min con tu canción, la toma que cierra (la fiesta hasta el fundido a negro) es primero una toma "
          "con gente y sin nada delante, de espaldas o borroso; si la fiesta no tiene esos segundos limpios seguidos, "
          "la parte limpia de la mejor toma con caras, más lenta y con Speed Warp; la decoración solo si no queda otra. VISTO "
          "en DaVinci: el 1 min de la boda 14-nov cerraba en la mesa del pastel.")
registrar(2315, "El final del 1 min manda sobre los planos de antes", True,
          "si la única parte limpia de los novios en la fiesta ya salía antes en el mismo minuto, ahora va al final en "
          "cámara lenta y los planos de antes que la enseñaban pasan a otra toma de la fiesta (sin repetir segundos ni "
          "pasar de 2 usos por toma). VISTO en DaVinci: el 1 min de la boda 14-nov cerraba en la mesa del pastel porque "
          "la 086 limpia ya estaba usada a velocidad normal.")
registrar(2316, "Final vertical con los dos novios", True,
          "en el VERTICAL 9:16, si la toma final tiene a los dos novios y no caben juntos en el recorte, el plano se "
          "abre lo justo para los dos (hasta el 60 % del ancho) y arriba y abajo se llenan con la misma imagen "
          "desenfocada y algo más oscura (un comp de Fusion, vertical.aplicar_pareja). VISTO en el vertical 1 min de "
          "la boda 14-nov: el final dejaba solo al novio.")
registrar(2317, "La Osmo Pocket de DJI cuenta como video, no como dron", True,
          "los videos que se llaman DJI_ (o están en una carpeta DRON) se cuentan como dron salvo que el propio archivo "
          "diga que los grabó una cámara de mano de DJI (Osmo Pocket, Action, Ronin): se lee al momento, sin ffprobe. "
          "VISTO por la persona: 42 videos de la Osmo Pocket 4P en la carpeta VIDEO contaban como dron y el Inicio "
          "decía «Falta material: 1 video».")
registrar(2318, "La página del armado nueva aunque se pulse ▶ al abrir", True,
          "la página del armado (Trabajo.qml, a toda la ventana y sin menú) se armaba 4 s después de abrir y con el ratón "
          "quieto: con ▶ antes salía la página vieja (menú, título y el mosaico del Inicio). Ahora se arma al pulsar ▶ y, "
          "si aún así nace con el armado en marcha, entra a toda la ventana con el avance que ya llevaba. VISTO por la "
          "persona con la 1.9.122: ▶ 2 s después de abrir.")
registrar(2346, "Las plantillas automáticas se preparan en su propio proceso", True,
          "AUTOMATICO 1-3 y las plantillas 4 y 5 se hacen aparte (trabajo_aparte), no en un hilo de la ventana: "
          "al cargar la IA del ritmo (ONNX) se quedaba con el candado de Python ~0,65 s y la ventana se congelaba "
          "al abrir (la primera vez tras actualizar).")
registrar(2350, "Video de las tomas con dron", True,
          "Si el evento tiene tomas de dron que se ven bien, al terminar los videos se arma uno más, «VIDEO DRON», "
          "solo con lo mejor del dron (sin despegue ni aterrizaje, paneos parejos, lo más bonito) sobre la canción "
          "épica del estilo de música: de 15 a 30 s, los momentos más bonitos al compás, cada uno con su zoom. Sale con los "
          "demás en VIDEO TERMINADO y con su .drp para editarlo.")
registrar(2345, "La revisión del video terminado, en palabras", True,
          "Las pastillas de lo que se revisó al terminar cada video dicen qué video y qué salió («1 min · la IA vio "
          "240 cuadros: todo bien», «3 min · audio limpio») en vez de la línea del registro cortada.")
registrar(2344, "«La música» sobre los capítulos", True,
          "Mientras DaVinci llena los capítulos, arriba se ve la canción del video como una pista: sus golpes y "
          "compases (la IA del ritmo), la fuerza de cada parte, dónde empieza cada capítulo (un rombo de oro si cae "
          "en un compás), los golpes por minuto y hasta dónde llenó DaVinci, que late con cada plano puesto.")
registrar(2343, "Micro animaciones de la cámara lenta y del día", True,
          "La revisión de la cámara lenta (hasta 37 min) se ve toma a toma: su tira con lo sucio en rojo (de espaldas, "
          "algo delante, borrosa), el tramo limpio en oro y los segundos limpios contando. Al ordenar el material, "
          "«Tu día» nace sobre el muro: maquillaje, iglesia y fiesta con su hora y sus barras que crecen.")
registrar(2341, "La cámara con su nombre", True,
          "Los Samsung no escriben su modelo y los Xiaomi un código («25080RABDG»): en la XV del 13-dic 26 videos "
          "quedaron sin cámara. Ahora se lee la marca y el nombre comercial del archivo («REDMI Note 15 Pro 5G», "
          "«Samsung») y cada celular corrige su reloj por separado. Solo material nuevo.")
registrar(2340, "Las fotos descritas en español", True,
          "Florence-2 describe las fotos en inglés y las traducía una IA chica que ya no está: en la XV del 13-dic las "
          "322 quedaron en inglés en sus metadatos. Ahora las traduce Gemma 4 12B al analizar (en una XV, «la "
          "festejada») y el título de cada foto dice lo que se ve.")
registrar(2339, "La clasificación con su resumen", True,
          "CLASIFICACION_EVENTO.json suma un resumen para leer: por momento del día, de qué hora a qué hora, fotos, "
          "videos y minutos, cámaras, cómo se decidió cada archivo (hora, lo que se ve, la IA o a mano), los momentos "
          "clave que vio la IA con su hora y los archivos que conviene revisar.")
registrar(2338, "Metadatos más detallados", True,
          "Dentro de cada video y en DaVinci: lo técnico real (códec, bits, Mbps, HLG), cuántos segundos quedaron "
          "limpios para cámara lenta y por qué no lo demás, y palabras clave con la fase del día, el momento clave, "
          "el tipo de plano y si es toma principal o de apoyo. En una XV dice «festejada» donde la IA escribió «novia» y "
          "«vals» en vez de «primer_baile»; lo que SigLIP ve con menos de 30 % de seguridad ya no va de etiqueta.")
registrar(2337, "Los momentos clave según el tipo de evento", True,
          "La IA que revisa cuadro por cuadro elige de una lista de boda: en una XV marcaba «votos» en 245 cuadros "
          "(invitados sentados en la ceremonia) y salían en las etiquetas, en DaVinci y hasta un SFX «(votos)». Se "
          "quitan los que no existen en ese evento; lo guardado queda igual por si el tipo cambia.")
registrar(2336, "La cámara lenta revisada de lejos y luego de cerca", True,
          "En los tramos largos la IA grande mira primero cada 1,5 s y solo pregunta cada medio segundo donde hace "
          "falta (lo de en medio de dos cuadros malos queda malo sin preguntar): unos 7 min menos por evento. Un cuadro "
          "que la IA no contestó se vuelve a preguntar y, si sigue sin respuesta, no va en cámara lenta.")
registrar(2335, "La ficha del análisis con datos exactos y más detalles", True,
          "En los videos el número se llamaba «Nitidez» y era la calidad (nitidez, luz y firmeza): ahora dice «Calidad». "
          "«N s oscuros» contaba tramos y no segundos. Y suma lo técnico real del archivo: códec y bits, Mbps, HLG, "
          "cámara lenta o «grabada a 120p», «sin audio».")
registrar(2334, "El menú se queda en la página de armado", True,
          "Desde el 5-dic, al armar se escondían las pestañas de arriba (Inicio, Horizontal, Vertical, Ajustes) para "
          "que la página de armado ocupara todo. La persona las quiere a la vista: ya no se esconden.")
registrar(2333, "Sin «Entregar en 4K» en Ajustes", True,
          "La persona lo pidió quitar: los videos salen siempre en 1080p H.265 a 25 Mbps. Si estaba encendido, se apaga "
          "al abrir (ya no hay dónde apagarlo).")
registrar(2332, "Los cuadros siempre con el diseño nuevo", True,
          "Tocar el nombre del evento (o algo que pregunta) en los primeros segundos al abrir, o con el ratón en "
          "marcha, sacaba el cuadro viejo de widgets porque el nuevo aún no se había armado. Ahora se arma al momento; "
          "el cuadro viejo del nombre ya no existe.")
registrar(2331, "Las acciones de cada toma también en una PC nueva", True,
          "X-CLIP base (qué pasa en cada tramo: vals, brindis, pastel…) no está entre lo que baja el programa: solo "
          "funcionaba si ya estaba en la caché de Hugging Face. Sin ella, ahora mira X-CLIP grande sola (la que sí se "
          "baja; acierta lo mismo que la base).")
registrar(2330, "El material ocupado un instante también se renombra", True,
          "al armar, 8 de 97 videos (15-dic) y 6 (16-dic) se quedaban con su nombre de cámara: Windows decía que otro "
          "programa los tenía abiertos justo al acabar el análisis. Ahora se reintentan a 1 s y a 3 s, y lo que siga "
          "ocupado sale en un solo aviso.")
registrar(2329, "Florence-2 vuelve a describir las fotos", True,
          "desde el 15-dic todos los análisis decían «Florence-2 no respondió (?)» y las fotos quedaban sin "
          "descripción: el programa la baja a DATOS/ia/modelos/florence y el motor de la IA solo la buscaba en la caché "
          "de Hugging Face. Ahora el motor recibe esa carpeta.")
registrar(2328, "La tarjeta de video no culpa a un programa que no la usa", True,
          "Windows daba a la grabación de NVIDIA 13,2 GB de la tarjeta con la tarjeta entera en 1,6 GB: los avisos del "
          "render y de la revisión con IA culpaban a la grabación de NVIDIA aunque la tenía DaVinci (que, abierto por "
          "el programa, contaba como suyo). Ahora DaVinci siempre se nombra y un contador que dice más de lo que de "
          "verdad está ocupado no culpa a nadie.")
registrar(2327, "La intro Tira corre con estela continua", True,
          "estirada a la canción, la Tira hacía 3 muestras por cuadro y en lo más rápido de cada paso se veían 3 copias "
          "sueltas de la foto, a ~40 px, en vez de una estela. Mientras la película solo corre se mueve en línea recta: "
          "ahora la estela es la película desenfocada a lo largo con una sola muestra (más suave y más rápido).")
registrar(2326, "Las intros de fotos no quedan a medias ni cuelgan el armado", True,
          "cada intro escribía su archivo de paso con el mismo nombre (dos armados a la vez se lo pisaban), un clip "
          "vacío o cortado en la caché quedaba para siempre, sin espacio ffmpeg fallaba tras un minuto de dibujar y "
          "dejaba el .tmp, y un ffmpeg colgado colgaba el armado. Ahora: archivo de paso por proceso, el clip guardado "
          "se mira antes de usarlo, el espacio se mira antes de empezar, ffmpeg tiene un tope de espera y los restos "
          "viejos se borran.")
registrar(2325, "Las intros de fotos se hacen más rápido", True,
          "render_video calculaba en hilos solo las muestras de cada cuadro; el acabado (viñeta y grano), las letras y "
          "el paso a 8 bits iban de uno en uno. Ahora cada hilo entrega el cuadro listo (cada uno con su grano), los "
          "cuadros iguales se dibujan una vez y los hilos van según el procesador (rendimiento.a_la_vez).")
registrar(2324, "La intro Tira sin cuadros vacíos en las puntas", True,
          "los cuadros de las puntas de la película de la intro Tira iban vacíos y al empezar y al acabar se veía un "
          "hueco oscuro de un cuarto del ancho. Ahora llevan la última y la primera foto, en gris y más oscuras.")
registrar(2323, "Las intros de fotos recortan y hacen zoom sin cortar caras", True,
          "el recorte de cada foto de las intros iba al centro (o a una altura fija) y los zooms hacia el centro del "
          "cuadro: la cabeza de la novia en lo alto de la foto de la firma se cortaba. Ahora intro_fotos busca las "
          "caras (YuNet) al leer cada foto y el recorte (_ventana_caras) y los zooms (_Lienzo.hacia) las dejan dentro.")
registrar(2322, "El sonido de la intro, a la altura de la canción de la plantilla", True,
          "en Horizontal 1 y 2 el sonido de la intro entraba a 0 dB aunque la canción sonara fuerte: con la de "
          "Horizontal 2 (-11,2 LUFS en la intro, WAV a -18) cada toque subía 0,7 dB sobre ella (no se oía). Ahora "
          "intro_fotos.volumen_sfx lo deja 2 dB bajo la canción en ese tramo, sin pasar su pico ni bajarlo de 0 dB "
          "(Horizontal 2: +5 dB, toques +1,6 dB y golpe final +5,2).")
registrar(2321, "La intro pasa al crédito por negro, sin destello gris", True,
          "en los videos del programa (1, 3, 15 y 30 min, película) la intro de fotos no pasa al video sino al crédito "
          "del molde («UN FILM DE CINEMA PRODUCTIONS», que abre desde negro): el destello blanco en «Pantalla» se veía "
          "sobre ese negro como 8 cuadros de gris lavado (MEDIDO en el de 15 min de la boda 13-dic). intro_fotos."
          "_credito_despues: con el crédito ahí no va destello; en Horizontal 1 y 2 (pasan al video) sigue.")
registrar(2320, "Las intros de las horizontales: fotos de todo el día y caras enteras", True,
          "Horizontal 1 y 2 eligen sus 8 fotos de la intro como la intro de los videos del programa (Planificador.intro:"
          " repartidas por el día, sin dos casi iguales, sin ojos cerrados, favoritas primero; armar_ref."
          "_fotos_intro_del_dia). VISTO en seco con la boda 13-dic: Horizontal 1 salía con 7 fotos de los mismos 2 s y "
          "en el armado de verdad Horizontal 2 llevó 4 de la firma. Y una foto VERTICAL en una intro a pantalla completa "
          "se recorta a la altura de las caras (intro_fotos.AY_VERTICAL, no por el medio: salía la novia sin cabeza).")
registrar(2319, "La revisión de la cámara lenta se ve avanzar", True,
          "la IA que revisa cada medio segundo lo que puede ir en cámara lenta (2313) dice cuánto tarda, avisa al terminar "
          "cada toma y la página del armado la cuenta («La IA revisa la cámara lenta · 12 de 43», su % y lo que falta). "
          "VISTO por la persona («creo que se trabó el análisis»): 3979 cuadros de 39 tomas en 37 min con «IA y oído» "
          "quieto al 100 % y sin una línea nueva durante minutos.")
registrar(2351, "Las fotos se traducen con la IA grande también en GGUF", True,
          "las descripciones de las fotos las traduce Gemma 4 12B aunque esté solo en GGUF (llama.cpp). VISTO el 17-dic: "
          "con la 12B en GGUF el programa creía que no había IA grande y traducía Qwen3 1,7B (una IA chica) de a 120 "
          "fotos por armado, «La IA mira el detalle: 120 archivos» en cada armado.")
registrar(2352, "Un archivo ya nombrado no se vuelve a renombrar", True,
          "un archivo que ya lleva su nombre completo del programa lo conserva: solo se renombra si cambia su momento "
          "(maquillaje, ceremonia, fiesta) o su papel (A-roll, B-roll), o si aún tiene el nombre corto. Lo que la IA "
          "afina después va en los metadatos de dentro. VISTO el 17-dic: cada armado renombraba 19-25 videos porque "
          "cambiaba una palabra de lo que vio la IA, y eso hacía pasar el análisis otra vez (31 s de receta y metadatos).")
registrar(2354, "El ruido ya medido se reconoce aunque el video cambie de nombre", True,
          "la medida del ruido de cada video se reconoce también por la historia de nombres del archivo (los "
          "renombrados del programa, con la misma fecha y casi el mismo tamaño). VISTO el 17-dic: al volver a la XV "
          "del 13-dic después de armar otro evento se midió otra vez el ruido de sus 36 videos, porque los copiados del "
          "celular comparten fecha y no se sabía cuál era cuál.")
registrar(2355, "«Mismo sitio y ángulo» con DINOv3 grande en el material nuevo", True,
          "DINOv3 grande (Meta, ViT-L) en lugar de DINOv2 para no poner seguidas dos tomas desde el mismo sitio; lo "
          "analizado antes queda solo con CLIP (no se vuelve a analizar)")
registrar(2356, "Las acciones con X-CLIP grande, VideoPrism y SigLIP 2 juntos", True,
          "qué pasa en cada tramo (baile, vals, entrada, discurso…) con la media de X-CLIP grande, VideoPrism LvT "
          "grande (Google) y SigLIP 2 grande: en 27 tramos del XV 13-dic acierta 20 contra 15 de X-CLIP sola")
registrar(2357, "Las fotos se describen con Florence-2 grande", True,
          "Florence-2 grande en lugar de la base para decir qué se ve en cada foto cuando son demasiadas para Gemma: "
          "acierta quién tiene el micrófono y cuántas personas hay donde la base se equivocaba")
registrar(2358, "La voz se transcribe con Whisper large-v3 completo", True,
          "Whisper large-v3 completo en lugar del turbo: no inventa frases donde no hay voz («Gracias por ver el "
          "video») y entiende mejor los discursos al aire libre")
registrar(2359, "Los momentos clave con SigLIP 2 grande", True,
          "los momentos clave de cada toma (vals, pastel, brindis, beso…) salen de SigLIP 2 grande en vez de CLIP: en "
          "60 cuadros del XV y la boda acierta 14 momentos con 4 falsos, contra 5 con 7 falsos de CLIP")
registrar(2360, "El momento del día con SigLIP 2 grande", True,
          "preparativos, ceremonia o fiesta de cada toma con SigLIP 2 grande en vez de CLIP: reconoce la ceremonia al "
          "aire libre (11 de 18 cuadros contra 1 de CLIP)")
registrar(2361, "Dónde sale la festejada, con SigLIP 2 grande", True,
          "cuánto de cada cuadro es de la quinceañera o los novios, con SigLIP 2 grande en vez de CLIP: en 57 cuadros la "
          "ve en 25 de 30 con 5 falsos (CLIP 24 con 9) y, donde está segura (0,9), en 18 sin falsos (CLIP 12 con 5)")
registrar(2362, "Las fotos van en lotes a la IA de las tomas", True,
          "las fotos se leen en paralelo y van juntas al motor de CLIP, SigLIP y DINO (un pedido por lote en vez de uno "
          "por foto): la IA de las tomas mira las fotos más rápido, con el mismo resultado")
registrar(2363, "Discursos, prédicas y bendiciones en vivo, completos", True,
          "un momento en vivo con prédica, discurso, votos, bendición o brindis suena entero: ya no se callan las frases "
          "de en medio (la voz se cortaba y la música subía en cada hueco)")
registrar(2364, "Horizontal 1 con música de fiesta al final", True,
          "la Horizontal 1 suena con su épica y, hacia el final, cambia a la canción de fiesta del estilo; los huecos "
          "desde ese cambio van con tomas de la fiesta")
registrar(2365, "Intro de fotos en las verticales (opción)", False,
          "las plantillas verticales automáticas empiezan con 8 fotos del evento al golpe de su canción y la intro de "
          "composición dibujada en 9:16 (ráfaga, glitch, giro, luz o muro); después, solo tomas verticales")
registrar(2366, "Intro de fotos más corta en las horizontales", True,
          "en las horizontales automáticas cada foto de la intro dura un golpe (unos 5 s en vez de 11) y el tiempo que "
          "sobra va en planos de video al compás: el video arranca antes")
registrar(2367, "En vivo, solo lo que se dice", True,
          "en los videos de 15 y 30 min y la película, un momento en vivo de una prédica, unos votos o un discurso va "
          "desde un poco antes de la primera palabra hasta un poco después de la última (sin minutos de ceremonia "
          "callada alrededor); se eligen los mejores según el largo del video")
registrar(2368, "Cortes con más variedad en las verticales (propuesta 2)", False,
          "en las verticales automáticas, cuando hay 3 o más planos seguidos del mismo largo, dos se juntan en uno del "
          "doble: respiros entre las ráfagas, los cortes siguen en el compás")
registrar(2369, "Tomas de apoyo en los discursos largos", True,
          "en los videos largos, mientras alguien habla largo (prédica, discurso, bendición), una toma de apoyo de ese "
          "momento cada 12 s —caras, la gente, otra cámara— y vuelve a quien habla; la voz sigue entera")
registrar(2370, "Acercamiento en los discursos sin otra toma", True,
          "en los videos largos, cuando alguien habla largo y no queda otra toma de apoyo de ese momento, el corte es "
          "la misma toma acercada en el mismo instante (como una segunda cámara); los bailes siguen limpios")
registrar(2371, "Video de dron solo con lo bonito", True,
          "en el VIDEO DRON, pasados los 15 s, un momento que vale menos de la mitad del mejor (el dron flotando quieto, "
          "una vista fea) ya no entra para llenar los 30 s: el video dura un poco menos y solo con lo bonito")
registrar(2372, "Títulos de las intros de fotos más legibles", True,
          "detrás del nombre y su línea, un velo oscuro ancho y suave (no se ve como caja) que oscurece más cuanto más "
          "claro está el fondo: la letra script se lee sobre fotos claras, el sepia de la película o el mural")
registrar(2376, "Cualquier intro de fotos también en vertical", True,
          "(18-dic, la persona: «que cualquiera que se escoja se adapte a las plantillas horizontales o verticales») la "
          "intro elegida sale igual en 9:16: las 11 de composición con su diseño vertical y las de Ajustes (Zoom, B/N, "
          "Destello…) a pantalla completa. Apagada, en vertical salía la zoom (videos del programa) o la ráfaga (plantillas)")
registrar(2537, "El juez de los videos largos parte, corre o tapa con dron el plano malo sin recambio", True,
          "(22-dic, VISTO en el 30 min del XV 13-dic: a los 16:19 quedaban 15 s con el brazo del fotógrafo delante, "
          "«se queda: no hay con qué») cuando un plano malo de un video largo no tiene recambio: 1) se CORRE dentro de "
          "su toma a justo después o antes de lo malo si ahí está libre; 2) si mide 8 s o más se PARTE: se queda con "
          "su punta limpia más larga (3 s o más) y lo demás vuelve a buscar recambio; 3) lo que aun así queda malo se "
          "tapa con el DRON de ese mismo momento (un trozo entero, o dos mitades a cada lado de la parte limpia), "
          "empezando por lo más grave. Además, en los largos el juez usa TODA su memoria de cuadros del trozo (mancha "
          "seguida, o 3 cuadros malos que cubren el 40 %), no solo la muestra, y no propone de recambio un trozo que "
          "ya tiene por malo. Dos partes seguidas de una toma vuelven a ser un plano. El tráiler queda como estaba. "
          "Apagada, el plano malo sin recambio se queda entero")
registrar(2538, "Las fotos que pone el juez son de la hora del plano que quita", True,
          "(22-dic, VISTO en el 30 min del XV 13-dic: a los 17:28 el primer plano de la fiesta se cambió por 3 fotos "
          "repartidas por TODA la fiesta y el pastel salía antes del vals) cuando el juez de los videos largos cambia "
          "un plano malo por fotos, primero prueba con las fotos libres de ese momento MÁS CERCANAS en el reloj al "
          "plano que quita (las justas y dos de más), en el orden del día; solo si con esas no llena, usa las de todo "
          "el momento como antes. Apagada, las fotos se reparten por todo el momento")
registrar(2539, "El tráiler con música cristiana va sin voz original", True,
          "(22-dic, la persona, tras oír el tráiler del XV 13-dic: «cuando esté la música cristiana no se escucha "
          "porque la música tiene voz, además de que es poco tiempo para que un sermón entre o unas palabras: no debe "
          "tener voz») cuando a una plantilla horizontal automática de 3 min (Horizontal 1) se le cambia la música "
          "por la cristiana, que es cantada, ya no se le ponen las «voces clave» (las 2 frases del pastor o de los "
          "votos sobre la música): suena solo la canción con sus efectos. Horizontal 2, que conserva siempre su "
          "música, sigue con sus voces. Apagada, las voces clave se ponen también sobre la música cristiana")
registrar(2540, "El cambio de canción del tráiler cristiano, fundido, con fuerza y en un corte que se ve", True,
          "(22-dic, la persona, tras oír el tráiler del XV 13-dic: «el tráiler tiene un corte a otra música muy brusco "
          "y no lo difumina con un corte de otra toma». MEDIDO: la canción de fiesta entraba por su principio flojo, "
          "a -17…-29 dB contra los -13 de la que salía, y a mitad del vals: el corte de la plantilla a los 2:00 unía "
          "dos tomas que se ven igual) en la pista de «Música cristiana» de una plantilla horizontal: la canción que "
          "entra arranca donde YA suena con fuerza (no por su entrada suave) y sube 2 s hasta el corte; la que sale "
          "se apaga en 2,4 s terminando medio segundo después del corte y deja una cola de eco y reverberación debajo "
          "de la nueva; y el cambio se corre (hasta 9 s) al corte más cercano donde la imagen cambia de verdad (otra "
          "toma que no se ve igual ni desde el mismo sitio), con el golpe del diseño sonoro en ese mismo corte. "
          "Apagada, el cambio vuelve al corte de la plantilla con su cruce corto de 1,5 s")
registrar(2542, "El final del tráiler: la música deja su cola de eco y la imagen se funde a negro", True,
          "(22-dic, la persona: «mejora el final», «con un eco reverb para que suene calidad, también en los últimos "
          "segundos». MEDIDO: la música solo bajaba 2 s y la última toma de la Horizontal 1 llegaba al último cuadro "
          "a plena luz, sin fundirse a negro) con «Música cristiana», la última canción se corta en un golpe a unos "
          "3 s del final y queda sonando su cola de eco y reverberación hasta el último cuadro; y el último plano de "
          "una plantilla automática se funde a negro en esos mismos segundos. Apagada, la música se apaga con un "
          "fundido de 2 s y la última toma acaba al corte")
registrar(2541, "El video de dron, con su propia apertura", True,
          "(22-dic, la persona: «las intros del dron no me gusta que sea la misma intro de los videos horizontales») "
          "el VIDEO DRON ya no abre como los videos horizontales: el momento aéreo que abre los otros videos (y los "
          "que se ven igual) no entra en él, así que abre con otra imagen; y en vez del nombre, que es como abren los "
          "horizontales, entra una sola línea sobria (la frase del evento o la fecha y el lugar) con el diseño de las "
          "frases, sin golpe; el nombre queda para su tarjeta final. Apagada, abre con el nombre, como antes")
registrar(2543, "El tráiler horizontal cierra con fotos y el nombre", True,
          "(22-dic, la persona: «un final con fotos y el nombre de la quinceañera o que diga Mis XV») las plantillas "
          "horizontales automáticas (Horizontal 1 y 2) cierran con un clip de 8 fotos del evento —la misma composición "
          "de la intro elegida, con fotos que no salieron en ella, primero las de la persona festejada— y encima su "
          "nombre (o «Mis XV años» si no se escribió) con la fecha, que se queda hasta fundirse a negro; ocupa el "
          "último plano (4 a 8,5 s) y el golpe final de la música cae donde empieza. Cambia la regla de «fotos solo "
          "en la intro»: son 8 en la intro y 8 en el cierre. Apagada, cierra una toma de la fiesta, como antes")
registrar(2546, "El final del tráiler se elige en la página Horizontal", True,
          "(22-dic, la persona: «mejora el final», «dame propuestas») una pastilla «Final» junto a la de la intro abre "
          "los finales con su ejemplo en video: como la intro (de fábrica), cualquiera de las 11 composiciones de "
          "fotos o sin fotos (la última toma de la fiesta). Apagada, no se ve y cierra como la intro")
registrar(2544, "El plan no relee del disco lo que ya leyó", True,
          "(22-dic, la persona: «sigue mejorando… su rendimiento de análisis y juez». MEDIDO en el XV 13-dic: en cada "
          "plan se leía entero caras.json —51 MB— para sacar un diccionario chico, 0,6 s cada vez, y se compilaba "
          "build_trailers.py, 0,16 s) el alto de las caras se recuerda en el proceso y en un archivo chico aparte "
          "(caras_altos.json, vale mientras caras.json no cambie) y el código del plan se compila una vez. Apagada, "
          "el alto de las caras se lee otra vez del archivo grande")
# (23-dic, la persona: «mejora todas las secciones para que sea más sincronizado con datos reales») 2850-2854, MIRADO minuto a
# minuto el armado de su boda (09:58 a 12:05): lo que decía el registro y lo que enseñaba la página
registrar(2850, "«Lo que hace ahora» cuenta lo que pasa en ese momento", True,
          "(23-dic) mientras el juez miraba tomas la lista se quedó 68 minutos en «Escuché 110 de 118 videos», daba por armados "
          "tres videos que solo estaban planeados y decía «57 tomas estabilizadas» sin estabilizar ninguna. Ahora dice cuántos "
          "cuadros lleva el juez, qué video sale del render y de cuál es cada revisión, y lo que avanza cambia en su renglón "
          "en vez de llenar la lista; y la tarjeta de un video dice «Armando…» solo cuando se arma (lo decía hora y cuarto antes). "
          "En la sala de espera, lo mismo. Apagada, como antes.")
registrar(2851, "Las tomas de la cámara con reloj, con su imagen", True,
          "(23-dic) las cámaras Sony guardan la hora dentro del video y DaVinci la suma: el segundo 8 de una toma quedaba anotado "
          "como el 27.643. En la página esas tomas salían en negro mientras se armaba, se renderizaba y se masterizaba; en la "
          "vista previa de un video armado, también; y la última revisión decía que nadie las había mirado. Ahora se anota el "
          "segundo de verdad. Apagada, como antes.")
registrar(2852, "El tiempo que falta aprende de tus trabajos parecidos", True,
          "(23-dic) una boda con el video de 30 minutos se calculaba con lo que tardaron unos vídeos cortos: decía 39 minutos de "
          "render y fueron 7. Ahora pesan más los trabajos del mismo tamaño y los más nuevos, y en cuanto salen los primeros "
          "videos manda lo que están tardando. Apagada, la cuenta de antes.")
registrar(2853, "Renderizar: el plano, el orden y la imagen que de verdad salen", True,
          "(23-dic) al 20 % del video de 30 minutos la tarjeta decía «plano 32 de 161» y DaVinci iba por el 60; la lista ponía "
          "el largo el primero cuando sale el último; y las tomas grabadas con el celular acostado se veían de lado en la "
          "página, aunque en el video van derechas; y las horizontales de un vertical, por el centro y no por donde van. Ahora todo sale de la línea de verdad. Apagada, como antes.")
registrar(2854, "Cada video se llama igual en toda la página", True,
          "(23-dic) el mismo video era «TRAILER FINAL MI B…» en su tarjeta, «Plantilla 5» en la escena, «Trailer plantilla 5» en "
          "la línea y «Horizontal 2» en el plan; y cinco tarjetas seguidas decían lo mismo. Ahora es «Horizontal 2» en todas "
          "partes, «30 min», «1 min vertical» o «Dron». El archivo se sigue llamando como siempre. Apagada, como antes.")
registrar(2885, "Los avisos, enteros y sin tapar nada", True,
          "(23-dic) salían cortados con puntos suspensivos, encima de la escena y seis veces en el mismo trabajo («La IA y la "
          "hora no cuadran en 12 de las 114 tomas que la IA vio: lo que la IA ve sí va en el orden del día, así q…»). Ahora "
          "van arriba, entre el porcentaje y «Cancelar», dichos en claro y completos, cada uno una vez, y si llegan varios se "
          "leen uno tras otro. Apagada, como antes.")
registrar(2620, "La página del armado, en escenas con lo que de verdad pasa", True,
          "(22-dic, la persona: «mejorar las animaciones de los análisis y armando… que sean animaciones más "
          "impactantes y con datos reales») de Armar al final, cada paso tiene su escena propia, hecha con lo que el "
          "programa está haciendo en ese momento: nada inventado, y lo que falta no se dibuja. Apagada, las de antes")
registrar(2621, "Escena del juez: cada cuadro que mira, con su nota", True,
          "(22-dic) mientras el juez de la IA revisa las tomas del plan se ve el cuadro exacto que mira, la nota que le "
          "pone, lo que ve y, cuando rechaza una, cuál sale y cuál entra en su lugar. Apagada, la escena de antes")
registrar(2622, "Escena de DaVinci: las carpetas y la toma que escucha", True,
          "(22-dic) al preparar el proyecto, las tomas entran a sus carpetas y después se ve la toma que se está "
          "escuchando, con su sonido de verdad y lo que se dice en ella. Apagada, la escena de antes")
registrar(2623, "Escena de la línea: tu video armándose sobre su canción", True,
          "(22-dic) la línea de tiempo real: cada toma en su sitio y con su duración sobre la onda de la canción, los "
          "cortes que caen en el golpe, los sonidos y los títulos, y luego el video pasa entero a su ritmo mientras "
          "DaVinci sigue. Apagada, la escena de antes")
registrar(2624, "Escena de la revisión: cada toma comprobada", True,
          "(22-dic) antes del render, todas las tomas de cada video en una hoja que se va marcando con lo que la "
          "revisión encuentra, también los huecos que tapa. Apagada, la escena de antes")
registrar(2625, "Escena del render: el cuadro que sale ahora", True,
          "(22-dic) mientras DaVinci renderiza se ve la toma del segundo exacto que va saliendo, por dónde va y lo que "
          "falta. Quieta entre un avance y otro, para no quitarle tarjeta a DaVinci. Apagada, la escena de antes")
registrar(2626, "Escena del sonido: el volumen de tu video entrando en su punto", True,
          "(22-dic) al masterizar se ve el volumen de cada momento del video antes y después, la línea de -14 LUFS, el "
          "pico y lo que se comprobó. Se mide en el mismo paso de siempre. Apagada, la escena de antes")
registrar(2825, "El juez, a la vista desde que empieza a mirar", True,
          "(23-dic; VISTO en la boda 62: el juez miró 4.788 cuadros en 68 minutos antes de armar y la página se quedó en lo "
          "del análisis, casi vacía) su escena sale desde el primer cuadro: el que mira y su nota, de qué video es, cuántos "
          "lleva, cuántos deja fuera y por qué, y el día entero toma por toma. Apagada, como antes")
registrar(2826, "Armar: lo que DaVinci hace en ese momento", True,
          "(23-dic; VISTO en la boda 62: cinco minutos encuadrando a quien habla con la pantalla quieta) mientras la línea no "
          "está puesta se ve cómo se cuenta el video, capítulo por capítulo con sus tomas, y siempre qué se está haciendo y "
          "cuánto lleva. Apagada, como antes")
registrar(2827, "Revisar: los planos que quedan por mirar, con su imagen", True,
          "(23-dic; VISTO en la boda 62: «11 avisos» en un sello dorado, sin decir cuáles) cada plano por mirar sale en ámbar "
          "en su hoja y, al acabar, con su imagen, su minuto y su porqué. Apagada, el sello de antes")
registrar(2828, "Renderizar y masterizar: todos los videos y en qué va cada uno", True,
          "(23-dic; VISTO en la boda 62, con siete videos: el que se renderizaba no salía en la lista y dos no aparecían al "
          "masterizar) el que sale ahora siempre está a la vista, y de cada video se ve lo que ya pasó, lo que se le hace y, "
          "en ámbar, lo que pide mirarse. Apagada, como antes")
registrar(2829, "El final, con todos tus videos", True,
          "(23-dic; VISTO en la boda 62: salieron siete y el final enseñaba seis) el principal se estrena con el nombre del "
          "evento y los demás salen de él hasta su sitio, todos a la vista. Apagada, como antes")
registrar(2627, "Escena del final: el estreno de tu video", True,
          "(22-dic) al terminar, el video se estrena con cuadros sacados del archivo que quedó, su duración, su tamaño y "
          "lo que costó hacerlo, con una celebración corta; después queda quieta. Apagada, la escena de antes")
registrar(2606, "El juez dice también si se ve la cara y si está de espaldas", True,
          "Con una nota buena no lo decía, y lo que más se le escapaba era gente de espaldas. MEDIDO en 351 cuadros vistos "
          "a ojo: caza 114 de 133 malos en vez de 90, y no tarda más. Un plano así solo se cambia si hay otro mejor.")
registrar(2605, "La revisión del video terminado sabe lo que vio el juez", True,
          "(22-dic, la persona: «que no se le pasen tomas malas»; VISTO en el XV 19-dic: la revisión dijo «nada fuera de "
          "lugar» en tres videos con 14 planos malos) antes del render y con el video ya hecho, cada plano, tal como quedó "
          "en la línea, se cruza con lo que el juez de las tomas vio de él: lo malo que se quedó por no haber recambio "
          "sale con su segundo exacto (marcador, hoja REVISAR y registro), y la revisión pregunta primero por los planos "
          "que nadie había mirado. Menos de 1 s por video. Apagada, la muestra de antes, sin ese cruce")
registrar(2603, "Lo flojo también se cambia, si hay algo mejor", True,
          "(22-dic, la persona: «si sale gente se le ve la cara») cuando lo malo ya encontró recambio, el juez vuelve por "
          "los planos que pasan pero no gustan —gente de espaldas en más de la mitad de lo que miró, o ningún cuadro "
          "con más de un 6— y los cambia por otro trozo de su momento solo si su nota media sube un punto o más. Entre dos "
          "recambios parecidos gana el de más nota. No obliga: sin nada mejor, se quedan. Apagada, solo cambia lo malo")
registrar(2604, "En las plantillas, lo flojo también se cambia", True,
          "(22-dic, la persona: «si sale gente se le ve la cara») lo mismo que la 2603, pero en tus plantillas: cuando lo "
          "malo ya encontró recambio, el juez vuelve por los planos de espaldas o que no gustan y los cambia si hay otro "
          "claramente mejor de su momento. VISTO en la Plantilla 4 del XV 19-dic: tres planos más, uno de ellos una pista "
          "vacía que ahora es el vals con su papá. Sin nada mejor, se quedan. Apagada, solo cambia lo malo")
registrar(2602, "Con la duda, el juez mira otra vez", True,
          "(22-dic; MEDIDO en 120 planos ya entregados, con cinco cuadros de cada uno) el juez mira dos cuadros por plano; "
          "si el peor pasa por poco —un 5 o un 6—, mira también el final, que es donde se le escapaban: caza 12 de 21 "
          "malos en vez de 10, por un cuadro más en 1 de cada 4 planos. Y en lo que va en lento y en el cierre, un solo "
          "cuadro malo entre buenos lo mira otra vez antes de tirar la toma: ante el mismo cuadro la IA cambia de «pasa» "
          "a «malo» 5 de cada 100 veces, y por uno así el 1 min del XV 19-dic perdía su cierre con el pastel. Lo ya mirado "
          "no se repite. Apagada, solo los dos")
registrar(2608, "La toma de pie sube hacia la cara en las plantillas horizontales", True,
          "(22-dic, la persona: «sin cabeza, fuera»; VISTO en las plantillas 2, 4 y 5 del XV 19-dic: una toma grabada de "
          "pie que llena un video horizontal enseña solo un tercio de su alto, el del medio, y la quinceañera salía sin "
          "cabeza) la IA busca las cabezas en cada segundo de la toma y se ve el tercio donde está la de la persona "
          "principal; el juez mira ese mismo trozo. MEDIDO en 44 trozos de las 11 tomas de pie: cambian 30, casi todos de "
          "cuerpos cortados a gente con su cabeza. Si el centro ya la enseña, si no sale nadie o si el plano va de una "
          "cosa, queda como siempre; sin la IA grande, por las caras. Apagada, siempre el tercio del medio")
registrar(2607, "El recambio no repite lo que se acaba de ver", True,
          "(22-dic; VISTO en el vertical de 1 min del XV 19-dic: en lugar de un plano malo entró la misma caminata por la "
          "iglesia de dos planos antes) lo que el juez pone en lugar de una toma mala sale, si hay otra, de una toma que no "
          "se vea en los 3 planos de cada lado: de 55 recambios, 18 repetían; ahora 5. Y que tampoco se vea igual que ellos "
          "(dos tomas distintas de ella de perfil ante el altar): con el mismo plan, en los de 1 min de 2 a ninguno y en el "
          "de 15 de 4 a 2. Apagada, solo evita la de al lado")
registrar(2609, "El baile cuenta como lo más movido de la fiesta", True,
          "(22-dic; MEDIDO en dos XV: la imagen se mueve entre 3 y 4 veces más en el baile que en el vals) al repartir las "
          "tomas de una plantilla según la fuerza de la canción, el baile no estaba en la tabla y contaba como una sala "
          "vacía. Ahora vale lo que se mueve. Apagada, como antes")
registrar(2601, "Ningún plano se queda sin que el juez lo mire sin decirlo", True,
          "(22-dic; VISTO en el XV 19-dic: la IA grande dejó de contestar a media revisión y 7 de los 37 planos de la "
          "Horizontal 1 pasaron sin que nadie los mirara, dos de ellos malos) el juez espera a que la IA vuelva y mira lo "
          "que faltaba; lo que aun así se quede sin mirar sale en el registro y en el aviso con su segundo exacto y su "
          "porqué (el video no está en su carpeta, la IA no contestó). Apagada, pasa en silencio")
registrar(2600, "El juez mira la toma como se va a ver, ya recortada", True,
          "(22-dic; VISTO corte por corte en el XV 19-dic: 9 de los 30 planos del vertical de 1 min salieron malos —la "
          "festejada fuera del cuadro, una espalda, la pista vacía— y el juez les tenía un 8 o un 9, porque miraba la "
          "toma entera y el vertical enseña un tercio de su ancho) en los verticales mira la franja exacta que se va a "
          "ver, y en las plantillas horizontales, la toma de pie tal como llena el cuadro (sin cabezas cortadas). Cada "
          "recorte se recuerda aparte: lo ya mirado no se repite. Apagada, mira la toma entera")
registrar(2589, "Los minutos de los videos largos, donde hay video", True,
          "(22-dic) en los de 15, 30 y 45 min y en la película cada parte del día recibe los minutos que su video "
          "aguanta: una sola toma larga de la misa ya no cuenta como 15 minutos, una coreografía cuenta entera y lo que "
          "sobra del resumen se reparte. Una parte del día sin ningún video dura lo que dan sus fotos. Si aun así quedan "
          "dos planos seguidos de la misma toma, el segundo sigue donde acaba el primero o va otra toma en medio. MEDIDO en seco con dos XV: cortes seguidos a la misma toma, de 6 a 0 "
          "en el de 30 min y de 21 a 0 en el de 45 del 19-dic; lo malo a la vista en el de 15, de 107 a 32 s; la nota del "
          "plan, de 58 a 74 (30 min) y de 56 a 70 (45). Apagada, como antes")
registrar(2588, "El vertical la sigue a ella", True,
          "(22-dic) al recortar una toma horizontal para el vertical, la franja sigue la cabeza de la festejada aunque esté "
          "de perfil o de espaldas y no se le reconozca la cara (antes seguía a las caras que hubiera, o el vuelo del "
          "vestido). De quienes se le parecen gana la que se ve más grande, y una invitada cortada en la orilla ya no se "
          "lleva la franja. MEDIDO a ojo en los 28 planos del vertical de 1 min del XV del 19-dic: 14 mejor encuadrados, "
          "14 iguales y ninguno peor. Apagada, como antes")
registrar(2587, "Las fotos de la intro y del final se hacen a la vez", True,
          "(22-dic) los clips de fotos de la intro y del final se preparan mientras se mide lo demás, en vez de uno tras otro. Son los mismos archivos (misma huella). MEDIDO: unos 30 s menos por versión de 1 min y 40-47 s menos por plantilla horizontal. En el modo liviano, como antes.")
registrar(2586, "Que se le vea la cara", True,
          "(22-dic) un trozo donde sale la festejada de espaldas, a oscuras o de lejos vale menos (0,7) y uno donde se le ve la cara, más (hasta 1,15). MEDIDO en seco en dos XV, las 7 horizontales y las verticales: planos con ella sin cara de 140 a unos 70; en el de 1 min, del 19 % al 7 % del tiempo. En los de 15, 30 y 45 min pesa menos (0,85), para no repetir tomas.")
registrar(2585, "Cierra con ella", True,
          "(22-dic) el último plano elige primero y prefiere un momento donde a ella se la ve bien, aunque el resumen tenga que ceder su toma. VISTO: el 1 min del XV del 13-dic cerraba con niños bailando y el del 19-dic con la pista casi vacía; ahora cierran con ella. En las plantillas automáticas, si el último plano repetiría lo ya visto de su toma, va otro.")
registrar(2584, "Abre con ella", True,
          "(22-dic) los primeros planos de los videos del programa enseñan a la festejada en cuanto hay una toma buena de ella (VISTO: el 1 min del 13-dic abría con un hombre que sale de cuadro).")
registrar(2583, "Cámaras lentas repartidas", True,
          "(22-dic) ninguna toma va más de 2 veces en cámara lenta, ni dos pegadas, y se prefieren los momentos con ella de cara. MEDIDO: una toma llegaba a 6 lentos; lentos pegados 27 -> 17.")
registrar(2582, "La fiesta de las plantillas, con más planos y sin final eterno", True,
          "(22-dic) en las plantillas automáticas la fiesta corta más seguido y el último plano no se alarga. MEDIDO: planos de fiesta 52 -> 60 y 46 -> 50; el final de 14 s pasa a 4 s. Va junto con la 2580. En las verticales AUTOMATICO, un plano largo lleva siempre su toma de apoyo si hay con qué, y a la mitad (AUTOMATICO 2: de 9 fallos a 7).")
registrar(2581, "El día en orden y sin repetir tras el juez", True,
          "(22-dic) los cambios de última hora no devuelven la historia a la noche en plena misa ni ponen seguidos dos planos casi iguales, y cuentan todas las veces que ya salió una toma (el cierre también: máximo 2). Tampoco ponen una foto que ya sale (VISTO: la misma dos veces seguidas en el de 15 min del 13-dic).")
registrar(2580, "Los cortes de las plantillas automáticas, en el golpe", True,
          "(22-dic) cada corte de la plantilla automática horizontal cae en un golpe de su canción. MEDIDO: cortes en el golpe del 42-50 % al 100 %; en el primer tiempo del compás, del 15 % al 62-86 %.")
registrar(2573, "Votos, papás y brindis ganan a la charla", True,
          "(22-dic, pendiente de la boda del 14-nov: el de 30 min prefirió una vez una charla a los votos) cada voz "
          "se clasifica por lo que DICE: votos, palabras de los papás, brindis, oración, prédica, avisos del "
          "animador o charla. Las palabras del acta y los discursos sin una palabra de cariño ni un nombre ya no "
          "cuentan como momento importante, y un anuncio que solo menciona el brindis deja de pasar por brindis. "
          "MEDIDO con 140 pasajes de los eventos ya oídos: la charla que pasaba por importante baja de 2 de 30 a 0, "
          "y votos, papás, brindis y oración siguen entrando los mismos. Lo ya transcrito no se rehace. Apagada, "
          "como antes")
registrar(2574, "La nota de cada voz sale de lo que dice", True,
          "(22-dic) en los videos largos las voces se ordenaban por una nota de la IA que ponía una charla por "
          "encima de unos votos; ahora manda la clase (votos, papás, brindis, oración, prédica, avisos, charla) y "
          "la IA solo desempata dentro de la misma. MEDIDO en seco: los votos ganan a la charla el 100 % de las "
          "veces (antes el 73 %); la boda del 14-nov pasa de no llevar ninguna voz en el de 15 y el de 30 min a "
          "llevar sus votos (35 y 39 s). Apagada, como antes")
registrar(2560, "Momentos clave: ve el brindis, el baile y el abrazo, y ya no inventa velas", True,
          "(22-dic, medido a ojo en dos XV y una boda: 463 cuadros de video y 128 fotos) la IA que busca los momentos "
          "clave marcaba «velas» a la festejada en misa o junto a una fogata y «baile sorpresa» a cualquier pareja "
          "bailando, y casi nunca veía el brindis de la familia. Con once frases más y juntando lo que es bailar, las "
          "marcas ciertas pasan de 141 a 226 y las falsas de 114 a 42 (en las fotos que cambian, de 69 a 12). Vale para "
          "el material nuevo. Apagada, como antes")
registrar(2561, "Acciones: una segunda opinión y «ninguna de estas»", True,
          "(22-dic, medido a ojo en 362 trozos de dos XV y una boda) las IA que dicen qué pasa en cada toma (vals, "
          "entrada, pastel, brindis…) tenían que elegir siempre una de 14, y a la gente sentada, en misa o posando "
          "le ponían «vals» o «entrada». Ahora cuenta también lo que SigLIP 2 vio del cuadro entero y pueden decir "
          "«ninguna de estas». Aciertan en 285 de 362 (antes 175) y, de lo que el armado usa, es verdad el 79 % "
          "(antes el 59 %), sin dejar de ver nada de lo que ya veían. Vale para el material nuevo. Apagada, como "
          "antes")
registrar(2562, "Las acciones, ocho trozos por pasada", True,
          "(22-dic) los cuadros suben una sola vez a la tarjeta y ahí se preparan para cada IA, y se miran ocho "
          "trozos a la vez en lugar de uno. MEDIDO: de 295 a 187 milésimas por trozo con la misma acción en 252 de "
          "255, y a 78 con la 2561. En una tarjeta chica, la misma en 98 de 98. Si falta memoria, de uno en uno como "
          "antes. Apagada, como antes")
registrar(2563, "Las acciones leen solo los cuadros clave del video", True,
          "(22-dic) para mirar 2 cuadros por segundo se abrían los 60; ahora solo los que el video guarda completos, "
          "sin la tarjeta y mientras los modelos cargan, y una toma de hasta 20 min se mira entera (antes, 6 min "
          "repartidos). MEDIDO: 17 min de video, de 31 a 12 s, y en 4K de 1,3 a 0,3 s por toma, acertando igual (107 "
          "contra 108 de 140). Con la 2561 y la 2562, las acciones del XV del 19-dic pasan de 336 a 137 s. Un video "
          "sin cuadros clave bien repartidos se lee como antes. Apagada, como antes")
registrar(2564, "Momentos clave: los cuadros se preparan en la tarjeta", True,
          "(22-dic) achicar y preparar cada cuadro para las tres IA que lo miran costaba en el procesador más que "
          "mirarlo; ahora se hace en la tarjeta. MEDIDO en 12 tomas: de 1,8 a 1,3 s por toma y la etapa de 26,7 a "
          "24,0 s, con la misma huella (0,998) y los mismos aciertos. Si falla, como antes. Apagada, como antes")
registrar(2565, "Las caras se leen sin arrancar la tarjeta seis veces por toma", True,
          "(22-dic) para sacar los 6 cuadros de cada toma se encendía seis veces el lector de la tarjeta; en los "
          "videos de hasta 1080p ahora los abre el procesador. MEDIDO en 50 videos: de 34,7 a 20,5 s, y exactamente "
          "las mismas caras. Apagada, como antes")
registrar(2566, "El protagonista ya no depende del nombre de los archivos", True,
          "(22-dic) las caras se juntaban por persona en el orden de los nombres, y en un evento casi sin fotos eso "
          "cambiaba quién salía de protagonista: barajando los nombres, en 16 de 60 veces era la mamá o la hermana, "
          "y en una boda sin fotos fallaban los novios en 30 de 60. Ahora empieza por las caras que más se repiten: "
          "siempre la festejada y siempre los novios. En el XV del 19-dic, de 10 videos con ella y 3 de otra persona "
          "a 14 y ninguno. Con más de 200 fotos con cara queda igual que antes. Apagada, como antes")
registrar(2567, "La IA de las acciones carga solo lo que usa", True,
          "(22-dic) para mirar las acciones se volvían a cargar también CLIP y SigLIP 2, que con la 2561 ya no miran "
          "nada. Con esta solo se cargan si alguien los pide. MEDIDO: enciende en 7 s en vez de 19 (36 si aún no se "
          "leyeron del disco) y ocupa 4 GB menos de tarjeta, con la misma acción en los 1.218 trozos del XV del "
          "19-dic. Con las otras tres, la etapa entera de las acciones pasa de 336 a 117 s. Apagada, como antes")
registrar(2568, "«Ninguna de estas» también quita velas y baile inventados", True,
          "(22-dic) si las IA de las acciones dicen que en esos 4 segundos no pasa ninguna de las 14 (mejora 2561), "
          "el momento «velas» o «baile» que CLIP marcó ahí se quita. MEDIDO a ojo en dos XV y una boda: quita 15 "
          "marcas y solo una era verdad (las nueve «velas» eran luces del salón o una fogata); de 463 cuadros "
          "revisados, los falsos bajan de 39 a 31 con los mismos 227 aciertos. Vale para el material nuevo. Apagada, "
          "como antes")
registrar(2570, "El oído deja de inventar risas y vítores", True,
          "(22-dic) las dos IA que escuchan cada toma ahora deciden juntas: una dice cuánto se parece al sonido "
          "menos cuánto se parece a hablar, a música o a ruido, y la otra confirma en el mismo momento. MEDIDO en "
          "el XV del 19-dic (50 tomas, 81 min), mirando cuadros y espectrograma: vítores inventados de 23 a 1, "
          "risas inventadas de 30 a 0 y aplausos inventados de 2 a 0; y de los que sí suenan oye 12 de 14 aplausos "
          "(antes 11) y 14 de 17 vítores, casi todos seguros. Lo ya escuchado no se repite. Apagada, como antes")
registrar(2571, "El oído lee el audio una vez y escucha por lotes", True,
          "(22-dic) una sola lectura del video para las dos IA, la siguiente toma se lee mientras se escucha esta, "
          "32 trozos a la vez en la tarjeta en media precisión (menos si queda poca memoria) y el repaso fino solo "
          "donde puede haber algo (1 de cada 6 trozos). MEDIDO: las mismas 50 tomas (81 min), de 193 a 31 segundos "
          "(46 si el motor arranca en frío), con el mismo resultado. Apagada, de 8 en 8 y en precisión entera")
registrar(2578, "Quién habla: por lo que dice, no por nombrar a Dios", True,
          "(22-dic) en la ficha de cada toma, los papás, los novios y el maestro de ceremonias salían como "
          "oficiante por nombrar a Dios en la ceremonia. Medido con 195 frases de los eventos guardados: decía "
          "quién habla en 49 (76 % bien); ahora en 93 (95 % bien). Distingue oficiante, notario, novios, papás y "
          "parientes, maestro de ceremonias, quien brinda y quien da la bendición")
registrar(2590, "Una toma se tira entera solo con dos testigos", True,
          "(22-dic, medido a ojo en las 50 tomas del XV del 19-dic) «TOMA MALA, NO USAR» salía con una sola pregunta de "
          "la IA, que contesta por la toma entera. Ahora también cuenta lo que ella misma dijo cuadro por cuadro: si casi "
          "todos sirven, la toma se recorta en vez de tirarse; y si casi todos son invitados sin cabeza y no sale la "
          "festejada, no entra. Tomas que sirven y se tiraban enteras: de 8 a 2; malas que entraban: de 1 a 0. En tres "
          "eventos, tiradas enteras de 21 a 11. Apagada, como antes")
registrar(2591, "Un trozo bueno no se pierde por una palabra repetida", True,
          "(22-dic) al ver la toma de principio a fin, la IA repetía «techo» o «borrosa» en media toma aunque, preguntada "
          "por ese mismo segundo, decía que sí sirve. Ahora ese segundo se queda (lo de espaldas y lo que apunta al "
          "piso siguen fuera). Con la 2590, lo bueno que se encuentra sube del 85,3 al 86,9 % y lo malo que entra baja del 12,9 al "
          "12,6 %. Apagada, como antes")
registrar(2592, "La hora de una toma suelta sale de su nombre original", True,
          "(22-dic; en el XV del 19-dic, la festejada en la calle y la fachada de la iglesia, grabadas a las 16:07 y las "
          "16:11 cuando casi nadie grababa, pasaban a la mitad de la misa) si el celular escribió la hora en el nombre del "
          "archivo y cae dentro del día, se le cree. Apagada, como antes")
registrar(2593, "Iglesia y fiesta, bien separadas aunque no haya preparativos", True,
          "(22-dic; en los dos últimos eventos los cortes del día salían corridos: iglesia 18:12 y fiesta 20:05 en vez de "
          "14:01 y 18:12) sin tomas de preparativos, el día se parte por lo que la IA vio en cada toma, y lo que dice al "
          "verla entera corrige la primera mirada. Momento bien puesto: de 48 a 50 de 50 tomas; en la boda del 19-dic, 65 "
          "archivos dejan de estar en la iglesia. Planos en el capítulo equivocado en los videos de 1, 3, 15 y 30 min: de "
          "3, 2, 4 y 4 a ninguno. Apagada, como antes")
registrar(2594, "Analizar sin esperas: las medidas van mientras la IA mira", True,
          "(22-dic) la calidad y el sonido de fondo de cada toma, y si viene de cabeza o de lado, se miden mientras la IA "
          "grande trabaja (antes la tarjeta esperaba 2 min), y Florence ya no se carga solo para las 9 capturas de la "
          "intro. El resultado es idéntico. "
          "Rearmar un evento ya analizado tampoco apaga la IA grande. En un equipo liviano o con disco lento, como antes")
registrar(2595, "Fuera entera, solo si de verdad no se ven las cabezas", True,
          "(22-dic) una toma quedaba descartada por «gente sin cabeza» aunque la toma entera lo desmintiera (el arco de "
          "flores con luces del XV del 19-dic). Descartadas de más: 1 en ese XV, 2 en el del 13-dic y 1 en la boda. "
          "Apagada, como antes")
registrar(2596, "Los datos de cada toma dicen la verdad y se encuentran", True,
          "(22-dic, medido en 50 tomas) el RESUMEN y las palabras clave ya no llevan lo que un cuadro suelto creyó ver: "
          "un beso, unas lágrimas, un vals o un brindis necesitan otro testigo. Fuera también lo que llevan todas (sirve, "
          "enfoque normal, música del lugar) y dentro lo que se busca: cámara fija o en movimiento (medida: acierta 46 de "
          "50, antes 31), toma mala, vertical, buena completa. De 17,9 a 11,6 palabras por toma; ciertas, el 97 % (antes "
          "69 %). Y el nombre del archivo dice siempre qué se ve (callaba en 72 de 139 tomas); lo ya nombrado no se "
          "renombra por eso. Una copia sin su carpeta oculta ya no conserva las palabras viejas. Apagada, como antes")
registrar(2597, "El capítulo de cada toma, con testigos", True,
          "(22-dic) entrada, vals, brindis, baile… se decidía con dos cuadros sueltos: la misa entera decía «entrada». "
          "Ahora suma lo que la IA dice de la toma entera, en cuántos cuadros se ve, lo que ve CLIP y lo que se oye. "
          "Capítulos bien puestos en tres eventos: de 100 a 137 de 139. Apagada, como antes")
registrar(2598, "Los datos de cada toma, en las columnas de DaVinci", True,
          "(22-dic) escena, plano, toma, cámara, quién sale, palabras clave, descripción y el mejor trozo de cada toma, "
          "listos para las columnas del Media Pool y para las carpetas inteligentes. Apagada, como antes")
registrar(2599, "En las tomas largas, uno de cada dos cuadros", True,
          "(22-dic) en las tomas de un minuto o más la IA grande mira un cuadro sí y uno no; el de en medio solo se "
          "pregunta si sus dos vecinos no dicen lo mismo o hay algo breve (un beso, los anillos, el pastel, el brindis). "
          "MEDIDO en cinco eventos: 20-24 % menos de preguntas, ningún veredicto cambia y se pierden 11 s buenos de "
          "12.100. Lo ya analizado no se repite. Apagada, todos los cuadros")
registrar(2575, "Voz limpia con la IA grande (en prueba)", False,
          "Las voces que suenan en el video se limpian con Mel-Band RoFormer, que separa la voz de la música y del "
          "ruido, en vez del aislamiento de DaVinci. Medido: la voz sobresale 23 dB en vez de 13, con el lugar "
          "dejado 18 dB más bajo para que no suene a estudio. Nace apagada: falta que la persona oiga los pares de "
          "muestra y una prueba en DaVinci. Sin tarjeta o sin el modelo, todo queda como hoy.")
registrar(3051, "La voz, sin la música ni la gente de alrededor", True,
          "(25-dic) las voces que van sobre la canción se limpian con Voice Isolator 1.5 (Inworld, diciembre de 2026) en "
          "vez del aislamiento de DaVinci. Medido con voces de texto sabido sobre el sonido real de una boda: con la "
          "música igual de fuerte la voz queda 13 dB por encima (sin limpiar, 2 por debajo; la IA de antes, 10) y entre "
          "la gente 13 (antes 7). El lugar se queda 18 dB más abajo, para que no suene a estudio. Sin tarjeta, sin el "
          "modelo o si algo falla, la limpia DaVinci como siempre")
registrar(3052, "Los discursos en vivo, también limpios", True,
          "(25-dic) los votos, los discursos y la prédica que suenan con su propio sonido salían tal cual, con el viento, el "
          "murmullo y la música del salón encima. Ahora pasan por la misma IA; el lugar solo baja 14 dB y, donde la gente "
          "aplaude, grita o ríe, casi nada: eso es parte del momento. Los bailes no se tocan. Apagada, como antes")
registrar(3054, "Quién habla, sin confundirse", True,
          "(25-dic) quién dice cada frase lo oye Nemotron 3 (NVIDIA). Medido en seis diálogos armados con voces de una boda: "
          "acierta el 99,6 % del tiempo y siempre cuántas personas son (pyannote, 90,6 %); y en la iglesia que retumba separa "
          "al sacerdote, al novio y a la novia, que antes salían como la misma voz. Va también sin tarjeta gráfica y, a "
          "diferencia de la de antes, puede ir en el instalador. Apagada o sin el modelo, como antes")
registrar(3053, "Lo que se dice, mejor escrito", True,
          "(25-dic) los votos, la misa y los discursos los escribe Cohere Transcribe 2.0 en vez de Whisper. En una iglesia con "
          "eco Whisper ponía «la voluntad que traen contra el matrimonio» y ella «de contraer matrimonio». Pide una tarjeta con "
          "6,5 GB libres; sin ella, sin el modelo o si no arranca, escribe Whisper. Lo ya escuchado no se vuelve a escuchar")
registrar(3072, "Una sombra suave tras el título, si lo de detrás es claro", True,
          "(25-dic, la persona: «sombra sutil, leve») solo alrededor de las letras y solo donde lo que hay detrás es blanco o muy claro (el vestido, el "
          "velo): ahí un título blanco casi no se leía. La imagen no se apaga")
registrar(3102, "Textos en movimiento en todas las plantillas", True,
          "(27-dic, la persona: «agrega motion graphics a las plantillas») las frases escritas a mano y la palabra grande detrás de la gente, también en las "
          "demás horizontales, en las verticales (dos como mucho en un reel) y en los videos del programa. Se apagan plantilla por plantilla con «Poner "
          "captions». Apagada, solo en la Horizontal 2")
registrar(3103, "La canción de fiesta entra con la fiesta", True,
          "(27-dic, la persona: «mejora la edición de las plantillas») en las horizontales automáticas, donde la canción cambia o sube entran los novios (o la "
          "festejada) al salón; la bendición en la casa y las fotos de antes se cuentan antes. Y lo que tapa el cierre de fotos no gasta tomas. En los de "
          "15, 30 y 45 min, un rezo o el sacerdote ya no suenan sobre la fiesta (el video volvía con ellos a la casa) ni entra ahí nada de antes")
registrar(3104, "La fiesta, al ritmo", True,
          "(27-dic) en esa parte, un plano por compás y algunos de medio, con los instantes que la IA vio mejor (los brazos arriba, las risas) y solo si están "
          "nítidos; cada escena (brindis, ramo, pastel, baile, hora loca) tiene su rato y ninguna se lo come todo. En los de 15, 30 y 45 min, los planos "
          "borrosos o flojos de lo que va al ritmo y las fotos de alguien bebiendo de la botella dejan su sitio a otros mejores de esa noche")
registrar(3105, "Ni la misma escena una y otra vez, ni objetos para abrir", True,
          "(27-dic) una escena grabada en un solo sitio llena como mucho su parte del video, el avance del principio lleva cada plano de otra escena, y un reel "
          "vertical abre con lo más bonito de ella o de los novios, no con la mesa de los zapatos. En los de 15, 30 y 45 min, igual en el resumen del "
          "principio (la bendición en la casa salía en 12 planos seguidos), y los detalles de los preparativos van repartidos y no en fila")
registrar(3106, "Los sonidos de lo que se ve, en todas las plantillas", True,
          "(27-dic, la persona: «mejora los SFX») campanas, gente que celebra y aplausos de verdad donde se ven, también en las demás automáticas; un lápiz "
          "bajito cuando una frase se escribe, y un aire cuando entra un gráfico. Sin golpes graves en las cámaras lentas. En los de 15, 30 y 45 min, solo "
          "donde manda la música: la gente celebrando, si el oído la oyó en esa toma, y nada donde suena el evento")
registrar(3107, "Tres imágenes a la vez en la fiesta", True,
          "(27-dic, la persona: «agrega más motion graphics») en las horizontales automáticas, tres instantes de la fiesta entran uno tras otro al golpe de la "
          "canción, en tres columnas que siguen la cara de los novios. Ahí caben enteras las tomas verticales. En el de 15 min, una vez; en el de 30, dos; "
          "en el de 45, tres: siempre con otras tomas y nunca sobre un baile o algo que va en vivo")
registrar(3108, "Un marco fino que se dibuja solo", True,
          "(27-dic) una línea blanca rodea la imagen y se va, con un icono de línea en medio: anillos en los votos, copas en el brindis, un corazón o una corona "
          "en los preparativos. Uno por capítulo (en un reel, uno), nunca sobre un texto. En los de 15, 30 y 45 min, al entrar cada una de esas escenas, en "
          "un plano que no vaya en vivo")
registrar(3151, "Los videos horizontales, en 4K de verdad", True,
          "(27-dic, la persona: «mejora la calidad del video») el material es 4K y el video salía en 1080p. Encendida, la línea entera se renderiza en 4K: más "
          "detalle en la piel, la ropa y las flores. Pesa el doble y tarda casi igual. Los verticales, para redes, siguen en HD. En un equipo modesto no entra. "
          "Apagada, todo en 1080p")
registrar(3150, "Las tomas de pie llenan la pantalla en los videos largos", True,
          "(27-dic, la persona: «mejora la calidad del video») lo grabado con el celular de pie llena la pantalla a la altura de la cara, como en las plantillas "
          "cortas. Antes entraba entero y DaVinci estiraba los lados: brazos y piernas hechos una mancha. Una toma en 4K no pierde nitidez. Apagada, como antes")
registrar(3130, "El de 45 min, sin la tarjeta final en medio del baile", True,
          "(27-dic, VISTO) el de 45 min se arma sobre la línea de 30, y su tarjeta con los nombres y la fecha salía en 29:53, encima del primer baile, con su "
          "brillo. Todos acaban en una toma que se funde a negro: esa tarjeta sobra. Apagada, como antes")
registrar(3101, "Horizontal 2: los textos en movimiento", True,
          "(26-dic, la persona eligió «el 3 con el 2, variado, que se lea bien») las frases se escriben solas, como a mano, y en los momentos grandes la palabra "
          "fuerte sale enorme detrás de la gente. Cada una mira lo que tiene debajo y va donde mejor se lee; la grande solo entra si la gente tapa "
          "una quinta parte como mucho. Ninguna letra va sobre una cara: si no hay hueco, esa frase no sale. Apagada, los textos de antes")
registrar(3100, "Horizontal 2: el sonido de lo que pasa", True,
          "(26-dic, la persona: «hay SFX que no cuadran… acorde a lo que pasa») cada sonido sale de lo que se ve: campanas en la iglesia, gritos cuando vuela "
          "el ramo y al salir, aplausos con el pastel (los de los propios invitados si se grabaron limpios). Solo grabaciones de verdad, sin golpes sobre los "
          "abrazos ni nada encima de una voz. Apagada, los golpes y aires de antes")
registrar(3075, "Todas las voces, sin eco", True,
          "(25-dic, la persona: «todas las voces deben estar sin eco») el eco solo se quitaba a lo dicho en una iglesia que retumba mucho. Ahora, "
          "a todo el que habla: los votos, la prédica, los discursos y los brindis, sobre la canción y en vivo. Si al quitarlo se "
          "perdiera parte de lo dicho, esa voz se queda como estaba. Tarda 0,6 s por segundo de voz, una sola vez. Apagada, solo en la iglesia")
registrar(3074, "La voz grabada muy bajito, a su volumen", True,
          "(25-dic, la persona: «en la Horizontal 2 los votos no se escuchan») los votos dichos de espaldas a la cámara se grabaron casi en un "
          "susurro y DaVinci solo sube 12 dB por clip: quedaban debajo de la canción. Ahora se suben antes en su propio archivo, y en las "
          "plantillas la voz va según lo fuerte que suena su canción. Apagada, como antes")
registrar(3073, "El tiempo que falta, con los videos que de verdad salen", True,
          "(25-dic, la persona: «ya hay un evento analizado y dice 30 minutos… y termina todo en 7») se contaba un vertical que no salía y "
          "los proxies apagados, no se contaban la plantilla ni el video del dron, y un solo día en que el juez tardó 20 minutos valía "
          "para todos los siguientes. Ahora se cuentan los videos que van a salir, lo raro de un día no manda y pesan más los trabajos "
          "contados así. Apagada, la cuenta de antes")
registrar(3057, "Menos eco en la iglesia", True,
          "(25-dic) a los votos, la prédica y la bendición dichos en una nave que retumba se les quita la mayor parte del eco con RE-USE "
          "(NVIDIA, 40 MB), detrás de la IA que separa la voz. Medido en cinco trozos de una ceremonia: detrás de cada frase quedan 10 dB "
          "menos de eco, y la voz suena más clara y algo menos grave. Lo dicho muy bajito queda un poco más bajo: la IA que escribe se "
          "equivoca en 31 palabras de 236 (con el eco, 23). Tarda 0,65 segundos por cada uno de voz, una sola vez. Encendida el 25-dic: la persona oyó los votos con y sin eco y los quiso sin eco")
registrar(3061, "Las personas enteras, también de espaldas", True,
          "(25-dic) sin la IA grande, el vertical busca a la festejada o a la novia con D-FINE y ViTPose++ (Apache-2.0) en vez de "
          "YOLO26, que por su licencia no puede ir en el instalador. Medido en 62 planos de una boda, a ciegas: en 42 sale el "
          "mismo encuadre, en 14 queda mejor (la novia de espaldas en el altar, el novio con su mamá, el papá con ella) y en 6 da "
          "igual; en ninguno queda peor. Apagada o sin los modelos, el vertical se guía por las caras")
registrar(3062, "Un juez que cabe en tarjetas de 8 GB", False,
          "(25-dic) d3 (Apache-2.0, 4 GB) puede juzgar los planos donde la IA grande no cabe. APAGADA: falta conectarlo al juez del "
          "plan y verlo en un armado real. Apagada o sin el modelo, como antes")
registrar(3063, "Nadie sin cabeza, medido", False,
          "(25-dic) mide a qué altura tienen los ojos quienes mandan en el cuadro y avisa si se quedan fuera. APAGADA: falta "
          "conectarla al juez del plan. Apagada o sin los modelos, como antes")
registrar(3064, "Los capítulos que se escapaban", True,
          "(25-dic, MEDIDO a ojo, toma por toma, en ocho eventos) el brindis de pie, el ramo en tomas cortas, la firma de las bodas civiles, "
          "la salida por el pasillo y los novios bailando solos llevan su capítulo; y la familia de pie con las copas ya no es «primer "
          "baile». Con lo que ya está guardado, sin volver a mirar nada. Apagada, como antes")
registrar(3065, "Una IA que mira, donde la grande no cabe", False,
          "(25-dic) en tarjetas de 10 y 11 GB, donde Gemma 4 12B no cabe, mira las tomas Gemma 4 E4B (5 GB, Apache-2.0) con las mismas "
          "preguntas. Donde la 12B cabe, manda ella. APAGADA: en prueba, y el 8-dic se decidió no usar IA chicas")
registrar(3066, "Donde la IA grande no cabe, mira la vista ligera", True,
          "(25-dic) en tarjetas de 10 y 11 GB con los archivos de la IA grande en el disco, el programa la esperaba a ella y no miraba "
          "nadie las tomas: ni el techo, ni el piso, ni a quien sale sin cabeza. Apagada, como antes")
registrar(3071, "Una sola IA de caras para todos", True,
          "(25-dic, MEDIDO con cuatro eventos y 8.141 caras) a cada quien se le reconoce con SFace (Apache 2.0, la que ya va en el "
          "instalador) con los ojos, la nariz y la boca afinados: de las 1.179 veces que salen la novia, el novio o la festejada acierta "
          "1.082 (antes 956) y confunde 12 (antes 27). Lo ya analizado sigue valiendo: no se vuelve a mirar. En la PC que tenga ArcFace "
          "(1.088 y 2) deja de usarlo, porque solo permite investigación, y no lo borra. Apagada, como antes")
registrar(2576, "Las voces se escuchan antes de armar", True,
          "Mientras esperas «Empezar» (o al empezar, si no hubo espera), Whisper escucha ya todas las tomas, antes "
          "de hacer el plan. En el armado real del XV del 19-dic eso eran 202 segundos con DaVinci abierto, y "
          "después el plan se rehacía con las voces y el juez volvía a mirar otros 76. MEDIDO con esas mismas 45 "
          "tomas (79 min): 43 segundos, y al armar no queda ninguna por escuchar. Si empiezas a la mitad, lo "
          "escuchado queda guardado y el resto se escucha al armar.")
registrar(2579, "Whisper no espera a la IA grande", True,
          "Si la IA grande que usó el juez sigue ocupando la tarjeta sin que nadie le pregunte, sale antes de "
          "cargar Whisper. En tres armados reales Whisper cargó en 5 segundos con la tarjeta libre y en 40 y 46 con "
          "ella llena.")
registrar(2572, "Whisper por lotes (no gana)", False,
          "Whisper escribe 8 trozos de audio a la vez. MEDIDO con la tarjeta libre (45 tomas, 79 min): 49 segundos "
          "por lotes y 43 de una en una, y además cambia palabras en los discursos emotivos. No compensa: queda "
          "apagada.")
registrar(2836, "Las frases, de principio a fin", True,
          "(23-dic, vistas en el de 30 min de la boda 62: «…le damos que sus hijos», «Y que hoy han llegado…») una frase "
          "que se pone sobre la música empieza y acaba donde de verdad empieza y acaba la idea, aunque quien habla haga una "
          "pausa a la mitad. Si no se puede, no se usa. En los videos de 3 minutos se eligen las que más emocionan. "
          "Apagada, como antes: valía una pausa o una mayúscula")
registrar(2837, "La canción baja cuando alguien habla en el de 3 minutos", True,
          "(23-dic, oído en la Horizontal 2 de la boda 62: los votos no se entendían) en los tráileres de 3 minutos la "
          "canción no bajaba nunca debajo de las voces. Ahora baja suave al empezar y vuelve a subir al terminar, y la voz "
          "se oye por delante. Apagada, como antes")
registrar(2838, "Las voces se escuchan en menos tiempo", True,
          "(23-dic, medido en la boda 62: 118 videos en 310 segundos) el sonido de los videos se prepara por adelantado y "
          "una sola vez, y donde ya se sabe que no habla nadie no se vuelve a escuchar. El texto es el mismo. Apagada, de "
          "uno en uno, como antes")
registrar(2577, "Whisper oye al sacerdote aunque retumbe", True,
          "Donde el oído oye hablar y Whisper no escribió nada, por el eco de la iglesia o las bocinas, se vuelve a "
          "escuchar sin su filtro y solo se cree lo seguro. MEDIDO en el XV del 19-dic (45 tomas, 79 min): de 1.116 "
          "a 1.807 palabras con 17 segundos más; 4 tomas que salían vacías ya tienen texto. Del animador que solo "
          "se oye lejos en la fiesta no se usa la voz.")
registrar(2636, "El programa ya no se cierra solo al abrirlo", True,
          "Muy de vez en cuando (1 o 2 de cada 100 veces) el programa se cerraba al segundo de abrirse: lo tumbaba su propia "
          "caja negra al anotar un aviso inofensivo de Windows. Ahora lo anota sin tocar lo que está corriendo.")
registrar(2635, "El render empieza al momento", True,
          "DaVinci 21 abre un segundo DaVinci para renderizar: tarda en arrancar y ocupa el doble. Mientras arma escondido "
          "no hace falta: renderiza él mismo (los 3 videos de un XV, 1 min y medio en vez de 2 y medio) y deja más tarjeta.")
registrar(2634, "Si la tarjeta de video se reinicia, la ventana vuelve a usarla", True,
          "Windows reinicia la tarjeta cuando un programa la cuelga (pasó al abrirse DaVinci). La ventana se quedaba "
          "dibujándose con el procesador, lenta y gastando 4 núcleos, hasta cerrarla: ahora se rehace sola en segundos.")
registrar(2633, "La ventana no espera al disco para saber cómo va todo", True,
          "La ventana se quedaba trabada un par de segundos abriendo su archivo de estado mientras el antivirus lo "
          "revisaba (al terminar un armado y al cerrar). Ahora lo tiene en la memoria y solo lo abre si cambió, aparte.")
registrar(2632, "Un video terminado se abre con sus tomas aunque hayas movido la carpeta", True,
          "Si pasas el material a otro disco, al abrir un video terminado en DaVinci salía todo en rojo: ahora encuentra "
          "sus tomas en la carpeta nueva y las vuelve a enlazar solo.")
registrar(2631, "El render no se corta justo cuando empieza", True,
          "DaVinci 21 renderiza en otro proceso que tarda medio minuto en arrancar, y el vigilante lo cortaba en el momento "
          "en que por fin empezaba («falló en 3 de 3») y volvía a empezar. Ahora sabe que ya empezó y mira los dos procesos.")
registrar(2630, "Encuentra tu carpeta aunque la muevas y le cambies el nombre", True,
          "Si moviste los videos de un evento a otro disco o a una carpeta con otro nombre, el programa los busca por sus "
          "archivos y sigue desde ahí, sin volver a analizarlos. No mueve ni toca nada.")
registrar(2820, "«Analizar» en un solo paso, con su porcentaje y su tiempo de verdad", True,
          "(23-dic, la persona: «por qué no unes analizar con IA y oído en una barra de progreso») los videos, la IA que "
          "mira, el oído y el juez son tramos de un solo paso, con un solo porcentaje y un solo tiempo que nunca vuelven "
          "atrás ni se quedan quietos: en su boda la barra estuvo una hora y cuarto en 75 % y «menos de 1 min». Lo que "
          "tarda cada tramo queda guardado y el siguiente cálculo lo usa. Apagada, los seis pasos de antes. Vale al abrir "
          "el programa otra vez")
registrar(2821, "La barra del trabajo, a escala del tiempo", True,
          "(23-dic, la persona: «y mejora la barra») cada paso ocupa lo que de verdad tarda: el hecho con su tiempo, el que "
          "corre con sus tramos, su luz y lo que le falta, y los que vienen con su estimación. Con ella apagada, las "
          "rayitas sueltas de antes. Vale al abrir el programa otra vez")
registrar(2700, "El cambio a la canción de la fiesta, sin bajón", True,
          "En el tráiler de XV, la canción que entra en la fiesta suena casi tan fuerte como acababa la de antes.")
registrar(2701, "El final de los cortos, en un golpe y con su eco", True,
          "En 1 y 3 minutos la última canción acaba en un golpe, donde la imagen empieza a irse a negro, y queda sonando su "
          "eco hasta el último cuadro.")
registrar(2702, "El plan no se hace dos veces al empezar", True,
          "Si el juez va a mirar las tomas antes de armar, el plan se hace una vez, con él.")
registrar(2703, "Los cortes no siguen una canción que ya no suena", True,
          "Los golpes de la canción de la plantilla que se cambia por otra ya no mueven los cortes.")
registrar(2704, "El aviso de antes del render, con su segundo", True,
          "Dice el segundo exacto de cada plano que quedó mal. Un hueco debajo de un destello ya se ve y se tapa, y una pista "
          "de baile en rojo no se toma por un archivo que falta: lo dudoso se le pide a DaVinci dos veces.")
registrar(2705, "Ni un cuadro negro suelto en el video terminado", True,
          "La última revisión encuentra también los huecos de 1 a 3 cuadros, sin confundirlos con un fundido.")
registrar(2706, "Con fotos del evento, la intro no lleva capturas", True,
          "Las capturas del video solo entran si faltan fotos del evento para la intro.")
registrar(2707, "El juez repite hasta que no quede plano sin mirar", True,
          "Antes de armar, el juez da las vueltas que hagan falta, también en un evento sin fotos.")
registrar(2708, "El final con eco, también en los AUTOMATICO y el dron", True,
          "Su música cierra en un golpe, donde la imagen empieza a irse a negro, y queda su eco hasta el último cuadro. Los "
          "cortes no cambian.")
registrar(2690, "Pocas verticales: manda lo que el juez ve", True,
          "Cuando lo que el análisis da por limpio no alcanza para la canción, el juez mira el resto de los clips "
          "verticales y entra lo que le parece bien. Antes el AUTOMATICO volvía a salir con 5 planos, uno de 18 "
          "segundos de un jardín a oscuras.")
registrar(2670, "Un video copiado a medias no entra a ciegas", True,
          "Si la copia de la memoria se cortó, el video dice su duración completa pero su imagen se acaba antes, o no hay "
          "ninguna. Antes entraba como bueno y ese plano salía negro. Ahora se usa solo lo que se ve y, si no se ve nada, te "
          "dice cuál hay que volver a copiar.")
registrar(2757, "Lo que solo asomó en el resumen también puede tapar un plano malo", True,
          "En los videos largos, un plano malo o flojo se cambia también por un momento bueno que solo se vio un instante al "
          "principio, o por dos tomas más cortas en su sitio.")
registrar(2755, "Un plano flojo prueba más tomas antes de quedarse", True,
          "En los videos largos, para cambiar un plano flojo se prueban varias tomas y no solo la primera.")
registrar(2753, "Sin ida y vuelta a la misma toma en los cortos", True,
          "En 1 y 3 minutos, si una toma sale, entra otra y vuelve la primera un instante después, queda en un solo plano de corrido.")
registrar(2752, "Una toma que no sale no cuenta como usada", True,
          "En 1 y 3 minutos, las tomas buenas que otros pasos quitaron vuelven a poder salir.")
registrar(2751, "En los cortos, el mejor rato de cada toma", True,
          "En 1 y 3 minutos, cada plano va al trozo de su toma que el juez vio mejor y donde más se la ve a ella.")
registrar(2750, "Un salto en la misma toma, siempre tapado", True,
          "Cuando un momento en vivo sigue más adelante en la misma toma, empieza con otra toma encima que tapa el salto.")
registrar(2725, "La misa de espaldas, si se ve bien, sale", True,
          "En el video de 45 minutos, una toma larga y quieta de la misa con ella de espaldas ante el altar que el juez de cuadros ya "
          "vio bien se usa entera, en vez de volver a las fotos con la familia.")
registrar(2723, "Un capítulo largo sin repetir ni volver atrás", True,
          "Si al video de 45 minutos le falta material en un capítulo, cada toma sale una vez y de corrido; la más larga (las fotos con "
          "la familia ante el altar) va en pocos trozos enteros, con un detalle distinto entre uno y otro, sin repetir un segundo.")
registrar(2726, "Avisa si el evento no da para el largo elegido", True,
          "Antes de armar un video largo, si las tomas del evento no lo llenan sin repetir (45 minutos con material para 29), lo dice: "
          "cuántos minutos da y con qué se llena lo demás.")
registrar(2724, "El resumen del principio no cambia lo bueno por lo flojo", True,
          "En los videos largos, un plano del resumen se corre a otra parte de su toma para no enseñar lo que sale después; ahora solo si "
          "esa otra parte se ve igual de bien para el juez de cuadros.")
registrar(2760, "Un baile no acaba con la pista vacía", True,
          "Un baile en vivo termina cuando ella sale del cuadro, no cuando se apaga la cámara: antes el vals podía seguir 40 "
          "segundos con la pista vacía.")
registrar(2761, "El baile con su papá y su mamá, primero", True,
          "Si no caben todos los valses, entra el que su papá o su mamá le dedica o baila con ella, según lo que se dice en el "
          "video, antes que el vals con los demás familiares.")
registrar(2762, "El baile sorpresa, del primer paso al último", True,
          "Un baile no pierde su principio porque nadie lo haya mirado ni su final porque ella salga de espaldas: va entero, y "
          "sus puntas ya no salen después sueltas.")
registrar(2785, "La cámara sin hora, a su hora de verdad", True,
          "Si una cámara tenía mal puesta la fecha, el programa busca su hora de verdad: compara lo que grabó y lo que se oye "
          "con las otras cámaras. Sus tomas quedan en el momento del día en que pasaron, en vez de repartirse parejas.")
registrar(2786, "Un video no hereda el análisis de otro", True,
          "Dos videos de dos eventos con el mismo número y casi el mismo tamaño ya no se confunden: el que llevaba el análisis "
          "del otro se mira de verdad, solo ese.")
registrar(2787, "Las escenas del día", True,
          "Cada toma sabe de qué escena es (la entrada, los votos, el primer baile, el brindis, el ramo, el pastel…) y dónde "
          "empieza y acaba esa escena, con lo que ya estaba analizado.")
registrar(2844, "Quién sale, con su papel", True,
          "en el lanzamiento del ramo sale la novia, en el de la liga el novio, y en el baile con su mamá el novio y ella "
          "(antes decía «los novios»). Se ve en los datos de cada archivo. Apagada, lo que dijo la IA")
registrar(2843, "El nombre dice lo que pasa de verdad", True,
          "si la descripción contradice lo que es la toma («una mujer sirve comida a los novios» y son los familiares "
          "poniéndoles pétalos), el nombre y los datos del archivo dicen lo que pasa. Lo ya nombrado no se renombra solo. "
          "Apagada, la descripción tal cual")
registrar(2842, "Sobre una bendición, nada de frases de fiesta", True,
          "«Que la fiesta nunca termine» ya no sale sobre la familia bendiciendo a los novios, y «Brindemos por el amor» solo "
          "sale donde se brinda. Apagada, como antes")
registrar(2841, "Los títulos, de lo que de verdad es la toma", True,
          "un par de cuadros sueltos ya no le ponen «El brindis» a un baile ni «La salida» a la entrada al salón; y la liga y "
          "la bendición de la familia ya tienen su momento. Apagada, como antes")
registrar(2840, "Bendición de la familia, liga, ramo y baile con la mamá", True,
          "en las bodas reconoce la bendición de los familiares, el lanzamiento del ramo y de la liga, el baile del novio con "
          "su mamá, la entrada y el pastel, con lo que ya se analizó: no vuelve a mirar los videos (1 segundo por evento). "
          "Apagada, como antes")
registrar(2790, "Cada frase, sobre lo que se está viendo", True,
          "Las frases de fiesta salen solo sobre el baile, el brindis o el ramo; las de la ceremonia, sobre la ceremonia, y la "
          "bendición en la casa y la entrada a la recepción tienen las suyas. Ninguna empieza en una escena y sigue en otra. "
          "Apagada, cada frase sale en su momento del día sin mirar qué se ve.")
registrar(2791, "Ningún título de lo que no se ve", True,
          "«El pastel», «El brindis», «La salida»… salen solo encima de tomas donde eso se ve; si no se sabe qué se ve, va sin "
          "título. Apagada, el título sale justo antes de su momento, sobre la toma que haya.")
registrar(2792, "El nombre, nunca sobre negro ni dos veces", True,
          "Se quita la tarjeta negra con el nombre que salía a los 15 segundos: si la intro de fotos ya lo dijo, no se repite, "
          "y si va, va encima de la imagen. Apagada, vuelve la tarjeta.")
registrar(2800, "Una mala nota suelta no echa una toma buena", True,
          "En los videos largos, si un cuadro suelto sale con la nota justa de suspenso, pero la IA lo vio bien y lo de alrededor también pasa, ese rato "
          "puede entrar en el video cuando hace falta, en vez de repetir otra toma.")
registrar(2801, "En los videos largos, lo bueno que no salía", True,
          "En los de 15, 30 y 45 minutos y la película, las tomas buenas que se quedaban fuera entran a su hora del día, y el "
          "tiempo lo ponen las que salían muchas veces.")
registrar(2802, "Un baile casi todo tapado no va entero", True,
          "Si en casi la mitad de un baile hay alguien delante o la cámara va de un lado a otro, salen solo sus ratos limpios.")
registrar(2803, "Alguien delante toda la toma: fuera", True,
          "Una toma con alguien de espaldas tapando de principio a fin no entra, aunque al fondo se vean caras.")
registrar(2804, "Lo que la IA puntúa con un 3 no entra", True,
          "Si la IA grande le pone un 3 o menos a un momento de la toma, ese momento no se usa.")
registrar(2783, "Antes que repetir, los bailes enteros", True,
          "En los videos largos, si faltan tomas para llenar un capítulo, entran enteros los bailes, el ramo y las palabras que "
          "se quedaban fuera, en vez de volver a las mismas tomas.")
registrar(2782, "Cada toma, pocas veces y de corrido", True,
          "En los videos largos una toma ya no vuelve una y otra vez en trozos: sale como mucho tres veces, más larga, y lo que "
          "falta se llena con tomas buenas que no salían, aunque sean cortas.")
registrar(2781, "Capítulos según el video que hay", True,
          "En los videos largos, el capítulo con poco video dura menos y su tiempo pasa al que tiene de sobra: ninguno se llena "
          "repitiendo la misma toma.")
registrar(2780, "Lo que va en vivo no se tapa consigo mismo", True,
          "Encima de un baile, la ceremonia o unas palabras solo va otra toma de ese momento; si no la hay, se ve entero, sin "
          "brincos.")
registrar(2795, "Un tráiler toca todo el día", True,
          "Ninguna escena se queda con más de una quinta parte del tráiler, salen todas las que haya en su orden y ningún plano dura "
          "más de unos 6 segundos.")
registrar(2797, "En la intro se les ve la cara", True,
          "Cada foto del principio se recorta hacia los novios (o la festejada), no hacia la cara más grande de la foto.")
registrar(2796, "La intro, ocho momentos distintos", True,
          "Las ocho fotos del principio ya no repiten la misma pose: son de momentos distintos, con la cara de los novios (o de la "
          "festejada) y en el orden en que pasaron.")
registrar(2779, "Horizontal 2 con una sola canción", True,
          "Suena entera la canción de su plantilla y el video acaba donde ella acaba: ya no se le pega al final la canción de "
          "fiesta (la Horizontal 1 sí la sigue llevando).")
registrar(2778, "El temblor sale del análisis", True,
          "Para elegir los planos firmes de la cámara lenta vale lo que ya midió el análisis: no se vuelven a leer los videos "
          "(4 minutos menos por plantilla en una boda de 4K).")
registrar(2814, "La IA no se va a media revisión", True,
          "Mientras la revisión de antes de armar está en marcha, la IA grande no sale de la tarjeta entre una pregunta y la "
          "siguiente (cada vez que volvía a entrar eran unos 40 segundos).")
registrar(2813, "Primero mira lo elegido, luego busca recambios", True,
          "Antes de armar, la revisión mira solo los planos elegidos y rehace el video sin los malos hasta que casi no cambia; "
          "los recambios se buscan al final. Pide bastantes menos cuadros.")
registrar(2812, "Los recambios, primero los que seguro pasan", True,
          "Al cambiar un plano malo se prueba antes la toma que la IA ya vio bien al analizar, y no se pregunta por lo que ya "
          "se sabe que no cabe o que no va a servir.")
registrar(2810, "El juez mira siempre los mismos segundos", True,
          "De un plano largo se revisan siempre los mismos segundos de su toma: si el corte se corre un poco, lo ya "
          "mirado vale y no se pregunta otra vez.")
registrar(2777, "El juez no repite lo que ya se vio hermoso", True,
          "Un cuadro que está entre dos con 8 o más (de la misma IA, al analizar o al juzgar) no se vuelve a mirar: la "
          "revisión antes de armar tarda un tercio menos.")
registrar(2776, "Las tomas grabadas de cabeza, derechas para la IA", True,
          "Las que el celular marcó mal (de cabeza o acostadas) se enderezan antes de que la IA las mire: ya no las da por malas "
          "ni las confunde con otra cosa, y el juez las ve como salen en el video.")
registrar(2775, "De noche, el enfoque lo decide la IA", True,
          "Con poca luz la medida de enfoque se equivoca: lo dudoso ya no se tira solo, lo mira la IA grande y vale lo que ella "
          "ve nítido.")
registrar(2773, "Gente quieta no es video congelado", True,
          "Al revisar el video terminado, un rato en el que nadie se mueve ya no se avisa como «congelado»: solo si de verdad se "
          "repite el mismo cuadro.")
registrar(2771, "El video cierra con su cara", True,
          "El último plano se elige entre los más bonitos de la fiesta buscando el que enseña la cara de la festejada (en una "
          "boda, la de los novios), y no solo el vestido o la cara de quien la abraza.")
registrar(2763, "Lo que se cambia al final, a su hora del día", True,
          "Cuando un plano se cambia por otro en el último repaso, el nuevo va a su sitio del día: la fiesta ya no abre con el "
          "pastel antes de la tarde.")
registrar(2857, "De pie en un video acostado, la cabeza entera todo el plano", True,
          "Una toma vertical dentro de un video horizontal se recorta a la altura de la cara: si la cámara o ella se mueven y la "
          "cabeza se sale, ese trozo ya no vale y entra otro.")
registrar(2858, "La hora de una cámara, contra los relojes buenos", True,
          "Una cámara con el reloj sin poner se coloca en su hora comparándola con el teléfono y el dron, que sí la llevan bien, y no con "
          "otra cámara colocada a ojo. Así los videos cortos salen en el orden en que pasó el día.")
registrar(2856, "En los largos, antes otra parte de la toma que el mismo trozo", True,
          "Si en un video largo un trozo sale dos veces, se cambia por una parte de esa toma (o de otra larga) que aún no se ha visto.")
registrar(2874, "Los tráileres muy cortos, en el orden del día", True,
          "Un tráiler de plantilla de menos de 40 segundos ya no empieza con un avance de todo el día: cuenta la historia en orden.")
registrar(2873, "Los detalles, los justos", True,
          "En los tráileres de plantilla, los zapatos, el ramo, la corona y el pastel sin nadie salen en dos o tres planos: el resto "
          "es de la gente.")
registrar(2872, "Antes un plano largo que el mismo dos veces", True,
          "En un tráiler con pocas tomas, si faltan con qué llenar, una toma buena dura un poco más; ya no sale el mismo trozo dos "
          "veces seguidas.")
registrar(2871, "Ningún rato mudo de más de medio minuto", True,
          "En los videos largos, si una toma sin palabras ni baile dura más de medio minuto, se corta con otras tomas de ese mismo "
          "rato, como con dos cámaras.")
registrar(2880, "Lo que el juez recuerda de una toma es de esa toma", True,
          "La cámara vuelve a empezar en C0001 en cada tarjeta, y dos tomas de dos bodas podían llamarse y durar igual: el programa "
          "daba por mirada la nueva con lo que vio en la otra (el cambio de anillos de una boda quedaba fuera porque en la otra era "
          "la novia con su vestido). Ahora mira también el día en que se grabó, y lo que ya miró antes de empezar no se vuelve a "
          "mirar al armar. Apagada, como antes.")
registrar(2870, "En los cortos, nada al revés", True,
          "En los videos de 1 y 3 minutos ya no sale el baile antes de la entrada a la fiesta: la última revisión mantiene cada "
          "plano en la hora en que pasó.")
registrar(2815, "El video entero, mirado de corrido antes de armarlo", True,
          "antes de armar, el programa mira cada video completo como lo verías tú: la misma toma varias veces seguidas, un "
          "trozo que se repite, dos planos casi iguales, preparativos en medio de la fiesta, una escena que se come el tráiler. "
          "Lo que quede te lo dice con su minuto en «Revisar». Apagada, cada paso mira solo su parte")
registrar(2816, "Y lo que se nota, arreglado solo", True,
          "lo que encuentra al mirar el video entero lo cambia por otra toma buena de ese momento, o reparte ese rato entre varias; "
          "solo si el video entero queda mejor que antes. Apagada, solo te lo dice")
registrar(2817, "El video de dron, sin carros ni el fotógrafo", True,
          "el video de dron elige sus momentos con lo que la IA vio en cada uno: fuera los ratos con carros delante, con el "
          "fotógrafo en medio o que se ven feos. Si así no llega a 15 segundos, entra lo menos feo")
registrar(2818, "El video de dron abre con lo más hermoso", True,
          "el primer plano es el más bonito de tu dron (el cielo, las montañas, la iglesia entera), ningún encuadre sale dos veces y "
          "el último —casi siempre los novios— dura un poco más")
registrar(2819, "«Revisar» te dice qué y en qué minuto", True,
          "en la página «Revisar», debajo de cada video, lo que conviene mirar con su minuto: «1:33 la misma toma 7 veces "
          "seguidas». Y en DaVinci, un marcador morado en ese punto")
registrar(2764, "Un rato quieto y callado no se estira", False,
          "Ella esperando la foto o sentada sin que pase nada dura como mucho 15 segundos, aunque haga falta llenar.")
registrar(2719, "El juez no deshace lo que ya estaba bien", True,
          "Por un plano solo flojo ninguna toma sale una tercera vez, lo que nada puede cambiar conserva lo que lo tapaba y, al "
          "acabar, el juez repasa otra vez el plan entero con todo lo que ya vio.")
registrar(2717, "De corrido también en lo grabado a 30 cuadros", True,
          "Dos planos seguidos de la misma toma empalman donde se ve, también con material a 30 cuadros por segundo.")
registrar(2716, "Un baile o unas palabras enteras no se asoman sueltos", True,
          "Lo que solo va entero y en vivo no se usa a trozos en otros planos, tampoco en el último repaso.")
registrar(2718, "La fiesta al ritmo, desde donde sí alcanza el baile", True,
          "Si el baile no llena todo el final de la fiesta, los cortes al ritmo empiezan más tarde, con lo que sí hay, en vez "
          "de quitarlos.")
registrar(2715, "Ningún plano más largo que su toma", True,
          "Un corte que se mueve al golpe de la música no pide más segundos de los que tiene la toma, y lo que falta en el "
          "final de la fiesta se reparte entre todos los planos.")
registrar(2714, "En el de 1 minuto, ni un cuadro flojo", True,
          "En el tráiler de 1 minuto y el vertical, un plano con un solo cuadro que el juez ya vio flojo (alguien de espaldas "
          "que la tapa) se cambia por otro: ahí sobra material.")
registrar(2713, "En el de 1 minuto, el día también en su orden", True,
          "En el tráiler de 1 minuto y el vertical, cada capítulo cuenta lo que pasó en su orden (no sale de la iglesia antes "
          "de la misa, ni el pastel antes del brindis), sin mover los cortes ni la música.")
registrar(2712, "En el de 1 minuto, lo bueno que no salía", True,
          "En el tráiler de 1 minuto y el vertical, una toma no sale dos veces mientras quede otra buena de ese momento sin "
          "salir (el arco con su mamá, el baile sorpresa, el pastel).")
registrar(2722, "Un capítulo dura al menos 20 segundos o no va", True,
          "En los videos largos, el momento del que casi no hay video (un maquillaje con puras fotos en la película) ya no "
          "queda como un capítulo de un segundo: dura lo suyo o no sale. Y la película no pierde un baile entero por un segundo "
          "de redondeo.")
registrar(2721, "Lo que sigue de corrido no se separa", True,
          "En los videos largos, dos partes de una toma que van seguidas y sin salto ya no se apartan trayendo en medio algo de "
          "dos horas antes, y la fiesta también cuenta la noche en su orden.")
registrar(2720, "La misa mide lo que se dice en ella", True,
          "En los videos largos, una toma larga en la que alguien habla un rato ya no cuenta entera: a la iglesia del de 30 "
          "minutos no le tocan 6 minutos de más, que se llenaban con fotos de 10 segundos.")
registrar(2711, "La toma acercada no cuenta como repetida", True,
          "Un momento largo con su misma toma acercada encima ya no se cambia por otro trozo peor creyendo que se repite "
          "(la entrada de la familia no se vuelve un pasillo vacío).")
registrar(2710, "El resumen de la película no parte un baile", True,
          "En la película, los 3 segundos de un baile o de unas palabras que asoman en el resumen del principio ya no los parten "
          "en dos cuando salen enteros en su capítulo.")
registrar(2669, "El final al ritmo dura lo que sus tomas llenan", True,
          "En los videos largos, el final de la fiesta en planos cortos empieza más tarde si no hay tomas de sobra: el pastel, los "
          "abrazos y los músicos van antes, en planos normales, en vez de volver a la misma toma 8 veces.")
registrar(2668, "El tiempo de más, al capítulo que lo llena sin repetir", True,
          "En los videos largos, lo que se le quita al resumen del principio va primero al capítulo que tiene con qué llenarlo "
          "sin volver a las mismas tomas (casi siempre la fiesta, con sus bailes y palabras enteros), no a la misa.")
registrar(2667, "El día se cuenta en su orden: entrada, ceremonia y salida", True,
          "En los videos largos, para que dos partes de la misma toma no vayan seguidas se mete otra en medio. Ahora esa otra es "
          "del mismo rato: la entrada va al principio, la salida y la fachada al final, y no vuelven entre las fotos del altar.")
registrar(2666, "En la película, una sola toma no llena un capítulo", True,
          "Si una toma muy larga (las fotos con cada familia ante el altar) ocupa más del 40 % de un capítulo de la película, la "
          "película sale más corta en vez de volver a ella 30 veces.")
registrar(2665, "Ningún plano malo se queda si algo lo puede tapar", True,
          "Cuando el juez ve malo un plano y no hay otra toma, lo cubre el plano de al lado durando más. Si a uno solo no le "
          "alcanza, ahora lo cubren entre los dos, con el corte en un golpe de la canción; o vuelve antes una toma buena que "
          "había salido hace poco.")
registrar(2664, "El final de la fiesta no trocea los valses", True,
          "Un vals o un baile solo entra entero. El final de la fiesta sacaba planos sueltos de los que no habían cabido y luego "
          "se cambiaban por las mismas dos tomas de siempre. Ahora el final se reparte entre las tomas que sí puede usar.")
registrar(2663, "La película no se rellena con lo malo", True,
          "La película dura lo que alcancen las tomas del evento. Si para llenar su final había que volver más de 3 veces a la "
          "misma toma, o dejar planos que el juez vio malos, ahora se queda más corta.")
registrar(2662, "En horizontal, una toma vertical sin gente no entra", True,
          "Una toma grabada con el celular de pie llena la pantalla horizontal con un tercio de su alto. Si es del techo o "
          "de un adorno, quedaban unas telas que no se entienden. Con personas sigue entrando, a la altura de su cara.")
registrar(2661, "En la película, un baile que asomó al principio sale entero después", True,
          "El resumen con que abre la película gastaba el trozo de video que enseñaba. Si era de un baile, luego ese baile "
          "entraba cortado en la fiesta. Ahora el resumen puede enseñar un momento y el baile sale completo después.")
registrar(2660, "El final de la fiesta no vuelve tanto a la misma toma", True,
          "En los videos largos la última parte de la fiesta va en planos cortos al ritmo de la música. Con pocas tomas "
          "de baile, la misma salía 5 o 6 veces en minuto y medio. Ahora, si una pasa de 3, los planos duran un poco más y "
          "se vuelve a armar.")
registrar(2659, "El resumen del principio dura lo que sus tomas llenan", True,
          "Los videos largos empiezan con un resumen del día en planos cortos. Si el evento traía pocas tomas, el último plano "
          "de cada momento se alargaba hasta 17 segundos para llenar el minuto y medio. Ahora el resumen es más corto y "
          "ese tiempo va a los capítulos.")
registrar(2658, "Primero lo bueno que aún no salió", True,
          "En las plantillas horizontales, las tomas con más emoción entraban dos y tres veces y otras buenas se quedaban "
          "sin salir. Ahora una toma buena que no ha salido entra antes de repetir otra.")
registrar(2657, "Lo que sobra del resumen, al momento con más video bueno", True,
          "En los videos largos sin fotos, el tiempo que sobraba del resumen iba al momento más largo aunque ya no tuviera "
          "con qué llenarlo. Ahora va al que más video bueno le queda sin usar, y una toma vertical ya no cuenta como "
          "un minuto entero de video en uno horizontal.")
registrar(2655, "Otra vuelta del plan con lo que vio el juez", True,
          "Si el juez encuentra planos malos y en ese momento del evento no hay con qué cambiarlos, el programa vuelve a "
          "planear el video sabiendo ya lo que vio: le da ese tiempo a otro momento con tomas buenas. Se queda el plan "
          "con menos segundos malos y tarda unos segundos.")
registrar(2656, "Repetir un instante no echa fuera una toma larga", True,
          "Si el resumen del principio enseña un segundo de una toma, esa toma larga ya no se cambia por otra en su "
          "capítulo: por eso a veces faltaba, por ejemplo, la entrada de la familia a la iglesia.")
registrar(2654, "Lo que el juez ya vio malo no vuelve a entrar", True,
          "El juez de cuadros recuerda lo que miró de cada toma. Antes el plan volvía a elegir esos trozos y el juez "
          "tenía que cambiarlos otra vez, si había con qué; ahora ni se eligen, y su tiempo va a los momentos con mejor "
          "material.")
registrar(2653, "Fuera quien pasa por delante de la cámara quieta", True,
          "En las fotos con la familia la cámara se queda fija y la gente entra y sale pegada al lente, tapándola. El "
          "programa ya sabe en qué momentos pasa alguien por delante y corta antes, sin volver a analizar nada.")
registrar(2652, "Pocas tomas verticales: lo bueno, troceado y alternado", True,
          "Si el evento trae pocos clips verticales, los AUTOMATICO salían con planos larguísimos (uno de 26 segundos). "
          "Ahora corta donde corta la canción y alterna los trozos buenos de cada clip, sin repetir ninguno.")
registrar(2651, "Lo largo y sin sonido, corto y a la vista del juez", True,
          "En los videos largos, una toma larga que no dice nada (sin baile ni palabras) entraba 45 segundos seguidos "
          "desde su principio y nadie la revisaba. Ahora sale su mejor rato, más corto si no cambia nada, y el juez "
          "también la mira.")
registrar(2650, "Lo importante manda en el reparto del video largo", True,
          "Los bailes, el brindis y lo que se dice van enteros o no van. Antes la ceremonia se llevaba minutos de sobra "
          "con las fotos en el altar y en la fiesta ya no cabía un vals completo. Ahora cede primero lo que no es "
          "importante.")
registrar(2649, "El primer vals va antes que los demás", True,
          "Si hay varios valses y no caben todos, entra primero el primero del día: el que ella baila con su papá, o el "
          "primer baile de los novios.")
registrar(2648, "La cámara que gira alrededor de ella no cuenta como movida", True,
          "Si la cámara gira despacio alrededor de alguien que le sonríe, el fondo corre pero la toma es de las más "
          "bonitas. Antes se tiraba por «movida»; ahora se usa.")
registrar(2647, "La fiesta de noche se mide contra la fiesta de noche", True,
          "En los videos largos, el enfoque de cada toma se compara con el de su misma parte del día. Antes, un baile de "
          "noche bien enfocado quedaba fuera por no ser tan nítido como la misa de día, y entraba algo peor en su lugar.")
registrar(2646, "El cierre de las plantillas prueba tomas distintas", True,
          "Si el juez no quiere el último plano, el programa busca otro. Antes probaba 12 veces casi el mismo trozo y se "
          "rendía; ahora cada prueba es de otra toma o de otra parte.")
registrar(2645, "La vista rápida enseña el recorte de verdad", True,
          "El video de prueba que se ve antes del render enseñaba siempre el centro de cada toma. Ahora enseña lo mismo que "
          "la línea de DaVinci: en vertical, la franja con la festejada, y también lo que hayas movido o acercado a mano.")
registrar(2644, "En vertical, la IA busca la cara de la festejada", True,
          "De un video horizontal, el vertical enseña solo una franja. Para saber cuál, la IA grande busca ahora la cabeza de "
          "la festejada, también de espaldas o a oscuras, y la deja en el centro. Antes, en el pastel o entre invitados, la "
          "franja se iba a veces con otra persona.")
registrar(2643, "Un baile o unas palabras no se recortan para caer en la música", True,
          "En los videos largos cada corte se mueve al golpe más cercano de la canción. También se movían los de los "
          "momentos en vivo (un baile, una coreografía, unas palabras) y perdían hasta 0,8 segundos del final. Ahora esos "
          "momentos duran lo que duran; los demás cortes siguen cayendo en la música.")
registrar(2642, "Lo que el juez revisa antes de armar es lo que se arma", True,
          "El plan que se hace antes de abrir DaVinci ya sabe qué canción va debajo (también con Música cristiana) y corta "
          "a su compás, igual que el armado. Antes se planeaba sin la música: al armar salían otros trozos, y el juez los "
          "tenía que mirar con DaVinci abierto, más despacio.")
registrar(2641, "El final con fotos y el nombre, también sin fotos del evento", True,
          "El tráiler horizontal cierra con 8 fotos de la festejada y su nombre. Si el evento solo trae videos, antes no había "
          "de dónde y cerraba con una toma suelta: ahora sale de otros 8 cuadros buenos del video, distintos de los de la intro.")
registrar(2640, "Una captura del video no se congela en medio del video largo", True,
          "Sin fotos del evento, las capturas que se sacan de los videos para la intro salían también en medio de los de 15, "
          "30 y 45 minutos, quietas hasta 10 segundos. Ahora solo abren el video: en medio va siempre la toma en movimiento.")
registrar(2639, "Sin fotos, la intro sale de los mejores cuadros del video", True,
          "Cuando el evento no trae fotos, la intro se hace con capturas de los videos. Antes se tomaba el cuadro más nítido "
          "de cada toma, aunque fuera el pasillo vacío o una espalda: ahora, los que la IA grande puntuó mejor y donde a la "
          "festejada se le ve la cara, y el juez les pone nota antes de usarlas.")
registrar(2638, "Un momento en vivo empieza donde hay algo que ver", True,
          "En los videos largos, a un momento con su sonido se le quita la punta en la que la IA grande no vio nada bueno "
          "(VISTO: 55 segundos del hombro de un señor antes de que entrara la festejada). Los bailes y lo que se dice van "
          "enteros igual.")
registrar(2637, "Primero los mejores cuadros", True,
          "La nota que la IA grande le puso a cada cuadro al analizar inclina la elección de cada plano: un 4 casi no entra "
          "y un 9 va por delante. MEDIDO en seco con el XV del 19-dic, segundos malos a la vista: 1 min de 5,5 a 1; 3 min de "
          "6,4 a 3; 45 min de 340 a 194; las plantillas 4 y 5 de 26 a 3. Vale para lo analizado desde esta versión.")
registrar(2555, "La revisión cuadro por cuadro mira como un editor", True,
          "Al analizar un evento nuevo, la IA grande dice qué ve en cada cuadro y le pone nota, en vez de contestar siete sí "
          "o no. MEDIDO en 211 cuadros mirados a ojo: se le pasan 33 malos en vez de 57, y no confunde un abrazo con un "
          "beso. Tarda lo mismo. Lo ya analizado no se vuelve a mirar.")
registrar(2559, "La IA grande contesta más rápido", True,
          "Una IA pequeña le adelanta las palabras y la grande solo las comprueba: contesta lo mismo en menos tiempo. "
          "MEDIDO: el juez, un 22 % menos por cuadro; la toma entera, un 8 % menos. Si falta su archivo o no cabe en la "
          "tarjeta de video, va como antes.")
registrar(2558, "El juez mira todo antes de conectar con DaVinci", True,
          "Al armar sin pasar por la sala de espera, el juez revisaba cada video con DaVinci ya trabajando, mucho más "
          "lento. Ahora mira de una vez las tomas de todo lo que se va a armar mientras DaVinci abre; al armar ya no "
          "tiene nada que mirar.")
registrar(2557, "La IA grande del juez cabe junto a DaVinci", True,
          "Con DaVinci abierto, la tarjeta de video se llenaba y el juez iba hasta 15 veces más lento. Ahora la IA grande "
          "ocupa 1 GB menos y el lector rápido (CLIP, 3,9 GB), que en los planos dudosos no encontraba nada, se apaga "
          "mientras el juez mira. Además dice por qué cuadro va.")
registrar(2556, "Con la tarjeta llena, las IA chicas van en el procesador", True,
          "Abrir el buscador de caras cuando a la tarjeta de video no le queda sitio cerraba el trabajo de golpe. Con "
          "menos de 1 GB libre, ese modelo abre en el procesador.")
registrar(2553, "La cámara lenta y el final, revisados solo donde van", True,
          "El juez mira cada medio segundo de los planos que el video lleva en cámara lenta, y el plano que lo cierra; "
          "si ve algo delante, a oscuras o a alguien sin cabeza, elige otro. Antes se revisaba el material entero (60 "
          "minutos en un evento de 81) y el último plano no lo miraba nadie.")
registrar(2552, "El brindis, entero desde su primera palabra", True,
          "En los videos largos el brindis crece hasta su primera y su última palabra, como los votos y los discursos: "
          "el del XV 13-dic entraba en «…brindis vamos a» y perdía el «Para este»")
registrar(2551, "En unos XV años no hay novios", True,
          "(22-dic, visto en la XV 13-dic: 15 de 39 tomas y 22 fotos nombradas «la novia», «los novios» o «altar de "
          "boda») en los nombres nuevos, los metadatos y la pantalla se dice festejada, su acompañante, vals y XV años. "
          "Los archivos que ya tienen nombre no se renombran. Apagada, como antes")
registrar(2550, "El juez y la revisión cuadro por cuadro, a su tamaño real", True,
          "(22-dic, la persona: «mejora el juez, mejora el análisis». MEDIDO con 118 cuadros mirados a ojo) la IA grande "
          "ve hasta 1072 px por el mismo tiempo y el programa le daba 448 (al juez, 640): miraba borroso. A su tamaño el "
          "juez tira la mitad de tomas buenas (3 en vez de 6 de 48) y caza las mismas malas o más; la revisión cuadro "
          "por cuadro, 2 en vez de 5. Lo demás sigue a 448: medido, ahí más grande no es mejor. Apagada, como antes")
registrar(2547, "El juez revisa las tomas mientras esperas «Empezar»", True,
          "(22-dic, la persona: «sigue mejorando… su rendimiento de análisis y juez». MEDIDO en el XV 13-dic: con un "
          "evento nuevo el juez mira de 250 a 400 cuadros por video, de 4 a 6 min de cada armado) con el material ya "
          "analizado y el plan hecho, el juez mira en la sala de espera las tomas de cada plantilla y video elegido y "
          "lo guarda: al pulsar «Empezar» ya está casi todo revisado. Se para solo si empiezas, si sueltas otra carpeta "
          "o si cambias lo elegido (sigue con lo nuevo), y no enciende nada si todo está mirado o si la IA grande no "
          "cabe en la tarjeta. Apagada, el juez mira todo durante el armado, como antes")
registrar(2548, "El juez contesta más corto y no espera al disco", True,
          "(22-dic, MEDIDO en el registro de la IA grande: de los 2,2 s de cada cuadro, 1,5 eran escribir la respuesta y "
          "casi la mitad no se usa si el cuadro pasa) a un cuadro bueno la IA grande le pone la nota y ahí termina; a uno "
          "malo le escribe todo, como siempre: la nota es la misma. Y se sacan del video el doble de cuadros a la vez, "
          "así la tarjeta nunca espera. Apagada, la respuesta entera y de 4 en 4")
registrar(2549, "Un cuadro pegado a otro ya mirado no se vuelve a mirar", True,
          "(22-dic, MEDIDO: dos cuadros de la misma toma a 0,1 o 0,2 s dan el mismo veredicto igual de seguido) si el "
          "corte se corre una o dos décimas de un armado a otro, el juez usa lo que ya dijo del cuadro de al lado en vez "
          "de mirar otro. Apagada, mira cada décima por separado")
registrar(2610, "Analizar: cada toma como tira de película", True,
          "(22-dic, la persona: «mejorar las animaciones de los análisis… más impactantes y con datos reales») los cuadros "
          "de la toma que se mide, su curva real y los trozos que no sirven. Apagada, esa escena no sale.")
registrar(2611, "Analizar: la línea del día con las horas reales", True,
          "(22-dic, la misma petición) cada toma en su hora de grabación y su cámara; se enciende al medirla, y al final las "
          "cifras del evento. Apagada, esa escena no sale.")
registrar(2612, "Analizar: las caras se juntan por persona", True,
          "(22-dic, la misma petición) las caras recortadas de las tomas y en cuántas sale cada persona. Apagada, esa "
          "escena no sale.")
registrar(2613, "IA: el mural de los cuadros que mira", True,
          "(22-dic, la misma petición) los cuadros reales que va mirando la IA. Apagada, esa escena no sale.")
registrar(2614, "Oído: la onda real con sus voces y su música", True,
          "(22-dic, la misma petición) la onda del audio por colores y dónde hay risas, aplausos y vítores. Apagada, esa "
          "escena no sale.")
registrar(2615, "Analizar: los nombres nuevos, archivo por archivo", True,
          "(22-dic, la misma petición) el nombre de antes y el nuevo de cada archivo. Apagada, esa escena no sale.")
registrar(2616, "IA: lo que contesta de cada cuadro", True,
          "(22-dic, la misma petición) el cuadro que mira la IA grande con su respuesta. Apagada, esa escena no sale.")
# (23-dic, la persona: «mejora las animaciones», «corrige errores y detalles» y «que sea más sincronizado con datos reales»)
# 2830-2834, lo que NO es la página de trabajo: MIRADO cuadro a cuadro en la ventana real a 60 por segundo
registrar(2830, "Cambiar de página sin hueco ni parpadeo", True,
          "(23-dic) al ir a otra página, la de antes se funde mientras entra la nueva y el mosaico del Inicio se apaga suave "
          "(antes desaparecía de golpe y quedaba negro hasta 0,2 s); al volver al Inicio ya no parpadea; y la pastilla blanca "
          "del menú lleva su letra todo el viaje (se quedaba en blanco 0,2 s). Apagada, como antes.")
registrar(2831, "Los avisos ya no mueven la ventana", True,
          "(23-dic) la franja de avisos flota debajo del menú, entra y sale suave y no empuja la página: al tocar un "
          "interruptor de Ajustes todo bajaba y el ratón quedaba sobre el de arriba. Al abrir o cerrar una ventanita, la "
          "barra del Inicio guarda su sitio y vuelve a la vez que se va la ventanita. Apagada, como antes.")
registrar(2832, "Todo se puede usar con el teclado", True,
          "(23-dic) con Tab se llega a los interruptores, a las tarjetas de Ajustes, a la barra del Inicio y a «Intro» y "
          "«Final» de Horizontal, con un aro que dice dónde estás; Enter o Espacio los pulsan. Apagada, como antes.")
registrar(2833, "Las plantillas dicen lo que son", True,
          "(23-dic) «Automático 1» con su tilde y con los mismos segundos que su portada; en la página Horizontal, la Horizontal 2 dice que suena una sola canción, la suya, y que el video dura lo "
          "que ella; y las pantallas de los lados se pierden en el negro en vez de salir cortadas. Apagada, como antes.")
registrar(2834, "Soltar la carpeta: directo a la sala, con su tipo y lo que está haciendo", True,
          "(23-dic) al soltar una carpeta que se usa donde está, ya no pasa por una pantalla de copia que duraba un "
          "parpadeo; si su nombre dice «boda» o «XV», el evento queda de ese tipo (si no habías puesto el nombre); la tira de "
          "la espera dice qué está haciendo hasta que llega lo primero medido; la página Vertical dice que está preparando sus "
          "plantillas (parecía que no había ninguna); y ya no dice «Material analizado» si el "
          "análisis no llegó a correr. Apagada, como antes.")
registrar(2617, "La tira de la sala de espera", True,
          "(22-dic, la misma petición) en el Inicio, mientras se espera «Empezar», lo que se va midiendo del evento soltado; "
          "solo si al astrolabio le queda sitio. Apagada, el Inicio queda como antes.")
registrar(2618, "IA: lo que ve en cada cuadro y la nota que le pone", True,
          "(22-dic, la misma petición) en «La IA mira» y en el mural, la frase y la nota del 1 al 10 de la mejora 2555. Solo "
          "en lo analizado desde esa mejora. Apagada, esas dos escenas quedan sin frases ni notas.")
registrar(2822, "Lo que dicen: las voces, escritas mientras se escuchan", True,
          "(23-dic, la persona: «que sea más sincronizado con datos reales») mientras el programa escucha las voces de tus videos "
          "—5 minutos en una boda de 118 tomas—, la página enseña la toma que oye en ese segundo y escribe lo que dicen en ella, "
          "palabra por palabra: los votos, el brindis, las palabras de fe… Apagada, en ese rato salen otra vez las escenas de antes.")
registrar(2823, "Analizar: solo lo que pasa en ese momento", True,
          "(23-dic, la misma petición) mientras la IA revisa cuadro por cuadro, la página alterna el mural con la toma que la IA "
          "acaba de revisar, con sus notas (antes volvía cada tanto a escenas ya terminadas); el mural sale cuando ya tiene algo "
          "que enseñar y su cuenta es la misma que la de arriba. Apagada, como antes.")
registrar(2824, "Las tomas más bonitas y las de más emoción, según van saliendo", True,
          "(23-dic, la misma petición) mientras la IA mide la belleza y la emoción de cada toma, las cinco mejores de cada una se "
          "van ordenando a la vista. Apagada, en ese rato salen otra vez las escenas de antes.")
registrar(2619, "IA: lo mejor del día, a lo ancho de la página", True,
          "(23-dic, la persona: «sigue mejorando más») cuando la IA ya miró todo el evento, y al volver a armarlo, el mejor "
          "cuadro de cada momento (la entrada, los anillos, el vals, el pastel…) en el orden del día, con lo que vio, su nota y "
          "su hora. Los cuadros salen del video a tamaño de pantalla. Apagada, esa escena no sale.")
registrar(2545, "El motor que revisa el video final se enciende al acabar el render", True,
          "(22-dic, MEDIDO en el XV 13-dic: la revisión final con la vista ligera tardaba 27 s para 10 cuadros, y 14 "
          "eran el motor arrancando en frío) si la IA grande no va a caber en la tarjeta, el motor de la vista ligera "
          "se enciende al terminar el render, mientras se masteriza el sonido: la revisión lo encuentra listo y "
          "termina unos 15 s antes. Apagada, se enciende al empezar la revisión, como antes")
registrar(2536,"El juez del tráiler busca más lejos el recambio de un plano malo", True,
          "(22-dic, VISTO en el tráiler del XV 13-dic: «8 se quedan (no hay con qué)», entre ellos alguien cruzando "
          "delante de la cámara, con una toma de 191 s de la que solo se probaban los trozos de al lado) cuando el juez "
          "de la segunda revisión no encuentra un trozo limpio junto al malo: prueba hasta 6 trozos LEJANOS de la misma "
          "toma (sus partes buenas, de mejor a peor) y hasta 4 tomas distintas de su momento si rechaza la primera; "
          "corre hasta 8 s (antes 3) la punta de una toma partida por un apoyo, y también su trozo de en medio; si el "
          "malo es el APOYO metido entre dos trozos seguidos de una toma, la toma sigue de corrido (hasta 18 s); da una "
          "segunda vuelta a los que se quedaron; y si el plano es malo sin vuelta (algo delante, al piso, a oscuras) se "
          "queda con el trozo MENOS MALO: el que el análisis da por bueno y el juez de cuadros deja justo en la raya "
          "por algo leve (floja, cortada o de espaldas). Además ningún recambio pisa un cuadro que el juez ya tenía "
          "anotado como malo en su memoria, aunque no sea de los dos segundos que mira (sin mirar nada nuevo). MEDIDO en "
          "seco: Horizontal 1, de 8 planos malos sin recambio a 0; Horizontal 2, de 3 a 0. Apagada, como antes")
registrar(2535, "Ninguna foto fija larga: lo que un capítulo no llena pasa al capítulo siguiente", True,
          "(22-dic, VISTO en el armado real del XV 13-dic: una foto fija de 67 s en el minuto 27 del video de 45 min y "
          "fotos de 25 s en plena ceremonia en los de 30 y 45) en los videos largos, cuando a un capítulo se le acaban "
          "sus fotos y su video, el tiempo que no llena pasa al capítulo siguiente (que empieza antes) en vez de "
          "quedarse en una sola foto; el video que ya se veía en otro plano sale del capítulo si el siguiente tiene "
          "fotos sin usar; una foto ya no hereda el hueco de un plano de video largo al ordenar el día, y al final "
          "cualquier foto de más de 14 s se parte en varias fotos de su momento. Apagada, como antes")
registrar(2534, "El video de 45 min lleva música hasta el final", True,
          "(22-dic, VISTO en el armado real del XV 13-dic: el de 45 min se quedó SIN MÚSICA desde el minuto 30, 11 min "
          "de fotos en silencio) el de 45 min se arma sobre la línea de 30 min y solo se cambiaban las canciones que "
          "esa línea trae. Ahora, si la música termina antes que el video, se alarga hasta el final con canciones del "
          "mismo estilo: piano hasta la fiesta y música de fiesta después, al mismo volumen. Apagada, la música acaba "
          "donde acaba la de la plantilla")
registrar(2533, "Lo que sale en vivo no se gasta antes como toma de apoyo: nada se ve dos veces", True,
          "(22-dic, MEDIDO en los planes del XV 13-dic: en el de 30 min, 14 de las 34 tomas de apoyo puestas encima de "
          "la prédica eran 4 segundos de la bendición y de las palabras de la mamá que minutos después salían ENTERAS en "
          "vivo; en el de 45, 19 de 36; después: 0 y 0) Las tomas de apoyo de un momento en vivo se eligen DESPUÉS de "
          "colocar todos los momentos en vivo del capítulo, así no gastan lo que va entero más tarde; nunca salen de "
          "donde otra persona dice algo importante, ni de una toma principal grabada lejos de ese instante (se vería "
          "hablar a la mamá mientras se oye al pastor): solo de tomas de apoyo —la gente, el lugar— o de lo que otra "
          "cámara grabó a la vez, y si no hay, la misma toma acercada en sincronía; la parte de una toma que va "
          "después de otra de esa misma toma abre tapada y en sincronía; y con el plan ya entero, la que aun así "
          "repite algo que sale en vivo se cambia por otra, por la misma toma acercada, o se quita. Apagada, las "
          "tomas de apoyo salen de cualquier trozo libre en ese momento")
registrar(2532, "La voz no recorta un momento en vivo: la prédica y los discursos largos salen enteros", True,
          "(22-dic, VISTO en el de 30 min del XV 13-dic ya renderizado: la prédica en vivo, de 3 min y medio, salió en "
          "9 segundos y en su lugar quedó UNA foto fija de 217 segundos con música) Al colocar una frase de la voz "
          "original, el armado ponía el plano «de quien habla» en sincronía y lo acortaba al largo de la frase; si ese "
          "plano era el momento en vivo, lo dejaba en segundos, alargaba la foto de al lado y después quitaba la frase "
          "por caer encima. Ahora ninguna voz cae sobre un momento en vivo, lo que ya suena en vivo no se repite como "
          "voz, y un plano en vivo no se acorta, no se parte ni se cambia; una foto de más de 45 s se avisa")
registrar(2531, "Nunca lo mismo dos veces seguidas: el juez corre el plano que repite lo de hace un momento", True,
          "(22-dic, la persona: «sin cortes repetidos de la misma toma»; MEDIDO en el de 45 min del XV 13-dic, con 34 "
          "minutos de video para 45: la única toma de la ceremonia enseñaba los mismos 17 segundos dos veces con "
          "medio minuto de diferencia) Cuando una toma ya no da para más, algo se repite; lo que se nota es verlo "
          "dos veces seguidas. Al final de su repaso, el juez corre cada plano que enseña lo mismo que otro a menos "
          "de 2 minutos a la parte sana de su toma que menos pise lo que se ve cerca, o a otra toma libre de ese "
          "momento. Apagada, el plan queda como salió.")
registrar(2530, "La memoria del juez sigue a la toma aunque el programa le reescriba los datos", True,
          "(22-dic, la persona: «que no vuelva a analizar algo que ya está analizado»; MEDIDO en el armado real del XV "
          "13-dic: el juez volvió a mirar 571 cuadros, 8 minutos, que ya tenía mirados) Lo que el juez de cuadros mira "
          "se guardaba por el PESO del archivo, y al armar el programa le reescribe sus datos por dentro: 30 de 39 "
          "tomas pesaban unos bytes distinto y su memoria se perdía. Ahora la toma es su nombre de cámara y su "
          "duración, que no cambian nunca; lo guardado con el peso se pasa solo. Apagada, por el peso.")
registrar(2529, "Lo que se repite en los videos largos: nunca el trozo más visto", True,
          "(22-dic, la persona: «sin cortes repetidos de la misma toma»; VISTO en el plan de 45 min del XV 13-dic —34 "
          "min de video para 45—: el mismo trozo de la prédica, de 433 a 458 s, dos veces en un minuto y encima de lo "
          "que acababa de salir en vivo) Al repartir lo que hay que repetir (Planificador._reusar, mejora 2526) la "
          "nota de cada trozo se dividía por las veces que ya se vio: con una nota negativa eso la acercaba a cero y "
          "ganaba justo el trozo MÁS repetido; y lo que ya había salido en vivo no contaba como visto. Ahora la nota "
          "negativa se multiplica y lo dicho en vivo cuenta. Apagada, como antes.")
registrar(2528, "El juez corre también el trozo de una toma partida por un inserto", True,
          "(22-dic, la persona: «sin errores ni tomas malas nunca, jamás»; VISTO en la Horizontal 1 del XV 13-dic: el "
          "único plano que el juez dejaba malo era el segundo trozo de una toma del baile que sigue tras un plano de "
          "corte, y empezaba justo cuando alguien cruza por delante) El juez solo corría a otro trozo los planos "
          "sueltos; al de una toma partida por un inserto no lo tocaba. Ahora el primer o el último trozo de esa "
          "pieza se corre hasta 3 s hacia fuera (armar_ref._el_juez_mira), sin pisar lo demás de su toma. Apagada, "
          "ese plano se queda como estaba.")
registrar(2527, "El juez de cuadros mira de cuatro en cuatro", True,
          "(22-dic, la persona: «más optimizadas, más rápidas»; MEDIDO en la Horizontal 1 del XV 13-dic: el juez de "
          "cuadros miró 256 cuadros de uno en uno en 8,5 min, 2 s por cuadro, con el servidor de la IA grande "
          "atendiendo UNA pregunta de las 4 que puede a la vez) Los cuadros de todo el plan se miran antes de "
          "recorrerlo y de 4 en 4 (juez_plan._Fresco.mirar_juntos / adelantar), igual que los de cada recambio; cada "
          "tanda se guarda en analisis/juez_cuadros.json. Y los motores del juez (la IA grande, CLIP, el movimiento "
          "con ffmpeg) solo se encienden en lo que SÍ se arma: antes de elegir una plantilla se planean las 4 "
          "duraciones del programa (armar_ref._planes_de) y el juez las repasaba todas con sus motores (27 min en "
          "seco para una plantilla de 3 min); esos planes usan ahora lo medido y la memoria del juez, que también "
          "recuerda el movimiento y la vista ligera de cada trozo. Apagada, de uno en uno y en todo plan, como antes.")
registrar(2526, "Los videos largos no repiten: lo que falta se reparte", True,
          "(22-dic, la persona: «pule errores… sin errores ni tomas malas nunca»; MEDIDO en el plan de 45 min del XV "
          "13-dic, 34 min de video para 45: 233 trozos repetidos —el mismo de una toma 13 veces casi seguidas—, el "
          "brindis entero dos veces y una toma de 144 s anotada como gastada por 16 tomas de apoyo que solo se "
          "probaban) en 15, 30 y 45 min un momento en vivo no entra dos veces, el capítulo sin videos propios son "
          "sus fotos y las vistas aéreas (ya no se lleva momentos de otros), las tomas de apoyo solo gastan lo que "
          "se pone y, si aun así hay que repetir, se reparte entre todos los trozos buenos: el menos visto. "
          "Apagada, el relleno de antes")
registrar(2525, "El juez de cuadros: la IA grande con ojo de editor", True,
          "(22-dic, la persona: «mejora el juez para que ya no pasen esos errores que apuntan al piso… sin errores ni "
          "tomas malas nunca»; MEDIDO en planos del XV 13-dic etiquetados a mano: la pregunta de siempre solo decía "
          "«sin cabeza» y no veía la espalda que tapa, la fogata a oscuras ni la cámara yéndose al techo; con una "
          "pregunta de editor y el cuadro a 896 px, la nota de 4 o menos caza los 9 planos malos) el juez mira CADA "
          "plano ya puesto en el video en cuadros frescos y le pone nota del 1 al 10; con 4 o menos el plano se "
          "cambia por otro que el juez también mira. Lo que ya miró lo guarda (analisis/juez_cuadros.json) y no lo "
          "vuelve a mirar. Apagada, el juez solo mira lo dudoso, como antes")
registrar(2524, "El juez repasa las plantillas y mira cuadros frescos", True,
          "(22-dic, la persona: «si es necesario una segunda revisión antes de renderizar hazlo con otras IA de juez "
          "para que no se le pasen tomas malas»; VISTO en cuadros en las PLANTILLA 4 y 5 del XV 13-dic: dos planos "
          "malos de verdad —la cámara yéndose al techo y un barrido— entre los «se quedan (no hay otra)») con los "
          "planos de una plantilla ya definitivos, el juez del plan los mira uno a uno; lo que queda con una duda lo "
          "decide el movimiento entre cuadros frescos del trozo (un barrido) y, si cabe en la tarjeta, la IA grande "
          "en dos cuadros frescos. El malo va a otro trozo de su toma, a otra toma de su momento o lo tapa el plano "
          "de al lado, que dura más (armar_ref.el_juez_repasa, juez_plan._Fresco). Apagada, las plantillas quedan "
          "como las deja la mejora 2308 y lo dudoso solo lo mira la vista ligera")
registrar(2523, "La IA grande espera a la tarjeta de video", True,
          "(22-dic, VISTO en el registro del 21-dic: «Sin IA grande (solo 9.2 GB de video libres)» —le faltaban 0,8 GB "
          "con otro programa trabajando—, los videos de 30 y 45 min se planearon con las IA chicas y la IA grande vio "
          "las tomas 20 min después, ya armados) antes de mirar las tomas de principio a fin, si la tarjeta no tiene "
          "sitio la IA grande espera hasta 10 min (TRAILER_ESPERA_TARJETA_S) diciendo quién la ocupa; si no se libera, "
          "lo avisa y siguen las IA chicas. Apagada, sigue sin esperar")
registrar(2522, "El juez del plan: segunda revisión antes de armar", True,
          "(22-dic, la persona tras el 30 min del XV 13-dic, minuto 28: «mejora las IA de análisis más profundo para que "
          "no se les pase», «una segunda revisión antes de renderizar con otras IA de juez»; MEDIDO: 252 de 1.204 s en "
          "lo que la vista marcaba malo y 19 planos seguidos con la mitad o más mala, todos del relleno de la fiesta) "
          "con el plan hecho, cada plano se juzga otra vez sobre lo que de verdad se ve con cuatro jueces (la vista "
          "cada medio segundo, la IA grande cuadro a cuadro, la IA grande de principio a fin —dos cuadros malos "
          "seguidos = todo lo de en medio— y CLIP) y un cuadro fresco para lo dudoso; el malo se cambia por otro trozo "
          "limpio, lo tapa el plano de al lado o una foto, o queda con AVISO. La fiesta al ritmo deja de usar lo que "
          "la vista marca malo. Apagada, como antes")
registrar(2521, "«Sin cabeza» solo si la toma entera no lo desmiente", True,
          "(21-dic, la persona: «quédate con las IA grandes y mejóralas»; MEDIDO: 377 de los 443 instantes que la 12B "
          "da por malos cuadro por cuadro son «sin_cabeza», y de 24 mirados al azar 18 eran cuadros buenos —el primer "
          "baile, la ceremonia—) un instante «sin_cabeza» no cuenta si la misma 12B, mirando la toma de principio a "
          "fin, dio por «bien» los cuadros que lo rodean: esos ~3 s vuelven a servir. Los que tienen al lado un cuadro "
          "tapado, de espaldas o borroso siguen fuera. Apagada, todo «sin_cabeza» saca su tramo como antes")
registrar(2520, "Un lugar con gente no es «sin sujeto»", True,
          "(21-dic, la persona: «quédate con las IA grandes y mejóralas»; MEDIDO con el banco con verdad, XV 13-dic) la "
          "12B daba por «TOMA MALA» la 034 (se acerca a la carpa con los invitados) y la 022 (baja del techo de luces a "
          "las mesas) con todos sus cuadros «sin_sujeto» / «techo», aunque la primera mirada las daba por útiles y CLIP "
          "veía gente en cada cuadro. Un cuadro así con gente (CLIP ≥ 0,8) en una toma útil y de belleza ≥ 6 cuenta "
          "como «bien»; el enfoque, la luz y el movimiento siguen decidiendo tramo a tramo. De 56 tomas malas en 427 "
          "vistas, solo cambia esas dos. Apagada, quedan fuera como antes")
registrar(2519, "Quién ocupa la RAM cuando se acaba", True,
          "(21-dic, la persona: «mejorar todas las IA… aplica todo»; pendiente del 15-dic) con menos de 2 GB de RAM "
          "libres el registro anota los programas que más memoria tienen pedida (cada 2 min mientras dure) y, al "
          "recuperarse, cuánto duró: el 15-dic llegó a 0,1 GB mientras la IA veía las tomas y no se supo quién la "
          "llenó. Apagada, no se vigila")
registrar(2518, "El vertical de 1 min, a la vista en la página Vertical", True,
          "(21-dic, la persona: «SALE UNA PLANTILLA VERTICAL Y NO ESCOGÍ NINGUNA») el VIDEO VERTICAL de 1 min del "
          "programa se elegía en un popup que ya no se abría: podía quedar marcado sin verse. Ahora tiene su "
          "interruptor «Video de 1 min en vertical» en la bandeja de la página Vertical y cuenta en «EN TU EVENTO». "
          "Apagada, no se ve (como antes)")
registrar(2517, "Render en segundo plano: esperar a que DaVinci tome el siguiente", True,
          "(21-dic, VISTO en la prueba de todas las plantillas: con los trabajos «Ready for background render» el "
          "vigilante cortaba el render a los 20 s y daba por fallados 8 de 9) mientras haya trabajos en la cola de "
          "render en segundo plano y ninguno renderizando, el vigilante espera 3 min antes de cortar. Apagada, 20 s")
registrar(2516, "Horizontal 2 siempre con su música", True,
          "(21-dic, la persona: «LA PLANTILLA HORIZONTAL 2 es la música que tiene, no debe tener otra») con la música "
          "cristiana encendida, Horizontal 2 (TRAILER PLANTILLA 5) sigue con su canción; las demás horizontales sí "
          "cambian. Apagada, también Horizontal 2 sonaba con la cristiana")
registrar(2515, "En la fiesta al ritmo, la toma vuelve 2 s más adelante", True,
          "(21-dic, VISTO en seco en la película de la boda 19-dic: la misma toma volvía 0,5 s después y se veía casi "
          "igual) cuando el baile alterna entre tomas como multicámara, la que vuelve sigue al menos 2 s más adelante. "
          "Película: nota 82 -> 85. Apagada, 0,5 s")
registrar(2514, "El cierre del 1 y el 3 min, sin pasar de 2 usos por toma", True,
          "(21-dic, VISTO en seco: el 3 min de la boda 19-dic cerraba en lento con la 026, que ya salía 2 veces) el "
          "plano final se busca primero en una toma que aún no salió 2 veces; si no hay ninguno con caras, como antes. "
          "Apagada, solo se evitaba repetir el trozo ya visto")
registrar(2513, "Los pasos del día también en 1 y 3 min", True,
          "(21-dic, VISTO en seco: el 3 min de la boda 19-dic no enseñaba la sorpresa, grabada en 4 videos de la fiesta) "
          "en 1 y 3 min, un paso del día que los videos tienen y el tráiler no enseña entra con su trozo de video en el "
          "sitio de otro plano de su momento o del resumen del inicio (misma duración; nunca el único plano de otro paso). "
          "Apagada, faltaba")
registrar(2512, "La película no pierde la ceremonia al acortarse", True,
          "(21-dic, VISTO en seco con la boda 19-dic: la iglesia de la película bajaba de 447 a 95 s y perdía la "
          "ceremonia en vivo de la toma principal) al acortar la película, un capítulo nunca queda más corto que sus "
          "momentos en vivo (votos, sermón, discursos) más un 25 %. Apagada, se acortaba hasta no repetir nada")
registrar(2511, "Los pasos del día que solo están en fotos", True,
          "(21-dic, VISTO en seco: el 30 min de la boda 19-dic no enseñaba la liga, que solo está en 5 fotos) en 15/30 "
          "min, un paso del día que el material tiene y el video no enseña entra con su mejor foto, en el sitio de una "
          "foto de relleno de su momento cercana en la hora. Apagada, faltaba")
registrar(2510, "Final de la fiesta sin cuadros malos", True,
          "(21-dic, VISTO con storyboard en el 30 min de la boda 19-dic: los 4 planos con cuadros malos eran del cierre "
          "tierno, con gente sin cabeza) al buscar un tramo de baile, besos o abrazos para el final gana uno donde la IA "
          "no marcó nada malo; uno con malos solo si no hay otro. Apagada, ganaba el de más puntaje")
registrar(2509, "Apagar la PC al terminar", True,
          "(21-dic; la persona apagaba a mano con shutdown y una vez cortó un render) menú del logo > «Apagar la PC al "
          "terminar»: vale para ese armado, solo si termina bien y la cola queda vacía; avisa 60 s antes con «No "
          "apagar» y Windows da su minuto. Apagada, el menú no lo ofrece")
registrar(2508, "La misma toma nunca seguida, ni junto a un momento en vivo", True,
          "(21-dic, VISTO en seco en el de 30 y 45 min de la boda 19-dic: la 023 en vivo y justo detrás otro plano de "
          "la 023) si dos planos seguidos son de la misma toma y uno es en vivo o el relleno de al lado no basta, el "
          "plano normal se cambia por un relleno a 3 planos o menos. Apagada, esa pareja se queda")
registrar(2507, "Títulos del pack solo si su animación cabe", True,
          "(21-dic, VISTO: el VIDEO DRON falló dos veces al 95 % —«KFS cannot get Parameter … at time 110», su tarjeta "
          "final de 92 cuadros con un título del pack de 120—) un título de mWedding va solo en un clip al menos tan "
          "largo como su animación; si no, otro del mismo papel que quepa o el diseño propio. Apagada, se alargaba la "
          "composición (no siempre basta: el render falla)")
registrar(2506, "VIDEO TERMINADO en carpetas", True,
          "(21-dic, la persona: «ordena mejor las carpetas del evento») al terminar el armado (y «Renderizar lo "
          "editado») cada video pasa a su carpeta dentro de VIDEO TERMINADO: 1 TRAILERS, 2 VERTICALES, 3 VIDEOS LARGOS y "
          "4 DRON (el de antes con el mismo nombre se reemplaza, como al rearmar). Apagada, todos juntos")
registrar(2505, "Media pool sin nada suelto", True,
          "(21-dic, la persona: «ordena mejor las carpetas») en DaVinci, el sonido y el destello de la intro de fotos van "
          "en EFECTOS › INTRO FOTOS, y las tomas y fotos que importa una plantilla en VIDEO › evento › momento › cámara "
          "(FOTOS › evento › momento), como las del programa. Apagada, quedaban sueltas en la raíz de su carpeta")
registrar(2504, "Horizontal: tráilers y videos largos separados", True,
          "(21-dic, la persona: «ordena mejor las plantillas») en la página Horizontal los puntos del carrusel van en dos "
          "grupos con su nombre, TRÁILERS (Horizontal 0-2) y VIDEOS LARGOS (15 min en adelante); el que se mira, más "
          "claro. Los nombres Horizontal 0-6 no cambian. Apagada, una sola fila de puntos")
registrar(2503, "El estabilizador de antes, apagado", True,
          "(21-dic, la persona: «en ninguna plantilla estabilices las tomas, ya que haces cosas raras como zoom extremo o "
          "efecto gelatina») ni las plantillas ni los videos del programa ponen el estabilizador de antes. Las que tiemblan entran ya "
          "corregidas con la 3120, que acerca muy poco y quita la gelatina. Apagada, vuelve el de antes en las que la 3120 no corrigió")
registrar(2502, "Música cristiana en las plantillas horizontales, con su mismo armado", True,
          "(21-dic, la persona: «sonará en todas las plantillas horizontales manteniendo el armado, solo se reemplaza "
          "la música») con «Música cristiana» encendida, una plantilla horizontal de referencia se arma con sus mismos "
          "cortes y debajo suena una pista cristiana a su medida: épica o romántica y, desde el corte donde empieza la "
          "fiesta, la de fiesta; los golpes acomodados a sus cortes y al volumen de su canción (musica_cristiana.py). "
          "Apagada, esas plantillas suenan con su canción")
registrar(2501, "VIDEO DRON con apertura y tarjeta final", True,
          "(21-dic, la persona: «pule la plantilla de dron para que tenga intro y final») el nombre del evento sobre el "
          "primer vuelo y la tarjeta final (nombre y fecha) sobre el último plano, cada uno con su golpe grave "
          "(armar_ref.dron_intro_y_final)")
registrar(2500, "Lista 21-dic n.º 100: Informe del sonido en cada video", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 100; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2499, "Lista 21-dic n.º 99: Nada de SFX sobre un momento en vivo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 99; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2498, "Lista 21-dic n.º 98: SFX según lo que se ve", False,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 98; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md) SIN HACER: cambia una regla de la persona («sin "
          "vítores de biblioteca»); espera su sí. Este interruptor aún no cambia nada")
registrar(2497, "Lista 21-dic n.º 97: Subidas al compás", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 97; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2496, "Lista 21-dic n.º 96: Color del sonido", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 96; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2495, "Lista 21-dic n.º 95: Por qué se descarta la mitad del banco", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 95; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2494, "Lista 21-dic n.º 94: Canciones repetidas entre videos del mismo evento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 94; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2493, "Lista 21-dic n.º 93: Dónde puede terminar", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 93; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2492, "Lista 21-dic n.º 92: Con letra o sin letra", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 92; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2491, "Lista 21-dic n.º 91: Energía en el tiempo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 91; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2490, "Lista 21-dic n.º 90: Tono de cada canción", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 90; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2489, "Lista 21-dic n.º 89: Partes de la canción", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 89; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2488, "Lista 21-dic n.º 88: Picos sobre 0 dB", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 88; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2487, "Lista 21-dic n.º 87: Volumen de cada canción guardado", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 87; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2486, "Lista 21-dic n.º 86: La estructura guardada se reutiliza cuando nada cambió", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 86; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2485, "Lista 21-dic n.º 85: Reanalizar solo lo nuevo de una IA", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 85; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2484, "Lista 21-dic n.º 84: Reconocer el material aunque cambie de nombre y de carpeta", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 84; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2483, "Lista 21-dic n.º 83: Comprobación de la bóveda", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 83; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2482, "Lista 21-dic n.º 82: Copia de la bóveda en otro disco", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 82; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2481, "Lista 21-dic n.º 81: Limpieza de eventos viejos, con botón", False,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 81; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md) APAGADA de fábrica: cambia una regla de la persona")
registrar(2480, "Lista 21-dic n.º 80: Cachés por evento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 80; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2479, "Lista 21-dic n.º 79: Una sola entrada por archivo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 79; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2478, "Lista 21-dic n.º 78: Las capturas de la intro, junto al material", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 78; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2477, "Lista 21-dic n.º 77: El ruido, el volumen y la sincronía también viajan con el material", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 77; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2476, "Lista 21-dic n.º 76: Exportar la ficha del evento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 76; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2475, "Lista 21-dic n.º 75: Metadatos en un archivo de al lado cuando no se puede escribir dentro", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 75; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2474, "Lista 21-dic n.º 74: Comprobar que lo escrito se puede leer", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 74; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2473, "Lista 21-dic n.º 73: Lo que decidiste a mano manda y queda marcado", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 73; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2472, "Lista 21-dic n.º 72: Fecha y motivo de cada cambio", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 72; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2471, "Lista 21-dic n.º 71: Versión del análisis en cada archivo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 71; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2470, "Lista 21-dic n.º 70: Lugar con nombre", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 70; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2469, "Lista 21-dic n.º 69: Personas con su papel en el campo de personas", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 69; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2468, "Lista 21-dic n.º 68: Color de etiqueta por momento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 68; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2467, "Lista 21-dic n.º 67: Estrellas", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 67; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2466, "Lista 21-dic n.º 66: Palabras clave estándar", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 66; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2465, "Lista 21-dic n.º 65: Un resumen de una línea, pensado para leer", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 65; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2464, "Lista 21-dic n.º 64: Nunca cortar un nombre a media palabra", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 64; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2463, "Lista 21-dic n.º 63: Nombre corto y completo en los metadatos", False,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 63; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md) APAGADA de fábrica: cambia una regla de la persona")
registrar(2462, "Lista 21-dic n.º 62: Lente y distancia", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 62; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2461, "Lista 21-dic n.º 61: Foto de grupo completa", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 61; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2460, "Lista 21-dic n.º 60: Fotos de detalle", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 60; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2459, "Lista 21-dic n.º 59: Color dominante y tono", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 59; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2458, "Lista 21-dic n.º 58: Fotos ya editadas o no", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 58; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2457, "Lista 21-dic n.º 57: Fotos verticales de verdad", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 57; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2456, "Lista 21-dic n.º 56: Recorte sugerido para 9:16 y 16:9", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 56; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2455, "Lista 21-dic n.º 55: Ojos cerrados de cualquiera, no solo de la principal", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 55; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2454, "Lista 21-dic n.º 54: Luz de la cara en todas", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 54; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2453, "Lista 21-dic n.º 53: Ráfagas: la mejor de cada una", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 53; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2452, "Lista 21-dic n.º 52: El texto entero de cada discurso, guardado junto al material", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 52; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2451, "Lista 21-dic n.º 51: Idioma de cada frase", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 51; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2450, "Lista 21-dic n.º 50: Silencio real", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 50; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2449, "Lista 21-dic n.º 49: Audio en un solo canal", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 49; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2448, "Lista 21-dic n.º 48: Sonido saturado", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 48; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2447, "Lista 21-dic n.º 47: Viento y golpes al micrófono", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 47; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2446, "Lista 21-dic n.º 46: Música del salón reconocida como música", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 46; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2445, "Lista 21-dic n.º 45: Risas y aplausos con su segundo exacto", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 45; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2444, "Lista 21-dic n.º 44: Nombres dichos en voz alta", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 44; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2443, "Lista 21-dic n.º 43: Palabras clave por tipo de evento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 43; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2442, "Lista 21-dic n.º 42: Calidad de la voz en nota", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 42; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2441, "Lista 21-dic n.º 41: Quién habla, por la voz", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 41; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2440, "Lista 21-dic n.º 40: La voz manda sobre el momento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 40; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2439, "Lista 21-dic n.º 39: La frase empieza donde empieza", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 39; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2438, "Lista 21-dic n.º 38: El fotógrafo y su equipo, fuera", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 38; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2437, "Lista 21-dic n.º 37: Posados marcados por medida", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 37; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2436, "Lista 21-dic n.º 36: Cuántas personas hay", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 36; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2435, "Lista 21-dic n.º 35: La misma persona con otra ropa", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 35; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md) YA SE CUMPLÍA: las personas se agrupan por la huella de la "
          "CARA (caras.agrupar, ArcFace/SFace, y la 1459 une a la misma de perfil o con velo); la ropa no cuenta. Este "
          "interruptor no cambia nada")
registrar(2434, "Lista 21-dic n.º 34: Niños y mayores", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 34; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2433, "Lista 21-dic n.º 33: Personas tapando al sujeto", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 33; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2432, "Lista 21-dic n.º 32: Sonrisa y ojos abiertos por tramo en video", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 32; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2431, "Lista 21-dic n.º 31: Hacia dónde miran", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 31; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2430, "Lista 21-dic n.º 30: Tamaño de la cara por tramo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 30; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2429, "Lista 21-dic n.º 29: Quién falta en el video", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 29; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2428, "Lista 21-dic n.º 28: Papeles de la familia", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 28; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2427, "Lista 21-dic n.º 27: Los dos novios como pareja principal", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 27; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2426, "Lista 21-dic n.º 26: Cuadros repetidos o congelados dentro de la toma", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 26; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2425, "Lista 21-dic n.º 25: Estabilización que ya trae el archivo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 25; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2424, "Lista 21-dic n.º 24: Zoom digital del celular", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 24; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2423, "Lista 21-dic n.º 23: Dedo, correa o mano en una esquina", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 23; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2422, "Lista 21-dic n.º 22: Velocidad del movimiento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 22; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2421, "Lista 21-dic n.º 21: Tipo de movimiento de cámara", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 21; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2420, "Lista 21-dic n.º 20: Horizonte torcido en grados", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 20; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2419, "Lista 21-dic n.º 19: Ruido por tramo", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 19; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2418, "Lista 21-dic n.º 18: Quemado en la piel y en el vestido", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 18; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2417, "Lista 21-dic n.º 17: Parpadeo de luces LED", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 17; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2416, "Lista 21-dic n.º 16: Respiración del foco", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 16; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2415, "Lista 21-dic n.º 15: Foco en el sujeto, no en el cuadro", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 15; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2414, "Lista 21-dic n.º 14: El mejor segundo, en todas las tomas", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 14; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2413, "Lista 21-dic n.º 13: Belleza por tramo también en el detalle", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 13; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2412, "Lista 21-dic n.º 12: El dron, con la hora de su propio registro", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 12; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2411, "Lista 21-dic n.º 11: Relojes de varias cámaras, alineados por el sonido", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 11; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2410, "Lista 21-dic n.º 10: Aviso cuando la IA y la hora no cuadran en muchas tomas", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 10; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2409, "Lista 21-dic n.º 9: Confianza del momento, guardada", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 9; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2408, "Lista 21-dic n.º 8: Subcapítulos dentro de cada momento", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 8; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2407, "Lista 21-dic n.º 7: Luz del lugar como pista", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 7; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2406, "Lista 21-dic n.º 6: Hora de puesta de sol del día y del lugar", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 6; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2405, "Lista 21-dic n.º 5: Detectar el traslado", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 5; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2404, "Lista 21-dic n.º 4: Las fotos sin GPS heredan el lugar del video más cercano en hora", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 4; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2403, "Lista 21-dic n.º 3: El lugar por GPS separa iglesia y salón", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 3; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2402, "Lista 21-dic n.º 2: Las fotos también las mira la IA grande, por tandas", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 2; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2401, "Lista 21-dic n.º 1: El nombre del archivo sigue al momento corregido", True,
          "(21-dic, «100 mejoras de análisis y metadatos», n.º 1; docs/100_MEJORAS_ANALISIS_Y_METADATOS.md)")
registrar(2397, "SFX: más variedad de subidas", True,
          "(21-dic, medido en el banco: solo 8 de 19 subidas duraban ≤ 3 s) las subidas que terminan en un golpe se "
          "eligen por lo que tardan en subir (17 sirven) y se les recorta la cabeza. Apagada, solo las cortas")
registrar(2396, "Bailes en vivo sin salto de volumen", True,
          "(21-dic, medido en el video de 15 min de la boda 19-dic: el primer baile en vivo sonaba 3,8 LU sobre la "
          "música de fondo, con +6 LU en un segundo al entrar) cada baile en vivo queda 2 dB más bajo y entra en "
          "1,2 s. Apagada, como antes (los discursos y votos no cambian en ningún caso)")
registrar(2395, "Plantillas: el último plano es el momento más bonito", True,
          "(21-dic, la persona: «mejora los finales de las plantillas») el cierre de cada plantilla pesa lo bonito del "
          "tramo (beso, primer baile, vals, bengalas) como en los videos del programa (mejora 2384). Apagada, solo la "
          "emoción medida y que salga la festejada")
registrar(2394, "Plantillas automáticas con diseño sonoro", True,
          "(21-dic, la persona: «mejora los SFX de todas las plantillas») Horizontal 1 y 2 y AUTOMATICO 1-3 llevan "
          "subida y golpe donde entra la fiesta, aire en cada cambio de momento y golpe suave en la cámara lenta y en "
          "el último plano. Apagada, suenan solo con su música")
registrar(2393, "Música cristiana en todas las plantillas (página Horizontal)", True,
          "(21-dic, la persona: «una opción para cambiar a música cristiana en todas las plantillas, para personas "
          "religiosas, y nada de reguetón o banda») con el interruptor encendido todo suena con el estilo CRISTIANA "
          "(sin canciones todavía, el CLÁSICO), sin el mix de fiesta. Apagada, el interruptor no hace nada")
registrar(2392, "Videos largos: la misma toma nunca dos veces seguida", True,
          "(21-dic, visto en el plan de 45 min de la boda 19-dic) dos planos seguidos de la misma toma se separan con "
          "el plano de relleno de al lado. Apagada, pueden quedar juntos cuando uno venía alargado")
registrar(2391, "Lo medido al armar y la estructura de cada plantilla, junto al material", True,
          "(21-dic, la persona: «deja en la carpeta de videos los metadatos necesarios para que ya no vuelvas a "
          "analizarlos» y «la estructura de todas las plantillas») la bóveda se pone al día también al terminar de "
          "armar (voces, cortes, encuadre) y guarda el plan de cada plantilla, plano a plano. Apagada, la bóveda solo "
          "se pone al día al terminar el análisis")
registrar(2390, "Horizontal 6: el video de 45 minutos", True,
          "(21-dic, la persona: «crea una plantilla horizontal 6 de 45 minutos») una tarjeta más en Tráilers › 15-30 "
          "min: el video largo del programa (momentos en vivo con su voz, piano y la fiesta al final) en 45 min. "
          "Apagada, la tarjeta no existe")
registrar(2389, "Vals, bailes y coreografías sin nada encima", True,
          "(21-dic, la persona: «si es un vals, una coreografía o un baile no metas cortes ni fotos encima: tienen "
          "que verse tal y como son») un baile en vivo va limpio de principio a fin: ni tomas de apoyo, ni fotos, ni "
          "parches sobre lo que se ve mal. Sobre votos, sermones y palabras sigue habiendo tomas de apoyo. Apagada, "
          "como antes: lo malo del baile se tapaba")
registrar(2388, "Fotos solo si hacen falta: antes, otra parte de las tomas", True,
          "(21-dic, la persona: «solo rellenas con fotos si es necesario para llegar a los tiempos»; el de 15 min de "
          "la boda 19-dic llevaba 3:15 de fotos con 53 min grabados) en 15 y 30 min, antes de poner una foto entra "
          "otra parte que aún no salió de una toma larga con gente de ese momento. Apagada, primero las fotos")
registrar(2387, "El video de 15 y el de 30 min duran lo que dicen", True,
          "(21-dic, la persona: «respeta las plantillas y sus tiempos: si dice 30 minutos son 30 minutos»; el de 15 "
          "min de la boda 19-dic salió de 13:47) ya no se acortan cuando el material no alcanza: se llenan con fotos "
          "del momento y, si tampoco alcanza, con otra parte de las tomas. Apagada, como antes: más cortos, sin relleno")
registrar(2386, "Los momentos del día salen de lo que la IA vio, no de las fotos sin mirar", True,
          "(21-dic, visto en la boda 19-dic, sin preparativos: 486 fotos sin mirar le ganaban a los 50 videos que la "
          "IA vio y la ceremonia quedó «maquillaje») cuando hay más archivos sin mirar que mirados, el paso de un "
          "momento al siguiente lo marcan los vistos y lo demás toma el momento del visto más cercano en la hora. "
          "Apagada, como antes: todos votan")
registrar(2385, "Voces clave en las horizontales automáticas de 3 min", True,
          "(21-dic, la persona: «quiero que el video, la plantilla de 3 minutos, también tenga sonido»; eligió voces "
          "clave en Horizontal 1 y 2) hasta dos frases de voz original (quien habla de corrido: la prédica, los "
          "votos) suenan sobre la música, que baja debajo; en sincronía si se ve a quien habla. Se apaga también con "
          "la voz del de 3 min en Ajustes. Apagada, solo música")
registrar(2384, "El plano final es el momento más bonito", True,
          "(20-dic, la persona: «sí, aplica para cualquier material, para el momento más bonito»; el 1 min de la boda "
          "27-nov cerraba en la mesa con alguien hablando) el cierre premia lo que la IA vio en esos cuadros (beso, "
          "primer baile, vals, baile, lágrimas, risas…), la emoción y la belleza que le puso a la toma, y un discurso "
          "vale la mitad. Apagada, como antes: lo más firme y con más emoción en las caras")
registrar(2383, "Dos discursos nunca seguidos en 1 y 3 min", True,
          "(20-dic, visto en el storyboard del 1 min de la boda 27-nov: tres planos seguidos de la mesa de los novios "
          "con alguien hablando, casi iguales) en los videos de 1 y 3 min, el segundo discurso seguido se cambia por "
          "otra toma de la fiesta. Apagada, solo el tope del 20 %")
registrar(2382, "La revisión de cámara lenta no pregunta lo que ya se sabe malo", True,
          "(20-dic, medido con la boda 27-nov: 9 % de los cuadros, unos 6 min de IA) la toma que la IA grande dio por "
          "mala de principio a fin, y el arranque y el final que dijo que sobran, no se le vuelven a preguntar cada "
          "medio segundo: quedan como no vistos y nunca van en cámara lenta. Apagada, se pregunta todo")
registrar(2381, "El tope de grupos posando vale hasta el final de la plantilla", True,
          "(20-dic, medido en seco con la boda 27-nov: las pasadas de «mismo tema» y «lo que se ve mal» metían otra "
          "vez grupos posando, 11 de 70 planos en la Plantilla 4) con el tope del 10 % lleno, esas pasadas eligen una "
          "toma que no sea de gente posando. Apagada, como antes")
registrar(2380, "Las carpetas de cada toma, dentro de sus metadatos", True,
          "(20-dic, la persona: «deja carpetas en los metadatos para que no se pierdan nunca») cada foto y video lleva "
          "escrito el evento, la carpeta en la que llegó y su carpeta del media pool de DaVinci (grupo CARPETAS del "
          "comentario). Apagada, sin ese grupo. Al encenderla o apagarla los metadatos se reescriben una vez")
registrar(2379, "Bóveda de metadatos: una carpeta por evento y todo junto al material", True,
          "(20-dic, la persona: «deja carpetas en los metadatos para que no se pierdan nunca») DATOS/metadatos/<EVENTO> "
          "guarda el análisis del evento con una copia por día, y junto al material (.trailer/boveda) van las huellas "
          "de la IA, los cortes de escena y los giros de sus archivos; lo que falte en el programa se recupera de ahí. "
          "Apagada, como antes: solo la ficha .trailer/analisis.json")
registrar(2378, "La IA de las tomas mira después de la IA grande si no caben juntas", True,
          "(20-dic, auditoría del registro del 18-dic, tarjeta de 16 GB: con las dos a la vez la revisión cuadro a "
          "cuadro iba 8 veces más lenta y la ventana se trabó 43 veces en 8 min) con una tarjeta de menos de 20 GB y "
          "la IA grande con algo que mirar, la IA de las tomas (belleza, momentos, emoción) espera a que termine. "
          "Apagada, como antes: las dos a la vez")
registrar(2377, "La cabina de fotos, vista directo por la IA", True,
          "(20-dic, auditoría de los videos de la boda 27-nov: 3 planos de la cabina en AUTOMATICO 1 y 2 en la PLANTILLA "
          "5) cada toma lleva cuánto parece la cabina de fotos (paredes blancas inflables, gente posando con sombreros) "
          "contra la fiesta, sacado de su huella guardada, sin volver a mirar; las que lo son no entran a NINGUNA "
          "plantilla. Apagada, como antes: solo las automáticas y solo si la IA las veía «maquillaje» o preparativos")
registrar(2375, "El vertical de 1 min solo si lo eliges", True,
          "(18-dic, la persona: «no lo activé y no tuvo que salir ninguno») con el de 1 min horizontal ya no sale solo "
          "su VERTICAL 1 min: salen solo los verticales que elijas en «Vertical». Apagada, como desde el 7-dic: el de "
          "1 min sale siempre también en vertical, con la misma música")
registrar(2374, "Quién habla, con la boca y el sonido (LR-ASD)", True,
          "para encuadrar a quien habla (y los acercamientos de los discursos), la IA LR-ASD mira a la vez la boca de "
          "cada cara y el sonido: no confunde a quien sonríe o mastica con quien habla. Solo en esta PC (motor local)")
registrar(2849, "El final de los videos largos, solo fiesta", True,
          "(23-dic, la persona: «el final, una toma de la fiesta») en los planos rápidos del cierre ya no entra una bendición ni "
          "la ceremonia: pasan a baile, brindis, ramo o pastel (orden_escenas.cola_de_fiesta). Apagada, como antes")
registrar(2848, "Encima de lo que se dice, solo su propia escena", True,
          "(23-dic, VISTO en el de 30 min de la boda 14-nov: la entrega de la novia y el pasillo vacío encima de los votos) "
          "lo que se pone encima de un momento en vivo es de esa misma escena y de ese rato; si no hay y debajo se ve bien, "
          "no se pone nada (orden_escenas.apoyos). Apagada, como antes: cualquier toma del capítulo")
registrar(2847, "La cámara con la hora dudosa, donde le toca", True,
          "(23-dic, VISTO en el de 30 min de la boda 14-nov: el baile del novio con su mamá en medio de la bendición de la "
          "casa) una toma con la hora inventada se pone por lo que se ve: un baile no va en medio de una bendición ni antes de "
          "entrar a la fiesta, y sigue el orden de su cámara; si el análisis ya dice su escena, manda (orden_escenas.dia). "
          "Apagada, por la hora que traiga")
registrar(2846, "El dron, corto y para abrir la escena", True,
          "(23-dic, VISTO en el de 30 min de la boda 14-nov: la fachada de la iglesia cuatro veces, 8 a 15 s, dos en medio de "
          "los votos) en los videos largos, un plano de dron por escena y de 8 s como mucho; el tiempo que sobra lo llenan "
          "tomas de esa parte del día que no salían (orden_escenas.dron_corto). Apagada, como antes")
registrar(2845, "Cada escena entera y a su hora", True,
          "(23-dic, VISTO en el de 30 min de la boda 14-nov: el pastel y el ramo, diez veces uno tras otro; la bendición partida "
          "por el baile; la salida de la iglesia antes de la misa) en los videos largos cada escena se cuenta de principio a fin "
          "antes de pasar a la otra: las partes de una misma toma van en un plano seguido, y lo que se veía dos veces cede su "
          "tiempo a lo que falta (orden_escenas). Apagada, como antes")
registrar(2886, "El recorte vertical no busca dos veces lo que no está", True,
          "(24-dic, MEDIDO en la boda 62: 480 de los 633 s de la revisión eran del vertical de 1 min) si la IA ya buscó a la pareja "
          "o a la festejada en un trozo y no está, se anota y no se vuelve a buscar en cada plan. Apagada, como antes")
registrar(2915, "Si es la ceremonia, no cuenta como fiesta", True,
          "(24-dic; MEDIDO en 12 eventos: acierta en 5 de 6) cuando la IA ve ceremonia al mirar la toma de principio a fin y fiesta "
          "en la primera mirada (la ceremonia en el salón, con las mesas puestas), vale lo que vio entera. No reanaliza nada. "
          "Apagada, como antes")
registrar(2907, "En unos XV años no hay novios", True,
          "(24-dic; MEDIDO en 20 tomas de un XV: a quién enseña la toma, de 18 a 20 bien) la IA que mira cada toma solo puede elegir "
          "a los protagonistas de ese evento: a la quinceañera, de blanco y con corona, la llamaba a veces «novia». Apagada, como antes")
registrar(2908, "Lo borroso lo decide lo que se ve, no la medida", True,
          "(24-dic; MEDIDO en 70 tomas de dos XV: tiraba 5 de 61 buenas; ahora, ninguna) de noche o con luces el programa mide "
          "desenfoque donde no lo hay y la IA que mira cada toma a veces lo copiaba: un brindis nítido quedaba fuera por «borroso». "
          "Apagada, como antes")

registrar(2919, "La salida de los novios es de la ceremonia", True,
          "(24-dic, VISTO en una ceremonia civil en el salón de la fiesta) la salida de los novios, minutos después de los "
          "anillos o el beso, cuenta como ceremonia aunque alrededor haya mesas, chispas o burbujas. No reanaliza nada. Apagada, "
          "como antes")
registrar(2918, "La primera mirada, sin releer la pregunta", True,
          "(24-dic) la pregunta de la primera mirada es la misma en todas las tomas: la IA grande la recuerda y lee solo los "
          "cuadros (la mitad que antes). Apagada, la lee entera cada vez")
registrar(2917, "La IA grande sí cabe con DaVinci abierto", True,
          "(24-dic, VISTO en el registro del 21, 22 y 23-dic) el programa creía que la IA grande ocupa 11 GB, como la de antes; la de "
          "hoy, 8,5. Con DaVinci abierto decía «no cabe» y el vertical se encuadraba sin ella. Apagada, como antes")
registrar(2916, "La pregunta de cada toma, sin releer lo que no cambia", True,
          "(24-dic; MEDIDO alternando, 20 tomas: un 30 % menos de tiempo por toma) lo que es igual en todas las tomas va en un "
          "mensaje aparte y la IA grande lo recuerda de una a otra. Apagada, lo lee entero cada vez")
registrar(2914, "En vertical, los dos novios si caben", True,
          "(24-dic; MEDIDO a ojo en 52 franjas de una boda: bien, de 38 a 50; mal, de 9 a 1) al recortar una toma acostada a 9:16 en "
          "una boda, la IA grande busca la cabeza de ella y la de él: la franja lleva a los dos si caben y, si no, a ella entera. "
          "Apagada, como antes")
registrar(2913, "La hora loca, la liga y la bendición, por su nombre", True,
          "(24-dic; MEDIDO: el momento clave, de 134 a 143 bien en 162 tomas de cinco bodas) la IA que mira cada toma ya puede "
          "decir que es la hora loca, la liga o la bendición de la familia: antes no estaban en su lista y decía «brindis», «pastel» "
          "o nada. Apagada, como antes")
registrar(2912, "La fase, también en la ceremonia civil o en el salón", True,
          "(24-dic; MEDIDO: la parte del evento, de 69 a 104 bien en 110 tomas de cuatro bodas sin iglesia) la IA que mira cada "
          "toma de principio a fin sabe que la ceremonia puede ser ante un abogado, en una casa o en el salón de la cena. Apagada, "
          "como antes")
registrar(2911, "La ceremonia civil no es la fiesta", True,
          "(24-dic; MEDIDO: el momento, de 22 a 29 bien en 39 tomas de bodas civiles, y de 46 a 50 en 52 de una de iglesia) "
          "la primera mirada de cada toma reconoce el cortejo y la firma aunque sean en el salón, con las mesas puestas, y no toma "
          "por ceremonia la bendición de la familia en casa. Apagada, como antes")
registrar(2910, "Un beso, solo si es un beso", True,
          "(24-dic; MEDIDO en 126 cuadros de 12 eventos: 10 besos y 110 abrazos, bailes o bendiciones) el «beso» que la IA ve en "
          "un cuadro suelto solo cuenta si otra IA o lo que se dijo de la toma lo sostiene. No vuelve a analizar nada. Apagada, "
          "como antes")
registrar(2896, "Una bendición o un baile no es un posado", True,
          "(24-dic, VISTO en la boda 62: la familia echando pétalos a los novios contaba como «la familia posando», que sale una "
          "sola vez) en lo ya analizado, si el momento de la toma o las IA de acciones dicen que bailan, bendicen o brindan, el "
          "armado no la trata como una foto de grupo. No vuelve a analizar nada. Apagada, como antes")
registrar(2895, "Posar es mirar a la cámara", True,
          "(24-dic, la persona: «mejora todas las IAs»; VISTO en la boda 62: de 23 tomas que la IA llamó «posan», 18 no posaban: "
          "la bendición de la familia, los novios oyendo el brindis, un baile abrazados; MEDIDO en cinco bodas: lo que hacen, de 138 "
          "a 146 bien en 162 tomas) la IA que mira las tomas ya distingue "
          "posar para la foto de estar ahí mirando o escuchando, y nombra las bendiciones de familia. Apagada, como antes")
registrar(2894, "El video del dron entra volando", True,
          "(24-dic, la persona: «mejora su intro»; VISTO en la boda 62: segundo y medio quieto y la fecha tapando la fachada) abre "
          "de negro con el vuelo a toda velocidad, que se frena en un golpe de la canción cuando ya se ve el lugar entero; ahí "
          "entra la fecha o la frase, en el cielo, sin tapar nada. Apagada, como antes")
registrar(2893, "El dron, como lo montaría un editor", True,
          "(24-dic, la persona: «mejora el armado del dron, que deje de tomas malas o estáticas sin sentido»; VISTO en la boda 62: "
          "un muro con una camioneta y el nombre encima de los novios) se mide cuánto vuela cada toma de verdad (una vuelta "
          "alrededor de la iglesia contaba como quieta) y la IA mira qué hay en el cuadro: fuera muros, carros, lo cortado y lo "
          "quieto sin nadie; un paseo lento va más rápido, y con el dron quieto el cuadro se cierra sobre los novios. Apagada, "
          "como antes")
registrar(2892, "El resumen y la fachada, a su hora", True,
          "(24-dic, VISTO en el de 30 min de la boda 62: la salida de la iglesia en medio de la bendición de la casa y la fachada "
          "después de que ella ya iba por el pasillo) el resumen del principio de los videos largos también va en el orden del "
          "día, y la iglesia vista desde el aire sale antes de entrar. Apagada, como antes")
registrar(2890, "Fotos sin cabezas cortadas", True,
          "(24-dic, VISTO en el de 30 min de la boda 62: los novios junto al pastel, sin cabezas) una foto llena la pantalla "
          "perdiendo un poco de arriba y de abajo: si ahí hay una cabeza, se corre lo justo para que se vea entera. Apagada, "
          "todas van al centro, como antes")
registrar(2891, "En vertical, ninguna cara partida por el borde", True,
          "(24-dic, VISTO en el vertical de esa boda, 0:23: media cara de la novia) si los dos novios no caben enteros en el "
          "recorte, se ve a uno entero en vez de a los dos a medias, y se cuenta lo que acerca el estabilizador. Apagada, "
          "como antes")
registrar(2889, "El volumen, medido en la sexta parte del tiempo", True,
          "(24-dic, MEDIDO en el de 30 min de la boda 62: 37 s, ahora 6,6) antes de dejar el audio a -14 LUFS se mide con la misma "
          "norma pero sin pasar por el normalizador; el audio que queda es el mismo. Apagada, como antes")
registrar(2921, "Ningún plano sin que el juez lo vea", True,
          "(24-dic, VISTO en la boda 62 ya renderizada: el único plano malo del vertical, el novio saliéndose por el borde, era el "
          "único de sus 29 que nadie había mirado) después del juez, varios pasos cambian planos y lo que él no conocía pasaba por "
          "bueno. Ahora, lo último de cada plan, mira eso —también las tomas de apoyo de un momento en vivo— y lo malo deja su sitio a "
          "otro trozo de su hora. Lo ya visto no se vuelve a mirar. Apagada, como antes")
registrar(2920, "El juez ve la foto como sale en el video", True,
          "(24-dic, VISTO en el de 30 min de la boda 62: de sus 16 planos malos, 10 eran fotos con buena nota) la miraba entera y el "
          "video la enseña recortada y empezando más de cerca: la novia salía sin cabeza con un 8. MEDIDO en 130 fotos: de 20 malas "
          "veía 7 y ahora 17, y las otras 3 quedan como flojas. La floja (de espaldas, algo que tapa, sin cara a la vista) cede su "
          "sitio a una mejor de su mismo rato y no van más de dos seguidas sin una cara (el pastel solo). Las mira cuando el plan ya "
          "casi no cambia: casi las mismas preguntas que antes. Apagada, como antes")
registrar(2888, "El juez también mira las fotos", True,
          "(24-dic, VISTO en el de 30 min de la boda 62: una espalda tapando media foto durante 12 s, unos altavoces, una movida) "
          "las fotos que van a salir las mira la IA una vez, como a los videos: las tapadas, de espaldas, movidas o vacías no "
          "entran y va otra de su momento. Apagada, como antes")
registrar(2887, "Las demás plantillas, sin hacer esperar", True,
          "(24-dic, MEDIDO: 25 s) al empezar a armar, la estructura de las plantillas que no se van a armar se hace con lo que el "
          "juez ya recuerda, sin encender las IA. Apagada, como antes")
registrar(2809, "La revisión final entiende todas las cámaras", True,
          "(23-dic, VISTO en la boda del 14-nov: «53 de 170 planos sin que el juez los haya mirado», y sí los había mirado) "
          "antes de renderizar, los planos de las cámaras que no cuentan desde cero se cruzan con lo que la IA vio de ellos: sin "
          "avisos falsos, con los que faltaban, y se ven en la vista rápida. Apagada, como antes")
registrar(2808, "En vertical, nada fuera de su hora", True,
          "(23-dic, VISTO en el vertical de la boda del 14-nov: la novia con su vestido en la cama, en plena fiesta) lo que se ve "
          "que son preparativos no entra en la ceremonia ni en la fiesta. Apagada, como antes: solo lo hacían las plantillas")
registrar(2807, "Una toma, dos veces solo si se ve distinta", True,
          "(23-dic, VISTO en el vertical de la boda del 14-nov: el corte del pastel dos veces con el mismo cuadro) en los videos de "
          "1 y 3 min, el segundo plano que se ve igual le deja el sitio a otra toma de ese momento. Apagada, como antes")
registrar(2806, "En vertical se ve a los novios", True,
          "(23-dic, VISTO en el vertical de la boda del 14-nov: una señora de perfil y los novios fuera) en 1 y 3 min, un plano "
          "horizontal recortado que no enseña a los novios o a la festejada, o solo le asoma la cara por abajo, se cambia por "
          "otro trozo u otra toma. Apagada, como antes")
# 2930-2934 (24-dic, la persona: «mejora las animaciones»): la ventana, MIRADA cuadro a cuadro con capturas_web/guion_movimiento.py
registrar(2945, "Sin frases en bucle", True,
          "(24-dic, VISTO en la boda 62: «…siempre se han, se han, se han, se han…» pegado a un buen discurso) donde Whisper no "
          "entiende lo que se dice, a veces repite lo mismo sin parar: esas frases ya no se escriben. Una oración que se repite de "
          "verdad se oye con confianza y se queda. Solo en lo que se escuche desde ahora. Apagada, como antes")
registrar(2944, "Un discurso largo no es un estribillo", True,
          "(24-dic, MEDIDO en la boda 62: el discurso más largo, 193 s de un familiar, se tiraba porque un texto largo siempre "
          "repite palabras) si un pasaje se repite se mira de 40 en 40 palabras. Los estribillos siguen fuera. Solo en lo que se "
          "escuche desde ahora. Apagada, como antes")
registrar(2942, "Un pasaje, una voz", True,
          "(24-dic, VISTO en el XV del 19-dic: la carta del papá, 87 s, se perdía entera porque detrás, sin pausa, el animador da las "
          "gracias) si en un pasaje hablan dos por turnos se parte donde cambia la voz, en vez de tirarlo; y una frase con un hueco "
          "de música en medio son dos. Solo en lo que se escuche desde ahora. Apagada, como antes")
registrar(2943, "Una risa no es un llanto", True,
          "(24-dic, «mejora todas las IAs»; MEDIDO en una boda y un XV, 153 min: de las 3 risas «seguras» una era la madre hablando "
          "entre sollozos y otra un carraspeo) la risa se oye en dos pasos, de cerca, y se compara con un llanto, un rezo y una "
          "tos. Quedan 2 y las dos lo son. Solo en lo que se escuche desde ahora. Apagada, como antes")
registrar(2941, "El idioma, solo si de verdad se oye", True,
          "(24-dic, VISTO en la boda 62: el animador, en español, quedó escrito en inglés por un «What?» de la canción) Whisper "
          "cambia de idioma solo con 3 s de voz o más y si en ese idioma se entiende mejor que en español. En 348 tomas ya "
          "escuchadas, las 2 que salieron en otro idioma eran falsas. Solo en lo que se escuche desde ahora. Apagada, como antes")
registrar(2940, "El oído entra en la tarjeta en cuanto cabe", True,
          "(24-dic, «mejora todas las IAs»; MEDIDO en la boda 62, 133 tomas: aparta 0,8 GB de video en vez de 2,2 y oye lo mismo) "
          "con la IA grande cargada pedía 4,5 GB libres y, si no los había, escuchaba TODO en el procesador, decenas de veces más "
          "lento. Ahora pide 2, espera un poco si no hay sitio y vuelve a mirar en cada toma. Apagada, como antes")
registrar(2930, "Al cambiar de página, una se va y luego entra la otra", True,
          "la de antes se va hacia su lado en 0,1 s y la nueva entra después (VISTO: al volver al Inicio, Ajustes quedaba 170 ms "
          "encimado sobre el astrolabio); las piezas del Inicio llegan una tras otra en 0,35 s. Apagada, el fundido de antes")
registrar(2931, "Las páginas entran en medio segundo", True,
          "Horizontal, Vertical y Ajustes salen por partes en 0,4-0,65 s (tardaban de 0,9 a 1,3 y el botón principal salía a los "
          "0,65). Apagada, a su paso de antes")
registrar(2932, "Soltar la carpeta: la recibe la esmeralda", True,
          "«Suelta aquí» sube a su sitio y se retira (salía y se iba de golpe), y al soltar se mete en la esmeralda del astrolabio, que "
          "la recibe con su onda (qml/Soltar.qml). Apagada, la hoja de siempre")
registrar(2933, "El astrolabio viaja a la sala", True,
          "al entrar un evento a la sala de espera, el astrolabio va a su sitio nuevo y el título llega cuando se fue el otro (se veían "
          "dos astrolabios a la vez). Apagada, un fundido de una imagen a la otra")
registrar(2934, "La espera, viva desde el principio", True,
          "la tira de la sala respira mientras no hay ninguna toma medida (eran dos bloques grises quietos). Apagada, quieta")
registrar(2935, "Se entra al armado por la esmeralda", True,
          "al pulsar «Empezar» el astrolabio se acerca y se deshace mientras llega la página del armado (desaparecía en un cuadro y el "
          "centro quedaba vacío); al volver al Inicio sus piezas llegan una tras otra. Apagada, de golpe")
registrar(2936, "El título cambia sin saltos", True,
          "el texto de antes se va y el nuevo entra ya con su ancho (salía un cuadro en chiquito). Apagada, de golpe")
registrar(2950, "Nunca la misma toma dos veces seguidas", True,
          "(25-dic, VISTO en la película de la boda 62) tras la última mirada al plan, el resumen se pone a su hora y después se "
          "quita la misma toma seguida (antes era al revés). Apagada, como antes")
registrar(2951, "El resumen del principio no repite tomas", True,
          "(25-dic, VISTO en la película de la boda 62: el pastel tres veces en el resumen) al cambiar un plano flojo del resumen "
          "de un video largo se busca primero una toma que ahí no salga: cada una, una vez. Apagada, como antes")
registrar(2952, "El mismo plan en cualquier equipo", True,
          "(25-dic, VISTO en esa película) la última mirada al plan se cortaba a los 4 segundos: con el equipo cargado quedaba a "
          "medias y el mismo evento salía distinto. Ahora se cuenta lo que mira, no el tiempo. Apagada, como antes")
registrar(2953, "El brindis que sí cabía", True,
          "(25-dic, VISTO en la boda 62) un paso del día (brindis, sorpresa…) entra también si lo bueno de su toma dura lo que se "
          "ve del plano: lo grabado a 30 cuadros se ve al 80 % en la línea de 24. Apagada, como antes")
registrar(2954, "El final al ritmo no va y viene", True,
          "(25-dic, VISTO en esa película: ramo, pastel, ramo, pastel) el final de la fiesta no toma trozos de los bailes que van "
          "enteros y, si hay con qué, una toma vuelve tras cuatro planos de otras, también en los repasos. Apagada, como antes")
registrar(2955, "El vals sale aunque solo tenga fotos", True,
          "(25-dic, VISTO en el de 30 min de la boda 62: se planeaba y el final de la fiesta lo quitaba) un momento importante que "
          "solo tiene fotos va entero y junto, antes del final al ritmo, primero los novios y sin fotos movidas ni repetidas. "
          "Apagada, como antes")
registrar(2956, "La IA del vertical cuenta preguntas, no segundos (en prueba)", False,
          "(25-dic) dos respuestas lentas apagaban la IA y en un equipo lento el recorte salía sin ella. Encendida, hasta 240 "
          "preguntas por video, sin alargar el armado más de un 15 %. Apagada, como antes")
registrar(2957, "Lo que la IA no contestó, otra vez (en prueba)", False,
          "(25-dic) lo que caía en una pausa de la IA se quedaba sin mirar. Encendida, se pregunta otra vez cuando vuelve, dentro "
          "del mismo 15 %. Apagada, como antes")
registrar(2958, "En la fiesta larga, video antes que fotos", True,
          "(25-dic, MEDIDO en la boda 62: 250 s de video grabado cambiados por fotos) un plano con gente que se parece a otros no "
          "se cambia por una foto si el capítulo ya lleva un 10 %; un paso del día sin video entra con su foto. Apagada, como antes")
registrar(2959, "Las fotos no dejan a nadie sin cabeza", True,
          "(25-dic, MEDIDO en la boda 62: de 339 fotos con gente, 214 le cortaban la cara o el pelo a alguien importante; ahora, unas 50) el "
          "encuadre y el movimiento de cada foto se ponen según dónde están las cabezas. Apagada, el zoom de DaVinci de siempre")
registrar(2960, "Las cabezas de las fotos, con la IA (en prueba)", False,
          "(25-dic) mide también a quien está de espaldas, de perfil o agachado, que el buscador de caras no ve. Cada foto, una vez. "
          "Apagada, solo las caras del análisis")
registrar(2961, "El video se acerca sin cortar cabezas (en prueba)", False,
          "(25-dic, MEDIDO en esa boda: 11 de 27 planos acercados) el segundo uso de una toma se acerca a donde caben las cabezas todo lo "
          "que dura; si no caben, menos o nada. Apagada, al centro")
registrar(2805, "El recorte vertical es el que se revisó", True,
          "(23-dic, VISTO en esa boda: un plano revisado con los novios en el centro salió corrido hacia una invitada) el recorte "
          "que se pone en la línea es el mismo que revisó la IA, sin medirlo otra vez. Apagada, como antes")
registrar(2373, "Coreografías y palabras siempre completas", True,
          "en los videos largos, una coreografía (vals, baile sorpresa, primer baile) va entera con su música, también "
          "si se grabó en varias partes seguidas; completa o nada. Y sus tomas (también las de otra cámara de ese "
          "instante), los votos, las prédicas, bendiciones y discursos nunca salen troceados bajo la música")

# ------------------------------------------------------------------ (25-dic) el análisis, sus metadatos y su carpeta: 3080-
registrar(3080, "Rearmar no vuelve a escribir los metadatos", True,
          "(25-dic, MEDIDO en la boda 62 ya analizada: 23 a 38 s de plan y 834 a 864 archivos escritos en cada rearmado) solo se "
          "escribe el archivo que cambió por algo suyo; en qué plantilla iría cada toma se planea una vez por evento y se guarda "
          "con él. Apagada, como antes: se planea y se reescribe casi todo cada vez")
registrar(3081, "Los metadatos salen ya con el nombre del evento", True,
          "(25-dic) el nombre se sabía recién al terminar de armar: la primera vez se escribían sin él y al rearmar otra vez los 864. "
          "Apagada, el nombre del último armado")
registrar(3082, "Quién sale en cada toma, siempre igual", True,
          "(25-dic, MEDIDO: 422 archivos reescritos porque «sale la persona festejada» iba y venía) las personas de cada toma se "
          "toman siempre de lo reconocido, desde la primera pasada. Apagada, como antes")
registrar(3083, "Las palabras de cada tipo de evento, también en una boda", True,
          "(25-dic, VISTO en la boda 62: «una maquilladora aplica maquillaje a la festejada», «fiesta de quinceañera») en una boda se "
          "dice novia y novios, como en una XV se dice festejada. Vale para lo ya analizado. Apagada, como lo dijo la IA")
registrar(3084, "Antes de llegar a la iglesia no hay ceremonia", True,
          "(25-dic, VISTO en esa boda: los papás poniéndole el velo en su casa, la salida y el carro eran «ceremonia») el GPS dice dónde "
          "se arregla la novia y dónde es la ceremonia. Apagada, solo lo que ve la IA")
registrar(3085, "Una sola frase por toma, y que no se contradiga", True,
          "(25-dic, MIRADAS 137 tomas) el título, el resumen y el nombre dicen lo mismo: lo que pasa de principio a fin, sin «la cámara "
          "se mueve» ni «salen de la iglesia» antes de la ceremonia. Apagada, como antes")
registrar(3086, "Un nombre que dice algo falso se corrige", True,
          "(25-dic) si el nombre de un archivo lleva una palabra de otro tipo de evento o contradice lo que se sabe de la toma, se "
          "renombra una vez. Apagada, el nombre puesto no cambia por eso")
registrar(3087, "Por qué se corta cada tramo, con sus palabras", True,
          "(25-dic, MIRADOS los tramos de 42 tomas: «al piso o sin gente» con los novios en cuadro) dice «de espaldas», «algo delante», "
          "«al techo» o «un tirón», lo que la IA o la medida vieron de verdad. Qué se corta no cambia. Apagada, como antes")
registrar(3088, "Una sola carpeta de metadatos por evento", True,
          "(25-dic, VISTO: 11 carpetas para 4 eventos) la carpeta es la de sus tomas, no la de su nombre: sigue al evento si cambia de "
          "nombre, de fecha o de carpeta soltada; las repetidas se unen y quedan enteras en ANTERIORES. Apagada, una por nombre")
registrar(3089, "La carpeta de metadatos, para leerla", True,
          "(25-dic) RESUMEN.txt (el día, lo mejor, lo que no sirve) y TOMAS.csv (cada foto y video, con Excel); lo del programa, aparte en "
          "«PARA EL PROGRAMA». Apagada, solo los archivos del programa")
registrar(3090, "Lo que la IA miró del dron viaja con el material", True,
          "(25-dic, MEDIDO: 80 s de la IA por 3 tomas de dron) lo del dron y lo del juez de cuadros se copia junto a los videos, y en otra "
          "PC no se vuelve a mirar. Apagada, queda solo en el programa")
registrar(3091, "Cada persona conserva su número", True,
          "(25-dic, MEDIDO: al entrar 5 archivos «Persona 21» pasaba a ser «Persona 24» y se reescribían 113 fotos) al volver a reconocer, "
          "quien ya estaba sigue con el suyo. Apagada, se numeran de nuevo cada vez")
registrar(3092, "Una carpeta METADATOS en cada carpeta de material", True,
          "(26-dic, la persona: «una carpeta de metadatos por carpeta de material con todo lo que se necesita para identificar el material») "
          "a la vista: resumen con el contexto, tablas con todo el análisis y cómo reconocer cada archivo, y la copia para el programa. "
          "Apagada, solo la carpeta oculta de siempre")
registrar(3093, "Si se pierde la carpeta oculta, vuelve desde METADATOS", True,
          "(26-dic) al copiar a otro disco o a la nube lo oculto se queda atrás: el análisis se recupera de la carpeta a la vista. Apagada, "
          "se busca solo en la oculta y en el programa")
registrar(3094, "El catálogo del material, con la imagen de cada archivo", True,
          "(26-dic) una página que se abre sin internet; cada imagen se saca una vez, de fondo mientras se arma. Apagada, sin catálogo")
registrar(3095, "Cada foto dice qué se ve", True,
          "(26-dic, VISTO: 728 fotos decían «Maquillaje · foto») una frase corta con lo que ya hay guardado: quién sale, qué hace y dónde "
          "(«La novia lanza el ramo»). Sin IA: 40 ms las 728. Apagada, como antes")
registrar(3096, "El momento clave de una foto, el de su hora", True,
          "(26-dic, VISTO: «arras» y «firma» en la bendición de la familia, «ramo» en la liga) lo que CLIP cree ver en una foto suelta no "
          "vale si es de otro momento o choca con el video de esa hora. Y su nombre, sin «0 S». Apagada, como antes")
registrar(3097, "¿De verdad son los novios? Se pregunta otra vez", True,
          "(26-dic, VISTO: «los novios caminan hacia el altar» y eran invitados con las ofrendas) solo donde la frase nombra a los novios y "
          "ni las caras ni la novia que se ve lo sostienen: a la IA se le enseña antes una foto de ellos. Una vez por toma, y nunca con "
          "la persona esperando el armado. Apagada, como antes")
registrar(3099, "El resumen y el catálogo, con las escenas del día", True,
          "(26-dic) «15:51 Entrada a la iglesia · 52 fotos y 7 videos» en vez de tres momentos y otra lista de lo que pasa; en el catálogo, "
          "una portada por escena para saltar a ella. Quién sale, sin repetir a los novios. Apagada, por momentos")
registrar(3190, "Una ubicación atrasada del celular no cambia el lugar", True,
          "(26-dic, VISTO: la entrada al salón con la ubicación de la iglesia) un ratito en otro sitio, sin tiempo para ir o volver, es del "
          "mismo sitio que las tomas de al lado. Apagada, como antes")
registrar(3191, "De parte de quién viene cada persona", True,
          "(26-dic, MEDIDO en 26 caras: 23 contra 1, 29 contra 0) «Persona 8 (de parte del novio)»: con quién de los dos sale cuando el otro "
          "no está; y quién arregla a la novia. Apagada, «familia cercana»")
registrar(3098, "En los preparativos, la novia por su nombre", True,
          "(26-dic, VISTO: «una mujer peina a otra» con la cara de la novia reconocida) a quien arreglan es ella. Apagada, «una mujer»")
registrar(3160, "Un anillo se abre al cambiar de capítulo", True,
          "(27-dic, la persona: «mejora los motion graphics en las plantillas») al pasar de los preparativos a la ceremonia, o de la ceremonia a la fiesta, una línea "
          "fina dibuja un anillo que se abre: por dentro ya se ve el plano siguiente. Nunca cruza una cara. Apagada, un corte, como antes")
registrar(3161, "Mosaico en la fiesta", True,
          "(27-dic, la persona: «mejora los motion graphics en las plantillas») cuatro imágenes entran al golpe de la canción alrededor del video, que sigue vivo en "
          "medio, y se apartan para dejar el plano siguiente a pantalla completa. Una vez por video, y otras imágenes, no las que ya salen. Apagada, no sale")
registrar(3162, "Las iniciales, escritas a pluma", True,
          "(27-dic, la persona: «mejora los motion graphics en las plantillas») las iniciales de los novios (o la de la festejada) dentro de su anillo, sobre la "
          "fachada o una toma aérea, donde no hay nadie. Solo si el evento tiene los nombres. Apagada, no sale")
registrar(3163, "Nadie sin cabeza, tampoco en lo grabado", True,
          "(27-dic, VISTO en una plantilla: el papá y la novia entrando a la iglesia, del cuello para abajo; así se grabó) en los trozos que el video va a usar "
          "se mide si a la gente que manda se le ve la cabeza, y si no, entra otro. Los detalles, la gente de espaldas y los planos del lugar no cuentan. "
          "Apagada, solo lo que diga la IA grande")
registrar(3309, "Los letreros del video, sobre sus tomas", True,
          "(31-dic; MEDIDO: «poniendo los títulos y textos» dura de 3 a 5 minutos y su animación salía una vez) cada texto que DaVinci acaba de poner se escribe "
          "en la página, sobre la toma en la que cae. En «Isla», la toma se ve dentro de las letras. Apagada, solo el nombre del evento, una vez")
registrar(3308, "Cada proceso del armado, con su animación", True,
          "(31-dic, la persona: «más procesos terminados de animaciones») encuadrar, la intro con sus fotos, las transiciones, el título y los sonidos y luces se ven "
          "mientras se hacen, con las tomas de ese video. Apagada, solo las cuatro de antes (3170)")
registrar(3307, "La emoción de las caras, con la IA grande", True,
          "(31-dic, MEDIDO en 384 caras de tres eventos: de 200 caras serias, la chica daba por emocionadas 52 y la grande 13; de 48 que ríen o lloran, "
          "40 y 43) quien solo mira hacia abajo ya no cuenta como un momento de emoción. Lo ya analizado se queda como está. Apagada, la chica, como antes")
registrar(3305, "Las caras, también de cerca", True,
          "(31-dic, MEDIDO en 472 cuadros de dos bodas: 970 caras mirando el cuadro entero y 246 más por trozos, casi todas de verdad: la novia con velo, el novio de "
          "perfil, los invitados del fondo) con ellas un título no tapa a nadie y el vertical encuentra más veces a la protagonista. Para saber quién es "
          "cada persona se sigue mirando entero: de perfil se confunden. Apagada, como antes")
registrar(3304, "Un baile, sin sus segundos borrosos o vacíos", True,
          "(30-dic, la persona: «solo para los videos de 15 y de 30 minutos y tampoco abusar, ya que es un momento especial») donde un baile sale borroso, tapado o "
          "sin nadie, otra toma de video de ese mismo rato encima: dos como mucho por baile, cortas, sin fotos y con su música de corrido. Que salgan de espaldas "
          "no se toca. Apagada, el baile va siempre tal como se grabó")
registrar(3303, "La fiesta de noche también se mira", True,
          "(30-dic, MEDIDO en una boda: el primer baile, el vals y la entrada, enfocados, sin que la IA los mirara porque de noche la medida del enfoque se "
          "equivoca) lo que quedó así de un análisis viejo se mira una vez en la sala de espera, nunca al armar; y si la IA vio bien un cuadro, una nota "
          "vieja de «borrosa» ya no lo tira. Apagada, como antes")
registrar(3302, "El destello, afinado con la canción", True,
          "(30-dic, MEDIDO en un video de 30 min: el mismo destello seis veces y siempre en el mismo tono, encima de canciones en otro) cada uno se hace con las "
          "notas de la canción que suena y es distinto del anterior. Apagada, como antes")
registrar(3301, "La música se cruza con el sonido en vivo, sin hueco", True,
          "(29-dic, MEDIDO en un video de 30 min: medio segundo casi en silencio antes y después de cada momento en vivo) la música baja mientras el sonido "
          "del evento entra y sube mientras se va. Apagada, como antes")
registrar(3300, "El final es de la fiesta, no de la bendición en la casa", True,
          "(29-dic, VISTO en un video de 30 min) la bendición de camino a la fiesta ya no cierra el video si hay tomas de la fiesta. Apagada, como antes")
registrar(3299, "Una toma firme nunca dobla la imagen", True,
          "(29-dic, VISTO en un video de 30 min: el fondo hecho un remolino en el baile del novio con su mamá) la corrección se mira en TODA la toma, no en "
          "cinco ratos; si dobla la imagen, esa toma va como se grabó. Apagada, como antes")
registrar(3298, "Los personajes del evento y sus momentos clave", True,
          "(29-dic, la persona: «que identifique las personas y los personajes principales y momentos claves, que tenga más contexto») la IA grande mira una "
          "vez a cada persona que se repite —edad, ropa, oficio— y, con quién sale en las fotos de familia, dice quién es: «mamá del novio (probable)», "
          "«mujer mayor de vestido morado», «sacerdote». Va en los metadatos, en RESUMEN.txt (con los momentos clave, su hora, quién sale y su mejor toma) "
          "y en PERSONAS.jpg. Apagada, como antes: «Persona 3»")
registrar(3297, "Las páginas se traen antes, sin parar la ventana", True,
          "(29-dic, VISTO en el registro: 1,8 s trabada al elegir «Isla» por primera vez) lo que cuesta de cada página, leerla y compilarla, se hace en "
          "segundo plano al abrir y, la de «Isla», al entrar en Ajustes. Apagada, como antes")
registrar(3296, "La ventana no espera a que nazca un hilo", True,
          "(29-dic, VISTO en el registro: la ventana 2,6 s trabada al terminar un armado) los hilos de los trabajos de fondo los hace nacer otro hilo: si "
          "Windows tarda, no espera la ventana. Apagada, como antes")
registrar(3295, "Una foto derecha no es una toma al revés", True,
          "(29-dic, VISTO: el aviso «TOMA AL REVÉS» en una foto derecha de alguien inclinado hacia atrás) lo que parece de lado en el video terminado se "
          "avisa solo si no es una foto: las fotos ya van derechas. Apagada, como antes")
registrar(3294, "Los novios quietos en el altar no entran ni dicen votos", True,
          "(29-dic, VISTO en una boda) la «entrada» que cae cuando la ceremonia ya empezó, y los «votos» mucho después de los anillos, se quitan. "
          "Apagada, como antes")
registrar(3293, "En un «Otro», una cámara sin poner en hora no manda", True,
          "(29-dic, VISTO en una boda armada como «Otro»: una cámara que marcaba 2018 dejaba sus 728 fotos antes que todos los videos) si la fecha de una "
          "cámara queda a más de 60 días de las que están en hora, se usa la hora corregida. Un viaje de varios días sigue igual. Apagada, como antes")
registrar(3292, "Antes del viaje a la iglesia, preparativos", True,
          "(29-dic, VISTO en una boda: la novia con la camioneta frente a su casa era «ceremonia») en una cámara sin GPS, el rato más largo sin grabar "
          "entre la casa y la iglesia es el viaje, y lo de antes es de los preparativos. Apagada, como antes")
registrar(3291, "Una cámara sin hora conserva su orden", True,
          "(29-dic, VISTO en una boda: 105 tomas sin sonido y con la fecha de otro año se repartían a ciegas, y la salida de la iglesia era una «entrada») "
          "si ni lo visto ni el sonido dicen la hora, se busca por lo que pasa en cada toma: preparativos, ceremonia y fiesta. Es aproximada, pero en su "
          "orden. Apagada, como antes")
registrar(3290, "Si la IA grande se cae, el análisis la espera", True,
          "(29-dic, VISTO: se cayó unos segundos y 133 tomas quedaron a medias, con el análisis dado por completo) se espera a que la tarjeta suelte "
          "la memoria, se enciende otra vez y, antes de acabar, mira lo que quedó. Así no se vuelve a analizar al armar. Apagada, como antes")
registrar(3280, "Más movimiento en las demás páginas", True,
          "(29-dic, la persona: «sigue mejorando los motions») sin cambiar ninguna página: al poner una plantilla en uso, una luz le da la vuelta desde el botón, "
          "la palomita cae y estalla y, en Vertical, su copia vuela a la lista del evento; en Horizontal los bloques del ritmo saltan a su compás; al "
          "encender un ajuste, la luz rodea su tarjeta; y «Empezar» llama cada 7 s. En los dos estilos. Apagada, como antes")
registrar(3271, "Un «Otro» que parece una boda, se pregunta", True,
          "(29-dic, VISTO: la boda 62 se armó como «Otro», sin votos, anillos ni primer baile) si la carpeta o el nombre del evento dicen boda o XV y el "
          "tipo es «Otro», al empezar se pregunta una vez. Y el tipo se lee también de la carpeta de arriba. Apagada, como antes")
registrar(3270, "El juez también mira los tráilers de un «Otro»", True,
          "(29-dic) en un evento «Otro» los tráilers se armaban sin que el juez mirara lo elegido. Ahora lo mira, y lo que tapa alguien, está oscuro o "
          "borroso cede a otra toma. Apagada, como antes")
registrar(3260, "Más movimiento en la página del trabajo", True,
          "(29-dic, la persona: «solo pule la actual con más motions») la misma página, con más vida: un estallido en cada paso hecho, en cada video armado y "
          "en cada hallazgo, una luz que corre por la barra y por el aro, las cifras que saltan, la toma que baja a su sitio en la línea y el final con chispas. "
          "En los dos estilos. Apagada, como antes")
registrar(3243, "La frase de la toma dice la acción que se repite", True,
          "(29-dic) si varios instantes de un video dicen que cortan el pastel, brindan o cantan, la frase lo dice, en vez de «están frente a una mesa». "
          "Con lo ya guardado: no se mira nada otra vez. Apagada, como antes")
registrar(3242, "Quién mira a quién en las fotos", True,
          "(29-dic) en las bodas, los metadatos dicen «la novia y el novio se miran» o «3 personas miran a la novia», solo cuando está claro. Apagada, "
          "o sin su IA, no se dice")
registrar(3240, "La IA grande mira cada foto una vez", True,
          "(29-dic, la persona: «sí, prográmalo») en las bodas, en la sala de espera, dice qué pasa en cada foto, quién sale, qué objetos hay y por qué "
          "sirve: unos 22 min por 650 fotos, una sola vez y sin hacer esperar a nadie. Apagada, la frase sale de reglas, como antes")
registrar(3231, "La foto dice por qué sirve", True,
          "(28-dic, la persona: «que cada foto y cada toma diga por qué sirve o no sirve») detrás de las estrellas, lo que de verdad las sube o las baja: "
          "quién sale, si sonríen, la luz, lo movida, los ojos y la ráfaga. Apagada, solo «Sirve, 4 de 5 estrellas»")
registrar(3230, "La frase de la foto no inventa", True,
          "(28-dic) en el baile o el brindis no dice «posan» solo porque miran a la cámara, ni «los novios» si se reconocieron todas las caras y él no está. "
          "Apagada, como antes")
registrar(3211, "Los videos en 4K, a 50 Mbps", True,
          "(28-dic, la persona: «súbelo a 50») «H.265 Master» da unos 20 Mbps también en 4K; con 50 se ve más nítido, sobre todo el dron, y pesa dos veces "
          "y media más. Apagada, «H.265 Master» tal cual")
registrar(3210, "El dron entra volando de corrido", True,
          "(28-dic, la persona: «los primeros segundos del dron están con cortes y no está fluido») la entrada es una sola pieza que arranca rápido y frena "
          "suave, con los cuadros mezclados como en una cámara. Apagada, tres trozos a distinta velocidad")
registrar(3200, "Todas las plantillas listas con un solo análisis", True,
          "(28-dic, la persona: «si luego quiero armar otra, no debe volver a analizar») mientras espera «Empezar», y al terminar un evento con la PC "
          "libre, la IA mira de una vez las tomas de todas las plantillas. Apagada, cada plantilla mira las suyas al armarla")
registrar(3170, "Lo que se le hace a cada toma, a la vista", True,
          "(27-dic, la persona: «mejora los motion graphics en la interfaz») mientras DaVinci arma, la página enseña cada cosa en el momento en que la hace, con "
          "las tomas de ese video y sin palabras: el temblor que se quita, el ruido que se limpia, la voz que se queda sola y las tomas que se unen. Apagada, la "
          "línea de siempre")
registrar(3110, "Todos los que hablan, a la misma altura", True,
          "(26-dic, MEDIDO en el video de 15 min de una boda: en la misma toma, los votos 9 dB por debajo del sacerdote) al limpiar una voz, quien habló "
          "lejos del micrófono se sube hasta donde está el otro, sin tocar los acentos de cada frase. Apagada, un solo volumen para toda la toma")
registrar(3111, "Lo que va en vivo, 3 dB sobre la música", True,
          "(26-dic, MEDIDO: los discursos y los bailes en vivo sonaban 8 dB más fuerte que la canción sola del final) Apagada, como antes")
registrar(3112, "El mismo equilibrio de principio a fin", True,
          "(26-dic, MEDIDO: la misma música, 6 dB más fuerte al principio del video que al final) el volumen final se pone de una vez para todo el "
          "video. Apagada, se va ajustando según lo que lleva sonado")
registrar(3114, "En plena ceremonia, los novios", True,
          "(26-dic, VISTO: en mitad de los votos, invitados caminando por el pasillo) en las plantillas no entra una toma de la ceremonia ya empezada "
          "donde no se reconoce a ninguno de los dos ni se ve a la novia, si quedan otras. Apagada, puede entrar")
registrar(3113, "El tiempo de limpiar las voces, en la cuenta", True,
          "(26-dic, MEDIDO: el video de 15 min calculaba 13 minutos y tardó 18) la primera vez que un material saca voces se suma lo que tarda limpiarlas; "
          "después ya están guardadas. Apagada, no se cuenta")
registrar(3115, "Quien habla, solo donde se ve bien", True,
          "(26-dic, VISTO: seis segundos de una cabeza tapando el cuadro mientras se oía una bendición) si el juez ya vio mal ese trozo, la voz sigue "
          "sobre la imagen que había. Apagada, se le ve aunque algo tape")
registrar(3140, "El timbre de las voces", True,
          "(27-dic, la persona: «mejora la calidad de audio de las voces») a la voz ya limpia de cada persona se le da lo que le falta o le sobra "
          "frente al habla natural (retumbona, apagada, nasal, con eses que pinchan) y las sílabas que se pierden se acercan a las demás, sin tocar "
          "los aplausos ni el volumen con que sale. Apagada, como la deja la IA")
registrar(3141, "Sin el clic de la cámara de fotos en las voces", True,
          "(27-dic, MEDIDO en 17 voces de una boda: en 10 había golpes secos más fuertes que quien hablaba, y una se quedaba 10 dB más baja por uno) "
          "se baja el golpe, no lo que se dice, y la voz que él frenaba llega a su volumen. Va con la 3140. Apagada, se oyen")
registrar(3120, "Tomas firmes: sin temblor, sin gelatina y la persona quieta", True,
          "(26-dic, la persona: «sin que tambaleen, pura gelatina», «si metelo pero pulelo mas»; 27-dic: «horizontales, verticales como "
          "drone», «Optical Flow») cada toma que tiembla entra ya corregida (armado/tomas_firmes.py): el recorrido de la cámara, línea a "
          "línea, y el fondo quieto o la persona en su sitio, sin acercar más de 1,12. La que no queda mejor, como se grabó. Reemplaza al "
          "estabilizador que la 2503 dejó apagado. Apagada, todas van como se grabaron")
registrar(3121, "Tomas firmes: el borde se rellena con los cuadros vecinos", True,
          "(27-dic, la persona: «utiliza Optical Flow también para lograr resultados perfectos») en una toma muy movida, lo que falta en el "
          "borde sale de un instante antes o después, casado con flujo óptico, en vez de acercar más. Apagada, solo el recorte de 1,12")
registrar(3122, "Las tomas largas, también firmes", True,
          "(27-dic) la entrada, los votos y el vals de los videos de 15 y 30 minutos (más de 24 s cada una) también quedan firmes, de una sola pieza. "
          "Apagada, van como se grabaron. En un equipo liviano no se hace: pide memoria")
registrar(3180, "Las pausas de un discurso, con su ambiente", True,
          "(27-dic, MEDIDO: silencios de 5 a 9 segundos casi mudos en los votos) si quien habla en vivo calla más de dos segundos y medio, vuelve poco "
          "a poco el sonido del lugar, por debajo de su voz. Apagada, la pausa queda casi muda")
registrar(3306, "Las tomas, con las dos IA gigantes juntas", True,
          "(31-dic, la persona: «usa los modelos más grandes… solo entran si aciertan igual o más») SigLIP 2 gigante y CLIP bigG miran juntas cada "
          "cuadro nuevo: momentos clave, momento del día, dónde salen los novios, lo que se ve, la calidad, la belleza y los capítulos. MEDIDO en una "
          "boda que no se usó para elegirlas: de lo que marca es cierto 87 de 100 (antes 83), encuentra 67 (antes 64) y el momento del día 91 (antes "
          "71). Pide una tarjeta de 16 GB; con menos, o apagada, SigLIP 2 grande como antes. Lo ya analizado no se vuelve a mirar")

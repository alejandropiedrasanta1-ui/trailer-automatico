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


def activa(n):
    """True si la mejora n va encendida: la variable manda, luego lo guardado en el equipo, luego la fábrica."""
    n = int(n)
    v = os.environ.get("TRAILER_MEJORA_%d" % n)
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
registrar(327, "En seco: dice por qué no hay cortes al ritmo", True,
          "sin DaVinci (storyboard) no se mide la canción: el resumen lo dice en vez de «0 cortes al ritmo».")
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
registrar(1088, "La ayuda cruza al cambiar", True,
          "en Ajustes la ayuda sigue al interruptor al instante y cruza; medidores igual; las fichas no se rehacen en "
          "cada clic (la perilla ya se desliza).")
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
registrar(2202, "Ayuda de Ajustes sin cortar", True,
          "la ayuda de cada ficha de Ajustes va en 2 líneas en vez de cortarse con «…».")
registrar(2203, "Iconos de Ajustes sin repetir", True,
          "4K, API, English, caché de render, rescatar movidas y celular con iconos propios dibujados como los demás; "
          "el de 4K ya no parece una casilla vacía.")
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
registrar(1105, "Gesto del icono al encender", True,
          "en Ajustes, al encender una ficha su icono crece y vuelve; algunos además giran un poco.")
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
registrar(1157, "No salió con su «×»", True,
          "la tarjeta del video que no salió lleva una «×» roja junto a «No salió» (no solo el color), como el listo lleva su check.")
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
registrar(2342, "Interfaz: ficha legible, Ajustes alineado", True,
          "En el análisis, un velo suave detrás de la ficha (el muro tenue chocaba con sus letras); en Ajustes, los "
          "títulos de cada fila a la misma altura aunque la ayuda ocupe dos líneas; la tarjeta del capítulo con aire.")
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
registrar(2503, "Ninguna toma se estabiliza", True,
          "(21-dic, la persona: «en ninguna plantilla estabilices las tomas, ya que haces cosas raras como zoom extremo o "
          "efecto gelatina») ni las plantillas ni los videos del programa ponen el estabilizador propio: cada toma va "
          "como se grabó (siguen prefiriéndose las tomas firmes). Apagada, se estabilizan los planos que tiemblan")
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
registrar(2373, "Coreografías y palabras siempre completas", True,
          "en los videos largos, una coreografía (vals, baile sorpresa, primer baile) va entera con su música, también "
          "si se grabó en varias partes seguidas; completa o nada. Y sus tomas (también las de otra cámara de ese "
          "instante), los votos, las prédicas, bendiciones y discursos nunca salen troceados bajo la música")

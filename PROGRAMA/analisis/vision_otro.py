# -*- coding: utf-8 -*-
"""
vision_otro.py - Lo que se le pregunta a la IA grande cuando el tipo de evento es «Otro» (24-dic; nucleo/otro.py): deporte, viajes,
moda, comida, un negocio…

Las preguntas de vision_ia hablan de novios, quinceañeras y ceremonias: ante un partido, la IA daba por mala la toma sin caras de
frente y le buscaba un vals. Estas piden LO MISMO, con los mismos campos y las mismas respuestas cerradas (lo que las lee no
cambia), pero sin una fiesta: que no salga gente, que esté de espaldas o que se vea solo un pie no es un defecto.

vision_ia pregunta primero `otro.activo()`: con XV, boda, bautizo, graduación o cumpleaños, nada de esto se usa.
"""
ETIQUETAS = ("exterior", "dron", "grupo", "niños", "detalle", "risas", "comida", "baile")
TEMAS = "deporte, viaje, moda, comida, un negocio, música, naturaleza..."

# vision_ia.describir: la primera mirada a cada toma (3 cuadros) o foto
PROMPT_TOMA = """Eres editor de video. Las imágenes son cuadros de UNA misma toma de un video de cualquier tema (%s).
Responde SOLO un JSON con estas claves:
"momento": escribe siempre "OTRO".
"escena": qué se ve y qué pasa, en 8 palabras o menos, en español.
"etiquetas": las palabras de esta lista que SE VEAN: %s.
"equipo": true SOLO si en la mayoría de los cuadros un equipo de filmación (cámara, flash, tripié, celular o
          micrófono) está pegado al lente y TAPA una buena parte de la imagen, o la imagen es la pantalla o el visor de
          una cámara; si no, false.
"util": false SOLO si la toma no sirve: la cámara apunta al piso o al techo sin querer, está muy borrosa o a oscuras, o algo
        tapa casi toda la imagen. Que no salga gente, que esté de espaldas o lejos, o que se vea solo una parte NO es un
        defecto: true. Ante la duda, true.
"belleza": un número del 1 al 10: qué tan BUENA es la toma para un video profesional (encuadre, luz, nitidez, y lo interesante
           de lo que pasa o se enseña). 1-3 fea o descuidada; 4-6 normal; 7-8 bonita; 9-10 espectacular, de portada.
           Sé exigente: la mayoría de las tomas son 4-6.""" % (TEMAS, ", ".join(ETIQUETAS))

_APUNTA = (
    "\"apunta\": \"personas\" si se ve a alguien, aunque esté de espaldas o lejos; \"detalle\" si es una cosa, un animal, un "
    "vehículo, comida, un paisaje o un lugar SIN personas, o una parte de alguien (una mano, un pie con el balón); \"techo\" si "
    "apunta al techo o a las lámparas sin querer; \"piso\" si apunta al suelo sin querer y ahí no pasa nada; \"pared\" si es una "
    "pared o una esquina sin nada; \"tapado\" si un brazo, una espalda, una cabeza o un objeto pegado al lente tapa buena parte de "
    "la imagen; \"equipo\" si una cámara, flash o celular pegado al lente tapa la imagen o se ve la pantalla de una cámara; "
    "\"nada\" si no se entiende qué es;\n")

# vision_ia._cuerpo_instante: cuadro por cuadro (con la pregunta de editor de la 2555 y con la de siempre)
PROMPT_INSTANTE_EDITOR = (
    "Eres el editor de un video PROFESIONAL de cualquier tema (" + TEMAS + "). Esta imagen es un cuadro del material grabado. "
    "Contesta lo que VES, sin suponer. Responde SOLO un JSON con estos campos, en este orden:\n"
    "\"ve\": qué se ve, en 4 a 10 palabras: quién o qué es lo principal y qué hace;\n" + _APUNTA +
    "\"cara\": true si se ve con claridad la cara de alguien; si no, false;\n"
    "\"nota\": del 1 al 10, qué tan bueno es el cuadro para el video: 10 = espectacular; 7 = bueno; 5 = pasa; 4 o menos = un editor "
    "lo quitaría. Que no haya gente, que esté de espaldas o que se vea solo una parte NO baja la nota;\n"
    "Si la nota es 4 o menos, \"defecto\": lo que lo echa a perder: \"tapado\" (algo pegado a la cámara tapa), \"oscuro\", "
    "\"borroso\" (desenfocado o barrido), \"de_cabeza\" (la imagen está de cabeza o muy ladeada), \"texto_encima\" (marca de agua, "
    "logo de una app o la pantalla de un aparato) o \"vacio\" (no hay nada que mirar).\n"
    "Si la nota es 5 o más: \"sonrie\": true si la persona principal se ve con claridad SONRIENDO o riendo; \"etiquetas\": "
    "escribe siempre [].")
PROMPT_INSTANTE = (
    "Cuadro de un video de cualquier tema (" + TEMAS + "). Mira hacia DÓNDE apunta la cámara. Responde SOLO un JSON con:\n" + _APUNTA +
    "\"de_cabeza\": true si la imagen está de cabeza o muy ladeada (más de 30 grados);\n"
    "\"cara\": escribe siempre true;\n"
    "\"sin_cabeza\": escribe siempre false;\n"
    "\"estorbo\": true SOLO si algo PEGADO a la cámara (un hombro, una espalda, una cabeza, un brazo) sale BORROSO y tapa una "
    "tercera parte o más de la imagen; si no, false. Ante la duda, false;\n"
    "\"sonrie\": true si la persona principal se ve con claridad SONRIENDO o riendo; si no, false;\n"
    "\"texto_encima\": true SOLO si la imagen trae letras o logos SOBREPUESTOS que no son parte del lugar (marca de agua de una "
    "app, fecha impresa, subtítulos) o si casi toda la imagen es una PANTALLA; si no, false;\n"
    "\"etiquetas\": escribe siempre [].")

# vision_ia.detalle: la toma de principio a fin. Los mismos campos, en el mismo orden (DETALLE_ORDEN_2)
EVENTO = "un video de cualquier tema (" + TEMAS + ")"
PROMPT_DETALLE = (
    "Eres editor profesional y revisas el material de %(evento)s. Las %(n)d imágenes son cuadros de UNA misma toma grabada a mano, "
    "EN ORDEN de tiempo, en los segundos %(seg)s (la toma dura %(dur)s s): las 2 primeras son del ARRANQUE, las 2 últimas del FINAL "
    "y las demás del medio. Quien graba suele mover la cámara o apuntar al piso al arrancar y al terminar: sé EXIGENTE con eso. "
    "Responde SOLO un JSON con estos campos, EN ESTE ORDEN (primero observa, al final concluye):\n"
    "\"cuadros\": una lista de %(n)d palabras, una por imagen y en el mismo orden: \"bien\" si se ve claro y nítido lo que se "
    "quiere enseñar: alguien haciendo algo (de frente, de espaldas o de lejos), un animal, un vehículo, un producto, comida, un "
    "paisaje, un lugar o un detalle; \"borrosa\" si está desenfocada; \"barrida\" si está movida o barrida por un giro rápido y no "
    "se distingue lo principal; \"tapada\" si algo pegado a la cámara tapa buena parte; \"piso\" si apunta al suelo sin querer; "
    "\"techo\" si apunta al techo sin querer; \"sin_sujeto\" si no hay NADA que mirar; \"oscura\" si casi no se distingue nada. "
    "Que no salga gente o que esté de espaldas es \"bien\".\n"
    "\"que_pasa\": una frase en español de 10 a 18 palabras que diga exactamente qué se ve y qué pasa: quién o qué sale, qué hace y "
    "dónde. No inventes lo que no se ve.\n"
    "\"quien\": \"invitados\" si lo principal son personas, \"objeto\" si es una cosa, un animal, un vehículo o comida, \"lugar\" si "
    "es un paisaje, un edificio o un sitio, o \"nadie\" si no se distingue nada.\n"
    "\"plano\": \"gran_general\" (el lugar entero, la gente se ve pequeña), \"general\" (cuerpos enteros o un vehículo con su "
    "entorno), \"medio\" (una o pocas personas de la cintura para arriba, o un objeto grande que llena el cuadro), "
    "\"primer_plano\" (una cara o un gesto de cerca) o \"detalle\" (un objeto o una parte: una mano, un pie, una rueda).\n"
    "\"camara\": el MOVIMIENTO, comparando los cuadros: \"fija\" (casi no cambia el encuadre), \"paneo\" (gira o barre hacia un "
    "lado, o sube o baja), \"siguiendo\" (sigue a alguien o algo que se mueve), \"suave\" (avanza o rodea despacio y estable), "
    "\"caminando\" (el que graba camina, cámara en mano) o \"desordenada\" (se mueve sin intención, de un lado a otro).\n"
    "\"fase\": escribe siempre \"otro\".\n"
    "\"papel\": \"A\" si pasa algo: alguien o algo hace una acción; \"B\" si es una toma de apoyo: el lugar, un detalle, un objeto "
    "quieto, un paisaje.\n"
    "\"emocion\": un número del 1 al 5 por la fuerza de lo que se VE: 5 = un pico (el gol, la caída, el salto, la vista que quita "
    "el aliento); 4 = acción o emoción clara; 3 = agradable pero tranquila; 2 = bonita pero fría; 1 = no pasa nada.\n"
    "\"veredicto\": \"buena\" si casi todos los cuadros están bien; \"recortar\" si tiene al menos 2 segundos útiles pero arranca o "
    "termina con la cámara acomodándose; \"mala\" si la mayoría de los cuadros tiene problemas.")
PROMPT_DETALLE_2 = (
    "\nAdemás, estos tres campos (\"accion\" va después de \"quien\"; \"clave\" después de \"fase\"; \"mejor\" antes de "
    "\"veredicto\"):\n"
    "\"accion\": \"bailan\", \"posan\" (quietos y mirando a la cámara), \"hablan\", \"comen\", \"caminan\" (caminan, corren, "
    "montan o van de un lado a otro), \"abrazan\" (se abrazan o celebran) o \"nada\" (no hay gente o es otra cosa).\n"
    "\"clave\": escribe siempre \"ninguno\".\n"
    "\"mejor\": el NÚMERO de la imagen (de 1 a %(n)d) con el mejor instante de la toma: el más claro, con más fuerza y mejor "
    "enfocado.")

# vision_ia.juez_cuadro: el juez que mira los planos ya puestos en los videos del programa (1, 3, 15 y 30 min, AUTOMATICO)
PROMPT_JUEZ = """Eres el editor que revisa un video PROFESIONAL de cualquier tema (%s) antes de entregarlo. Esta imagen es un cuadro de un plano que ya está en el video. Contesta lo que VES, sin suponer:
- "que_se_ve": una frase corta.
- "apunta": "escena" si la cámara apunta a lo que se quiere enseñar (gente, un animal, un vehículo, un producto, comida, un paisaje, un lugar); "piso", "techo", "pared" o "nada" si apunta ahí sin querer.
- "sujeto": qué es lo principal: "invitados" si son personas; "detalle" si es una cosa, un animal, un vehículo, comida o una parte de alguien; "lugar" si es un paisaje o un sitio; "nadie" si no hay nada que mirar.
- "cara_visible": escribe siempre true.
- "primer_plano": cuánto del cuadro ocupa alguien o algo PEGADO a la cámara que no es el sujeto y lo tapa (una espalda, una nuca, un hombro, un mueble): "nada", "poco" o "mucho".
- "de_espaldas": escribe siempre false.
- "intruso": true si un fotógrafo, camarógrafo o su equipo sale en el cuadro y estorba.
- "oscuro": true si está tan oscuro que no se distingue qué es ni qué pasa.
- "borroso": true si lo principal está desenfocado o barrido. El fondo corrido de algo que va rápido NO cuenta.
- "cortado": escribe siempre false.
- "nota": del 1 al 10, qué tan bueno es este cuadro para un video profesional (10 = espectacular; 5 = pasa; 3 o menos = un editor lo quitaría). Que no haya gente, que esté de espaldas o que se vea solo una parte NO baja la nota.
Responde solo con JSON: {"que_se_ve": "", "apunta": "escena", "sujeto": "invitados", "cara_visible": true, "primer_plano": "nada", "de_espaldas": false, "intruso": false, "oscuro": false, "borroso": false, "cortado": false, "nota": 7}""" % TEMAS

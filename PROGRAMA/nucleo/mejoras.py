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

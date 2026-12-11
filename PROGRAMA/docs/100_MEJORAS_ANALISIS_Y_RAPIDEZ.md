# 100 mejoras propuestas: modelos, análisis y rapidez (8-dic-2026)

Son PROPUESTAS: ninguna está hecha ni medida todavía. La ganancia de cada una (alta / media / baja) es mi estimación;
lo que sí está medido lo digo con su número. Las marcadas **(decides tú)** chocan con una regla o decisión tuya y no
las tocaría sin tu sí.

Lo medido de donde parten (boda del 27-nov, 179 videos, RTX de 16 GB, i7-14700F):

- Análisis con Gemma 4 12B: 93 min para 177 tomas, unos 31 s por toma. Es lo más lento de todo.
- Armar seis líneas en DaVinci: 5 min. Armar las dos largas: 6 min.
- Render: el de 15 min, 25-27 min (casi 2 s por segundo de video); sin reducción de ruido la medida anterior era 0,2 s
  por segundo. Los 5 cortos, 12 min junto al largo y ~4,5 solos.
- DaVinci dejó de responder y el programa lo cerró 2 veces en una corrida y 3 en otra.
- La revisión con IA del video final no cabe en la tarjeta: DaVinci ocupa 10,3 GB.

Respetan lo ya decidido: nada más grande que la 12B, ninguna IA chica de reemplazo, sin color, los 20 s del vigía no
se tocan, lo analizado no se vuelve a analizar, CineCaptions no se toca.

## Las 10 que haría primero

1, 2, 5, 9, 19, 57, 69, 83, 84 y 95: son las que atacan los 93 min del análisis y los 2 s por segundo del render, que
es donde está el tiempo.

---

## A. Modelo grande (Gemma 12B): que tarde menos

1. **Menos cuadros en tomas cortas.** Una toma de 4 s no necesita los mismos cuadros que una de 60. Tope de cuadros por
   duración. Ganancia alta. Riesgo: perder un mal final de toma; se mide comparando cortes antes y después.
2. **Saltar lo que las medidas ya dan por malo.** Si la toma está desenfocada o al piso de principio a fin por nitidez
   y temblor, no gastar a la 12B en confirmarlo. Ganancia media-alta (31 tomas de 179 quedaron fuera). **(decides tú:
   hoy la 12B mira todo)**
3. **Cuadros más chicos para la primera vista.** Probar 448 px en vez del tamaño actual solo en la pregunta de «qué es»;
   el detalle sigue grande. Ganancia media. Riesgo: confundir escenas parecidas.
4. **Respuesta más corta.** Limitar las palabras de la descripción (hoy «Novios posan con una invitada en exterior»)
   a lo que el armado usa. Cada palabra menos es tiempo. Ganancia media.
5. **Varias tomas a la vez en la tarjeta (lotes).** Si sobran ~3 GB con la 12B cargada, preguntar 2 tomas por lote.
   Ganancia alta si cabe; hay que medir memoria. Riesgo: tarjeta llena.
6. **Formato GGUF QAT Q4_0 con llama.cpp** en vez de 4 bits con bitsandbytes. Suele ser más rápido y ocupar menos.
   Ganancia posiblemente alta, sin medir. **(decides tú: es cambiar el motor de la IA)**
7. **Guardar la pregunta fija ya leída.** El texto de instrucciones es igual en cada toma: leerlo una vez y reutilizarlo
   (prefix cache). Ganancia media.
8. **Detalle solo donde hay duda.** El «cuadro a cuadro de principio a fin» solo en tomas largas o que tiemblan; en las
   firmes y cortas, con la primera vista basta. Ganancia alta. **(decides tú: pediste mirar cada toma exacta)**
9. **Cuadros escogidos, no cada N segundos.** Mirar los cuadros donde algo cambia (corte, giro, golpe de luz) que ya
   detecta TransNetV2 y el temblor. Mismos cuadros útiles, menos repetidos. Ganancia alta.
10. **Decodificar los cuadros con la tarjeta una sola vez** para Gemma, CLIP y caras, en vez de que cada IA abra el
    video. Ganancia media.
11. **Cola por prioridad.** Primero las tomas que el plan necesita seguro (ceremonia, vals, pastel); las de relleno al
    final. No acorta el total, pero «Empezar» puede armar antes. Ganancia media en lo que se siente.
12. **No apagar el modelo entre tandas.** Hoy se suelta a los 90 s sin preguntas; si el análisis sigue, mantenerlo.
    Evita recargas de 15-38 s (medido). Ganancia baja-media.
13. **Arrancar la 12B mientras se miden los videos,** solo si de verdad hay tomas por mirar (ya se hace a medias).
    Ganancia baja.
14. **Calentar el grafo CUDA con una toma corta** antes de la primera real, para que la primera no pague la grabación.
    Ganancia baja.
15. **Atención más rápida (flash attention / SDPA)** si la versión de torch lo permite. Ganancia media, sin medir.
16. **Compilar el modelo (torch.compile) una vez por equipo** y guardar el resultado. Ganancia media, riesgo de
    arranque lento la primera vez.
17. **Bajar la creatividad a cero y cortar en el cierre del JSON.** Deja de escribir en cuanto cierra la llave.
    Ganancia baja-media.
18. **Pasar a la tarjeta solo las capas que caben y medir** en equipos de 12 GB, en vez de quedar pendiente todo.
    Ganancia alta para esos equipos. Riesgo: ya se midió 5× más lento con poca RAM.

## B. Modelo grande: que entienda mejor

19. **Que diga «baile de verdad» o no.** Hoy cuenta de más («3:56 de 5:00 se ven bailando»): la mesa y las fotos posadas
    entran a la fiesta. Pregunta cerrada: bailan / posan / comen / hablan / caminan. Ganancia alta en calidad.
20. **Que diga si posan para la foto,** en un campo aparte, en vez de deducirlo del texto (hoy falló por singular y
    plural). Ganancia alta.
21. **Que nombre quién sale** (novia, novio, los dos, invitados, nadie) en un campo. Sirve para no llenar el video de
    invitados. Ganancia media.
22. **Que puntúe la emoción de 1 a 5 por tramo** y no por toma. Ya existe «4-5 de 5» en las automáticas; llevarlo a
    todas. Ganancia media.
23. **Que marque el mejor segundo de la toma** (el beso, la risa, el brindis). El corte cae ahí. Ganancia alta.
24. **Que diga el tipo de plano** (general, medio, primer plano, detalle). Permite alternar y no poner cinco planos
    medios seguidos. Ganancia media.
25. **Que diga si la cámara se mueve bien o mal** (paneo limpio vs sacudida). Hoy se deduce del temblor. Ganancia media.
26. **Ejemplos en la pregunta** de tu propio material ya corregido (2-3 por tipo de evento). Suele subir el acierto sin
    costo de velocidad apreciable. Ganancia media.
27. **Una segunda pregunta solo cuando duda.** Si la primera respuesta es vaga («Una mujer»), repreguntar con el cuadro
    siguiente. Ganancia media; cuesta tiempo solo en esas.
28. **Contexto de las tomas vecinas.** Decirle qué eran la anterior y la siguiente («ceremonia»): acierta mejor el
    momento. Ganancia media.
29. **Vocabulario fijo de momentos por tipo de evento** (boda: entrada, votos, anillos, beso, firma, salida, primer
    baile, brindis, pastel, ramo, bengalas). Respuesta por lista, no texto libre. Ganancia alta.
30. **Que avise de gente que tapa la cámara, espaldas y nucas.** Hoy entra «una persona en primer plano tapa la cámara».
    Ganancia media.
31. **Que diga si hay alguien hablando a cámara o al micrófono.** Cruza con el oído para la voz original. Ganancia media.
32. **Comprobar la respuesta contra las medidas.** Si dice «baile» y no hay música ni movimiento, marcar como dudosa.
    Ganancia media.
33. **Banco de aciertos y fallos.** 50 tomas tuyas con la respuesta correcta; cada cambio de pregunta se prueba contra
    ellas antes de entrar. Es lo que evita empeorar sin darse cuenta. Ganancia alta a largo plazo.
34. **Tus correcciones enseñan.** Cuando sacas una toma en «Qué entra al video», guardar por qué y usarlo como ejemplo
    en la pregunta. Ganancia media.

## C. IA de las tomas (CLIP, SigLIP, caras, emoción)

35. **CLIP y SigLIP en un solo paso de cuadros.** Hoy cada uno recibe sus cuadros; compartirlos. Ganancia media.
36. **Media precisión (fp16) en la tarjeta para CLIP y SigLIP.** Ganancia media, sin medir; int8 ya se descartó.
37. **Lotes más grandes para CLIP** cuando Gemma no está cargada. Ganancia baja-media.
38. **Agrupar tomas casi iguales por huella** y elegir la mejor del grupo, en vez de dejar que entren tres del mismo
    trono. Ganancia alta en variedad.
39. **Escenas por huella.** Dar a cada toma un número de escena (misma mesa, mismo espejo). El armado limita cuántas
    veces vuelve una escena. Ganancia alta; resuelve lo que hoy arreglé solo por orden del día.
40. **Belleza por tramo, no por toma.** La nota LAION cada 2 s ya existe: usarla para elegir el trozo. Ganancia media.
41. **Caras: seguir a la novia dentro de la toma** (dónde está en cada segundo). Sirve para el recorte vertical y para
    no cortar cuando sale de cuadro. Ganancia alta para lo vertical.
42. **Encuadre de vertical en horizontal por caras.** El plano recortado a torsos de Horizontal 2 sale de aquí.
    Ganancia alta, es un defecto visto.
43. **Ojos cerrados y parpadeos en video,** no solo en fotos. Evita cortar en un parpadeo. Ganancia media.
44. **Emoción con más de un cuadro** (media de 3) para que una mueca no cuente como risa. Ganancia baja-media.
45. **Reconocer al novio además de la novia** como segunda cara principal en bodas. Ganancia media.
46. **Nitidez de la cara, no del cuadro.** En tomas de noche el fondo con luces engaña. Ganancia media.

## D. Oído y voz

47. **Whisper solo donde el oído oye habla.** Ya se saltan las mudas; saltar también las de pura música. Ganancia
    media (136 de 175 eran mudas en esta boda).
48. **Whisper en lote** (varias tomas por carga del modelo). Ganancia media.
49. **Modelo de voz más rápido del mismo tamaño** (faster-whisper / CTranslate2) si da el mismo texto. Ganancia alta
    en ese paso, sin medir. Riesgo: otra dependencia.
50. **Detectar quién habla** (oficiante, novia, novio, invitado) por timbre. Sirve para «quien habla, en su cara».
    Ganancia media.
51. **Puntuar la frase** (votos, «sí, acepto», brindis) y marcar las que valen para voz original. Ganancia alta en los
    largos.
52. **Juntar cámara muda con celular con sonido** por la hora y por la imagen, para poner la voz del celular bajo la
    cámara buena. Ya lo pediste el 7-dic; hacerlo automático. Ganancia alta.
53. **Aplausos, risas y gritos como marcas** para elegir el segundo fuerte. Ganancia media.
54. **Ruido de fondo medido** (viento, planta eléctrica) para no usar esa voz. Ganancia media.
55. **El oído en la tarjeta solo si sobra memoria;** si no, en el procesador sin esperar. Ganancia baja.
56. **Golpes de la música con una sola pasada por canción** y guardados por archivo (ya se guarda; revisar que no se
    recalculen al cambiar de plantilla). Ganancia baja.

## E. Flujo del análisis

57. **Análisis que se puede cortar y seguir** toma por toma con avance real («faltan 40 tomas, ~20 min»). Ganancia
    alta en lo que se siente; hoy ya guarda, falta decirlo.
58. **Analizar mientras copias de la tarjeta.** Empezar con lo que ya llegó. Ganancia media.
59. **Primero lo barato, y con eso decidir qué mira la 12B.** Orden: medidas → caras/CLIP → 12B. Ganancia alta junto
    con la 2.
60. **Un solo lector de video por toma** que reparte cuadros a todas las IA. Ganancia media; es la 10 llevada al final.
61. **Proxies primero, análisis sobre el proxy.** Los 4K HEVC cuestan decodificar; el proxy ya se hace después. Ganancia
    media-alta. Riesgo: nitidez medida en proxy no vale; esa se mide del original.
62. **Tope de tiempo por toma** para que una toma rara de 4 min no pare la fila. Ganancia baja, evita atascos.
63. **Videos de menos de 0,5 s fuera de todo.** Ya quité el que se colaba; aplicarlo desde el listado. Ganancia baja.
64. **Informe del análisis legible** (qué entró, qué quedó fuera y por qué, por momento). Quedó prometido antes.
65. **Aviso si la tarjeta está ocupada antes de empezar** (DaVinci, grabación, dwm) con cuánto y quién. Ya existe a
    medias; ponerlo antes de los 93 min, no después. Ganancia media.
66. **Calcular el tiempo del análisis con tus corridas reales** por equipo. Ganancia baja, da confianza.
67. **Análisis de noche programado** («analiza al terminar de copiar y avísame al celular»). Ganancia en comodidad.
68. **Segunda tarjeta o gráfica integrada para lo chico** (caras, CLIP por DirectML) mientras la RTX hace la 12B.
    Ganancia media si el equipo la tiene.

## F. Armado en DaVinci

69. **Red para la llamada que no vuelve.** Hoy una llamada colgada congela el armado sin aviso (está en pendientes).
    Hacer las llamadas largas en un proceso aparte con plazo. Ganancia alta en fiabilidad.
70. **Encontrar por qué se cae al guardar el proyecto por video** de las líneas largas (3 caídas hoy). Necesita tu
    permiso para reproducirlo. Ganancia alta.
71. **Menos SetSetting.** Son 14-16 s de 80 (medido); mandar solo los que cambian (ya se hace en parte) y en bloque.
    Ganancia baja-media.
72. **Estabilizar menos planos.** Hoy 80-95 por video largo; solo los que tiemblan por encima de un umbral más alto.
    Ganancia media en armado y render. Riesgo: algún plano movido.
73. **Speed Warp solo en los planos que se ven a cámara lenta de verdad** y «Faster»; el resto, mezcla de cuadros.
    Ganancia media en render.
74. **El plan adelantado visto desde la ventana real.** Está hecho y sin comprobar. Ganancia media.
75. **Importar al media pool solo lo que entra al video,** no las 179 tomas. Media pool tardó 1,9-4,2 min. Ganancia
    media-alta. Riesgo: «Editar en DaVinci» con menos material a mano. **(decides tú)**
76. **Guardar el proyecto menos veces** durante el armado. Ganancia baja.
77. **Reintento de la revisión visto en real.** El arreglo de hoy no llegó a hacer falta. Solo comprobar.
78. **Pausas justas tras cada cambio de línea** medidas, en vez de fijas. Ganancia baja.
79. **Abrir DaVinci escondido antes,** al soltar el material aunque falte análisis. Ganancia baja-media.
80. **Una sola pasada de títulos Fusion por línea.** Ganancia baja.
81. **Aviso claro cuando el vigía cierra DaVinci** y cuánto se perdió, en la ventana y no solo en el registro.
82. **Probar si DaVinci con ventana minimizada es más estable que sin ventana** en los pasos que hoy fallan (audio,
    proyecto por video). **(decides tú: «sin ventana siempre» fue decisión tuya)**

## G. Render y entrega

83. **Medir cuánto pesa cada efecto en el render** (ruido, estabilizador, Speed Warp, títulos) con la tarjeta libre.
    Sin esto todo lo demás es adivinar. Lo primero que haría.
84. **Reducción de ruido solo en los planos con ruido de verdad.** Con ruido en todo, 297 s; sin él, 36 s (medido en 3
    min). En una boda de noche casi todo marca ruido: subir el umbral o usar el modo rápido. Ganancia alta.
85. **Renderizar los cortos primero y el largo al final,** o el largo solo. Juntos, los cortos tardan casi 3× más.
    Ganancia media.
86. **Cerrar la IA antes del render siempre** (ya se hace) y comprobar que la memoria quedó libre de verdad antes de
    empezar. Ganancia media, evita renders a paso lento.
87. **Render en trozos con reanudar.** Si DaVinci cae al 80 % de un video de 30 min, no empezar de cero. Ganancia alta
    cuando falla.
88. **Proxies durante el render en el procesador** si la tarjeta está ocupada (109 proxies en 464 s). Ganancia media.
89. **Proxies solo de lo que entra al video.** Ganancia media.
90. **Revisión con IA del video final cerrando DaVinci un momento,** para que la 12B quepa. Hoy solo hay revisión
    ligera. Ganancia en calidad. Riesgo: 1 min más.
91. **Hoja de contacto automática por video** enviada al celular al terminar. Ya se hace para los largos; para todos.
92. **Comprobar duración, negro, congelado y volumen en una sola pasada de ffmpeg.** Ganancia baja.
93. **Copia liviana para WhatsApp** junto al original (lo hice hoy a mano para mandarte los verticales).
94. **Aviso de «render más lento que de costumbre» con la causa probable** (quién ocupaba la tarjeta), no solo el dato.

## H. Medir y no romper

95. **Banco de pruebas fijo:** 20 tomas de esta boda con tiempos y respuestas guardados; cada mejora de velocidad se
    mide contra él y se rechaza si empeora lo que dice. Sin esto no se puede saber si «más rápido» salió «peor».
96. **Tabla de tiempos por etapa en cada corrida** guardada por equipo, para ver si una versión se volvió lenta.
97. **Prueba en seco de todas las plantillas en cada compilación** (ya existe para las largas; sumar Horizontal 1-2 y
    las verticales).
98. **Contar repeticiones, saltos de hora y rachas de posados** en el plan y fallar la prueba si pasan un tope.
99. **Comparar la línea armada con el plan** (lo que leyó DaVinci vs lo pedido) en cada armado de prueba.
100. **Un interruptor por mejora de velocidad,** para poder volver atrás si en un evento real sale peor.

---

## ESTADO (8-dic, noche) — «Aplica todo»

Cada cambio de comportamiento lleva su interruptor (`PROGRAMA/nucleo/mejoras.py`: `TRAILER_MEJORA_<n>=0|1` o
`DATOS/mejoras.json`) y se midió con el banco fijo (`python PROGRAMA/herramientas/banco_ia.py`: 20 tomas de la boda
del 27-nov con su respuesta guardada). Lo ya analizado NO se vuelve a analizar: los campos nuevos solo salen en lo que
se analice desde hoy.

### Lo que se midió de la IA grande (Gemma 4 12B, tarjeta de 16 GB)

- Escribir cuesta **145-172 ms por palabra** y no depende de cuántas preguntas van juntas: es el formato de 4 bits
  (bitsandbytes), que descomprime el modelo en cada paso. Por eso lo que rinde es juntar más preguntas por pasada.
- Cada casilla (palabra o trozo de imagen) ocupa **0,45 MB por pregunta**. Una pregunta de un cuadro pesa ~1 050
  casillas; una toma «de principio a fin» de 12 cuadros, ~5 600.
- **La causa de la lentitud**: con 4 tomas largas a la vez la tarjeta llegaba a 15,9 de 16 GB y Windows pasaba la
  memoria a la lenta: un solo lote tardó 288 s en leer la pregunta.

| Pasada | Antes | Ahora | Respuestas |
|---|---|---|---|
| Cuadro por cuadro | 4,93 s por cuadro (lotes fijos de 4) | 3,15 s (lotes por memoria, hasta 12) | iguales (38 de 39 contra la referencia, en los dos) |
| De principio a fin | se atascaba (288 s un lote) | 17,6 s por toma, sin desbordar (pico 12,2 GB) | veredicto 19 de 20 |

### Hechas (encendidas)

1 (menos cuadros en tomas cortas: 2,4 % de los cuadros) · 4 (respuesta más corta) · **5 (lotes por la memoria libre
de cada momento + devolver la memoria tras cada lote)** · 11 (primero lo que el video va a querer) · 19, 20, 21, 23, 29,
31 (campos cerrados nuevos: `accion`, `clave`, `mejor_s`; los usan `es_posado`, `_es_loca`, `_es_discurso` y
`pulido_ia`) · 28 (contexto de las tomas vecinas) · 33 y 95 (banco de pruebas) · 63 (tomas de ≤ 0,5 s fuera) ·
65 (aviso de tarjeta ocupada ANTES de empezar) · 73 (en plantillas, cámara lenta con cuadros reales si la toma los
tiene: sin Speed Warp) · 81 (se ve en la página cuando el vigía cierra DaVinci) · 86 (se espera a que la IA suelte la
tarjeta y se anota con cuánta arranca el render) · 94 (el aviso de etapa lenta dice quién ocupaba la tarjeta) ·
96 (`tiempos_historial.json`: cada corrida con versión y equipo) · 98 (`nota_plan.py`: `saltos_atras`, `posados`,
`racha_posados` y `--tope medida=máximo`) · 100 (interruptores).

**Lo que la medida 98 encontró y quedó arreglado** (plan en seco de la boda del 27-nov): el tráiler de 1 min llevaba 6
posados (4 seguidos en el trono) y 9 discursos en la mesa de 20 planos de fiesta. Los metía el paso «final de la fiesta»
(`_tramo_de`), después del tope. Ahora: 1 posado, 5 discursos, y entran el pastel, la pista y las bengalas.

**Error encontrado de paso**: `pulido_ia` leía `fin_s` (segundos que SOBRAN al final) como si fuera el segundo final;
49 de 177 tomas nunca daban «su mejor tramo».

### Medidas y descartadas (quedan con interruptor, apagadas)

- 3 (menos casillas por imagen, 140 en vez de 280): 10 % más rápido, pero el veredicto coincide en 16 de 20 en vez de 19.
- 9 (un cuadro por vista distinta): ahorra 2 % de los cuadros.
- 17 (respuesta de un cuadro en una línea en vez de JSON): 3 veces más rápida, pero pierde etiquetas de momentos
  («entrada», «votos») en 1 de cada 6 cuadros.
- Copiar la respuesta de cuadros casi iguales: ahorra 5-17 % y se equivoca en 6-15 % de lo copiado.
- 12 (no apagar el modelo entre tandas): una recarga de 15-38 s por análisis; no compensa tener la tarjeta ocupada.

### Apagadas porque cambian lo que pediste (se encienden con su interruptor)

2 y 8 (que la 12B no mire lo ya malo / solo lo dudoso: pediste que mire todo) · 75 (media pool solo con lo que entra:
cambia «Editar en DaVinci»; sin hacer).

### Ya estaban

15 (atención sdpa) · 17 (creatividad en cero) · 22, 24, 25, 30 (ya están en el detalle) · 35, 36, 40, 45, 47, 48,
49, 51, 53, 55, 56, 57, 66 · 72 y 84 (en el motor de los videos largos) · 79 · 89.

### No aplican en este equipo

14 y 16 (sin grafo CUDA ni triton en Windows) · 18 (no se puede probar aquí) · 32 (la
cámara principal de esta boda grabó muda: no hay con qué contradecir «bailan») · 42 (las plantillas verticales ya
solo usan tomas verticales).

### Necesitan tu decisión

- 6, 70, 82, 85 y 97: HECHAS el 8-9 dic (sección «6, 70, 82, 85 y 97» al final).
- 93 (copia liviana para WhatsApp): deja un archivo más en la carpeta del evento.

### Sin hacer (trabajo grande o sin forma de medirlo hoy)

7, 10, 13, 26, 27, 34, 37, 38, 39, 41, 43, 44, 46, 50, 52, 54, 58, 59, 60, 61, 62, 64, 67, 68, 69, 71, 74, 76, 77, 78,
80, 83, 87, 88, 90, 91, 92, 99.

## IA cargadas que no se usan (8-dic, 22:30) — «Corrige los errores de ias cargadas que no se usan»

Lo que se vio (procesos y registros del 8-dic):

| Qué | Dónde | Arreglo |
|---|---|---|
| Al ABRIR el programa (3 s después) se encendía el servidor de Gemma solo para pintar «Vista · Lista» en Ajustes; quedaba vivo mientras el programa estuviera abierto (2,4 GB de memoria; 1 h 40 después seguía) y otro armado lo usó y cargó 9,5 GB en la tarjeta | `vision_ia.estado` | Ajustes mira el DISCO (`vision_ia.gemma_instalada`), no enciende nada |
| El servidor de la IA soltaba el modelo a los 90 s pero el proceso no se cerraba nunca (solo al morir quien lo abrió) | `servidor_gemma._vigia` | con el modelo suelto y 10 min sin preguntas SE CIERRA (`CIERRE_S`, `TRAILER_GEMMA_CIERRE`); se abre solo a la próxima pregunta (`vision_ia._servidor_se_fue`). Probado: se cerró a los 20 s (con el plazo en 20) y volvió en 2 s |
| Rearmar un evento YA analizado encendía igual la IA grande (22:11, nada que mirar) | `analizar_material` (la vista) | solo se enciende si falta algo por ver (`hay_que_ver`) |
| La revisión final («0 cuadros de 3 videos») volvía a abrir la IA recién cerrada para el render | `revision_ia.revisar_varios` | se enciende solo si queda algún cuadro por preguntar |
| Ajustes decía «falta instalarla» si la tarjeta estaba ocupada en ese momento (DaVinci renderizando) | `vision_ia.estado` | «instalada» depende del equipo y del disco, no del momento |

El programa INSTALADO (1.9.100) sigue con el código viejo: esto le llega al compilar.

## 6, 70, 82, 85 y 97 (8-9 dic) — «Aplica el 6 y el 70 y 82 y 85 y 97»

Todo medido con la boda del 27-nov (179 videos y 9 fotos ya analizados; 15 min, 30 min, AUTOMATICO 1 vertical, Horizontal
1 y 2), desde el código. El instalado (1.9.100) no tiene nada de esto hasta compilar.

| Nº | Qué | Resultado medido | Queda |
|---|---|---|---|
| 6 | La IA grande (la misma Gemma 4 12B) en GGUF con llama.cpp | en las mismas condiciones (DaVinci abierto, 8-dic): toma entera 17,6 → 11,1 s, cuadro 3,15 → 2,79 s, carga 25 → 3-10 s. Con la tarjeta libre y los ajustes de la 104 (9-dic): 4,0 s por toma y 1,07 s por cuadro (la de antes no se midió así). Veredicto igual que la de antes en 15 de 20 tomas (las 3 «desenfocadas» que cambian, miradas a ojo, están enfocadas) | encendida |
| 70 | Decir dónde se traba DaVinci al hacer el proyecto de cada video | no volvió a trabarse: 19, 8, 6, 7 y 7 s por video tras 2 h 29 de render. Si vuelve, el registro dice el paso y la función | encendida; la causa de las 20:23 sigue sin saberse |
| 82 | DaVinci con ventana o sin ventana | sin ventana: 21 y 11 s por proyecto; con ventana 385 y 23 s, y fue el que quedó mudo | sin ventana siempre |
| 85 | Render: cortos primero, largos al final | los 3 cortos listos a los 14 min; cada video tarda LO MISMO que antes (15 min: 23 min en las dos formas). No acelera: entrega antes | encendida |
| 97 | Todas las plantillas en seco antes de compilar | 0 errores, 3,5 min; `construir.ps1` no compila con una plantilla rota | encendida |

Tropiezo mío: el primer armado real murió a los 2 min porque el vigía volcaba la pila con `faulthandler` cada 12 s
(violación de acceso con 8 hilos del estabilizador naciendo y muriendo). Cambiado por un muestreo en Python; el armado
siguiente corrió entero (2 h 45).

El render del video de 30 min tardó 113 min en vez de 35: a las 00:33 RawFlow abrió Retouch4me Arams y le quitó la
tarjeta a DaVinci (de 2,8 % por minuto a 0,5). No es del programa; el aviso «cierra lo que también usa la tarjeta» solo
sale al EMPEZAR el render.

## 101-104 (9-dic madrugada) — «sigue puliendo la inteligencia y la rapidez de análisis y mejoras las plantillas»

| Nº | Qué | Antes | Ahora |
|---|---|---|---|
| 101 | La revisión antes del render no vuelve a pedirle a DaVinci un video que ya enseñó bien | 174 s (5 líneas) | 32 s en el segundo armado, 6 s en el tercero |
| 102 | El plan de las plantillas (tomas, temblor, lentos) se hace a la vez que DaVinci abre y arma lo demás | Horizontal 2: 131 s | 12-18 s |
| 103 | La primera plantilla de cada formato ya no planea otra vez los 4 videos del programa | 15 s callados en AUTOMATICO 1 y otros 15 s en Horizontal 1 | AUTOMATICO 1 en 5 s; mismas tomas en las 18 plantillas (comprobado en seco) |
| 104 | IA en GGUF: la pregunta fija de cada cuadro antes de la imagen, y sin guardar preguntas que no se repiten | 1,29 s por cuadro · 97 s las 20 tomas enteras | 1,07 s por cuadro · 80-84 s, mismas respuestas |

Armado completo de los 5 videos hasta dejarlo listo para renderizar: 10,2 min → 5,5 min → 2,9 min (el último incluye
30 s de un reintento de DaVinci recién abierto).

Medido y DESCARTADO en la IA: `--swa-full` (5 veces más lento), la pregunta por delante en la toma entera (no acelera y
cambia respuestas) y la respuesta en una línea (0,84 s por cuadro, pero pierde etiquetas de momentos: sigue apagada, 17).

Arreglo de paso: `/api/armar` con `"render": false` renderizaba igual (el interruptor de la ventana ya no existe).

CORREGIDO el 9-dic por la mañana: lo de «una toma cambia de momento cada vez que se construye el plan» estaba mal
descrito. La toma (VIDEO HORIZONTAL 119) queda igual con 1, 2 o 3 vueltas; solo difería con cero. El fallo real era
otro y está arreglado abajo (photo booth).

## Prevención de errores (9-dic mañana)

| Qué | Antes | Ahora | Probado |
|---|---|---|---|
| DaVinci se cae o se traba | El registro solo decía «'NoneType' object is not callable» | Dos líneas «VIGIA:» con la línea del programa y lo último que anotó DaVinci, y reintenta como siempre | Con el registro de la caída de las 03:06 |
| El motor de la IA en GGUF no carga | Cada pregunta fallaba: tomas sin ver | Sigue sola la de 4 bits, con el motivo en el registro | Forzando el fallo: 2,5 s |
| Otro programa toma la tarjeta a mitad del render | Aviso solo al empezar (el de 30 min tardó 113 min en vez de 35) | Aviso con su nombre al minuto de entrar, y otro cuando la suelta | Secuencia simulada |
| Toma de la fiesta que la IA lee como «maquillaje» | Pasaba al capítulo de preparativos (photo booth de las 21:24) | Se queda en su momento si su cámara grabó ese momento antes y después | Boda 27-nov: sale en FIESTA en los de 15 y 30 min; las 18 plantillas eligen las mismas tomas |

La caída de DaVinci de las 03:06 (recién abierto, al cargar el proyecto nuevo) fue de DaVinci, sin pila ni aviso de Windows; el reintento hizo lo mismo y funcionó. Causa sin saber: queda en pendientes.

Pruebas en seco con todo esto: 0 errores (72 s). Nada visto aún en un armado real ni compilado.

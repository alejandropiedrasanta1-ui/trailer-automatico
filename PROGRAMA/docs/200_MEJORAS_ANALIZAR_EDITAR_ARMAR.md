# 200 mejoras: analizar, editar y armar videos (14-dic-2026)

Propuestas nuevas: no repiten las 100 de análisis y rapidez (`100_MEJORAS_ANALISIS_Y_RAPIDEZ.md`) ni lo que ya hace el
programa. Ninguna toca color, interfaz ni animaciones. Donde dice «VISTO», salió en la boda 14-nov (material de prueba).

## Las 10 que haría primero
- **144** La apertura gasta las mismas tomas que sus capítulos.
- **105** Un capítulo casi sin material (la fiesta de la 14-nov) se rellena con decoración.
- **127** El plan en seco dice «0 cortes al ritmo» en todas las versiones.
- **2** La hora UTC de los metadatos, corregida para todas las cámaras.
- **12** Horas imposibles: se revisan antes de mandar la toma a un capítulo.
- **90 y 91** Tomas favoritas y prohibidas de la persona.
- **81** Una sola nota por segundo de cada toma.
- **101** El arco emocional medido.
- **16** Las copias de la misma foto en dos carpetas.
- **191** La revisión final con CLIP cuando la IA grande no cabe.

## A. La hora y el orden del día (1-15)
1. **Hora de cada cámara por un momento compartido.** El beso o el corte del pastel grabados por dos cámaras dan su desfase exacto, sin depender solo del sonido. Por el sonido, 2 coincidencias casuales dejaron una cámara 2 h 17 min tarde.
2. **La hora UTC de los metadatos, corregida en todas las cámaras.** El `creation_time` de un MP4 suele estar en UTC. Hoy solo se corrige cuando el nombre trae la hora del celular (VISTO: `VID_…123951` salía a las 18:39). Hay que saber qué cámaras escriben UTC y cuáles la hora local.
3. **El desfase de cada cámara, dicho en cifras.** Por ejemplo: «la Canon va 11 h 39 min atrasada». Se anota en el registro y en la nota del plan, en vez de corregirse en silencio.
4. **La fecha del evento, por mayoría de cámaras confiables.** Un reloj sin poner (2018-12-03) no debe pesar.
5. **Interior o noche, por la luz y la hora juntas.** Una toma oscura a las 15:00 es interior, no la fiesta de noche.
6. **El cambio de lugar por GPS,** si el celular lo guarda. La iglesia y el salón se separan mejor por el sitio que por la luz.
7. **Sub-momentos dentro de cada capítulo.** Ceremonia: entrada, votos, anillos, beso y salida. Fiesta: vals, brindis, pastel, ramo y baile. El orden interno saldría del día real.
8. **El orden real dentro del capítulo, también en 1 y 3 min,** salvo cuando el ritmo pide otro. Así nunca sale la salida antes del beso.
9. **La densidad de grabación como señal propia.** Una ceremonia se graba casi sin parar (VISTO: de 12:31 a 15:02). Los minutos grabados por cámara marcan su tramo aunque la IA dude.
10. **Dos ceremonias,** civil y religiosa, o en dos sitios. No forzar MAQUILLAJE → IGLESIA → FIESTA cuando hay dos tramos densos separados.
11. **Una toma sin hora, al lado de sus parecidas.** Va junto a las tomas con hora que más se le parecen por CLIP y escena, no solo por el número de archivo.
12. **Horas imposibles, revisadas antes de repartir.** Una toma que cae horas después del resto pasa primero por una revisión (VISTO: el niño con los anillos y la firma, en la fiesta a las 18:39 y 19:28).
13. **La música que suena en la toma confirma el momento.** El vals marca la fiesta.
14. **La duración típica de cada momento como pista para cortar.** Misa: 50-90 min; civil: 20-30 min.
15. **El corte del día que corrige la persona se guarda como ejemplo.** Con eso la IA aprende cómo reparte el día cada fotógrafo.

## B. Fotos (16-30)
16. **Copias de la misma foto en dos carpetas.** VISTO: `FINAL` (8 MB) y `FINAL\export` (2,4 MB), con la misma resolución. Se queda la de mejor calidad y las demás cuentan como copia, no como ráfaga.
17. **La foto retocada antes que la original,** por la carpeta o por el campo «Software» del EXIF.
18. **Las fotos verticales en la intro, recortadas por la cara:** la cara en el tercio de arriba y nunca la cabeza cortada.
19. **Nota de composición:** horizonte torcido, sujeto pegado al borde o cabeza cortada bajan la prioridad.
20. **Movimiento no es foco.** Una foto de baile con estela puede ser bonita; un retrato movido, no.
21. **La mejor expresión de la festejada** (sonrisa, mirada a cámara) para la primera y la última foto de la intro.
22. **Fotos de grupo:** de la ráfaga, la foto donde nadie parpadea, contando todas las caras y no solo la principal.
23. **Variedad en las 8 fotos de la intro:** general, medio, detalle, pareja y familia, no 8 retratos iguales.
24. **Fotos de detalle** (anillos, zapatos, invitación) reconocidas como plano de apoyo en 15/30.
25. **El orden de la intro por la historia del día** (preparativos → ceremonia → fiesta), a elegir.
26. **Fotos con marca de agua o texto encima,** detectadas y fuera.
27. **Capturas de pantalla y fotos de WhatsApp** (pequeñas y sin EXIF) detectadas y con menos prioridad.
28. **La misma foto en dos tamaños** (para redes y original): se queda la grande.
29. **Lo oscuro a propósito y lo subexpuesto, por su histograma.** Hoy ya se respeta la luz de la cara.
30. **Las estrellas que la persona puso** (Rating XMP de Lightroom o Bridge) mandan sobre la nota de la IA.

## C. Calidad técnica del video (31-45)
31. **El arranque y el final malos, medidos.** La cámara que baja o la mano que tapa se detectan por movimiento y desenfoque, no solo por lo que describe la IA.
32. **El autofoco que busca:** la nitidez que sube y baja en 1 s deja ese tramo fuera.
33. **La exposición que salta de golpe** dentro de la toma.
34. **Gelatina (rolling shutter)** en paneos rápidos de celular.
35. **Una mancha fija en el lente** (dedo, gota) que sale en toda la toma.
36. **Horizonte torcido más de 2°:** se endereza con un Transform leve.
37. **Paneo demasiado rápido** (en px/s): se acorta o se pone en cámara lenta.
38. **Bloques de compresión** en tomas de celular de noche: bajan la prioridad.
39. **Zoom digital del celular:** menos prioridad en planos cerrados.
40. **Parpadeo de luces LED o pantallas,** detectado. Se evita o se usa el Deflicker de DaVinci Studio.
41. **Una cabeza de invitado que tapa la cámara de golpe,** por un cambio grande y cercano en el cuadro.
42. **Cuadros caídos o repetidos** en videos de celular de cuadros variables, antes del proxy y de la cámara lenta.
43. **Audio saturado (clipping)** medido por toma: esa voz no se usa.
44. **Cortar el tramo que tiembla en vez de estabilizar la toma entera.**
45. **Primer término desenfocado a propósito** (hojas, plantas) no cuenta como toma desenfocada (VISTO: la 072, a través de las plantas).

## D. IA del contenido (46-65)
46. **El lugar como campo cerrado** (altar, pasillo, mesa, pista, jardín, cocina): sirve para escenas y para el orden.
47. **La festejada por su ropa** (vestido de novia o de XV) cuando está de espaldas y no hay cara.
48. **Los rituales de cada tipo de evento:**
    - XV: cambio de zapatilla, última muñeca, vals con el papá.
    - Boda: lazo, arras, velo.
    - Bautizo: agua, vela.
    - Graduación: birrete, diploma.
49. **Los niños** (la niña de las flores, el pajecito) como momento tierno.
50. **La entrada de la novia,** por las miradas de los invitados que se giran.
51. **La reacción de los invitados** (lágrimas, aplausos) junto a cada momento clave, para cortar a ella.
52. **El mismo instante en dos cámaras, por la imagen** (no solo por el audio), para la multicámara.
53. **Los letreros del lugar** (nombres, «LOVE», «Encuentra tu mesa»), leídos y usados como detalle o como título natural.
54. **Comida, mesas y pastel como apoyo de la fiesta,** con un tope de peso.
55. **Los papás y los padrinos:** se reconocen por la cercanía en las tomas clave y por las fotos de familia.
56. **Hacia dónde se mueve el sujeto,** para encadenar planos con continuidad.
57. **Alguien que saluda a la cámara:** sirve para el final y se evita en la ceremonia.
58. **La emoción de lo que se dice** (Whisper con palabras clave: amor, gracias, papá).
59. **Coreografías y bailes sorpresa** como momento fuerte de la fiesta.
60. **La «hora loca»** (sombreros, pelucas, máscaras) reconocida (VISTO: el sombrero pirata de la 086).
61. **El ramo y la liga** como claves de boda.
62. **La seguridad de cada etiqueta de la IA, guardada y usada.** Un «tal vez» no pesa igual que un «sí».
63. **La 12B mira solo lo que CLIP y ella ven distinto** (otro momento, otro sujeto).
64. **Un resumen escrito del evento:** quién, dónde y qué momentos, para títulos y frases.
65. **Material de otro evento mezclado** (otra fecha, otras caras), con aviso.

## E. Audio, voz y música (66-80)
66. **La canción, por la energía del material:** con mucho baile, una más rápida.
67. **La letra de la canción:** el cambio de canción no corta a mitad de una palabra cantada.
68. **La música real del salón** con su ambiente, para la fiesta loca de 15/30.
69. **El ambiente de cada plano debajo de la música** (risas, aplausos de la propia toma) a unos -20 dB. No son vítores de biblioteca.
70. **El «sí, acepto», encontrado con Whisper** y puesto como golpe de la historia.
71. **Voice Isolation de DaVinci Studio** solo en las frases que se usan.
72. **Igualar el volumen entre frases** de cámaras distintas antes de mezclar.
73. **Aviso de música con derechos** sonando debajo de una voz que se usa (las redes lo bloquean).
74. **El tramo de la canción por su estructura:** intro suave para el maquillaje, estribillo para la fiesta.
75. **Medio segundo de música baja antes del beso.**
76. **Cortar la frase en las pausas que mide Whisper,** no a mitad de palabra.
77. **Quien lleva micrófono** (el oficiante) da prioridad a esa toma en la multicámara.
78. **Que el ambiente no salte en los cortes:** medir el nivel de cada toma y emparejarlo.
79. **Cortes J y L** (el sonido del plano siguiente entra antes) en los momentos en vivo.
80. **Las canciones que pidió el cliente,** en una lista del evento, van primero.

## F. Elegir tomas y tramos (81-100)
81. **Una sola nota por segundo de cada toma** (nitidez, belleza, emoción, movimiento limpio), guardada. Hoy cada regla mira lo suyo por separado.
82. **Gestos completos:** el brindis sube y baja dentro del plano.
83. **Cortar en el pico del movimiento** (el giro del vals).
84. **No empezar un plano con alguien entrando a medias** por el borde.
85. **El largo del plano según lo que muestra:** detalle 1-1,5 s, general 2-3 s, emoción más largo.
86. **Dron que revela** (sube o se aleja) para abrir capítulos.
87. **Votos de 3 min:** las 2 o 3 frases con más emoción, no el comienzo.
88. **Tomas de celular de invitados** por debajo de las de cámara, salvo un momento único.
89. **Un momento clave sin buena toma, con la foto del fotógrafo** en 15/30, dentro del tope de fotos.
90. **Tomas favoritas de la persona** (carpeta «FAVORITAS» o color de clip en DaVinci): entran siempre.
91. **Tomas prohibidas** (carpeta «NO USAR»): nunca entran.
92. **Lo retocado a mano manda al rearmar.** Los tramos que la persona dejó en «Renderizar lo editado» se prefieren.
93. **Entre dos tomas iguales en imagen, la de mejor sonido.**
94. **Presencia de la festejada:** en un capítulo donde sale poco, sus tramos suben.
95. **Repartir entre cámaras:** no todo de una si hay dos buenas.
96. **Repartir entre personas:** los dos novios parejo y los papás al menos una vez.
97. **Planos generales para abrir y cerrar cada capítulo.**
98. **Una toma de apoyo entre dos A-roll del mismo sujeto,** para que no se note el salto.
99. **La cámara lenta para movimiento suave con emoción,** no para planos quietos.
100. **La apertura no gasta el clímax:** usa otras tomas igual de bonitas.

## G. Estructura e historia (101-120)
101. **El arco emocional medido:** la curva de emoción de cada capítulo sube hacia el beso o el vals, reordenando dentro del capítulo.
102. **Abrir con una frase de voz** (los votos, una carta) sobre imágenes.
103. **Cerrar con un eco del principio** (la misma frase o el mismo lugar).
104. **El tiempo de cada capítulo según lo grabado y su peso,** con mínimo y máximo.
105. **Un capítulo casi sin material reparte su tiempo a los otros** en vez de llenarse de decoración (VISTO: la fiesta de la 14-nov, con LOVE, letreros y mesas).
106. **Un plano del lugar** (exterior, dron) entre capítulos, para situar.
107. **Preparativos en paralelo:** la novia y el novio alternados.
108. **Un detalle al empezar cada capítulo:** los anillos en la ceremonia, el pastel en la fiesta.
109. **Los momentos clave en su orden real, siempre.**
110. **La estructura por tipo de evento y duración, en un .json** que la persona pueda cambiar.
111. **Un gancho en los 3 primeros segundos del 1 min** (lo más fuerte del día) para redes.
112. **Un respiro de música entre los capítulos titulados** de 15/30.
113. **Los nombres de papás y padrinos en un título** la primera vez que salen, en 15/30.
114. **La última foto de la intro conecta con el primer video** (el mismo lugar o la misma persona).
115. **Humor después de lo emotivo:** juegos y hora loca como alivio.
116. **Un evento sin ceremonia** (cumpleaños) no se inventa ese capítulo.
117. **Puntos de giro con un silencio o una cámara lenta.**
118. **Sin saltos de noche a día y de vuelta** en una misma secuencia.
119. **Un plan B para el orden cuando la IA duda:** el orden de archivos de la cámara principal.
120. **La nota del plan también con razones de historia:** «falta el beso», «no salen los papás».

## H. Ritmo, cortes y música (121-140)
121. **Cuántos cortes según el género:** cumbia y balada no se cortan igual.
122. **Planos cada vez más cortos** en la subida de la canción.
123. **Cortar en el movimiento,** hacia el mismo lado en los dos planos.
124. **Cortes por forma parecida entre planos** (match cut), buscados con CLIP.
125. **El mínimo legible:** cara 0,8 s, grupo 1,5 s.
126. **Ningún corte a mitad de una palabra** de la voz original.
127. **Investigar el «0 cortes al ritmo».** El plan en seco lo dice en todas las versiones de la 14-nov (¿falta la canción en seco o no se cuentan?).
128. **La cámara lenta solo donde la música baja.**
129. **Los cortes de la música (breaks) para una frase de voz.**
130. **Ráfagas de detalle** (3 planos de 0,4 s) en el golpe más fuerte.
131. **Sin monotonía:** largos de plano variados, medidos.
132. **Un fundido de 2-4 cuadros** solo entre planos de la misma escena cuando el corte salta.
133. **El vals empieza con su música real** dentro de la toma.
134. **El tempo de la canción y sus cambios** (remix).
135. **Los golpes como marcadores en la línea de DaVinci,** para el retoque a mano.
136. **La apertura, más rápida que el resto.**
137. **La tarjeta final en la última frase de la música.**
138. **Un plano de respiro de 2-3 s** entre ráfagas rápidas.
139. **Un golpe real** (una copa, un aplauso) alineado con el golpe de la música.
140. **Una nota de ritmo** (cortes al golpe sobre el total) en la prueba: falla si baja.

## I. Variedad y repetición (141-155)
141. **Alternar el lado del sujeto** (izquierda y derecha) entre planos seguidos.
142. **Un tope de decoración por capítulo.**
143. **Un tope de planos seguidos de la misma cámara.**
144. **La apertura no repite el mismo trozo de sus capítulos.** VISTO en el 1 min: 023, 055, 048, 085 y 086 salen en la apertura y otra vez en su capítulo. Se usa otro tramo, o se marca como adelanto.
145. **Que no salgan 5 planos seguidos de la novia sola.**
146. **Variedad de lugares en la fiesta.**
147. **Que el 1 y el 3 min no lleven los mismos planos en el mismo orden.**
148. **Ida y vuelta A-B-A con poco material:** mejor un solo plano más largo (VISTO: 082-085-082 en la fiesta del 1 min).
149. **Escenas también por el audio** (el mismo discurso desde dos cámaras).
150. **Alternar el movimiento de cámara:** quieta, paneo, acercamiento.
151. **No más de 3 cámaras lentas seguidas.**
152. **Las fotos de la intro, distintas entre sí por CLIP** (no 8 del mismo posado).
153. **El mismo letrero leído en dos tomas** cuenta como repetido aunque CLIP lo vea distinto por el ángulo.
154. **Los pares repetidos, nombrados en la nota del plan.**
155. **Repetición en la línea final por huella de cuadro** (dHash), no solo por toma.

## J. Transiciones, títulos y efectos (156-170)
156. **La transición según el cambio:**
    - corte seco dentro del capítulo;
    - fundido entre capítulos;
    - whoosh solo en la fiesta.
157. **Títulos sobre un plano tranquilo y con espacio libre,** medido por dónde no hay caras.
158. **Un título legible sobre su fondo** (contraste medido; solo el texto, no la imagen).
159. **Títulos que no tapan caras,** colocados por la caja de las caras.
160. **Frases sacadas de lo que dijeron** (Whisper) en vez de frases genéricas.
161. **La letra del pack, comprobada antes de usarla** (pendiente: Lato Regular).
162. **Destellos de luz (overlays) solo en planos oscuros o de noche,** donde se ven.
163. **Barras de cine 2.39** opcionales en la versión larga.
164. **Transiciones del pack por ritmo:** las rápidas, en el golpe fuerte.
165. **Un zoom suave en planos quietos largos,** también en las automáticas.
166. **Fundido de audio** en cada cambio de capítulo.
167. **Pantalla partida** para los votos de los dos, en 15/30.
168. **Cuadro congelado con destello en el beso,** como foto del momento.
169. **En la intro de fotos, el movimiento según la foto:** la vertical sube, la horizontal panea.
170. **La fecha y el lugar del material** (EXIF, GPS) en la tarjeta final, si están.

## K. Vertical y otros formatos (171-180)
171. **Vertical: tomas donde la persona cabe en 9:16 sin recorte,** medidas por la caja de la cara.
172. **Vertical con dos personas lejos:** alternar entre ellas en vez de recortar al medio.
173. **Captions en la zona segura** de Instagram y TikTok.
174. **Una versión 4:5 para el feed.**
175. **Un corte de 15-30 s para estados,** sacado del 1 min.
176. **El largo justo por red:** Reels 90 s, TikTok 60 s.
177. **El primer cuadro del vertical como portada,** con la mejor cara.
178. **La portada del video horizontal (JPG),** elegida por la IA.
179. **Textos verticales cortos y grandes** (5 palabras como mucho).
180. **Planos más cortos en el vertical** que en el horizontal.

## L. Plantillas (181-190)
181. **La toma por su parecido con el plano de la referencia** (CLIP del cuadro de la referencia contra la toma).
182. **Calcar también la emoción y el tipo de plano** de cada hueco.
183. **Los títulos donde la referencia tiene texto.**
184. **Plantilla con la música cortada:** ningún plano a medias en el corte.
185. **La plantilla que mejor encaja con el material,** elegida sola (cuántas tomas verticales, cuánto baile).
186. **Aviso si la plantilla pide más tomas verticales de las que hay.**
187. **Los largos de plano de las referencias** como estilo para las automáticas.
188. **Huecos de «detalle» reservados** para los anillos y los zapatos.
189. **La nota en seco de cada plantilla antes de armar.**
190. **Las transiciones propias de la referencia** (flash, barrido) en el mismo cuadro.

## M. Revisión final y entrega (191-200)
191. **Revisión del video final con CLIP en el procesador** cuando la 12B no cabe porque DaVinci ocupa la tarjeta (hoy se salta).
192. **Planos repetidos o saltos raros en el render,** por huella.
193. **Texto cortado o fuera de pantalla en el render,** leído con OCR.
194. **El render contra el plan:** la duración y el número de planos.
195. **El ritmo real del render** (cortes detectados) contra los golpes.
196. **El audio final:** voces tapadas, picos y silencios largos.
197. **Caras cortadas en el vertical.**
198. **Un informe de una página:** qué momentos salen, qué faltó y por qué.
199. **Qué cambió respecto a la versión anterior** del mismo evento, al rearmar.
200. **Una sola pregunta al terminar** («¿lo cambiarías?»): el sí o el no se guarda para aprender.


## ESTADO (14 y 15-dic, «Aplica todo» y «Sigue puliendo»)

Cada cambio de conducta lleva su interruptor en `nucleo/mejoras.py` con el número **200 + n** (`TRAILER_MEJORA_<n>=0` lo apaga).
Probado en seco con la boda 14-nov: 1 min 100, 3 min 100, 15 min 92 → 97, 30 min 98; las plantillas, 0 errores.
En DaVinci (proyecto de prueba «PRUEBA VIGIA», 1 min horizontal y vertical con render): 14-dic, 12 min de punta a punta, nota 100, render 135 s; 15-dic, nota 98 (antes de la 404 el plan daba 92: faltaba el beso), 0 «repiten video» en el vertical (antes 14), -14 LUFS, sin negros ni congelados, cada video dura lo que su línea; el rearmado dice «el mismo plan que el armado anterior» (399) y la toma que parecía al revés con el archivo derecho ya no deja marcador (405).

### Hechas (28, el 14 y el 15-dic)
- **2.** la hora del nombre original del celular cuando el MP4 trae la UTC (además de lo de antes por cámara)
- **12.** 212: una toma de video sin vecinos a una hora queda «dudosa» y se ubica por lo que se ve (probado con las UTC 18:39 y 19:28)
- **16.** 216: la misma foto en dos archivos cuenta como «copia» (no ráfaga) y queda la de más calidad (las 280 que sirven, todas de FINAL)
- **17.** 217: entre copias gana la retocada (EXIF «Software»: Lightroom, Photoshop, DxO...)
- **23.** 223: dos fotos de la intro que CLIP ve casi iguales (≥ 0,92): la segunda se cambia
- **27.** 227: sin cámara en el EXIF y < 2 MP = captura o foto de WhatsApp, fuera con su porqué
- **28.** 228: la copia en otro tamaño con la misma forma también es copia; queda la de más píxeles
- **30.** 230: XMP Rating de la persona (foto o .xmp): 4-5 = favorita, -1 = fuera; las del programa no cuentan
- **73.** 273: aviso si suena una canción con derechos (« - » en el nombre: en 4 EMOTIVO hay 8 covers así)
- **90.** 290: carpeta FAVORITAS / FAVORITOS / MEJORES: bono en cada tramo y primero en la intro
- **91.** 291: carpetas NO USAR / DESCARTES no se leen
- **94.** 294: en un capítulo donde la festejada pesa < 30 %, sube hasta 30 % (en la boda ya pesaba 21-58 %: no cambió el plan)
- **105.** 305: la decoración en Iglesia y Fiesta cuenta con el 35 % de su sitio al repartir el tiempo
- **120.** 320: la nota del plan dice «pasos del día que el material tiene y no salen: beso…» (lo que CLIP vio en 3 archivos, en su momento del día) y «no salen los papás»
- **127.** 327: no era un fallo (en seco no se mide la canción); el resumen ahora lo dice
- **128.** 328: con la energía de cada parte de la canción (la IA del ritmo): en lo más fuerte no va lento, y el lento va donde la música está más suave
- **135.** 335, APAGADA de fábrica: un marcador «COMPÁS» en cada compás de la línea, para retocar a mano
- **144.** 344: lo que sale en la apertura de 1 y 3 min pesa el 35 % en su capítulo
- **147.** 347: lo que salió en el 1 min pesa menos en el 3 min: de 17 a 8 trozos iguales, con la misma nota
- **148.** 248: A-B-A de la misma toma se aparta (081-076-081 del 3 min ya no sale)
- **151.** 351: como mucho 3 cámaras lentas seguidas (el 15 min tenía 5)
- **152.** lo mismo que la 23 (223)
- **154.** 354: la nota nombra las tomas repetidas («corte a la MISMA toma seguida (087)», «la que más: 023, 3»)
- **155.** 355: la nota del plan cuenta las imágenes casi iguales cerca (huella de 6 bits o menos), aunque sean de otra toma
- **162.** 362, suave: sin destello sobre un plano ya muy claro (luz 0,55 o más). La versión estricta (solo en planos oscuros) dejaba sin luces a todo evento de día
- **191.** 391: con la IA grande fuera de la tarjeta, o sin IA grande, la vista ligera (CLIP + caras) revisa el video final (el render de la prueba: 17 cuadros en 16 s)
- **194.** 394: al salir del render, el video dura lo que su línea; si no, «el render salió cortado»
- **199.** 399: al rearmar, «12 de 35 planos iguales; entran 023, 041; salen 016» por cada línea

### Ya estaban (42)
- **3.** los avisos dicen el desfase en horas («reloj corrido +X h»)
- **4.** el día lo deciden las cámaras con reloj de red
- **8.** los capítulos van casi en orden cronológico
- **11.** _probs_contenido: por parecido con las tomas con hora
- **25.** la intro va en orden de hora
- **31.** arranque y final por barrido y temblor (ARRANQUE_PAN)
- **32.** FOCO_BUSCA
- **33.** LUZ_ACOMODA
- **37.** paneo rápido = «movida» y baja el puntaje
- **41.** el tirón (el enfoque cae a la mitad) y «tapado» de la IA
- **47.** CLIP festejada por el vestido (FESTEJADA_SI)
- **51.** planos de «reacción»
- **59.** «sorpresa» (coreografía)
- **60.** «hora loca»
- **61.** «ramo» y «liga»
- **63.** la vista ligera decide lo seguro y lo dudoso va a la IA grande
- **70.** voz DECLARACION (el «sí, acepto»)
- **71.** VOZ_AISLAR de Resolve Studio
- **72.** mezcla.nivelar deja cada clip de audio en el nivel de su pista
- **76.** frases_voz: la voz se corta en frases enteras (pausa de 0,8 s o más)
- **81.** _serie: una nota por medio segundo con todo junto
- **89.** bloques de fotos de un momento clave sin video
- **97.** MEDIDO con CLIP: los capítulos del 1 y 3 min ya abren con un plano general (la llegada, el lugar)
- **102.** una voz abre el 15/30 (elegir_voces)
- **104.** repartir_zonas por capacidad
- **106.** el capítulo abre con su mejor toma de dron
- **109.** EN_VIVO_CLAVE_ORDEN y el orden del día
- **116.** repartir_zonas: un momento sin material desaparece con su capítulo
- **119.** sin hora: el número de archivo de su cámara
- **126.** las voces se cortan en las pausas entre oraciones (no a media palabra)
- **136.** la apertura corta a 0,6-1,2 s en 1 min (el resto 1-2,2 s), y así en cada duración
- **142.** TOPE_DECO
- **157.** las plantillas buscan la franja sin caras para el título
- **159.** título detrás de la persona y franja sin caras
- **171.** vertical.py: la festejada al centro y ninguna cara cortada
- **178.** portada.py: cada video sale con su «PORTADA.jpg» (el cuadro más nítido y con buena luz), también el vertical
- **181.** calcar la referencia cuadro a cuadro con CLIP
- **186.** automáticas: menos cortes si hay pocas verticales buenas, y lo dice
- **187.** «Tu estilo» aprende el ritmo de tus videos
- **192.** masterizar: negros y congelados en el render
- **196.** oído: revisión del audio final
- **197.** vertical.py cuenta una cara cortada en contra

### A medias (28)
- **1.** se sincroniza por el sonido; por un momento visto en dos cámaras, no
- **7.** los momentos clave de CLIP (beso, anillos, brindis...) van en su orden; sin sub-momentos dentro del capítulo
- **9.** la ceremonia es el tramo más denso de votos de IGLESIA (huecos ≤ 60 min); los minutos grabados por cámara, no
- **26.** la IA marca «marca de agua» en lo que mira; en las fotos, no siempre
- **29.** se mira la luz de la cara; el histograma, no
- **36.** lo ladeado se descarta; no se endereza
- **44.** el puntaje es por medio segundo (lo que tiembla pesa menos); estabilizar sigue por plano
- **45.** la IA rescata lo bonito con fondo desenfocado (8-dic); el primer término no se distingue
- **48.** boda y XV ya estaban; velo, bautizo y graduación MEDIDOS y no puestos (abajo)
- **54.** con la 305 (la decoración pesa menos)
- **62.** la seguridad se guarda en cada momento clave; no pesa al elegir
- **65.** la fecha sí (no es el día del evento); otras caras, no
- **69.** aplausos de ambiente; no el de cada plano
- **74.** musica_ia sabe las partes (estrofa, coro); el maquillaje no pide la intro suave
- **80.** «Tu música» y canciones a gusto; no una lista por evento
- **95.** tope por encuadre (TOPE_MISMO_ENCUADRE); por cámara, no
- **100.** con la 344
- **110.** los tipos de evento en perfiles; la estructura por duración, no
- **111.** el resumen abre el 1 min; no se elige «lo más fuerte» para los 3 primeros segundos
- **118.** las automáticas evitan saltos de día a noche; las demás, no
- **133.** el vals va en vivo con su sonido; no se busca dónde arranca su música
- **140.** la nota del plan mide el plano medio; no los cortes al golpe
- **143.** la misma TOMA seguida ya se aparta (243: el 15 min pasó de 92 a 97); la misma CÁMARA, no
- **156.** whoosh y fundidos del pack; no por tipo de cambio
- **170.** la tarjeta final del pack lleva la fecha; el lugar, no
- **177.** la portada sale aparte (JPG); el primer cuadro del vertical no se cambia
- **189.** probar_en_seco revisa cada plantilla (huecos, descartadas, usos); sin nota 0-100
- **198.** hoja de contacto; el informe de una página, no

### Medidas y descartadas, o apagadas porque chocan (6)
- **21.** choca con la 25: la intro va en orden de hora
- **49.** MEDIDO: «niños» marcaba 388 archivos (cualquier foto de grupo): no entra
- **101.** choca con «la historia real»: los momentos clave van en el orden del día
- **108.** choca con el orden del día: los capítulos abren con un plano general; un detalle forzado al principio saltaría la hora
- **145.** MEDIDO: la novia sola nunca sale más de 1 plano seguido (1, 3 y 15 min): sin regla nueva
- **184.** choca con «calcar la referencia»: los cortes son los de la plantilla y el empalme de la canción ya va a tempo con un cruce
- **48 (parte).** MEDIDO con 5.743 huellas: «velo» se comía al «lazo» (586 → 355); «agua» (bautizo) le quitaba la bendición a la boda (167 → 123); «birrete» marcó 4 tomas de una boda. Sin material de bautizo y graduación para probarlas, no entran.

### Piden una decisión tuya (12)
- **53.** leer letreros pide bajar un modelo de OCR
- **68.** ¿la música real del salón en la fiesta loca de 15/30?
- **88.** tú también grabas con celular: ¿cómo distinguir al invitado?
- **161.** bajar Lato Regular
- **163.** ¿barras 2.39 en la versión larga?
- **167.** ¿pantalla partida en los votos?
- **168.** ¿cuadro congelado con destello en el beso?
- **174.** ¿versión 4:5?
- **175.** ¿corte de 15-30 s para estados?
- **176.** ¿largos por red?
- **193.** igual que la 53 (OCR)
- **200.** es de la ventana (la interfaz la estás haciendo tú)

### Arreglos que salieron de probar
- **401.** Vertical: el peso de lo horizontal en 9:16 (0,6 / 0,3) bajaba la nota de calidad bajo el umbral de un plano bueno: el 1 min vertical repetía 14 planos con 31 tomas libres. Ahora el umbral se mide sin ese peso (`umbral_plano`): 0.
- **402.** En 1 y 3 min el corte más largo va a la toma con el tramo libre más largo (el 3 min: de 6 planos de otra parte a 1). En 15/30 no: allí empeoraba (3 → 8 repetidos).
- **403.** «Planos repiten video ya usado» solo cuando de verdad se repite; otra parte sin usar de una toma que salió una vez es una nota (la regla deja 2 por toma).
- **404.** El plano de un paso del día va sobre ese instante: el beso de la 087 (segundo 44) y la 072 (48) salían de otros segundos de la toma; la nota del 1 min pasó de 92 a 98.
- **405.** Si el video terminado parece boca abajo pero el archivo está derecho y DaVinci no lo gira, no puede estar al revés: sin marcador morado (VISTO en el vertical de la prueba: la 072 con hojas delante, el cuadro derecho).

### Sin hacer (84)
Piden medir algo que hoy no se mide (y «lo analizado no se vuelve a analizar») o son trabajos grandes: 5, 6, 10, 13, 14, 15, 18, 19, 20, 22, 24, 34, 35, 38, 39, 40, 42, 43, 46, 50, 52, 55, 56, 57, 58, 64, 66, 67, 75, 77, 78, 79, 82, 83, 84, 85, 86, 87, 92, 93, 96, 98, 99, 103, 107, 112, 113, 114, 115, 117, 121, 122, 123, 124, 125, 129, 130, 131, 132, 134, 137, 138, 139, 141, 146, 149, 150, 153, 158, 160, 164, 165, 166, 169, 172, 173, 179, 180, 182, 183, 185, 188, 190, 195.

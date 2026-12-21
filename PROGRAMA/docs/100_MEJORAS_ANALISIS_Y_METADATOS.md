# 100 mejoras propuestas: análisis y metadatos (21-dic-2026)

Estado (21-dic, tarde): HECHAS en el código (mejoras 2401-2500, un interruptor cada una) y probadas en seco; la 35 ya se cumplía y la 98 espera tu sí. Abajo, las propuestas como se escribieron.
La ganancia (alta / media / baja) es mi
estimación; donde hay número, está medido. Las marcadas **(decides tú)** tocan una regla tuya y no las haría sin tu sí.
No repito lo de las listas anteriores (`100_MEJORAS_ANALISIS_Y_RAPIDEZ.md`, `200_MEJORAS_ANALIZAR_EDITAR_ARMAR.md`,
`1000_MEJORAS.md`).

Lo medido de donde parten (boda del 19-dic: 47 videos, 486 fotos; y tus videos ya renderizados):

- Solo 7 de las 486 fotos las miró la IA grande; el resto va con medidas y con la IA chica.
- Los nombres de los archivos guardan el momento VIEJO: «VIDEO HORIZONTAL 015 … (MAQUILLAJE) - EL SACERDOTE BENDICE A
  LOS NOVIOS». Ese evento se armó antes de la corrección de momentos por lo que ve la IA (mejora 2386); no he
  comprobado que al rearmar el nombre cambie.
- Los nombres pasan de 200 letras y se cortan a media palabra («… 192-210 S (AL.MOV»).
- Con las reglas reales de voces clave ese evento dio 0 voces: la frase de la ceremonia empezaba a media oración y la
  oración del padre estaba clasificada como maquillaje.
- 45 de 47 videos traen GPS; solo 7 de 486 fotos. Solo 2 videos traen código de tiempo. Solo 12 fotos tienen medida la
  luz de la cara.
- En `escenas.json` el mismo video aparece con 2 tamaños (antes y después de escribirle los metadatos).
- Las cachés crecen sin tope: `huellas_tomas.json` 40 MB, `personas.json` 36 208 entradas de todos los eventos.
- Biblioteca de música: 40 canciones entre -17,1 y -9,5 LUFS; 12 con picos sobre 0 dB (una llega a +2,9).
- Banco de SFX: 167 archivos, sirven 84. Subidas de 3 s o menos: 8 de 19.
- Tu video de 15 min: sonido final a -13,8 LUFS, sin huecos ni silencios; el primer baile en vivo sonaba 3,8 LU sobre la
  música de fondo (salto de +6 LU en un segundo al entrar).
- Cortes de las plantillas automáticas: 98-100 % caen en un golpe de su canción.

## Las 10 que haría primero

1, 2, 9, 13, 21, 33, 41, 57, 71 y 86. Son las que corrigen algo que vi fallar con tu material y no cambian ninguna regla.

## A. Momentos del día y orden (1-12)

1. **El nombre del archivo sigue al momento corregido.** Si la IA cambia una toma de maquillaje a ceremonia, el nombre
   también cambia al armar, y se comprueba. Ganancia alta: en ese evento el nombre contradice lo que se ve.
2. **Las fotos también las mira la IA grande, por tandas.** Una foto de cada grupo de fotos casi iguales (no las 486):
   con ~60 preguntas quedan todas con momento visto. Ganancia alta para el orden de las fotos.
3. **El lugar por GPS separa iglesia y salón.** Con 45 de 47 videos con GPS, dos sitios a más de 200 m son dos momentos
   aunque la hora se cruce. Ganancia alta en eventos con dos lugares.
4. **Las fotos sin GPS heredan el lugar del video más cercano en hora.** Ganancia media.
5. **Detectar el traslado.** Un hueco de tomas más un cambio de lugar marca el fin de la ceremonia sin depender de la IA.
   Ganancia media.
6. **Hora de puesta de sol del día y del lugar.** Saber qué es «de día», «atardecer» y «de noche» ayuda a no mezclar
   exteriores de tarde con la fiesta. Ganancia media.
7. **Luz del lugar como pista.** La iglesia y el salón tienen color de luz distinto y estable (medido ya en `color`):
   una toma con la luz del salón no es de la ceremonia. Ganancia media.
8. **Subcapítulos dentro de cada momento.** Ceremonia: entrada, lectura, votos, anillos, beso, firma, salida. Fiesta:
   entrada, primer baile, brindis, pastel, ramo, baile libre. Guardado por toma, no solo «FIESTA». Ganancia alta para
   contar la historia en orden.
9. **Confianza del momento, guardada.** Cada toma con «seguro / probable / dudoso» y por qué (hora, lugar, IA). El armado
   deja las dudosas para relleno. Ganancia alta, evita iglesia y salón alternados.
10. **Aviso cuando la IA y la hora no cuadran en muchas tomas.** Más de 10 contradicciones = reloj mal o carpeta de otro
    evento; hoy se resuelve en silencio. Ganancia media.
11. **Relojes de varias cámaras, alineados por el sonido.** Dos cámaras que grabaron el mismo vals se alinean por el
    audio y esa diferencia corrige todas sus tomas. Ganancia media-alta con dos cámaras.
12. **El dron, con la hora de su propio registro.** El nombre `DJI_AAAAMMDDhhmmss` ya trae la hora exacta; usarla cuando
    el archivo no la trae bien. Ganancia baja-media.

## B. Calidad técnica, tramo por tramo (13-26)

13. **Belleza por tramo también en el detalle.** La nota de belleza existe por toma, pero el detalle cuadro a cuadro no
    la trae: el cierre y los momentos clave no la pueden usar por tramo. Ganancia alta, es un dato que ya se calcula.
14. **El mejor segundo, en todas las tomas.** Hoy lo traen 39 de 46: las 7 que faltan se cortan a ojo. Ganancia media.
15. **Foco en el sujeto, no en el cuadro.** Nitidez medida en la cara o el cuerpo principal; un fondo de luces nítido
    con la novia borrosa hoy pasa. Ganancia alta de noche.
16. **Respiración del foco.** Tramos donde el enfoque va y viene (típico del celular en el salón) marcados como malos
    aunque la media salga bien. Ganancia media.
17. **Parpadeo de luces LED.** Bandas que suben y bajan con las luces del salón: se miden por la variación de brillo
    entre cuadros seguidos. Ganancia media.
18. **Quemado en la piel y en el vestido.** No basta el «quemado» del cuadro: un vestido blanco sin textura arruina el
    plano. Ganancia media.
19. **Ruido por tramo.** Hoy hay ruido por toma; de noche cambia cuando la cámara se acerca a la luz. Ganancia baja-media.
20. **Horizonte torcido en grados.** Guardar cuánto, no solo «ladeada»: hasta 2° se endereza con recorte, más no.
    Ganancia media.
21. **Tipo de movimiento de cámara.** Quieta, paneo, sigue al sujeto, se acerca, sacudida. El armado alterna y pone lo
    quieto con las voces. Ganancia alta para que se sienta editado.
22. **Velocidad del movimiento.** Un paneo rápido no aguanta cámara lenta; uno suave sí. Ganancia media.
23. **Dedo, correa o mano en una esquina.** Hoy se detecta la cámara tapada entera; no la esquina. Ganancia media.
24. **Zoom digital del celular.** Las tomas con zoom digital salen blandas: se ven en los metadatos del archivo.
    Ganancia baja-media.
25. **Estabilización que ya trae el archivo.** Si la cámara ya estabilizó, el estabilizador de DaVinci sobra y deforma.
    Ganancia media, ahorra tiempo.
26. **Cuadros repetidos o congelados dentro de la toma.** Un celular que se trabó deja cuadros iguales: fuera de esos
    tramos. Ganancia baja.

## C. Personas (27-38)

27. **Los dos novios como pareja principal.** Hoy «la festejada» es la cara en más archivos; en boda, los dos, con
    nombre de papel (novia, novio). Ganancia alta en bodas.
28. **Papeles de la familia.** Padres, padrinos, damas: las caras que más salen cerca de los novios en la ceremonia.
    Ganancia media, sirve para «un plano de cada quien».
29. **Quién falta en el video.** Lista de personas importantes que no salen en la versión armada. Ganancia media.
30. **Tamaño de la cara por tramo.** Primer plano, medio, general, sacado de las caras ya detectadas. Ganancia media,
    es gratis.
31. **Hacia dónde miran.** A la cámara, entre ellos, al altar. «Se miran» es el plano romántico. Ganancia media.
32. **Sonrisa y ojos abiertos por tramo en video.** En fotos ya existe la mirada; en video no. Ganancia media.
33. **Personas tapando al sujeto.** Espaldas e invitados en primer plano, medido con las caras y cuerpos: hoy depende
    de la frase de la IA («cámara movida entre invitados de espaldas»). Ganancia alta.
34. **Niños y mayores.** Los abuelos y los niños dan los planos más tiernos; marcarlos permite uno por capítulo.
    Ganancia baja-media.
35. **La misma persona con otra ropa.** La novia con vestido de fiesta distinto no debe contar como otra persona.
    Ganancia baja.
36. **Cuántas personas hay.** 1, 2, grupo chico, multitud: para variar el tamaño de los planos. Ganancia media.
37. **Posados marcados por medida.** Todos quietos mirando a cámara más de 2 s = posado, sin esperar a la IA.
    Ganancia media.
38. **El fotógrafo y su equipo, fuera.** La cara que sale en cientos de fotos de «detrás de cámara» o con cámara en
    mano no es invitado. Ganancia baja-media.

## D. Voz y sonido de las tomas (39-52)

39. **La frase empieza donde empieza.** Si Whisper corta a media oración, buscar hacia atrás la pausa anterior en el
    audio antes de descartar la voz. Ganancia alta: es lo que dejó ese evento sin voces clave.
40. **La voz manda sobre el momento.** Una toma donde se oye una oración o los votos es ceremonia aunque la hora diga
    otra cosa. Ganancia alta.
41. **Quién habla, por la voz.** Oficiante, novia, novio, invitado: tres o cuatro timbres por evento bastan. Ganancia
    alta para elegir «los votos de ella».
42. **Calidad de la voz en nota.** Eco del salón, distancia al micrófono, música encima: una nota de 1 a 5 por frase.
    Ganancia alta, evita voces que no se entienden.
43. **Palabras clave por tipo de evento.** «Acepto», «los declaro», «brindemos», «gracias»: suben la frase. Ganancia
    media.
44. **Nombres dichos en voz alta.** Si alguien dice los nombres de los novios, esa frase es oro para abrir. Ganancia
    media.
45. **Risas y aplausos con su segundo exacto.** Ya se oyen; guardar el pico para cortar ahí. Ganancia media.
46. **Música del salón reconocida como música.** Para no tratar un baile como voz (lo corregí hoy en la mezcla; falta
    guardarlo como dato de la toma). Ganancia media.
47. **Viento y golpes al micrófono.** Tramos marcados para no usar su sonido. Ganancia media.
48. **Sonido saturado.** El audio del celular junto a la bocina se rompe: medirlo y preferir otra cámara. Ganancia media.
49. **Audio en un solo canal.** Ya se arregla al poner; guardarlo en la ficha evita medirlo cada vez. Ganancia baja.
50. **Silencio real.** Tomas con pista de audio vacía (cámara lenta, dron) marcadas para no ofrecerlas como «en vivo».
    Ganancia baja.
51. **Idioma de cada frase.** Eventos con partes en otro idioma (kaqchikel, inglés): no transcribir a la fuerza en
    español. Ganancia baja-media.
52. **El texto entero de cada discurso, guardado junto al material.** Sirve para buscar («donde habla el papá») y para
    captions. Ganancia media.

## E. Fotos (53-62)

53. **Ráfagas: la mejor de cada una.** Grupos de fotos a menos de 2 s y casi iguales: queda la más nítida con ojos
    abiertos. Ganancia alta, 486 fotos suelen ser unas 150 distintas.
54. **Luz de la cara en todas.** Hoy la tienen 12 de 486. Ganancia media.
55. **Ojos cerrados de cualquiera, no solo de la principal.** Ganancia media.
56. **Recorte sugerido para 9:16 y 16:9.** Guardar dónde está lo importante para que la intro no corte cabezas.
    Ganancia media.
57. **Fotos verticales de verdad.** Marcar las que sirven enteras en vertical para las intros 9:16. Ganancia alta para
    los verticales.
58. **Fotos ya editadas o no.** Las de «Fotos finales» frente a las crudas: preferir las editadas. Ganancia media.
59. **Color dominante y tono.** Para que las 8 de la intro combinen entre sí. Ganancia baja-media.
60. **Fotos de detalle.** Anillos, zapatos, ramo, mesa: etiquetadas para abrir capítulos. Ganancia media.
61. **Foto de grupo completa.** La foto con más caras nítidas y todos mirando: candidata a tarjeta final. Ganancia baja.
62. **Lente y distancia.** 35, 50, 85 mm ya vienen en el archivo: sirven para alternar abiertas y cerradas. Ganancia baja.

## F. Metadatos dentro de los archivos y nombres (63-76)

63. **Nombre corto y completo en los metadatos.** El nombre: número, tipo, momento y una frase de 6 palabras. Todo lo
    demás (usar, recortar, motivos), dentro del archivo. **(decides tú)**: hoy el nombre lo dice todo.
64. **Nunca cortar un nombre a media palabra.** Si no cabe, se quita la última parte entera. Ganancia media.
65. **Un resumen de una línea, pensado para leer.** «Votos de la novia, primer plano, se le quiebra la voz. Buena de
    12 a 31 s». Ganancia media.
66. **Palabras clave estándar.** Las etiquetas también en el campo de palabras clave que leen Windows, Lightroom y
    DaVinci, para buscar desde fuera del programa. Ganancia media.
67. **Estrellas.** 1 a 5 según la nota de la toma, en el campo de calificación que muestra el Explorador. Ganancia
    media, se ve sin abrir nada.
68. **Color de etiqueta por momento** en el campo que DaVinci lee al importar. Ganancia baja-media.
69. **Personas con su papel en el campo de personas.** Ganancia baja-media.
70. **Lugar con nombre.** «Iglesia San Lucas», «Salón» a partir del GPS, escrito una vez por evento. Ganancia baja.
71. **Versión del análisis en cada archivo.** Con qué versión del programa y de cada IA se analizó: al mejorar una IA se
    reanaliza solo lo que le toca. Ganancia alta para no repetir trabajo.
72. **Fecha y motivo de cada cambio.** Un historial corto por toma: «21-dic: momento maquillaje → ceremonia, por lo que
    vio la IA». Ganancia media.
73. **Lo que decidiste a mano manda y queda marcado.** Una toma que tú sacaste o cambiaste lleva «decidido por ti» y
    ningún análisis lo pisa. Ganancia alta.
74. **Comprobar que lo escrito se puede leer.** Tras escribir, releer 1 de cada 20 archivos y avisar si falla.
    Ganancia media.
75. **Metadatos en un archivo de al lado cuando no se puede escribir dentro** (disco de solo lectura, formato raro).
    Ganancia media.
76. **Exportar la ficha del evento.** Un PDF o una hoja con miniaturas: qué hay, qué sirve y por qué. Ganancia media
    para enseñarlo a un cliente o a otro editor.

## G. Que no se pierda y que no se repita (77-86)

77. **El ruido, el volumen y la sincronía también viajan con el material.** Son las tres cachés que aún quedan solo en
    el programa. Ganancia media.
78. **Las capturas de la intro, junto al material.** Hoy viven en los datos del programa y se pierden al armar otro
    evento. Ganancia alta: lo vi pasar con la boda del 27-nov.
79. **Una sola entrada por archivo.** Quitar las entradas dobles (el mismo video con dos tamaños). Ganancia baja,
    ahorra disco y tiempo.
80. **Cachés por evento.** Cada evento carga solo lo suyo en vez de 40 MB de todos. Ganancia media en arranque.
81. **Limpieza de eventos viejos, con botón.** Lo de eventos cuyo material ya no existe se archiva comprimido (nunca se
    borra material). **(decides tú)**.
82. **Copia de la bóveda en otro disco.** Una segunda copia automática en el disco que elijas. Ganancia media.
83. **Comprobación de la bóveda.** Un botón «¿está completo el análisis de este evento?» con lo que falta. Ganancia
    media.
84. **Reconocer el material aunque cambie de nombre y de carpeta.** Por una huella corta del contenido, no solo por
    nombre y tamaño. Ganancia alta al mover carpetas entre discos.
85. **Reanalizar solo lo nuevo de una IA.** Si cambia la pregunta de la IA grande, se rehace ese campo y nada más.
    Ganancia alta en tiempo.
86. **La estructura guardada se reutiliza cuando nada cambió.** Hoy se guarda pero se vuelve a calcular (1,5 s por
    plantilla). Con una firma del material, la plantilla y las opciones, se lee. Ganancia baja en tiempo, alta en que
    dos armados iguales salgan iguales.

## H. Música: analizar cada canción (87-94)

87. **Volumen de cada canción guardado.** Entre -17 y -9,5 LUFS en tu biblioteca: guardarlo evita medirlo en cada
    armado. Ganancia media.
88. **Picos sobre 0 dB.** 12 canciones los tienen (una +2,9): bajarlas al ponerlas evita distorsión en el render.
    Ganancia media.
89. **Partes de la canción.** Entrada, verso, subida, coro, final: el cambio de capítulo cae en un cambio de parte.
    Ganancia alta para que la imagen y la música cuenten lo mismo.
90. **Tono de cada canción.** Dos canciones seguidas en tonos que chocan suenan mal en el cruce: elegir la que combina.
    Ganancia media.
91. **Energía en el tiempo.** Una curva por canción: lo emotivo va en lo suave y la fiesta en lo fuerte. Ganancia alta.
92. **Con letra o sin letra.** Bajo una voz original, solo instrumental. Ganancia alta.
93. **Dónde puede terminar.** Los finales naturales de cada canción, para cerrar ahí y no en un fundido. Ganancia media.
94. **Canciones repetidas entre videos del mismo evento.** Contarlas y repartirlas. Ganancia baja-media.

## I. SFX: analizar y usar mejor (95-100)

95. **Por qué se descarta la mitad del banco.** 83 de 167 no entran: revisar cuáles se pueden recuperar con otra
    medida. Ganancia media en variedad.
96. **Color del sonido.** Claro, oscuro, metálico, aire: elegir el que no choca con la canción que suena. Ganancia media.
97. **Subidas al compás.** Que empiecen en un golpe y terminen en otro. Ganancia media.
98. **SFX según lo que se ve.** Confeti, bengalas, copas, puerta: el sonido real del banco donde la IA ve eso.
    **(decides tú)**: tu regla es sin sonidos de biblioteca fuera de lo que el oído oyó.
99. **Nada de SFX sobre un momento en vivo.** Hoy se evita la voz; falta evitar también los bailes en vivo. Ganancia
    media.
100. **Informe del sonido en cada video.** Sonoridad, saltos, huecos y silencios, medido al terminar (la auditoría que
     hice hoy a mano). Ganancia alta: un salto de volumen se ve antes de entregar.

## Hechas hoy (21-dic), con interruptor

- **Plantillas automáticas con diseño sonoro** (mejora 2394): subida y golpe donde entra la fiesta, aire en cada cambio
  de capítulo, golpe suave en la cámara lenta y en el cierre. Antes sonaban solo con su música.
- **El cierre de las automáticas, lo más bonito de la fiesta** (mejora 2395).
- **Bailes en vivo sin salto de volumen** (mejora 2396): 2 dB más bajos y entran en 1,2 s. Medido en tu video de 15 min:
  el primer baile sonaba 3,8 LU sobre la música de fondo.
- **Más variedad de subidas** (mejora 2397): de 8 a 17 distintas.

Las cuatro están probadas sin DaVinci; falta oírlas en un armado real.

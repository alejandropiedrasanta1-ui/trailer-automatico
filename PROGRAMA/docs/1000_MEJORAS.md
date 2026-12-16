# 1000 mejoras para Tráiler automático

Lista pedida el 15-dic («Dame 1000 mejoras de todo tipo: animaciones, rendimiento, IAs locales, editar y armar videos profesionales, un análisis más profundo y metadatos»). No repite la de 200 (`200_MEJORAS_ANALIZAR_EDITAR_ARMAR.md`). Nada de esto está hecho todavía: son propuestas para elegir.

| Parte | Tema | Números |
|---|---|---|
| A | Animaciones e interfaz | 1-200 |
| B | Rendimiento | 201-400 |
| C | IAs locales | 401-600 |
| D | Editar y armar videos profesionales | 601-800 |
| E | Análisis más profundo y metadatos | 801-1000 |

## A. Animaciones e interfaz (1-200)

#### 1. Arranque y primera impresión

1. **Póster exacto del astrolabio.** `herramientas/preparar_animaciones.py` saca el cuadro 0 de `astro_reposo.mp4` como `astrolabio_inicio.png`, para que el paso de la imagen quieta al video de `piezas.Astrolabio` (1,2-1,5 s tras abrir) no tenga salto de pose ni de luz; se mide con la diferencia de píxeles entre el PNG y el primer cuadro (= 0) y se nota en una grabación.
2. **La ventana aparece fundiéndose.** En el primer `show()`, `setWindowOpacity` de 0 a 1 en 180 ms por tiempo (lo compone DWM/Quartz: no es un `QGraphicsOpacityEffect`), así nunca se ve un primer cuadro a medio pintar; se comprueba grabando el arranque: ningún cuadro con zonas negras o sin letra.
3. **Entrada coreografiada del Inicio.** Fondo → título (`piezas.VistaTitulo`) → barra (`BarraInicio.qml`) → astrolabio, con 0/80/160/240 ms de desfase y la misma curva OutQuint; hoy cada pieza entra cuando termina de cargar (la barra a los 0,7 s de `_barra_a_qml`). Se nota en la grabación: todo entra en un orden.
4. **El hueco de la barra, ya pintado.** Mientras nace `barra_qml.BarraQML`, el widget de reserva pinta la pastilla vacía con su mismo color (16,17,18 al 62 %) y radio; al llegar el QML solo se funde el contenido. Se mide comparando capturas a 0,3 s y 1,0 s: misma silueta.
5. **QML compilado antes de la primera apertura.** El instalador (`/silencioso`) abre una vez el motor QML con un `--calentar-qml` que carga `Trabajo.qml` (260 KB), `Popup.qml` y `Trailers.qml` para dejar la caché de disco de Qt (.qmlc) hecha; se mide con `TRAILER_TIEMPOS` la primera apertura tras instalar contra la segunda.
6. **Las páginas se crean cuando el ratón descansa.** `_pagina_a_qml` crea Ajustes, Horizontal y Vertical por turnos al abrir; esperar a que el ratón lleve 1 s quieto para crear la siguiente, así un movimiento temprano nunca coincide con una creación; se mide con `medir_fluidez.py inicio` moviendo el ratón los primeros 5 s (sin congelones > 50 ms).
7. **Fotos del mosaico a su medida.** `Nebulosa.qml` carga y escala las 33 fotos de `recursos/inicio_fotos`; guardar una copia ya reducida al alto de columna de esa pantalla (caché en DATOS) para las siguientes aperturas; se mide el tiempo hasta `fotosListas` con `TRAILER_TIEMPOS`.
8. **Fondo en caché por tamaño de pantalla.** `Cielo._pintar_fondo` escala `fondo_app.jpg` en cada apertura; guardar en disco la versión de la última pantalla (p. ej. 2293×960 lógicos) y usarla directa; se mide en ms dentro de `TRAILER_TIEMPOS`.
9. **Letras listas antes de verse.** El hilo «fuentes» precarga también los pesos Light y DemiBold de los nombres grandes de Horizontal y Vertical, para que no cambie la letra la primera vez que se entra; se comprueba con `capturas_web/capturar.py` a 0,5 s de entrar.
10. **Guía de la primera vez.** Solo en la primera apertura (QSettings «guia_vista»): tres pasos en el Inicio —suelta la carpeta, elige Vertical/Horizontal, Empezar— que entran uno tras otro y se van solos al soltar la primera carpeta; se nota en que un cliente nuevo no pregunta qué hacer.
11. **«Continuar» como ficha, no como pregunta.** `_ofrecer_continuar` abre un popup nada más abrir; mejor una ficha en el Inicio junto a la sala («Seguir BODA 4 · faltan 2 videos · Seguir») con su entrada, que no tapa la primera impresión; el Inicio queda usable desde el primer segundo.
12. **DaVinci listo, a la vista.** Como la pastilla de estado ya no se ve, un punto pequeño junto a los botones de la ventana con el estado de DaVinci (cerrado · abriéndose escondido · listo, de `motor.abrir_davinci_escondido`); late solo mientras abre. Se nota en que la persona sabe cuándo «Empezar» será instantáneo.
13. **Tiempo hasta usable, anotado.** `registro.log` guarda «lista para usar en N ms» (primer cuadro con barra y astrolabio) y «Diagnóstico del equipo» lo enseña; una versión que abre más lento se ve en el registro de la persona sin medir a mano.
14. **Permisos que se palomean.** En el popup de `_pedir_permisos`, cada permiso de `permisos.faltan` pasa de ámbar a check dibujado cuando `permisos.revisar` lo confirma, y el que falla queda con su motivo (la unidad G: que no existe, nota 2 de `permisos`); se ve cuál falta sin leer todo.
15. **Actualización lista sin franja.** Con versión nueva, un punto oro en el logo y en el medidor «Programa» de Ajustes en lugar de la franja con «Instalar ahora» (`b_actualizar`) que empuja la página; el contenido no se mueve al llegar el aviso.
16. **Sin «Revisando…» en seco.** El texto del chequeo de arranque (`_fin_chequeo`) se cambia por un anillo fino que `Astrolabio` pinta alrededor de su esmeralda (`CENTRO_I`, `RADIO_I`) y se cierra al terminar; nada de texto que aparece y desaparece.
17. **Una sola escala al abrir.** Calcular `piezas.ESCALA` con el tamaño que devuelve `_restaurar_sitio` ANTES de construir las páginas, para que `_escalar` no las rehaga; se mide contando las llamadas a `reescalar` en el arranque (meta: 1 por pieza).
18. **Modo liviano, dicho una vez.** Si `rendimiento.py` elige el modo liviano, una línea discreta bajo el título («Modo liviano: equipo sin NVIDIA») que se funde a los 6 s; la persona entiende por qué hay menos movimiento.
19. **Cerrar con su animación.** Sin trabajo en marcha, `closeEvent` funde la ventana en 140 ms (`setWindowOpacity`) y la esconde antes de que `apagar.todo` corra detrás; cerrar se siente instantáneo aunque las IA tarden en salir.
20. **La ya abierta se presenta.** Al abrir con el programa ya abierto (`_traer_la_abierta`), la ventana existente viene al frente y su filo da un latido de 300 ms; se ve que ya estaba abierta y no que «no pasó nada».

#### 2. Inicio: astrolabio, mosaico, título y barra

21. **Del astrolabio al armado, un solo gesto.** Al pulsar «Empezar», el astrolabio toca `astro_despertar.mp4` mientras crece hacia el centro y el orbe de `Trabajo.qml` nace en ese mismo sitio y tamaño (el último cuadro pasado al QML como imagen compartida); hoy `_pagina_trabajo(True)` esconde `hueco_boton` en seco.
22. **Y del armado al Inicio, al revés.** «Volver al inicio» (`_volver_del_final`) encoge el orbe hasta el hueco del astrolabio, que toca `astro_dormir.mp4`; así se usan los videos de `Astrolabio.PASOS`, que hoy casi no se ven porque la página del armado los tapa.
23. **El astrolabio sigue al ratón.** Con el ratón encima (`Astrolabio._sobre`), inclinación de ±3° y 4 px hacia el cursor con suavizado por tiempo; repinta solo su rectángulo y nada con «quieto»; se mide con `medir_fluidez.py inicio` (p95 del astrolabio < 16 ms).
24. **El astrolabio dice qué va a hacer.** Con carpetas en la sala, al pasar el ratón aparece debajo «3 carpetas · ~25 min» (`motor.estimar_segundos`, calculado en un hilo al soltar) con fundido de 160 ms; la persona sabe cuánto tardará antes de empezar.
25. **El astrolabio reacciona al arrastre.** Al entrar un arrastre en la ventana (`dragEnterEvent`), el astrolabio se aclara y su bucle va a 1,3× (`animacion.Pelicula`), y vuelve al soltar o salir; señala dónde soltar sin texto.
26. **Un video para el error.** `Astrolabio` no tiene estado de error propio (usa el bucle de trabajo); un `astro_error.mp4` corto de Higgsfield (agujas que se detienen, tinte rojo suave) preparado con `preparar_animaciones.py`; el error se ve en el Inicio sin leer.
27. **Mosaico con profundidad.** En `Nebulosa.qml`, las columnas se corren ±6 px al contrario del ratón (por tiempo, a sus 30 c/s, solo en el Inicio y sin «quieto»); se mide el p95 de Nebulosa (< 40 ms, su límite de hoy).
28. **Mosaico con las fotos del evento.** Cuando la sala tiene fotos JPG ya miniaturizadas (`miniaturas.varias`), las columnas cambian una a una (cruce de 600 ms) de las fotos de Unsplash a las del evento y vuelven al terminar; el Inicio ya «es» ese evento.
29. **Mosaico más lento en la sala de espera.** Con carpetas listas, las columnas bajan al 50 % de velocidad y la viñeta se cierra un poco hacia «Empezar»; la vista va sola a la acción y no cuesta nada.
30. **Título sin luz que lo cruza.** Si `piezas.Titulo`/`Adorno` siguen a la vista con su luz cada 6 s (`BRILLO_CICLO`), cambiarla por un respiro de opacidad del filete dorado o quitarla, por coherencia con «sin barridos de luz»; se mide el área que repinta `Titulo` en `medir_fluidez.py reposo`.
31. **El nombre cambia con cruce.** Al cambiar el nombre del evento (otro evento soltado, `BarraQML.poner_nombre`), `VistaTitulo` y la zona del nombre de `BarraInicio.qml` cruzan palabra por palabra (la vieja sube y se apaga en 160 ms) en vez de cambiar en seco.
32. **Nombre largo que se acomoda.** Con 40-60 letras, el tamaño del título baja por pasos animados y nunca corta; se prueba con `capturas_web` usando nombres de 10, 30 y 60 letras a 880×580 y 2293×960.
33. **Vertical y Horizontal que se abren.** Al encender una pastilla de `BarraInicio.qml`, su detalle («2 plantillas») sale desde el icono con ancho animado de 220 ms y `clip`, sin que la `Row` re-acomode a cada cuadro (vigente 17 de `animaciones`); se mide con `TRAILER_MEDIR_PULIDO=1`.
34. **«Empezar» nace en su sitio.** Al aparecer (`conEmpezar`), crece desde ancho 0 anclado a la derecha, su letra entra 120 ms después y da UN latido suave al segundo; Vertical y Horizontal no se mueven.
35. **«Empezar» espera a la cuenta.** Mientras `Sala._contar` no termina (cuentas en `None`), «Empezar» lleva un arco pequeño dentro y no arma; evita armar una carpeta vacía y explica por qué no responde.
36. **El lápiz del nombre invita una vez.** Con el nombre en «Pon el nombre», el lápiz oro de `BarraInicio.qml` gira 8° y vuelve una sola vez al entrar al Inicio (nunca en bucle).
37. **El tipo de evento a la vista.** Un chip en la barra con el icono del tipo detectado (XV, boda, bautizo, graduación, cumpleaños: `perfiles`); al cambiarlo, el icono gira 180° y el texto cruza. Hoy el tipo no se ve en el Inicio.
38. **Nombre sugerido por la carpeta.** Con el nombre vacío, la zona del nombre ofrece en tenue «¿Ana y Luis?» sacado del nombre de la carpeta soltada; un clic lo acepta con cruce de gris a blanco. No pregunta nada (los nombres ya no se piden).
39. **El último video en el Inicio.** Sin carpetas en la sala, una ficha pequeña con la portada del último `EVENTO TERMINADO` («BODA 4 · 3 videos») que con doble clic lo reproduce (`barra_qml.abrir_en_hilo`); entra con fundido y subida.
40. **«Armar solo al soltar», visible.** Si está encendido en el menú del logo (`ch_auto`), un chip «auto» en la barra del Inicio; la persona sabe que soltar va a armar sin preguntar.
41. **Reposo profundo de noche.** Tras 15 min sin ratón Y con la ventana tapada por otra, el mosaico baja a 10 c/s y el astrolabio queda en su cuadro; al volver retoma con fundido de 300 ms. Respeta la decisión actual de `piezas.en_uso` (no frena por foco); se mide CPU y despertares por segundo con `medir_fluidez.py reposo`.
42. **El logo responde.** `b_logo` (menú del logo) se aclara al pasar y se hunde a 0,97 al apretar con su animación propia, pintada en su rectángulo; hoy es un `QPushButton` sin transición y no parece botón.

#### 3. Soltar carpetas, sala de espera y cola

43. **«Suelta aquí» a escala.** `trailer_xv.Hoja` usa 380-640 px y márgenes de 24/32 px fijos: pasarlos a `piezas.px()` para que en 3440×1440 al 150 % no se vea chica; se comprueba con `capturas_web` a 100 % y 150 %.
44. **Lo que pasará, antes de soltar.** Mientras se arrastra, la Hoja dice «Se une a BODA 4» o «Evento nuevo» (lo que decidirá `motor.es_otro_evento`, con `examinar_origen` en un hilo al entrar el arrastre) con su icono; se acaba la sorpresa al soltar.
45. **La cuenta, al instante.** Al entrar el arrastre se leen solo las URL (sin disco) y la Hoja dice «3 carpetas» de inmediato; fotos y videos llegan después desde el hilo.
46. **Un arrastre que no sirve se avisa al arrastrar.** Un .zip, un archivo suelto o un video de plantilla (`rutas.es_video_de_plantilla`) tiñe la Hoja de ámbar con el motivo y el cursor dice «no» antes de soltar.
47. **La ficha avisa si no hay material.** En `piezas.Sala`, una carpeta sin JPG ni videos útiles (`motor.MINIMOS`) queda en ámbar con «sin videos» en su cuenta; adelanta al momento de soltar el aviso «SIN VIDEOS QUE SIRVAN» (nota 6 de `material`).
48. **La copia de USB dentro de su ficha.** Mientras `motor.traer_de_usb` copia, la ficha lleva su barra fina, «43 % · ~2 min» y el icono de memoria; al terminar, check dibujado y «ya puedes quitar la memoria». Hoy se cuenta en la Hoja/`Copia`.
49. **Quitar con deshacer.** Al quitar una ficha con su «×» (`Sala.quitar`), las demás se corren a cerrar el hueco en 220 ms y sale «Quitada · Deshacer» 5 s; como `motor.quitar_carpeta` no borra nada, la pregunta previa sobra.
50. **«+N más» que se abre.** Con más de 4 carpetas (`Sala.MAX`), la ficha «+N más» abre la lista completa con su cuenta y su «×», que entra en cascada; hoy solo cuenta.
51. **Miniaturas en cada ficha.** Tres miniaturas apiladas de lo que trae la carpeta (`miniaturas.varias` en un hilo) que se abren en abanico al pasar el ratón; se reconoce la carpeta sin leer el nombre.
52. **Los números suben al llegar.** Cuando `Sala._contar` devuelve «87 videos», el número cuenta de 0 a 87 en 400 ms (`animacion.contar`) en vez de saltar de «…» a 87.
53. **Pegar la ruta = soltar.** Ctrl+V con una ruta de carpeta en el portapapeles (Explorador › «Copiar como ruta») hace lo mismo que soltarla (`_recibir`), con la Hoja un instante diciendo «Pegado».
54. **La cuenta atrás, visible.** `_cuenta_atras` (mismo evento con material nuevo: arma solo en unos segundos) con un arco que se vacía alrededor del número grande; Espacio = ya, Esc = cancelar. Hoy es texto en la Hoja.
55. **Al encolar se ve adónde va.** Al soltar otro evento mientras arma (`_encolar`), la ficha encoge y vuela hasta el logo, donde queda un «1» con un latido; se sabe que está en la cola (menú del logo › «Cola de eventos»).
56. **La cola se ordena arrastrando.** `_menu_cola` como lista QML con una ficha por evento (videos y minutos de `motor.medir_evento_cola`) que se reordena arrastrando con hueco animado y llama a `motor.adelantar_en_cola`; hoy «Cambiar el orden» es un menú.
57. **La hora de cada evento, viva.** En esa lista, la hora en que estará cada evento se recalcula al reordenar y los dígitos cruzan con fundido; se ve el efecto de mover uno.
58. **El plan antes de armar.** Con el análisis guardado, «Ver plan» en la sala abre un popup con el storyboard por capítulos (`motor.plan_previo`, `herramientas/storyboard.py`); se ve qué entra (`mapa id=que-entra`) sin la página Material, hoy oculta.
59. **Nombres nuevos, a la vista.** Tras `motor.renombrar_material`, la ficha dice «340 archivos con nombre nuevo · Nombres originales» con el enlace a `_restaurar_nombres` (hoy solo en el menú del logo).
60. **Carpeta de un evento ya terminado.** Si lo soltado es de un evento terminado (nota 14 de `soltar`), la ficha lleva la portada del video hecho y «Rearmar» en vez de «Empezar»; la pregunta de rearmar llega con contexto.
61. **Varias a la vez, en cascada desde donde caen.** Al soltar 3 carpetas, las fichas entran una tras otra (60 ms) desde el punto donde se soltó, no desde abajo; se ve la relación entre soltar y aparecer.
62. **La sala vacía invita.** Sin carpetas, `Sala` (hoy se esconde) enseña su ficha punteada «+» sola con «Suelta la carpeta del evento o pulsa Ctrl+O», cuyo borde respira dos veces al entrar al Inicio y luego queda quieto.

#### 4. Horizontal (carrusel) y Vertical (baraja)

63. **El carrusel se arrastra.** En `Trailers.qml`, arrastrar con el ratón mueve `pos` en vivo y al soltar viaja a la más cercana con la inercia del gesto; hoy solo hay clic, flechas, rueda y puntos (el mazo de Plantillas sí se arrastra). Se mide el p95 de Trailers durante el gesto.
64. **Trackpad sin saltos.** El `WheelHandler` usa `angleDelta` y pasa de a una con umbral 100; con trackpad (Mac y Windows de precisión) usar `pixelDelta` para mover `pos` continuo y asentar al soltar.
65. **Soltar en Horizontal con su marco.** El `DropArea` de Trailers.qml no enseña nada al arrastrar (el de Plantillas sí: «Suelta para convertirlo en plantilla»); poner el mismo marco y una pantalla 16:9 fantasma donde caerá la plantilla nueva.
66. **Vista rápida al pasar el ratón.** Sobre la `Pantalla` del centro, mover el ratón de izquierda a derecha recorre 8 cuadros del ejemplo (una tira hecha una vez con `miniaturas` en un hilo), sin reproducir video; se ve la plantilla sin abrir «Ver ejemplo».
67. **«Usar esta plantilla» con sello.** Al pulsarla, «En uso» cae como sello en la nueva (escala 1,3 → 1 en 160 ms) y la que estaba en uso apaga el suyo con fundido; se ve el cambio de dueña.
68. **Puntos que se estiran.** El punto activo del carrusel pasa a pastilla (ancho animado 220 ms) y el anterior se encoge; dice hacia dónde va el viaje.
69. **Las vecinas invitan.** La `Pantalla` vecina (al 60 %) sube su luz de 60 a 72 % y se acerca 6 px al pasar el ratón; el clic ya la trae.
70. **Teclas que faltan en el carrusel.** Enter = «Usar esta plantilla», Espacio = «Ver ejemplo», además de flechas, Inicio y Fin de hoy (`Keys` de Trailers.qml).
71. **Las intros de «Ver más» se mueven al mirarlas.** Cada una de las 10 intros de composición enseña al pasar el ratón sus 5 cuadros (la hoja de `herramientas/hacer_intros_fotos.py --hoja`) como libro animado a 4 c/s; quieta el resto del tiempo.
72. **La música se ve sonar.** El `Chip` de música que suena lleva 3 barras que se mueven y un anillo con lo que lleva oído; se detienen al salir de la pestaña (`activa`).
73. **Volver a la que está en uso.** Un botón pequeño «En uso» junto a los puntos que, si se mira otra, viaja de vuelta con el `viaje` de 520 ms; útil con 7 o más plantillas.
74. **El mazo se baraja al cambiar de categoría.** En `Plantillas.qml`, pasar de Boda a XV años saca las cartas hacia abajo y entra el otro mazo desde arriba en 360 ms; hoy cambia la lista.
75. **Marcar = volar a la bandeja.** Al marcar una plantilla, una copia pequeña de su portada vuela en arco a «EN TU EVENTO» (280 ms) y la fila nueva aparece donde cae; quitarla con «×» hace el viaje de vuelta.
76. **La bandeja se reordena.** Las plantillas en uso se ordenan arrastrando (el orden en que salen los verticales) con hueco animado; hoy el orden es fijo.
77. **«Así corta» se lee con el ratón.** Al pasar por la línea de marcas, la marca bajo el cursor crece y dice su segundo («0:07 corte»); sin luces que crucen.
78. **Soltar un 9:16 con su silueta.** El marco de soltar de Plantillas lleva una carta 9:16 fantasma en el sitio donde quedará; si al soltarlo resulta horizontal (leído en un hilo), la carta se gira y lo dice en ámbar.
79. **El total del vertical, en vivo.** La bandeja cuenta videos y duración; al marcar o quitar, los números cruzan y una barra «render ~N min» (`motor.estimar_render`) crece o encoge; se ve lo que cuesta cada plantilla.
80. **Categoría vacía con invitación.** Si una categoría no tiene plantillas, el mazo enseña una carta punteada «Suelta un video 9:16 de Reels o TikTok» con una flecha que baja una vez; hoy queda vacío.
81. **Teclas del mazo.** Espacio = marcar o desmarcar la del frente, Supr = quitarla de la bandeja, Enter = vista previa; cada una con su animación de siempre.
82. **Captions con muestra.** «Poner captions» enseña sobre la carta del frente una línea de caption de ejemplo que entra con la animación real de esa plantilla (si `trae_captions`).
83. **El resplandor respeta «quieto».** El resplandor de Trailers.qml (capa con `MultiEffect` y blur) se sigue mezclando por `peso`; con «menos movimiento», cambiarlo de golpe y sin capa para ahorrar GPU; se mide el p95 con `TRAILER_QUIETO=1`.
84. **Páginas altas centradas.** En ventanas altas (1146×960, pendiente 4), Horizontal y Vertical se centran en vertical con transición al cambiar de tamaño en vez de quedar pegadas arriba; se comprueba con `capturas_web` a 1146×960 y 1000×900.
85. **Horizontal vacía con su invitación.** Sin plantillas propias, las tarjetas de subir («+t» y «+l») llevan una línea de qué subir («un tráiler tuyo de 1 a 3 min») y su borde punteado respira una vez al entrar.
86. **Recordar dónde se quedó.** Volver a Horizontal o Vertical deja el carrusel o el mazo en la última plantilla mirada durante la sesión (no en la de uso); al abrir el programa, en la de uso.

#### 5. Ajustes

87. **Medidores en 2×2 cuando no caben.** Los 4 `Medidor` van en una `Row` de cuartos fijos; por debajo de ~1100 px de ancho, rejilla 2×2 con su sitio animado (x/y por tiempo, no un `Grid` que re-acomoda); se comprueba con `capturas_web` a 880×580.
88. **La ayuda cruza al cambiar.** Al tocar un interruptor, el texto de la `Ficha` (`textoAyuda`: «Speed Warp: render +47 %…» ↔ «Movimiento fluido sin saltos») cruza en 160 ms en vez de cambiar en seco.
89. **Lo cambiado de fábrica, marcado.** Un punto oro en cada ficha que no está como viene de fábrica y «Volver a lo de fábrica» por grupo (pregunta con `piezas.Popup`); la persona ve de un vistazo qué tocó.
90. **Buscar en Ajustes.** Ctrl+F o un campo arriba: al escribir «ruido» o «4K», las fichas que no coinciden bajan al 25 % y las que sí suben 3 px; Esc limpia. Con 15 fichas ya hace falta.
91. **La caché baja al borrar.** Al «Borrar», el valor del medidor Caché baja de «12,4 GB» a «0 B» siguiendo `d.cache.frac` y su barra se vacía; hoy dice «borrando» hasta el final.
92. **La licencia con su plazo.** El medidor «Licencia» lleva un arco con los días que quedan sin internet (7, `mapa id=licencia`) y pasa a ámbar con menos de 2; se ve antes de que bloquee.
93. **La salida se puede tocar.** El medidor «Salida» (hoy `clicable: false`) abre la elección 1080p/4K con el peso por minuto de cada una (≈ 180 / 580 MB) y mueve el interruptor «4k» con su animación.
94. **Novedades de la versión.** En «Programa», con versión nueva, «Ver novedades» abre un popup con lo nuevo en viñetas que entran en cascada y «Instalar al cerrar».
95. **«Menos movimiento» se demuestra.** Su ficha lleva un punto que se desliza (apagada) o solo se funde (encendida): se ve qué cambia antes de decidir.
96. **El idioma, con reinicio a un clic.** Al pasar a «English» (vale al volver a abrir), la ficha ofrece «Reiniciar ahora» si no hay trabajo; reabre en el mismo sitio y pestaña (`_guardar_sitio`).
97. **Aviso al celular con prueba.** «Probar» manda un aviso por ntfy (`aviso_celular.enviar`, en un hilo) y el botón pasa a check dibujado con «Enviado 12:04»; se sabe que funciona sin esperar un armado.
98. **API · MCP viva.** Con la API encendida, la ficha lleva un punto que late al llegar cada llamada (`api_local`) y «última: estado, hace 3 s»; se ve que Claude u otro programa está conectado.
99. **El equipo, como quinto medidor.** «Equipo: RTX … · 12 GB libres · modo completo» (`equipo.texto`, `rendimiento.py`, leído en un hilo); explica el modo liviano. Hoy está escondido en el menú del logo («Diagnóstico del equipo»).
100. **Ruido de DaVinci como ficha.** «Usar el del clip actual / volver al del programa» (hoy en el menú del logo: `_guardar_ruido_dv`, `_quitar_ruido_dv`) como ficha con el estado actual y su animación de cambio.
101. **«Armar solo al soltar» como ficha.** Junto a los demás interruptores y no solo en el menú del logo: un solo sitio para todo lo que se enciende.
102. **Interruptor con resorte.** La perilla de `Interruptor.qml` llega con un rebote corto (OutBack 1,2 en 220 ms) y la pista cambia con `ColorAnimation`; con «quieto», sin rebote.
103. **Ajustes no salta arriba.** Si la página se desplaza, volver a la pestaña deja el mismo sitio y la llegada de datos (`PaginaQML.sincronizar`, cada 400 ms) nunca la mueve.
104. **Dónde salen los videos.** Una ficha con la ruta de salida («Escritorio › EVENTO TERMINADO …») y «Cambiar…» (`_cambiar_base`, hoy solo en el menú del logo del instalado); la ruta cruza al cambiar.
105. **Iconos que hacen su gesto.** Al encender una ficha, su icono hace un gesto propio una vez (el engrane gira 30°, la onda ondula, el disco da media vuelta); vida sin bucles.
106. **Ajustes entra con lo que importa primero.** La entrada escalonada (`Entrada`, 60+45·i ms) empieza por lo que cambió desde la última visita (licencia por vencer, caché grande, versión nueva) y no siempre por el primer medidor.

#### 6. Popups, avisos y respuesta

107. **Abrir un popup sin fotografiar la ventana.** `piezas.Popup` y `PopupQML.preguntar` hacen `ventana.grab()` (215-330 ms, vigente 27 de `animaciones`) para achicarla /12; usar `fondo_app.jpg` ya desenfocado con su velo, o `grabToImage` de la página QML a 1/12; se mide de clic a primer cuadro del popup (meta < 50 ms).
108. **Un solo sistema de popups.** Pasar lo que aún usa `piezas.Popup` de widgets (`VistaRegistro`, el popup «Cine» lleno, preguntas con `contenido`) a formas de `Popup.qml`: mismo aspecto, mismas curvas, una sola regla de foco y menos código.
109. **Popups apilados en QML.** Hoy, con uno abierto, el segundo cae al de widgets (`PopupQML.abierto`); en QML, el segundo entra encima y el primero retrocede (escala 0,96 y más oscuro) y vuelve al cerrar.
110. **El popup nace de su botón.** La tarjeta de `Popup.qml` crece desde el punto del clic (`transformOrigin` en el control que lo abrió) en sus 260 ms OutQuint y vuelve hacia él al cerrar; con «quieto», solo fundido.
111. **El alto se anima al cambiar de forma.** Cuando un popup pasa de una forma a otra («trailer» → «preparando»), la tarjeta cambia de alto con animación en vez de saltar; se comprueba con `TRAILER_MEDIR_PULIDO=1` que no pide cuadros de más.
112. **Desplazar en vez de encoger.** Si la forma «trailer» con muchas plantillas no cabe (nota 77 de `diseno`), desplazar dentro de la tarjeta con bordes que se desvanecen arriba y abajo en vez de bajar `encaje` hasta lo ilegible.
113. **Clic fuera = cerrar (solo avisos).** En popups «info» sin decisión, clic en el velo cierra como Esc; en preguntas, ese clic hace que la tarjeta dé un rebote corto para decir que hay que elegir.
114. **Tab entre botones.** En `Popup.qml`, Tab y las flechas mueven un anillo de foco entre las pastillas y Enter pulsa la enfocada (hoy Enter = principal siempre).
115. **El error tiembla.** Cuando una acción del popup falla (clave TA- no válida, ntfy sin red), la tarjeta tiembla 6 px dos veces en 240 ms y el campo se tiñe de rojo; con «quieto», solo el color.
116. **La franja de avisos flota.** El `QFrame` «aviso» va en el layout y empuja la página (visto: 140 px); que flote encima, baje en 220 ms y se vaya sola, con un arco del tiempo que le queda que se pausa con el ratón encima.
117. **Avisos repetidos, juntos.** Un aviso igual al anterior (p. ej. el del vigía) no saca otra franja: suma «×3» con un latido del número.
118. **El «dun dun» con su cuenta.** Mientras el aviso de error se repite cada 2 min (`avisos_sonoros.py`), su popup enseña «siguiente aviso en 1:42» con un arco y «Silenciar 30 min».
119. **Un borde que llama sin sonido.** Con un error sin atender, una tira de 2 px en el borde de la ventana (no la ventana entera) late en rojo suave cada 2 s y se apaga al mirar el error.
120. **La notificación lleva a su sitio.** La de «Proyecto terminado» (`_bandeja.showMessage` con portada) conecta `messageClicked` para abrir ese video; con notificaciones nativas de Windows (toast) y de Mac, botones «Ver video» y «Abrir carpeta».
121. **El registro, en QML.** `VistaRegistro` (widgets, con su `_Fundido`) pasa a QML con los filtros en chips animados y la barra `_Etapas` igual; mismas curvas que el resto de la ventana.
122. **El registro abre en el error nuevo.** Con el punto rojo de `b_registro`, abrir el registro lleva directo a ese error y lo marca con un latido (no al principio de la lista).
123. **«Copiado», confirmado.** «Copiar» en «Diagnóstico del equipo» y en el registro pasa a check dibujado con «Copiado» 1,5 s.
124. **La clave TA- se ordena sola.** En el popup de licencia, los guiones se ponen al escribir, la clave queda en bloques y un check aparece cuando el formato es válido (antes de verificarla en línea).
125. **El menú del logo con animación.** El `QMenu` de `_menu_mas` sale sin transición: como mínimo `QApplication.setEffectEnabled(Qt.UI_FadeMenu)`; mejor, un menú QML (motor compartido) con fundido y caída de 6 px.
126. **El menú del logo sin disco en la ventana.** `_menu_mas` hace `os.scandir(rutas.SALIDA)` y `motor.leer_cola()` en el hilo de la ventana; tenerlos leídos de antes en un hilo (al terminar cada armado) para que abra al instante con discos lentos.
127. **Una actualización no interrumpe el armado.** Si llega versión nueva mientras arma, no sale nada (ni franja) hasta el final, donde queda como una línea del resumen; la página del armado no se mueve.
128. **El velo, del color de hoy.** El velo de `piezas.Popup` (`QColor(2, 10, 12, 165)`) es verdoso de la época vieja; igualarlo al negro neutro del diseño y al de `Popup.qml`.
129. **El calendario abre en el mes de las fotos.** El calendario de `Popup.qml` (`cal`) abre en el mes de la fecha de las fotos (EXIF de la carpeta, leído en un hilo) y no en el actual; menos clics.
130. **Popups sin bucle anidado.** `PopupQML.preguntar` espera con `QEventLoop.exec()`; con un aviso abierto horas mientras el armado manda eventos (nota 40 de `animaciones`), pasar a respuesta por señal; se mide: ningún «La ventana se trabó» con un popup abierto 1 h.
131. **Lo que no responde dice por qué.** Un botón desactivado (`Boton.qml` con `activo: false`, «Empezar» sin carpetas) da un temblor de 3 px al tocarlo y una línea breve dice qué falta («suelta una carpeta primero»); hoy solo está al 50 %.
132. **El volumen de los avisos, en la ventana.** Los avisos sonoros van al 30 % fijo; un altavoz en el final con 3 niveles y silencio (animado al cambiar, guardado en QSettings) evita entrar a Windows para bajarlos.

#### 7. El armado visto desde fuera de su página

133. **Mini-ventana del armado.** Al minimizar mientras arma, una ventanita de 320×180 siempre encima (QQuickView con el motor compartido, como `barra_qml._vista_qml`) con el %, el paso y la toma de ahora; doble clic vuelve. Se apaga con un ajuste.
134. **La bandeja del sistema con su arco.** El `_bandeja` que ya existe para las notificaciones lleva el icono con un arco que se llena cada 5 % (dibujado con `icono_app.py`) y un menú «Mostrar · Cancelar… · Abrir carpeta».
135. **Botones en la miniatura de la barra de tareas.** `ThumbBarAddButtons` (ITaskbarList3) en `barra_tareas.py`: «Cancelar» y «Abrir carpeta» bajo la vista previa del icono, sin traer la ventana.
136. **Insignia en el icono.** `QGuiApplication.setBadgeNumber` (Windows y Mac): eventos en cola o videos listos sin mirar; se limpia al ver la página.
137. **El icono parpadea al terminar.** `FlashWindowEx` cuando termina o falla y la ventana no está al frente; para al traerla. Sirve también con el sonido apagado.
138. **Lista de saltos.** Clic derecho en el icono de la barra de tareas: «Eventos anteriores» (los 8 de `_menu_mas`) y «Videos terminados» (ICustomDestinationList); se abren sin pasar por la ventana.
139. **Lo que pasó mientras no mirabas.** Si el armado terminó con la ventana minimizada o tapada, al volver se reproduce una vez el final (sello y tarjetas en cascada) con «Terminó a las 03:12 · 3 videos · 1 aviso»; hoy el final ya pasó sin verse.
140. **El armado a pantalla completa en otro monitor.** F11 lleva la página del armado a pantalla completa en el monitor que se elija, para seguirlo de lejos mientras se usa el otro; Esc vuelve.
141. **El video terminado, dentro.** Doble clic en una tarjeta lista abre el popup «Cine» (el de la vista de plantillas) con el video en vez del reproductor del sistema; Esc vuelve al final.
142. **El registro sin salir del armado.** Ctrl+L abre «Ver lo que va haciendo» como panel lateral que entra en 280 ms sobre la página del armado (que se aquieta debajo con `pausar_debajo`) sin tapar el %.
143. **Las pestañas vuelven en cascada.** Al terminar (`_quitar_reserva`), las pestañas ocultas reaparecen una tras otra (40 ms) con fundido y caída de 6 px y la gota (`GotaPestanas`) llega a «Inicio» al final; hoy vuelven de golpe.
144. **Cancelar y volver sin salto.** Tras cancelar, la página del armado se funde 200 ms y el Inicio entra con su coreografía (mejora 3) en vez de reaparecer de golpe con la sala.
145. **«Editar en DaVinci» mientras abre.** Al final, DaVinci se reabre con ventana (antes iba sin ella, `-nogui`); el botón «Editar en DaVinci» lleva un arco «abriendo…» hasta que DaVinci contesta, en vez de no responder.
146. **El % en el título de la ventana.** `setWindowTitle("62 % · Tráiler automático")` mientras arma (hoy fijo en `TITULO_APP`): se ve en Alt+Tab, en la vista previa de la barra de tareas y en el Dock.

#### 8. Teclado y accesibilidad

147. **Nombres para el lector de pantalla.** `Accessible.name` y `role` en las piezas QML (Boton, la pastilla de BarraInicio, `Ficha` y `Medidor` de Ajustes, `Pantalla` de Trailers, `Portada` de Plantillas): hoy hay 10 en todo el QML; se prueba con Narrador: cada control dice qué es.
148. **Botones de icono con nombre.** `piezas.BotonIcono` (minimizar, maximizar, cerrar, registro) con `setAccessibleName` explícito igual a su ayuda (hoy solo tienen el globo); se prueba con Narrador.
149. **Anillo de foco, solo con teclado.** Un anillo oro de 2 px que entra en 120 ms alrededor del control enfocado al navegar con Tab (no con ratón), común a `Boton.qml`, `Vidrio.qml` y los widgets; hoy no se ve dónde está el foco.
150. **Orden de Tab con sentido.** Inicio: nombre → Vertical → Horizontal → Empezar → fichas de la sala; Ajustes: medidores → fichas por filas (`activeFocusOnTab`, `KeyNavigation`); se recorre entero con Tab.
151. **El foco vuelve a su sitio.** Al cerrar un popup, el foco del teclado vuelve al control que lo abrió (hoy queda en la ventana); se prueba pulsando Tab justo después.
152. **Esc en el armado pregunta.** Esc durante el armado abre «¿Cancelar el armado?» con «Seguir» por defecto; hoy Esc no hace nada en esa página.
153. **F1: los atajos.** Un popup con todos los atajos (Ctrl+1..4, Ctrl+O, Ctrl+Enter, Ctrl+V, Ctrl+L, Ctrl+F, F11, Esc) en dos columnas que entran en cascada; también en el menú del logo.
154. **Ctrl+, abre Ajustes.** La costumbre de Mac y de muchas apps de Windows, además de Ctrl+4.
155. **Letra mínima legible.** `px()` baja con `ESCALA` hasta 0,42: un texto de px(28) queda en 12 px; un `px_letra()` con mínimo de 12-13 px reales para todo texto, comprobado con `capturas_web` a 880×580.
156. **Zonas de clic de 24 px como mínimo.** La «×» de la ficha de la sala es px(30) (13 px a escala 0,42); zona de clic de 24 px aunque el dibujo siga chico; igual para los puntos del carrusel.
157. **No solo color.** Los estados en oro, ámbar, rojo y verde (fichas de la sala, `COLOR_RESULTADO` de `vista_registro`, tarjetas) llevan también forma (check, «!», «×»); se revisa pasando un filtro de daltonismo sobre las capturas.
158. **Letra más grande, en Ajustes.** «Letra: normal · grande» multiplica solo los textos por 1,15 (no la maqueta), animado al cambiar; para 4K al 100 % o poca vista.
159. **Alto contraste de Windows.** Con contraste alto (SPI_GETHIGHCONTRAST, leído junto a `movimiento_reducido`), subir bordes y textos tenues (TENUE #8FA3A8 más claro) y dejar el vidrio opaco.
160. **Menos transparencia.** Seguir el ajuste del sistema («Efectos de transparencia» de Windows, «Reducir transparencia» de Mac): `Vidrio.qml` opaco y el velo del popup sin desenfoque; ayuda a leer y a equipos sin tarjeta.
161. **Avisos que se oyen en el lector.** El avance a pasos grandes y lo importante («Video de 3 min listo») anunciados al lector de pantalla (`Accessible.announce`, Qt 6.8+) sin abrir nada.
162. **Contraste medido.** Una prueba en `herramientas/` lee los colores de `piezas` (TEXTO, TENUE, AZULADO…) y de los QML y avisa si un texto queda por debajo de 4,5:1 sobre su fondo; corre junto con `revisar_compilado.py`.
163. **Pestañas con flechas.** Con el foco en las pestañas, ← y → las recorren llevando la gota (`GotaPestanas`) y Enter entra, como un segmentado del sistema.
164. **Nada solo con el ratón encima.** Lo que hoy aparece solo al pasar el ratón (la «×» de la sala, «doble clic para verlo») tiene camino de teclado: Supr sobre la ficha enfocada, Enter sobre la tarjeta.
165. **El doble clic con alternativa.** Lo que se abre con doble clic (tarjeta lista, `Pantalla`, `Portada`) se abre también con Enter y con un botón pequeño visible, para trackpads donde el doble clic falla.
166. **«Quieto» también en los widgets.** `quieto` ya llega al QML; revisar que lo respeten `GotaPestanas` (280 ms), `animacion.Fundido` de páginas, `Sala` (520 ms) y el cruce del `Astrolabio` (0,32 s); se prueba con `TRAILER_QUIETO=1` y una grabación.

#### 9. Ventana, pantallas, Windows y Mac

167. **Esquinas redondas de Windows 11.** `DwmSetWindowAttribute(DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND)` sobre la ventana sin marco: esquinas como las demás apps sin pintar nada; se ve a simple vista.
168. **La sombra del sistema.** `DwmExtendFrameIntoClientArea` con margen de 1 px para que la ventana sin marco lleve la sombra de Windows (hoy se funde con lo de detrás, p. ej. DaVinci); sin costo en la ventana.
169. **Snap Layouts.** Contestar `HTMAXBUTTON` a `WM_NCHITTEST` (con `nativeEvent`) sobre el botón de maximizar dibujado: al pasar el ratón sale el menú de distribuciones de Windows 11.
170. **Animaciones nativas de minimizar y maximizar.** Dejar `WS_CAPTION | WS_THICKFRAME` y devolver 0 en `WM_NCCALCSIZE` (sigue sin marco a la vista): vuelven la animación del sistema, Aero Snap al arrastrar a los bordes y Win+flechas; `BordeVentana` sobraría.
171. **La zona de arrastre a escala.** `mousePressEvent`/`mouseDoubleClickEvent` usan `y < 90` px fijos: a escala 0,42 eso cae dentro de la página; usar el alto real de la barra (`barra.geometry()`); se prueba a 880×580.
172. **Cambiar de monitor sin salto.** Al pasar entre la pantalla de 3440×1440 al 150 % y la de 2400×1350 (`screenChanged`), `_escalar` hace el cambio con un fundido corto en vez de rehacer a la vista; se comprueba grabando el paso.
173. **El ritmo de cada pantalla.** `CUADRO_MS` = 16 y QML a 62,5 c/s contra 59,94 Hz (vigente 14 de `animaciones`, abierto): leer `QScreen.refreshRate()` y animar a ese ritmo (16,68 ms a 59,94 Hz; 8,3 ms a 120 Hz) en widgets y QML; se mide el vaivén de intervalos con `medir_fluidez.py` (mejora 198).
174. **El sitio guardado tiene que existir.** `_restaurar_sitio` comprueba que el monitor de la última vez sigue conectado (`QGuiApplication.screens()`); si no, centra en el principal. Evita abrir fuera de la vista con el segundo monitor desconectado.
175. **Tamaño mínimo.** `setMinimumSize` en el más chico probado (880×580) para que ninguna página se rompa; al llegar al tope, la ventana deja de encoger sin parpadeo.
176. **Estirar sin rehacer a cada píxel.** Mientras se arrastra el borde, las páginas QML se escalan con `transform` (barato) y solo al soltar corren `reescalar`/`encajar`; se mide con una fase «redimensionar» en `medir_fluidez.py`.
177. **La esquina de estirar se ve.** `BordeVentana` es invisible; en la esquina inferior derecha, al pasar el ratón, tres rayitas de agarre se funden en 120 ms para saber que se puede estirar.
178. **Mac: los botones a la izquierda.** En Mac, cerrar, minimizar y maximizar arriba a la izquierda con sus tres colores (o los del sistema con `Qt.ExpandedClientAreaHint`, Qt 6.9+) y el registro a la derecha; hoy la ventana de Mac copia la de Windows.
179. **Mac: el menú de la app.** Un `QMenuBar` con roles (`PreferencesRole` → Ajustes, `AboutRole`, `QuitRole`) para que la barra de menús de macOS no quede vacía y ⌘, y ⌘Q funcionen como en toda app.
180. **Mac: ⌘W esconde durante el armado.** Cerrar la ventana mientras arma la esconde y el Dock sigue con su insignia (mejora 136); clic en el Dock la trae.
181. **Mac: «Reducir movimiento» del sistema.** `movimiento_reducido()` lee SPI_GETCLIENTAREAANIMATION de Windows; en Mac, leer `accessibilityDisplayShouldReduceMotion` (por objc al abrir, en un hilo) para poner `quieto`.
182. **Mac: los atajos con ⌘.** En los textos de la interfaz (guía de atajos, «o pulsa Ctrl+O»), escribir ⌘ en vez de Ctrl en Mac; Qt ya cambia la tecla, pero el texto no.
183. **Retina de verdad.** Los iconos de `piezas.icono`/`icono_imagen` y las miniaturas se piden al `devicePixelRatio` de la pantalla (2 en Retina, 1,5 al 150 %); se comprueba con capturas a DPR 2: bordes nítidos.
184. **Mac: tapada = no vista.** `piezas.en_uso` mira visible y no minimizada; en Mac, una ventana tapada por completo (`occlusionState` de NSWindow) también cuenta como no vista para pausar mosaico y astrolabio.
185. **Mac: doble clic en la barra como el sistema.** Doble clic en la barra hace lo que diga macOS (minimizar o «zoom», AppleActionOnDoubleClick), no siempre maximizar como `mouseDoubleClickEvent`.
186. **El filo dice si tiene el foco.** Un filo de 1 px en el borde, más claro con foco y más tenue sin él (como las ventanas del sistema), con transición de 200 ms; con DaVinci al lado se sabe cuál está activa.

#### 10. Sistema de diseño y medir la fluidez

187. **Un Tema.qml único.** Un `pragma Singleton` (con su `qmldir`) con colores (ORO, TEXTO, TENUE, ÁMBAR, ROJO), duraciones (rápida 140, base 260, larga 520) y curvas; hoy hay 315 «duration: número» en 11 QML. Se mide con Grep: 0 fuera de Tema.
188. **Un JSON de diseño para Python y QML.** `config/diseno.json` con los tokens que leen `piezas` (ORO, TENUE…) y `Tema.qml`; cambiar el oro en un sitio lo cambia en widgets y QML a la vez.
189. **Tarjeta.qml al día.** `Tarjeta.qml` sigue con el degradado verde azulado (20, 44, 50) de la 1.7, cuando el diseño ya es negro neutro y oro; igualarla, o quitarla si ya no se usa.
190. **Las reglas de QML, revisadas solas.** Sumar a `herramientas/revisar_compilado.py` (que ya tiene `qml_nombres_repetidos`): animaciones infinitas sin `running` ligado a `activa`/`vivo`, `to: parent.width` (vigente 11), `Behavior on width/height` dentro de Row/Column (vigente 17) y duraciones fuera de Tema; el compilado falla si aparecen.
191. **Despertares por segundo en reposo.** Contar en `medir_fluidez.py reposo` cuántos temporizadores disparan por segundo con todo quieto (hoy, al menos `t_latido` a 90 ms, `Cielo._reloj` a 50 ms y tres `PaginaQML` a 400 ms); meta < 15 por segundo con la ventana detrás.
192. **El latido de la pastilla escondida, parado.** `Ventana._latir_estado` deja `t_latido` a 90 ms para siempre aunque `b_log` no se ve desde la 1.9.33; pararlo mientras está escondida: 11 despertares por segundo menos, todo el día.
193. **Páginas QML por aviso, no por sondeo.** `PaginaQML.sincronizar` lee y pasa a JSON toda `d` cada 400 ms; que la Ventana avise (una señal `cambio`) cuando algo cambia y dejar el sondeo a 2 s como red; se mide CPU en reposo y el retraso de un clic hasta verse (hoy 0-400 ms).
194. **Fase «popups» en medir_fluidez.** Abrir y cerrar 10 veces cada forma de `Popup.qml` (trailer, nombre, videos, portadas, preparando) y un `piezas.Popup`, anotando clic → primer cuadro y congelones; hoy el recorrido abre unos pocos.
195. **Fase «soltar».** Simular soltar 3 carpetas (como `probar_arrastre.py`) y medir la Hoja, la Sala y sus cuentas: ningún congelón > 50 ms en el hilo de la ventana.
196. **Fase «ajustes».** Tocar cada interruptor y cada medidor clicable y medir clic → interruptor movido y los `encajar` que dispara; detecta saltos de alto.
197. **La fluidez de cada versión, guardada.** `medir_fluidez.py` guarda su resumen (p95 por pieza, congelones, CPU por fase) con la versión de `version.txt` en un CSV de `PROGRAMA/datos`; si una pieza sube más de un 15 % contra la versión anterior, lo dice.
198. **El vaivén, no solo el p95.** Medir la desviación entre cuadros de cada pieza QML: el p95 de 17 ms no ve el tirón regular de 62,5 c/s contra 59,94 Hz; con esto se ve si la mejora 173 lo arregla.
199. **Ver lo que repinta.** `TRAILER_VER_REPINTADO=1` dibuja sobre cada zona que se repinta un borde de color que se apaga (lo que ya cuenta `_Pinta` en `medir_fluidez.py`), para ver en vivo qué pieza pinta de más.
200. **Capturas que se comparan solas.** `capturas_web/capturar.py` a 5 tamaños (880×580, 1146×960, 1366×728, 1920×1080, 2293×960) y 2 escalas por versión, comparadas con la anterior por zonas; lo que cambió sin querer sale marcado en una hoja.

## B. Rendimiento (201-400)

#### Arranque y fluidez de la ventana

201. **Caché de QML calentada al instalar.** El instalador (`/silencioso`) abre una vez la ventana oculta para que Qt deje compilados los `.qmlc` de `interfaz/qml/`; hoy el primer arranque tras cada versión los compila al vuelo. Medir con `TRAILER_TIEMPOS` el primer arranque después de instalar, antes y después.
202. **Módulos sin docstrings en el .exe.** `optimize=2` en el `Analysis` de `compilar/windows/trailer.spec` (los docstrings de este código son largos), tras comprobar que nada lee `__doc__` (descripciones del MCP, argparse); si algo lo lee, `optimize=1`. Medir el tamaño de `TrailerAutomatico.pkg` y el total de `-X importtime`.
203. **Páginas QML incubadas por trozos.** Las páginas que hoy se crean de golpe (`PRIMERA_QML_MS` 4000, `PASO_QML_MS` 350) pasan a `Loader { asynchronous: true }` para que Qt las arme en tramos de pocos ms (hoy `asynchronous` solo está en las imágenes); apunta al peor congelón que queda (0,35-0,42 s, nota 13 de `arranque`). Medir con `medir_fluidez.py`.
204. **Página de armado creada antes de «Empezar».** Construir oculta la página del armado (el mosaico) al soltar el material o en el arranque diferido, no al empezar: quita el cuadro de ~460 ms de `pendientes` 51. Medir el primer cuadro de «trabajo entra».
205. **Popups ya compilados.** `piezas.Popup` (para `_popup` y `_si`) con su componente QML compilado en el arranque diferido y una instancia oculta que se reutiliza; el primer popup de cada sesión hoy paga la compilación. Medir ms del primer popup frente al segundo.
206. **Avance del armado agrupado.** `trabajo_aparte.Padre.recibir` junta lo que llega seguido y entrega a la ventana el último avance cada 100 ms y las líneas del registro en lote; menos señales y repintados en los picos de mensajes. Medir cuadros > 20 ms con `medir_fluidez.py trabajo`.
207. **Las páginas que no se ven no reciben el avance.** Las propiedades de avance, miniaturas y veredictos se enlazan solo a la página visible; las ocultas se ponen al día al mostrarse, en vez de reevaluar sus enlaces con cada mensaje del armado. Medir el procesador de la ventana durante un armado con la página de Ajustes delante.
208. **Cielo pintado a media resolución.** `Cielo._pintar_fondo` (lo único que repinta todo) dibuja en un QImage de la mitad de ancho y alto y se escala al pintar: cuatro veces menos píxeles. Medir ms por cuadro del cielo y comparar capturas con `capturas_web`.
209. **Cielo sin repintar a cada píxel al cambiar el tamaño.** Mientras se arrastra el borde de la ventana sin marco, el cielo se pinta a 30 c/s en calidad baja y en alta al soltar. Medir con `medir_fluidez.py` un redimensionado de 3 s.
210. **Bucle del astrolabio decodificado una vez.** `animacion.Pelicula` vuelve a decodificar y escalar con ffmpeg el mismo video en cada vuelta; guardar la primera vuelta ya escalada (comprimida con LZ4 o como .raw en `DATOS/cache`) y repetir desde ahí. Medir el procesador de ffmpeg con el Inicio a la vista (debería quedar en ~0).
211. **Línea del día con su fondo guardado.** `LineaDia._pintar` dibuja todas las tomas en cada repintado; lo quieto va a un QPixmap y encima se repinta solo el cursor, la selección y lo que se arrastra. Medir ms por repintado moviendo el ratón sobre la línea de la boda 14-nov (885 archivos).
212. **Backend de dibujo de Qt medido.** Probar `QSG_RHI_BACKEND=d3d11` contra `d3d12` y `QSG_RENDER_LOOP=threaded` contra `basic` con `medir_fluidez.py` (c/s y cuadros largos) en esta RTX y en una integrada, y dejar fijo el que gane antes de `QApplication`.
213. **Auditoría de capas y sobrepintado.** Recorrer cada página con `QSG_VISUALIZE=overdraw` y `batches` y quitar `layer.enabled`, `OpacityMask` o sombras sobre superficies grandes (el equivalente QML del `QGraphicsOpacityEffect` grande que ya se prohíbe). Medir lotes y ms de tarjeta por cuadro.
214. **Listas de QML con modelo propio.** «Qué entra», la Sala y la cola pasan de listas de Python enteras (copiadas a QML en cada cambio) a un `QAbstractListModel` que avisa solo de las filas cambiadas. Medir ms de cada actualización con 885 tomas.
215. **Estado guardado fuera del hilo de la ventana.** Cuando la ventana llama a `motor.guardar_estado` (cada interruptor de Ajustes, cada carpeta), la escritura va a un hilo con 300-500 ms de espera que junta varios cambios en una; ya se vio una escritura parar la ventana 0,55-0,69 s con el disco ocupado (`mapa id=registro`). Medir con `registro.vigilar_ventana`.
216. **Un resumen chico de material.json para la ventana.** El análisis deja junto a `material.json` (7,8 MB) un resumen de decenas de KB (conteos, momentos, veredictos, rutas de miniatura) que leen la Sala, «Qué entra» y la Línea del día en vez del grande (`analizar_material.leer_ultimo`). Medir lectura y `json.loads` al abrir.
217. **Registro revisado desde donde se quedó.** `Ventana._revisar_registro` relee y analiza `registro.log` entero al abrir (`registro.errores_y_avisos`); aunque vaya en hilo, le quita el GIL a la ventana en sus primeros segundos. Guardar la posición del archivo junto a `registro_visto` y leer solo lo nuevo. Medir con `medir_fluidez.py` con un registro de varios MB.
218. **Lo pesado de Python fuera del proceso de la ventana.** Los hilos de la ventana (fotos de la Sala, miniaturas, revisar material) comparten el GIL con ella; los que pasan de 50 ms seguidos de Python puro van a `trabajo_aparte` como ya va «Qué entra». Medir con `medir_fluidez.py` los cuadros largos al soltar material.
219. **Chequeo de arranque con memoria.** `motor.chequeo` guarda su resultado con la huella de lo que mira (fecha y tamaño de ffmpeg, de DaVinci, de los modelos) y en la siguiente apertura repite solo lo que cambió, sin lanzar `ffmpeg -version` ni parecidos. Medir segundos hasta «chequeo listo».
220. **Licencia sin esperar la red al empezar.** `licencia.exigir` usa lo verificado de fondo al abrir y solo vuelve a preguntar al servidor si caducó; el armado nunca espera un tiempo de red. Medir el tiempo entre «Empezar» y la primera línea del armado, con y sin internet.
221. **Cola de eventos medida en hilo y con memoria.** `motor.medir_evento_cola` (videos y GB) recorre las carpetas de cada evento al abrir el menú del logo; hacerlo al encolar, en hilo, y guardarlo con la huella de la carpeta. Medir la apertura del menú con 3 eventos en una USB.
222. **Soltar sin leer el EXIF de todo.** `examinar_origen` y `_fecha_rapida` deciden si lo soltado es de otro día leyendo cada archivo; basta una muestra repartida de 30 (todos si hay menos) y el resto al analizar. Medir el tiempo entre soltar 900 archivos de una USB y ver la ficha en la Sala.
223. **Reloj de 1 ms solo mientras algo se anima.** `timeBeginPeriod(1)` queda puesto toda la sesión; pedirlo al empezar una animación visible y soltarlo con la ventana quieta, minimizada o con batería. Medir el procesador de la ventana en reposo y el gasto de batería por hora en una laptop.

#### Análisis del material: lectura, ffmpeg y procesador

224. **Temblor sin decodificar los cuadros B.** En `analizar_material._medir_video`, para videos de 30 c/s o más, `-skip_frame noref` (o `bidir`): con GOP IBBP quedan ~10 c/s, justo `FPS_TEMBLOR`, y el decodificador hace un tercio del trabajo. Comparar temblor y nitidez de 20 tomas (±5 %) y medir segundos por toma.
225. **Gris a 10 c/s y color a 2 c/s desde ffmpeg.** `_medir_video` recibe RGB de todos los cuadros y pasa el bloque entero a float32; con `split` + `select='not(mod(n,5))'` ffmpeg da gris para el temblor y color solo para el cuadro de cada 0,5 s que va a calidad: un tercio de bytes por el tubo y sin convertir todo el bloque. Medir procesador por toma con la boda 14-nov.
226. **Un solo audio por toma para todos los que escuchan.** El audio de cada video se decodifica aparte para `_medir_video` (8 kHz), Whisper (`motor_whisper`, 16 kHz), el oído y la sincronización; que `_medir_video` saque además, en la misma pasada, un PCM de 16 kHz a `DATOS/cache/audio` (y 48 kHz solo si CLAP lo pide) que lean los demás (el de 8 kHz sale de él), y borrarlo al acabar el análisis. Contar ffmpeg lanzados y minutos de audio decodificados por evento.
227. **Ficha del video sin ffprobe.** `_info_video` lanza un ffprobe por video (885 archivos en la boda 14-nov); en MP4/MOV leer del `moov` en Python duración, c/s, tamaño, rotación, fecha, códec y pista de timecode (como ya hace `rendimiento._video_dificil` con avcC/hvcC) y dejar ffprobe para lo que no se entienda. Medir el listado desde cero (cada proceso cuesta 80-150 ms en Windows con antivirus).
228. **Los archivos livianos que ya trae la cámara.** Las GoPro dejan `.LRV`, los DJI `.LRF` y las Sony su proxy en `SUB`: si están junto al original, temblor, cuadros para la IA y caras salen de ellos (mismo tiempo y encuadre) y el original queda para DaVinci. No es la 61 de las 100: aquí no se hace ningún proxy. Medir el análisis desde cero de la boda de Jutiapa (GoPro 5,3K HEVC).
229. **Cuadros crudos en vez de JPEG por el tubo.** `ia_tomas._cuadros` y `cuadros_tramo` piden a ffmpeg MJPEG (`-q:v 4`) y PIL lo descomprime; con `-f rawvideo -pix_fmt rgb24` y tamaño fijo (`scale`+`pad`) se leen con `np.frombuffer` sin comprimir ni descomprimir. Medir procesador por toma en la IA de las tomas.
230. **Cuadros al motor sin base64.** `motor_clip` recibe las imágenes como JPEG en base64 dentro de JSON (`b64decode` + `Image.open` por cuadro); pasar los arreglos por `multiprocessing.shared_memory` o un cuerpo `.npy`, o que el motor lea el video con la ruta. Medir ms por lote entre pedir y tener la respuesta.
231. **Decodificador de JPEG más rápido.** Para las fotos, libjpeg-turbo directo (PyTurboJPEG, con escalado DCT a 1/2-1/8) en vez de `Image.draft` + `convert`; suele ir 2-3 veces más rápido. Medir con las 608 fotos de la boda 27-nov los segundos de `_info_foto` y de `caras` en fotos.
232. **Cada foto JPG decodificada una vez por pasada.** Una misma foto se abre por separado en `_info_foto` (320 px), `_exif_toma`, `caras._imagenes` (1600 px), `gestos` y `florence`; una caché por proceso con la foto a 1600 px (y lo más chico sacado de ella) durante la pasada. Es la 10 de las 100 llevada a las fotos. Medir aperturas por foto y segundos de fotos.
233. **Caras de videos largos 4K con la tarjeta.** `caras` lee los cuadros clave de todo el video con el procesador («el freno es leer el video», nota 22); en tomas 4K de más de 2 min, `-hwaccel cuda -skip_frame nokey` (el arranque de cuda solo pesa en los de un cuadro). Medir segundos de caras en las tomas largas de la boda 14-nov.
234. **Los largos primero.** Ordenar la fila de `_medir_video`, caras y ruido por duración, de mayor a menor: hoy un video de 20 min que entra al final corre solo con los demás hilos libres. Medir los minutos finales con un solo trabajo vivo.
235. **Un video largo medido en trozos.** Una toma de ceremonia de 30-60 min se parte en 2-4 tramos (`-ss`/`-t`) medidos a la vez en `_medir_video` y las series se juntan. Medir con la ceremonia más larga de la boda 14-nov.
236. **Lectura adelantada en disco lento.** Con `rendimiento.disco_lento` (HDD, USB, red), un hilo lee el siguiente video de la fila en bloques de 8 MB sin decodificarlo, para que esté en la caché de Windows cuando ffmpeg llegue. Medir MB/s y minutos del análisis desde un disco USB.
237. **Hilos fijos en los ffmpeg que no los tienen.** Como ya hace `_medir_video` (`-threads 4 -filter_threads 1`), poner 2-4 hilos en `ia_tomas._cuadros`, `cuadros_tramo`, `orientacion`, `acciones._ffmpeg` y las hojas de contacto; con 6 a la vez en 28 hilos se pisan. Medir procesador medio y minutos del análisis (nota 36: 33 % de media con picos de 100 %).
238. **OpenCV y BLAS con un hilo dentro de cada hilo de trabajo.** `cv2.setNumThreads` y los hilos de BLAS solo se limitan en el modo liviano (`rendimiento.aplicar`); en el normal, cada hilo de caras o fotos abre los suyos. Fijarlos a 1 dentro de los `ThreadPoolExecutor` del análisis. Medir segundos de caras y de fotos.
239. **Un presupuesto de hilos para todo el análisis.** Caras (9), MediaPipe (4), fotos (4-16) y ruido piden hilos cada uno con `a_la_vez`; un semáforo común de `fuerza()` hilos reparte entre las etapas vivas. Medir procesador, minutos y avisos de cortesía en el análisis desde cero.
240. **Dron a menos cuadros.** Las tomas de dron (ya estabilizadas por el gimbal, y las más pesadas: 4K-5,3K) miden temblor a 2-5 c/s en vez de 10. Comprobar que «aérea sin despegue» y «movida» salen igual en las DRON de la boda 14-nov y medir segundos por toma.
241. **Trípode a menos cuadros.** Si los primeros 10 s de una toma dan movimiento casi nulo, el resto se mide a 2 c/s y vuelve a 10 en cuanto aparece movimiento. Medir en las tomas de ceremonia en trípode y comparar el veredicto.
242. **Toma negra entera fuera antes de la IA.** Un video que `_tramos_negros` da negro de principio a fin (tapa puesta, bolsillo) no pasa por Gemma, CLIP, caras ni Whisper, como ya pasa con los de menos de 0,5 s. Contar cuántas hay en los eventos guardados y los segundos que se ahorran.
243. **Cuadros de la vista en el cuadro clave más cercano.** `vision_ia._cuadro` busca el segundo exacto y decodifica desde el cuadro clave anterior (decenas de cuadros en 4K HEVC); si el índice de cuadros clave del `moov` (`stss`) tiene uno a ≤ 0,5 s, pedir ese con `-noaccurate_seek` y guardar su tiempo real. Medir ms por cuadro de la vista temprana.
244. **Sincronización por audio con FFT.** `_cruce` usa `np.correlate(..., "full")`, que crece con el producto de los largos; `scipy.signal.correlate(method="fft")` da lo mismo en mucho menos con cámaras de una hora. Medir `_sincronizar_por_audio` con las cámaras de la boda 14-nov y comparar los desfases.
245. **Al unir una carpeta, sincronizar solo lo nuevo.** Cuando se suelta otra carpeta al evento, `clasificar` compara por audio solo las cámaras nuevas contra las que ya estaban, no todos los pares otra vez. Medir el reanálisis tras unir una carpeta de celular.
246. **Listado en una sola pasada.** `listar`, `huella`, `no_compatibles` y `revisar_material` recorren las mismas carpetas; un recorrido con `os.scandir` (en Windows trae tamaño y fecha sin un stat por archivo) compartido durante el trabajo. Medir en USB y en red.
247. **Fichas por carpeta y archivo de eventos al final de la pasada.** `_guardar_fichas` (una por carpeta) y `_guardar_archivo` (la tercera copia) se escriben al cerrar cada pasada y no en cada punto de guardado; `material.json` sigue guardándose como hoy. Medir MB escritos y segundos por análisis.
248. **Metadatos visibles fuera del camino del armado.** `_metadatos_visibles` (la escritura dentro de cada archivo; 194 s callados una vez, nota 16 de `analisis-seguro`) pasa al final del trabajo, tras el render, con los tamaños migrados como hoy (`_pasar_tamanos`). Probar antes que DaVinci no marca nada sin conexión; medir el armado.
249. **ffmpeg nuevo medido.** Comparar el ffmpeg del programa con uno 8.x (HEVC y H.264 de 10 bits por procesador y por la tarjeta) en `_medir_video` de 20 tomas 4K. Medir segundos por toma; si gana más de un 15 %, cambiarlo al compilar.

#### IAs locales en la tarjeta

250. **Memoria de contexto de Gemma en 8 bits.** En `servidor_llama._cargar`, `-fa on -ctk q8_0 -ctv q8_0`: la memoria de las casillas (hoy 8192 × 4 en 16 bits) baja a la mitad y deja sitio para más preguntas a la vez o para el oído. Medir con `banco_ia.py` (respuestas iguales) y la memoria de video del proceso.
251. **Casillas y preguntas según lo que se pregunta.** `CTX` 8192 y `PARALELO` 4 son fijos; el cuadro por cuadro necesita ~1100 casillas y la toma entera ~5600. Dos arranques de llama-server: cuadros (2048 × 8-12, según la memoria libre) y toma entera (8192 × 4). Medir cuadros por segundo en `banco_ia.py`.
252. **Micro-lote del prefill.** Leer la pregunta es lo caro (1088 casillas por cuadro); probar `-ub 512/1024/2048` junto al `-b` que ya existe (`TRAILER_LLAMA_LOTE`). Medir `t_leer` de `_cuenta` por cuadro.
253. **Imagen ya del tamaño del proyector.** `vision_ia._foto` manda una JPEG «chica» que llama.cpp vuelve a escalar a la rejilla de 280 casillas; mandarla ya del tamaño exacto que usa el proyector de la 12B. Medir ms por imagen en `llama.log` y bytes por pedido.
254. **Gramática medida.** Gemma tiene un vocabulario de 262 mil palabras y la gramática JSON (`GRAMATICA`) revisa candidatas en cada paso; medir `t_escribir` con `TRAILER_LLAMA_GRAMATICA=0` y validación propia (reintento si el JSON sale mal). Si gana más de un 10 % y el JSON sale bien en el 99 %, apagarla.
255. **Cadena de muestreo mínima.** Con temperatura 0, mandar en el cuerpo `top_k: 1` y `samplers: ["top_k"]` para que llama.cpp no ordene ni penalice candidatas que nunca se eligen. Medir `t_escribir` por palabra en `banco_ia.py`.
256. **JSON sin espacios ni saltos.** La gramática admite espacios y saltos de línea entre campos, y cada uno es una palabra escrita; una gramática compacta los quita. No son las claves cortas (que no ganaron). Medir palabras por respuesta y segundos por cuadro.
257. **Carga sin mmap medida.** Probar `--no-mmap` en llama-server: en Windows, leer el .gguf de 7,7 GB de un tirón suele cargar antes y no deja la copia en RAM. Medir la carga (hoy 3-10 s; más con el disco frío) y la RAM del proceso.
258. **Precisión del proyector de imagen.** Comprobar que el `mmproj` de la 12B es f16 (no f32 ni bf16) y medir la imagen con él en f16 y en q8_0. Medir ms por imagen en `llama.log` y respuestas con `banco_ia.py`.
259. **llama-server con pocos hilos de procesador.** Con `-ngl 999` todo va en la tarjeta y los hilos del procesador solo eligen palabras; `-t 2 -tb 2` deja los núcleos a MediaPipe, caras y fotos, que corren a la vez (`_VistaTemprana`). Medir el procesador de llama-server y los minutos del análisis.
260. **Duplicados exactos no se miran dos veces.** El mismo video en dos carpetas o renombrado (misma `motor._huella_rapida`: tamaño, primer y último trozo) toma lo que la IA ya dijo del otro en vez de volver a mirarlo. Contar duplicados en los eventos guardados y segundos de Gemma ahorrados.
261. **Whisper por lotes dentro de cada toma.** `motor_whisper` transcribe trozo a trozo; `BatchedInferencePipeline` de faster-whisper (lotes de 8-16, con `word_timestamps`) suele ir 3-4 veces más rápido en tomas largas. No es la 48 de las 100 (varias tomas por carga). Medir con las 15 tomas con más voz y comparar el texto.
262. **Whisper en int8_float16 si rinde igual.** Con 16 GB va en float16 (~1,6 GB); medir `int8_float16` (la mitad de memoria) en la RTX 50 con las mismas 15 tomas: si texto y velocidad no cambian, usarlo siempre y dejar ~0,8 GB más a Gemma.
263. **Florence-2 con búsqueda simple.** `motor_clip` genera con `num_beams=3`; con 1 suele ir 2-3 veces más rápido. Medir con 50 fotos que las etiquetas útiles (momento, detalle) salen iguales.
264. **El oído en media precisión.** AST y CLAP corren en float32; con `torch.autocast` en float16 en la tarjeta. Medir minutos del oído y que las 3 etiquetas principales de cada ventana coincidan.
265. **El oído con ventanas de varias tomas juntas.** Las tomas cortas mandan pocas ventanas de 8 s cada una; juntar ventanas de varias tomas en lotes de 32 por pasada. Medir minutos del oído en la boda 14-nov (muchas tomas de menos de 30 s).
266. **TF32 en los procesos de torch.** `torch.backends.cuda.matmul.allow_tf32 = True` y `set_float32_matmul_precision("high")` en `motor_clip` y el oído para lo que siga en float32 (X-CLIP, cabezas). Medir segundos por lote y comparar huellas (coseno ≥ 0,999).
267. **CLIP con grafo CUDA.** Como con Gemma (`servidor_gemma._Grafo`), grabar el paso de CLIP/SigLIP para lotes de forma fija en `motor_clip`; con un modelo chico, lanzar los núcleos pesa más que calcular. Medir cuadros por segundo de huellas.
268. **¿Hacen falta CLIP y SigLIP los dos?** Cada cuadro pasa por los dos; medir si SigLIP 2 sola da los mismos momentos clave y la misma nota de belleza (cabeza LAION reentrenada sobre ella) en los 5.743 cuadros con huella. Si coincide en el 95 %, una pasada por cuadro en vez de dos.
269. **Textos de CLIP guardados.** Las huellas de las frases de los momentos clave (`ia_tomas`) se calculan al cargar el motor; guardarlas en disco por modelo y frase. Medir segundos de arranque de `motor_clip`.
270. **Grafos ONNX optimizados guardados.** `rendimiento.sesion_onnx` optimiza cada modelo (caras, emoción, TransNetV2, recorte) al crear la sesión; guardar el resultado con `optimized_model_filepath` por equipo y versión. Medir segundos de crear cada sesión.
271. **Decisión de DirectML guardada.** `sesion_onnx` mide en cada proceso si DirectML gana al procesador (`_tiempo_run`: dos sesiones y varias pasadas); guardar la decisión por modelo y tarjeta en `DATOS`. Medir segundos de arranque de caras y emoción.
272. **Emoción de todas las caras de una toma en una pasada.** `ia_tomas` corre HSEmotion por cuadro; juntar los recortes de toda la toma en un `run()`: con DirectML en una sola fila (`_FILA_DML`), cada pasada cuenta. Medir pasadas y segundos de emoción por toma.
273. **Caras reconocidas por lotes.** SFace/ArcFace sacan la huella de cara en cara; juntar las caras de varias fotos o cuadros en un `run()` con lote. Medir segundos de `caras.reconocer` con las 608 fotos de la boda 27-nov.
274. **YuNet primero a tamaño chico.** `caras` detecta en la foto a 1600 px; detectar a 640-960 y solo a tamaño completo si no sale ninguna cara del tamaño que cuenta. Medir caras halladas y segundos en 608 fotos.
275. **Huella de cara solo de las que cuentan.** Las caras más chicas que `CARA_VISTA` no deciden ni la festejada ni la mirada: no sacarles la huella. Medir huellas por foto y segundos.
276. **Lo chico de ONNX al procesador cuando la fila de DirectML espera.** Medir cuánto espera cada `run()` en `_FILA_DML`; si pasa de lo que tarda en el procesador, ese pedido va al procesador. Medir la espera media y los minutos de caras y emoción.
277. **CUDA para los ONNX del programa con NVIDIA.** Medir `CUDAExecutionProvider` contra DirectML en TransNetV2, caras y recorte (el motor de IA ya trae cuDNN); con CUDA no hace falta la fila única (`_FILA_DML`) que evita la caída de DirectML. Medir minutos y caídas en el análisis desde cero.
278. **CLIP y SigLIP con TensorRT.** Con el ONNX que ya se exporta (`motor_clip._onnx`), medir TensorRT en NVIDIA con su motor guardado por equipo; son ~1 GB de bajada (preguntar antes). Medir cuadros por segundo de huellas y coseno contra torch.
279. **Modelos ONNX en media precisión.** Convertir a float16 los ONNX de caras, emoción y TransNetV2 para la tarjeta (CLIP en int8 ya falló con coseno 0,82; float16 suele dar ≥ 0,999). Medir coseno de las huellas de cara y segundos.
280. **Videos a la vez según el decodificador medido.** Hoy van 6 videos a la vez «porque manda el decodificador»; leer su uso real con NVML (`nvmlDeviceGetDecoderUtilization`) y subir o bajar la cuenta según la tarjeta. Medir minutos de `_medir_video` en esta RTX y en una de 6 GB.
281. **Sin desborde callado a la RAM.** Con la tarjeta llena, el controlador de NVIDIA pasa memoria a la RAM y la IA va a ~4 s por cuadro; avisar en el chequeo si «CUDA - Sysmem Fallback Policy» no está en «Prefer No Sysmem Fallback» para llama-server y el Python de la IA (lo cambia la persona en el panel de NVIDIA). Medir segundos por cuadro con la tarjeta casi llena, antes y después.
282. **Modelos leídos del disco antes de su turno.** Mientras Gemma mira, leer de corrido los archivos de Whisper, Florence y CLIP para que estén en la caché de Windows cuando toque cargarlos. Medir la carga de cada modelo en frío y en caliente.
283. **Procesos de IA arrancados a la vez.** Al empezar el análisis, arrancar a la vez `motor_clip`, el oído y Whisper solo hasta importar torch (3-6 s cada uno) y cargar el modelo cuando haga falta. Medir el tiempo hasta «listo» de cada uno.
284. **Conexión abierta con los motores.** Los pedidos a los motores (`ia_local._pedir`, `ia_tomas._pedir`, `vision_ia`) abren una conexión HTTP nueva cada vez (`urllib`); con `http.client` y una conexión por hilo se ahorran unos ms en cada uno de miles de pedidos. Medir ms por pedido vacío y el total del análisis.

#### Antes de DaVinci: Sala de espera, plan y proceso del armado

285. **Proceso del armado ya preparado.** Con el material analizado en la Sala, `trabajo_aparte.Padre` deja lanzado el `--trabajo` en espera (prioridad baja, módulos importados) y «Empezar» solo le manda el pedido. Medir el tiempo entre «Empezar» y la primera línea del armado.
286. **Datos del armado cargados mientras DaVinci contesta.** El hijo lee `material.json`, huellas, ritmo, `estabilizar.json` y cuadros de color mientras espera a DaVinci (`_esperar_adelantado`, ~20 s recién abierto), no después. Medir el hueco entre «DaVinci contestó» y su primera llamada.
287. **Whisper en la Sala, no en el armado.** Las voces de las tomas con habla se transcriben en el preanálisis (`motor.preanalizar`), de fondo; hoy `escenas_ia.adelantar_voces` solo se llama desde el armado. Medir «Escuchando N videos» en un primer armado (una vez estuvo 20 min).
288. **Intro de fotos hecha en la Sala.** `intro_fotos.render_video` (la Ráfaga, ~70 s) se hace de fondo cuando la intro, las fotos y el texto ya están elegidos, guardada por la huella de todo eso; hoy solo no se repite dentro de un mismo armado. Medir el armado con una intro de composición.
289. **Capturas de la intro elegidas de antemano.** En un evento sin fotos, los cuadros candidatos y la elección de la IA (215 s en la nota 100) se preparan en la Sala en `DATOS/cache`, sin escribir `CAPTURAS`; el armado solo los copia. Preguntar antes: hoy cuentan como armado («soltar no arma»).
290. **Proyecto y media pool listos en el DaVinci escondido.** Con DaVinci abierto sin ventana esperando «Empezar», crear el proyecto del evento e importar el media pool (sin líneas): ahorra proyecto (5-15 s), media pool (10 s) y metadatos (3 s). Preguntar antes por la misma regla.
291. **Lo que DaVinci necesita, revisado al abrirlo escondido.** `_revisar_bibliotecas`, `instalar_fuentes`, el preajuste de render importado y los LUT/DCTL copiados se comprueban cuando `abrir_davinci_escondido` lo abre y no al empezar el armado. Medir los primeros segundos del armado.
292. **Lo medible del programa en el plan adelantado.** `motor.plan_adelantado` ya mide temblor, lentos y encuadre de las plantillas marcadas; hacer lo mismo con 1, 3, 15 y 30 min y el vertical del 1 min (estabilizador: 7-46 s por línea la primera vez, nota 102). Medir cada línea en un primer armado.
293. **El plan de «Qué entra» reutilizado.** El plan que calcula «Qué entra al video» (21,5 s de Python aparte) se guarda con la llave de la receta (`_llave_receta`) y el armado lo toma si la llave no cambió. Medir «repaso y plan» (34-43 s en la nota 102).
294. **Índices del armado guardados.** `_INDICE_CLIPS`, `_POR_RUTA` y el índice de huellas se guardan junto a `material.json` con su firma y no se rehacen en cada armado. Medir el repaso de un rearmado.
295. **DaVinci al acabar la parte de la tarjeta.** En un armado desde cero, `adelantar_resolve` espera al fin del análisis; abrirlo en cuanto termina lo que usa la tarjeta (Gemma, CLIP, oído), aunque sigan caras o metadatos. Medir el tiempo hasta «DaVinci contestó».
296. **Esperar a DaVinci sin perder segundos.** DaVinci recién abierto se pregunta cada 6 s (8 × 6 s); preguntar cada 1 s el primer minuto, o mirar su registro hasta que diga que el scripting arrancó. Medir el hueco entre que contesta y que el programa lo ve.
297. **Rearmar sin rehacer lo que no cambió.** En un rearmado, una versión cuyo plan, ajustes, canción y plantilla no cambiaron conserva su línea y su video (ni se arma ni se renderiza). Preguntar antes (hoy ▶ rearma y reemplaza). Medir un rearmado con una sola plantilla cambiada.
298. **Cola de eventos sin cerrar DaVinci.** Entre un evento y el siguiente de la cola, DaVinci sigue abierto y solo cambia de proyecto. Medir el arranque ahorrado (contesta a los ~28 s de abrirse) y el armado del segundo.
299. **El siguiente de la cola, medido durante el render.** Lo que es solo procesador del siguiente evento (listado, fichas, temblor) corre con prioridad baja mientras el anterior renderiza; la IA, después. Medir que el render no pierda más del 3 %; si pierde, no.

#### Armado en DaVinci: menos llamadas y menos esperas

300. **Línea entera desde un archivo.** Escribir cada línea como OTIO o FCPXML (planos, entradas y salidas, velocidad, pistas) e importarla con un `MediaPool.ImportTimelineFromFile`; la API queda para Fusion, color y lo que el archivo no lleve. El armado hace ~36.000 llamadas (`trabajo_aparte`). Medir llamadas y segundos de la línea de 15 min (161 planos).
301. **Propiedades del clip en caché.** Hay ~84 llamadas a `GetClipProperty("…")` con una sola clave repartidas en 24 módulos; un `GetClipProperty()` sin clave por clip, guardado por `GetUniqueId()` durante el armado y borrado al reenlazar o cambiar el proxy. Medir llamadas con el contador del tema de medir.
302. **Pistas leídas una vez.** `GetItemListInTrack` aparece en 85 sitios; guardar lo leído por línea y pista y borrarlo solo al poner o quitar clips. Medir llamadas por línea.
303. **Una llamada por pista para SFX, imágenes y overlays.** Los `AppendToTimeline` de un solo clip (SFX, PNG de títulos, `persona_delante`, overlays) se juntan en una lista por pista, y los `DeleteClips([x])` dentro de un bucle en uno. Las voces ya van en una (`poner_voces`). Medir llamadas y segundos por línea.
304. **Grado de la persona en una llamada por línea.** `ruido.py` aplica `ApplyGradeFromDRX` clip por clip; `Timeline.ApplyGradeFromDRX(ruta, 0, items...)` lo hace de una vez por cada .drx (agrupando por nivel de ruido), en la línea activa. Medir segundos del color en la línea de 15 min.
305. **Objetos de DaVinci reutilizados.** Proyecto, media pool, línea actual y carpetas se piden una vez por paso y se pasan, en vez de `GetMediaPool()` / `GetCurrentTimeline()` en cada función. Medir llamadas por armado.
306. **Cada línea visitada una vez.** Contar los `SetCurrentTimeline` (18 sitios) y ordenar el trabajo para hacer seguido todo lo de una línea, sin volver a ella. Medir cambios de línea y segundos en un armado de 5 videos.
307. **Revisar cada línea al terminarla.** La revisión antes del render (`revision_previa`) mira cada línea justo después de armarla, cuando ya está activa y asentada, en vez de una vuelta final por todas. Medir la revisión de un primer armado (174 s con 5 líneas antes de la mejora 101).
308. **Cambios de página agrupados.** Todo lo de Fusion de todas las líneas (estabilizador, franja 9:16, movimiento de la referencia) en una sola visita a la página Media; un cambio de página con muchos planos llegó a pedir 90 s al vigía (`PAGINA_ESPERA_S`). Medir cambios de página y segundos.
309. **Fusion solo para lo que se mueve.** Recorte, zoom o franja quietos van con las propiedades del Inspector (`SetProperty` de Zoom, Pan, Tilt, Crop) y no con un comp; Fusion queda para lo animado. Arma antes y renderiza antes (~5 s de Fusion y codificar por cada 20 s, nota 74). Medir comps por línea y render.
310. **Comps ya rellenados.** Para el estabilizador y la franja, escribir el `.setting` con los valores puestos (plantilla de texto) y un `ImportFusionComp` por plano, en vez de crear el comp y luego varios `SetInput`. Medir segundos de Fusion por línea (estabilizador: 7-46 s).
311. **Varias propiedades en una llamada.** Comprobar con `search_scripting_api` si `TimelineItem.SetProperty` de la 21 acepta un diccionario; si sí, zoom, posición, rotación y recorte de cada plano en una sola llamada. Medir llamadas por plano.
312. **Lo pesado de Python en procesos, no en hilos.** La API de DaVinci no suelta el GIL mientras contesta, así que lo que el armado calcula en hilos (estabilizar, encuadre, vertical) se para en cada llamada; pasarlo a un `ProcessPoolExecutor`. Medir las líneas con estabilizador (`ESTAB_PARALELO` 8).
313. **Metadatos en DaVinci desde lo analizado.** `metadatos_davinci` lee los metadatos de los 885 archivos (`mt.leer`, 8 hilos, ~13 s) que el propio programa escribió; armarlos desde lo que ya tiene en memoria (`metadatos.campos_de`). Medir «Metadatos en DaVinci».
314. **Todo lo del programa importado en una llamada.** SFX, overlays, PNG, canción y luces que pide el armado se juntan y se importan con un `ImportMedia` al crear el proyecto, no según se necesitan. Medir llamadas de importación por armado.
315. **Las plantillas marcadas importadas al crear el proyecto.** Las `.drt` de las plantillas del armado se traen juntas al crear el proyecto del evento, mientras se espera, y no una a una al armar cada plantilla (6-10 s cada una). Medir cada plantilla.
316. **Molde del proyecto más liviano.** El .drp de fábrica que se importa en cada evento (`rutas.PLANTILLAS_DRP`, ~5 s) sin bins, fotogramas fijos ni nada que no se use; las plantillas `TRAILER XV - *` quedan iguales. Pedir permiso antes de tocar el molde. Medir `ImportProject`.
317. **Ajustes de render solo con lo que cambia.** `SetRenderSettings` lleva el diccionario entero en cada trabajo; mandar solo lo distinto del anterior (nombre, carpeta, marcas). Medir segundos entre el fin del armado y `StartRendering`.
318. **Tareas de fondo de DaVinci apagadas mientras arma.** `DisableBackgroundTasksForCurrentResolveSession` no cambió el render (nota 79), pero no se probó en el armado (importar, miniaturas, análisis de medios al importar). Medir media pool, metadatos y líneas con y sin.
319. **DaVinci reiniciado tras un render largo.** Si DaVinci viene de renderizar más de 20 min (o su RAM pasa de un tope), se cierra y se abre escondido antes del siguiente armado: en la nota 102 las líneas de 15 y 30 min salieron el doble de lentas al venir de un render. Medir las líneas con y sin.
320. **Música con su bajada hecha en un WAV.** Hoy la canción baja bajo cada voz cortando y volviendo a poner trozos (`DeleteClips` + `AppendToTimeline` por voz); un WAV hecho con ffmpeg con las bajadas puestas es un solo clip, con la canción entera muda en otra pista para editar. Preguntar a la persona; medir llamadas y segundos del 15 min.
321. **Recortes de persona guardados.** `persona_delante._render_tramo` (RVM para el título detrás de la persona) se guarda por toma, tramo y tamaño y no se rehace al rearmar. Medir el rearmado de una plantilla con título detrás.
322. **Reabrir con ventana fuera del camino.** Reabrir DaVinci con ventana al final (27 s, nota 98) va a la vez que masterizar y revisar, no después de todo. Medir el tiempo hasta «videos listos» y hasta «DaVinci a la vista».
323. **Fotos con el tamaño justo.** Las fotos de 24 MP entran tal cual y DaVinci las decodifica enteras en cada cuadro de la intro Zoom y de los bloques de fotos; usar una copia a 2× la resolución de la línea en la caché del evento. Ojo: el .drp apuntaría a la copia; medir el render de la intro y decidir con la persona.

#### Render, masterizado y revisión final

324. **Masterizar sobre el audio solo.** `masterizar.masterizar` lee el video terminado tres veces (loudnorm para medir, aplicar con `-c:v copy` y `medir` al final); sacar el audio a un WAV una vez, medir y normalizar sobre él (segundos), revisar con el oído ese mismo WAV y juntar con `-c:v copy` en una pasada. Medir con el de 30 min (de 3 lecturas de varios GB a 2).
325. **Plantillas masterizadas directo a MP4.** Hoy se masteriza el .mov y luego `motor.plantillas_a_mp4` lo copia a .mp4 (`-c copy -tag:v hvc1`); escribir el .mp4 en la misma pasada del masterizado: una copia completa menos por plantilla. Medir segundos por video.
326. **faststart solo donde sirve.** `+faststart` reescribe el archivo entero para mover el índice al principio; medir su coste en videos de 1-10 GB y dejarlo solo donde ayude (lo que se sube a la web) o pedirlo a DaVinci al renderizar. Medir segundos por video.
327. **Normalizar en DaVinci.** Probar en el XML del preajuste (`entrega/preajuste.py`) la normalización de audio de Entrega (-14 LUFS, -1 dBTP); si el render ya sale a ±0,5 LU, el masterizado queda en una medición. Medir con `ebur128` 5 renders.
328. **El 98-99 % quieto del render.** El 15 min de Jutiapa pasó 4,6 min quieto en 98-99 % (nota 44 de `tiempos`): mirar si el preajuste reescribe el archivo al final (optimización de red, índice al principio) o si es el audio, y quitarlo si es eso. Medir ese tramo en el próximo largo.
329. **Hoja de contacto en la pasada de imagen.** `masterizar._leer_imagen` ya decodifica el video final una vez para color, negros y congelados; una tercera rama `fps=2,scale,tile` deja la hoja de contacto sin otra lectura en `hojas_de_contacto`. Medir segundos tras el render.
330. **Revisión final sin cuadros B.** En `_leer_imagen`, `-skip_frame noref` si el render lleva cuadros B: el color a 1 c/s y los negros o congelados de 2 s o más se ven igual con la mitad de cuadros. Comparar resultados en 10 videos y medir segundos.
331. **Corregir «al revés» sin renderizar todo.** `renderizar._corregir_al_reves` vuelve a renderizar el video entero por una toma girada; renderizar solo ese tramo (MarkIn/MarkOut, con cuadro clave al inicio) y empalmarlo con `-c copy`. Medir con un caso del registro.
332. **«Renderizar lo editado» solo lo que cambió.** Comparar la línea retocada con la que se renderizó (planos y propiedades) y renderizar solo los tramos distintos, empalmados con el video anterior; usa el mismo empalme que pediría la 87 de las 100. Medir un retoque de un plano en el de 15 min.
333. **Revisión final de lo editado solo en lo nuevo.** Tras «Renderizar lo editado», `revision_ia` revisa solo los tramos que cambiaron (lo demás ya se vio bien). Medir segundos de revisión tras un retoque chico.
334. **La IA cerrada en su último uso.** Hoy se cierra justo antes de `StartRendering` y se esperan hasta 10 s a que suelte la memoria (`renderizar._solo_render`); cerrarla en cuanto acaba lo último que la usa, para que esa espera vaya a la vez que la revisión antes del render. Medir el hueco entre el fin del armado y el inicio del render.
335. **Ruido «rápido» como opción de la persona.** Ofrecer en Ajustes el mismo nodo «1 RUIDO» con estimación de movimiento «Faster» y radio menor; el ruido es el 80-85 % del render (nota 74). Medir en «PRUEBA RENDER CLAUDE» (297 s) y que la persona compare al 100 %.
336. **Intro Zoom con menos calidad de desenfoque, comparada.** El desenfoque de movimiento de las fotos (Quality 8) cuesta 3,5 s por cada 2 s de video (nota 79); probar Quality 4 y comparar en la hoja de contacto. Medir el render de la intro.
337. **Canciones ya en WAV de 48 kHz.** La música que entra a la línea va convertida una vez (guardada por canción) a WAV de 48 kHz, no en MP3 o 44,1 kHz que DaVinci convierte en cada render. Medir el render del de 1 min.

#### Proxies, disco y archivos

338. **Sin proxy para lo que ya va liviano.** Un original de 1080p o menos en H.264 de 8 bits 4:2:0 se reproduce bien con la tarjeta; no hacerle proxy (`editable._videos_para_proxy`). Medir proxies, minutos y GB de un evento.
339. **Primero los proxies de lo difícil.** En `editable.adelantar`, la fila empieza por 4K-5,3K HEVC y 10 bits 4:2:2 (`rendimiento._video_dificil`), que son los que traban al editar. Medir en qué minuto queda editable lo pesado.
340. **Proxies desde los livianos de la cámara.** Si hay `.LRV`/`.LRF` o proxy de Sony, el proxy sale de ahí con audio PCM y timecode (`arreglar_proxy`), sin volver a comprimir la imagen. Medir segundos por proxy.
341. **Proxies en la Sala de lo que ya eligió el plan.** Con el plan adelantado hecho y la tarjeta libre, hacer de fondo los proxies de las tomas elegidas, para que tras el render no se esperen. Medir lo de «después» (26-70 s en las notas).
342. **Proxies de celular girados en la tarjeta.** Los videos girados van por el camino lento (la vía toda en la tarjeta salía acostada); probar `transpose_npp`/`transpose_cuda` si el ffmpeg del programa los trae. Medir segundos por proxy vertical.
343. **Proxies a la vez según el codificador libre.** `PARALELO` 4 es fijo; medir con NVML el uso de NVENC y NVDEC y probar 6 en la RTX 50. Medir minutos de proxies de un evento.
344. **Datos del video para el proxy sin ffprobe.** `editable._duracion`, `_timecode`, `_fps`, `_girado` y `_rotacion` preguntan a ffprobe por separado (y otra vez sobre el proxy hecho); usar la ficha del análisis y el lector del `moov`. Contar ffprobe por armado.
345. **Índice de proxies por tamaño.** `proxy_huerfano` busca en toda la carpeta de proxies; hacer un índice por tamaño una vez por armado. Medir con una carpeta de varios miles.
346. **Proxies con cuadro clave seguido.** `-g 15` en los proxies para que DaVinci salte y arrastre suelto al editar (pesan algo más). Medir el arrastre en DaVinci con un proxy de un 4K.
347. **Carpetas propias fuera del indexado de Windows.** Marcar `PROXIES TRAILER AUTOMATICO` y las cachés de `DATOS` como «no indexar» (`FILE_ATTRIBUTE_NOT_CONTENT_INDEXED`) para que el buscador de Windows no lea GB mientras se renderiza. Medir procesador y disco de SearchIndexer durante un render.
348. **Aviso de Escritorio en OneDrive.** Si OneDrive sincroniza el Escritorio (`rutas` ya lo detecta), cada video terminado se sube mientras se renderiza el siguiente; decirlo en el chequeo y sugerir pausar la sincronización (lo hace la persona). Medir el render con y sin.
349. **Aviso de disco lento para lo pesado.** Con `rendimiento.disco_lento` en la carpeta Videos (proxies), en `DATOS/ia` (7,7 GB de Gemma) o en la base de proyectos y la caché de DaVinci (`_revisar_bibliotecas`), avisar con lo que se ganaría en un SSD. Medir la carga de Gemma y la apertura del proyecto en cada disco.
350. **Velocidad del disco medida, no adivinada.** Al soltar, leer 200 MB seguidos del material para saber los MB/s reales y elegir cuántos videos a la vez (una USB 3.2 y un NVMe no son iguales). Medir el análisis desde tres discos.
351. **Material en red como en USB.** Una carpeta en un disco de red se copia una vez como la USB (`motor.traer_de_usb`), porque leerla por red varias veces cuesta más. Preguntar antes (hoy se usa donde está). Medir el análisis desde la red.

#### Memoria (RAM y tarjeta)

352. **JSON grandes con orjson.** `material.json` (7,8 MB), huellas, ritmo y estado con `orjson` (lectura y escritura varias veces más rápidas que `json`); `_guardar_json` ya arma el texto de una vez. Medir `_guardar_json` (0,27 s) y la carga del hijo del armado.
353. **El análisis en SQLite.** Una fila por archivo en vez de reescribir los 7,8 MB enteros en cada punto de guardado; la escritura sigue segura (transacción) y con su tercera copia. Medir MB escritos por análisis y segundos de guardado.
354. **Huellas en binario.** Las huellas de CLIP/SigLIP y de caras en `.npy` de float16 con un índice, abiertas con `mmap`, en vez de listas de números en JSON (`huellas_tomas.json`). Medir tamaño, carga y RAM.
355. **Series de cada toma en arreglos.** Las series por medio segundo (nitidez, luz, temblor, vista…) se cargan como `array('f')` o numpy y no como listas de floats de Python (~32 bytes por número). Medir la RAM del hijo del armado con la boda 27-nov.
356. **gc.freeze tras cargar lo analizado.** En el hijo del armado, `gc.freeze()` después de cargar `material.json` y los índices, para que el recolector no los recorra en cada pasada. Medir pausas del recolector (`gc.callbacks`) y segundos del plan.
357. **Contrapresión en el análisis.** Las filas del análisis (cuadros de la vista temprana, fotos decodificadas, resultados de caras) con tope de elementos esperando: si la IA va más lenta que la medición, la medición espera. Medir el pico de RAM (+23 GB en la nota 36).
358. **Un proceso de torch menos.** El oído corre en su propio Python con torch; meterlo en `motor_clip` ahorra un contexto de CUDA (0,3-0,5 GB de tarjeta) y 1-2 GB de RAM. Medir con `vision_ia._vram_por_programa`.
359. **Memoria de torch sin fragmentar.** `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` en los procesos de torch (`motor_clip`, el oído, la Gemma de 4 bits) para que lo apartado se parezca a lo usado. Medir `mem_apartada` contra `mem_en_uso`.
360. **El hijo del armado sin torch.** Comprobar al final de cada trabajo que `torch` y `transformers` no están en `sys.modules` del hijo (la IA va por sus servidores) y anotarlo; si algo los importa, son ~2 GB de RAM y un contexto de tarjeta. Medir la RAM del hijo.
361. **La ventana suelta lo dibujado mientras no se ve.** Con la ventana minimizada más de 30 s durante un trabajo, `QQuickWindow.releaseResources()` y vaciar `QPixmapCache`. Medir RAM y memoria de tarjeta de la ventana antes y después.
362. **Rejillas largas con delegados reciclados.** Donde un `Repeater` crea cientos de miniaturas a la vez (tomas, fotos, descartes), `GridView`/`ListView` con `reuseItems: true`: solo existen las que se ven. Medir RAM de la ventana y ms al abrir la página con 885 tomas.
363. **Cachés de módulo vaciadas en la ventana.** Lo que la ventana usa de los módulos del análisis (`_LECTURAS`, `_MEMO`, índices) se vacía al acabar cada trabajo; la RAM libre llegó a 1,0 GB en una sesión larga (nota 104). Medir la RAM de la ventana tras 5 armados.

#### Modo liviano, laptops y Mac

364. **Códec de render según la tarjeta.** Sin NVIDIA, `preajuste.poner` elige el H.265 por hardware que dé `project.GetRenderCodecs("mov")` (AMD, Intel, Apple) y nunca el del procesador, que es varias veces más lento. Medir el render del 1 min en una laptop Intel.
365. **DirectML en la tarjeta buena.** En laptops con dos tarjetas, `sesion_onnx` no elige adaptador y el 0 suele ser la integrada; pedir el de alto rendimiento (`EnumAdapterByGpuPreference`) y pasarlo como `device_id`. Medir caras y TransNetV2 en una laptop con NVIDIA.
366. **Preferencia de tarjeta por programa.** En laptops, avisar si DaVinci, ffmpeg o el Python de la IA tienen la tarjeta de ahorro en la configuración de gráficos de Windows y ofrecer cambiarlo (con permiso). Medir render e IA antes y después.
367. **Dos NVIDIA: una para la IA y otra para DaVinci.** Con dos tarjetas, la IA y ffmpeg con `CUDA_VISIBLE_DEVICES` en la de más memoria y DaVinci en la otra; así no hace falta cerrar la IA para renderizar. Medir en un equipo de dos tarjetas.
368. **Sin NVIDIA, sin Florence-2.** En Windows sin NVIDIA el liviano mantiene Florence-2 y X-CLIP (en Mac ya no); Florence en el procesador es de lo más lento. Quitarlo como en Mac y medir minutos del análisis liviano.
369. **Whisper solo para las voces candidatas.** En el liviano, transcribir solo las tomas que el plan puede usar como voz (discursos, votos, brindis) y no todas las que tienen habla. Medir minutos de Whisper en el procesador.
370. **La IA pesada en los núcleos rápidos.** En el procesador, Whisper y CLIP por ONNX con afinidad a los núcleos P (`rendimiento.nucleos`) y lo ligero en los E: en un híbrido, un núcleo E rinde la mitad. Medir minutos del análisis liviano simulado.
371. **Lo de fondo con EcoQoS.** Preanálisis, `plantillas_al_dia` y «Qué entra» piden a Windows el modo de eficiencia (`SetProcessInformation` con `EXECUTION_SPEED`), que los lleva a los núcleos E y ahorra batería, además de `BELOW_NORMAL`. Medir procesador y fluidez de la ventana mientras corren.
372. **El armado sin freno cuando la PC está sola.** La ventana ya pide a Windows no ser frenada; que lo pidan también el hijo del armado y sus ffmpeg cuando la cortesía ve la PC quieta más de 45 s (con la ventana minimizada, Windows puede frenarlos). Medir el armado con la ventana minimizada, con y sin.
373. **Calor medido.** Leer la frecuencia actual frente a la máxima (`CallNtPowerInformation`) cada minuto del trabajo; si cae más de un 30 % (calor o el límite de 65 W de esta BIOS), bajar `a_la_vez` y anotarlo. Medir en una laptop con el análisis desde cero.
374. **Aviso de archivo de paginación chico.** Con 16 GB de RAM y un archivo de paginación fijo de menos de 16 GB, torch y DaVinci se caen sin aviso; decirlo en el chequeo. Contar caídas en los registros de equipos así.
375. **Proxies más chicos en el liviano.** `ALTO_PROXY` de 540 a 360 en el liviano: menos que comprimir y más suelto al editar en tarjetas chicas. Medir minutos de proxies y el arrastre en DaVinci.
376. **Hoja de contacto a 1 c/s en el liviano.** `HOJA_CUADROS` a la mitad en el liviano; se sigue mirando cada video antes de darlo por bueno. Medir segundos tras el render.
377. **ONNX en int8 para el procesador, medido.** Para caras y emoción en equipos sin tarjeta, cuantizar a int8 dinámico y comparar (CLIP en int8 falló con coseno 0,82: aquí se mide modelo por modelo). Medir coseno de caras, emoción y segundos.
378. **Mac: CoreML para los ONNX.** `proveedores_onnx` solo conoce DirectML; en Apple Silicon, `CoreMLExecutionProvider` para caras, emoción, TransNetV2 y recorte. Medir en una Mac cuando la persona lo pida.
379. **Mac: Whisper con Metal.** faster-whisper va en el procesador en Mac; whisper.cpp o MLX con Metal suele ir varias veces más rápido. Medir con 10 tomas en una Mac cuando la persona lo pida.
380. **Mac: la 12B con llama.cpp y Metal.** En Macs de 24-32 GB, el mismo .gguf de la 12B con llama.cpp y Metal en vez de la E4B por torch. Medir segundos por cuadro y respuestas con `banco_ia.py`.
381. **AMD de 16 GB con la 12B.** Hoy sin NVIDIA no hay Gemma; con llama.cpp por Vulkan, una AMD de 16 GB puede llevar la 12B. Medir con `banco_ia.py` en una AMD.
382. **Liviano por etapa según lo medido.** El perfil se decide por el equipo (`rendimiento.perfil`); usar además `tiempos_historial.json`: si en este equipo una etapa tardó más del doble de lo estimado, esa etapa va liviana la próxima vez. Medir dos corridas seguidas en un equipo chico.

#### Medir y vigilar

383. **Contador de llamadas a DaVinci.** Con `TRAILER_CONTAR_API=1`, envolver los objetos de DaVinci para contar llamadas y tiempo por método; al final del armado, las 15 que más gastan, en el registro. Es la vara de casi todo el tema del armado (~36.000 llamadas).
384. **Traza de cada armado.** Un `traza.json` en formato Chrome/Perfetto con las etapas de la ventana, el hijo, la IA y cada ffmpeg (inicio, fin, proceso), para ver en ui.perfetto.dev qué se pisa y qué espera. Medir los minutos con un solo proceso trabajando.
385. **Tarjeta medida por etapa.** Guardar en `tiempos_historial.json` el uso de NVENC, NVDEC y núcleos de la tarjeta y la memoria pico de cada etapa (NVML), para saber qué etapa espera al decodificador y cuál a la memoria.
386. **Frecuencia del procesador por etapa.** Anotar los MHz medios de cada etapa: con el límite de 65 W (PL1) baja de 4,8 a 2,9 GHz; así se distingue código lento de procesador frenado.
387. **Disco por etapa.** MB leídos y escritos por los procesos propios en cada etapa (contadores de E/S de Windows), para encontrar las etapas que esperan al disco.
388. **Esperas en filas y candados.** Tiempo esperando en `_FILA_DML`, en el turno de DaVinci (`_TurnoDaVinci`), en el candado de la IA (`_candado_usos`) y en la cola de llama-server, por etapa, en el historial.
389. **Muestreo de pilas siempre encendido.** En el hijo del armado, un hilo toma `sys._current_frames()` una vez por segundo y suma por función; al final, «dónde se fue el tiempo» de cada etapa en el registro, sin el coste de cProfile.
390. **Velocidad de cada ffmpeg.** `vigilante.correr` lee el `speed=` de ffmpeg (masterizar, proxies, hojas, revisión) y lo guarda: un «0,8x» donde siempre hay «6x» apunta al disco o a la tarjeta ocupada.
391. **Minuto en que cada video queda listo.** Anotar por video el momento en que su archivo final queda en `VIDEO TERMINADO`, aparte del fin del trabajo (proxies, .drp, DaVinci a la vista): es la cifra que la persona espera y la que deben bajar las mejoras.
392. **Comparar versiones.** `avance.py comparar 1.9.108 1.9.109` saca de `tiempos_historial.json` la tabla de minutos por etapa de las dos versiones en este equipo, con las mejoras que cambiaron entre ellas.
393. **Lo de fondo también en el historial.** Preanálisis, plan adelantado, «Qué entra» y `plantillas_al_dia` guardan sus tiempos como los trabajos, para ver si lo que se adelanta en la Sala de verdad acaba antes de «Empezar».
394. **Arranque frío y caliente.** `TRAILER_TIEMPOS` anota en cada apertura si fue la primera tras encender Windows y los ms hasta la primera imagen, el Inicio y «chequeo listo».
395. **Importaciones del arranque vigiladas al compilar.** `construir.ps1` corre la ventana con `-X importtime` y falla si antes de la primera imagen entra algo prohibido (numpy, Pillow, cv2, vision_ia) o si el total sube más de un 20 %, como `revisar_compilado.py` hace con lo que se pierde.
396. **Fluidez vigilada al compilar.** `medir_fluidez.py trabajo` con un armado simulado dentro de `construir.ps1`, con tope (≥ 55 c/s, ningún cuadro > 100 ms); hoy se mide a mano.
397. **Banco de tiempos sin IA.** Como `banco_ia.py` para las respuestas, un banco fijo de 20 tomas y 50 fotos que mide `_medir_video`, caras, fotos y plan en segundos y avisa si una versión va más de un 15 % peor.
398. **Equipo chico simulado en cada versión.** Correr ese banco con el perfil liviano forzado (`TRAILER_PERFIL`, `TRAILER_VRAM_GB=6`, afinidad a 8 hilos) para que una mejora no castigue a las PCs humildes.
399. **Cuánto cuesta abrir un archivo en este equipo.** Al arrancar, medir de fondo lo que tarda abrir y cerrar 50 archivos chicos de `DATOS` (lo que añade el antivirus) y usarlo para decidir cuánto agrupar las escrituras chicas (fichas, flujos NTFS, miniaturas).
400. **Pausas del recolector anotadas.** `gc.callbacks` en la ventana y en el hijo anota las pausas de más de 20 ms con su generación; en la ventana, junto a «La ventana se trabó».

## C. IAs locales (401-600)

#### La vista grande (Gemma 4 12B)

401. **El segundo escrito en cada cuadro.** En `vision_ia.detalle` cada imagen del lote lleva en una esquina su número y segundo («3 · 12,5 s») para que `cuadros` y `mejor` no se corran de índice. Medida: en 20 tomas de `banco_ia.py` revisadas a ojo, cuántas veces `mejor` señala el cuadro correcto.
402. **Cuatro instantes en una imagen.** Probar en `PROMPT_INSTANTE` un mosaico 2×2 de cuatro instantes seguidos en vez de cuatro preguntas. Medida: `banco_ia.py` contra la base, «sirve» igual en ≥ 95 % de los 80 cuadros y segundos por instante (la de 140 casillas ya enseñó que menos imagen puede costar acierto).
403. **Recorte de la cara principal como imagen extra.** En planos `general` y `gran_general`, `detalle` manda además un recorte ×2 alrededor de la cara más grande de YuNet para juzgar gesto y foco. Medida: acuerdo de `sonrie` y «cara clara» con MediaPipe (`gestos.estado`) en 60 cuadros de la fiesta.
404. **La seguridad de la 12B sale de sus probabilidades.** `servidor_llama._chat` pide `n_probs` en los tokens de `veredicto`, `fase`, `clave` y `quien` y se guarda `p_veredicto` etc. Medida: con p ≥ 0,9 debe acertar ≥ 90 % en el banco de la verdad.
405. **«no_se» en los campos cerrados.** `_formato_detalle` acepta `no_se` en `quien`, `fase` y `clave` para que la 12B no adivine; el armado usa entonces CLIP y la hora. Medida: en `banco_ia.py`, sube el acierto de `fase` entre lo contestado y los «no_se» quedan < 10 %.
406. **Las listas cerradas explicadas en inglés.** Probar `PROMPT_DETALLE_2` con la explicación de `accion`, `plano` y `camara` en inglés (lo que más leyó al entrenar) y `que_pasa` en español. Medida: `banco_ia.py` campo por campo contra la base, en las 20 tomas de referencia.
407. **El esquema como gramática en llama-server.** `servidor_llama` manda el formato como `json_schema` (gramática GBNF): ni JSON roto ni valores fuera de la lista. Medida: los `None` («contestó algo roto») de `detalle` y `_json_instante` por evento quedan en 0.
408. **Técnica y valor del momento, por separado.** El detalle pide `tecnica` (buena, regular, mala) y `valor` (1-5: cuánto importa lo que pasa): un beso movido pero único no cae con las tomas malas; `Planificador` lo usa si no hay otra toma del momento. Medida: momentos clave perdidos por «mala» en la boda 27-nov.
409. **La belleza la juzga la 12B, no LAION.** Campo `belleza` 1-5 en el detalle; `Planificador.estetica` lo usa en vez de LAION cuando está (LAION separa poco: 3,7-4,5, una cortina borrosa 4,3). Medida: correlación con las FAVORITAS y el Rating XMP 4-5 de la persona, contra la de LAION.
410. **Emoción 1-5 repartida por evento.** La `emocion` del detalle se pasa a percentiles del evento (el 10 % más alto = 5) porque la 12B da 3-4 a casi todo; en `analizar_material._detalles`, al leer. Medida: cuántos 5 caen en momentos clave antes y después.
411. **Duelo de dos tomas para el hueco clave.** Con dos candidatas parejas para un momento clave (beso, anillos, vals, pastel: ~10 por evento), la 12B ve 4 cuadros de cada una y dice cuál cuenta mejor el momento; `Planificador` usa la ganadora. Medida: lo que la persona cambia en «Qué entra» en esos huecos.
412. **La mejor de unas fotos casi iguales.** Cuando CLIP junta fotos casi iguales (≥ 0,92, la 223), la 12B ve el grupo (hasta 6) y elige por expresión, ojos y foco (`vision_ia.revisar_foto` en lote). Medida: coincidencia con las fotos que la persona marcó con 4-5 estrellas.
413. **El tipo de evento en la pregunta de cada cuadro.** `PROMPT_INSTANTE` dice boda, XV o bautizo y `MOMENTOS_CLAVE` usa la lista de `DETALLE_CLAVES` de ese tipo (hoy «votos, lagrimas, risas» no casan con el detalle). Medida: etiquetas de otro tipo de evento (vals en una boda) por evento → 0.
414. **Sí o no para una clave de CLIP.** Cada clave de CLIP sin respaldo de la 12B se confirma con UNA pregunta cerrada sobre ese cuadro («¿le quita el novio la liga a la novia?», ~1 s), en `analizar_material._detalles`. Medida: «liga» en tomas de IGLESIA de la boda 14-nov → 0, sin perder la de la fiesta.
415. **Las fronteras del día, miradas por la 12B.** En cada cambio MAQUILLAJE → IGLESIA → FIESTA, la 12B ve un cuadro de las 3 tomas de cada lado y dice dónde empieza el momento; solo manda si la hora duda. Medida: error en minutos contra la frontera puesta a mano en 3 eventos (pendiente 36).
416. **Cuántas personas salen.** Campo `cuantos` (1, 2, 3-5, grupo, nadie): separa retrato, pareja y grupo para variar planos y para el vertical. Medida: acuerdo ≥ 85 % con el conteo de caras de YuNet en 100 cuadros.
417. **El equipo de foto al fondo pesa menos.** El fotógrafo o el otro videógrafo DENTRO de la escena (no pegado al lente: eso ya es «equipo») baja la toma en `Planificador` con la frase de CLIP que ya compite («a photographer holding a camera») y un campo `equipo_al_fondo`. Medida: planos con un fotógrafo a la vista en la hoja del 1 y el 3 min.
418. **Tres cuadros seguidos para el estorbo.** El instante con «estorbo» o «tapado» se repregunta con 3 cuadros a 0,5 s (`vision_ia.segunda_mirada`): si lo que tapa pasa en uno solo, se quita ese medio segundo y no el tramo. Medida: estorbos que eran buenos (la mitad de 328 el 17-nov) en una hoja de 40.
419. **La noche aclarada antes de preguntar.** A los cuadros oscuros (pista de noche) se les sube el gamma SOLO en la copia que viaja a la 12B (`vision_ia._cuadro`). Medida: acierto de `cara` y `sin_cabeza` de noche en la boda 27-nov (la 12B «pierde de noche en la pista»).
420. **El cuadro entero, sin recortar.** Comprobar que `_cuadro` manda el 16:9 con bandas y no recortado al centro (el estorbo de un costado se perdería) y que una toma vertical va en dos mitades si las caras quedan chicas a 448 px. Medida: caras de YuNet en lo que viaja contra las del cuadro original.
421. **La festejada con foto de referencia.** Donde `quien` duda o la cara no se reconoce (espaldas, velo), la pregunta lleva un recorte de la festejada sacado de las fotos del fotógrafo: «¿sale esta persona?». Medida: los 29 tramos de la boda 28-nov (el beso con velo que no era de ella).
422. **Pregunta propia para el dron.** Las tomas `DRON` llevan `mov_dron` (despega, aterriza, revela, órbita, pasa) y si se ve el lugar y la gente del evento, para «aéreas sin despegue». Medida: despegues colados en la hoja de contacto de 3 eventos.
423. **La cámara dicha en la pregunta.** Si la toma es de la GoPro gran angular, del celular o del dron (metadatos), `PROMPT_DETALLE` lo dice: la distorsión del gran angular no es «torcida» ni lo lejano «sin sujeto». Medida: los «mala» de la GoPro de la boda 14-nov antes y después.
424. **«quemada» como estado del cuadro.** `DETALLE_ESTADOS` suma «quemada» (cara o fondo blancos por un flash o una ventana) además de «oscura». Medida: cuadros quemados que ven a la vez la 12B y la luz medida cada medio segundo (`receta`).
425. **El atuendo de la festejada, dicho una vez.** Tras las primeras tomas claras de la festejada, la 12B la describe en una frase («vestido rosa con corona plateada») y esa frase entra en las preguntas siguientes del evento (`vision_ia.detalles`). Medida: acierto de `quien` = festejada en tomas sin cara.
426. **Afinar el mejor instante.** En las tomas de momento clave, una segunda pregunta con 3 cuadros a ±0,5 s del `mejor` elige el cuadro exacto (el beso en su punto, no antes). Medida: distancia al pico marcado a mano (193).

#### CLIP, SigLIP 2 y X-CLIP

427. **Cada clave contra sus negativas, no contra todas.** `ia_tomas.claves_de` y `mirar` dejan el softmax de las ~45 frases (`_suave`, logit 100) y miden cada clave contra su propia lista de negativas: agregar una frase ya no le roba a otra (el 14-dic «velo» se comió al «lazo», 586 → 355, y «agua» a la «bendición», 167 → 123); con `_reclaves` y la huella guardada. Medida: con «velo» agregado, el «lazo» cambia < 5 %.
428. **Varias frases por clave, promediadas.** Cada clave de `FRASES` lleva 3-5 maneras de decirlo («kissing», «kiss at the altar», «the groom kisses the bride») y vale el promedio de sus huellas de texto; recalculado con lo guardado. Medida: precisión y exhaustividad por clave en el banco de la verdad.
429. **Un umbral para cada clave.** `CLAVE_MIN_POR` deja de tener solo la «entrada»: cada clave lleva el umbral que da 90 % de precisión en el banco de la verdad, en un .json junto a `FRASES`. Medida: precisión por clave en un evento que no se usó para calibrar.
430. **Negativas sacadas de los falsos medidos.** A la «liga», la novia arrodillada en el altar con el vestido extendido; a la «entrada», la novia caminando en la sesión de fotos; al «pastel», gente de pie junto a una mesa alta (0,56 del 30-nov). Medida: falsos de esas tres en la boda 14-nov y el XV 21-nov.
431. **Claves según el tipo de evento.** En una boda no marcan zapatillas, corona, muñeca ni vals; en unos XV, arras, lazo, liga ni ramo (`FRASES` filtradas con `perfiles`). Medida: claves de otro tipo de evento en 3 eventos → 0.
432. **Claves según la parte del día.** «liga», «ramo», «pastel» y «brindis» solo en recepción y fiesta; «arras», «lazo», «anillos», «bendición» y «entrada» solo en la ceremonia, por el momento ya decidido de la toma (`_claves_unicas` mira el tramo más denso, no la parte). Medida: «liga» en tomas de IGLESIA → 0.
433. **Dos cuadros seguidos o uno muy seguro.** Una clave se marca si sale en 2 cuadros seguidos sobre el umbral o en uno ≥ 0,85; uno suelto entre dos que no, no cuenta (`claves_de`, con lo guardado). Medida: claves de un solo cuadro que la hoja de cada clave (180) da por falsas.
434. **El retrato de cada clave en ESTE evento.** Las huellas de los cuadros donde la 12B y CLIP coinciden en una clave forman su retrato del evento; un cuadro de otra cámara parecido (≥ 0,85) suma, como `_prob_prototipo` ya hace con los momentos. Medida: pasteles y valses encontrados en la segunda cámara.
435. **Ejemplos guardados entre eventos.** Las huellas (solo números, sin imágenes) de cada clave confirmada van a `DATOS/analisis/claves_ejemplos.npz` y sirven de vecinos en el evento siguiente, junto a las frases. Medida: precisión en un evento nuevo contra solo frases.
436. **La huella de la persona, no del cuadro entero.** En los cuadros candidatos a clave (≤ 200 por evento, al armar), CLIP mira también el recorte de las personas principales (caja de YuNet o de la pose, agrandada): el beso pequeño de un plano general no se pierde en el fondo. Medida: besos y anillos hallados en planos generales.
437. **Tejas para los planos abiertos.** En los `gran_general` y del dron candidatos, CLIP mira además 4 tejas del cuadro y vale la mejor para cada clave (la bendición vista desde el fondo de la iglesia). Medida: claves de la ceremonia en tomas generales.
438. **SigLIP 2 como segundo voto en la franja dudosa.** Las claves entre 0,65 y 0,80 de CLIP preguntan también a SigLIP 2 (ya cargado para la calidad); antes se repite la medida del 1.9.28 (6 cuadros: CLIP 3, SigLIP 1) con 100 cuadros. Medida: precisión de la franja dudosa con y sin el voto.
439. **X-CLIP en percentiles del evento.** Las probabilidades de `acciones` (escala 0,4-0,7, no la de CLIP) pasan a percentil por acción dentro del evento antes de compararlas con `ACCION_SEGURA` o mezclarlas (`build_trailers._acciones`). Medida: las 18 ventanas de la fiesta del 3-dic, misma precisión con un solo umbral para todas las acciones.
440. **Sin movimiento no hay baile.** Las ventanas de 4 s con la imagen casi quieta (diferencia entre cuadros baja, cámara fija) quedan «quietos» sin preguntar a X-CLIP (`acciones.py`). Medida: los 46 «vals» seguros de los preparativos de la boda (vestido colgado, novia quieta) → 0.
441. **Rivales de quietud para X-CLIP.** `ACCIONES` suma «people standing and chatting on a dance floor» y «a woman standing still in a ball gown»: X-CLIP elige SIEMPRE la más parecida y hoy sale «vals» por descarte. Medida: falsos de baile en la hora loca del XV 21-nov.
442. **Cada IA para lo que ve bien.** Las claves con movimiento (vals, primer baile, brindis, salida, entrada) las decide X-CLIP; las quietas (anillos, firma, corona, lazo), CLIP; en `_acciones` y `claves_de`. Medida: precisión por clave en el banco de la verdad contra la regla de hoy.
443. **LAION dentro de cada tipo de plano.** La nota de belleza se compara solo con planos del mismo tipo (detalle con detalle, general con general) en `Planificador.estetica`: lo quieto y nítido ya no gana por ser detalle. Medida: parte de decoración en el 1 y el 3 min de la boda 14-nov.
444. **Fotos impresas y cuadros colgados no son gente.** Negativas «a framed photograph on a table», «a printed photo held in hands», «a picture on a screen» para `gente` y `festejada` (con `_refestejada` y lo guardado). Medida: la foto impresa que daba emoción 1,00 (3-dic) y la mesa de fotos como festejada.
445. **Festejada de bautizo, graduación y cumpleaños, solo con su tipo.** `FESTEJADA_SI` propias («a baby in a white christening gown», «a graduate in cap and gown») que compiten solo en ese tipo de evento (el «birrete» marcó 4 tomas de una boda). Medida: el primer evento real de cada tipo, antes de encenderlas.
446. **Lo que la familia no querría ver.** Frases para alguien que se cae, vomita, hace un gesto obsceno o pelea, solo como aviso: el plano no entra si la 12B lo confirma con sí o no. Medida: lo marcado en 3 eventos, revisado a ojo (debe ser poco y cierto).
447. **La primera mirada.** Clave nueva «primera mirada» (el novio o el papá ven a la novia o a la festejada por primera vez: sorpresa, manos a la cara) con sus negativas, uno contra el resto. Medida: su hoja (180) en 3 eventos antes de dejarla marcar.
448. **El baile con los papás.** Clave «baile con los papás» (la novia con su papá, el novio con su mamá), aparte del primer baile y del vals con chambelanes. Medida: su hoja, y que el «primer baile» no pierda más de un 5 %.
449. **Bengalas en la salida.** `FRASES` suma la salida con bengalas (está en `DETALLE_CLAVES` de boda pero CLIP no la busca), recalculada con lo guardado. Medida: acuerdo con el campo `clave` de la 12B en las bodas ya analizadas.
450. **Buscar tomas escribiendo.** En «Qué entra», un buscador compara lo escrito («la abuela bailando», «los anillos en la mano») con las huellas de CLIP de cada 2 s y salta a ese segundo, sin mirar nada otra vez. Medida: en 10 búsquedas de la persona, el segundo buscado entre los 5 primeros.

#### Caras, festejada y emoción

451. **Tristeza no es llanto.** En `EMO_PESO` la tristeza (0,85) solo cuenta si el oído oye sollozo o la 12B ve lágrimas (en la iglesia, quien escucha serio sale «triste»); hoy se guarda un número por cuadro: guardar las 8 clases en lo nuevo. Medida: picos de emoción de la ceremonia en una hoja, cuántos eran caras serias.
452. **La cara de siempre de cada persona.** Con las personas de `caras.reconocer`, a cada una se le resta su emoción mediana del evento: quien es serio de natural no sale triste y quien siempre sonríe no es un pico. Medida: picos falsos en los 29 tramos vistos a ojo.
453. **Emoción solo de caras de frente.** HSEmotion aprendió con caras de frente: con el giro de la cabeza de MediaPipe (`gestos`) > 45° la cara no cuenta en `ia_tomas.emocion_de`. Medida: emociones ≥ 0,6 de caras de perfil en la boda 14-nov.
454. **Emoción solo de caras nítidas.** Una cara con foco bajo (laplaciano en 96×96, como `gestos`) no da emoción: hoy la cara borrosa de primer plano, el estorbo, pesa más por ser la más grande. Medida: picos de emoción en cuadros marcados `estorbo`.
455. **La cara que pesa: nítida, grande y de la festejada.** En `emocion_de` el peso de cada cara pasa de su alto a alto × nitidez, y la persona 1 vale el doble que un invitado. Medida: picos de emoción en tomas donde sale la festejada.
456. **Alegría de grupo.** Además de la emoción más fuerte, la parte de las caras visibles que sonríen (con 3 o más caras): la pista contenta se distingue de una risa suelta (serie `emo_grupo`). Medida: tramos de baile elegidos para la fiesta del 15/30.
457. **Los novios se miran.** Dos caras grandes con las cabezas giradas una hacia la otra (MediaPipe), cerca, = «se miran»: emoción 4 aunque no sonrían. Medida: hoja de 20 instantes marcados.
458. **La festejada sacada de las fotos.** La persona 1 se elige por las fotos del fotógrafo (la cara más grande y repetida en las JPG) antes que por «la cara en más archivos» (los invitados también salen mucho), en `caras.reconocer`. Medida: la boda 28-nov, donde el `prota` fallaba.
459. **Agrupar caras con el umbral del evento.** `caras.MISMA` fijo (0,40 ArcFace, 0,42 SFace) cambia por un agrupamiento que elige su umbral por la separación de los grupos del propio evento. Medida: personas partidas en dos grupos (la novia como Persona 1 y 4) en 3 eventos.
460. **Caras que no son del evento.** Una cara que no se mueve en toda la toma y está en un marco o una pantalla (CLIP «framed photograph») no cuenta para personas ni para la festejada. Medida: mesas de fotos y pantallas de 3 salones.
461. **El vestido de la festejada de ESTE evento.** De los cuadros donde la persona 1 sale grande se saca la huella CLIP de su cuerpo (vestido, color, corona) para reconocerla de espaldas o con velo en el mismo evento, con lo guardado. Medida: `festejada` en tomas sin cara contra el banco de la verdad.
462. **El velo no la vuelve desconocida.** Con CLIP «a bride with a veil» ≥ 0,7 y una cara sin reconocer, la cara se da por la festejada (ni otra persona ni «sin cara») en `escenas_ia.aplicar_personas`. Medida: la ceremonia de la boda 28-nov.
463. **El oficiante, persona conocida.** El sacerdote o pastor se reconoce por su cara repetida en la ceremonia, su ropa (frase de CLIP) y su voz (77): solo, pesa como apoyo; con los novios, como ceremonia. Medida: planos del oficiante solo en el 15/30.
464. **El personal del evento.** Una cara que sale en muchas tomas pero nunca con la festejada en un momento clave (la coordinadora, el asistente del fotógrafo, el mesero) se marca «personal» y pesa menos. Medida: Personas 2-5 de 3 eventos revisadas a ojo.
465. **Posado por la forma de las caras.** Varias caras de frente, a la misma altura y mirando a la cámara = posado aunque la 12B no lo diga: refuerza `_es_posado`. Medida: posados colados como momento en el 3 min.
466. **Brindis, abrazo y manos arriba por la pose.** YOLO11 pose (ya en esta PC, `ia_local.personas`, solo aquí por su licencia) en cuadros candidatos: muñeca alta con copa = brindis, brazos entre dos cuerpos = abrazo, muchas manos arriba = hora loca. Medida: contra X-CLIP en las 18 ventanas de la fiesta.
467. **Risa en el video, por la boca.** En los cuadros candidatos de video (no solo fotos), los blendshapes de MediaPipe (sonrisa + boca abierta) dicen risa mejor que HSEmotion. Medida: acuerdo con `sonrie` de la 12B en 60 cuadros.
468. **El bebé no tiene cara de emoción.** En bautizos, las caras de bebé no pasan por HSEmotion (no aprendió con bebés): su emoción viene del oído y de las caras de los papás. Medida: el primer bautizo.
469. **El tamaño mínimo de cara según el formato.** `EMO_CARA_MIN` (0,04 del alto) se mide contra el lado CORTO del cuadro: en un video vertical las caras útiles quedaban fuera. Medida: caras medidas en tomas verticales antes y después.
470. **De espaldas, por la pose.** Hombros visibles sin nariz ni ojos (pose) = de espaldas, sin preguntar a la 12B; confirma `espaldas` del detalle. Medida: acuerdo con la 12B en 100 cuadros.

#### Voz, transcripción y quién habla

471. **Los nombres del evento como pista para Whisper.** `motor_whisper` recibe en `initial_prompt` / `hotwords` los nombres de los novios o la festejada y las palabras del rito (lazo, arras, chambelanes, «sí, acepto»). Medida: errores por palabra en el banco de voz (191).
472. **Whisper solo donde hay voz.** `vad_filter` de faster-whisper (Silero VAD ya va dentro) antes de transcribir: la música y el ruido no se vuelven frases. Medida: frases que `es_alucinacion` tira por evento, sin perder votos.
473. **Alucinaciones por sus números, no solo por su texto.** Cada segmento trae `no_speech_prob`, `avg_logprob` y `compression_ratio`: habla poco probable con seguridad baja, o texto que se repite (> 2,4), fuera; hoy solo la lista `ALUCINACIONES`. Medida: 30 segmentos tirados, oídos.
474. **Una palabra dudosa no dispara los votos.** `escenas_ia.tipo_de` da VOTOS, DECLARACION o AMOR solo si las palabras que casan tienen probabilidad ≥ 0,5. Medida: VOTOS falsos fuera de la ceremonia.
475. **Las canciones no son habla.** Un segmento con música fuerte en el oído, sin boca que se mueva y con texto de canción (repetido, rimado) no cuenta: una balada del DJ da «te amo» y «para siempre» (AMOR); también el coro de la misa y el mariachi. Medida: frases AMOR de la fiesta, oídas.
476. **Cuántas voces hay, por toma.** `hablantes.MISMA_VOZ` (0,86 fijo) cambia por un agrupamiento que estima el número de voces de la toma. Medida: 3 tomas de discursos etiquetadas a oído, frases bien asignadas.
477. **La voz del oficiante en todas las tomas.** Las huellas de voz se comparan ENTRE tomas: la que habla en casi toda la ceremonia es el oficiante; su homilía (con palabras de `FE`) baja como voz del 15/30 y su «los declaro» sube (`pasajes_de`, `PESO_PASAJE`). Medida: el 30 min de la boda 14-nov, que eligió una charla del pastor (pendiente 35).
478. **Votos por turnos.** El oficiante dice, el novio repite, el oficiante dice, la novia repite: voces que alternan con textos parecidos = VOTOS aunque las palabras se oigan mal; el tono (F0) separa al novio de la novia. Medida: votos de las bodas 14-nov y 27-nov contra los marcados a mano.
479. **«¿Aceptas…?» anuncia el «sí».** Patrón nuevo en `PATRONES` para la pregunta del oficiante («aceptas», «recibes», «quieres recibir»): el «sí» de la voz siguiente es el segundo exacto. Medida: «sí, acepto» hallados contra los marcados a mano.
480. **La festejada habla.** Cuando la boca de la persona 1 se mueve mientras suena una voz, esa huella de voz es la suya y sus frases en otras tomas valen más (`hablantes.etiquetar` + `gestos`). Medida: frases de la festejada halladas en 3 eventos.
481. **La boca confirma a quien habla.** Antes de poner una voz sobre «su cara», se mira que esa boca se abra y cierre al ritmo de la voz (mandíbula de MediaPipe contra el nivel). Medida: voces puestas sobre una cara callada en el 15/30.
482. **Frases que terminan en risa o aplauso.** Una frase seguida de risas o aplausos «strong» de CLAP en los 3 s siguientes sube su puntaje en `escenas_ia.frases_de`: es la que funcionó en el brindis. Medida: frases elegidas para la voz del 15/30 que la persona deja.
483. **Los nombres bien escritos.** Tras transcribir, «Natali» o «Nataly» se corrigen al nombre escrito del evento antes de usar la frase en títulos. Medida: nombres mal escritos en las frases de 3 eventos.
484. **Groserías fuera.** Las frases con palabras de una lista de groserías o insultos no van de voz original ni de texto (`frases_de`). Medida: frases descartadas por esto en 3 eventos, oídas.
485. **Saludo y despedida de un discurso.** Patrones para el arranque («buenas noches a todos», «quiero decir unas palabras») y el cierre («gracias por acompañarnos», «salud por los novios») marcan dónde empieza y acaba. Medida: discursos cortados a la mitad en el 15/30.
486. **Ritos de bautizo y graduación en la voz.** `PATRONES` por tipo de evento: «yo te bautizo», «renuncian», «padrinos»; «graduandos», «diploma», «generación»; solo con ese tipo. Medida: el primer evento real de cada tipo, antes de encenderlos.
487. **La voz emocionada.** El tono y la fuerza de la voz (cuánto varía el F0, voz quebrada, pausas largas) dan una nota de emoción a cada frase, sin modelo nuevo. Medida: frases que la persona elige o quita en el 15/30.
488. **Las palabras en su sitio.** Contar cuántas palabras de Whisper empiezan en silencio según el VAD: si en tomas con música pasan del 5 %, se reacomodan al borde de voz más cercano antes de cortar. Medida: sílabas comidas en el render (124).
489. **El animador no es un discurso.** La voz que grita en la pista («¡arriba las manos!», «¡que se escuche!») con eco de bocina se marca «animador»: no es voz original salvo en la hora loca. Medida: frases del animador elegidas en el 15/30.
490. **El nombre de la festejada en la frase.** Una frase que dice el nombre de la festejada o de los novios (ya corregido) habla de ellos y sube para la voz original. Medida: frases elegidas que la persona deja.

#### Música y ritmo (Beat This!)

491. **El vals va de 3 en 3.** `musica_ia` cuenta los golpes entre dos compases de Beat This!: en 3/4 los cortes del vals caen cada 3 golpes, no cada 4. Medida: compases de 3 y de 4 en las canciones del estilo romántico.
492. **Los golpes de las plantillas con Beat This!.** `ritmo.py` (librosa o `_golpes_numpy` en el instalado) pasa a los golpes de `musica_ia` para la música de las plantillas. Medida: desfase entre golpe y corte de la referencia en las plantillas.
493. **Tempo doble o la mitad.** Si el tempo sale el doble o la mitad del de `pistas.json` o del resto de la canción, se corrige (el error más común de un detector de golpes). Medida: canciones de tempo conocido (la de 1 min, ~118 lpm).
494. **Sin costuras cada 30 s.** `musica_ia._predecir` corta en trozos de 30 s: se solapan 5 s y se juntan. Medida: golpes duplicados o perdidos en los múltiplos de 30 s, antes y después.
495. **Golpes que siguen el tempo.** Probar en `_picos` un seguimiento por programación dinámica (numpy, sin madmom) en vez de «picos > 0,5»: el piano con rubato no salta. Medida: contra la rejilla de 118 lpm de la canción de 1 min y dos baladas.
496. **Golpe dudoso, corte en la frase.** Donde la probabilidad de golpe es baja (piano libre, intro sin batería) el corte va al cambio de frase y no a un golpe inventado. Medida: cortes en golpes de baja seguridad en las automáticas.
497. **Las frases de la canción, medidas.** `pulido_ia._frases` supone 4 compases: se comprueba con la novedad de `_partes` (hay canciones de frases de 8 o de 2). Medida: cambios de momento que caen a mitad de frase oída.
498. **El ánimo de cada canción con CLAP.** Cada canción agregada a gusto se clasifica sola (romántica con piano, fiesta con batería, mix) con el CLAP de earshot que ya está, para `musica_propia.papel_sugerido`. Medida: papeles que la persona cambia.
499. **Cruces en tonos que casan.** En `musica_propia.aplicar` se prefiere cruzar canciones de tonalidad compatible (croma + perfiles de Krumhansl, sin modelo). Medida: 10 cruces oídos con `escuchar.py` y choques de tono calculados.
500. **Cómo termina la canción.** Se detecta si acaba en golpe seco o en fundido, y la tarjeta final se ajusta a eso. Medida: el final del 1 y el 3 min, oído.
501. **La letra de la canción, una vez.** Whisper transcribe una vez cada canción con letra (guardado como sus golpes): «te amo», «para siempre», «mi niña» quedan con su segundo para coincidir con el beso o el abrazo. Medida: coincidencias en el 3 min y lo que diga la persona.
502. **El corte un cuadro antes del golpe.** Beat This! da el golpe a 20 ms: el corte va al cuadro anterior (se siente a tiempo), no al más cercano. Medida: la persona oye dos versiones del 1 min.

#### El oído (earshot: AST y CLAP)

503. **Más sonidos de emoción.** `oido.CLAP_BUSCAR` suma «people crying and sobbing», «crowd gasping in surprise» y «a crowd going aww»: hoy el llanto y la sorpresa solo salen de las caras. Medida: 20 tomas de ceremonia y entrada, oídas.
504. **Sonidos que marcan un momento.** CLAP busca campanas y cohetes (salida de la iglesia), copas que chocan (brindis), «cumpleaños feliz» o «las mañanitas» cantado (pastel), marimba y mariachi (recepción): una pista más para `_auto_clip`. Medida: la hora de esos momentos en 3 eventos.
505. **«¡Beso, beso!».** Gente gritando a coro + Whisper con «beso» repetido = viene un beso en la fiesta: se marcan los 15 s siguientes. Medida: besos de la recepción hallados.
506. **La escala de CLAP por evento.** El `find` de earshot da un z relativo a LA toma (una toma callada siempre tiene su «mejor momento»): se guardan los parecidos crudos y se comparan en todo el evento, en `mezclar_clap`. Medida: «strong» en el maquillaje (deben ser pocos).
507. **AST fuera si está CLAP.** AST no oyó nada en dos eventos (aplausos 0,07 y 0,09 como mucho): con CLAP no se corre. Medida: el plan en seco igual y los minutos ahorrados.
508. **El segundo exacto del aplauso.** Las ventanas de 8 s cada 4 s se afinan con CLAP en ventanas de 2 s solo alrededor de lo «strong». Medida: error en segundos contra 15 aplausos marcados a oído.
509. **La iglesia por el eco.** La reverberación de la toma (cuánto dura la cola del sonido, en numpy) separa iglesia, salón y exterior: pista de fase cuando la imagen duda. Medida: acierto de fase en las tomas que hoy decide la hora.
510. **Murmullo no es voz.** CLAP «crowd chatter» y «many people talking at once» marcan tomas sin una voz de corrido: no dan voz original. Medida: voces elegidas sobre murmullo en el 15/30.
511. **Los aplausos de este evento como ejemplo.** Los aplausos «strong» confirmados se vuelven el ejemplo de este salón (su huella CLAP) para buscar los demás. Medida: aplausos hallados en la segunda cámara.
512. **Aplausos que no son lluvia ni sartén.** Rivales «rain on a roof», «frying food», «crackling fire»: lo que suena parecido a un aplauso no cuenta. Medida: aplausos «strong» en exteriores y cocina.
513. **El bebé que llora.** En bautizos, CLAP «baby crying» marca esos tramos: ni ambiente bajo la música ni emoción alegre. Medida: el primer bautizo.
514. **El pitido del micrófono.** El acople (un tono agudo fijo que crece) se detecta en el espectro: esa toma no da su audio para voz ni ambiente. Medida: discursos con acople, oídos.
515. **Lo que se oye, dicho a la 12B.** `PROMPT_OYE` suma lo que oyó CLAP («se oyen aplausos y risas») además de la transcripción: ayuda a `fase` y `emocion`. Medida: `banco_ia.py` en tomas con sonido fuerte.
516. **El silencio antes del momento.** En la ceremonia, una bajada de golpe del ruido de la gente seguida de una voz anuncia los votos o el beso. Medida: votos y besos de 2 bodas.

#### Revisión del video final

517. **Un cuadro por plano, no cada N segundos.** `revision_ia.revisar` toma el centro de cada plano (de `tramos_vistos`) en vez de repartir `CUADROS_MAX` 100: ningún plano queda sin mirar. Medida: parte de planos revisados (hoy, en el 15 min, uno cada 9 s).
518. **Más cuadros donde el análisis dudó.** Los planos de tomas con `duda`, segunda pregunta o vista ligera no segura reciben 2-3 cuadros; los ya vistos bien, ninguno. Medida: avisos confirmados por cuadro mirado.
519. **Lo que rompió el estabilizador o el reencuadre.** Se comparan las caras del cuadro final con las del original del mismo segundo: una cabeza que cortó el zoom de `estabilizar` o `reencuadrar` se avisa. Medida: avisos de este tipo en 3 renders, vistos a ojo.
520. **La intro de fotos, después del movimiento.** Cada foto de la intro se mira en su primer y último cuadro del video (tras el acercamiento): cara cortada u ojos cerrados se avisan. Medida: las 8 fotos de 5 intros.
521. **Defectos de cámara lenta y Super Scale.** En planos con Speed Warp, Optical Flow o Super Scale se buscan imágenes fantasma o caras deformadas (CLIP «a distorted, warped image» + salto entre cuadros vecinos). Medida: los lentos de 3 renders, vistos a ojo.
522. **Parpadeos en cámara lenta.** En los planos lentos, MediaPipe busca ojos cerrados de la festejada (en lento un parpadeo dura medio segundo). Medida: los lentos del 1 y el 3 min.
523. **La voz va con la boca.** En los planos con voz original, el movimiento de la boca se compara con la voz del render: un desfase de más de 2 cuadros se avisa. Medida: 10 voces del 15/30.
524. **Ninguna palabra cortada.** Whisper transcribe la pista de voces del render: si la primera o la última palabra de una voz sale a medias o no sale, se marca. Medida: contra el texto de las voces del plan.
525. **La voz se entiende tras el aislamiento.** El texto del render se compara con el de la toma original: si se parecen poco, el aislamiento de voz o la música se comieron la frase. Medida: voces de 2 renders, oídas.
526. **El nombre de la tarjeta final, leído.** PP-OCRv5 (`ocr_local.leer`) lee la tarjeta final y los títulos de nombres del render y los compara con el nombre del evento. Medida: 5 renders con 0 nombres mal.
527. **El editor que mira la hoja.** La 12B (cuando cabe) ve la hoja de contacto del 1 min en 4 imágenes y contesta tres preguntas cerradas: ¿arranca fuerte?, ¿falta un momento?, ¿se repite algo? Medida: acuerdo con la persona en 5 videos.
528. **Marca de agua también en el render.** La revisión final pregunta `texto_encima` en los planos de celular (logo de TikTok o CapCut de un invitado). Medida: tomas de celular de invitados de 2 eventos.
529. **Bordes negros a medias.** Un plano movido o girado que deja una franja negra en un borde (no el cuadro entero, que ya mira `masterizar`) se avisa. Medida: planos enderezados o estabilizados de 3 renders.
530. **El flash en el corte.** Uno o dos cuadros casi blancos (el flash del fotógrafo) justo en un corte parecen un error: se avisan. Medida: los vistos a ojo en la hoja de 3 renders.
531. **La nota de calidad con SigLIP.** `motor.puntaje_hoja` suma la calidad de SigLIP 2 de cada celda (ya cargado) a la luz y el foco medidos. Medida: correlación con la nota que daría la persona a 10 videos.
532. **El momento que el plan pidió, se VE.** Donde el plan puso el beso, el vals o el pastel, CLIP mira el render: si la clave no aparece, el clip quedó con otro tramo (desfase al conformar). Medida: avisos de este tipo en 3 renders.
533. **Cada capítulo empieza con lo que dice su título.** Los primeros 3 s de «Ceremonia» o «Fiesta» se miran con CLIP (`MOMENTOS`) y la fase de su toma: si no casan, aviso (pendiente 36: la ceremonia empezaba con la novia posando). Medida: capítulos de 3 videos largos.
534. **El final es la fiesta.** El último plano antes del fundido se comprueba con CLIP «FIESTA» y la fase de su toma (la regla del final). Medida: los finales de 10 videos.
535. **La festejada en el render.** ArcFace en un cuadro de cada plano dice qué parte del video sale la persona 1; con menos de un 40 % en el 1 min, aviso en la nota. Medida: contra la regla «sus tomas primero».
536. **Las marcas que la persona ignora enseñan.** Si renderiza «lo editado» sin tocar avisos de un motivo (p. ej. «sin cara») varias veces, ese motivo pide dos cuadros malos en vez de uno (`revision_ia.marcar`). Medida: avisos ignorados por render.

#### Combinar IAs y confianza

537. **Cada IA en probabilidad de verdad.** Con el banco de la verdad, cada salida (CLIP por clave, X-CLIP, HSEmotion, CLAP, festejada) pasa a probabilidad real con una curva aprendida (isotónica) guardada en .json: 0,7 de CLIP y 0,5 de X-CLIP ya se pueden sumar. Medida: error de calibración (192).
538. **Sumar señales, no quedarse con la más alta.** `Planificador.emocion` toma el máximo de todo: una sola falsa (la foto impresa a 1,00) manda; pasa a un «o ruidoso» ponderado por lo que acierta cada IA, con premio si dos coinciden. Medida: precisión de los picos de emoción en 3 eventos.
539. **Dos testigos para una clave.** Una clave entra al plan si la dicen dos de: CLIP, X-CLIP, `clave` de la 12B, Whisper y el oído; con uno solo, solo si su probabilidad calibrada pasa de 0,9. Medida: «liga» en la iglesia y «entrada» en la sesión.
540. **Quién acierta más, sin etiquetar.** Con cuántas veces coinciden las IAs en todo el evento se estima cuánto acierta cada una por momento (Dawid-Skene) y se ajusta su peso. Medida: contra lo medido a mano el 3-dic (Gemma 12/16, CLIP 4/16).
541. **La 12B condiciona a CLIP en su toma.** Si el detalle dice `clave` = pastel, el umbral de CLIP para «pastel» en esa toma baja a 0,5 para hallar el segundo exacto; si dice «ninguno», sube a 0,9. Medida: segundo del pastel hallado y pasteles falsos.
542. **La descripción contra la imagen.** El `que_pasa` de la 12B pasa por el texto de CLIP y se compara con los cuadros de la toma: con parecido bajo, la frase es dudosa (inventó el pastel). Medida: 30 descripciones revisadas a ojo.
543. **Los rituales en su orden.** Las claves de la ceremonia (entrada, votos, anillos, arras, lazo, beso, firma, salida) y de la fiesta (vals, brindis, pastel, ramo, liga) se deciden juntas como una cadena en el orden del día (Viterbi), no una por una como `_claves_unicas`. Medida: claves fuera de orden en 3 eventos.
544. **La vista ligera aprende de la 12B de ESTE evento.** Con lo que la 12B ya contestó en el evento se entrena en segundos una cabeza sobre las huellas de CLIP, que decide los cuadros que ella no pudo mirar (DaVinci en la tarjeta). Medida: acuerdo con la 12B en cuadros apartados del mismo evento (entre eventos daba 56 %).
545. **La vista ligera con más eventos.** `recursos/modelos/vista_ligera.json` se reentrena sumando la boda 27-nov, la 28-nov y el XV 21-nov. Medida: acuerdo en un evento que no entró al entrenamiento.
546. **Lo provisional se repasa.** Lo que decidió la vista ligera sin la 12B queda «provisional» y la 12B lo mira cuando cabe (sala de espera, DaVinci cerrado), sin tocar lo que ella ya miró. Medida: provisionales que cambian por evento.
547. **Baile de verdad por cuatro señales.** X-CLIP «baile» + movimiento que se repite + golpes de Beat This! en el audio de la toma + pose que se mueve (esta PC): baile con 3 de 4. Medida: la hora loca del XV (pendiente 43: que no falten bailes).
548. **El beso por tres.** «los declaro / puede besar» (Whisper) + vítores o aplausos (CLAP) + CLIP «beso» en los 10 s siguientes = el segundo del beso con seguridad alta. Medida: besos de 2 bodas contra el segundo marcado a mano.
549. **El brindis por tres.** «salud» (Whisper) + copas arriba (CLIP o pose) + copas que chocan (CLAP) = brindis. Medida: brindis hallados y falsos en 3 eventos.
550. **El pastel por tres.** Canto a coro (CLAP) + CLIP «pastel» + aplausos al final = el corte del pastel con su segundo. Medida: igual, en 3 eventos.
551. **La festejada por tres.** CLIP `festejada` + la persona 1 de ArcFace + el `quien` de la 12B en una nota por cuadro; si chocan, manda ArcFace con la cara grande y CLIP sin cara. Medida: los 29 tramos de la boda 28-nov.
552. **Llanto por tres.** Tristeza en la cara + sollozo en CLAP + lágrimas en el recorte de la cara (sí o no a la 12B) = llanto; con una sola señal no es pico. Medida: los «llanto» de CLIP revisados a ojo.
553. **Cabeza dentro del cuadro: no es «sin cabeza».** Si la pose ve nariz y ojos dentro del cuadro, el «sin_cabeza» de la 12B no tira el tramo (como `_cara_clara` con una cara grande). Medida: la hoja de los 19 cuadros del 14-dic y los torsos de los votos, que sí deben irse.
554. **Las fotos confirman el video.** Las fotos del fotógrafo del mismo minuto (EXIF), con su descripción de Florence-2 o de la 12B, confirman o desmienten el momento de la toma («partiendo el pastel» a las 21:14). Medida: tomas cuyo momento cambia, y si cambian bien.
555. **Varias cámaras, la misma clave.** Una clave vista a la misma hora por dos cámaras sube su seguridad; vista por una sola, sin otra en ±5 min, baja. Medida: la «entrada» de la boda 28-nov (74 archivos con 0,70).
556. **El despegue del dron por CLIP.** La serie de «an aerial photo taken by a drone» (ya está en `FRASES` y en la huella guardada) que sube en los primeros segundos marca el despegue, que sale. Medida: despegues colados en 3 eventos.
557. **El texto encima sin la 12B.** Cuando la 12B no cabe, PP-OCRv5 (ya instalado, en el procesador) confirma marcas de agua y fechas impresas en las tomas de celular. Medida: tomas de WhatsApp o TikTok de 2 eventos.
558. **La gente, por caras y CLIP juntas.** `gente` sube a ≥ 0,7 si YuNet ve una cara grande y baja si CLIP dice gente sin cara ni cuerpo. Medida: letreros, sillas y el vestido colgado del 1 min de la 14-nov (43-48 de 60 s eran cosas).
559. **El peso de cada IA según la cámara.** Lo medido por cámara (189) ajusta el peso de cada IA en esa cámara (CLIP festejada flojo en el gran angular, la 12B floja de noche). Medida: acierto por cámara antes y después.

#### Modelos nuevos que caben, y la IA de DaVinci

560. **La misma 12B, más chica, para cuando DaVinci está abierto.** Una cuantización menor del MISMO Gemma 4 12B (Q3_K_M o IQ4_XS, ~5-6 GB, permiso) entra junto a DaVinci y respeta «solo la grande». Medida: `banco_ia.py` contra la Q4_0, «sirve» y veredicto iguales en ≥ 95 %.
561. **Caber sin bajar nada.** `servidor_llama._cargar` con la parte que ve imágenes (mmproj) en el procesador y la memoria de la conversación (KV) en q8_0: 1-2 GB menos de tarjeta. Medida: segundos por cuadro, memoria y respuestas iguales en `banco_ia.py`.
562. **Florence-2, ya instalada, con cajas.** Florence-2 base también encuentra objetos y frases («the bride», «wedding cake», «rings»): da la caja de la festejada para el vertical y los títulos, y prueba que hay pastel o copas (dentro de `motor_clip.py`). Medida: coincidencia de cajas con YuNet y la pose.
563. **TransNetV2, ya instalada, sobre el material.** `cortes_ia.probabilidades` también en las tomas de invitados: un video de celular que ya viene editado (con cortes o transiciones dentro) se parte o se marca. Medida: videos de WhatsApp de 2 eventos.
564. **Qwen3 1,7B (ya en esta PC) con glosario de bodas.** `ia_local.traducir` lleva un glosario fijo (stiletto = zapatilla de tacón, tiara = corona, bouquet = ramo, veil = velo): no más «tenis de seda con tacón puntiato» (7-dic). Medida: 50 traducciones revisadas.
565. **Objetos con licencia para el instalado.** Un detector de objetos de licencia Apache (D-FINE o RT-DETR con COCO: pastel, copa, cuchillo, mesa, persona; permiso, ~100-200 MB) en vez de YOLO (AGPL, solo esta PC). Medida: claves confirmadas por su objeto.
566. **Profundidad para el estorbo.** Depth Anything V2 Small (Apache 2.0, ~100 MB, permiso) en los cuadros dudosos: lo que tapa está MUY cerca del lente; también mide el sujeto separado del fondo. Medida: estorbos falsos (la mitad de 328, 17-nov).
567. **Valencia y activación en las caras.** El modelo de HSEmotion de valencia y activación (enet_b0_8_va_mtl, ~16 MB, permiso) en vez de 8 clases: una emoción continua para los picos. Medida: picos de emoción contra el banco de la verdad.
568. **El segundo exacto de los sonidos.** PANNs CNN14 con salida por cuadro (MIT, ~300 MB, permiso) da aplausos y risas cada 10 ms. Medida: error de tiempo en 15 aplausos marcados a oído, contra CLAP.
569. **Calidad de la voz y cuánto aislarla.** Un modelo chico en ONNX que puntúa la voz 1-5 (tipo DNSMOS; revisar licencia, permiso) dice qué voz sirve y cuánto aislamiento de DaVinci ponerle (`mezcla.voces_davinci`): nada a un micrófono limpio, mucho en la pista. Medida: 10 voces oídas.
570. **Huella de voz más fina.** ECAPA-TDNN de SpeechBrain (Apache 2.0, ~80 MB, permiso) contra WavLM x-vector en `hablantes`. Medida: frases bien asignadas en el banco de voz.
571. **Whisper grande solo para lo que importa.** large-v3 completo (~3 GB, permiso) re-transcribe solo los ≤ 20 tramos clave (votos, declaración, brindis) que dejó la turbo. Medida: errores por palabra en el banco de voz.
572. **La voz separada de la música para transcribir.** Demucs (MIT, ~300 MB, permiso) separa la voz SOLO como entrada de Whisper en brindis y discursos con música (lo que suena sigue con el aislamiento de DaVinci). Medida: brindis de la fiesta hallados.
573. **Acciones con clases cerradas.** VideoMAE entrenado en Kinetics (licencia no comercial: solo esta PC; ~350 MB, permiso) con sus clases (bailar, abrazar, besar, aplaudir, soplar velas) como rival de X-CLIP en la fiesta. Medida: las 18 ventanas de la fiesta.
574. **Emoción en la voz.** Un modelo de emoción del habla (p. ej. emotion2vec; revisar licencia, permiso) para la voz quebrada y la euforia de los discursos. Medida: frases que la persona deja en el 15/30.
575. **Un CLIP más grande para lo nuevo.** OpenCLIP ViT-H/14 (LAION-2B, MIT; ~4 GB, permiso) solo en eventos nuevos (las huellas viejas no se rehacen). Medida: banco de la verdad contra ViT-L/14.
576. **El gusto de la persona, aprendido.** Una cabeza chica sobre las huellas de CLIP, entrenada con sus FAVORITAS, sus 4-5 estrellas y lo que deja o quita en «Qué entra»: su estética, no la de LAION. Medida: predecir las favoritas de un evento que no entró.
577. **Smart Reframe o el propio: el que deja a la festejada.** Para cada toma del vertical se calculan las dos franjas (Smart Reframe de DaVinci y `vertical.py`) y gana la que deja dentro a la persona 1 de ArcFace. Medida: caras de la festejada cortadas en 3 verticales.
578. **Reconocer caras en el instalado sin ArcFace.** Buscar un reconocedor de caras con licencia comercial (revisar licencia) que le gane a SFace, medido con las caras del XV 21-nov contra ArcFace (no comercial, solo esta PC).

#### Medir la precisión

579. **Banco de la verdad, con las respuestas de la persona.** 300 cuadros de 3 eventos (bodas 14-nov y 27-nov, XV 21-nov) con lo que de verdad pasa (sí o no por clave, quién sale, sirve o no), marcados por la persona en una página rápida (`herramientas/banco_verdad.py`); hoy `banco_ia.py` compara la 12B contra sí misma.
580. **Hoja de cada clave.** `herramientas/hoja_claves.py`: tras analizar, 6 cuadros al azar de cada clave en una hoja (como la de cuadros del 3-dic, hecha a mano): de un vistazo se ve si la «liga» es liga. Medida: precisión por clave y por evento.
581. **Hoja de lo descartado.** Lo mismo con 12 cuadros por motivo de descarte (sin cabeza, estorbo, piso, sin cara): se ven las buenas tiradas. Medida: descartes falsos por motivo.
582. **Prueba de las frases de CLIP.** Antes de cambiar `FRASES`, se recalculan las claves de 3 eventos con lo guardado (`_reclaves`, segundos) y se cuentan por clave; si una clave vieja cambia más de un 10 %, no pasa (lo que se hizo a mano el 14-dic con «niños», «velo» y «agua»).
583. **Cada IA apagada, una a la vez.** `probar_en_seco.py` con cada IA apagada por su interruptor (`TRAILER_CLAP=0`, sin X-CLIP, sin HSEmotion…): la que no cambia ni la nota ni los planos se apaga o se mejora.
584. **Costo y aporte de cada IA.** Una tabla por evento: segundos de cada IA y cuánto cambió el plan sin ella (la anterior), en `avance.py tiempos`.
585. **¿A qué imagen señala `mejor`?** Histograma de la imagen que la 12B elige como mejor instante en 200 tomas: si cae casi siempre en la primera o la última, hay sesgo de posición y se corrige barajando.
586. **La misma pregunta dos veces.** `banco_ia.py` corre dos veces seguidas y cuenta los campos que cambian (con creatividad en cero no deberían; en lotes, sí pueden): el acierto de un campo inestable no vale.
587. **Los cuadros al revés.** En 20 tomas, el detalle con los cuadros en orden inverso: `camara` y `veredicto` deben quedar iguales; si cambian, la 12B no mira el movimiento sino el orden.
588. **Lo «seguro» de la vista ligera, muestreado.** En cada evento, 30 cuadros que la vista ligera dio por seguros pasan por la 12B cuando cabe: el error de lo seguro (1,7-8,5 % medido) se vigila evento a evento.
589. **Acierto por condición y por cámara.** El banco de la verdad, separado por noche, iglesia oscura, contraluz, dron, GoPro y celular: dónde falla cada IA (la 12B de noche, CLIP en exteriores).
590. **Banco del oído, a oído.** 20 fragmentos marcados por la persona con `escuchar.py` (aplausos, risas, llanto, gritos, con su segundo): la precisión de CLAP, que no se juzga con cuadros (pendiente 43).
591. **Banco de voz.** 15 frases escritas a mano (votos, «los declaro», brindis, nombres): errores por palabra de Whisper y frases bien asignadas a su voz.
592. **Error de calibración por IA.** Con el banco de la verdad, cuánto se aleja la probabilidad de cada IA de lo que de verdad acierta: saber si «0,8» es 80 %.
593. **Distancia al momento.** En 15 momentos (beso, anillos, corte del pastel) marcados al segundo, cuánto se aleja el corte del plan del instante real.
594. **Cada corrección, a su IA.** Cuando la persona quita una toma en «Qué entra» o cambia un plano, se anota qué IA lo había puesto (12B, CLIP, X-CLIP, oído): un conteo de culpas por IA y por evento.
595. **Alarma de deriva.** Si en un evento una IA da números muy distintos a los de siempre (CLIP con 5 veces más claves, el oído con 0 aplausos), aviso en el registro: el modelo cambió o se rompió (como AST, que no oía nada).
596. **Un evento de cada tipo antes de encender.** Frases y patrones de bautizo, graduación y cumpleaños quedan apagados hasta medirlos con el primer evento real de cada tipo (el 14-dic no había material).
597. **Prueba ciega con la persona.** Dos storyboards del mismo 1 min (`storyboard.py`), con y sin una IA nueva, sin decir cuál: la persona elige; tres elecciones por mejora antes de dejarla encendida.
598. **Decisiones de una sola señal, contadas.** La nota del plan cuenta las claves y los descartes que decidió una sola IA; debe bajar con las de «Combinar».
599. **Calibrar con unos eventos, medir con otro.** Umbrales, curvas y cabezas se ajustan con dos eventos y se miden en un tercero que no vieron (lo que enseñó la vista ligera: 56 % en Zacapa).
600. **Interruptor y medida para cada una.** Cada mejora lleva su interruptor en `nucleo/mejoras.py` y su antes y después anotado con `mapa_codigo.py anotar ia-tomas nota`, como las 200 de análisis.

## D. Editar y armar videos profesionales (601-800)

#### Historia y estructura

601. **El clímax sobre lo más alto de la canción.** El momento clave más fuerte de cada versión (beso, vals con papá) cae, sin salir del orden del día, sobre el estribillo o la subida mayor: los momentos de antes se estiran o encogen para llegar ahí (`pulido_ia.momentos_a_la_frase`, `zonas_al_compas`; armado, musica). Se nota: el beso llega con la subida, no en una estrofa plana.
602. **La primera mirada.** Boda: el novio que ve a la novia; XV: el papá que ve a su hija ya vestida. Se busca por CLIP («father sees daughter in dress») más la emoción de la cara del que mira, y cierra los preparativos (ia-tomas, `Planificador.zona`). Se nota: el capítulo termina en una lágrima y no en un rímel.
603. **El vestido revelado.** El último plano de preparativos es la festejada lista de cuerpo entero (giro, espejo, puerta que se abre), por CLIP «full body in dress» (`Planificador.zona`, MAQUILLAJE). Se nota: el capítulo tiene un final.
604. **Presentar a cada personaje con un plano limpio.** La primera vez que salen un papá, un padrino o la corte en 15/30 va su mejor plano medio con la cara clara (caras.py: quien se repite cerca de la festejada), no un paso borroso al fondo (`cobertura`). Se nota: se sabe quién es quién antes del brindis.
605. **La coreografía con su plano general.** En el baile de chambelanes o damas, cada cambio de formación (cada 8 tiempos) abre en el plano general y lo de en medio es de la festejada; nunca todo en primeros planos (`_fiesta_al_ritmo`, EN_VIVO). Se nota: se entiende lo ensayado.
606. **La salida como final.** Si hay salida (bengalas, pétalos, la pareja que se aleja, el carro), esa toma de la fiesta gana el final antes que un baile cualquiera (`Planificador.heroe(momentos=("FIESTA",))`, `_toma_final`). Se nota: el video se despide.
607. **Un puente con la hora del día.** Entre ceremonia y fiesta, un atardecer, unas luces que se encienden o el salón que anochece hace de elipsis (CLIP «sunset», «string lights turning on»; armado). No es el plano del lugar: marca el paso del tiempo. Se nota: se siente que llegó la noche.
608. **Cerrar cada capítulo en una mirada.** El último plano de cada capítulo de 15/30 es una cara con emoción alta (HSEmotion) de la festejada o de un familiar (`repartir_zonas`). Se nota: cada bloque deja una emoción y no un plano de mesas.
609. **Prólogo con la sesión previa.** Una carpeta «SESIÓN PREVIA» (preboda, sesión de XV en exteriores) abre el 15/30 antes de los preparativos (pasó antes: respeta el orden real) con su canción suave (material, `repartir_zonas`). Se nota: el largo arranca como película.
610. **XV: la niña que fue.** Una carpeta «INFANCIA» con fotos de niña entra en 15/30 como recuerdo antes de los preparativos, dentro del tope de fotos (≤ 10 %) y nunca en 1 y 3 min (perfiles xv, `Planificador`). Se nota: el momento que hace llorar a la mamá.
611. **Graduación: el instante de su nombre.** Whisper busca el nombre de la graduada en la lista leída y el corte al diploma cae en ese segundo (perfiles graduación, `frases_voz`). Se nota: se oye su nombre y se ve el diploma.
612. **Las mañanitas en vivo.** En XV y cumpleaños, el canto de los invitados al soplar las velas va completo en 15/30 con su sonido real (no de biblioteca), en la toma que ve la cara iluminada (EN_VIVO, oído). Se nota: suena como fue.
613. **Acciones con desenlace.** El ramo incluye quién lo atrapa; el pastel, la primera mordida; el brindis, el trago; la liga, quien la recibe: el tramo no se corta antes del remate (`_tramo_de`, momentos clave). Se nota: ninguna acción queda en el aire.
614. **Un pulso propio por capítulo.** Cada capítulo tiene su largo medio de plano (en el 3 min: preparativos 2,5 s, ceremonia 3,5 s, fiesta 1,3 s; escalado por versión) y la nota del plan dice si se cumplió (`nota_plan`). Se nota: la ceremonia respira y la fiesta acelera.
615. **Una idea por plano en el 1 min.** En el 1 min solo entran planos que se leen en menos de 1 s: sujeto grande, pocas caras, sin grupos confusos (alto y número de caras en caras.json). Se nota: nunca hay que buscar a la festejada.
616. **La ceremonia en tres planos: situación, gesto y manos.** Cada paso (anillos, lazo, arras, comunión) se cubre con general, medio y detalle de las manos cuando hay material (`tipos_de_plano`, `LO_QUE_SE_VE` «hands»). Se nota: el anillo se ve entrando en el dedo.
617. **Después de la intro, gente.** El primer plano de video tras las 8 fotos nunca es decoración (`_es_decoracion` en ese primer hueco). Se nota: el video arranca con alguien.
618. **Calma antes de la fiesta.** Antes del golpe de la fiesta (el segundo 27 del 1 min, `fiesta_f` en 15/30) va un plano quieto de 1-2 s (una mirada, un abrazo) para que el golpe pegue por contraste (`vals_y_fiesta_loca`, `fiesta_final`). Se nota: la entrada a la fiesta explota.
619. **De frente en lo importante.** Si el vals o la entrada tienen una toma de frente, la de espaldas no va; de espaldas solo de paso (cara visible de ella en caras.json). Se nota: en el vals se le ve la cara.
620. **Los dos en cuadro en lo de pareja.** En el beso, el primer baile y los votos se prefiere el plano con las dos caras al de una sola (caras.py, `quien_habla`). Se nota: el novio no desaparece en el beso.
621. **La familia junta una vez.** En 3, 15 y 30 min, al menos un plano de la familia cercana reunida (la foto de familia grabada, la mesa principal) cerca del final (CLIP «family group portrait»). Se nota: la familia se ve en el video que va a ver.
622. **Los abuelos, guardados para lo emotivo.** Un plano de los abuelos (CLIP «elderly grandmother / grandfather») sube de peso en 15/30 y se reserva para la bendición o el baile. Se nota: el detalle que la familia agradece.

#### Ritmo y cortes

623. **El corte adelantado.** Los cortes al golpe caen 1-2 cuadros antes del golpe medido (el ojo ve el corte con retraso); hoy van en el mismo cuadro (`automaticas`, `ritmo.golpes`). Se nota: el ritmo se siente encima y no tarde.
624. **Síncopa.** Uno de cada 4-6 cortes cae en el contratiempo en las estrofas, nunca en el estribillo (`automaticas.replanear`). Se nota: menos metrónomo, más baile.
625. **Baladas: cortar en las notas.** En canciones sin batería (piano, cuerdas), los cortes van a los ataques de nota y a los cambios de acorde de la banda media, no a un pulso que casi no existe (`ritmo.golpes`, `PULSO_MIN`). Se nota: el piano y los cortes respiran juntos.
626. **Cada frase musical termina arriba.** El último plano de cada frase de 4 compases es el más fuerte de esa frase (gesto, sonrisa), no el que tocaba por orden dentro del mismo momento (`pulido_ia._frases`). Se nota: cada frase remata.
627. **Corte en la acción entre dos cámaras.** Con dos cámaras sincronizadas, un gesto empieza en una (levanta la copa) y termina en la otra en el mismo instante (multicámara de 15/30, sincronía por sonido). Se nota: continuidad de cine, sin saltos de tiempo.
628. **Salir cuando el momento se deshace.** El plano termina antes de que la gente salga del momento (mira a la cámara, se separa, se ríe nerviosa), por la caída de la emoción por medio segundo (`_serie`, `_tramo_de`). Se nota: sin colas incómodas.
629. **Ningún plano de 1 a 5 cuadros.** Fuera de las ráfagas a propósito, ningún plano dura menos de 6 cuadros; hoy un recorte, el redondeo de 29,97 o `tapar_huecos` pueden dejarlos (`revision_previa`, antes del render). Se nota: sin parpadeos de otra toma.
630. **El corte no cae en un parpadeo.** Si en el último cuadro del plano que sale o en el primero del que entra la festejada tiene los ojos cerrados, el corte se mueve hasta 3 cuadros (`ojos_cerrados`, hoy solo para fotos). Se nota: nunca una cara fea en el corte.
631. **El vals se corta en vals.** En el vals en vivo de 15/30, los cambios de cámara caen en el tiempo 1 de su compás de 3/4, medido en la música real de la toma (`ritmo.golpes` sobre el audio de la toma). Se nota: los cortes bailan con ellos.
632. **Compás ternario en la música de fondo.** Las canciones en 3/4 o 6/8 se arman en frases de 4 compases de 3 tiempos, no de 4 (`automaticas._compases_limpios`, `pulido_ia._frases`). Se nota: el momento cambia donde cambia la canción.
633. **Sostener antes del drop.** Antes de la caída fuerte de la canción, el último plano se sostiene 1-2 compases sin cortar y en el drop entra la ráfaga (`pulido_ia`, `automaticas`). Se nota: tensión y descarga.
634. **Cortar con las luces de la pista.** En la fiesta, un destello o cambio de las luces del DJ es punto natural de corte si queda a 3 cuadros o menos de un golpe (brillo por cuadro). Se nota: el corte parece hecho por las luces.
635. **El baile baila la canción nueva.** El tramo de baile se desliza hasta 0,5 s para que los saltos y pasos de la gente (picos de movimiento vertical) coincidan con los golpes de la canción puesta encima (`_fiesta_al_ritmo`). Se nota: parece que bailan esa canción.
636. **Un tope de cortes por frase.** Como mucho N cortes por frase de 4 compases según el tempo (por ejemplo 8 a 120 BPM), con aviso en la nota si se pasa (`nota_plan`, `automaticas`). Se nota: rápido sin marear.
637. **La intro de fotos al pulso de la canción.** Los cortes de las 8 fotos de la intro (Zoom y las de composición) van a corcheas del BPM de la canción que suena, no a la cuenta fija 7-6-5-5-5-4-4-4 ni a 40/80 cuadros (`zoom_rapido`, `escalar_cortes`, `intro_fotos`). Se nota: las fotos caen en la música.
638. **El rastro del ojo.** En cortes de menos de 1 s, el centro de interés del plano que entra cae cerca de donde estaba el del que sale (caja de la cara), para que el ojo no salte de esquina a esquina (`variar_por_imagen`). Se nota: ráfagas que se siguen sin esfuerzo.
639. **Ráfagas de un solo momento.** Una ráfaga de planos cortos en un golpe es siempre del mismo momento y la misma escena (`_fiesta_al_ritmo`). Se nota: el golpe cuenta algo, no mezcla iglesia con pista.
640. **El corte del cambio de canción.** Cuando entra otra canción, el corte de imagen va al primer golpe de la nueva y no a mitad del cruce (`cruces_de_musica`, `musica_propia.aplicar`). Se nota: el cambio se siente decidido.
641. **El final desacelera.** En los últimos 8-10 s los planos se alargan (ritardando) hasta la toma de la fiesta que se funde (`_toma_final`). Se nota: un cierre que aterriza.
642. **Ritmo por la energía del plano.** Un plano con mucho movimiento interno dura un golpe menos y uno quieto un golpe más, sobre la misma canción (flujo medido en `_serie`). Se nota: el ritmo se siente parejo aunque los planos no midan igual.
643. **Esconder el salto en un barrido.** Cuando se quita un trozo de en medio de una toma, el corte se pone en un paneo rápido para que no se note (barrido por medio segundo). Se nota: sin saltos dentro de la toma.
644. **El primer plano de cada capítulo, dos compases como mínimo.** Ningún capítulo abre con un plano de un golpe: el primero se queda para situar (`repartir_zonas`, `zonas_al_compas`). Se nota: cada capítulo tiene entrada.

#### Planos, encuadre y continuidad

645. **Aire hacia donde mira.** Al recortar (vertical, acercamiento de quien habla), deja más espacio del lado al que mira la cara (giro de la cabeza), no la centra a ciegas (`encuadre.quien_habla`, vertical.py). Se nota: encuadre de fotógrafo.
646. **Los ojos en el tercio de arriba.** El zoom digital pone los ojos en la línea del tercio superior, sin cortar la barbilla ni dejar techo vacío (`encuadre`). Se nota: plano medio bien compuesto.
647. **Un 4K da dos planos.** Una toma 4K general da también un plano medio de la festejada recortado 1,5× para otro hueco (cuenta como uso: sigue la regla de 2) (`encuadre`, `cobertura`). Se nota: más variedad con poco material.
648. **Cortar cuando sale de cuadro.** Si la festejada sale por el borde, el plano termina en su salida, que es un corte natural (caja de la cara que llega al borde). Se nota: cortes que el ojo ni ve.
649. **Fondos dignos.** CLIP baja el peso de los tramos con letrero de salida, bote de basura, baño, cables o cajas detrás de la festejada (`Planificador.vista`). Se nota: fondos limpios en lo importante.
650. **Sin equipo ni fotógrafos en cuadro.** Los tramos con otro fotógrafo, un flash, un tripié, luces o un muro de celulares delante de la festejada pierden peso en los momentos clave (CLIP). Se nota: el momento sin backstage.
651. **El camarógrafo en el espejo.** En preparativos con espejo, el tramo donde se ve el reflejo de quien graba queda fuera (CLIP «camera operator reflected in mirror»). Se nota: desaparece el error clásico.
652. **Recortar para salvar el plano.** Si lo feo está en el borde (un brazo ajeno, un letrero), un recorte leve (≤ 1,15×) lo saca en vez de tirar la toma (`encuadre`, Transform). Se nota: más tomas buenas.
653. **Lo ladeado a propósito.** En la hora loca y el baile, un plano inclinado de forma constante (holandés) no se descarta ni se endereza: es estilo (ángulo estable contra ángulo que oscila). Se nota: la fiesta conserva su locura.
654. **Marcos naturales para abrir.** Los planos a través de una puerta, un arco o flores que enmarcan a la festejada ganan como apertura de capítulo (CLIP «framed through doorway»). Se nota: aperturas de revista.
655. **Simetría en la iglesia.** Para abrir la ceremonia se prefiere el plano simétrico del pasillo o del altar (simetría izquierda-derecha del cuadro). Se nota: solemnidad.
656. **Gran angular sin caras estiradas.** En tomas de celular con gran angular, los tramos con caras pegadas al borde (deformadas) pierden peso (la lente por metadatos o la deformación medida). Se nota: nadie sale deformado.
657. **La entrada en contrapicado.** En la entrada de XV se prefiere el plano de cuerpo entero desde abajo (CLIP «low angle full body»). Se nota: la quinceañera entra como protagonista.
658. **Multicámara por la cara.** En el vals o el primer baile con dos cámaras, en cada tramo va la que ve más de frente a la festejada (giro de la cara en caras.json). Se nota: siempre se le ve.
659. **La regla de los 180°.** Con dos cámaras a cada lado del pasillo, no se corta de una a otra si los novios cambian de lado en pantalla; si hace falta, con un plano neutro en medio (posición de las caras). Se nota: los novios no cambian de lugar.
660. **Cortar en la mirada.** Si alguien mira fuera de cuadro (la mamá hacia el altar), el plano siguiente es lo que mira, del mismo instante (dirección de la cara y hora). Se nota: miradas que se responden.
661. **Logos comerciales fuera.** Una marca grande en cuadro (cerveza, refresco) baja el peso del tramo, sobre todo en el vertical que va a redes (CLIP «brand logo»). Se nota: ni publicidad gratis ni bloqueos.
662. **Pantallas encendidas.** Un plano cuyo protagonista es una pantalla (proyector, TV) se evita por el moiré, salvo el video de fotos de la festejada como momento propio. Se nota: sin rayas raras.
663. **Todo acercamiento va hacia algo.** Los acercamientos (el de quien habla, el de un plano quieto, el de una foto en 15/30) empujan hacia la cara o las manos, nunca hacia el centro vacío del cuadro (caja de la cara, `encuadre`). Se nota: el movimiento tiene intención.
664. **Planos con capas.** Con el mapa de profundidad (`profundidad.py`), los planos con primer término, sujeto y fondo ganan un poco para abrir y cerrar capítulos. Se nota: imagen con volumen.

#### Cámara lenta y velocidad

665. **Un lento dura 1,5 s como mínimo.** Si el hueco es más corto, el plano va a velocidad normal (`marcar_efectos`, `_elegir_lentos`). Se nota: el lento se lee como lento y no como un error.
666. **Lo que vuela pide lento.** Confeti, pétalos, burbujas, chispas, el pelo y el vestido que gira suben para cámara lenta; la gente que camina hacia la cámara, no (CLIP sobre el tramo). Se nota: lentos que lucen.
667. **Quien habla, nunca en lento.** Un tramo con la boca moviéndose (`encuadre._por_la_boca`) no se pone lento. Se nota: sin bocas de goma.
668. **El lento no arrastra su sonido.** Un plano lento de 15/30 nunca lleva su audio estirado: va solo con música o con el sonido real a velocidad normal debajo (`sonido_en_vivo`). Se nota: sin voces de monstruo.
669. **El slow motion del celular.** Los videos en cámara lenta de iPhone y Android (120-240 c/s guardados con su rampa) se leen por sus metadatos y se usa el tramo lento real (`LENTO_NATURAL`). Se nota: lentos perfectos sin inventar cuadros.
670. **Lento según la velocidad del movimiento.** Lo rápido (ramo, confeti) al 25-40 %; lo suave (caminar, abrazar) al 60-80 %, por el flujo medido (`_poner_lento`). Se nota: cada lento con su peso.
671. **La reacción en lento y la acción a velocidad real.** En el beso o el anillo, la acción va normal y la reacción de la mamá va lenta (`marcar_efectos`, planos de reacción). Se nota: la emoción se alarga donde está.
672. **Un poquito más rápido para dar energía.** En la fiesta, las tomas sin bocas visibles y sin su audio van al 105-110 % (no se nota) para levantar la energía (`poner_rapido`). Se nota: la pista se ve más llena.
673. **Acelerar lo que dura horas.** Una toma fija larga del montaje del salón o del atardecer (más de 60 s, cámara quieta) va al 800-1600 % como timelapse puente en 15/30. Se nota: el paso del tiempo en 3 s.
674. **±8 % de velocidad para que el gesto quepa.** En vez de cortar un gesto para que cuadre con el golpe, se acelera o se frena hasta un 8 % para que termine entero en el golpe. Se nota: gestos completos y al ritmo.
675. **La línea a la cadencia de la mayoría.** Si casi todo está a 24 c/s, el 15/30 va a 24 (y si a 30, a 30); lo de otra cadencia se convierte con Optical Flow solo donde tironea (`calidad.py`). Se nota: paneos sin temblor de cadencia.
676. **El lento no se suma al zoom digital.** Un plano lento sintético y además agrandado (vertical hecho de horizontal, quien habla) pierde peso: los dos juntos ensucian (`calidad`, `_sobran_cuadros`). Se nota: lentos nítidos.
677. **El dron con prisa.** Las aéreas muy lentas (avance casi quieto) van al 120-150 % para que el revelado no se haga eterno; las que dan tirones, más lentas (`_centrar_aereo`, velocidad del dron medida). Se nota: aéreas con intención.
678. **Lento en los giros.** En el vals, la cámara lenta entra en los giros (pico de rotación del movimiento) y los pasos van a velocidad real. Se nota: el vestido vuela en el momento justo.

#### Sonido, voces y ambiente

679. **Tono de sala en los bordes de la voz.** Donde empieza o termina una frase de voz, 0,3-0,5 s del fondo de esa misma toma (sacado de sus pausas) evitan que el sonido caiga a silencio digital (`poner_voces`, mezcla). Se nota: las voces entran y salen sin hueco.
680. **La música baja antes de la primera palabra.** La música empieza a bajar 300 ms antes de la voz y vuelve en 800 ms después, en curva y no en escalón (`bajar_musica`). Se nota: la voz no pelea con la música al empezar.
681. **Un hueco en la música para la voz.** Bajo cada voz, además del volumen, la música pierde 2-3 dB entre 1 y 4 kHz (EQ en la pista de música de Fairlight) (`bajar_musica`, mezcla). Se nota: la voz se entiende sin enterrar la canción.
682. **Paso alto en las voces de cámara.** Las voces tomadas del micrófono de la cámara llevan un corte bajo de 80-100 Hz (golpes, manipulación, aire acondicionado) (`pulir_voz`). Se nota: voces limpias y sin retumbe.
683. **Viento en exteriores.** Una frase con ráfagas de viento (energía grave a golpes) se descarta o se limpia antes de usarla (oído, `frases_voz`). Se nota: votos en la playa que se entienden.
684. **Toses, golpes de micrófono y acoples.** Las frases con una tos, un golpe en el micro o el pitido de un acople (pico agudo sostenido) se evitan o se recortan en el borde (`frases_voz.importa`). Se nota: sin sustos en el discurso.
685. **La risa después del chiste.** En 15/30, tras una frase graciosa de un discurso se deja la risa real del público 1-2 s antes de cortar (oído: risas; `voces_en_vivo`). Se nota: el humor respira.
686. **Foley de la acción vista.** Cuando CLIP ve el brindis, el corcho, el corte del pastel o un cañón de confeti en los cortos sin voz, un SFX discreto del banco (copa, corcho, confeti) va en ese cuadro (`banco_sfx`, carpetas nuevas). Se nota: el 1 y el 3 min suenan a lo que se ve, sin voces.
687. **Ningún SFX encima de una palabra.** Los whoosh y los golpes se mueven o se quitan si caen sobre una palabra en 15/30 (tiempos de Whisper; `banco_sfx.poner`, `sfx.momentos`). Se nota: el efecto no tapa el «sí».
688. **El whoosh viaja.** El whoosh de una transición va de izquierda a derecha o al revés según el sentido del movimiento en el corte (paneo estéreo en Fairlight) (`banco_sfx`). Se nota: el sonido acompaña la imagen.
689. **Canal muerto.** Si una toma trae la voz en un solo canal (solapa en el izquierdo) o un canal mudo, se usa el bueno en los dos (`pulir_voz`, oído). Se nota: nada de voz en un solo oído.
690. **Grabadora externa.** El material acepta audios WAV de grabadora o de solapa; se sincronizan con la cámara por la forma de onda y las voces salen de ahí (material, `poner_voces`). Se nota: votos con sonido de estudio.
691. **El sonido no salta de cámara.** En la multicámara de un discurso o un baile en vivo, la imagen cambia de cámara pero el audio sigue de la mejor fuente todo el tramo (`voces_en_vivo`). Se nota: sonido continuo, como en la tele.
692. **Aislamiento de voz a la medida.** El Voice Isolation va al 60-70 % y no al 100 % (que suena robótico); más fuerte solo en salones muy ruidosos (ruido de fondo medido; `VOZ_AISLAR`, `pulir_voz`). Se nota: voces naturales.
693. **El motor del lente y los clics de la cámara.** El silbido del enfoque o del zoom y los clics de botones en una frase (tono agudo fijo, chasquidos) se miden: esa frase lleva más limpieza o no se usa (oído, `frases_voz`). Se nota: el discurso sin zumbidos.
694. **Música sin letra bajo la voz.** Las voces se colocan donde la canción de fondo es instrumental (partes de `musica_ia`) o se usa una versión instrumental (`ubicar_voces`). Se nota: dos voces nunca se pisan.
695. **Ninguna voz encima de un cruce de canciones.** Una voz no va sobre el cruce entre dos canciones: se mueve antes o después (`cruces_de_musica`, `ubicar_voces`). Se nota: la voz no navega entre dos músicas.
696. **Dinámica por capítulo.** El nivel de corto plazo sube de los preparativos (más suaves) a la fiesta (más fuerte), con el total en -14 LUFS (mezcla, masterizar). Se nota: el video crece también en sonido.
697. **Los mensajes de los invitados, a elegir.** En 15/30, los saludos a la cámara («felicidades, Vale…») forman un bloque propio antes del final, solo si la persona lo enciende (por defecto sigue «solo la prédica») (`elegir_voces`). Se nota: el bloque que la familia ve diez veces.
698. **Los votos sin música, a elegir.** La voz más emotiva de 15/30 puede ir sin música debajo, solo con su sala (`bajar_musica`). Se nota: un silencio que pesa.
699. **La prueba de la bocina del celular.** Antes de entregar se simula la bocina de un celular (filtro 300 Hz-4 kHz) y se mide si las voces siguen por encima de la música (masterizar, oído). Se nota: se entiende también en WhatsApp.
700. **Sincronía labial medida.** En los momentos en vivo largos se compara el movimiento de la boca con la voz y se corrige el desfase de cuadros (`encuadre._por_la_boca` y la envolvente de la voz). Se nota: labios y voz juntos.

#### Música

701. **Acortar la canción quitando una estrofa.** Si la canción dura más que la versión, se quita una estrofa o un coro repetido con un empalme en el compás (mismo acorde), no con un fundido temprano (`alargar_cancion`, `musica_propia`). Se nota: la canción suena entera y termina en su final.
702. **Cruces en tonalidad compatible.** Al pasar de una canción a otra se prefiere la siguiente en una tonalidad vecina (rueda de Camelot) o se cruza en una parte sin melodía (`musica_propia.aplicar`, `musica_ia`). Se nota: cruces que no desafinan.
703. **Cruces de fiesta a tempo.** En el mix de fiesta, la canción siguiente va a ±6 % de tempo (o al doble) y sus golpes se alinean en el cruce de 2,5 s (`CRUCE_FIESTA_S`, `alargar_cancion`). Se nota: suena a DJ y no a salto.
704. **La canción del vals de verdad.** Si la canción del vals (oída en la toma, por huella de audio) está en «Tu música», se ofrece como canción del 3 min (`musica_propia`, oído). Se nota: el tráiler suena a su día.
705. **Una letra que no va.** Se transcribe la letra de la canción elegida y se avisa si habla de desamor, despedida o traición en una boda o unos XV (Whisper sobre la canción; musica). Se nota: nunca la canción equivocada.
706. **La intro de fotos dura lo que la intro de la canción.** El largo de las 8 fotos se ajusta, dentro de un margen, para que el primer video entre en el primer golpe fuerte de la canción (`zoom_rapido`, `musica_propia`). Se nota: el video arranca con la música.
707. **Rotar canciones entre eventos.** El programa recuerda qué canción usó en los últimos eventos del mismo tipo y no repite la misma en el siguiente, salvo que se elija (`musica_propia`, DATOS). Se nota: los clientes no reciben el mismo tráiler con otras caras.
708. **Bajar solo la voz cantada.** Bajo una voz de 15/30, la canción se separa en voz e instrumentos con un modelo local y solo baja la voz cantada (`bajar_musica`). Se nota: la música sigue llena y la voz se entiende.
709. **Falsos finales.** Las canciones con un silencio a media canción no engañan al cálculo del final ni a `_suena` (`musica_propia`, `_final_de_cancion`). Se nota: ningún final antes de tiempo.
710. **Ninguna canción dos veces en el largo.** En 15/30 una canción no vuelve a sonar más adelante, salvo la misma alargada en una plantilla (`seccion_musica`, `musica_propia`). Se nota: el largo no se siente repetido.
711. **Marcadores por sección de la canción.** En la línea, un marcador por estrofa, coro y puente (5-8, no cientos de golpes) para retocar a mano (`musica_ia`, editable). Se nota: la persona edita sabiendo dónde está el coro.
712. **Música por tipo de evento.** `perfiles_evento.json` gana un estilo de música por tipo (bautizo: EMOTIVO; graduación: JUVENIL o épica; cumpleaños: JUVENIL) cuando la persona no eligió (`musica_propia.pistas`). Se nota: un bautizo no suena a antro.
713. **El mejor minuto de la canción.** Con una canción larga, el 1 min usa el tramo de 60 s con más energía y final natural (coro y remate), no los primeros 60 s; salvo la canción de 1 min de la persona (`musica_ia`, `musica_propia`). Se nota: el minuto entero está arriba.
714. **Los silencios de la canción no se rellenan.** Donde la canción hace un silencio a propósito, no va whoosh, riser ni golpe (`banco_sfx`, `sfx.momentos`). Se nota: se respeta la respiración del compositor.
715. **El eco del final en todas las versiones.** Si la canción se corta antes de su final, el 3, 15 y 30 min terminan como el 1 min: fundido con eco que se apaga con la imagen (`_final_de_cancion`, efectos). Se nota: ningún final cortado en seco.
716. **La canción por la duración de la versión.** Para el 3 min se prefieren canciones de 3:00-3:40 que no necesiten cortes ni alargues (`musica_propia.pistas`). Se nota: la canción suena como la escribieron.
717. **El SFX de la intro, en el compás.** El `XV_RAMPA_ZOOM` y el golpe de la intro caen en el primer tiempo fuerte de la canción y no en un cuadro fijo (`sfx`, efectos). Se nota: el golpe de la intro suena dentro de la música.
718. **Empezar la canción a mitad, con frase y subida.** Cuando la canción entra en su coro o a mitad, entra al inicio de una frase con un fundido de 0,5 s o con un riser del banco (`musica_propia.aplicar`, `banco_sfx`). Se nota: nadie nota que la canción no empezó en su principio.

#### Títulos, textos y frases

719. **Nombres con acentos bien escritos.** Al escribir el nombre en el popup, se sugiere la forma con acentos y mayúsculas («maria jose» → «María José») con una lista de nombres en español (popup del nombre, `perfiles`). Se nota: nunca un nombre mal escrito en pantalla.
720. **Nombres largos en dos líneas parejas.** «Ana Sofía de los Ángeles» se parte en dos líneas de largo parecido, sin una palabra sola abajo (`disenar_titulo`, `_escala_frase`). Se nota: títulos de diseñador.
721. **Espacio entre las mayúsculas.** Los títulos en mayúsculas llevan más espacio entre letras que los de minúscula (Text+ «CharacterSpacing») (`png_texto`, `packs.titulo_en_item`). Se nota: letras de cine.
722. **Los signos de verdad.** Las frases de los perfiles y las de Whisper pasan por un corrector de ¡ ¿, comillas «» y rayas (`perfiles_evento.json`, `frase_para`). Se nota: textos correctos en español.
723. **Duración del texto por palabras.** Cada frase dura 0,3 s por palabra más 1,5 s (mínimo 2,5 s), no un fijo de 9 s (`espaciar_textos`, `TEXTOS_LARGOS`). Se nota: ni se queda de más ni se escapa.
724. **El texto no se parte con la escena.** Una frase sale 6-10 cuadros antes de un corte a otra escena, o se queda sobre planos de la misma escena (`espaciar_textos`, `frase_para`). Se nota: el texto no salta de un lugar a otro.
725. **La franja libre durante todo el texto.** El sitio del texto se mide con las caras de todos los cuadros mientras se ve, no solo del primero (caras por cuadro; `legibilidad_plantilla`). Se nota: nadie camina por debajo de las letras.
726. **La animación del texto según el capítulo.** Preparativos y ceremonia con entrada suave (fundido y desenfoque); fiesta con entrada rápida al golpe (`nuevo_texto`, pack). Se nota: el texto tiene el ánimo de la imagen.
727. **Frases en inglés, a elegir.** Un ajuste por evento para frases en español, en inglés o mezcladas (perfiles con sus frases en inglés). Se nota: el estilo que piden muchas quinceañeras.
728. **Tu logo en la tarjeta final.** El logo del fotógrafo (un PNG en Ajustes) va pequeño en la tarjeta final y, a elegir, como marca discreta en una esquina del vertical (textos, entrega). Se nota: cada video vende el siguiente.
729. **Créditos de los proveedores.** Al final del 15/30, a elegir, «Salón · Vestido · DJ · Pastel» en letra pequeña con los datos del evento (`textos_extra`). Se nota: el cliente y los proveedores lo comparten.
730. **Un tamaño mínimo por pantalla.** Ningún texto mide menos del 4 % del alto en horizontal ni del 3,5 % en vertical; se mide antes del render (`_escala_frase`, `revision_previa`). Se nota: se lee en la TV y en el celular.
731. **La zona segura de la TV.** En horizontal, los textos quedan dentro del 90 % central, porque muchas TVs recortan los bordes (`disenar_titulo`). Se nota: nada cortado en la pantalla del salón.
732. **Dos familias de letra por video.** El nombre, las frases y los créditos usan como mucho dos familias; si el pack trae la suya, manda la del pack en todo (`fuente_del_nombre`, packs). Se nota: diseño coherente.
733. **Frases que no se repiten.** El 1 y el 3 min del mismo evento no llevan la misma frase, y los eventos seguidos del mismo tipo rotan las frases del perfil (`frase_para`, perfiles). Se nota: cada video con su voz.
734. **El color de la letra según el plano.** Blanco sobre planos fríos, crema o dorado suave sobre los cálidos (medido en la franja del texto; solo la letra, la imagen no se toca) (`png_texto`). Se nota: el texto pertenece a la imagen.
735. **El 1 min como avance.** A elegir, cuando también se arma el 15/30, la tarjeta final del 1 min dice «La película completa, muy pronto» (`textos_extra`, perfiles). Se nota: el cliente espera el largo.
736. **El hashtag del evento.** A elegir, la tarjeta final lleva el hashtag del evento (#LosXVdeVale), sugerido con el nombre y editable en el popup. Se nota: las fotos de los invitados se juntan.

#### Transiciones, efectos y color (sin romper la regla)

737. **El flash del fotógrafo como transición.** Un destello de flash (1-2 cuadros quemados) al final de un plano se usa como corte o fundido a blanco natural; si no conviene, se recorta (brillo por cuadro). Se nota: una transición que ya venía grabada.
738. **El corte escondido en lo que tapa.** Si algo pasa pegado al lente (una persona, una columna en un paneo), el corte a la toma siguiente se pone ahí; hoy ese cambio grande y cercano solo se usa para descartar. Se nota: transiciones invisibles.
739. **Barrido con barrido.** Dos tomas con paneo rápido en el mismo sentido se unen en el máximo del barrido (barrido por medio segundo). Se nota: el whip pan de los videos de boda caros.
740. **Desenfoque con desenfoque.** Un plano que termina desenfocándose se une con uno que empieza desenfocado y enfoca (nitidez por medio segundo). Se nota: transición suave sin efecto.
741. **Fundidos que duran un tiempo de la canción.** Cada fundido dura un tiempo (o medio) del BPM de esa parte de la canción, no un número fijo (packs, `armar_ref`). Se nota: los fundidos respiran con la música.
742. **Un tope de transiciones vistosas.** Como mucho 2-3 transiciones con efecto (prisma, blur, luz) por minuto; lo demás, corte seco (packs, `whooshes`). Se nota: los efectos vuelven a ser especiales.
743. **La luz entra por la ventana.** Los destellos de luz (overlays) se ponen del lado donde está la fuente de luz del plano (el lado más brillante del cuadro) (`overlays.py`). Se nota: el destello parece de ahí.
744. **Reversa solo con partículas, a elegir.** Pétalos o confeti que caen pueden ir en reversa (suben) para abrir la fiesta, solo si no hay gente caminando en el plano (`poner_rapido`). Se nota: un truco de magia sin gente andando al revés.
745. **Sacudida al golpe, a elegir.** En las automáticas, un golpe fuerte de la fiesta puede llevar una sacudida de 4-6 cuadros (Transform con keyframes, como el estabilizador propio) (`automaticas`, `estabilizar`). Se nota: el drop se siente en la imagen.
746. **Sin destellos en la ceremonia.** Los overlays de luz y los whoosh no van en la ceremonia religiosa: allí solo cortes y fundidos (`overlays`, `banco_sfx`). Se nota: respeto en el altar.
747. **Sin fundidos sobre una boca que habla.** Un fundido entre tomas no tapa una frase que se oye: se corre al final de la frase (`ubicar_voces`, packs). Se nota: no se pierde media palabra en un efecto.
748. **Destellos que no lavan caras.** La zona brillante de un overlay de luz evita la caja de la cara de la festejada (`overlays`, caras). Se nota: la luz adorna y no borra.
749. **Transiciones con dirección.** Una transición del pack que barre hacia un lado se elige según el sentido del movimiento de las dos tomas (`packs`, barrido medido). Se nota: el movimiento sigue de un plano al otro.
750. **Tomas que casan en temperatura.** Dentro de una escena no se ponen seguidas dos tomas con un balance muy distinto (grises y piel medidos); se prefiere la cámara más parecida. Es elegir, no corregir (`variar_por_imagen`, color). Se nota: sin saltos azul-naranja aunque no haya corrección.
751. **El desfase de color de cada cámara, en la nota.** La nota dice «la Sony va más azul que la Canon» y en qué tomas, para que la persona guarde un nodo para esa cámara (`medir_color`, `nota_plan`). Se nota: la persona sabe dónde corregir.
752. **Los nodos de la persona por cámara.** En Ajustes se puede guardar un grado por modelo de cámara (Sony, iPhone…) y cada toma recibe el de su cámara; sigue siendo SU nodo (`ruido._grado_persona`, `drx_nodos`). Se nota: las cámaras casan sin que el programa invente color.
753. **LOG y HDR, avisados.** Las tomas en S-Log, V-Log, C-Log o HLG de celular (planas o lavadas sin conversión) se detectan por sus metadatos y se avisa; sin un nodo de la persona para esa cámara, pierden peso en el 1 min (`hdr.py`, color). Se nota: ningún plano gris en el tráiler.
754. **La piel teñida por las luces de la fiesta.** En un momento clave con otra toma disponible, la de la festejada con la piel verde o magenta (LED del salón) pierde (tono de piel medido; selección, no corrección). Se nota: ella se ve como es.
755. **Sin parpadeo de luz en las ráfagas.** En los cortes rápidos no se alternan planos muy claros y muy oscuros (luz media del tramo) (`_fiesta_al_ritmo`). Se nota: la ráfaga no parpadea.
756. **Fotos de la intro con el mismo revelado.** Las 8 fotos de la intro salen de un mismo estilo de edición (contraste y saturación parecidos), sin mezclar la de Lightroom con la JPG de cámara (`_juzgar_fotos`, intro). Se nota: la intro parece una sola sesión.
757. **El blanco y negro de la persona, por momento.** Si la persona guarda un nodo B/N, va solo en el momento que ella elija (la oración, el prólogo) (`_grado_persona`, perfiles). Se nota: un recurso de autor decidido por ella.
758. **El nodo de la persona, probado antes del render.** Un cuadro de cada cámara con y sin su nodo va a una hoja antes de renderizar, para ver que no quema ni tiñe ninguna cámara (`ruido`, hoja de contacto). Se nota: su color no arruina una cámara inesperada.

#### Formatos, redes y plantillas

759. **En vertical, movimiento vertical.** En 9:16 se prefieren los movimientos hacia arriba o abajo (grúa, dron que sube) a los paneos laterales rápidos, que en lo angosto tironean (`vertical.py`, `como_se_mueve`). Se nota: el vertical fluye.
760. **Un paso más cerrado en el vertical.** Para 9:16 se prefiere el plano un tamaño más cerrado que en horizontal, porque en el celular lo lejano no se lee (`vertical.py`). Se nota: caras que se reconocen en la pantalla chica.
761. **Las caras fuera de la columna de botones.** En el vertical, la cara de la festejada no queda en la franja derecha de abajo donde Reels y TikTok ponen botones y texto (`vertical.py`; la 173 era solo de los captions). Se nota: nadie tapado por el corazón de «me gusta».
762. **Vertical con música propia si la canción tiene derechos.** Si la canción lleva derechos (« - » en el nombre), además del vertical de siempre sale uno con la música original del programa del mismo estilo (`musica_propia`, `renderizar`). Se nota: el reel no se silencia en Instagram.
763. **El vertical sin música para el audio de moda.** A elegir, una copia del vertical solo con SFX y ambiente, para que el cliente le ponga la canción de moda en Instagram (`renderizar`). Se nota: el reel sube con el audio que está sonando.
764. **La resolución de entrega por el material.** Si la mayoría es 4K, el horizontal sale en 4K; si no, en 1080; el vertical siempre en 1080×1920 (`renderizar`, `preajuste`). Se nota: nitidez real, sin inflar ni desperdiciar.
765. **Un perfil de exportación por red.** El vertical también en MP4 H.264 a la medida de Instagram y TikTok (1080×1920, ~16 Mbps), que la red recomprime mejor que el H.265; distinto de la copia liviana para WhatsApp (`preajuste`). Se nota: el reel se ve nítido al subirlo.
766. **La copia para la TV.** Un MP4 H.264 1080 «PARA TV», con nombre sin acentos, que abre cualquier televisión por USB (muchas no leen el MOV H.265) (`renderizar`, `rutas.nombre_entrega`). Se nota: la familia lo ve en la sala sin llamar al fotógrafo.
767. **Modo «same day edit».** Durante la fiesta, con el material hasta la ceremonia, se arma un 3 min rápido (solo CLIP y golpes, sin la IA grande) para proyectarlo esa misma noche (`motor`, armado, `rendimiento`). Se nota: el momento que más vende en bodas.
768. **Hoja de la plantilla: referencia contra resultado.** Una hoja con el cuadro de la referencia y el elegido, lado a lado, por cada hueco (`plantilla_ref`, hoja de contacto). Se nota: se ve de un vistazo qué hueco quedó flojo.
769. **La plantilla en versión corta.** Una plantilla de 60 s da también su versión de 30 s quitando frases enteras de su música (`armar_ref`, `alargar_cancion` al revés). Se nota: un reel más para historias.
770. **Reels del mismo evento con tomas distintas.** Entre todas las plantillas de un evento, una toma ya usada en otro reel pesa menos, como la 347 entre el 1 y el 3 min (`armar_ref.elegir_tomas`, `anotar_usos`). Se nota: cada reel sorprende.
771. **La intro vertical con fotos verticales.** En el 9:16, las 8 fotos de la intro se eligen primero entre las verticales (sin recortar media foto) (`intro_fotos`, `zoom_rapido`). Se nota: fotos enteras en el celular.
772. **Aviso de canción repetida entre reels.** Si el 1 min vertical y una plantilla del mismo evento llevan la misma canción, se avisa antes de armar (`plantilla_ref`, `musica_propia`). Se nota: el cliente no publica dos reels iguales de oído.
773. **El 3 min también en vertical, a elegir.** Además del 1 min, un 3 min en 9:16 con las mismas reglas del vertical (`motor._vertical_1min`, `vertical.py`). Se nota: un video completo para Facebook e IGTV.
774. **Las plantillas ordenadas por cómo quedaron.** Al terminar, las plantillas del evento se ordenan por su nota (la de `nota_plan` y la hoja), para publicar primero la mejor (`receta`, entrega). Se nota: la persona sabe cuál subir hoy.
775. **Un tope de planos con relleno borroso.** En el vertical hecho de horizontales, como mucho un 20 % de planos con el fondo desenfocado de relleno; lo demás, recortado a lo importante (`vertical.py`). Se nota: el vertical parece grabado en vertical.
776. **Lo importante dentro del recorte del perfil.** Caras y nombre del vertical quedan dentro del recorte 3:4 que Instagram enseña en la cuadrícula del perfil (`vertical.py`, textos). Se nota: la portada en el perfil no corta cabezas.
777. **Tu edición se vuelve plantilla.** Tras «Renderizar lo editado», el programa ofrece guardar ese video retocado como plantilla de referencia para eventos futuros (`plantilla_ref`, editable). Se nota: el programa aprende tus mejores reels.
778. **Un final del largo apto para YouTube.** El 15/30 termina con 10-12 s tranquilos de la toma final y la tarjeta, donde YouTube pone sus pantallas finales sin tapar nada (`_toma_final`, `textos_extra`). Se nota: el canal del cliente queda profesional.
779. **Dípticos.** Dos tomas verticales del mismo momento lado a lado en el horizontal (y dos horizontales apiladas en el vertical) en vez de una con relleno (`vertical.py`, `cobertura`). Se nota: se aprovecha el material del otro formato.
780. **Plantilla automática «la transformación».** 3 s de preparativos sin arreglar y, en el golpe, el look final; en el orden del día (`automaticas`, `pulido_ia`). Se nota: el reel de moda, hecho solo.
781. **Plantilla automática «un segundo de cada momento».** Un segundo de cada momento del día en orden, al golpe de la canción (`automaticas`). Se nota: todo el día en 40 s.
782. **Vertical a 60 c/s si el material es de 60.** Si casi todo se grabó a 60 c/s, el vertical sale a 60 (las redes lo aceptan) (`renderizar`, `preajuste`). Se nota: el baile se ve más fluido en el celular.

#### Entrega, revisión y el cliente

783. **Una ficha técnica por video.** Antes de entregar, una ficha: LUFS, pico, resolución, cadencia, duración, nombre y fecha en pantalla, puntaje de la hoja y avisos (`masterizar`, `motor.puntaje_hoja`). Se nota: la persona entrega sabiendo que todo está en regla.
784. **Un borrador rápido con marca de agua.** A elegir, un render en 720p sin reducción de ruido con «BORRADOR» encima, en minutos, para que el cliente apruebe antes del render final (`renderizar`, `preajuste`). Se nota: menos rearmados y el trabajo protegido hasta el pago.
785. **Los cambios del cliente por minuto y segundo.** La persona escribe «1:23 quita a la tía» y el programa encuentra la toma de ese segundo, la prohíbe en ese evento y rearma solo esa versión (`receta`, `que-entra`). Se nota: los cambios se hacen en minutos.
786. **Rearmar un solo capítulo.** Si el cliente pide cambiar solo la fiesta, se rearma esa zona y lo demás queda idéntico (`repartir_zonas`, `armado_en_curso.json`). Se nota: lo aprobado no cambia.
787. **Otra canción sin rearmar todo.** Si el cliente pide otra canción, se recalculan los cortes al ritmo nuevo con las mismas tomas, sin volver a analizar nada (`automaticas.replanear`, `musica_propia`). Se nota: el cambio de canción sale en minutos.
788. **Los bordes del video, cuadro a cuadro.** Los primeros y los últimos 3 s de cada render se revisan cuadro a cuadro (un cuadro suelto de otra toma, un destello, un corte sucio) (`revision_ia`, masterizar). Se nota: el video empieza y termina limpio.
789. **Las reglas, comprobadas en la línea de DaVinci.** Tras armar, la línea real se compara con las reglas (2 usos por toma, fotos solo en la intro de 1 y 3 min, frase sobre su momento, sin voz original en 1 y 3 min), no solo el plan (`revision_previa`, `nota_plan`). Se nota: lo que DaVinci movió no rompe nada.
790. **Lo que el cliente pidió, comprobado.** Por evento, una lista de lo que el cliente quiere ver sí o sí (el baile sorpresa, los abuelos, la llegada en carro), y la nota dice si sale y dónde (`nota_plan`, `que-entra`). Se nota: nadie reclama un momento que faltó.
791. **Lo que el cliente no quiere ver.** Los tramos con un invitado tambaleándose, una caída, un gesto grosero o ropa fuera de lugar quedan fuera (CLIP y la IA de las tomas; `Planificador.vista`). Se nota: el video que la familia enseña sin vergüenza.
792. **Personas que no deben salir.** El cliente puede dar la foto de alguien que no debe aparecer y sus tomas como protagonista quedan fuera (caras.py, como la festejada al revés). Se nota: el ex no sale en el video.
793. **Groserías fuera.** En las voces de 15/30, una frase con una grosería (Whisper) no entra o se corta antes de la palabra (`frases_voz`, `elegir_voces`). Se nota: un video para toda la familia.
794. **El nombre oído contra el escrito.** Si en los discursos se oye «Valeria» y el nombre escrito es «Valery», se avisa antes de renderizar (Whisper, popup del nombre). Se nota: el nombre bien escrito sin depender de la memoria.
795. **Versiones numeradas al reentregar.** Si se rearma un video ya entregado, el nuevo lleva «v2» en el nombre y el anterior no se pisa (`rutas.nombre_entrega`). Se nota: nunca se manda por error la versión vieja.
796. **Archivar el evento con solo lo usado.** Al cerrar un evento, un paquete con los .drp, la música y solo los trozos de toma usados (con 2 s de margen), para reeditar en un año sin el material entero (editable, Media Management). Se nota: el disco no se llena y el evento se puede abrir otra vez.
797. **Datos dentro del archivo.** Cada video lleva en sus metadatos el título («Los XV de Valeria»), el autor (el fotógrafo) y la fecha del evento (`masterizar`, ffmpeg). Se nota: la TV y el celular enseñan el nombre del video.
798. **Capítulos dentro del archivo del largo.** El 15/30 lleva sus capítulos (preparativos, ceremonia, fiesta) dentro del propio archivo, sin el .txt aparte que quitó «solo videos» (`masterizar`, `renderizar.SOLO_VIDEOS`). Se nota: en la TV o en VLC se salta a la ceremonia.
799. **El texto de entrega listo para copiar.** Al terminar, un texto con los videos, su duración y cómo verlos, para que la persona lo pegue en su mensaje al cliente (el programa no envía nada) (`motor`, avisos). Se nota: la entrega se ve profesional en un minuto.
800. **Consejos de grabación para el próximo evento.** Una nota para quien grabó: qué faltó (detalle de anillos, plano general de la iglesia, dron sin despegue) y qué tomas se perdieron por temblor, foco o fondo (`decir_veredictos`, `nota_plan`). Se nota: cada evento sale mejor grabado que el anterior.

## E. Análisis más profundo y metadatos (801-1000)

#### 1. La hora y el orden del día

801. **Milésimas de cada foto.** (B) `_info_foto` lee también SubSecTimeOriginal (EXIF 0x9291) y guarda `hora_ms`: las fotos del mismo segundo (ráfagas a 10 c/s) quedan en su orden real. Se comprueba: en una ráfaga de la Sony las 10 fotos salen en el orden de su número y a ~0,1 s una de otra.
802. **La zona horaria que escribe la cámara.** (B) OffsetTimeOriginal (EXIF 0x9011) y la zona del CreationDate (iPhone, XML de Sony) pasan cada archivo a UTC exacta; `_relojes_basicos` alinea con los MP4 en UTC sin deducirlo de la fecha del archivo. Se comprueba: el beso de una Canon con «-06:00» y el del iPhone caen a ±2 s.
803. **El GPS como reloj patrón.** (B) GPSDateStamp/GPSTimeStamp de las fotos, GPSU del GoPro (150) y la hora del .SRT del dron (149) son hora de satélite: nivel 4 nuevo en `CONFIANZA` (sobre el iPhone) en `analizar_material`. Se comprueba: el desfase de cada celular contra el GPS queda < 1 s en la nota de relojes.
804. **Timecode de hora del día.** (B) El `tmcd` de Sony, Canon y Panasonic en «free run» es un reloj al cuadro: `_info_video` lo guarda (ffprobe `timecode`) y `_alinear_horas` lo prefiere a `creation_time` si coinciden ±1 min. Se comprueba: dos cámaras con TC por Bluetooth dan el mismo desfase que `sincro_audio` ±1 cuadro.
805. **Timecode corrido como orden.** (B) Con TC «record run» (no es hora), su continuidad entre clips de una cámara da el orden exacto y los huecos reales aunque el reloj esté mal (`_relojes_basicos`, paso 3b). Se comprueba: en una cámara sin hora, el orden por TC = el orden por número en el 100 % de los clips.
806. **El reloj que se atrasa durante el día.** (B) Con las coincidencias de sonido ya guardadas en `sincro_audio` (mañana y noche), el desfase de una cámara se ajusta como recta y no como número fijo (`_desfase_archivo`). Se comprueba: una cámara que pierde 40 s en 10 h deja de mover el vals 40 s; la nota dice «deriva 4 s/h».
807. **¿La hora es del inicio o del final?** (B) Algunos celulares escriben `creation_time` al parar: si coincide con la fecha del archivo (el fin) se resta la duración (`_info_video`, campo `hora_es_fin`). Se comprueba: un video de 6 min de la ceremonia deja de empezar 6 min tarde frente a la otra cámara.
808. **Solapes imposibles.** (B) Una cámara no graba dos tomas a la vez: si dos clips del mismo grupo de `_grupos` se pisan, o son dos cuerpos iguales (21) o su reloj está mal, y `_relojes_basicos` lo avisa. Se comprueba: 0 solapes por cámara en la boda 14-nov; un solape forzado a mano sale en los avisos.
809. **La numeración que vuelve a empezar.** (B) DSC09999 → DSC00001 en 101MSDCF, o C0001 otra vez tras formatear: el orden sin hora (`_numero`) usa carpeta DCIM + número + fecha de archivo y reconoce dos tarjetas de una misma cámara. Se comprueba: con dos tarjetas de una A7 III las tomas no se intercalan.
810. **Capítulos de 4 GB unidos.** (B) GoPro GX01→GX02, DJI y cámaras FAT32 cortan una grabación larga: si el fin de una es el inicio de la otra, se marcan `continua_de` para la hora, la densidad y el oído. Se comprueba: la misa de 50 min en 3 archivos cuenta como un solo tramo sin huecos.
811. **AVCHD con la hora dentro del flujo.** (B) Los .MTS/.M2TS no traen fecha en el contenedor: se lee la SEI «MDPM» del primer cuadro (como hace exiftool) o el CLIPINF/*.CPI de la tarjeta; hoy caen a origen «archivo». Se comprueba: una Handycam pasa de «sin hora» a «camara» y su orden cuadra con el número.
812. **Destellos del flash como claqueta.** (N) El flash del fotógrafo sale en el video como un pico de brillo de un cuadro: un segundo filtro en el MISMO ffmpeg de `_medir_video` (split + signalstats con todos los cuadros) los guarda; cruzados con las fotos con «Flash disparado» dan el desfase de la cámara de fotos. Se comprueba: con ≥ 3 destellos que coinciden, el desfase cuadra ±0,2 s.
813. **El sol como reloj.** (B) Con la fecha y el sitio (GPS, o Guatemala por defecto) se calcula la salida y la puesta del sol: una toma de exterior con cielo de día a las 20:30 desmiente su reloj y las de hora dorada se marcan (`luz_pct`, `_relojes_basicos`). Se comprueba: las aéreas del atardecer caen a ±20 min de la puesta calculada.
814. **Fotos y videos del mismo aparato comparten reloj.** (B) Hoy `_camara` separa «iPhone · fotos» de «iPhone · videos»: el desfase hallado por sonido en los videos de un celular (misma marca, modelo y serie) se aplica también a sus fotos. Se comprueba: las JPG del Android del equipo quedan junto a sus videos del mismo minuto.
815. **El día del evento por el nombre de la carpeta.** (B) «14 NOV ZONA 11 BODA» trae el día: si faltan cámaras con reloj de red o dudan entre dos días, el nombre de la carpeta soltada desempata (`_relojes_basicos`, paso 2). Se comprueba: con solo cámaras sin red, el evento sale el 14-nov.
816. **Más nombres que traen la hora.** (B) `_hora_de_nombre` entiende también «2026-11-14 18.30.05» (Dropbox), «VID-20261114-WA0012» (solo el día, con confianza de día), «Screenrecorder-2026-11-14-18-30-05» y «signal-2026-11-14-183005». Se comprueba: una lista de 30 nombres reales con su hora esperada.
817. **Cámara lenta: duración real ≠ duración del archivo.** (B) Un clip S&Q de 120 c/s puesto a 24 dura 5 veces más en el archivo que en la vida: para la hora de fin, los solapes y la densidad se usa cuadros ÷ c/s de captura (27). Se comprueba: un S&Q de 10 s reales ya no pisa la toma siguiente.
818. **El error de cada hora, en segundos.** (B) Además de `CONFIANZA` (0-3), cada archivo guarda `hora_err_s` (GPS ±1, TC ±0,04, sonido ±0,1, nombre ±60, archivo ±horas) y las reglas que comparan horas usan ese margen. Se comprueba: la nota del plan dice «beso 14:02 ±2 s» y ninguna toma se mueve por una diferencia menor que su error.
819. **El contador de disparos ordena las fotos exportadas.** (B) Lightroom renombra «Boda-001.jpg» y a veces quita la hora: el número de disparo de la MakerNote (ShutterCount / ImageNumber, 141) da el orden real de la cámara. Se comprueba: 50 fotos exportadas sin hora quedan en el orden de sus originales.
820. **Las cámaras de siempre, con su reloj recordado.** (B) El ajuste a mano y los desfases medidos se guardan por número de serie en `DATOS/relojes_camaras.json`; en el siguiente evento con ese cuerpo se propone el mismo desfase antes de sincronizar. Se comprueba: el segundo evento con la misma A7 III dice «la A7 III de siempre: +1 h 02 min».

#### 2. Cámaras, lentes y modos de grabación

821. **Cada cuerpo por su número de serie.** (B) BodySerialNumber (EXIF 0xA431), `serialNo` del XML de Sony y el serial de GoPro y DJI separan dos cámaras del mismo modelo en `_camara`/`_grupos` (dos relojes, dos desfases). Se comprueba: un evento con dos A7 III da dos grupos, cada uno con su desfase.
822. **La cámara fija en trípode.** (B) Temblor casi cero y la misma huella `hash` de la vista de principio a fin en una toma larga = cámara fija (la del altar): se marca `fija` como fuente segura de la voz y respaldo de la ceremonia. Se comprueba: la cámara fija de la misa sale «fija» y ninguna de gimbal.
823. **La distancia focal anuncia el plano.** (B) FocalLengthIn35mmFormat (fotos), `com.apple.quicktime.camera.focal_length.35mm_equivalent` y el lente del XML (videos): 14-24 mm general, 85-200 mm cerrado; se guarda `focal35` como desempate del «plano» de la IA. Se comprueba: acuerdo con el «plano» de Gemma en 100 tomas y revisión a mano de las que no coinciden.
824. **Apertura: fondo desenfocado a propósito.** (B) FNumber + focal + distancia de enfoque estiman la profundidad de campo: a f/1.4-2.8 en tele un fondo blando no cuenta como desenfoque y la nitidez se mira en `nitz`. Se comprueba: retratos a f/1.8 dejan de salir «borrosos» en `vista` sin dejar pasar los de foco fallado (136).
825. **La toma ya viene estabilizada.** (B) SteadyShot activo (XML/rtmd de Sony), HyperSmooth (GPMF), modo acción del iPhone, Osmo o gimbal DJI por el `encoder`: el estabilizador propio (`estabilizar.py`, tema armado) solo entra con un temblor medido más alto. Se comprueba: menos planos estabilizados con el mismo temblor en la hoja de contacto.
826. **El giroscopio mide el temblor.** (B) GYRO/ACCL del GoPro (150), la rtmd de Sony (148) o el gimbal del Osmo dan el movimiento real de la cámara sin decodificar; separa en `_temblor_de` «se mueve la cámara» de «se mueve la gente». Se comprueba: en 20 tomas de baile el temblor por giroscopio no sube con la gente y sí con la mano.
827. **La cámara lenta ya grabada.** (B) Sony `captureFps≠formatFps` (S&Q), `com.android.capture.fps`, cámara lenta del iPhone (240 c/s con `full-frame-rate-playback-intent`), DJI 4K120: «ya lenta» (no se ralentiza otra vez) o «rápida para ralentizar» (120 a 24 = 5× sin Speed Warp). Se comprueba: ningún plano S&Q pasa por Speed Warp en el plan.
828. **El ángulo de obturación.** (B) La obturación del XML de Sony y del .SRT de DJI contra los c/s: 1/1000 a 24p (≈9°) da movimiento a saltos, malo en paneos y en cámara lenta suave; se guarda `obturacion_grados`. Se comprueba: las aéreas al sol a 1/2000 salen marcadas y su paneo se ve entrecortado en la hoja.
829. **Perfiles Log reconocidos.** (B) `CaptureGammaEquation` del XML de Sony (s-log3, s-cinetone, hlg), `color_md` del .SRT (D-Log M), C-Log/V-Log por MakerNote o XML, y si no, por la imagen (sin negros, poca saturación): `log` para que se convierta como hoy el HLG (`hdr.py`) y se mida ya convertido. Se comprueba: un S-Log3 deja de medirse «lavado y oscuro» en `luz_pct`.
830. **Bits y croma de cada video.** (B) `pix_fmt` de ffprobe (yuv422p10le, yuv420p): 10 bits 4:2:2 aguanta más corrección y más reducción de ruido; se guardan `bits` y `croma` para el tema color y el guardián. Se comprueba: la FX30 sale «10 bits 4:2:2» y los celulares «8 bits 4:2:0».
831. **Rango completo o limitado.** (B/N) `color_range` (pc/tv) y el histograma (valores bajo 16 en un video que dice «tv»): un celular mal etiquetado llega con negros aplastados; se marca para el «Data Levels» del clip en DaVinci. Se comprueba: un Android «full» deja de dar negros falsos en `_tramos_negros`.
832. **Primarios de color.** (B) `color_primaries`/`color_space` (bt709, bt2020 sin HDR, Display P3 del iPhone): lo que no es 709 se marca para que DaVinci lo interprete bien y no salga desaturado o chillón. Se comprueba: un iPhone en P3 mide la misma saturación que una toma 709 del mismo momento, ya convertido.
833. **Píxeles no cuadrados.** (B) `sample_aspect_ratio` ≠ 1:1 (HDV 1440×1080, adaptadores anamórficos 1,33× y 1,5×, apps anamórficas): se pasa a DaVinci como Pixel Aspect Ratio y las caras y el vertical usan el ancho real. Se comprueba: un clip HDV deja de verse aplastado en la hoja de contacto.
834. **Video entrelazado.** (N, barato) `field_order` y el filtro `idet` de ffmpeg sobre 100 cuadros de los .MTS/.M2TS 1080i: se marca para el desentrelazado de DaVinci y la nitidez y el temblor se miden después. Se comprueba: una Handycam AVCHD da «TFF ≥ 90 %» y deja de verse con peine en la hoja.
835. **El lente de la GoPro y de las cámaras de acción.** (B) El campo de visión del GPMF/udta (Wide, SuperView, Linear) y el modo de la DJI Action: gran angular con distorsión → corrección de lente y la curva del horizonte no cuenta como «torcida» (`vista`: eje/giro). Se comprueba: las GoPro SuperView dejan de salir torcidas.
836. **Open Gate, 4:3 y DCI: lo que sobra para el vertical.** (B) Ancho × alto grabado (3:2 o 4:3 open gate de Panasonic, DJI y Fuji; 4096×2160 DCI): se guarda `area_util` y `vertical.py` sabe que puede recortar más sin ampliar. Se comprueba: un clip 4:3 rinde un 9:16 sin subir el zoom.
837. **Zoom óptico durante la toma.** (B/N) La focal por cuadro de la rtmd de Sony o el cambio de lente del iPhone, o un flujo radial en `_desplazamientos`: tramos «acercándose/alejándose» (el zoom lento al beso sirve; el que va y viene, no). Se comprueba: los tramos de zoom coinciden con lo que se ve en 10 tomas.
838. **Tomas de 360 grados.** (B) Los .insv y .360 (Insta360, GoPro Max) no están en `analizar_material.EXT` pero sí en `motor.VIDEO_EXT`: se listan aparte con el aviso «3 tomas 360 sin exportar: reencuádralas en su app». Se comprueba: una carpeta con .insv da el aviso y la cola cuenta bien.
839. **Los gemelos de la cámara: LRV, LRF y THM.** (B) Los .LRV (GoPro) y .LRF (DJI) son la misma toma en baja: hoy `motor.VIDEO_EXT` cuenta .lrv como video (infla `medir_evento_cola`); se enlazan a su original, sirven para medir rápido sin gastar en proxies, y el .THM es la miniatura. Se comprueba: la cola cuenta solo originales y medir un GoPro de 10 min tarda menos con su .LRV.
840. **El ISO de cada toma anuncia el ruido.** (B) ISO del .SRT, del XML/rtmd de Sony y del EXIF de los celulares que lo escriben: con ISO ≤ 800 `ruido_tomas` puede saltarse; con ≥ 6400 se mide primero. Se comprueba: ISO ≥ 6400 coincide con «ruido alto» de `ruido_tomas` en ≥ 80 % de las tomas.
841. **La temperatura de color de la cámara.** (B) Kelvin del .SRT («ct»), del XML de Sony y el modo de balance EXIF (auto o manual): se guarda `kelvin` y la nota de color dice si dos cámaras de un mismo momento iban a 3200 K y 5600 K. Se comprueba: en la ceremonia, la diferencia anunciada coincide con el tono medido.
842. **Modo Cine del iPhone.** (B) Los videos del modo Cine traen pista de profundidad y decisiones de enfoque: el fondo blando es querido y se sabe a quién enfocó; se guarda `modo_cine`. Se comprueba: esas tomas dejan de perder nota por fondo desenfocado.

#### 3. Calidad de imagen

843. **Nitidez a resolución real.** (N, 3 cuadros) Hoy la nitidez se mide a 192×108 (videos, `_medir_video`) y a 256 px (fotos, `_info_foto`): un 4K apenas fuera de foco pasa por bueno. En los 3 cuadros que ya lee `ruido_tomas` (y en la foto entera) se mide el laplaciano a tamaño completo en la zona más nítida: `nit_real`. Se comprueba: 20 tomas que la persona llama «blandas» bajan y las nítidas no.
844. **Resolución real del video.** (N, 3 cuadros) La energía de alta frecuencia dice si un 4K es un 1080 subido (exportado, app que amplía) o un 1080 es un 720: `res_real`. Se comprueba: un 1080 subido a 4K con ffmpeg da «~1080» y un 4K de cámara «~4K».
845. **Bandas en los degradados.** (N) Escalones en cielos, paredes lisas y humo de 8 bits (huecos en el histograma de las zonas lisas, en `vista`): se marca para no subirle contraste y baja la prioridad. Se comprueba: el humo de la entrada al vals en 8 bits sale marcado y en 10 bits no.
846. **Contraluz en la cara, en video.** (N) Con las caras de `caras.py`, la luz de la cara contra la del cuadro cada 2 s (como ya se hace en las fotos): «cara oscura en contraluz» por tramo. Se comprueba: la entrada a contraluz de la iglesia sale marcada y la misma con luz de frente no.
847. **Luz dura o suave en la cara.** (N) El contraste entre las dos mitades de la cara (sol de mediodía, foco de un lado) da `luz_cara: dura|suave` en `gestos.py`; desempata retratos. Se comprueba: 30 caras de exterior a pleno sol contra 30 a la sombra.
848. **Un canal de color reventado.** (N) Los focos rojos o azules del salón queman un canal sin quemar el brillo (rojo a 255 con poco verde) y la piel pierde detalle: `canal_quemado` por tramo en `vista`. Se comprueba: las tomas de pista con luz roja salen marcadas y las de luz blanca no.
849. **Luz mezclada.** (B) Con el color por zonas ya guardado (`capa`, VERSION 5): dos temperaturas fuertes en el mismo cuadro (ventana azul y foco naranja) → `luz_mezclada`. Se comprueba: las tomas del cuarto con ventana salen marcadas sin releer el video.
850. **El balance de blancos que busca.** (B) En la serie de color cada 0,5 s ya guardada, el tono que salta y vuelve en ≤ 2 s es el balance automático del celular buscando; se marca el tramo (como «exposición que salta», pero de color). Se comprueba: 10 clips de celular que pasan de interior a exterior.
851. **Lente empañado.** (B/N) Contraste bajo en todo el cuadro que sube poco a poco al empezar (al salir del aire acondicionado): con la nitidez de cada 0,5 s ya guardada, y el contraste desde ahora, se marca «empañado». Se comprueba: las primeras tomas de exterior tras un salón frío.
852. **Piel plastificada.** (N) Textura fina de la piel muy baja frente al resto del cuadro (en las caras de `caras.py`) = filtro de belleza o modo noche del celular: baja en planos cerrados. Se comprueba: el mismo rostro con un celular en modo belleza y con la cámara.
853. **El movimiento de la cámara, por su tipo.** (N) De `_desplazamientos` (10 c/s) un modelo global por tramo: paneo, inclinación, acercamiento, giro u órbita (`mov_tipo`), para cortes y empalmes de planos. Se comprueba: 30 tramos etiquetados a mano.
854. **Cuánto se mueve la gente, sin la cámara.** (N) `mov` mezcla cámara y sujeto: restando el movimiento global queda `energia_sujeto`, útil para la hora loca y el baile. Se comprueba: un paneo sobre gente quieta da energía baja y un baile en trípode, alta.
855. **Temblor fino contra balanceo lento.** (N) Partir `_temblor_de` en bandas: balanceo lento (caminar con gimbal, aceptable) y vibración de 4-5 Hz (pulso, que no se arregla bien); se guardan las dos. Se comprueba: las tomas de gimbal caminando dejan de contar como «tiembla».
856. **El foco que viaja a propósito.** (B/N) En `nitz` (la celda más nítida de la rejilla 3×4) un paso suave y único de una zona a otra es un cambio de foco querido (de las manos a la cara), no «foco busca»; se guarda la celda si hoy no se guarda. Se comprueba: 10 cambios de foco de la boda contra 10 búsquedas.
857. **Hacia dónde va la mirada.** (N) Un mapa de saliencia barato (residuo espectral a 64×36) cada 0,5 s en `vista`: dónde está lo que llama la atención cuando no hay caras (pastel, anillos); lo usan el vertical y los títulos. Se comprueba: en planos de detalle el centro de saliencia cae sobre el objeto.
858. **Simetría y líneas que llevan al centro.** (N) La correlación del cuadro con su espejo y las líneas que convergen (pasillo de la iglesia, mesa larga): planos de apertura fuertes, `simetria` en `vista`. Se comprueba: los planos de pasillo central salen arriba en 20 tomas de ceremonia.
859. **Luces de fondo desenfocadas.** (N) Puntos de luz redondos y blandos detrás del sujeto (series, velas): etiqueta de belleza «luces de fondo». Se comprueba: los retratos con series detrás suben en la nota bella de la hoja.
860. **Destellos de lente.** (N) Una franja brillante desde una esquina con contraste que cae: «destello»; al atardecer suma belleza, en interior con un foco resta. Se comprueba: 10 tomas de atardecer y 10 con un foco de frente.
861. **Filtros del celular en video.** (B) Saturación casi cero (blanco y negro), sepia o color exagerado fijo toda la toma, con el color ya guardado: `filtro`, para no mezclarla con lo natural. Se comprueba: un clip en B/N de un invitado sale marcado sin releerlo.
862. **El tono de piel fuera de su línea.** (N) En las caras, el matiz lejos de la línea de piel del vectorscopio (verde o magenta por luz fluorescente): `piel_desviada` para el tema color. Se comprueba: tomas con tubos fluorescentes contra luz de día.

#### 4. Defectos técnicos y archivos raros

863. **Cuadros rotos al decodificar.** (N, gratis) `_medir_video` manda el error de ffmpeg a DEVNULL: contar los errores de decodificación por segundo (bloques verdes o grises de una tarjeta mala) en esa misma lectura y marcar esos tramos. Se comprueba: un MP4 con bytes dañados a propósito marca su tramo y uno sano da 0.
864. **Grabaciones cortadas.** (B) MP4 sin `moov` (batería agotada), .RSV de Sony y .TMP de cámaras: aviso con el nombre, los minutos perdidos y que la cámara los repara al volver a meter la tarjeta; nunca se tocan (`motor.revisar_material`). Se comprueba: un MP4 truncado da ese aviso en vez de «archivo dañado».
865. **Audio y video de distinto largo.** (B) Duración de cada pista en ffprobe: si el audio dura más o menos que la imagen (> 0,2 s), el sonido se corre a lo largo de la toma (celulares de cuadros variables); se guarda `desfase_av`. Se comprueba: un clip reenviado con 0,5 s de diferencia sale marcado.
866. **Píxel caliente de una cámara.** (N) Un punto siempre brillante en el mismo sitio en todos los clips oscuros de una cámara (media de muchos cuadros): se guarda por cámara para corregirlo en DaVinci. Se comprueba: en 10 clips nocturnos de una cámara aparece el mismo punto.
867. **Polvo en el sensor de la cámara de fotos.** (N) Las mismas manchas oscuras y suaves en el mismo sitio de muchas fotos a f/8 o más con cielo o pared lisa (`_info_foto`): se anota por cámara («limpiar el sensor») y la foto baja si la mancha cae en zona lisa. Se comprueba: 20 fotos de exterior de una cámara con polvo.
868. **Esquinas oscuras.** (B) La luz por zonas ya guardada (`capa`) con las cuatro esquinas mucho más oscuras en todas las tomas de una cámara: viñeteo, parasol o filtro mal puesto; aviso por cámara. Se comprueba: una toma con parasol equivocado sale marcada.
869. **Aspas y sombra del dron.** (N) Hélices oscuras en el borde de arriba al volar rápido hacia adelante, o la sombra del dron en el piso: se marca el tramo de la aérea. Se comprueba: 10 aéreas con aspas visibles.
870. **Celulares levantados delante.** (B) Pantallas y brazos de invitados en primer plano en la ceremonia o el vals (CLIP contra las huellas ya guardadas): el tramo baja. Se comprueba: medir que la frase nueva no le roba a otras claves (como «velo» al «lazo») en la boda 14-nov.
871. **Video de segunda generación.** (B) Bits por píxel muy bajos (tamaño ÷ duración ÷ ancho×alto×c/s) + `encoder` «Lavf», «HandBrake» o «CapCut» + sin modelo de cámara: video reenviado o exportado; se marca «copia» y se busca su original (74). Se comprueba: un video de WhatsApp y su original de cámara.
872. **Un video ya editado metido como material.** (B/N) Muchos cortes internos (TransNetV2 de `cortes_ia`), música de principio a fin y `encoder` de editor: es un video terminado (otro tráiler, uno del año pasado) y queda fuera como las plantillas (`rutas.es_video_de_plantilla`). Se comprueba: un tráiler viejo dentro de VIDEOS queda fuera con su porqué.
873. **Grabaciones de pantalla.** (B) Tamaño de pantalla de celular (886×1920, 1170×2532…), sin cámara y con `encoder` de grabador o «ReplayKit»: fuera con su porqué (la #27 solo vio fotos). Se comprueba: una grabación de pantalla del iPhone queda fuera.
874. **El mismo video dos veces.** (B) Misma duración ±0,1 s + el nivel de audio de cada 0,5 s ya guardado casi igual + la misma huella `hash` en 3 puntos: es una copia (otra carpeta, recortada o reexportada); queda la de más calidad. Se comprueba: copiar un clip a otra carpeta no suma una toma.
875. **Barras negras o relleno borroso.** (N, barato) `cropdetect` y bordes borrosos quietos a los lados (videos hechos para historias): se guarda el área real con imagen para el encuadre y `vertical.py`. Se comprueba: un vertical exportado con fondo borroso da solo el área central.
876. **Extensión que miente.** (B) Por los primeros bytes: un HEIC con nombre .jpg (apps que pasan fotos del iPhone) o un MOV con nombre .mp4; el aviso dice «es HEIC con nombre .jpg: expórtala como JPG» en vez de «no se pudo leer». Se comprueba: un HEIC renombrado da ese aviso.
877. **Fotos JPG cortadas.** (B) Sin el marcador final FFD9, o con «image file is truncated» de Pillow (media foto gris de una copia mala): aviso «vuelve a copiarla de la tarjeta» y fuera de la intro. Se comprueba: un JPG truncado a propósito.
878. **Archivos en la nube sin bajar.** (B) El atributo «solo en línea» de Windows (OneDrive, Google Drive): leerlos dispara una descarga lenta o falla; antes de analizar se avisa «42 archivos están en la nube» (`analizar_material.listar`). Se comprueba: una carpeta de OneDrive con archivos sin bajar.
879. **Moiré en pantallas y telas.** (N) Patrones de interferencia en la pared LED del salón o en sacos de rayas finas (energía en una frecuencia estrecha que se mueve): se marca el tramo en `vista`. Se comprueba: tomas de la pared LED del salón.
880. **Saltos dentro de un mismo archivo.** (N) Videocámaras que pausan dentro del archivo (AVCHD) o celulares que juntan clips: un corte duro (TransNetV2) o un salto de TC dentro de un archivo de cámara lo parte en tomas para la hora y los cortes. Se comprueba: un .MTS con 3 pausas da 3 tramos.

#### 5. Sonido del material

881. **Grabadoras de audio aparte.** (B/N) Los WAV y MP3 de Zoom, Tascam, DJI Mic o Rode en las carpetas del evento (hoy no se leen): se listan, se sincronizan con `sincro_audio.ajustar` y se guarda «mejor audio de esta toma = grabadora X desde 12:34». Se comprueba: los votos con micro de solapa se oyen desde la grabadora en la nota del plan.
882. **Canal por canal.** (N) `_medir_video` baja todo a mono (`-ac 1`): medir cada canal (voz, ruido) en cámaras con solapa en el 1 y micro de cámara en el 2, y guardar cuál usar. Se comprueba: en una Sony con receptor inalámbrico se elige el canal de la solapa.
883. **Un canal muerto o en contrafase.** (N) Un canal en silencio (se usa el otro en mono) o L ≈ −R (al sumar se cancela la voz), por la correlación entre canales. Se comprueba: un clip con un canal invertido a propósito.
884. **Huecos y chasquidos.** (N, gratis) En las muestras de 8 kHz que ya lee `_medir_video`: tiras de ceros digitales y saltos de un solo punto (micro inalámbrico que pierde señal) = tramos de audio malos. Se comprueba: un WAV con cortes simulados.
885. **Ganancia automática que bombea.** (N) Celulares que suben el ruido en cada pausa: el piso de ruido sube y baja con la voz; esa voz pesa menos que una de cámara (`_db_audio`). Se comprueba: la misma frase grabada con celular y con cámara.
886. **Roce y golpes en el micrófono.** (N) Ráfagas de graves del micro de solapa contra la ropa y golpes al tocar la cámara: tramos de audio malos dentro de la voz. Se comprueba: 10 frases con roce marcadas a mano.
887. **Qué tan clara se oye la voz.** (N) Relación entre voz directa y eco (C50 aproximado) por pasaje de voz: en la iglesia la cámara cerca del altar gana a la del fondo; `claridad_voz` (tema oido). Se comprueba: la misma frase en dos cámaras, comparada de oído.
888. **Tomas negras con buen sonido.** (B) Una toma negra o al piso de principio a fin (tapa puesta, cámara en el suelo) pero con voz clara queda como fuente de audio de su tramo (`solo_audio`) en vez de tirarse entera. Se comprueba: una toma con la tapa puesta durante los votos.
889. **Sonidos del día.** (N) Etiquetas nuevas del oído CLAP (`oido.CLAP_BUSCAR`): campanas, cohetes, choque de copas, puerta de la iglesia; marcan momentos con su hora. Se comprueba: medir que no le roban a «aplausos» y «música» en la boda 14-nov.
890. **Música en vivo.** (N) Marimba, mariachi o banda en vivo (oído CLAP, y música sin el pulso fijo de una pista grabada): la serenata es un momento propio de la fiesta. Se comprueba: 5 tomas de mariachi contra 5 de DJ.
891. **Las mañanitas y el canto de todos.** (B) En las transcripciones de Whisper ya guardadas («feliz cumpleaños», «las mañanitas») y canto de mucha gente a la vez: marca el pastel en XV y cumpleaños. Se comprueba: el pastel del XV 21-nov queda marcado.
892. **El anuncio del maestro de ceremonias.** (B) «Con ustedes…», «el vals», «el brindis», «la entrada de…» en las transcripciones guardadas: marca el inicio exacto del momento con su hora real. Se comprueba: anuncio y toma del vals quedan a ±10 s.
893. **La curva de energía de la fiesta.** (B) Nivel de ambiente cada 0,5 s + aplausos y gritos del oído, por minuto y sumando cámaras: la hora pico de la fiesta queda guardada en el evento. Se comprueba: la curva sube en la hora loca de la boda 14-nov.
894. **El tempo de la música del salón.** (N) BPM y golpes de lo que suena en cada toma de fiesta (`ritmo.py`): qué tomas bailan rápido o lento. Se comprueba: 10 tomas de pista contra el BPM de la canción que sonaba.
895. **El desfase que crece dentro de una toma larga.** (N) Sincronizar dos cámaras de 50 min al inicio, al medio y al final (`sincro_audio`) y guardar la deriva: la multicámara no se despega al final de la misa. Se comprueba: los labios cuadran en el minuto 45.
896. **La voz del que graba.** (N) Una voz muy fuerte, cercana y con graves de proximidad que no es de nadie en cuadro («muévete», «ya»; `hablantes.py`): ese tramo no sirve para la voz original. Se comprueba: 10 tomas con indicaciones del camarógrafo.
897. **Pista de audio vacía.** (B) Con el nivel ya guardado: pista presente pero toda en cero (micro apagado) cuenta como sin audio, no como «silencio tranquilo». Se comprueba: un clip con el micro apagado.
898. **El tamaño de cada aplauso.** (B) Duración y fuerza de cada aplauso del oído ya guardado: uno de 20 s marca un momento más grande que uno de 3 s; `aplauso_s`. Se comprueba: el beso y la entrada salen con los aplausos más largos.
899. **Ancho de banda real del audio.** (N) Hasta qué frecuencia llega el sonido (≤ 8 kHz = celular comprimido o WhatsApp; 20 kHz = cámara o grabadora): nota de calidad del audio por toma. Se comprueba: un audio de WhatsApp contra uno de la Zoom.

#### 6. Personas y lugares

900. **Los nombres que ya puso el fotógrafo.** (B) Regiones de caras con nombre en el XMP (mwg-rs:Regions de Lightroom y digiKam, MP:RegionInfo de Windows, PersonInImage) cruzadas con las cajas de `caras.py`: los grupos toman nombre («Ana», «Papá»). Se comprueba: una foto etiquetada en Lightroom nombra al grupo entero.
901. **Qué tan segura es la festejada.** (B) La festejada es la cara en más archivos: si la segunda está a menos del 15 %, desempatan quién está al centro de los momentos clave y el vestido, y el aviso lo dice (tema ia-tomas). Se comprueba: en un XV donde la mamá sale casi tanto, gana la festejada.
902. **El cambio de vestido.** (N) El color y la forma de la ropa bajo la cara de la festejada a lo largo del día: la hora del cambio (ceremonia → fiesta) es frontera de momento y momento propio. Se comprueba: un XV con dos vestidos da la hora del cambio ±10 min.
903. **La corte: damas y chambelanes.** (N) Un grupo con la misma ropa que sale junto a la festejada en la entrada y el vals: se guarda como «corte» (`caras.py`). Se comprueba: un XV con chambelanes de traje igual.
904. **Cada persona por su ropa.** (N) Para todos, no solo la festejada (#47): una huella de ropa por persona y evento reconoce al papá o al novio de espaldas. Se comprueba: 20 tomas de espaldas con la persona anotada a mano.
905. **El equipo en cuadro.** (B) Fotógrafos y camarógrafos que salen en las tomas de otra cámara (CLIP contra las huellas guardadas: persona con cámara o gimbal): sus caras salen de los invitados y el tramo baja. Se comprueba: en la boda 14-nov los planos con el fotógrafo delante salen marcados.
906. **Dos que se miran.** (N) Dos caras que se giran una hacia la otra (pose de la cabeza con MediaPipe, ya en `gestos.py`): «se miran» los novios o la festejada con su papá. Se comprueba: 20 tramos de mirada marcados a mano.
907. **Los abuelos.** (N) CLIP sobre el recorte de las caras («persona mayor») de quienes salen cerca de la festejada en tomas clave, para que salgan una vez. Se comprueba: medir aciertos en 30 caras antes de usarlo (como se hizo con «niños», #49).
908. **Mascotas.** (B) Perros y gatos con CLIP contra las huellas guardadas: momento tierno y poco común. Se comprueba: una boda con perro.
909. **La paleta del evento.** (B) Los 3-5 colores de la decoración (tomas de detalle, con el color ya guardado): para títulos y overlays (tema textos). Se comprueba: un XV en rosa y dorado da esos colores.
910. **Luces de pista.** (B) Luz de colores muy saturada que cambia de tono cada segundo en cuadro oscuro, con la serie de color guardada: señal de fiesta que no depende de la hora. Se comprueba: las tomas de pista salen todas y las de iglesia ninguna.
911. **Chispas frías, humo bajo y confeti.** (B) CLIP contra las huellas guardadas: la entrada al vals y el primer baile con efectos, momento clave nuevo en `ia_tomas.FRASES`. Se comprueba: medir que no se come al vals ni a la entrada.
912. **Pantallas del salón.** (B) Una pantalla o proyector mostrando fotos o video (CLIP + rectángulo brillante): es material regrabado y baja. Se comprueba: las tomas del video de recuerdos proyectado.
913. **El plano de situación.** (B) Fachada de la iglesia o del salón, letrero de entrada o exterior sin gente (CLIP, sin leer el texto): abre su capítulo. Se comprueba: en 3 eventos sale una fachada por lugar.
914. **La llegada en carro.** (B) Carro, limusina o carruaje con la festejada o la novia bajando: momento clave nuevo antes de la ceremonia. Se comprueba: medir aciertos en las tomas de llegada.
915. **El vuelo del dron, por su telemetría.** (B) Altura, velocidad, cabeceo del gimbal y rumbo del .SRT (149): cenital, órbita, subida que revela, travelling; despegue y aterrizaje por la altura relativa (regla «aéreas sin despegue»). Se comprueba: 20 aéreas etiquetadas a mano.
916. **El lugar por cómo suena.** (N) El eco de cada sitio (la cola de reverberación en las pausas, con el audio de `_medir_video`): iglesia larga, salón corto, jardín sin eco; separa lugares cuando la luz confunde. Se comprueba: la iglesia y el salón de la boda 14-nov se separan por el eco.
917. **Se apagan las luces.** (B) Una caída fuerte de luz en todas las cámaras al mismo minuto (con la luz ya guardada cada 0,5 s): entrada de la festejada, vals o primer baile. Se comprueba: el apagón del vals del XV 21-nov.
918. **Los lugares que se repiten entre eventos.** (B) La huella CLIP de los planos sin gente de cada salón o iglesia va a un catálogo: al volver a ese salón se reconoce y se sabe qué luz y qué problemas tiene. Se comprueba: dos eventos en el mismo salón.

#### 7. Fotos

919. **Etiquetas de color del fotógrafo.** (B) `xmp:Label` (Rojo, Verde, Morado…) de Lightroom, Bridge, Capture One o Photo Mechanic: se guarda y, si la persona lo define en Ajustes, una etiqueta = favorita o fuera (la #30 solo leyó estrellas). Se comprueba: fotos en verde en Lightroom salen favoritas.
920. **Las palabras clave del fotógrafo dicen el momento.** (B) dc:subject y lr:hierarchicalSubject («ceremonia», «getting ready», «fiesta») pesan en `clasificar`. Se comprueba: fotos con palabra de ceremonia ya no caen en maquillaje.
921. **Las carpetas del fotógrafo dicen el momento.** (B) «01 PREPARATIVOS», «02 CEREMONIA», «03 RECEPCIÓN» (y en inglés) como pista de momento en `clasificar`. Se comprueba: una entrega con carpetas por momento reparte igual que la persona.
922. **Ráfagas por los metadatos.** (B) BurstUUID del iPhone, modo continuo y número de secuencia de la MakerNote, «_BURST001» en el nombre: ráfaga segura sin depender de la dHash (`build_trailers._copia_foto`, tema material). Se comprueba: las ráfagas de la Sony salen iguales que con dHash+tiempo+CLIP y más rápido.
923. **Horquillado de exposición.** (B) Tres fotos del mismo segundo con compensación −2/0/+2 (ExposureBiasValue): queda la de 0 o la mejor medida, las otras son copia. Se comprueba: un horquillado de exterior deja 1 foto.
924. **La misma foto con otro recorte.** (B) Huella CLIP casi igual + misma hora al milisegundo (1) + otra forma (4:5 de Instagram, 1:1): es copia, no foto nueva (la #28 solo ve la misma forma). Se comprueba: el recorte 4:5 deja de ocupar otro lugar en la intro.
925. **El perfil de color de la foto.** (B) ICC AdobeRGB o Display P3 (o ColorSpace «sin calibrar»): la copia para DaVinci (`fotos_derechas.py`) se convierte a sRGB para que no salga desaturada. Se comprueba: una foto AdobeRGB se ve igual en DaVinci que en el visor de Windows.
926. **¿Aguanta el zoom en 4K?** (B) Megapíxeles útiles contra el acercamiento de la intro en 3840 px: una foto de 2 MP se marca «pixelada en 4K» (`intro_fotos.py`). Se comprueba: la marcada se ve blanda en la hoja a 4K.
927. **Blanco y negro y virados.** (B) Fotos en B/N o sepia del fotógrafo (saturación casi cero con el color ya guardado): la intro no mete 1 en B/N entre 7 a color salvo que haya suficientes. Se comprueba: un evento con 20 fotos en B/N.
928. **Collages y marcos.** (B) Varias fotos en una o con marco blanco (CLIP «collage» + bordes rectos internos): fuera de la intro. Se comprueba: un collage de la entrega del fotógrafo.
929. **Panorámicas.** (B) Fotos de forma ≥ 2,2:1: no van recortadas a 16:9 en la intro; se marcan para un paneo. Se comprueba: una panorámica del salón.
930. **Fotos escaneadas de la infancia.** (B) Sin cámara en el EXIF o con escáner (EPSON, CanoScan), bordes de papel y color viejo: «recuerdo» para un bloque de infancia del XV, no foto del día. Se comprueba: 10 escaneadas no caen en «no es el día del evento» sin su porqué.
931. **La sesión previa.** (B) Fotos de OTRO día con la cara de la festejada y una misma cámara: sesión previa o preboda; quedan como «sesión» en vez de tirarse por la fecha (`_relojes_basicos`). Se comprueba: una sesión de 3 días antes queda como sesión.
932. **Live Photos.** (B) El MOV de 3 s pegado a una foto del iPhone (mismo número y `content.identifier`): no cuenta como toma de video. Se comprueba: 30 Live Photos no suman 30 tomas.
933. **Motion Photos de Android.** (B) `GCamera:MotionPhoto` o `MicroVideo` en el XMP: la foto trae un video de 3 s dentro; se anota, no se extrae solo. Se comprueba: una foto con movimiento de Pixel o Samsung.
934. **El mapa de profundidad de los retratos.** (B) Fotos del modo retrato con la profundidad dentro (GDepth de Google, imagen auxiliar MPF del iPhone): recorte de la persona sin IA para el título detrás de la persona (tema efectos). Se comprueba: el recorte coincide con el de la IA en 10 fotos.
935. **Fotos Ultra HDR.** (B) Mapa de ganancia (MPF + `hdrgm`): la foto se ve distinta en el celular que en DaVinci; se anota para que la luz se mida en la imagen base. Se comprueba: una Ultra HDR de Pixel.
936. **¿Dónde enfocó la cámara?** (B) El punto AF de la MakerNote (Sony FocusLocation, Canon AFPointsInFocus, Nikon AFInfo2) contra las caras ya encontradas: AF fuera de toda cara y cara blanda = foco fallado seguro. Se comprueba: 20 fotos con el foco atrás.
937. **Obturación, ISO y flash como pistas.** (B) Exposición más lenta que 1/focal = riesgo de foto movida; ISO alto = ruido; flash directo = luz dura: se guardan y desempatan dentro de la ráfaga. Se comprueba: las fotos a 1/30 con 85 mm coinciden con las movidas.
938. **La foto más trabajada.** (B) Un historial de edición largo (xmpMM:History, capas de Photoshop, «-Edit» en el nombre): el fotógrafo le dedicó más; candidata a abrir o cerrar la intro. Se comprueba: las 5 fotos con más pasos de edición.
939. **El fotógrafo y el segundo fotógrafo.** (B) Artist, Copyright y OwnerName del EXIF más el cuerpo (21): las fotos de cada uno se separan (estilos distintos) y la intro no mezcla 7 de uno con 1 del otro sin necesidad. Se comprueba: una boda con dos fotógrafos.

#### 8. Metadatos que se leen

940. **Un lector de EXIF completo, en la misma apertura.** (B) `_info_foto` ya abre el EXIF y solo toma fecha y cámara: leer de una vez lente, focal, focal 35 mm, f, exposición, ISO, compensación, flash, balance, SubSec, OffsetTime, serie, GPS (IFD 0x8825), Artist e ImageUniqueID (alimenta 1-3, 19, 21, 23-24, 136-137). Se comprueba: 20 fotos contra exiftool, 0 diferencias.
941. **MakerNotes, lo justo por marca.** (B) Un lector mínimo para Canon, Sony, Nikon, Fuji y Apple de 6-8 etiquetas (modo de disparo, secuencia, contador, AF, estilo de imagen, BurstUUID, ContentIdentifier), sin depender de exiftool. Se comprueba: 5 fotos por marca contra exiftool.
942. **El XMP de la foto, entero.** (B) `metadatos._leer_jpg` ya separa el paquete: leer Label, dc:subject, lr:hierarchicalSubject, xmp:CreateDate, photoshop:DateCreated, xmpMM (DocumentID, OriginalDocumentID, DerivedFrom, History), crs:HasSettings y las regiones de caras. Se comprueba: una foto de Lightroom con todo puesto.
943. **El .xmp aparte de los VIDEOS.** (B) Bridge, Premiere y Photo Mechanic dejan «C0001.xmp» junto al video con estrellas, etiqueta de color y palabras (la #30 solo leyó el de las fotos): las estrellas de la persona en un video mandan igual. Se comprueba: un video con 5 estrellas en Bridge entra como favorito.
944. **Las claves de Apple.** (B) En los MOV del iPhone: `location.ISO6709`, `camera.lens_model`, `focal_length.35mm_equivalent`, `software`, `content.identifier`, `full-frame-rate-playback-intent`, `live-photo.auto` (ffprobe las da en tags; lo demás con `metadatos._atomos`). Se comprueba: un MOV de iPhone 17 da las 7.
945. **La pista de metadatos del iPhone por cuadro.** (B) La pista `mebx` trae las caras que detectó la cámara, el enfoque y el lente por cuadro, sin decodificar imagen: caras sin IA en los clips del iPhone. Se comprueba: esas caras contra las de `caras.py` en 10 clips.
946. **Las claves de Android y Samsung.** (B) `com.android.capture.fps`, `com.android.version`, `©xyz` (ubicación) y, en Samsung, `smta`/`svss` (súper cámara lenta) y el bloque `SEFT` del final del archivo. Se comprueba: un clip de súper cámara lenta de Samsung sale «grabado a 240».
947. **El XML de las cámaras Sony.** (B) «C0001M01.XML» (en M4ROOT/CLIP o junto al MP4): modelo, serie, lente, gamma, captureFps, CreationDate con zona, tabla de TC y GPS; si se copió solo el MP4, buscar si el mismo XML va dentro del MP4 (comprobar con un archivo de la A7). Se comprueba: coincide con el menú de la cámara en 5 clips.
948. **La rtmd de Sony.** (B) La pista de metadatos por cuadro de los XAVC: foco, iris, ISO, focal y, en cámaras nuevas, giroscopio (26, 37), sin decodificar imagen. Se comprueba: la focal por cuadro sigue un zoom hecho a propósito.
949. **El .SRT del dron.** (B) `DJI_0001.SRT` junto al MP4 o la pista de subtítulos de dentro (`-map 0:s`): latitud, longitud, altura relativa y absoluta, ISO, obturación, f, EV, Kelvin, perfil de color y zoom por cuadro. Se comprueba: la altura del despegue empieza en 0 m en 10 vuelos.
950. **El GPMF de la GoPro.** (B) La pista `gpmd` (formato KLV, lector propio de ~150 líneas): GPS, GPSU (hora UTC), acelerómetro, giroscopio, ISO, obturación, balance, caras, escena y HiLight. Se comprueba: la hora GPSU contra el reloj del celular del mismo instante.
951. **MXF de cámaras de cine.** (B) Canon XF y Sony XDCAM/FX: modelo, serie, lente, ganancia, TC y marcas OK/NG del clip (ffprobe + el XML de la tarjeta). Se comprueba: un clip de C70 o FX6.
952. **Las marcas del camarógrafo.** (B) Shot Mark 1/2 de Sony (en su XML), OK/Check de Canon, HiLight de GoPro (`HMMT`): lo que el camarógrafo marcó al grabar es favorito y la marca da el segundo. Se comprueba: un clip con Shot Mark llega favorito en ese segundo.
953. **Los índices de la tarjeta.** (B) MEDIAPRO.XML y CUEUP.XML de Sony, las listas de AVCHD (PLAYLIST/*.MPL, CLIPINF/*.CPI), el .THM de Canon: orden, fechas y marcas de toda la tarjeta aunque el MP4 se haya renombrado. Se comprueba: una tarjeta Sony copiada entera.
954. **Guardar el ffprobe entero.** (B) `_info_video` ya pide `-show_format -show_streams` y se queda con poco: guardar el JSON comprimido por archivo (rango, primarios, bits, campos, SAR, bitrate, handler, perfil, canales, TC) para que ninguna medida de cabecera futura vuelva a llamar a ffprobe. Se comprueba: ninguna medida (B) nueva abre el video.
955. **La cadena de edición del archivo.** (B) EXIF Software, XMP CreatorTool, xmpMM:History y `encoder`/`handler_name` del MP4 («Lavf», «HandBrake», «Adobe Premiere», «DaVinci Resolve», «CapCut», «InShot»): original de cámara o exporte (71, 72). Se comprueba: 10 videos exportados contra 10 de cámara.
956. **Fechas del XMP cuando el EXIF viene borrado.** (B) Exportes «solo copyright» y apps borran DateTimeOriginal: `xmp:CreateDate`, `photoshop:DateCreated` o `exif:DateTimeOriginal` dentro del XMP la recuperan antes de caer al nombre o a la fecha del archivo (`_info_foto`). Se comprueba: fotos exportadas sin EXIF recuperan su hora.
957. **Etiquetas de Windows en las fotos.** (B) XPKeywords y XPComment (EXIF 0x9C9E y 0x9C9C), lo que escribe el Explorador cuando la persona etiqueta: pistas de momento o «favorita». Se comprueba: poner «ceremonia» en Propiedades y verlo usado.
958. **Una pasada de cabeceras primero.** (B) Antes del análisis pesado, leer solo el principio y el final de cada archivo (EXIF, moov, XML, SRT): en segundos se sabe qué cámaras, horas y huecos hay, y la sala de espera lo muestra (`motor.examinar_origen`). Se comprueba: 800 archivos en < 30 s en disco rápido.
959. **IDs únicos para emparejar.** (B) ImageUniqueID, ContentIdentifier de Apple y DocumentID del XMP emparejan foto↔Live Photo, original↔exporte y copias sin comparar imágenes. Se comprueba: los pares por ID = los pares por dHash en la boda 14-nov.
960. **Lo que la persona marcó en DaVinci.** (B) Además del color de clip (#90): banderas, Good Take, palabras clave, marcadores y notas que puso en el media pool del evento se leen al rearmar (`GetMetadata`, `GetMarkers`, `GetFlagList`). Se comprueba: una bandera roja en un clip lo deja fuera al rearmar.

#### 9. Metadatos que se escriben

961. **Los campos de DaVinci que hoy quedan vacíos.** (B) En `build_trailers.metadatos_davinci`: «Camera #» (A, B, C por cuerpo), «Reel Name», «Angle», «Shot», «Take», «Day / Night», «Location», «Lens Type», «Camera Type», «Camera Serial #», «ISO», «Shutter», «White Point (Kelvin)», «Date Recorded» (hora corregida) y «Good Take». Se comprueba: `GetMetadata()` de 5 clips y un Smart Bin por cámara.
962. **Marcadores en los clips del media pool.** (B) `MediaPoolItem.AddMarker` con color: el beso en 0:44, el mejor segundo, los tramos malos en rojo; se ven en el visor de origen al retocar (no en la línea: eso es la #135). Se comprueba: los marcadores coinciden con `receta.cortes` en 10 clips.
963. **La hora real dentro del archivo.** (B) `trailer:horaReal`, `trailer:desfase` y `trailer:origenHora` en el bloque XMP propio (fotos) y en el comentario y el Xtra (videos), sin tocar DateTimeOriginal: otra lectura sabe la hora buena sin recalcular. Se comprueba: `metadatos.py leer` muestra la hora real.
964. **Las caras dentro de la foto.** (B) Regiones `mwg-rs:Regions` con el rectángulo de cada cara y su nombre (la festejada, «Persona 2» o el del fotógrafo, 100): Lightroom, digiKam y Fotos de Windows muestran quién sale. Se comprueba: abrir 5 fotos en digiKam.
965. **La ubicación en las fotos sin GPS.** (B) Con el recorrido GPS de los celulares por hora, las fotos de cámara sin GPS reciben `exif:GPSLatitude/Longitude` en el bloque propio y marcado. Se comprueba: el mapa de Lightroom pone las fotos en la iglesia y en el salón.
966. **El evento en campos IPTC.** (B) `Iptc4xmpExt:Event` («XV de Ana»), `photoshop:City`, `Iptc4xmpCore:Location`, `dc:creator` y derechos (el negocio, de Ajustes) en fotos; `©day`, `©ART` y `cprt` en videos. Se comprueba: Propiedades de Windows muestra autor y derechos.
967. **Palabras clave en árbol.** (B) `lr:hierarchicalSubject` «Tráiler|Momento|Ceremonia», «Tráiler|Personas|Festejada», «Tráiler|Calidad|Fuera»: un árbol limpio en Lightroom y Bridge que no se mezcla con las palabras del fotógrafo. Se comprueba: importar la carpeta en Lightroom.
968. **Etiqueta de color por veredicto.** (B) `xmp:Label` (Verde sirve, Rojo fuera, Morado momento clave) solo si la foto no trae etiqueta propia, anotada en el bloque para poder quitarla. Se comprueba: Bridge muestra los colores y los de la persona no cambian.
969. **«Usada en…» después del armado.** (B) Cada archivo que entró a un video recibe `trailer:usadaEn` («TRAILER 1 MIN 0:12») y la etiqueta «usada en el tráiler»: la persona filtra lo usado en el Explorador. Se comprueba: `buscar.py usada 1 min` da los mismos archivos que la línea.
970. **XMP aparte para lo que no se puede tocar.** (B) Videos con la cabecera delante (faststart: `metadatos.escribir` devuelve False), .MTS, .MXF, .AVI, .MKV: un «video.xmp» al lado con lo mismo; ningún archivo queda sin metadatos. Se comprueba: contar los archivos sin metadatos tras analizar = 0.
971. **Marcadores para otros editores.** (B) En ese .xmp aparte, `xmpDM:markers` con inicio, duración y nombre de cada tramo bueno y clave: Premiere los muestra al importar. Se comprueba: importar 3 clips en Premiere.
972. **Lo que el video ya traía no se pisa.** (B) `_moov_nuevo` hoy reemplaza el ©nam, ©cmt, desc y keyw que ya existieran (de la cámara o de la persona): se conservan como ya se conservan las estrellas ajenas del Xtra. Se comprueba: un video con título puesto a mano lo mantiene tras analizar.
973. **Capítulos en los videos largos terminados.** (B) Tras el render de 15/30 min, un remux sin recomprimir con capítulos (Preparativos, Ceremonia, Fiesta, con su minuto) en `entrega/renderizar.py`: VLC, QuickTime y el celular saltan de capítulo. Se comprueba: `ffprobe -show_chapters` da el minuto de cada capítulo igual que la línea.
974. **Los datos del video terminado.** (B) Título, fecha del evento, autor y derechos del negocio y una descripción (versión del programa, plantilla, canción, -14 LUFS medidos) dentro del MOV final (tema entrega). Se comprueba: Propiedades de Windows del TRAILER FINAL.
975. **La lista de fuentes del video terminado.** (B) Junto al .drp en `PLANTILLAS DE LOS VIDEOS`, un CSV con cada plano (archivo original, TC de entrada y salida, segundo en el video): el original de un plano en segundos. Se comprueba: 10 planos al azar contra la línea.
976. **El origen dentro de cada copia del programa.** (B) Fotos derechas, capturas de la intro y proxies llevan `trailer:original` (nombre, tamaño, hora real y segundo de la toma): desde una copia se llega al original. Se comprueba: leer una captura de la intro y abrir su toma.
977. **Etiquetas de Finder en Mac.** (B) En Mac, los momentos y «favorita» como etiquetas de Finder (`com.apple.metadata:_kMDItemUserTags`) y el resumen como comentario de Spotlight (tema mac). Se comprueba: buscar «Ceremonia» en Finder.
978. **Quitar lo que escribió el programa.** (B) Una orden por carpeta (`metadatos.py restaurar --carpeta`) devuelve cada archivo a su cabecera de `.trailer/original` y quita los flujos `:trailer`, para entregar originales limpios; nunca toca un byte de imagen ni borra archivos de la persona. Se comprueba: la huella de cada archivo = la de antes de analizar.
979. **El XMP de la foto no pasa de 64 KB.** (B) Un segmento APP1 admite ~65 500 bytes: si la foto ya trae un XMP grande (DxO 17 KB, Lightroom con historial), el bloque propio se acorta o va como ExtendedXMP sin romper la foto (`metadatos._escribir_jpg`). Se comprueba: una foto con 60 KB de XMP queda legible en Windows y Lightroom.
980. **Comprobar que la imagen quedó igual.** (B) Tras cada escritura, la huella de unos MB del `mdat` (videos) o del escaneo JPEG (fotos) contra la de antes; si cambia, se restaura y se avisa. Se comprueba: el registro de 800 archivos dice «imagen intacta» en todos.
981. **Hoja del material para Excel.** (B) `.trailer/material.csv` con una fila por archivo (hora real, cámara, momento, estrellas, nitidez, luz, temblor, porqué fuera): se abre sin el programa. Se comprueba: filtrar «fuera» en Excel da lo mismo que «Qué entra al video».
982. **Resumen de la carpeta al pasar el ratón.** (B) Solo si la carpeta no tiene `desktop.ini` propio: un InfoTip «XV de Ana · 342 fotos · 58 videos · analizado 14-dic · 12 fuera». Se comprueba: pasar el ratón sobre la carpeta en el Explorador.

#### 10. Guardar y no perder el análisis

983. **Una segunda llave por contenido.** (B) Además de «nombre|tamaño» (`_clave`), una huella del primer y el último MB + la duración: un archivo renombrado y copiado a exFAT (sin flujo NTFS ni ficha) encuentra su análisis, y dos «C0001.MP4» de eventos distintos no se confunden. Se comprueba: renombrar y copiar a una memoria exFAT no vuelve a analizar.
984. **En Mac, atributos extendidos.** (B) `_incrustar` solo funciona en NTFS: en Mac el mismo JSON va en un xattr (`com.cinemaproductions.trailer`), que viaja al mover el archivo en APFS. Se comprueba: mover una carpeta en el Mac y reabrir sin volver a analizar.
985. **El análisis junto al video terminado.** (B) Una copia de la ficha del evento en `EVENTO TERMINADO - <evento>/PLANTILLAS DE LOS VIDEOS`: meses después, con el material en otro disco, rearmar no analiza. Se comprueba: borrar la caché y rearmar desde esa carpeta.
986. **El catálogo de todos los eventos.** (B) En DATOS un índice liviano (evento, archivo, momento, estrellas, huella CLIP) de cada evento analizado: `buscar.py` encuentra «el mejor beso de todas las bodas». Se comprueba: buscar en 3 eventos a la vez.
987. **`material.json` más chico.** (B) Medir su tamaño y su tiempo de carga; las series de cada 0,5 s van compactas (enteros de 8 bits, gzip) o en un archivo por evento. Se comprueba: carga < 0,5 s con 3 eventos y las mismas notas.
988. **El reexporte hereda lo que no cambia.** (B) Una foto reexportada de Lightroom (mismo DocumentID u OriginalDocumentID, o misma dHash y hora) con otro tamaño: se vuelven a medir solo luz y nitidez; la IA, las caras y el momento se heredan. Se comprueba: reexportar 50 fotos se analiza en segundos.
989. **Qué medidas tiene cada archivo.** (B) Un inventario por archivo de cada medida con su versión propia (como `ruido_tomas.VERSION` o `GESTOS_V`): se completa solo lo barato que falte, nunca se sube la VERSION general. Se comprueba: `avance.py` dice «faltan 0 de 14 medidas baratas».
990. **Completar lo barato mientras espera.** (B) En la sala de espera, con el material ya analizado, la pasada de cabeceras (158) llena los campos nuevos de lo viejo en prioridad baja, sin abrir imágenes. Se comprueba: un evento de 800 archivos se completa en < 1 min.
991. **Una tira de cuadros guardada.** (N) Los cuadros que el análisis ya decodifica, guardados chicos (160 px, JPG) en `.trailer`: la hoja de contacto, una pregunta nueva a la IA o una revisión no vuelven a decodificar el 4K. Se comprueba: los MB por evento y el tiempo de una pregunta nueva.
992. **La huella de audio guardada.** (N, gratis) La envolvente del sonido que ya lee `_medir_video` guardada compacta por toma: sincronías y duplicados futuros sin releer el audio. Se comprueba: sincronizar dos cámaras solo con lo guardado da el mismo desfase que `sincro_audio`.
993. **Un diario en vez de reescribir.** (B) El punto de guardado de cada minuto (`_punto_de_guardado`) reescribe todo `material_parcial.json`: un diario donde cada toma analizada se agrega en una línea; un apagón no pierde ni la última. Se comprueba: matar el programa a mitad y no repetir ninguna toma.
994. **Las correcciones de la persona viajan con el archivo.** (B) Arrastrar a Iglesia o Fiesta, o sacar una toma, se guarda también en el archivo (`trailer:momentoPersona`, `trailer:fueraPersona`), no solo en CLASIFICACION: en otra PC o tras borrar la caché se respeta. Se comprueba: corregir, borrar la caché y rearmar.
995. **La foto del material.** (B) Al terminar el análisis, una lista de cada archivo (ruta, tamaño, huella, hora): al volver se sabe qué falta, qué cambió y qué se agregó («faltan 3 videos desde el análisis: ¿se movieron?»). Se comprueba: mover 3 archivos y ver el aviso.
996. **Carpetas de solo lectura.** (B) Una tarjeta con candado o una carpeta de red sin permiso no admiten la ficha `.trailer`: va a DATOS con la ruta de la carpeta como llave y se avisa una vez. Se comprueba: analizar una SD con candado y rearmar sin volver a analizar.
997. **Podar sin borrar fichas.** (B) Las entradas de archivos que ya no existen salen de `material.json` a los 90 días; siguen en la ficha junto al material, que no se toca (tema limpieza). Se comprueba: el archivo adelgaza y un evento viejo con su ficha sigue sin analizar.
998. **Un evento en un archivo.** (B) Exportar e importar el análisis de un evento (`.trailer-analisis.zip`: ficha, huellas, caras, voces) para otra PC o para soporte. Se comprueba: importar en otra PC y armar sin analizar.
999. **El ahorro, medido.** (B) Cada armado anota cuánto ahorró lo guardado («análisis: 4 s; desde cero: 42 min») en el historial de tiempos (`motor._historial_tiempos`). Se comprueba: la cifra coincide con la última corrida desde cero de ese evento.
1000. **La firma de cada ficha.** (B) Cada análisis guardado lleva la huella del archivo (183) y la versión del programa que lo escribió: si al leerlo de `:trailer` o de `.trailer` la huella no coincide (cambió por dentro con el mismo nombre y tamaño), se remide solo ese archivo. Se comprueba: cambiar un byte de imagen y ver que se remide solo ese.

## ESTADO (15-dic, «Aplica todas las 1000»)

Cada cambio de conducta lleva su interruptor en `nucleo/mejoras.py` con el número **1000 + n** (`TRAILER_MEJORA_<n>=0` lo apaga); los arreglos sin efecto en el video (fluidez, herramientas) no lo llevan.
Cómo se hizo: 5 ayudantes clasificaron sus 200 (YA / MEDIANA / GRANDE / DECIDE LA PERSONA) y aplicaron las YA, cada uno en sus archivos, midiendo antes y después; lo que empeoraba o no se podía medir no se dejó encendido.
Probado con la boda 14-nov: en seco 0 errores; en DaVinci desde el código bien (-14 LUFS, sin negros ni congelados). Compilado e INSTALADO el 1.9.111 y probado de punta a punta por su API: 5 de 5 videos a -14 LUFS, calidad 97/100.
**2.ª y 3.ª tanda (15-dic, «sigue mejorando»):** 5 ayudantes, cada uno en sus archivos, con las MEDIANA que se podían medir sin DaVinci. Compilada e instalada la **1.9.112** (interfaz y análisis de la 2.ª tanda; autoprueba OK). Lo demás, en git para la próxima. Con la boda que la persona armaba (5-dic, 106 archivos) en seco: 0 errores; 1 min 100, vertical 100, 3 min 100, 15 min 96, 30 min 92 (el material no alcanza: 129 planos de 71 tomas), película 94.

### Hechas (119)
- **6.** 1006: piezas QML del arranque con el ratón quieto (congelones con el ratón en movimiento 7/2/6 -> 0)
- **8.** 1008: fondo y foto del mosaico leídos en su hilo (primer cuadro 1427 -> 236 ms, entre otros)
- **13.** registro: «Lista para usar en N s» (1,3 s)
- **17.** 1017: una sola escala al abrir con el sitio guardado
- **31.** 1031: el nombre cambia con cruce
- **34.** 1034: «Empezar» nace en su sitio
- **52.** 1052: los números suben al llegar
- **70.** Tráilers: Enter usa la plantilla, Espacio la muestra
- **88.** 1088: la ayuda cruza al cambiar (las fichas ya no se rehacen en cada clic)
- **102.** 1102: interruptor con resorte
- **103.** 1103: Ajustes quieta no rehace su lienzo (CPU con datos nuevos 43-143 % -> 2-4 %)
- **113.** 1113: clic fuera del aviso
- **126.** el menú del logo lee una caché llena en un hilo (sin os.scandir en la ventana)
- **127.** 1127: el aviso de versión nueva espera a que termine el armado
- **146.** el % del armado en el título de la ventana (y _traer_la_abierta lo sigue encontrando)
- **148.** botones con nombre para el Narrador
- **151.** el foco vuelve a su botón al cerrar un popup
- **152.** 1152: Esc en el armado pregunta si cancelar
- **154.** Ctrl+, abre Ajustes
- **162.** herramientas/contraste.py (WCAG: 24 textos flojos, sin cambiar colores)
- **166.** «Menos movimiento» también en lo que no es QML
- **171.** la zona para arrastrar la ventana es la barra real, no 90 px fijos
- **176.** 1176: cada captura guarda de qué video y segundo sale
- **190.** herramientas/revisar_qml.py (Behavior dentro de Row: 2 casos)
- **191.** medir_fluidez cuenta los despertares por temporizador: Titulo, Adorno, LineaDia y Cielo dormidos cuando no se ven (Inicio quieto: 905 -> 557 despertares/s, CPU 18 -> 9 %)
- **192.** el reloj de 90 ms de la pastilla escondida, parado (aviso dormido: CPU 5 -> 1 %)
- **193.** las páginas QML solo sondean a la vista (7 -> 2 despertares/s)
- **194.** medir_fluidez: fases popups, raton y teclado
- **196.** medir_fluidez: fase «ajustes»
- **197.** medir_fluidez guarda su historia y avisa si algo va más lento
- **198.** medir_fluidez mide el vaivén entre cuadros
- **199.** herramientas/ver_repintado.py (TRAILER_VER_REPINTADO=1)
- **200.** herramientas/comparar_capturas.py (antes | ahora por zonas)
- **271.** 1271: DirectML o procesador decidido una vez (TransNetV2 4,6 -> 0,4 s)
- **324.** 1324: masterizar sin leer el video una tercera vez (60 s: 2,16 -> 1,98 s, mismo audio)
- **325.** 1325: plantillas a MP4 a la vez (4,8-5,0 -> 2,4 s)
- **329.** 1329: hojas de contacto con los cuadros en la tarjeta (5,4-8,5 -> 4,4-6,1 s)
- **339.** 1339: proxies difíciles y grandes primero
- **342.** 1342: proxies de videos girados en la tarjeta (6 girados: 10,1/7,9 -> 8,3/5,2 s)
- **344.** 1344: una ffprobe por archivo en los proxies (42 videos: 297 -> 41 llamadas, 40 -> 5,5 s)
- **392.** herramientas/comparar_tiempos.py (OJO: armar x0,67 en la 1.9.105 -> x1,41 en la 1.9.108)
- **400.** 1400: pausas del recolector de memoria en el registro
- **427.** 1427: anillos solo donde se ve el intercambio (14-nov: 71 marcas en 8 tomas -> 7 en 1)
- **430.** 1430: el lazo solo donde se ve: la misma escena con y sin lazo (boda 5-dic: 260 marcas -> 22)
- **431.** 1431: pasos de otro tipo de evento fuera (en la boda CLIP marcaba «velas» en 31 archivos y «corona» en 10)
- **433.** 1433: una clave en un solo cuadro y poco segura no sube la emoción
- **442.** 1442: X-CLIP no cuenta en los pasos quietos
- **444.** 1444: fotos impresas y pantallas no son la festejada (39 de 40 cuadros que salen eran anillos, letreros, la mesa con la foto)
- **459.** 1459: caras partidas se unen a los protagonistas (5/12 -> 10/12)
- **460.** 1460: sin emoción donde CLIP no ve gente
- **462.** 1462: ella sin cara solo si lo dicen la 12B y CLIP
- **469.** 1469: caras chicas en las verticales (111 -> 165)
- **475.** 1475: una canción en la fiesta no es habla
- **484.** 1484: sin groserías en la voz
- **496.** 1496: gelatina del obturador medida por plano (solo mide)
- **541.** 1541: la 12B condiciona a CLIP en su toma (8 marcas falsas fuera)
- **551.** 1551: anillos, letreros y pastel no son la festejada (objeto 59 -> 5 %)
- **558.** 1558, APAGADA: cosas que CLIP veía como gente (cambiaba tomas de la novia por detalles; tope de objetos listo)
- **564.** 1564, APAGADA: glosario al traducir (sin medir: Qwen3 no está en esta PC)
- **580.** herramientas/hoja_claves.py (claves)
- **581.** herramientas/hoja_claves.py (descartes)
- **582.** herramientas/probar_frases.py (recalcula claves con las huellas guardadas)
- **585.** herramientas/sesgo_mejor.py
- **595.** 1595: alarma de deriva de la IA de las tomas (solo aviso)
- **596.** huellas de las tomas en memoria (0,15 s -> 0 desde la 2.ª lectura; planes idénticos)
- **608.** 1608: cierre de capítulo en una mirada
- **613.** 1613: acciones con remate
- **614.** 1614: pulso por capítulo en la nota
- **617.** 1617: tras la intro, gente (no decoración)
- **628.** 1628: cortar antes de que el momento se deshaga (30 min: 4 -> 3 planos que cortaban al deshacerse)
- **629.** 1629: planos de menos de 6 cuadros, contados (hoy 0)
- **633.** 1633: corte en la subida y plano sostenido antes
- **636.** 1636: cortes en 8 s, contados
- **641.** 1641, APAGADA: el final desacelera (medida con los golpes: sin efecto en esta boda)
- **644.** 1644: entrada de capítulo de un compás
- **667.** 1667: quien habla nunca va en cámara lenta (lentos con habla 2/4/10/11 -> 0)
- **676.** 1676: sin lento inventado en una horizontal agrandada del 9:16
- **800.** 1800: «para el próximo evento»: tomas fuera y segundos perdidos por motivo
- **805.** 1805: el timecode confirma la hora (boda 5-dic: 2 tomas del maquillaje en su sitio)
- **807.** 1807: hora del final de la toma (83 VID_: 16 solapes -> 0)
- **808.** 1808: aviso de solapes imposibles en una cámara (una línea por grupo)
- **810.** 1810: capítulos de GoPro en hora
- **814.** 1814, APAGADA: fotos y videos del mismo aparato, mismo reloj (empeoró 15/30 min)
- **815.** 1815: el día por el nombre de la carpeta, solo para desempatar
- **816.** 1816: más nombres que traen la hora
- **817.** 1817: cámara lenta ya grabada con su duración real
- **838.** 1838: aviso de tomas 360 sin exportar
- **839.** 1839: la cola cuenta solo los videos que se analizan (sin .lrv ni .insv)
- **864.** grabación cortada: mensaje claro
- **866.** 1866: el tramo bueno medido como lo corta el armado (27-nov: la novia en el vestido vuelve)
- **867.** 1867: el número del archivo confirma la hora (BODA 27: la última de la noche en su sitio)
- **869.** 1869: el ruido de la vertical a la escala de su línea (mismo video con y sin giro: 5,5 contra 28,2 -> 5,5 y 5,5)
- **871.** 1871: aviso de videos reenviados o exportados
- **874.** 1874: el mismo video dos veces: queda el de más calidad
- **876.** HEIC con nombre .jpg: aviso claro
- **877.** 1877: JPG cortado fuera, con su porqué
- **878.** 1878: aviso de archivos solo en la nube
- **883.** 1883: sonido de un solo lado o en contrafase
- **884.** 1884: cada toma medida a su proporción (21:9 sin aplastar)
- **885.** 1885: nitidez por zonas de pie en 4x3
- **886.** 1886: la llegada va con la ceremonia (27-nov)
- **887.** 1887: sin cabeza no saca una toma de un lugar o un objeto
- **888.** 1888: las capturas de la intro, solo de lo que la 12B ve bien
- **932.** 1932: Live Photos del iPhone fuera
- **940.** 1940: EXIF completo de las fotos (material nuevo)
- **943.** 1943: estrellas de los videos por su .xmp
- **944.** dentro de la 954: claves de Apple
- **954.** 1954: más datos de ffprobe (material nuevo)
- **956.** 1956: hora del XMP si falta el EXIF
- **972.** 1972: no se pisa el título ni el comentario que el video ya traía
- **976.** 1976: las capturas de la intro en la hora de su toma (boda 5-dic: 6 de 9 en otro momento -> 0)
- **978.** metadatos.py restaurar --carpeta
- **980.** 1980: la imagen de la foto queda idéntica al escribir metadatos
- **981.** 1981: material.csv junto a la ficha
- **983.** 1983: el ruido medido sigue al archivo renombrado (boda 5-dic: 89 de 97 videos 4K se medían dos veces)
- **987.** 1987: material.json sin sangría (11,5 -> 7,4 MB)
- **989.** herramientas/medidas_material.py
- **995.** 1995: aviso de archivos que faltan desde el análisis
- **996.** 1996: ficha en DATOS si la carpeta no deja escribir

### Medidas y no puestas, o que no hacían falta (26)
- **107.** MEDIDO: copiar de la pantalla 21-31 ms contra 14-15 ms del grab(): más lento
- **125.** no hace falta: Windows ya funde los menús
- **255.** MEDIDO: top-k 1 en Gemma 14,7 contra 14,6 ms por palabra (ruido)
- **270.** MEDIDO: la sesión ONNX ya cuesta 0,15-0,2 s
- **276.** MEDIDO: 1 s de espera en 27 s (lo caro es sacar cuadros)
- **330.** MEDIDO: -skip_frame bidir daba congelados falsos con NVENC
- **343.** MEDIDO: 4-6 proxies a la vez no ganan (la tarjeta limita)
- **345.** no hay nada que ganar (48 proxies)
- **372.** MEDIDO: con el tope del 85 % el armado nunca se frenó
- **375.** MEDIDO: proxies 360 en el liviano casi no ganan (lo caro es leer el original)
- **428.** MEDIDO: beso -42 %, lazo +257 % (el lazo y los anillos se arreglaron con la 1430 y la 1427)
- **447.** MEDIDO: 0 de 4 bien
- **448.** MEDIDO: 0 de 14 bien
- **449.** MEDIDO: 0 de 3 bien
- **453.** MEDIDO: quitaba sonrisas reales de perfil
- **454.** MEDIDO: quitaba risas reales del baile
- **507.** no: AST es lo único que da habla y música
- **606.** no hay bengalas ni salida en video en el material de prueba
- **615.** 71 de 88 tomas tienen alto de cara 0: la medida no sirve
- **618.** sin canción de 1 min ni golpe de fiesta para probarla
- **755.** _fiesta_al_ritmo no corre con este final
- **801.** MEDIDO: no cambia el orden en ninguno de los 372 grupos
- **821.** MEDIDO: sin ganancia
- **863.** no: con hwaccel el decodificador tapa los cuadros rotos
- **865.** no: daría falsas alarmas
- **938.** MEDIDO: el plan ya usa la foto retocada (22/22 y 28/28)

### Ya estaban (18)
- **7.** columnas hechas y sourceSize (mejora 94)
- **45.** ya va en un hilo
- **137.** QApplication.alert
- **174.**
- **175.**
- **383.** herramientas/perfil_davinci.py con TRAILER_PERFIL_DV=1
- **432.** mejora 404 (claves en su momento del día)
- **602.**
- **603.**
- **665.** LENTO_MIN_S 1,5
- **666.**
- **671.**
- **697.** Planificador._mensajes
- **710.** musica_propia._llenar elige la menos usada
- **716.** _llenar elige la más corta que cubre
- **770.** _VARIEDAD en armar_ref
- **897.** build_trailers.toma_muda
- **979.** metadatos._escribir_jpg ya acorta el XMP

### Además
- **2002-2005.** El armado usa lo nuevo del análisis: cámara lenta ya grabada sin volver a ralentizar, sonido de un lado o en contrafase con un canal a los dos lados (sin probar en DaVinci), y acortar vuelve a planear solo lo que cambió (20 -> 10 s).
- **2009-2012.** Menos gelatina (30 min: 6 -> 2 planos), el día en orden en cada capítulo (pastel antes del show), en vivo se tapa lo movido (15 min: 27 -> 1,5 s sin tapar), fiesta: RECORTAR solo si no queda nada.
- **2013-2015, 2104, 2202-2205.** Toma muda en vivo suena con la música (el vals mudo de la prueba); resumen con tomas que no salen (15 min 97 -> 100); en vivo largo estabilizado por trozos (apagado hasta probarlo en DaVinci); aviso de tramo callado; interfaz: ayuda sin cortar, iconos propios, Empezar sin re-acomodar, Horizontal sin plantillas.
- **2201.** Astrolabio sin cortes al soltar carpetas (el filtro del hueco no se ponía desde la 1.8.9).
- **2006-2008.** Detalles buenos según la IA no son accidentales; cámara lenta de 8 s como mucho (30 min: 273 -> 92 s de lento); una toma en el orden en que pasó.
- **Estabilizador (arreglo grave, 15-dic):** la corrección caía 0,1-1,5 s corrida en las tomas de 30 c/s en líneas de 24 (desde la 1.9.1): el 15 min entregado de la boda 5-dic temblaba 1,3-2 veces más que la toma sin tocar. Ahora corrige desde el cuadro real donde empieza el clip (comprobado con DaVinci).
- **2001.** La película (Horizontal 5, TRAILER PLANTILLA 8): dura lo que dé el material (10-20 min, se acorta mientras repita), una canción por capítulo, momentos en vivo con su voz; boda 5-dic en seco 17:41, nota 94.
- **2101 / 2102.** La revisión de tomas giradas del video terminado: cuadros en la tarjeta y caras en 3 hilos (13 min: 43-50 -> 21 s).
- **TRAILER_NO_ESCRIBIR_MATERIAL=1** (por defecto en storyboard y probar_en_seco): las pruebas no escriben nada en el material (antes 890 escrituras en D: por prueba).
- **_guardar_json / _leer_json**: un temporal por proceso y reintento (dos análisis a la vez fallaban 15-54 veces por corrida; leer durante el reemplazo daba la caché vacía).
- **import oido** en su hilo (congelaba la ventana hasta 571 ms al abrir).
- **1699.** Fallo viejo: en `marcar_efectos` la variable del bucle pisaba la parte de lento natural de 15/30 (todo o nada según la última toma).

### Lo que queda (837)
- **Mediana (544):** 1, 2, 3, 4, 5, 9, 14, 16, 19, 20, 23, 24, 25, 27, 32, 33, 35, 42, 43, 44, 46, 47, 48, 50, 51, 53, 54, 55, 57, 60, 61, 63, 64, 65, 67, 68, 69, 71, 72, 74, 75, 76, 77, 78, 79, 83, 84, 86, 87, 91, 92, 94, 96, 97, 98, 105, 110, 111, 112, 114, 115, 116, 117, 118, 122, 123, 124, 129, 131, 134, 135, 136, 138, 139, 140, 141, 142, 143, 144, 145, 147, 149, 150, 153, 155, 157, 159, 160, 161, 163, 164, 169, 172, 183, 189, 195, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 215, 216, 217, 218, 219, 220, 221, 222, 223, 224, 225, 229, 231, 233, 234, 236, 237, 238, 239, 240, 241, 242, 243, 244, 245, 246, 247, 248, 250, 251, 252, 253, 254, 256, 257, 258, 259, 260, 261, 262, 263, 264, 265, 266, 269, 272, 273, 274, 275, 279, 280, 281, 282, 283, 284, 285, 286, 287, 288, 291, 292, 293, 294, 295, 296, 298, 303, 304, 307, 310, 311, 313, 314, 315, 317, 318, 319, 321, 322, 326, 327, 328, 333, 334, 337, 340, 341, 346, 347, 348, 349, 350, 352, 356, 357, 359, 360, 361, 362, 363, 364, 365, 367, 368, 369, 370, 371, 373, 374, 376, 377, 382, 384, 385, 386, 387, 388, 389, 390, 391, 393, 394, 395, 396, 397, 398, 399, 401, 402, 403, 404, 405, 406, 407, 408, 409, 410, 411, 412, 413, 414, 416, 417, 418, 419, 420, 421, 422, 423, 424, 425, 426, 434, 435, 436, 437, 438, 439, 440, 441, 443, 451, 455, 456, 457, 458, 461, 464, 465, 466, 467, 470, 471, 472, 473, 474, 476, 479, 482, 483, 485, 487, 488, 489, 490, 491, 492, 493, 494, 495, 497, 498, 499, 500, 501, 503, 504, 505, 506, 508, 509, 510, 511, 512, 514, 515, 516, 517, 518, 519, 520, 522, 524, 525, 526, 527, 528, 529, 530, 531, 532, 533, 534, 535, 536, 538, 539, 542, 545, 548, 549, 550, 552, 553, 554, 555, 556, 557, 561, 562, 563, 576, 577, 583, 584, 586, 587, 588, 598, 599, 600, 604, 605, 607, 611, 612, 616, 619, 620, 621, 622, 624, 625, 626, 632, 634, 635, 638, 639, 642, 643, 648, 649, 650, 651, 653, 654, 655, 656, 657, 661, 662, 664, 669, 673, 677, 678, 683, 684, 685, 689, 693, 694, 699, 706, 707, 709, 713, 719, 722, 737, 738, 739, 740, 750, 751, 753, 756, 759, 760, 761, 768, 769, 771, 772, 774, 775, 776, 783, 790, 791, 793, 794, 797, 798, 802, 803, 804, 809, 813, 819, 820, 822, 823, 824, 825, 827, 828, 830, 831, 832, 833, 834, 835, 836, 840, 841, 842, 843, 844, 846, 847, 848, 849, 850, 851, 853, 854, 855, 856, 857, 858, 861, 868, 870, 872, 873, 875, 880, 882, 889, 891, 892, 893, 894, 895, 898, 899, 900, 901, 905, 906, 907, 908, 910, 911, 912, 913, 914, 915, 917, 920, 921, 922, 923, 924, 926, 928, 929, 933, 935, 937, 939, 942, 946, 947, 949, 951, 952, 953, 955, 957, 959, 960, 961, 962, 963, 964, 965, 967, 969, 970, 971, 973, 975, 985, 988, 990, 992, 993, 994, 997, 998, 999, 1000
- **Decide-la-persona (126):** 10, 11, 12, 15, 18, 26, 28, 29, 30, 36, 37, 38, 39, 40, 41, 49, 59, 62, 73, 80, 85, 89, 90, 93, 95, 99, 100, 101, 104, 106, 119, 120, 128, 132, 158, 165, 167, 168, 177, 178, 179, 180, 181, 182, 184, 185, 186, 249, 268, 278, 289, 290, 297, 299, 316, 320, 323, 335, 336, 338, 351, 366, 378, 379, 380, 429, 445, 446, 468, 486, 502, 513, 537, 579, 589, 590, 591, 592, 593, 597, 609, 610, 686, 690, 698, 704, 708, 712, 727, 728, 729, 735, 736, 744, 745, 752, 757, 762, 763, 764, 765, 766, 773, 777, 778, 780, 781, 782, 784, 792, 795, 799, 829, 862, 909, 919, 925, 927, 930, 931, 966, 968, 974, 977, 982, 984
- **Grande (108):** 21, 22, 56, 58, 66, 82, 108, 109, 121, 130, 133, 170, 173, 187, 188, 214, 226, 227, 228, 230, 232, 235, 267, 277, 300, 301, 302, 305, 306, 308, 309, 312, 331, 332, 353, 354, 355, 358, 381, 415, 450, 452, 463, 477, 478, 480, 481, 521, 523, 540, 543, 544, 546, 547, 559, 594, 601, 627, 630, 631, 647, 658, 659, 660, 675, 681, 688, 691, 700, 701, 702, 703, 705, 754, 767, 779, 785, 786, 787, 796, 806, 811, 812, 818, 826, 837, 845, 852, 859, 860, 879, 881, 890, 896, 902, 903, 904, 916, 918, 934, 936, 941, 945, 948, 950, 958, 986, 991
- **Davinci (44):** 623, 637, 640, 645, 646, 652, 663, 668, 670, 672, 674, 679, 680, 682, 687, 692, 695, 696, 711, 714, 715, 717, 718, 720, 721, 723, 724, 725, 726, 730, 731, 732, 733, 734, 741, 742, 743, 746, 747, 748, 749, 758, 788, 789
- **Pide-bajar (13):** 560, 565, 566, 567, 568, 569, 570, 571, 572, 573, 574, 575, 578
- **Existe (2):** 81, 156

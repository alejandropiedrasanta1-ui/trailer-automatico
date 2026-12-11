# 100 propuestas: animaciones, microanimaciones y combinaciones de la página de armado

9-dic. **Estado: aplicadas en el código (sin compilar)**, la persona: «aplica todo». Abajo, lo que quedó fuera y
por qué.

## Estado (9-dic)

- **Hechas (81):** todas las que no están en las dos listas de abajo. Probadas con un armado simulado: 9 capturas
  sin avisos de QML y 52-95 c/s por fase (`mapa id=animaciones`). Falta verlas en un armado real.
- **Ya existían (4):** 40 y 93 enteras; 44 y 45 en parte (el mazo y el fundido de capítulos), se igualaron sus
  tiempos.
- **Sin hacer (15):**
  - 33: la página no sabe cuál cara es la festejada en el paso de la IA (solo en el repaso de caras).
  - 38: pide 3-4 cuadros de cada toma; los guardados del análisis no están por toma.
  - 59, 60, 62, 64, 65, 67, 68: piden datos del armado que hoy no llegan a la ventana (el golpe de cada corte,
    la transición, la voz, el título de cada capítulo en su momento).
  - 72, 73, 77, 79: piden datos del render que DaVinci no entrega (cuadro exacto, velocidad, tamaño del archivo).
  - 88: un arco que recorre el borde redondeado de la tarjeta pide `Shape` (prohibido por fluidez); la tarjeta
    ya tiene su barra.
  - 96: lo hacen ya las tarjetas de la derecha.
- **100 («menos movimiento» por niveles):** quedó en tres estados que ya existían o llegan solos: todo · modo
  liviano (sin los adornos nuevos) · quieto. No se agregó un ajuste nuevo.

Las propuestas salen del inventario de `interfaz/qml/Trabajo.qml` (qué se mueve hoy y qué
cambia en seco). Todas respetan las reglas vigentes (`mapa id=animaciones`): animar por tiempo a 60 c/s, solo mientras se
ve, nada infinito salvo polvo, arco y REC, sin luces que crucen, sin máscaras ni piezas que cambien de tamaño dentro de
una fila o columna automática, y todo quieto durante el render.

Costo: **B** bajo (solo QML, minutos) · **M** medio (QML con cuidado, medir fluidez) · **A** alto (pide datos nuevos de
Python o del armado). ★ = las que más se notan por lo que cuestan.

## A. Cabecera y avance (1-12)

| # | Propuesta | Costo |
|---|---|---|
| 1 ★ | El título del paso SALE (sube 8 px y se apaga en 160 ms) antes de que entre el nuevo. Hoy el viejo desaparece en seco. | B |
| 2 ★ | La línea «ahora» cruza: la frase vieja baja y se apaga mientras la nueva entra. | B |
| 3 | «ARMANDO → TERMINADO / SE DETUVO» cambia con fundido y el interletrado se abre un instante. | B |
| 4 ★ | «Listo a las 09:00»: solo los dígitos que cambian giran, como reloj de aeropuerto. | M |
| 5 | «faltan N min» da un latido pequeño cada vez que baja un minuto. | B |
| 6 | Si la hora de fin se ADELANTA, la hora se tiñe de oro 600 ms; si se atrasa, de ámbar. | B |
| 7 ★ | El % grande como odómetro: cada dígito sube en su columna en vez de recalcular el número entero. | M |
| 8 | Al cruzar 25, 50 y 75 %, el carril da un pulso de grosor (2 → 4 → 2 px en 300 ms). | B |
| 9 | La punta del carril lleva una chispa que solo brilla cuando el avance se acaba de mover. | B |
| 10 ★ | Si el avance lleva más de 20 s sin moverse, el carril respira (opacidad 0,7-1 cada 2 s): se ve vivo sin fingir avance. | B |
| 11 | Cancelar: al apretar, la pastilla se llena de rojo de izquierda a derecha mientras se confirma. | M |
| 12 | El título en rojo al fallar llega con fundido de color (300 ms), no de golpe. | B |

## B. El muro de tomas (13-26)

| # | Propuesta | Costo |
|---|---|---|
| 13 ★ | La casilla «+N» cuenta hacia abajo como odómetro cada vez que entra una toma. | B |
| 14 | La toma que entra al muro sale volando desde la casilla «+N». | M |
| 15 | El borde de color de la tesela aparece con fundido de 200 ms. | B |
| 16 ★ | La marca «IA» cae como sello (escala 1,4 → 1 en 140 ms) en el momento en que la IA termina esa toma. | B |
| 17 | La tira oro/rojo de cada tesela se llena de izquierda a derecha. | B |
| 18 | La pastilla de nitidez cuenta de 0 a su valor en 300 ms. | B |
| 19 ★ | La tesela que la IA mira AHORA lleva un marco oro; al pasar a otra, el marco se desliza hasta ella. | M |
| 20 | Las teselas de un mismo momento (maquillaje, iglesia, fiesta) llevan un filete de su color, que aparece al ordenar el día. | A |
| 21 | Al «Ordené tu día», las teselas se barajan una sola vez (600 ms) y quedan por hora. | A |
| 22 | Al reconocer a la festejada, sus teselas reciben un punto oro en cascada. | A |
| 23 | La descartada deja 400 ms su hueco con el motivo escrito («borrosa») y después las vecinas cierran. | M |
| 24 | Ecualizador con la altura REAL del sonido del video que se oye, no un latido fijo. | A |
| 25 | En modo liviano, la entrada del muro cambia el giro 3D por una cascada simple. | B |
| 26 | Al pasar el ratón por una tesela: sube 3 px y enseña el nombre y lo que vio la IA. | M |

## C. La ficha «La IA mira esta toma» y el microanálisis (27-42)

| # | Propuesta | Costo |
|---|---|---|
| 27 ★ | La foto se REVELA al cargar (opacidad 180 ms) después de los tres puntos de espera. | B |
| 28 ★ | Entre toma y toma, la foto vieja sale por la izquierda y la nueva entra por la derecha (carrusel). | M |
| 29 | El nombre del archivo cambia con cruce de 150 ms. | B |
| 30 | El título de la ficha cruza cuando cambia de modo (análisis → IA → caras). | B |
| 31 | «toma n de N» como odómetro. | B |
| 32 ★ | Lo que ve la IA sale en pastillas, una a una (festejada · vestido · velo), con «festejada» en oro. | M |
| 33 | Cuando la IA dice «festejada», un recuadro suave marca su cara en la foto. | A |
| 34 | La rejilla de análisis se dibuja desde el centro en 200 ms (hoy aparece de golpe). | B |
| 35 | Cuatro escuadras de visor se cierran sobre la foto al empezar a mirarla. | B |
| 36 | Los medidores de nitidez y luz terminan con un rebote corto y el número queda fijo. | B |
| 37 ★ | El veredicto «sirve» dibuja su check (trazo en 250 ms); hoy solo crece. | M |
| 38 | «De principio a fin»: la imagen cambia al cuadro que la cabeza lee (3 o 4 del video). | A |
| 39 | El tramo que sirve se marca con dos corchetes que se cierran sobre él. | B |
| 40 | Los 5 puntos de emoción se encienden uno a uno con un rebote. | B |
| 41 | Foto vertical: la ficha pasa a un marco vertical con cambio de forma (400 ms), sin recortar la cabeza. | M |
| 42 | Acercamiento muy lento (2 %) en la foto mientras se lee su ficha. | B |

## D. Combinaciones: el paso de una fase a otra (43-54)

| # | Propuesta | Costo |
|---|---|---|
| 43 ★ | Una sola curva para cruzar capas (600 ms): hoy el muro tarda 1100, los capítulos 280/800 y el cuadro 620. | B |
| 44 ★ | Del muro a los capítulos: las tomas elegidas vuelan a su capítulo y las demás se apagan. | A |
| 45 | De capítulos a render: las filas se comprimen en una tira de película que entra al cuadro. | M |
| 46 | De render a masterizar: el cuadro se corre a la izquierda y los LED entran por la derecha. | M |
| 47 | De masterizar al final: los LED se vuelven la línea de -14 LUFS con su check. | M |
| 48 ★ | El titular grande de cada paso lleva debajo lo que logró el anterior («299 tomas vistas»). | M |
| 49 | La patada de cámara cae en el mismo instante que el check del paso en la barra de abajo. | B |
| 50 | La luz de fondo cambia de tono por fase: fría al analizar, cálida al armar, neutra al renderizar. | B |
| 51 | Al empezar otro video (1 min → 3 min), su tarjeta se enciende y la escena hace un rebobinado de 400 ms. | M |
| 52 ★ | Al cerrar la ficha, en vez de fundirse se encoge hasta SU tesela del muro. | M |
| 53 | Al abrirla, la tesela crece hasta ser la ficha. | M |
| 54 | Con la cola con prisa, un contador «+12 más» cae en cascada en vez de saltarlas en silencio. | B |

## E. Capítulos: el armado plano a plano (55-68)

| # | Propuesta | Costo |
|---|---|---|
| 55 | «x de y planos» como odómetro con una barrita fina. | B |
| 56 | El título del capítulo cambia de color con fundido al completarse. | B |
| 57 ★ | Capítulo completo: check dibujado y la fila se asienta 4 px. | B |
| 58 | La toma que aterriza empuja un poco a las vecinas (asiento de 120 ms). | M |
| 59 ★ | Los golpes de la canción bajo la fila: cada plano cae EN su golpe. | A |
| 60 | La onda de la canción bajo los capítulos, con la cabeza de armado avanzando. | A |
| 61 | Los momentos en vivo llevan un micrófono pequeño que late una vez al entrar. | B |
| 62 | Las 8 fotos de la intro se apilan como instantáneas y se abren en abanico. | M |
| 63 | «Por qué va aquí»: una línea fina une la tarjeta con su toma. | B |
| 64 | Una toma repetida que se evitó asoma y rebota fuera con «ya salió». | A |
| 65 | La toma en cámara lenta aterriza más despacio y lleva su «50 %». | A |
| 66 ★ | Cambiar el haz de Revisar (va contra la regla de luces que cruzan) por checks en cascada, plano por plano. | B |
| 67 | Un rombo pequeño entre dos teselas cuando llevan transición del pack. | A |
| 68 | El título del evento se escribe sobre la portada de su capítulo cuando se pone. | A |

## F. Render y masterizado (69-80)

| # | Propuesta | Costo |
|---|---|---|
| 69 | El % del render en el cuadro, como odómetro. | B |
| 70 ★ | La tira de tomas cambia de opacidad con fundido de 200 ms (hoy en seco). | B |
| 71 | Una cabeza de reproducción avanza sobre la tira. | B |
| 72 | Los cuadros por segundo reales del render en una aguja pequeña. | A |
| 73 | La hora de fin del render con una mini gráfica de su velocidad. | A |
| 74 | Junto al REC, el código de tiempo real corriendo (a saltos de 650 ms, como el REC). | M |
| 75 ★ | Si otro programa toma la tarjeta de video (el aviso nuevo), un icono ámbar late en el cuadro. | M |
| 76 ★ | Al quedar listo un video, el cuadro se encoge y vuela a su tarjeta de la derecha. | M |
| 77 | Masterizar: la onda de antes y la de después, una sobre otra; la nueva crece hasta -14. | A |
| 78 ★ | La revisión con IA en pastillas (sin cuadros negros · audio · textos) que pasan de gris a check. | A |
| 79 | La hoja de contacto de la revisión entra en rejilla, en cascada. | A |
| 80 | Para el vertical 9:16, el cuadro cambia de forma a vertical con animación. | M |

## G. La columna derecha: videos y «Lo que hace ahora» (81-90)

| # | Propuesta | Costo |
|---|---|---|
| 81 ★ | El alto de las tarjetas cambia con animación (hoy salta al llegar otro video). | B |
| 82 | El texto de estado de la tarjeta cruza al cambiar. | B |
| 83 | «salió HH:MM» entra deslizando. | B |
| 84 ★ | El hecho que sobra en la lista se apaga hacia abajo (hoy desaparece de golpe). | B |
| 85 | El punto oro viaja del hecho anterior al nuevo. | B |
| 86 | Cada hecho con su icono (ojo, oído, tijera) que hace un gesto al entrar. | M |
| 87 | Los hechos con número («Reconocí 158 caras») cuentan hasta él. | B |
| 88 | La tarjeta activa lleva su avance como un arco en el borde. | M |
| 89 | La miniatura de la tarjeta cruza a la toma que se arma ahora. | M |
| 90 | Con otro evento en la cola, una tarjeta tenue «Sigue: …» abajo. | A |

## H. Barra de pasos, final, avisos y esperas (91-100)

| # | Propuesta | Costo |
|---|---|---|
| 91 ★ | El círculo del paso se vuelve check dibujado (trazo en 250 ms); hoy cambia en seco. | M |
| 92 | El nombre y el tiempo del paso cambian de color con fundido. | B |
| 93 | La línea entre pasos se llena hacia el siguiente. | B |
| 94 | El tiempo de cada paso hace un «clic» (escala 1,08 → 1) al quedar fijo. | B |
| 95 ★ | Final: el resumen cuenta uno tras otro (videos, minutos, tomas usadas). | M |
| 96 | Final: las portadas de los videos listos entran en abanico y se abren con el ratón. | M |
| 97 ★ | Error: icono, texto y botón entran en cascada (hoy sin entrada) y el paso que falló queda en rojo en la barra. | B |
| 98 | Un aviso que no es error: pastilla ámbar que nace del paso afectado. | M |
| 99 | Al «Continuar» un armado cortado, los pasos ya hechos se marcan en cascada rápida: se ve que no se rehacen. | M |
| 100 ★ | «Menos movimiento» por niveles (todo · suave · quieto) y pausa sola de lo decorativo si la página baja de 50 cuadros por segundo. | M |

## Por dónde empezar

Lo barato que más se nota, sin datos nuevos: 1, 2, 10, 13, 16, 27, 43, 57, 66, 70, 81, 84 y 97. Son las que quitan los
cambios «en seco» y los saltos que hoy tiene la página.

# La línea neutra (`linea.json`), v1

Lo que quedó armado, sin nada de DaVinci dentro: tomas, cortes, velocidades, encuadres, textos y sonido. **La escribe**
`armado/davinci_virtual.py` (`linea_de(tl, evento)`: solo con SUS líneas; con una Timeline del DaVinci de verdad no sirve).
**La leen** `entrega/motor_propio.py` (hace el video terminado sin ningún editor) y `entrega/exportar_linea.py` (DaVinci
gratis y Premiere).

Dónde queda: `DATOS/lineas/<evento>/<etiqueta>.json` (`rutas.etiqueta_de`: `VERTICAL 1min.json`, `1min.json`,
`TRAILER PLANTILLA 5 HORIZONTAL.json`…), UTF-8; la ruta la da `davinci_virtual.ruta_linea(evento, nombre)`. Se escribe al
poner la línea en la cola de render (ya armada y revisada) y otra vez al empezar su render.

## Reglas para leerla sin equivocarse
- **Cuadros** = cuadros de la LÍNEA, enteros, y la línea empieza en 0. En `curva`, `claves` y `claves_db` el cuadro cuenta
  desde el inicio de SU clip.
- **Segundos de la toma** (`en_s`, `curva`) = desde el primer cuadro del archivo; nunca el código de tiempo de la cámara.
- **Se ve** la pista más alta que tenga imagen en ese cuadro (`pista` 1 = la de abajo), con su `opacidad` y su `modo`.
- **Medidas** = píxeles de la línea (`ancho` × `alto`). `x` + = a la derecha · `y` + = hacia ARRIBA (como Pan/Tilt y Final
  Cut) · `giro` + = contra el reloj. En los `textos`, `x`/`y` son de 0 a 1 desde la esquina de ARRIBA a la izquierda.
- **Giro del archivo**: la toma se cuenta YA girada como dice su archivo (90, 180, 270), que es como la ven ffmpeg, DaVinci y los
  reproductores; `giro` va encima. `giro_archivo` lo dice por si el programa que la lee no aplica esa marca. (Un celular a veces la
  marca mal y la toma sale de cabeza: el armado lo ve y pone `giro` 180.)
- Lo que no está, vale su valor de siempre (entre paréntesis abajo). Una clave desconocida se ignora: no es un error.

## Forma
```
{"v":1, "nombre", "evento", "fps", "ancho", "alto", "cuadros",
 "clips":[{"id", "pista", "desde", "dura",
           "ruta", "tipo":"video|foto|color|titulo",
           "en_s",               segundo de la toma que se ve en el primer cuadro del clip
           "fps_fuente", "velocidad"(1),   el cuadro k enseña el segundo  en_s + k / fps * velocidad
           "curva":[[cuadro, segundo_toma]…],   solo si la velocidad cambia dentro del clip: manda sobre velocidad
           "ajuste":"llenar|entera"("llenar"),  cómo entra la toma en el cuadro ANTES del zoom
           "zoom"(1), "x"(0), "y"(0), "giro"(0),
           "recorte":[izq,der,arr,aba],         de 0 a 1 de la toma
           "voltea":""|"h"|"v"|"hv", "opacidad"(1, de 0 a 1), "modo":"normal|pantalla|suma|multiplica"("normal"),
           "entra"(0), "sale"(0),               fundidos del clip en cuadros (desde/hacia lo de abajo; si no hay, negro)
           "claves":[{"prop":"zoom|x|y|giro|opacidad", "cuadro", "valor", "curva":"lineal|suave|fija"}],
           "color":"#RRGGBB",                   solo tipo color
           "efectos":[{"tipo", …}]}],           ver abajo
 "transiciones":[{"pista", "en", "dura", "corte", "tipo":"disolver|negro|blanco|empuje|barrido|zoom|otra", "nombre"}],
 "textos":[{"id", "clip", "desde", "dura", "texto", "fuente", "peso", "tam", "color", "x", "y", "estilo", "entra", "sale"}],
 "audio":[{"id", "pista", "desde", "dura", "ruta", "en_s", "velocidad"(1), "db"(0), "claves_db":[[cuadro, db]…],
           "entra"(0), "sale"(0), "de":"voz|musica|sfx|ambiente", "limpia"(0)}],
 "marcas":[{"cuadro", "dura", "nombre", "color", "nota"}],
 "pistas":{"video":[nombres], "audio":[nombres]},
 "entrega":{"nombre", "carpeta", "desde", "hasta", "ancho", "alto"}}
```

## Lo que añade a lo acordado (todo opcional)
- `clips[].nombre`, `ajuste`, `modo`, `efectos`, `giro_archivo`, `lut` (LUT de entrada), `ruido` (1-5: el ruido medido de la
  toma), `tono`, `nitidez` (0-1), `agranda` (2 = lleva el Super Scale x2 de Ajustes) y `entre_cuadros` (`repite` · `mezcla` · `inventa`: cómo se hacen los cuadros que faltan en lento) ·
  `transiciones[].corte/sale/entra` (los `id` de las dos tomas) · `textos[].id/clip/peso/detalle` ·
  `audio[].limpia/pareja/canales` · `franjas` · `pistas` · `entrega`.
- **`tono`** («Igualar luz y color»): pasos en orden, sobre la toma ya en RGB. `{"pendiente":[r,g,b], "desplazo":[r,g,b],
  "potencia":[r,g,b], "satura"}` = un ASC CDL · `{"receta":"fuerte|suave"}` = lo que hace `dctl/XV_COLOR_NODO3*.dctl`.
- **Transición**: `en` = primer cuadro de la mezcla, `dura` = cuántos, `corte` = el cuadro donde uno acaba y otro empieza
  (centrada: `en` + `dura`/2). Bajo la mezcla, cada toma sigue más allá del corte (hay que pedirle esos cuadros de más).
- **`tam`** del texto = alto de la letra (el cuerpo de la fuente) en píxeles de la línea, ya con todo multiplicado. `x`,`y` =
  el centro del bloque. `texto` lleva sus saltos de línea (`\n`). Cada texto tiene su clip de `tipo:"titulo"`
  (`textos[].clip` = su `id`), que da la pista y el orden; un título de varias líneas con letras distintas son varios textos
  con el mismo `clip`.
- **`textos[].estilo`**: `escritura` (se escribe de izquierda a derecha) · `subtitulo` · `frase` · `grande` · `brillo` ·
  `credito` · `titulo` (quieto: solo lo que digan `entra`, `sale` y `detalle`). **`detalle`** (de su animación, en cuadros del
  clip): `escribe` [desde, hasta] · `aparece` [desde, hasta] · `letras` (`izquierda` | `centro`: dentro de `aparece` las letras
  salen una tras otra, desde la izquierda o del centro hacia afuera; sin ella, un fundido de todo a la vez) · `se_va` [desde,
  hasta] (se van en ese mismo orden) · `crece` (cuánto se agranda de principio a fin) · `espacio` [al empezar, al acabar], el
  CharacterSpacing de Text+ (1 = el normal): entre letra y letra añade (espacio - 1) x el alto de su renglón / 0,797.
- **`claves_db`**: si están, mandan ellas (ya llevan `db` sumado). Entre dos claves, recta en dB.
- **`limpia`** 0-100: cuánto se le quita el fondo a esa voz (lo que en Studio es Voice Isolation). **`pareja`**: DaVinci le
  pone el nivelador de diálogo (el motor propio no hace nada con esto: lo medido ya queda a ±1,6 dB). **`canales`**: el mapeo de canales
  del clip tal como lo da DaVinci (JSON en texto), cuando solo uno de los dos trae sonido.
- **`franjas`** [arriba, abajo] de la LÍNEA entera, en parte del alto (0-1): negro encima de todo.
- **`efectos[].tipo`** (quien no sepa hacerlo, lo salta): `relleno_lados` (el Blanking Fill de DaVinci: la toma entera
  sin un 5 % a cada lado, y los lados llenos con ella misma estirada y desenfocada, con su luz) · `fondo_borroso` (`zoom`, `x`,
  `y`, `luz`: la toma achicada sobre ella misma) · `zoom_lento` (el Dynamic Zoom de DaVinci: de 1,25 a 1, con el trozo visible
  creciendo parejo de 0,8 a 1, fundidos incluidos) · `luz` (`gana`, `contraste`, `satura`) · `bordes` (`gana` solo en las
  orillas: `ancho`, `alto`, `suave`) · `grano` (`fuerza`) · `estela` (`obturador`: desenfoque de lo que se mueve) · en un
  título, `velo` (`color`, `fuerza`, `forma`: el oscuro que va detrás de la letra) · en un color liso, `mascara` (el mismo velo,
  solo) y `barras` (el «Cine Bars» del molde: dos franjas negras que empiezan cerradas y se abren como un telón mientras dura su
  clip: su alto cuadro a cuadro, en `motor_propio.TELON`; `alto`, para quien las ponga quietas).

## El avance: `DATOS/editor_propio/ahora.json` y `ahora.jpg`, v1
Los escribe el motor propio cada 0,7 s mientras hace un video (reemplazo de golpe: nunca se leen a medias). Quien los lee
no escribe nada. Forma definitiva; lo que se añada será una clave más.
```
{"v":1, "evento", "linea", "video",      el archivo que está saliendo («TRAILER FINAL MI BODA.mov»)
 "cual", "cuantos",                      este video, de cuántos de la cola (1 de 3)
 "paso":"tomas|sonido|uniendo|listo|cortado|fallo",
 "pct",                                  0-100 de ESTE video
 "hecho_s", "total_s",                   segundos de video ya hechos, de cuántos
 "falta_s",                              segundos de reloj que faltan (null los primeros 4)
 "seg", "toma", "ruta",                  el segundo que se ve en ahora.jpg, el nombre de esa toma y su archivo
 "tramos":[[desde_s, hasta_s, parte]…],  se hacen varios a la vez: parte hecha de cada uno, de 0 a 1 (para pintar la barra)
 "hora",                                 time.time() al escribirlo
 "error"}                                solo con "fallo"
```
`ahora.jpg`: 480 px por el lado largo. Si `paso` no es `listo`, `cortado` ni `fallo` y `hora` tiene más de 10 s, el proceso
murió. Un video cortado sigue donde iba al volver a pedirlo: lo hecho queda en `DATOS/editor_propio/tramos/<huella>` y se
borra al terminar; «hecho_s» ya empieza contando lo de antes. Después viene el masterizado del sonido (`renderizar`), que se
avisa por el registro de siempre.

Ejemplo de encuadre: una toma 1920×1080 en una línea vertical 1080×1920 con `ajuste:"llenar"` mide 3413×1920; `x:-300` la
corre 300 píxeles a la izquierda (se ve más de su lado derecho).

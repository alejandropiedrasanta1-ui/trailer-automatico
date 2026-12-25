# Editores: qué deja cada uno (25-dic-2026)

Para llevar un evento ya armado a DaVinci o a Premiere **listo para editar**. Código: `entrega/exportar_linea.py` (los
archivos), `nucleo/editores.py` (qué hay instalado, con qué se arma y cómo se abre), `interfaz/qml/EditorPasos.qml` (los pasos,
dibujados), `herramientas/probar_editores.py` (la prueba). La línea de la que sale todo: `docs/LINEA.md`.

## Con qué se arma y qué ve el cliente
| Lo que tiene | Quién hace el video | Para editarlo | Clics |
|---|---|---|---|
| DaVinci **Studio** | DaVinci, como siempre | como siempre | 0 |
| Studio, «Sin DaVinci» en Ajustes | el programa | «Editar en DaVinci»: queda abierto | 1 |
| DaVinci **gratis** | el programa | «Editar en DaVinci», abrir un proyecto y Espacio de trabajo > Scripts > «Traer mi evento» | 1 aquí y 4 allá (la primera vez, si DaVinci ya estaba abierto, hay que reabrirlo) |
| **Premiere** | el programa | «Editar en Premiere», abrir un proyecto, Ctrl+I, pegar, Abrir y doble clic | 1 aquí y unos 5 allá |
| Nada | el programa | no salen botones de editar | 0 |

- **El interruptor: `editores.LISTO`.** Apagado, el programa es el de siempre (pide DaVinci Studio) y no se ve nada de esto; solo lo
  enciende `TRAILER_EDITOR=propio`. La tabla de arriba vale con él encendido.
- Decide `editores.modo()` al abrir, antes de cargar `motor`: `TRAILER_EDITOR=propio|studio` (pruebas) > `LISTO` > lo elegido en
  Ajustes > lo que hay. El proceso del armado lo hereda; lo que dejó puesto otro programa que abrió a este no cuenta.
- Siempre a un proyecto nuevo, «EVENTO - EDITAR»; lo que ya estaba no se pisa: entra «(2)». Nunca se tocan los proyectos ni los
  ajustes de la persona. En el gratis se deja un guion en su carpeta de Scripts (se reescribe con cada «Editar»).
- Los archivos quedan en `DATOS/plantillas_eventos/<evento>/PARA EDITAR`; se hacen solos al terminar de armar.
- `editores.SOLO_DAVINCI`: los ajustes que el motor propio aún no hace; sin DaVinci no salen en Ajustes.

## Qué entra y qué se pierde
| | DaVinci (`.otio`; gratis y Studio) | Premiere (`.xml`) |
|---|---|---|
| Cortes, orden y pistas con su nombre | sí | sí |
| Encuadre, giro, recorte, espejo, opacidad, con sus claves | sí | sí |
| Velocidad fija y rampas | sí | sí |
| Transiciones | disolver, a negro o a blanco, empuje y barrido; otra, como disolvencia | las mismas y «zoom»; otra, como disolvencia |
| Volumen con claves y fundidos | sí | sí |
| Textos | dibujados con su animación (`.mov` transparente) y, apagada encima, la pista «TEXTOS PARA CAMBIAR» con títulos suyos | igual |
| Lados de una toma vertical (ella misma, estirada) | como foto quieta en la pista «FONDOS» | igual |
| Fotos que se alejan despacio | claves de tamaño, para tocarlas (de 1,25 a 1, como el Dynamic Zoom) | igual |
| Barras de cine que se abren | dos mitades negras, cada una en su pista, con claves de sitio | igual |
| Disolvencia desenfocada (la de los packs) | como disolvencia normal | igual |
| Proxies ya hechos | enlazados | no |
| Limpieza de la voz, LUT de entrada | no | no |
| Luz, bordes, grano y estela | no (se avisa en el registro) | no |

## Qué está probado y qué no
- **En DaVinci Studio 21.2.2, por su API** (el importador de `.otio` es el mismo en el gratis): calibración vertical y horizontal,
  casos raros y la boda real. Entradas de 26 tomas, exactas por número; cuadros comparados con el motor propio; sin medios perdidos;
  30 min entran en 3,7 s. El guion corrió ahí con solo lo que el gratis deja usar.
- **Premiere: nunca abierto con esto** (no está en este equipo). El `.xml` cumple la DTD de Apple, lo lee OpenTimelineIO y DaVinci lo
  importa, pero con otra escala: el archivo sigue la regla de Premiere.
- **DaVinci gratis: nunca probado de verdad.** En Mac hay un informe de 21.1.2 donde el guion no encuentra a DaVinci; ahí queda
  «No me sale» (Importar línea, con la ruta ya copiada).
- **Visto en DaVinci el 25-dic, cuadro a cuadro contra el motor propio:** las fotos que se alejan (2,7-4,8 de 255 de diferencia), las barras
  que se abren, los lados estirados y una toma con la marca de giro de 180 (derecha).

## Qué permite hoy cada uno
| | DaVinci **Studio** 21 | DaVinci **gratis** 21 | **Premiere** 26 |
|---|---|---|---|
| Entrar desde fuera (API) | Sí | **No**, nunca | No sin tocar su instalación |
| Guiones desde su menú | Lua y Python | **Solo Lua** desde la 21.1 (8-sep-2026); hasta la 21.0.4, también Python | Paneles (UXP, CEP) |
| Qué puede ese guion | Todo | Sin `io`, `os.execute`, `require` ni ventanas; `print` no se ve. Sí la API (`ImportTimelineFromFile`) | Todo |
| Abrir una línea | OTIO, FCPXML, xmeml, AAF, EDL, DRT | Lo mismo | **xmeml** y OTIO. FCPXML lo rechaza |
| Salida | 32K, 120 c/s | **UHD** a lo sumo; H.264 de 8 bits y H.265 de 8 y 10. En Windows sin tarjeta de video (lenta); en Mac, con ella | H.264/H.265 10 bits con Media Encoder |
| Marca de agua | No | Solo si se usa un efecto de Studio | No |

- El gratis no lleva: Voice Isolation, reducción de ruido, Speed Warp, Super Scale, Smart Reframe, transcripción, más de una
  tarjeta de video. Sí: Fusion, estabilizar, color, Fairlight, OpenFX de terceros, importar .drp.
- Los dos DaVinci se instalan en el mismo sitio y con el mismo nombre. **Cuál es** lo dice su registro al arrancar:
  `Running DaVinci Resolve Studio v…` (`editores.es_studio`; se recuerda en `DATOS/editor_visto.json` hasta que cambie el programa).
  Uno que nunca se ha abierto no se sabe cuál es: se trata como gratis.
- Su idioma está en `Preferences/config.user.xml` (`<Language>`): el menú se nombra como la persona lo ve.
- Premiere por línea de órdenes (`/C es.processFile x.jsx`) pide un archivo en su carpeta de Archivos de programa y que esté
  cerrado; Adobe no lo recomienda. No se usa. `Resolve.exe "x.otio"` tampoco importa nada.

## Con qué se le lleva, y por qué
- **DaVinci → `.otio`** con los datos propios de DaVinci dentro (`Resolve_OTIO`): los lee como si él mismo lo hubiera guardado.
- **Premiere → `.xml`** (Final Cut 7, «xmeml»). Su OTIO solo trae cortes, velocidad fija y marcas.

## Lo que costó encontrar
- **OTIO de DaVinci**: Pan, Tilt y recorte van en partes de la toma ya agrandada, no del cuadro. Un número sin su punto (`0` por
  `0.0`) o un entero con decimales tira la línea entera sin decir nada. La letra de un título va en píxeles (`pt` = px). Un inicio
  de toma con decimales lo corta, no lo redondea.
- **La marca de giro del archivo** (también la de 180) la aplica DaVinci él solo: `giro` va encima, tal cual.
- **Código de tiempo**: DaVinci busca cada toma por su código absoluto. Las Sony a 29,97 lo llevan con salto de cuadros y ffprobe no lo
  dice (lo dice `LtcChange` en sus datos): sin eso rechaza la línea entera.
- **Tomas de velocidad variable** (celular): su `r_frame_rate` miente (120 por 30); se usa la media, o la toma sale corrida segundos.
- **Un PNG o una foto acabados en número** entran por el XML como una serie de imágenes: las capas llevan nombre acabado en letra.
- **Rutas para Premiere**: `file://localhost/C%3a/…`, cifras en minúscula y los paréntesis **sin** codificar; con `%28` no
  encuentra la toma, y con muchas dice que el proyecto está dañado. Todas las tomas de este programa llevan paréntesis.
- **Encuadre en Premiere**: escala 100 = tamaño real de la toma; el centro va en partes del ancho y alto **de la toma** (no de
  la secuencia), y hacia abajo es +.
- **Velocidad en xmeml**: `in`/`out` cuentan sobre la toma ya cambiada de velocidad; la gráfica (`graphdict`) dice qué cuadro
  de la toma toca.
- **Junto a una transición**, la orilla del clip va en `-1` y su `in`/`out` llega hasta el final de la mezcla.
- **Textos en Premiere**: el generador «Text» no entiende `&#10;` ni `&amp;` y su letra cuenta sobre 486 líneas. Por eso el
  texto que se ve va dibujado (`.mov` transparente) y el editable, apagado.
- **Un efecto nuevo en un color liso** (velo, barras) hay que saberlo dibujar: si no, tapa la imagen con un color entero.
  `probar_editores.py` lo comprueba.

## Fuentes
Manual y `Developer/Scripting` de DaVinci 21.2.2 (los instalados) · notas de la 21.1 · lista oficial de códecs de la 21.1 · XML exportados por Premiere (repositorios
públicos) · DTD de xmeml v5 de Apple · medidas de otros, comprobadas aquí donde se dice: `oittaa/vidcut` (OTIO de DaVinci),
`boyjustin76/premiere-xml` (rutas), `takeyama88/premiere-fcp-xml` y `vjpixel/diaria-studio` (textos y centro en Premiere),
`xere.my` y `resolve-free-mcp` (Lua en el gratis 21.1 y 21.2).

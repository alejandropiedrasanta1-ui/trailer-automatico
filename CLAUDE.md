# Tráiler automático — leer SOLO esto; lo demás, por demanda

App PySide6 (Python 3.14; versión en `PROGRAMA/config/version.txt`) que arma tráilers de eventos (XV, boda, bautizo, graduación, cumpleaños) en DaVinci Resolve Studio 21 y los renderiza; Windows y Mac. En Resolve: base `EVENTOS`; cada evento en SU proyecto «<EVENTO>» (carpeta del evento, hecho desde cero con el molde de fábrica al armar); `EVENTOS CINEMA` queda de molde con las plantillas `TRAILER XV - 1min/3min/15min/30min` (`mapa id=resolve`, `apis`).

## Carpetas
- Raíz: a la vista solo `PROGRAMA` y `3 INSTALADORES` (Windows .exe · Mac .dmg); ocultos `.git*`, `.github`, este `CLAUDE.md`. Nada más ahí.
- `PROGRAMA`: solo carpetas. Código: `interfaz/` (ventana; QML en `interfaz/qml/` con `barra_qml.py`), `nucleo/` (motor, rutas, registro, tareas), `analisis/`, `armado/`, `entrega/`, `herramientas/`. Además `config/`, `datos/`, `recursos/`, `recursos_protegidos/`, `dctl/`, `compilar/`, `docs/` y `plugins/` (packs de la persona con licencia: mWedding y overlays verticales; en .gitignore, nunca al repo ni al instalador: `mapa id=pack`) y `respaldo_pc/` (en .gitignore: TODO lo que vive fuera del programa por si se borra la PC —modelos de IA, motor local, CineCaptions, earshot, token de Hugging Face, claves, datos, plantillas de Fusion, LUT, fuentes—; se actualiza con `pwsh -File PROGRAMA/herramientas/respaldar_pc.ps1` y vuelve con `python PROGRAMA/herramientas/restaurar_pc.py --hacer`). Cada archivo nuevo en su carpeta; al crear carpeta, `python PROGRAMA/herramientas/iconos_carpetas.py`.
- `1 MATERIAL` (FOTOS · VIDEOS · DRON · ANTERIORES) va por dentro (`DATOS/trabajo` o `PROGRAMA/datos/trabajo`); lo soltado no se copia.
- Salida en el Escritorio: `EVENTO TERMINADO - <evento>/VIDEO TERMINADO` (`TRAILER FINAL <nombre o MIS XV/MI BODA>` si dura < 10 min, `VIDEO LARGO …` si más; ` VERTICAL`; dos del mismo tipo llevan `(1 MIN)` o `(PLANTILLA 1)`: `rutas.nombre_entrega`; líneas y .drp siguen con `nombre_video`) y `/PLANTILLAS DE LOS VIDEOS` (un .drp por video).
- Proxies: todos en `Videos/PROXIES TRAILER AUTOMATICO` (`rutas.carpeta_proxies`), nombre = video + tamaño, con audio PCM y el timecode del original o DaVinci los rechaza (`editable.arreglar_proxy`).
- LEEME: `PROGRAMA/config/LEEME.txt`. Sin instalar: `PROGRAMA/herramientas/ARMAR TRAILERS.bat` / `.command`.

## Encontrar algo sin leer archivos
0. Si sigue algo de antes: `mapa id=pendientes` (lo que quedó abierto).
1. `python PROGRAMA/herramientas/mapa_codigo.py mapa <palabras>` → tema; `mapa id=<tema>` → lo **VIGENTE** (casi siempre basta), archivos, símbolos con línea, temas conectados y las 10 notas más nuevas; nota entera: `mapa id=<tema> nota N` o `buscar <palabras>`; las viejas: `historia` (`notas` = todas: caro).
1b. DaVinci abierto, sin cambiar de proyecto: `python PROGRAMA/herramientas/davinci_abierto.py` (en un script: `davinci_abierto.conectar()`; NUNCA `motor.conectar_resolve` para probar: abre EVENTOS CINEMA). Un render «Failed»: `python PROGRAMA/herramientas/por_que_fallo.py`.
2. `conexiones <módulo|tema>` · `donde <nombre>` · `simbolo <nombre>` (`modulo.nombre` si se repite) · `modulo <archivo>` · `llamadas <nombre>`.
3. Si falta: Grep + Read con offset/limit (~60 líneas). Historia y medidas de una regla: Grep en `PROGRAMA/docs/reglas_detalle.md` o `SKILL.md`.
4. NUNCA leer enteros: `build_trailers.py`, `trailer_xv.py`, `escena_go.py`, `estilos_inicio.py`, `orbe_mecanica.py`, `SKILL.md`, `reglas_detalle.md`, `PROGRAMA/datos/**`, `PROGRAMA/recursos/**`.

## Mapa de temas (`mapa id=<tema>`)
<!-- MAPA:INICIO (lo escribe PROGRAMA/herramientas/mapa_codigo.py generar) -->
- **que-entra**: Material › «Qué entra al video»: plan plano a plano, lo que queda fuera y por qué
- **boton-play**: El botón GO: analizar, armar, renderizar, masterizar, abrir carpeta
- **inicio-escena**: Escena GO de CineCaptions: OCULTA desde 1.6.0
- **ventana**: Ventana sin marco, pestañas, chequeo de arranque, instancia única
- **diseno**: Diseño 1.6.0: pastilla de estado, Inicio, Ajustes en tarjetas, pasos y avance
- **animaciones**: Animaciones (Higgsfield): astrolabio vivo, cielo, fundidos, brillos; medir fluidez
- **arranque**: Abrir rápido y fluido: fuentes, cargas diferidas, TRAILER_TIEMPOS
- **material**: Material: solo JPG + al menos 1 video, capturas para la intro, agregar/arrastrar
- **soltar**: Soltar carpeta: se usa donde está, se une al evento, renombra en su sitio, nunca borra
- **rutas**: Rutas: código vs instalado, DATOS, EVENTO TERMINADO, Resolve, LUT, ffmpeg
- **analisis**: Análisis: relojes, calidad/color/audio, la «vista» y la IA local (Gemma 4 de CineCaptions o Qwen3-VL)
- **oido**: Oído (earshot, opcional): emoción por sonidos y revisión del audio final
- **resolve**: Conexión con DaVinci: abrir, proyecto, cuadros que bloquean, reenlazar
- **armado**: Armado de cada versión: planos, zonas, cortes al ritmo, lentos, repetir, speed ramp
- **media-pool**: Media pool en carpetas 01-06 por momento y fuente, con colores
- **color**: Color por plano (CDL, DCTL, looks), guardián y reducción de ruido
- **textos**: Títulos Fusion, capítulos, frases, gracias y tarjeta final
- **sonido**: SFX, whoosh, cambio de canción, música bajo la voz, mezcla en LUFS
- **formatos**: HORIZONTAL y VERTICAL 9:16 (lo horizontal recortado a lo importante, vertical.py)
- **entrega**: Render, -14 LUFS, medición final y revisar_video.py
- **editable**: Evento editable: .drp por video, «Editar en DaVinci», «Renderizar lo editado»
- **perfiles**: Tipos de evento (xv, boda, bautizo, graduación, cumpleaños): textos y capítulos
- **instalador**: Instalador .exe 1 MB + .dat (PyInstaller + C#) e icono
- **mac**: Mac: .dmg compilado desde Windows con GitHub Actions
- **registro**: registro.log, ganchos de errores, faulthandler y el icono del registro (popup de errores): dónde mirar
- **ia-resolve**: IA de Resolve Studio: IntelliSearch, transcripción, Speed Warp, Smart Reframe
- **actualizaciones**: Actualizaciones firmadas (trailer-automatico-releases)
- **limpieza**: Borrar caché en Ajustes (nunca material, videos, plantillas ni capturas)
- **pruebas**: Probar sin gastar: datos aislados, sin DaVinci, grab(), mapa del código
- **tiempos**: Cuánto tarda cada etapa, avance.py y qué ya se aceleró
- **musica**: Música original por estilo, canciones a gusto, escuchar.py
- **efectos**: Intros (Zoom por defecto) y su SFX, overlays de luz, título detrás de la persona
- **analisis-seguro**: Análisis que no se pierde: metadatos, guardado, flujo NTFS, buscar.py
- **permisos**: Popup de permisos al abrir (Windows y Mac)
- **licencia**: Licencia: claves TA- de cinemaproductions.shop (activar, verificar firmado, 2 equipos, 7 días sin internet)
- **ia-descarga**: IA grandes por defecto: el programa baja solo su motor Python y los modelos (Gemma 4, CLIP, SigLIP 2, WavLM, Whisper) a DATOS/ia
- **ia-tomas**: IA de las tomas: belleza CLIP+LAION, momentos clave por texto, emoción en caras (HSEmotion), voz con Whisper
- **pack**: Pack de efectos de la persona (PROGRAMA/plugins): mWedding (transiciones, títulos, intros, luces) y overlays verticales con sonido
- **apis**: Con qué habla el programa: DaVinci (scripting y Fusion), ffmpeg, IA locales por puerto, licencia y actualizaciones
- **api-mcp**: API local y MCP: Claude Code, otra IA u otro programa controlan el programa (estado, armar, ajustes, plantillas)
- **pendientes**: Lo que quedó ABIERTO: fallos sin causa, cosas por ver en DaVinci, por publicar (mirar al seguir algo)
<!-- MAPA:FIN -->

## Reglas que no se rompen
- **La persona:** español, respuestas breves, PowerShell 7; plan corto antes de tareas grandes.
- **Resolve:** preguntar antes de cambiar de proyecto · nunca `pm.SaveProject()` sobre "Untitled Project" (sale «Crear proyecto» y la API se cuelga) · nunca `InsertFusionTitleIntoTimeline` ni la herramienta Shadow de Fusion · los cambios de clips solo en la timeline activa y ya asentada.
- **Plantillas** `TRAILER XV - *`: no se tocan; cada evento es un duplicado.
- **Editable:** al terminar, la línea queda abierta en Edición y un .drp por video (solo esa línea) en `PLANTILLAS DE LOS VIDEOS`. ▶ rearma y reemplaza: sobre un evento ya armado se pregunta antes; lo retocado a mano sale con «Renderizar lo editado».
- **Sala de espera:** soltar NO arma: queda en el Inicio (`piezas.Sala`); solo arma con «Empezar».
- **Continuar** (1.9.40): un armado cortado (programa, DaVinci o PC apagada) queda en `armado_en_curso.json` (`motor.leer_pendiente`); al abrir se ofrece seguir (`_ofrecer_continuar`, `continuar=True`): no rehace el proyecto del evento, salta lo armado y renderizado. Versión por versión (2-dic): cada una que termina se guarda en DaVinci y se anota («versiones», `build_trailers.YA_HECHAS`): al continuar sigue la siguiente, no rehace las del mismo formato.
- **Soltar:** la carpeta se usa DONDE ESTÁ (`estado.carpetas`, `rutas.fuentes()`); al armar sus archivos se renombran en su sitio (`VIDEO HORIZONTAL 001 (CEREMONIA).MP4`, `DRON 001 (FIESTA).MP4`, `FOTO 003 (MAQUILLAJE).JPG`; nombres viejos en `datos/analisis/nombres.json`). NUNCA se borra ningún archivo. Otra carpeta se une al evento; solo si el evento ya terminó empieza uno nuevo.
- **Licencia** (`mapa id=licencia`): instalado, sin clave TA- vigente no se arma (`licencia.exigir`); desde el código no se pide. Las llaves privadas (`~/TrailerAutomatico_claves`, copia en `PROGRAMA/claves_privadas`, en .gitignore) nunca al repo; las de actualizaciones se rehicieron el 29-nov (las viejas se perdieron). Web y servidor: `E:/RECURSOS PREMIUN/WEB CINEMA PRODUCTIONS`.
- **Plantillas ≠ material:** el video de una plantilla (de la persona o de fábrica, `recursos/plantillas_ref`) NUNCA entra como toma del evento (`rutas.es_video_de_plantilla`, en `analizar_material.listar`).
- **Material:** solo fotos JPG; sin JPG, la intro sale de capturas del video (`motor.capturas_intro`, por dentro en `CAPTURAS`). Con videos verticales se arma solo también el VERTICAL 1 min.
- **API y MCP** (2-dic, la persona: «que se pueda controlar desde Claude Code u otra IA u otro programa»): Ajustes > «API» (estado `api_activa`, apagada de fábrica) enciende `interfaz/api_local.py`: HTTP solo en 127.0.0.1 (puerto `api_puerto`, 8765), clave `api_clave` (cabecera `Authorization: Bearer`), sin páginas web (Origin → 403). MCP por HTTP en `/mcp` (initialize, tools/list, tools/call: estado, armar, continuar, cancelar, agregar_material, esperar, registro, videos y —2-dic, «más control a todo el programa»— ajustes, cambiar_ajustes, datos_evento, plantillas, elegir_plantillas, abrir_en_davinci, renderizar_editado, abrir_carpeta; con un trabajo en marcha no se cambia nada y la API no se apaga a sí misma) y JSON en `/api/...`; lo hace la ventana (señal al hilo de la ventana, `_play(auto=True)`, `_recibir`, `_cancelar_sin_preguntar`). `DATOS/api.json`. Rapidez y conexión (2-dic): «estado» de una foto de la ventana cada segundo (`tomar_foto`, 0,6 ms), HTTP/1.1, puerto EXCLUSIVO (`_Servidor`: en Windows dos servidores compartían el 8765), herramienta `esperar` (hasta que termine o falle), y el PUENTE stdio `TrailerAutomatico.exe --mcp` (`mcp_puente.py`): contesta initialize/tools/list sin el programa y, si está cerrado con la API encendida, lo abre; es el comando copiado al encenderla (`claude mcp add --scope user trailer-automatico -- <exe> --mcp`). El aviso al encenderla: «Conectar con Claude» (`api_local.conectar_claude`: el puente en Claude Code —con su `claude.exe` o en `~/.claude.json`— y en `claude_desktop_config.json` de la app de Claude, normal, de la Tienda o Mac), «Copiar comando», «Cerrar». El diálogo «conector personalizado» de Claude NO sirve: lo abre Anthropic desde internet (pide HTTPS público).
- **Avisos sonoros** (2-dic): al terminar «pling» + voz «Proyecto terminado»; al fallar «dun dun» + voz «Por favor, revisa un error», repetido cada 2 min (la persona: «cada 2 minutos hasta que yo vuelva») hasta que se atiende o empieza otro trabajo; con cada aviso, la notificación de Windows (`_notificar_sistema`, QSystemTrayIcon: tocarla trae la ventana) y el botón de la barra parpadeando (`QApplication.alert`); el popup de error ofrece «Continuar el armado» (si quedó a medias), «Ver el registro» y «Entendido» (`avisos_sonoros.py`, `trailer_xv._aviso_sonoro`); antes de sonar, el volumen del equipo sin silencio y al 30 % (`avisos_sonoros.VOLUMEN_AVISO`, la persona: «al 30 % cada aviso»; `volumen.py`, Core Audio con ctypes). Los WAV en `recursos/avisos` (`herramientas/hacer_avisos.py` + `voz_winrt.ps1`, voz de Windows es-MX). `TRAILER_AVISOS=0` los calla.
- **Popups:** nunca `QMessageBox` ni cuadros del sistema: `self._popup(...)` / `self._si(...)` (`piezas.Popup`). Toda pieza nueva lleva su animación.
- **Ventana:** en su hilo nada de API de Resolve, `subprocess` ni `sleep` (van en `Trabajo`, `EstadoDV`, `qt_kit.correr_en_hilo`).
- **Fluidez** (`mapa id=animaciones`, `id=arranque`): animar a 60 c/s por tiempo (`piezas.CUADRO_MS`); nada repinta la ventana entera salvo el cielo (20 c/s). Medir lo nuevo con `herramientas/medir_fluidez.py` (equipo tranquilo). Ventana con `setSwapInterval(0)` y nacida en RHI (`_ancla_rhi`); sin filtros de eventos globales (bordes = `BordeVentana`); QML por partes; disco en hilos. Nunca `QApplication.setStyleSheet` después de abrir (la hoja va en la ventana, `_hoja()`), ni sonido (`vistas_ajustes._hilo_sonido`) ni `QGraphicsOpacityEffect` sobre piezas grandes en el hilo de la ventana (`Popup._congelar`); avisos de tamaño pendientes en reposo (`_preparar_fotos`).
- **Arranque:** UN solo motor QML para todas las piezas (`barra_qml.motor_qml`); las fuentes de reserva se preparan en el hilo «fuentes» ANTES de mostrar la ventana (con la ventana a la vista la trababan 0,6 s); nada de `import numpy` al abrir (`chequeo` usa `find_spec`). UNA familia de fuente; al abrir ningún símbolo que Segoe UI no traiga (✓ ☰ ✕ ▶ ⤓ ⚠ ✎, emojis); nada pesado antes de la ventana (numpy, Pillow, lecturas grandes).
- **Inicio:** el astrolabio vivo (`piezas.Astrolabio`, videos en `recursos/animaciones`); la escena de CineCaptions, oculta. Cada animación pinta solo mientras se ve.
- **Rutas:** siempre `rutas.py` (en el .exe todo queda en `sys._MEIPASS`): `import rutas` pone el código en `sys.path` (un script suelto agrega antes `PROGRAMA/nucleo`); un .py por ruta con `rutas.codigo("x.py")`; versión, perfiles y LEEME en `rutas.CONFIG_PROG`.

## Montaje (cada regla ENTERA en el «VIGENTE» de su tema: `mapa id=armado` · `textos` · `sonido` · `color` · `efectos` · `formatos` · `musica` · `entrega` · `pack` · `analisis` · `ia-tomas` · `material`)
- **armado**: sin repetir (2 usos por toma y escena) · escena continua ≤ 40 % · 15/30 = el VIDEO del evento (momentos en vivo completos con su audio; fotos ≤ 10 %) · 1 y 3 min, fotos ≤ 20 % · la historia real (un momento de cada clave) · quien habla, en su cara · aéreas sin despegue · cámara lenta · speed ramp (apagado, sin ver en DaVinci) · variedad por imagen · Horizontal Automático / Con plantilla / las dos · calcar la referencia · estabilizador propio (planos ≤ 20 s).
- **efectos**: 8 fotos en la intro y UNA al final · intro «Zoom» (+ `XV_RAMPA_ZOOM.wav`). **textos**: una frase solo sobre su momento; tiempos de frases y capítulos; inicio, final y nombre de las plantillas.
- **sonido**: voz original solo de quien habla de corrido · voz envolvente 15/30 · sin vítores de biblioteca. **musica**: plantilla con la música cortada = la MISMA canción alargada, nunca otra · canciones a gusto (nada se borra).
- **analisis / ia-tomas / material**: momentos del día · tomas giradas · tomas malas fuera · la festejada = la cara en más archivos · IA de las tomas · hora del celular Android por el nombre · fotos de lado = copia derecha.
- **color**: HOY SIN COLOR NI NITIDEZ, salvo los nodos guardados de la persona (1 RUIDO · 2 NITIDEZ · 3 COLOR); plantillas verticales sin color. **pack**: con mWedding, solo sus transiciones y títulos (ImportFusionComp), con sus letras instaladas y el rango hasta su animación.
- **entrega**: ningún cuadro negro · revisión con IA · un render «Failed» se explica con `herramientas/por_que_fallo.py` · hoja de contacto antes de dar por bueno · MOV H.265 a -14 LUFS.

## Al cambiar algo
- **Mapa:** tema nuevo o cambiado en `PROGRAMA/docs/mapa.json` (cada nota empieza diciendo de qué trata: es su título; símbolo repetido como `modulo.nombre`). Una regla que cambia se corrige en el «vigente» de su tema (cómo es HOY, una línea) y la historia va como nota; lo que queda abierto va al tema `pendientes` y se quita al cerrarlo. Luego `python PROGRAMA/herramientas/mapa_codigo.py generar`.
- **Probar:** SIEMPRE con `TRAILER_LIBERAR=0`: al abrir, el programa cierra DxO y Retouch4me del todo, TODOS sus procesos (por nombre, por su carpeta y sus hijos: `liberar.de_google_y_claude`), y da prioridad alta al programa, a DaVinci y a lo que abre, repasada cada 20 s al armar (`liberar.prioridad`, `seguir_prioridad`); los dos siempre, sin interruptor (2-dic) (Claude y Google NUNCA: `liberar.NUNCA`).
- **Antivirus** (un usuario con Kaspersky: «Trojan.Win32.Generic» por comportamiento): nunca terminar a la fuerza ni tocar procesos de OTROS programas (solo la X) salvo DxO y Retouch4me, y la prioridad alta de DaVinci y de lo propio (2-dic, la persona: «que cierre por completo»; DxO PureRAW vive en la bandeja y no hace caso a la X: `liberar._FORZABLES`), ni abrir PowerShell/consolas para leer el equipo (`equipo.py`: registro de Windows y Toolhelp). El .exe no está firmado: firmarlo es lo que más ayuda (pendiente de comprar el certificado). Con un antivirus de terceros activo, al abrir sale una vez el popup guiado con los pasos de SU excepción (`_aviso_antivirus`, `PASOS_ANTIVIRUS`, estado `antivirus_excepcion`; probar con `TRAILER_PROBAR_ANTIVIRUS=1`).
- **Modo liviano** (`rendimiento.py`; video < 10 GB, sin NVIDIA o RAM < 24 GB; `TRAILER_PERFIL`): sin Gemma, un cuadro cada 6 s, ¼ de los núcleos y NADA en prioridad alta (los procesos propios por debajo de lo normal). Un usuario con RTX 4050 de 6 GB: «ni el mouse ni el teclado puede usar». Nada de PowerShell oculto (ni para avisos ni para leer Defender). El .exe va sin el archivo de módulos pegado (`append_pkg=False`: `TrailerAutomatico.pkg` al lado): Kaspersky le negaba leer su propio .exe al importar `licencia`.
- **Registro:** cada sesión anota el equipo (`equipo.texto`: versión, Windows, CPU, RAM, video, DaVinci, antivirus, disco) y todo lo copiado lo lleva arriba; `registro.vigilar_ventana` anota en qué estaba la ventana si se congela > 3 s. Arneses en el scratchpad (motor simulado, `grab()` de la ventana real); contra Resolve sin tocar nada `python PROGRAMA/interfaz/trailer_xv.py --seco`; el plan sin DaVinci `python PROGRAMA/herramientas/storyboard.py 1min sb.jpg`; recetas en `mapa id=pruebas`.
- **Compilar:** solo si la persona lo pide; SOLO Windows y Mac Apple Silicon (nada de Intel). 1) subir `version.txt`; 2) `pwsh -File PROGRAMA/compilar/windows/construir.ps1` (→ `3 INSTALADORES/Windows`; SIEMPRE se borran los instaladores viejos: solo queda el .exe y .dat de la versión nueva; nunca con un armado corriendo —`TrailerAutomatico.exe --trabajo`—: esperar; con sesiones a medias, en un worktree limpio en HEAD revisando antes lo terminado sin commit); 3) instalar con `/silencioso` (cierra el programa abierto: preguntar antes); 4) Mac: commit + push y `pwsh -File PROGRAMA/compilar/mac/construir_desde_windows.ps1` (→ `3 INSTALADORES/Mac`).
- **Repo PÚBLICO:** música, SFX y fuentes con licencia nunca van tal cual: canciones con derechos llevan « - » y el título en el nombre; fuera de git y de la actualización pública (y «Tu música», `recursos/musica/TU MUSICA`, entera); Mac: `python PROGRAMA/compilar/protegidos.py cifrar` y subir `recursos_protegidos`.
- **Tokens:** no releer lo leído; un armado en curso con `python PROGRAMA/herramientas/avance.py` (`tiempos` = minutos por etapa), nunca el registro, y sin consultar mientras corre; salidas largas con `Select-Object -Last N`; lo medido y lo ya intentado en `mapa id=tiempos`.
- **Icono:** `PROGRAMA/interfaz/icono_app.py`.

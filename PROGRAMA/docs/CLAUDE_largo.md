<!-- CLAUDE.md como estaba hasta el 21-dic-2026, antes de acortarlo. NO es el vigente (ese es el de la raíz): solo para buscar con Grep la historia y el detalle de una regla. -->

# Tráiler automático — leer SOLO esto; lo demás, por demanda

App PySide6 (Python 3.14; versión en `PROGRAMA/config/version.txt`) que arma tráilers de eventos (XV, boda, bautizo, graduación, cumpleaños) en DaVinci Resolve Studio 21 y los renderiza; Windows y Mac. En Resolve: base `EVENTOS`; cada evento en SU proyecto «<EVENTO>» (carpeta del evento, hecho desde cero con el molde de fábrica al armar); `EVENTOS CINEMA` queda de molde con las plantillas `TRAILER XV - 1min/3min/15min/30min` (`mapa id=resolve`, `apis`).

## Carpetas
- Raíz: a la vista solo `PROGRAMA` y `3 INSTALADORES` (Windows .exe · Mac .dmg); ocultos `.git*`, `.github`, `.claude`, este `CLAUDE.md`. Nada más ahí: lo arregla solo `herramientas/ordenar_raiz.py` (gancho Stop de `.claude/settings.json`, al final de cada turno): oculta lo que va oculto y lo suelto va a `PROGRAMA/datos/SUELTOS DE LA RAIZ` (nunca se borra).
- `PROGRAMA`: solo carpetas. Código: `interfaz/` (ventana; QML en `interfaz/qml/` con `barra_qml.py`), `nucleo/` (motor, rutas, registro, tareas), `analisis/`, `armado/`, `entrega/`, `herramientas/`. Además `config/`, `datos/`, `recursos/`, `recursos_protegidos/`, `dctl/`, `compilar/`, `docs/` y `plugins/` (packs de la persona con licencia: mWedding y overlays verticales; en .gitignore, nunca al repo ni al instalador: `mapa id=pack`) y `respaldo_pc/` (en .gitignore: TODO lo que vive fuera del programa por si se borra la PC —modelos de IA, motor local, CineCaptions, earshot, token de Hugging Face, claves, datos, plantillas de Fusion, LUT, fuentes—; se actualiza con `pwsh -File PROGRAMA/herramientas/respaldar_pc.ps1` y vuelve con `python PROGRAMA/herramientas/restaurar_pc.py --hacer`). Cada archivo nuevo en su carpeta; al crear carpeta, `python PROGRAMA/herramientas/iconos_carpetas.py`.
- `1 MATERIAL` (FOTOS · VIDEOS · DRON · ANTERIORES) va por dentro (`DATOS/trabajo` o `PROGRAMA/datos/trabajo`); lo soltado no se copia.
- Salida en el Escritorio: `EVENTO TERMINADO - <evento>/VIDEO TERMINADO` (al terminar, cada video en `1 TRAILERS` · `2 VERTICALES` · `3 VIDEOS LARGOS` · `4 DRON`: `rutas.ordenar_videos`, mejora 2506; buscar con `rutas.videos_del_evento`) (`TRAILER FINAL <nombre o MIS XV/MI BODA>` si dura < 10 min, `VIDEO LARGO …` si más; ` VERTICAL`; dos del mismo tipo llevan `(1 MIN)` o `(PLANTILLA 1)`: `rutas.nombre_entrega`; líneas y .drp siguen con `nombre_video`); un .drp por video POR DENTRO, en `DATOS/plantillas_eventos/<evento>` (`rutas.plantillas_evento`; desde la 1.9.92 ya no en `PLANTILLAS DE LOS VIDEOS` de fuera).
- Proxies: todos en `Videos/PROXIES TRAILER AUTOMATICO` (`rutas.carpeta_proxies`), nombre = video + tamaño, con audio PCM y el timecode del original o DaVinci los rechaza (`editable.arreglar_proxy`).
- LEEME: `PROGRAMA/config/LEEME.txt`. Sin instalar: `PROGRAMA/herramientas/ARMAR TRAILERS.bat` / `.command`.

## Encontrar algo sin leer archivos
0. Si sigue algo de antes: `mapa id=pendientes` (lo que quedó abierto).
1. `python PROGRAMA/herramientas/mapa_codigo.py mapa <palabras>` → tema; `mapa id=<tema>` → lo **VIGENTE** en corto (una línea por regla; entera: `mapa id=<tema> vigente N` o `vigente <palabras>`), archivos, símbolos con línea, temas conectados y las 10 notas más nuevas; nota entera: `mapa id=<tema> nota N` o `buscar <palabras>`; las viejas: `historia` (`notas` = todas: caro).
1b. DaVinci abierto, sin cambiar de proyecto: `python PROGRAMA/herramientas/davinci_abierto.py` (en un script: `davinci_abierto.conectar()`; NUNCA `motor.conectar_resolve` para probar: abre EVENTOS CINEMA). Un render «Failed»: `python PROGRAMA/herramientas/por_que_fallo.py`.
2. `conexiones <módulo|tema>` · `donde <nombre>` · `simbolo <nombre>` (`modulo.nombre` si se repite) · `modulo <archivo>` · `llamadas <nombre>`.
3. Si falta: Grep + Read con offset/limit (~60 líneas). Historia y medidas de una regla: Grep en `PROGRAMA/docs/reglas_detalle.md` o `SKILL.md`.
4. NUNCA leer enteros: `build_trailers.py`, `armar_ref.py`, `intro_fotos.py`, `trailer_xv.py`, `escena_go.py`, `estilos_inicio.py`, `orbe_mecanica.py`, `SKILL.md`, `reglas_detalle.md`, `PROGRAMA/datos/**`, `PROGRAMA/recursos/**`.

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
- **efectos**: Intros (Zoom por defecto; 10 de composición en «Ver más» con su caption de apertura) y su SFX, overlays de luz, título detrás de la persona
- **analisis-seguro**: Análisis que no se pierde: metadatos, guardado, flujo NTFS, buscar.py
- **permisos**: Popup de permisos al abrir (Windows y Mac)
- **licencia**: Licencia: claves TA- de cinemaproductions.shop (activar, verificar firmado, 2 equipos, 7 días sin internet)
- **ia-descarga**: IA grandes por defecto: el programa baja solo su motor Python y los modelos (Gemma 4, CLIP, SigLIP 2, WavLM, Whisper) a DATOS/ia
- **ia-tomas**: IA de las tomas: belleza CLIP+LAION, momentos clave por texto, emoción en caras (HSEmotion), voz con Whisper
- **pack**: Pack de efectos de la persona (PROGRAMA/plugins): mWedding (transiciones, títulos, intros, luces) y overlays verticales con sonido
- **apis**: Con qué habla el programa: DaVinci (scripting y Fusion), ffmpeg, IA locales por puerto, licencia y actualizaciones
- **api-mcp**: API local y MCP: Claude Code, otra IA u otro programa controlan el programa (estado, armar, ajustes, plantillas)
- **estilo**: Tu estilo: el programa aprende el ritmo de tus videos terminados (Plotline «Your style»)
- **pendientes**: Lo que quedó ABIERTO: fallos sin causa, cosas por ver en DaVinci, por publicar (mirar al seguir algo)
<!-- MAPA:FIN -->

## Reglas que no se rompen
- **La persona:** español, respuestas breves, PowerShell 7; plan corto antes de tareas grandes.
- **Resolve:** preguntar antes de cambiar de proyecto · nunca `pm.SaveProject()` sobre "Untitled Project" (sale «Crear proyecto» y la API se cuelga) · nunca `InsertFusionTitleIntoTimeline` ni la herramienta Shadow de Fusion · los cambios de clips solo en la timeline activa y ya asentada.
- **Plantillas** `TRAILER XV - *`: no se tocan; cada evento es un duplicado.
- **Editable:** al terminar, la línea queda abierta en Edición y un .drp por video (solo esa línea) en `DATOS/plantillas_eventos/<evento>`. ▶ rearma y reemplaza: sobre un evento ya armado se pregunta antes; lo retocado a mano sale con «Renderizar lo editado».
- **Sala de espera:** soltar NO arma: queda en el Inicio (`piezas.Sala`); solo arma con «Empezar». Con el material ya analizado, DaVinci se abre ESCONDIDO al momento y se cierra si en 10 min no se arma o al cerrar el programa (`motor.abrir_davinci_escondido` → `mapa id=resolve`). MIENTRAS ARMA, soltar OTRO evento lo pone en la **cola de eventos** (`_encolar`, menú del logo > «Cola de eventos»): se arma solo al terminar bien el de antes → `mapa id=boton-play`.
- **Continuar:** un armado cortado queda en `armado_en_curso.json` y al abrir se ofrece seguir (no rehace lo armado ni lo renderizado; versión por versión) → `mapa id=boton-play`.
- **Lo analizado no se vuelve a analizar** (la persona: «por ley»): rearmar un evento ya analizado SOLO arma; giros, voces, temblor, golpes de cada canción y capturas de la intro quedan guardados → `mapa id=tiempos`.
- **Soltar:** la carpeta se usa DONDE ESTÁ (en memoria USB se copia una vez a `Videos/MATERIAL TRAILER AUTOMATICO`: `motor.traer_de_usb`); al armar se renombra en su sitio; NUNCA se borra ningún archivo; otra carpeta se une al evento → `mapa id=soltar`.
- **Licencia** (`mapa id=licencia`): instalado, sin clave TA- vigente no se arma (`licencia.exigir`); desde el código no se pide. Las llaves privadas (`~/TrailerAutomatico_claves`, copia en `PROGRAMA/claves_privadas`, en .gitignore) nunca al repo; las de actualizaciones se rehicieron el 29-nov (las viejas se perdieron). Web y servidor: `E:/RECURSOS PREMIUN/WEB CINEMA PRODUCTIONS`.
- **Plantillas ≠ material:** el video de una plantilla (de la persona o de fábrica, `recursos/plantillas_ref`) NUNCA entra como toma del evento (`rutas.es_video_de_plantilla`, en `analizar_material.listar`).
- **Material:** solo fotos JPG; sin JPG, la intro sale de capturas del video (`motor.capturas_intro`, por dentro en `CAPTURAS`). El VERTICAL 9:16 de 1 min sale solo si se elige en «Vertical» (18-dic, mejora 2375; apagada, sale siempre con el de 1 min: `motor._vertical_1min`).
- **API y MCP:** Ajustes > «API» (apagada de fábrica): HTTP solo en 127.0.0.1:8765 con clave, MCP en `/mcp` y el puente `TrailerAutomatico.exe --mcp`; con un trabajo en marcha no se cambia nada → `mapa id=api-mcp`.
- **Avisos sonoros:** al terminar «pling» + voz; al fallar «dun dun» + voz cada 2 min hasta que se atiende, al 30 % de volumen, con notificación de Windows (`avisos_sonoros.py`, `TRAILER_AVISOS=0`); y al celular con ntfy si está encendido en Ajustes (`aviso_celular.py`) → `mapa id=boton-play`.
- **Popups:** nunca `QMessageBox` ni cuadros del sistema: `self._popup(...)` / `self._si(...)` (`piezas.Popup`). Toda pieza nueva lleva su animación.
- **Ventana:** en su hilo nada de API de Resolve, `subprocess` ni `sleep` (van en `Trabajo`, `EstadoDV`, `qt_kit.correr_en_hilo`).
- **Fluidez:** animar por tiempo a 60 c/s (`piezas.CUADRO_MS`), solo el cielo repinta todo, medir con `herramientas/medir_fluidez.py`; nunca `setStyleSheet` de la app tras abrir, ni sonido ni `QGraphicsOpacityEffect` grande en el hilo de la ventana → `mapa id=animaciones`.
- **Arranque:** UN motor QML (`barra_qml.motor_qml`), fuentes en su hilo antes de mostrar, nada pesado (numpy, Pillow) antes de la ventana, una familia de fuente sin símbolos raros → `mapa id=arranque`.
- **Inicio:** el astrolabio vivo (`piezas.Astrolabio`, videos en `recursos/animaciones`); la escena de CineCaptions, oculta. Cada animación pinta solo mientras se ve.
- **Rutas:** siempre `rutas.py` (en el .exe todo queda en `sys._MEIPASS`): `import rutas` pone el código en `sys.path` (un script suelto agrega antes `PROGRAMA/nucleo`); un .py por ruta con `rutas.codigo("x.py")`; versión, perfiles y LEEME en `rutas.CONFIG_PROG`.

## Montaje (cada regla ENTERA en el «VIGENTE» de su tema: `mapa id=armado` · `textos` · `sonido` · `color` · `efectos` · `formatos` · `musica` · `entrega` · `pack` · `analisis` · `ia-tomas` · `material`)
- **armado**: sin repetir (2 usos por toma y escena) · escena continua ≤ 40 % · 15/30 = el VIDEO del evento (momentos en vivo completos con su audio; fotos ≤ 10 %) · 1 y 3 min, fotos SOLO en la intro · la historia real (un momento de cada clave) · quien habla, en su cara · aéreas sin despegue · cámara lenta · speed ramp (apagado, sin ver en DaVinci) · variedad por imagen · Horizontal Automático / Con plantilla / las dos · calcar la referencia · estabilizador propio (planos ≤ 20 s).
- **formatos**: TODA plantilla vertical y AUTOMATICO 1-3 = SOLO tomas verticales (ni horizontales, ni dron, ni fotos: `armar_ref.solo_vertical`); en las automáticas, cortes al golpe fuerte y menos cortes si hay pocas tomas buenas (`automaticas.replanear`).
- **efectos**: 8 fotos en la intro y ninguna más; el final, una toma de la FIESTA que se funde a negro · intro «Zoom» (+ `XV_RAMPA_ZOOM.wav`) · 10 intros de composición en Horizontal › «Ver más» (`intro_fotos.py`: un clip hecho con las 8 fotos, con su SFX y su caption de apertura dentro); cualquiera, también en 9:16 con su diseño vertical (mejora 2376). **textos**: una frase solo sobre su momento; tiempos de frases y capítulos; inicio, final y nombre de las plantillas.
- **sonido**: voz original solo de quien habla de corrido · voz envolvente 15/30 · sin vítores de biblioteca. **musica**: plantilla con la música cortada = la MISMA canción alargada, nunca otra · canciones a gusto (nada se borra).
- **analisis / ia-tomas / material**: momentos del día · tomas giradas · tomas malas fuera · la festejada = la cara en más archivos · IA de las tomas · hora del celular Android por el nombre · fotos de lado = copia derecha.
- **color**: HOY SIN COLOR NI NITIDEZ, salvo los nodos guardados de la persona (1 RUIDO · 2 NITIDEZ · 3 COLOR); plantillas verticales sin color. **pack**: con mWedding, solo sus transiciones y títulos (ImportFusionComp), con sus letras instaladas y el rango hasta su animación.
- **entrega**: ningún cuadro negro · revisión con IA · un render «Failed» se explica con `herramientas/por_que_fallo.py` · hoja de contacto antes de dar por bueno · render SIEMPRE con «H.265 Master» de DaVinci (`preajuste.poner`) a -14 LUFS.

## Al cambiar algo
- **Mapa:** tema nuevo o cambiado en `PROGRAMA/docs/mapa.json` (cada nota empieza diciendo de qué trata: es su título; símbolo repetido como `modulo.nombre`). Una regla que cambia se corrige en el «vigente» de su tema (cómo es HOY, una línea) y la historia va como nota; lo que queda abierto va al tema `pendientes` y se quita al cerrarlo. Se anota con `python PROGRAMA/herramientas/mapa_codigo.py anotar <tema> vigente|nota <texto|@archivo>` (`vigente N` la cambia · `quitar N` · `simbolos` · `resumen`; regenera solo; nunca un script de JSON), y ahí va también DÓNDE está lo que costó encontrar (función y archivo), para no releer el proyecto la próxima vez.
- **Probar:** SIEMPRE con `TRAILER_LIBERAR=0` (al abrir cierra DxO y Retouch4me; la ventana en prioridad alta siempre; el armado en Normal y todo trabajo aparte con tope de procesador del 85 %, `rendimiento.tope_cpu`; Claude nunca) → `mapa id=pruebas`.
- **Antivirus:** nunca terminar a la fuerza procesos de OTROS programas (salvo DxO y Retouch4me) ni abrir consolas para leer el equipo; el .exe va sin firmar y sin el .pkg pegado → `mapa id=instalador`.
- **Modo liviano** (`rendimiento.py`: < 10 GB de video, sin NVIDIA o RAM < 24 GB): sin Gemma ni el oído nuevo, menos núcleos, nada en prioridad alta → `mapa id=tiempos`.
- **Registro:** cada sesión anota el equipo; congelones > 3 s los anota `registro.vigilar_ventana`; el plan sin DaVinci con `herramientas/storyboard.py 1min sb.jpg` → `mapa id=registro`, `id=pruebas`.
- **Compilar:** solo si la persona lo pide; SOLO Windows y Mac Apple Silicon (nada de Intel). 1) subir `version.txt`; 2) `pwsh -File PROGRAMA/compilar/windows/construir.ps1` (→ `3 INSTALADORES/Windows`; SIEMPRE se borran los instaladores viejos: solo queda el .exe y .dat de la versión nueva; nunca con un armado corriendo —`TrailerAutomatico.exe --trabajo`—: esperar; con sesiones a medias, en un worktree limpio en HEAD revisando antes lo terminado sin commit); 3) instalar con `/silencioso` (cierra el programa abierto: preguntar antes); 4) Mac: commit + push y `pwsh -File PROGRAMA/compilar/mac/construir_desde_windows.ps1` (→ `3 INSTALADORES/Mac`).
- **Repo PÚBLICO:** música, SFX y fuentes con licencia nunca van tal cual: canciones con derechos llevan « - » y el título en el nombre; fuera de git y de la actualización pública (y «Tu música», `recursos/musica/TU MUSICA`, entera); Mac: `python PROGRAMA/compilar/protegidos.py cifrar` y subir `recursos_protegidos`.
- **Tokens:** no releer lo leído; `mapa id=X` da cada regla vigente CORTA (`mapa id=X vigente [N|palabras]` la entera); el código de UNA función con `simbolo`; para anotar en el mapa, `mapa_codigo.py anotar`; para editar sin releer, `herramientas/parche.py`; para mirar una intro de fotos sin DaVinci, `herramientas/hacer_intros_fotos.py --hoja <carpeta>`; para probar funciones de build_trailers sin correrlo, `herramientas/bt_suelto.py`; capturas de la ventana (web) con `herramientas/capturas_web/capturar.py`; un armado en curso con `python PROGRAMA/herramientas/avance.py` (`tiempos` = minutos por etapa), nunca el registro, y sin consultar mientras corre; salidas largas con `Select-Object -Last N`; lo medido y lo ya intentado en `mapa id=tiempos`.
- **Icono:** `PROGRAMA/interfaz/icono_app.py`.

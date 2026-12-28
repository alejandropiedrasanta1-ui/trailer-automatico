# Tráiler automático — leer SOLO esto; lo demás, por demanda

App PySide6 (Python 3.14; versión en `PROGRAMA/config/version.txt`) que arma tráilers de eventos (XV, boda, bautizo, graduación, cumpleaños) en DaVinci Resolve Studio 21 y los renderiza; Windows y Mac. En Resolve: base `EVENTOS`; cada evento en SU proyecto «<EVENTO>», hecho desde cero con el molde al armar; `EVENTOS CINEMA` queda de molde con las plantillas `TRAILER XV - 1min/3min/15min/30min` (`mapa id=resolve`, `apis`).

## Encontrar algo sin releer (un gancho lo vigila)
- **Candado:** `PROGRAMA/herramientas/guardia_lectura.py` (PreToolUse de `.claude/settings.json`) NIEGA leer entero un archivo de más de 400 líneas (Read solo con `limit` ≤ 200), `docs/mapa.json` siempre, releer un trozo que no cambió (la segunda vez pasa) y `cat`/`Get-Content` sin recorte. Se prueba con `--probar`; lo apaga `TRAILER_GUARDIA=0`. Y `guardia_sesion.py` avisa cuando la sesión pasa de 200.000 tokens: acabar, anotar y seguir en otra. Tampoco enteros `PROGRAMA/datos/**` ni `PROGRAMA/recursos/**`.
0. Si sigue algo de antes: `mapa id=pendientes vigente <palabras>` (lo que quedó abierto).
1. `python PROGRAMA/herramientas/mapa_codigo.py mapa <palabras>` → tema (`mapa` solo = todos con su descripción); `mapa id=<tema>` → lo **VIGENTE** en corto (tope 4.000 caracteres; la regla entera: `mapa id=<tema> vigente N` o `vigente <palabras>`), archivos, símbolos con línea, temas conectados y las notas más nuevas (entera: `nota N` o `buscar <palabras>`; viejas: `historia`; `notas` = todas: caro).
2. `simbolo <nombre>` = el código de UNA función (`modulo.nombre` si se repite) · `donde <nombre>` · `modulo <archivo> [palabras]` · `llamadas <nombre>` · `conexiones <módulo|tema>`.
3. Si falta: Grep + Read con offset/limit (~60 líneas). Historia y detalle de una regla: Grep en `PROGRAMA/docs/reglas_detalle.md`, `SKILL.md` o `CLAUDE_largo.md` (este archivo antes de acortarlo el 21-dic).
4. DaVinci abierto, sin cambiar de proyecto: `python PROGRAMA/herramientas/davinci_abierto.py` (en un script: `davinci_abierto.conectar()`; NUNCA `motor.conectar_resolve` para probar: abre EVENTOS CINEMA). Un render «Failed»: `python PROGRAMA/herramientas/por_que_fallo.py`.
5. Herramienta antes de inventar (todas en `PROGRAMA/herramientas`): editar sin releer, `parche.py`; funciones de build_trailers sin correrlo, `bt_suelto.py`; una intro de fotos sin DaVinci, `hacer_intros_fotos.py --hoja <carpeta>`; capturas de la ventana, `capturas_web/capturar.py`; un armado en curso, `avance.py` (`tiempos` = minutos por etapa; nunca el registro, ni consultar mientras corre); el plan sin DaVinci, `storyboard.py 1min sb.jpg`. Salidas largas con `Select-Object -Last N`; lo medido y lo ya intentado, en `mapa id=tiempos`.
6. Una tarea = una sesión: al terminar, lo abierto se anota en `pendientes` y lo siguiente va en sesión nueva; las búsquedas amplias, a un subagente.

## Temas del mapa (`mapa id=<tema>`)
<!-- MAPA:INICIO (lo escribe PROGRAMA/herramientas/mapa_codigo.py generar) -->
`que-entra` · `boton-play` · `inicio-escena` · `ventana` · `diseno` · `animaciones` · `arranque` · `material` · `soltar` · `rutas` · `analisis` · `oido` · `resolve` · `armado` · `media-pool` · `color` · `textos` · `sonido` · `formatos` · `entrega` · `editable` · `perfiles` · `instalador` · `mac` · `registro` · `ia-resolve` · `actualizaciones` · `limpieza` · `pruebas` · `tiempos` · `musica` · `efectos` · `analisis-seguro` · `permisos` · `licencia` · `ia-descarga` · `ia-tomas` · `pack` · `apis` · `api-mcp` · `estilo` · `pendientes`
<!-- MAPA:FIN -->

## Carpetas
- Raíz: a la vista solo `PROGRAMA` y `INSTALADORES`; ocultos `.git*`, `.github`, `.claude`, este `CLAUDE.md`. Lo suelto lo mueve solo `herramientas/ordenar_raiz.py` (gancho Stop) a `PROGRAMA/datos/SUELTOS DE LA RAIZ`; nunca se borra.
- `PROGRAMA`: solo carpetas. Código: `interfaz/` (QML en `interfaz/qml/`), `nucleo/`, `analisis/`, `armado/`, `entrega/`, `herramientas/`; además `config/`, `datos/`, `recursos/`, `recursos_protegidos/`, `dctl/`, `compilar/`, `docs/`. En .gitignore, nunca al repo ni al instalador: `plugins/` (`mapa id=pack`) y `respaldo_pc/` (NO está: la persona lo quitó el 25-dic; `herramientas/respaldar_pc.ps1` lo vuelve a crear, 195 GB: solo si lo pide). Cada archivo nuevo en su carpeta; al crear carpeta, `python PROGRAMA/herramientas/iconos_carpetas.py`.
- Material (`1 MATERIAL`) por dentro, en `DATOS/trabajo`; lo soltado no se copia. Proxies en `Videos/PROXIES TRAILER AUTOMATICO`, con audio PCM y el timecode del original (`editable.arreglar_proxy`).
- Salida en el Escritorio: `EVENTO TERMINADO - <evento>/VIDEO TERMINADO` (`1 TRAILERS` · `2 VERTICALES` · `3 VIDEOS LARGOS` · `4 DRON`; buscar con `rutas.videos_del_evento`); un .drp por video por dentro, en `DATOS/plantillas_eventos/<evento>` → `mapa id=rutas`.
- LEEME: `PROGRAMA/config/LEEME.txt`. Sin instalar: `PROGRAMA/herramientas/ARMAR TRAILERS.bat` / `.command`.

## Reglas que no se rompen
- **La persona:** español, respuestas breves, PowerShell 7; plan corto antes de tareas grandes.
- **Resolve:** preguntar antes de cambiar de proyecto · nunca `pm.SaveProject()` sobre "Untitled Project" (sale «Crear proyecto» y la API se cuelga) · nunca `InsertFusionTitleIntoTimeline` ni la herramienta Shadow de Fusion · los cambios de clips solo en la timeline activa y ya asentada.
- **Plantillas** `TRAILER XV - *`: no se tocan; cada evento es un duplicado. El video de una plantilla (de la persona o de fábrica) NUNCA entra como toma del evento (`rutas.es_video_de_plantilla`).
- **Editable:** al terminar, la línea queda abierta en Edición y un .drp por video (solo esa línea) en `DATOS/plantillas_eventos/<evento>`. ▶ rearma y reemplaza: se pregunta antes solo si ESE video ya estaba armado (`motor.videos_que_se_pisan`; otra plantilla no borra nada); lo retocado a mano sale con «Renderizar lo editado».
- **Sala de espera:** soltar NO arma: queda en el Inicio (`piezas.Sala`); solo arma con «Empezar». Con el material ya analizado, DaVinci se abre ESCONDIDO y se cierra si en 10 min no se arma o al cerrar el programa. MIENTRAS ARMA, soltar OTRO evento lo pone en la cola de eventos: se arma solo al terminar bien el de antes → `mapa id=boton-play`, `resolve`.
- **Continuar:** un armado cortado queda en `armado_en_curso.json` y al abrir se ofrece seguir (no rehace lo armado ni lo renderizado) → `mapa id=boton-play`.
- **Lo analizado no se vuelve a analizar** (la persona: «por ley»): rearmar un evento ya analizado SOLO arma → `mapa id=tiempos`.
- **Soltar:** la carpeta se usa DONDE ESTÁ (de memoria USB se copia una vez a `Videos/MATERIAL TRAILER AUTOMATICO`); al armar se renombra en su sitio; NUNCA se borra ningún archivo; otra carpeta se une al evento → `mapa id=soltar`.
- **Material:** solo fotos JPG; sin JPG, la intro sale de capturas del video (`motor.capturas_intro`). El VERTICAL 9:16 de 1 min sale solo si se elige en «Vertical» (con esa mejora apagada, sale siempre con el de 1 min: `motor._vertical_1min`).
- **Licencia:** instalado, sin clave TA- vigente no se arma (`licencia.exigir`); desde el código no se pide. Las llaves privadas (`~/TrailerAutomatico_claves`, copia en `PROGRAMA/claves_privadas`, en .gitignore) nunca al repo. Web y servidor: `E:/RECURSOS PREMIUN/WEB CINEMA PRODUCTIONS` → `mapa id=licencia`.
- **API y MCP:** Ajustes > «API» (apagada de fábrica): HTTP solo en 127.0.0.1:8765 con clave, MCP en `/mcp`; con un trabajo en marcha no se cambia nada → `mapa id=api-mcp`.
- **Avisos sonoros:** al terminar «pling» + voz; al fallar «dun dun» + voz cada 2 min hasta que se atiende (`TRAILER_AVISOS=0` los calla), y al celular con ntfy si está encendido → `mapa id=boton-play`.
- **Popups:** nunca `QMessageBox` ni cuadros del sistema: `self._popup(...)` / `self._si(...)` (`piezas.Popup`). Toda pieza nueva lleva su animación.
- **Ventana:** en su hilo nada de API de Resolve, `subprocess` ni `sleep` (van en `Trabajo`, `EstadoDV`, `qt_kit.correr_en_hilo`).
- **Fluidez:** animar por tiempo a 60 c/s (`piezas.CUADRO_MS`), solo el cielo repinta todo, medir con `herramientas/medir_fluidez.py`; nunca `setStyleSheet` de la app tras abrir, ni sonido ni `QGraphicsOpacityEffect` grande en el hilo de la ventana → `mapa id=animaciones`.
- **Arranque:** UN motor QML (`barra_qml.motor_qml`), fuentes en su hilo antes de mostrar, nada pesado (numpy, Pillow) antes de la ventana, una familia de fuente sin símbolos raros → `mapa id=arranque`.
- **Inicio:** el astrolabio vivo (`piezas.Astrolabio`, videos en `recursos/animaciones`); la escena de CineCaptions, oculta. Cada animación pinta solo mientras se ve.
- **Rutas:** siempre `rutas.py` (en el .exe todo queda en `sys._MEIPASS`): `import rutas` pone el código en `sys.path` (un script suelto agrega antes `PROGRAMA/nucleo`); un .py por ruta con `rutas.codigo("x.py")`; versión, perfiles y LEEME en `rutas.CONFIG_PROG`.

## Montaje
Antes de tocar el montaje, `mapa id=<tema>` de lo que toca (`armado` · `formatos` · `efectos` · `textos` · `sonido` · `musica` · `color` · `pack` · `analisis` · `ia-tomas` · `material` · `entrega`): ahí está cada regla vigente. Las que más se rompen:
- sin repetir (2 usos por toma y escena) · 1 y 3 min, fotos SOLO en la intro (8 y ninguna más) · 15/30 = el VIDEO del evento con su audio (fotos ≤ 10 %) · el final, una toma de la FIESTA que se funde a negro.
- TODA plantilla vertical y AUTOMATICO 1-3 = SOLO tomas verticales (ni horizontales, ni dron, ni fotos).
- HOY SIN COLOR NI NITIDEZ, salvo los nodos guardados de la persona (1 RUIDO · 2 NITIDEZ · 3 COLOR) · con mWedding, solo sus transiciones y títulos (ImportFusionComp).
- voz original solo de quien habla de corrido · sin vítores de biblioteca · plantilla con la música cortada = la MISMA canción alargada, nunca otra.
- ningún cuadro negro · hoja de contacto antes de dar por bueno · render SIEMPRE con «H.265 Master» de DaVinci (`preajuste.poner`) a -14 LUFS.

## Al cambiar algo
- **Mapa:** se escribe SOLO con `python PROGRAMA/herramientas/mapa_codigo.py anotar <tema> vigente|nota <texto|@archivo>` (`vigente N` la cambia · `quitar N` · `simbolos` · `resumen`; regenera solo; nunca un script de JSON). Una regla que cambia se corrige en el «vigente» de su tema (cómo es HOY, una línea, con su título en **negrita**: es lo que queda a la vista cuando el tema se aprieta) y la historia va como nota (empieza diciendo de qué trata: es su título); lo abierto va a `pendientes` y se quita al cerrarlo. Ahí va también DÓNDE está lo que costó encontrar (función y archivo). Símbolo repetido: `modulo.nombre`. `generar` avisa de símbolos perdidos y de temas que pasan del tope.
- **Probar:** SIEMPRE con `TRAILER_LIBERAR=0` (al abrir cierra DxO y Retouch4me; la ventana en prioridad alta siempre; el armado en Normal y todo trabajo aparte con tope de procesador del 85 %, `rendimiento.tope_cpu`; Claude nunca) → `mapa id=pruebas`.
- **Antivirus:** nunca terminar a la fuerza procesos de OTROS programas (salvo DxO y Retouch4me) ni abrir consolas para leer el equipo; el .exe va sin firmar y sin el .pkg pegado → `mapa id=instalador`.
- **Modo liviano** (`rendimiento.py`: < 10 GB de video, sin NVIDIA o RAM < 24 GB): sin Gemma ni el oído nuevo, menos núcleos, nada en prioridad alta → `mapa id=tiempos`.
- **Registro:** cada sesión anota el equipo; los congelones > 3 s los anota `registro.vigilar_ventana` → `mapa id=registro`.
- **Compilar:** solo si la persona lo pide; SOLO Windows y Mac Apple Silicon (nada de Intel). 1) subir `version.txt`; 2) `pwsh -File PROGRAMA/compilar/windows/construir.ps1` (→ `INSTALADORES/Windows`; SIEMPRE se borran los instaladores viejos: solo queda el .exe y .dat de la versión nueva; nunca con un armado corriendo —`TrailerAutomatico.exe --trabajo`—: esperar; con sesiones a medias, en un worktree limpio en HEAD revisando antes lo terminado sin commit); 3) instalar con `/silencioso` (cierra el programa abierto: preguntar antes); 4) Mac: commit + push y `pwsh -File PROGRAMA/compilar/mac/construir_desde_windows.ps1` (→ `INSTALADORES/Mac`).
- **Repo PÚBLICO:** música, SFX y fuentes con licencia nunca van tal cual: canciones con derechos llevan « - » y el título en el nombre; fuera de git y de la actualización pública (y «Tu música», `recursos/musica/TU MUSICA`, entera); Mac: `python PROGRAMA/compilar/protegidos.py cifrar` y subir `recursos_protegidos`.
- **Icono:** `PROGRAMA/interfaz/icono_app.py`.

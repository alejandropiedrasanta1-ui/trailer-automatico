# Variables TRAILER_* (generado por herramientas/variables.py: no editar a mano)

132 variables. Para probar: SIEMPRE `TRAILER_LIBERAR=0` (CLAUDE.md).

- `TRAILER_ACCIONES` — (sin comentario)  
  analisis/acciones.py:81
- `TRAILER_ADELANTAR_DAVINCI` — (sin comentario)  
  nucleo/motor.py:1791
- `TRAILER_AMBIENTE` — (sin comentario)  
  armado/ambiente.py:67
- `TRAILER_AMBIENTES` — tomas con su sonido real  
  armado/build_trailers.py:396
- `TRAILER_ARCFACE` — (sin comentario)  
  analisis/caras.py:36
- `TRAILER_AVISOS` — (sin comentario)  
  interfaz/avisos_sonoros.py:29
- `TRAILER_BASE` — (sin comentario)  
  nucleo/rutas.py:216, nucleo/rutas.py:217, nucleo/rutas.py:226, nucleo/rutas.py:953 (+3)
- `TRAILER_BATERIA` — (sin comentario)  
  nucleo/rendimiento.py:746
- `TRAILER_CARAS` — (sin comentario)  
  analisis/analizar_material.py:2789
- `TRAILER_CLAP` — (sin comentario)  
  analisis/oido.py:578
- `TRAILER_CLAVE` — (sin comentario)  
  compilar/protegidos.py:84
- `TRAILER_CLAVE_FIRMA` — (sin comentario)  
  herramientas/firmar_manifiesto.py:44
- `TRAILER_COLOR` — de los videos HDR del iPhone (Input LUT del clip: no es color, es pasarlos a Rec.709). TRAILER_COLOR=1 lo vuelve a poner.  
  armado/build_trailers.py:591, armado/hdr.py:67
- `TRAILER_CONGELADO_S` — de verdad del 18-nov duro 10 min: a los 40 s se corta igual)  
  nucleo/vigia_davinci.py:37
- `TRAILER_CON_LICENCIA` — (sin comentario)  
  nucleo/licencia.py:74
- `TRAILER_CORTESIA` — (sin comentario)  
  nucleo/rendimiento.py:670
- `TRAILER_DATOS` — Pruebas (arrastrar una carpeta de mentira sin tocar el material ni los datos de verdad): TRAILER_DATOS y TRAILER_BASE  
  nucleo/rutas.py:54, nucleo/rutas.py:55, herramientas/por_que_fallo.py:51, herramientas/probar_arrastre.py:35
- `TRAILER_DEPURAR_RELLENO` — (sin comentario)  
  armado/build_trailers.py:2977
- `TRAILER_DIAG_REF` — (sin comentario)  
  armado/armar_ref.py:1564, armado/plantilla_ref.py:402
- `TRAILER_DML` — (sin comentario)  
  analisis/motor_clip.py:103, nucleo/rendimiento.py:432
- `TRAILER_DUENO` — (sin comentario)  
  nucleo/apagar.py:36
- `TRAILER_EARSHOT_PY` — (sin comentario)  
  analisis/oido.py:372, analisis/oido.py:408, analisis/oido.py:436
- `TRAILER_EN_USO` — (sin comentario)  
  interfaz/piezas.py:61
- `TRAILER_ESTORBO_DURO_S` — (16-nov) en las versiones de hasta 3 min el estorbo queda fuera del todo (solo lo limpio)  
  armado/build_trailers.py:3363
- `TRAILER_ESTRICTO` — (18-nov) reglas estrictas: nada dudoso aunque falte material  
  armado/build_trailers.py:3362
- `TRAILER_FIESTA` — para probar: como si hubiera mucho baile  
  armado/build_trailers.py:3714, armado/build_trailers.py:3716
- `TRAILER_FLORENCE` — (sin comentario)  
  analisis/florence.py:62
- `TRAILER_FOTOS_INICIO` — quieta). Sin el shader de la nebulosa (TRAILER_NEBULOSA=1 lo trae); TRAILER_FOTOS_INICIO=0 apaga todo.  
  interfaz/trailer_xv.py:1165, interfaz/trailer_xv.py:1208
- `TRAILER_FRENAR_REPOSO` — lo trae de vuelta  
  interfaz/animacion.py:180, interfaz/piezas.py:78
- `TRAILER_FUSION_SIN_VISOR` — ver armar: 3b en la página Media  
  armado/armar_ref.py:555, armado/build_trailers.py:5315
- `TRAILER_GEMMA` — (sin comentario)  
  analisis/vision_ia.py:378
- `TRAILER_GEMMA_BITS` — 4 = capas en 4 bits (menos tarjeta); 0 = enteras  
  analisis/servidor_gemma.py:37
- `TRAILER_GEMMA_GRAFOS` — TRAILER_GEMMA_GRAFOS=0 lo apaga. Sin triton: torch.compile no sirve aquí (recompila en cada palabra: probado).  
  analisis/servidor_gemma.py:286
- `TRAILER_GEMMA_HILOS` — nucleos del procesador para torch (0 = los que quiera)  
  analisis/servidor_gemma.py:38
- `TRAILER_GEMMA_LOTE` — (sin comentario)  
  analisis/servidor_gemma.py:265
- `TRAILER_GEMMA_PUERTO` — MEDIDO (RTX 5070 Ti): carga 17 s, 9,0 GB de memoria de video, y atiende UNA pregunta a la vez (ver mapa id=analisis).  
  analisis/vision_ia.py:376
- `TRAILER_GEMMA_REPOSO` — sin una); en el armado son sueltas: a los 90 s sin preguntas suelta la tarjeta y volver a cargar cuesta 17 s.  
  analisis/servidor_gemma.py:35
- `TRAILER_GENTE_MIN` — (pruebas) TRAILER_GENTE_MIN=1 lo apaga  
  armado/build_trailers.py:264, armado/build_trailers.py:265
- `TRAILER_GESTOS` — (sin comentario)  
  analisis/gestos.py:39
- `TRAILER_GLOBOS` — TRAILER_GLOBOS=1 los trae de vuelta.  
  interfaz/piezas.py:33
- `TRAILER_GUION_IA` — (sin comentario)  
  armado/guion_voz.py:159
- `TRAILER_HABLANTES` — (sin comentario)  
  analisis/voz_local.py:128
- `TRAILER_HILOS_IA` — (3-dic) liviano: la mitad de los nucleos  
  analisis/motor_clip.py:154, analisis/motor_clip.py:155, analisis/motor_clip.py:222, analisis/motor_clip.py:222 (+3)
- `TRAILER_IA_DESCARGA` — (sin comentario)  
  interfaz/trailer_xv.py:6012, nucleo/ia_propia.py:213
- `TRAILER_IA_GEMMA` — (sin comentario)  
  nucleo/ia_propia.py:173
- `TRAILER_IA_GRANDE` — (sin comentario)  
  armado/edicion_ref.py:823, armado/edicion_ref.py:828, armado/edicion_ref.py:833, nucleo/rendimiento.py:83
- `TRAILER_IA_LOCAL` — (sin comentario)  
  analisis/ia_local.py:45
- `TRAILER_IA_MANIFIESTO` — (sin comentario)  
  nucleo/ia_propia.py:162
- `TRAILER_IA_TOMAS` — (sin comentario)  
  analisis/ia_tomas.py:160, armado/plantilla_ref.py:1329
- `TRAILER_IA_TRABADA_S` — mirar, como con el cortacircuitos, y se mira la próxima vez. En frío (cargando 9 GB) vale el plazo de siempre.  
  analisis/vision_ia.py:134
- `TRAILER_INTRO` — (sin comentario)  
  armado/build_trailers.py:84
- `TRAILER_LIBERAR` — (sin comentario)  
  nucleo/liberar.py:51, nucleo/liberar.py:309
- `TRAILER_MEDIR_ANCHOS` — que pieza pide mas ancho del que hay  
  herramientas/medir_fluidez.py:669
- `TRAILER_MEDIR_ETIQUETA` — (sin comentario)  
  herramientas/medir_fluidez.py:652
- `TRAILER_MEDIR_FLUIDEZ` — (1.8.9) herramientas/medir_fluidez.py: huecos y cuadros  
  interfaz/trailer_xv.py:8393, interfaz/trailer_xv.py:8395
- `TRAILER_MEDIR_FLUIDEZ_RECORRIDO` — solo el Inicio quieto (17 s)  
  herramientas/medir_fluidez.py:723, herramientas/medir_fluidez.py:725, herramientas/medir_fluidez.py:727, herramientas/medir_fluidez.py:731 (+5)
- `TRAILER_MEDIR_PINTA` — (sin comentario)  
  herramientas/medir_fluidez.py:85
- `TRAILER_MEDIR_PULIDO` — (sin comentario)  
  herramientas/medir_fluidez.py:165
- `TRAILER_MEDIR_QT_LOG` — (sin comentario)  
  herramientas/medir_fluidez.py:68
- `TRAILER_MEDIR_SIN_CAPAS` — (4-dic) prueba: ¿las capas piden cuadros de mas?  
  herramientas/medir_fluidez.py:281
- `TRAILER_MEDIR_SIN_FORMAS` — (4-dic) prueba: ¿y las Shape (arcos)?  
  herramientas/medir_fluidez.py:283
- `TRAILER_MEDIR_TAM` — (sin comentario)  
  herramientas/medir_fluidez.py:651
- `TRAILER_MOVIMIENTO_REF` — TRAILER_MOVIMIENTO_REF=0 lo apaga  
  armado/armar_ref.py:517
- `TRAILER_MUSICA` — (sin comentario)  
  armado/musica_propia.py:41, armado/musica_propia.py:159
- `TRAILER_MUSICA_ESTILO` — (sin comentario)  
  armado/musica_propia.py:73
- `TRAILER_MUSICA_IA` — (sin comentario)  
  analisis/musica_ia.py:39
- `TRAILER_NEBULOSA` — mosaico (_foto_mosaico), asi que nunca se ve negro  
  interfaz/trailer_xv.py:1182, interfaz/trailer_xv.py:1195, interfaz/trailer_xv.py:1278, interfaz/trailer_xv.py:1290
- `TRAILER_NITIDEZ` — (sin comentario)  
  armado/ruido.py:701, armado/ruido.py:703, armado/ruido.py:704
- `TRAILER_NODO2` — (sin comentario)  
  armado/ruido.py:327, armado/ruido.py:328, armado/ruido.py:342
- `TRAILER_NODO3` — (sin comentario)  
  armado/ruido.py:876
- `TRAILER_NO_RESPONDE_S` — un paso lento de verdad no gasta los 4 intentos. Cada «no contesta» que se arregla solo deja su medida en el registro  
  nucleo/vigia_davinci.py:52
- `TRAILER_OCUPADO_MAX_S` — (2-dic, «forzar el reinicio»: 6 -> 3 min)  
  nucleo/vigia_davinci.py:46
- `TRAILER_OIDO_TARJETA` — (sin comentario)  
  analisis/oido.py:436
- `TRAILER_OLLAMA_FA` — (sin comentario)  
  analisis/vision_ia.py:246
- `TRAILER_OLLAMA_KV` — (sin comentario)  
  analisis/vision_ia.py:247
- `TRAILER_OLLAMA_PROPIO` — (sin comentario)  
  analisis/vision_ia.py:228
- `TRAILER_OLLAMA_PUERTO` — usuario no se toca ni se reinicia) y lo apaga al salir. Si no enciende o el modelo no cabe en la GPU, el de siempre.  
  analisis/vision_ia.py:227
- `TRAILER_OVERLAYS` — (sin comentario)  
  armado/overlays.py:36
- `TRAILER_PACKS` — (sin comentario)  
  armado/packs.py:68
- `TRAILER_PACKS_DIR` — por si queda de antes  
  armado/packs.py:679
- `TRAILER_PANEO_FRANJA` — la persona» (vertical.SEGUIR, el mismo vertical.aplicar_camino): TRAILER_PANEO_FRANJA=1 lo prende.  
  armado/armar_ref.py:513
- `TRAILER_PERFIL` — (sin comentario)  
  nucleo/rendimiento.py:102
- `TRAILER_PERFIL_DV` — (23-nov) medir cada llamada a DaVinci: herramientas/perfil_davinci.py  
  nucleo/motor.py:1421
- `TRAILER_PERMISOS_PRUEBA` — para probar el popup en una PC que ya los tiene todos  
  nucleo/permisos.py:291, nucleo/permisos.py:304
- `TRAILER_PLAN_VISTA` — (5-dic) «Qué entra al video»: nunca arranca la IA grande  
  armado/encuadre.py:190, nucleo/trabajo_aparte.py:256
- `TRAILER_PREANALISIS` — (sin comentario)  
  interfaz/trailer_xv.py:850, nucleo/motor.py:3298
- `TRAILER_PRIORIDAD` — (sin comentario)  
  nucleo/liberar.py:372, nucleo/liberar.py:464, nucleo/rutas.py:868
- `TRAILER_PROBAR_ANTIVIRUS` — (sin comentario)  
  interfaz/trailer_xv.py:6118, interfaz/trailer_xv.py:6127
- `TRAILER_PROBAR_DAVINCI_EN` — prueba: DaVinci instalado SOLO en esa carpeta (p. ej. un enlace a la de verdad), como el cliente de Z:  
  nucleo/rutas.py:814, nucleo/rutas.py:816
- `TRAILER_PROBAR_POPUP_ACT` — (sin comentario)  
  interfaz/trailer_xv.py:5021
- `TRAILER_PROXIES_EN_RENDER` — A LA VEZ que se termina cada video  
  entrega/editable.py:510
- `TRAILER_PROYECTO_UNICO` — (sin comentario)  
  nucleo/motor.py:46
- `TRAILER_PRUEBA_ARRASTRE` — en la prueba: sin internet ni tareas del sistema  
  interfaz/trailer_xv.py:5592, interfaz/trailer_xv.py:8396, interfaz/trailer_xv.py:8398, nucleo/permisos.py:304 (+2)
- `TRAILER_PRUEBA_ESPERA` — (sin comentario)  
  nucleo/prueba_arrastre.py:176, herramientas/probar_arrastre.py:40
- `TRAILER_PRUEBA_SALIDA` — (sin comentario)  
  interfaz/trailer_xv.py:8399, herramientas/probar_arrastre.py:74
- `TRAILER_PRUEBA_TOPE` — (sin comentario)  
  nucleo/prueba_arrastre.py:244
- `TRAILER_QML` — carga, _barra_a_qml la vuelve a mostrar  
  interfaz/barra_qml.py:26, interfaz/trailer_xv.py:1953, interfaz/trailer_xv.py:1954
- `TRAILER_QUIETO` — (sin comentario)  
  interfaz/barra_qml.py:62
- `TRAILER_QUIETO_S` — (sin comentario)  
  nucleo/vigilante.py:15
- `TRAILER_RELOJ_FINO` — (sin comentario)  
  interfaz/trailer_xv.py:8274
- `TRAILER_RENDER_TRABADO_S` — (2-dic) vigilante: ver correr()  
  entrega/renderizar.py:15
- `TRAILER_REPOSO_S` — escucha: nada de filtros de eventos. TRAILER_REPOSO_S cambia la espera (pruebas).  
  interfaz/piezas.py:60
- `TRAILER_RESCATE` — (sin comentario)  
  nucleo/motor.py:3544
- `TRAILER_RESERVA` — (sin comentario)  
  interfaz/trailer_xv.py:8311
- `TRAILER_REVISION_PREVIA` — (sin comentario)  
  entrega/revision_previa.py:286
- `TRAILER_RHI` — antes.  
  interfaz/trailer_xv.py:1831
- `TRAILER_RUIDO_TODAS` — de las tomas); N1-N3 llevan el DCTL liviano del programa (siguen con reducción de ruido).  
  armado/ruido.py:120
- `TRAILER_SALIDA` — (sin comentario)  
  nucleo/rutas.py:224, nucleo/rutas.py:225
- `TRAILER_SEGUIR` — fijos)  
  armado/vertical.py:68
- `TRAILER_SIGLIP` — (sin comentario)  
  analisis/ia_tomas.py:176, analisis/ia_tomas.py:231
- `TRAILER_SIN_CINECAPTIONS` — (sin comentario)  
  nucleo/ia_propia.py:62
- `TRAILER_SIN_MUSICA` — el instalador publico (actualizacion) no la trae  
  nucleo/tareas.py:162
- `TRAILER_SIN_RECUPERAR` — (1.8.2) las pruebas «desde cero» no lo recuperan  
  analisis/analizar_material.py:3421
- `TRAILER_SPEED_RAMP` — (sin comentario)  
  armado/build_trailers.py:99, armado/build_trailers.py:100
- `TRAILER_SPEED_WARP` — (1.9.3, medido: Faster tarda la mitad y no se ve diferencia; build_trailers.SPEED_WARP_MEJOR)  
  armado/armar_ref.py:1876, armado/build_trailers.py:143
- `TRAILER_TEXTO_DETRAS` — quitado (UltraNR en el nodo 1 de las tomas) y se notaba. Solo TRAILER_TEXTO_DETRAS=1 lo enciende para probar.  
  armado/persona_delante.py:36
- `TRAILER_TEXTO_DETRAS_MAX` — visto con el 57 %: «Adriana Raquel» no se leia; (18-nov, boda) «Cindy & Dereck» con ~40 % tampoco: 30 %  
  armado/persona_delante.py:170
- `TRAILER_TIEMPOS` — (sin comentario)  
  interfaz/trailer_xv.py:129
- `TRAILER_TRABAJO_APARTE` — (sin comentario)  
  nucleo/trabajo_aparte.py:46
- `TRAILER_TRABAJO_CLAVE` — (sin comentario)  
  nucleo/trabajo_aparte.py:211
- `TRAILER_ULTRA` — apagado de fábrica: la persona no lo quiere  
  armado/ruido.py:63
- `TRAILER_URL_ACTUALIZACIONES` — (sin comentario)  
  nucleo/actualizaciones.py:62
- `TRAILER_URL_IA` — (sin comentario)  
  nucleo/ia_propia.py:168
- `TRAILER_VISION_MODELO` — (sin comentario)  
  analisis/vision_ia.py:487, analisis/vision_ia.py:503
- `TRAILER_VISTA` — no se revisaba nada. TRAILER_VISTA = cascada (de fabrica) | grande (solo Gemma, como antes) | ligera (solo la chica).  
  analisis/vision_ia.py:1017
- `TRAILER_VISTA_LIGERA` — (sin comentario)  
  analisis/vista_ligera.py:55
- `TRAILER_VISTA_TEMPRANA` — (sin comentario)  
  analisis/analizar_material.py:2539
- `TRAILER_VOCES_ANTES` — (sin comentario)  
  analisis/escenas_ia.py:433
- `TRAILER_VOZ_LOCAL` — (sin comentario)  
  analisis/voz_local.py:37
- `TRAILER_VRAM_GB` — (sin comentario)  
  nucleo/rendimiento.py:27, nucleo/rendimiento.py:29
- `TRAILER_VRAM_LIBRE_GB` — (sin comentario)  
  nucleo/rendimiento.py:49, nucleo/rendimiento.py:51
- `TRAILER_VSYNC` — (sin comentario)  
  interfaz/trailer_xv.py:8265

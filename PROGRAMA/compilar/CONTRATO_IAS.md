# Contrato de las IA: instalador (Windows y Mac) ↔ programa

Lo que pone las IA es SIEMPRE el programa recién copiado, con una tarea (`nucleo/tareas.py` → `nucleo/paquete_ia.py`). La
ventana del instalador solo la lanza, lee su `estado.txt` y enseña el avance. Igual en Windows y en Mac.

## 1. Los archivos que se reparten
```
Instalar Trailer automatico X.Y.Z.exe   (o el .dmg)
Instalar Trailer automatico X.Y.Z.dat   (solo Windows)
IA\                                      las piezas: las MISMAS para Windows y Mac
   resumen.txt                           lo que la ventana lee ANTES de copiar nada (abajo)
   indice.json                           índice firmado (Ed25519, las claves de las actualizaciones)
   AVISOS_IA.txt                         de quién es cada IA, su licencia y de dónde sale (va también dentro del programa)
   <ia>.<n>de<m>.<6 letras>.ia           piezas de menos de 1,9 GB; la ventana NUNCA las abre ni mira sus nombres
```
Las hace `compilar/ia/empaquetar.py` en `D:/TRAILER PAQUETE IA/IA` (los instaladores, en `INSTALADORES/Windows` y `/Mac`).

`resumen.txt`, UTF-8 sin BOM, una `clave=valor` por línea (las que no conozcas, sáltalas):
```
formato=1
ias=23                cuántas IA trae
windows=36319229472   bytes que ocupan puestas en el Windows más completo, con sus motores
mac=36319229472       lo mismo en Mac
windows_w0=…  windows_w4=…  windows_w6=…  windows_w10=…  windows_w12=…     lo que ocupan las de CADA equipo (en Mac: mac_m8, mac_m16, mac_m24)
ias_w0=…  ias_w4=…  ias_w6=…  ias_w10=…  ias_w12=…                     y cuántas son (ias_m8, ias_m16, ias_m24)
piezas_windows=24     cuántas piezas usa cada uno
piezas_mac=22
```

**Cada equipo pone solo las que puede mover** (25-dic). El nivel lo decide `paquete_ia.nivel()`; la ventana calcula el mismo para saber el sitio ANTES de copiar
(`Instalador.NivelDe`), y tienen que dar siempre lo mismo: con `windows=` a secas, a un equipo modesto se le decía «no cabe» sin ser verdad. Lo compara
`probar_instalador.py --solo Y` con veinte equipos inventados: quien toque un tope, que lo toque en los dos.

| Windows | memoria de la NVIDIA (la mayor) | memoria del equipo |
|---|---|---|
| `w0` | menos de 2,5 GB, sin NVIDIA, o con una anterior a las GTX 16 y RTX 20, tenga la memoria que tenga | cualquiera |
| `w4` | de 2,5 a 5,7 GB: las mismas IA que `w0`, con el motor de CUDA | cualquiera |
| `w6` | de 5,7 a 10 GB | cualquiera; y también con más tarjeta si tiene menos de 24 GB |
| `w10` | de 10 a 12 GB | 24 GB o más (o no se sabe) |
| `w12` | 12 GB o más | 24 GB o más (o no se sabe) |

**La generación** (25-dic, `rendimiento.cuda_sirve`): PyTorch y llama.cpp van con CUDA 13, que no conoce nada por debajo de sm_75. La dice NVML
(`System32\nvml.dll`, viene con el controlador): `nvmlInit_v2`, `nvmlDeviceGetCount_v2`, y por cada una `nvmlDeviceGetHandleByIndex_v2` y
`nvmlDeviceGetCudaComputeCapability(h, out mayor, out menor)`; al salir, `nvmlShutdown`. Vale la más alta de las que haya. Si no está, falla algo o no ve ninguna, está
«muda» y manda solo la memoria. `TRAILER_CUDA_GEN` la finge en los dos (`6.1`; `muda`). En la ventana:
```
NivelDe(video, ram, generacion):          // generacion 0 = muda
    si generacion > 0 y generacion < 7.5: "w0"
    si video < 2.5: "w0"        si video < 5.7: "w4"
    si video < 10, o 0 < ram < 24: "w6"        si video < 12: "w10"        si no: "w12"
```
Lo que tiene que dar (tarjeta / memoria, en GB). Las cuatro últimas son los bordes:

| | 0/8 | 0/32 | 2/16 | 4/16 | 6/32 | 8/16 | 8/32 | 10/32 | 11/16 | 11/32 | 12/32 | 16/64 | 24/64 | 2,4/16 | 2,5/16 | 5,6/16 | 5,7/16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7.5, 8.6, 12.0 o muda | w0 | w0 | w0 | w4 | w6 | w6 | w6 | w10 | w6 | w10 | w12 | w12 | w12 | w0 | w4 | w4 | w6 |
| 5.2, 6.1 o 7.0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 | w0 |

Los GB son de 2³⁰ bytes, redondeados a un decimal. Un `resumen.txt` sin los niveles es de antes: vale `windows=` / `mac=`. `TRAILER_IA_NIVEL` lo fuerza en los dos.

## 2. Dónde se buscan las piezas (lo hace el programa, en este orden)
1. La carpeta que le pasa la ventana y su `IA` · 2. junto al instalador y su `IA`, y `IA` una carpeta más arriba ·
3. Descargas y su `IA` · 4. cada disco (USB, externos, `/Volumes/*`): la raíz y `IA`, y `INSTALADORES/IA` ·
5. lo que falte, de internet AHÍ MISMO, siguiendo si se corta.
Cada pieza puede estar en un sitio distinto. Una dañada (sha256) se salta y se busca en el siguiente sitio.

**La ventana pasa la carpeta donde está el .exe / el .dmg** (en Mac, la del .dmg, no la del disco montado: `hdiutil info
-plist`, `image-path`; si no la sabes, no pases nada: el programa también la busca).

## 3. Las dos tareas
```
TrailerAutomatico --tarea cuanto_ias <estado.txt> [carpeta]     al momento, no escribe nada en el disco
TrailerAutomatico --tarea poner_ias  <estado.txt> [carpeta]     las pone; repetirla sigue donde iba
```
- `estado.txt`: ruta temporal de la ventana. Cancelar = crear el archivo `<estado.txt>.parar` (como en «mudar»): para en 1-2 s
  y lo puesto se queda; esperar a que salga solo (hasta 20 s) antes de matar el proceso. Matarlo tampoco rompe nada.
- Cuándo: en Windows, lo ÚLTIMO de todo: después de «mudar» (así ve las IA que la persona ya tenía), de los accesos, del registro de
  Windows y de «instalar». Pueden ser horas: si se corta ahí (la luz, se cierra), el programa ya tiene que estar instalado y registrado.
  (25-dic: iban antes de registrar; con un corte, la persona seguía días con el programa de antes y al reinstalar se perdía ese trabajo.)
  En Mac vale también antes de «instalar»: la app ya está en Aplicaciones, y si falta «instalar» lo hace ella al abrirse (`primer_arranque`).
  También al actualizar: si ya están, contesta `OK` en menos de 2 s; si una cambió, solo trae esa.
- Tope de espera: ninguno por tiempo total (de un USB lento o de internet pueden ser horas). Hay vida mientras `estado.txt`
  crezca: escribe al menos una línea cada 2 s. Sin líneas nuevas en 3 min y con el proceso vivo = colgado.

### Lo que contesta `cuanto_ias` (una línea)
`OK|<bytes que faltan por poner>|<bytes libres en ese disco>|<bytes que saldrán de las piezas>|<bytes que habrá que bajar>|<IA que faltan>|<IA en total>|<bytes que faltan de sitio, 0 si cabe>`

### Las líneas de `poner_ias` (una por renglón, campos separados por `|`; las que no conozcas, sáltalas)
| línea | cada | qué es |
|---|---|---|
| `PROGRESO\|<0-99>\|<texto>` | ≤ 1 s | la de siempre; el texto ya viene listo para enseñar |
| `IA\|<va>\|<de>\|<id>\|<nombre>\|<para qué>` | al empezar cada una | «IA 12 de 31 · Gemma 4 · ve y describe cada toma» |
| `BYTES\|<puestos>\|<total>\|<por segundo>\|<segundos que faltan, -1 si no se sabe>` | 1 s | para la barra y «faltan 3 min» |
| `FUENTE\|disco\|<carpeta>` o `FUENTE\|internet\|` | al cambiar | de dónde salen ahora |
| `AVISO\|<texto>` | si pasa | algo menor (una pieza dañada que se trae de otro sitio): sigue |
| `FALLO\|<código>\|<número>\|<dato>` | justo antes de `ERROR` | para que la ventana sepa qué ofrecer (abajo) |
| `OK\|<texto>` / `ERROR\|<texto>` | la última | el texto, para la persona |

### Códigos de `FALLO` y de salida del proceso
| salida | `FALLO` | número · dato | qué ofrecer |
|---|---|---|---|
| 0 | — | | todo puesto |
| 3 | `sin_sitio` | bytes que faltan · disco | «Faltan 12 GB en C:» → liberar y «Reintentar», o elegir otro disco. No se ha copiado nada |
| 4 | `faltan_piezas` | bytes que faltan · cuántas piezas | falta una pieza, o está dañada, y no hay internet: las demás IA quedan PUESTAS. «Buscar la carpeta IA» (se repite con esa carpeta) o «Más tarde» |
| 5 | `cancelado` | bytes ya puestos · total | lo puso la ventana; repetir la tarea sigue desde ahí |
| 1 | `disco` / `otro` | 0 · detalle | «Reintentar» |
| 2 | — | | tarea desconocida (programa viejo): saltarse el paso |

**Un ERROR aquí nunca deshace la instalación**: el programa ya funciona; el paso queda en «aviso» y se ofrece reintentar.

## 4. Qué enseña la ventana (poco texto)
- **Antes de empezar**: si hay `IA/resumen.txt`, sitio necesario = programa + el `windows_<nivel>` (o `mac_<nivel>`) de ese equipo + 3 GB; si no cabe se dice ahí,
  con lo que falta, sin copiar nada. Si ya hay IA puestas (`<Datos>/ia/paquete.json`), este cálculo sobra: lo afina `cuanto_ias`.
  **Sin la carpeta `IA` al lado (1.9.148, Windows): el instalador ni las nombra, ni las ofrece, ni las baja** (son 43 GB): ese paso no existe (`Instalador.ConIAs`).
- **Mientras**: una barra por `BYTES`, el nombre de la IA que va y su «para qué», «12 de 31» y lo que falta. Si `FUENTE` es
  internet, la velocidad. Nada más.
- **Botón**: «Dejarlo para después» (= `.parar`). Volver a abrir el instalador sigue donde iba.
- **Al final**: «23 IA listas» (las de ese equipo). Desde ahí el programa no vuelve a bajar ninguna. Si falta alguna: «Instalado. Faltan 3,4 GB de IA: ¿dónde está su
  carpeta?», con «Buscar carpeta» y «Más tarde».

## 5. Dónde quedan
`<Datos>/ia/…` (con casa elegida, `<casa>/Datos/ia`; Windows sin casa, `%LOCALAPPDATA%/TrailerAutomatico/ia`; Mac,
`~/Library/Application Support/TrailerAutomatico/ia`). Se escriben directo ahí: no hace falta el doble de disco. La ventana no
toca esa carpeta; al desinstalar se va con los datos, si la persona elige borrarlos.

Si más tarde falta alguna (se dejó para después, cambió de tarjeta, una versión nueva trae otra), el programa la pone solo al abrirse, de las
mismas piezas (`ia_propia.plan` y `bajar`): de un disco con la carpeta IA o, si `paquete_ia.PUBLICADAS`, de internet.

## 6. Probar la ventana sin las piezas de verdad
`TRAILER_IA_SIMULA=<segundos>` en el entorno: `poner_ias` escribe todas sus líneas durante esos segundos sin copiar nada (con
`TRAILER_IA_SIMULA_FALLO=sin_sitio|faltan_piezas|cancelado|disco|otro` termina en ese fallo). Funciona desde el código:
`python PROGRAMA/interfaz/trailer_xv.py --tarea poner_ias estado.txt`.

## 7. Probar la ventana CON las piezas de verdad (25-dic)
(Las IA sin ventana: `herramientas/probar_paquete_ia.py` las pone con cortes, daños y sin sitio; `herramientas/probar_ias_puestas.py` le pregunta
algo a cada una en un equipo limpio de mentira.)

`python PROGRAMA/herramientas/probar_instalador.py --ias "D:/TRAILER PAQUETE IA/IA" --en D:/carpeta [--nivel w0] [--fotos <carpeta>]`: el recorrido entero en una carpeta
de prueba (lo que pide, los nombres, «Más tarde» y seguir, actualizar, una pieza dañada, sin la carpeta y sin sitio), con una foto de cada pantalla. No toca nada de la
persona (`TRAILER_IA_SOLO_AQUI=1`, sin internet). Escribe lo que pesen: 5,6 GB con `w0`, 36 con `w12`.

(27-dic) Sin la carpeta `IA` al lado las baja `ia_origen.py`, y añade dos códigos a `FALLO`: `sin_internet|bytes|cuántas` (no hay, o se fue a mitad) y `siguen|bytes|cuántas` (alguna no se pudo bajar). En los dos el programa sigue solo al abrirse.

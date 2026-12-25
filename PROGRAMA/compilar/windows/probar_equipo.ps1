# probar_equipo.ps1 - Prueba en un Windows de GitHub (2022, 2025, 11 ARM...) el instalador PUBLICADO en trailer-automatico-releases:
# instalar en silencio, autoprueba, abrir el programa, tarea de actualizaciones, el servicio dice "al dia", instalar en una carpeta
# con espacios y acentos, el instalador con ventana (pregunta dónde, abre el programa y se cierra solo), desinstalar sin dejar nada y,
# (25-dic) por último, un cliente nuevo: doble clic, la carpeta que sugiere y todo dentro. La otra mitad, actualizar desde una versión
# vieja de verdad, es probar_actualizar.ps1.
# Deja resultado.txt, registros y capturas en prueba\ (se suben como Artifact). Sale con 1 si algo falla.
. "$PSScriptRoot\ventana_instalador.ps1"                       # Ok, Falla, Foto, pulsar en la ventana del instalador…
$os = Get-CimInstance Win32_OperatingSystem
"equipo: $($os.Caption) $($os.Version) · $env:PROCESSOR_ARCHITECTURE · usuario $env:USERNAME · idioma $((Get-Culture).Name)" |
    Tee-Object -FilePath "$SAL\resultado.txt" -Append
$man = Invoke-RestMethod "$REL/latest/download/version.json"
$ver = $man.estable.version
$exe = Join-Path $env:TEMP "Actualizar_Trailer_automatico_$ver.exe"
Invoke-WebRequest $man.estable.archivos.windows.url -OutFile $exe
if ((Get-FileHash $exe -Algorithm SHA256).Hash.ToLower() -eq $man.estable.archivos.windows.sha256) { Ok "instalador $ver bajado (huella correcta)" }
else { Falla "la huella del instalador no coincide" }

# 1. instalar en silencio
$t0 = Get-Date
$p = Start-Process $exe -ArgumentList "/silencioso" -PassThru -Wait
if ($p.ExitCode -eq 0 -and (Test-Path "$DIR\TrailerAutomatico.exe")) { Ok ("instalado en silencio ({0:N0} s)" -f ((Get-Date) - $t0).TotalSeconds) }
else { Falla "instalacion silenciosa (codigo $($p.ExitCode))" }
if ((Get-Content "$DIR\_internal\version.txt" -Raw -ErrorAction SilentlyContinue).Trim() -eq $ver) { Ok "version instalada $ver" } else { Falla "version instalada distinta" }
if (Test-Path "$env:USERPROFILE\Desktop\Tráiler automático.lnk") { Ok "acceso directo en el Escritorio" } else { Falla "no hay acceso directo en el Escritorio" }

# 2. autoprueba (el instalador publico no trae la musica)
$env:TRAILER_SIN_MUSICA = "1"
$f = "$SAL\autoprueba.txt"
Start-Process "$DIR\TrailerAutomatico.exe" -ArgumentList "--tarea", "verificar", "`"$f`"" -Wait -NoNewWindow
$fin = Get-Content $f -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch '^PROGRESO' } | Select-Object -Last 1
if ($fin -like "OK|*") { Ok "autoprueba: $fin" } else { Falla "autoprueba: $fin" }
Remove-Item Env:TRAILER_SIN_MUSICA

# 3. tarea programada de actualizaciones (la crea la instalacion)
$q = schtasks /Query /TN "Trailer automatico Actualizaciones" /XML 2>$null
if ($LASTEXITCODE -eq 0 -and ($q -join "") -match "actualizar_fondo") { Ok "tarea programada de actualizaciones" }
else {
    $inst = Select-String -Path "$DAT\registro\registro.log" -Pattern "Instalacion:" -ErrorAction SilentlyContinue | Select-Object -Last 1
    Falla ("no esta la tarea programada al instalar (" + ($inst.Line ?? "sin registro") + ")")
}

# 4. abrir el programa (ventana real) y cerrarlo como la persona. (25-dic) Antes se terminaba a la fuerza y el proceso que prepara las
# plantillas se quedaba solo, con su cuadro de error en la pantalla: tapaba lo que venía y contaba como «el programa se abrió»
Mirar-Programa "abrir" "$DIR\TrailerAutomatico.exe" $DAT
# (25-dic) y con cada estilo de la ventana, elegido como en Ajustes; si Isla no cargara, el registro lo dice y quedaría el de siempre
foreach ($estilo in "isla", "clasico") {
    $env:TRAILER_ESTILO = $estilo
    $antes = @(Get-Content "$DAT\registro\registro.log" -ErrorAction SilentlyContinue).Count
    Mirar-Programa "estilo_$estilo" "$DIR\TrailerAutomatico.exe" $DAT
    $mal = Get-Content "$DAT\registro\registro.log" -ErrorAction SilentlyContinue | Select-Object -Skip $antes | Where-Object { $_ -match "no cargó|Isla: «" } | Select-Object -First 1
    Ver (-not $mal) "estilo_$estilo`: carga entero" $mal
}
Remove-Item Env:TRAILER_ESTILO
# (7-dic) desde el 4-dic el archivo de caidas lleva una cabecera por proceso («=== fecha · version · quien · pid») y
# «--- fin normal» al salir: ya nunca esta vacio. Caida = una pila de faulthandler que no es de las excepciones que
# Windows o Qt atrapan y siguen (registro.NO_FATALES). El archivo va a los resultados.
$fn = "$DAT\registro\fallo_nativo.log"
if (Test-Path $fn) {
    Copy-Item $fn "$SAL\fallo_nativo.log" -ErrorAction SilentlyContinue
    $noFatales = '0x8001010d|0x80010108|0x80010012|0x8001010e|0x40010006|0x406d1388|0xe06d7363|0x40080201|0x80000003'
    $caida = Get-Content $fn -ErrorAction SilentlyContinue | Where-Object { $_ -match 'Fatal Python error|fatal exception|Segmentation fault' -and $_ -notmatch $noFatales } | Select-Object -First 1
    if ($caida) { Falla ("fallo nativo (faulthandler): " + $caida.Trim()) } else { Ok "sin caidas nativas (faulthandler)" }
}

# 5. actualizaciones con el programa cerrado: lee el manifiesto firmado publicado
Start-Process "$DIR\TrailerAutomatico.exe" -ArgumentList "--tarea", "actualizar_fondo" -Wait
$log = Get-Content "$DAT\actualizacion\fondo.log" -ErrorAction SilentlyContinue
Copy-Item "$DAT\actualizacion\fondo.log" "$SAL\fondo.log" -ErrorAction SilentlyContinue
if (($log | Select-Object -Last 1) -match "al_dia") { Ok "el servicio de actualizaciones lee la version publicada (al dia)" } else { Falla ("actualizaciones: " + ($log | Select-Object -Last 1)) }

# 6. el que ya lo tiene baja el instalador y le da doble clic: pregunta dónde, con lo suyo ya puesto; ACTUALIZAR, se abre y se cierra solo
Instalar-Con-Ventana $exe @() "doble_clic" $true
Guardar-Log-Instalador "doble_clic"
Mirar-Programa "doble_clic" "$DIR\TrailerAutomatico.exe" $DAT $false
Ver ((Donde-Quedo) -eq $DIR -and -not (Carpetas-Nuevas)) "doble_clic: se quedó donde estaba, sin carpetas nuevas" "«$(Donde-Quedo)» $(Carpetas-Nuevas)"

# 7. carpeta con espacios y acentos
$otra = "C:\Programas Ñandú\Tráiler Prueba"
$p = Start-Process $exe -ArgumentList "/silencioso", "/noabrir", "/sinescritorio", "`"/dir=$otra`"" -PassThru -Wait
$env:TRAILER_SIN_MUSICA = "1"
$f2 = "$SAL\autoprueba_acentos.txt"
Start-Process "$otra\TrailerAutomatico.exe" -ArgumentList "--tarea", "verificar", "`"$f2`"" -Wait -NoNewWindow -ErrorAction SilentlyContinue
Remove-Item Env:TRAILER_SIN_MUSICA
$fin2 = Get-Content $f2 -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch '^PROGRESO' } | Select-Object -Last 1
if ($p.ExitCode -eq 0 -and $fin2 -like "OK|*") { Ok "instalado y probado en '$otra'" } else { Falla "carpeta con acentos: codigo $($p.ExitCode) · $fin2" }

# 8. desinstalar en silencio: no queda el programa, ni el acceso, ni la tarea, ni la entrada de Aplicaciones
$des = Get-ChildItem $DIR -Filter "Desinstalar*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($des) {
    Start-Process $des.FullName -ArgumentList "/desinstalar", "/silencioso" -Wait
    Start-Sleep 5
    $quedan = @()
    if (Test-Path "$DIR\_internal") { $quedan += "programa" }
    if (Test-Path "$env:USERPROFILE\Desktop\Tráiler automático.lnk") { $quedan += "acceso directo" }
    schtasks /Query /TN "Trailer automatico Actualizaciones" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $quedan += "tarea programada" }
    if (Test-Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\TrailerAutomatico") { $quedan += "entrada de Aplicaciones" }
    if (-not $quedan) { Ok "desinstalado sin dejar nada" } else { Falla ("al desinstalar quedo: " + ($quedan -join ", ")) }
} else { Falla "no encuentro el desinstalador en $DIR" }

# 9. (25-dic) un cliente NUEVO: doble clic en una computadora limpia; acepta la carpeta que sugiere y TODO queda dentro de ella. La sugiere
# el instalador: en C: si le sobran 100 GB y, si no, en el disco con más sitio (en GitHub, D:)
Mirar-Pantallas $exe
Remove-Item $DAT -Recurse -Force -ErrorAction SilentlyContinue
Instalar-Con-Ventana $exe @() "nuevo" $true
$prog = Donde-Quedo
$casa = if ($prog) { Split-Path $prog } else { "C:\TrailerAutomatico" }
Ver ($casa -match '^[A-Z]:\\TrailerAutomatico$') "nuevo: quedó en la carpeta que sugirió ($casa)" "«$prog»"
Guardar-Log-Instalador "nuevo" $casa
Ver ((Test-Path "$casa\TrailerAutomatico.casa") -and (Version-De "$casa\Programa") -eq $ver) "nuevo: el programa, en $casa\Programa" "versión «$(Version-De "$casa\Programa")»"
Mirar-Programa "nuevo" "$casa\Programa\TrailerAutomatico.exe" "$casa\Datos" $false
Ver (-not (Test-Path $DAT) -and -not (Test-Path "$DIR\TrailerAutomatico.exe")) "nuevo: nada fuera de su carpeta" ((@($DAT, "$DIR\TrailerAutomatico.exe") | Where-Object { Test-Path $_ }) -join " · ")
$des = Get-ChildItem "$casa\Programa" -Filter "Desinstalar*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($des) {
    Start-Process $des.FullName -ArgumentList "/desinstalar", "/silencioso" -Wait
    Start-Sleep 5
    Ver (-not (Test-Path "$casa\Programa\_internal")) "nuevo: se desinstala"
    Ver (Test-Path "$casa\Datos") "nuevo: y su trabajo se queda en $casa"
} else { Falla "nuevo: no encuentro el desinstalador en $casa\Programa" }
""
Get-Content "$SAL\resultado.txt"
exit $global:MAL

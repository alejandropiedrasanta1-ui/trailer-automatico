# probar_actualizar.ps1 - (25-dic) Un cliente DE ANTES en un Windows de GitHub: tiene instalada una versión publicada (de fábrica, la 1.9.132),
# con sus datos y una canción suya, y recibe la última de las dos maneras de verdad:
#   1. solo, con el programa cerrado: la tarea programada de SU versión la baja, comprueba la firma y la instala en silencio;
#   2. con el botón «Actualizar» de su ventana: el instalador, abierto desde Datos\actualizacion, no puede preguntar nada.
# En las dos: queda en su sitio, con sus datos y su canción, abre sin errores y ya no hay nada más que actualizar.
param([string]$Desde = "1.9.132")
. "$PSScriptRoot\ventana_instalador.ps1"
$man = Invoke-RestMethod "$REL/latest/download/version.json"
$ver = $man.estable.version
"equipo: $((Get-CimInstance Win32_OperatingSystem).Caption) · de la $Desde a la $ver" | Tee-Object -FilePath "$SAL\resultado.txt" -Append
if ($Desde -eq $ver) { Nota "la publicada ya es la ${Desde}: no hay nada que actualizar"; exit 0 }
$vieja = "$env:TEMP\Actualizar_Trailer_automatico_$Desde.exe"
Invoke-WebRequest "$REL/download/v$Desde/Actualizar_Trailer_automatico_$Desde.exe" -OutFile $vieja
$ESTADO = "$DAT\analisis\estado_programa.json"
$CANCION = "cancion del cliente.mp3"

function Poner-Vieja($nombre) {
    $p = Start-Process $vieja -ArgumentList "/silencioso", "/noabrir" -PassThru -Wait
    Ver ($p.ExitCode -eq 0 -and (Version-De $DIR) -eq $Desde) "$nombre`: instalada la $Desde" "código $($p.ExitCode), versión «$(Version-De $DIR)»"
}

function Sus-Cosas($nombre) {
    $n = try { (Get-Content $ESTADO -Raw -Encoding utf8 | ConvertFrom-Json).nombre_xv } catch { "" }
    Ver ($n -eq "Ana y José (cliente)") "$nombre`: su evento sigue" "nombre «$n»"
    Ver (Test-Path "$DAT\trabajo\de la persona.txt") "$nombre`: sus archivos siguen"
    $c = Get-ChildItem $DIR, $DAT -Recurse -Filter $CANCION -ErrorAction SilentlyContinue | Select-Object -First 1
    Ver ([bool]$c) "$nombre`: su canción sigue$(if ($c) { ' (' + $c.DirectoryName + ')' })"
}

function Como-Quedo($nombre) {
    Ver ((Version-De $DIR) -eq $ver) "$nombre`: tiene la $ver, en su sitio de siempre" "versión «$(Version-De $DIR)»"
    Ver ((Donde-Quedo) -eq $DIR -and -not (Carpetas-Nuevas)) "$nombre`: no se mudó nada" "«$(Donde-Quedo)» $(Carpetas-Nuevas)"
    Sus-Cosas $nombre
    schtasks /Query /TN $TAREA 2>$null | Out-Null
    Ver ($LASTEXITCODE -eq 0) "$nombre`: sigue la tarea de actualizaciones"
}

# ---- el cliente: su versión, abierta una vez, con un evento y una canción
Poner-Vieja "cliente"
Mirar-Programa "cliente" "$DIR\TrailerAutomatico.exe" $DAT
New-Item -ItemType Directory -Force "$DAT\trabajo", "$DAT\analisis", "$DIR\_internal\recursos\audio" | Out-Null
$e = try { Get-Content $ESTADO -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable } catch { @{} }
if (-not $e) { $e = @{} }
$e["nombre_xv"] = "Ana y José (cliente)"
[IO.File]::WriteAllText($ESTADO, ($e | ConvertTo-Json -Depth 30), (New-Object System.Text.UTF8Encoding $false))
"no se toca" | Set-Content "$DAT\trabajo\de la persona.txt"
"no se borra" | Set-Content "$DIR\_internal\recursos\audio\$CANCION"
Sus-Cosas "antes"

# ---- 1. solo, con el programa cerrado
Remove-Item "$DAT\registro\registro.log" -ErrorAction SilentlyContinue      # (lo que se mire después es de la nueva)
$t0 = Get-Date
Start-Process "$DIR\TrailerAutomatico.exe" -ArgumentList "--tarea", "actualizar_fondo" -Wait
while ((Version-De $DIR) -ne $ver -and ((Get-Date) - $t0).TotalSeconds -lt 600) { Start-Sleep 3 }
$fin = (Get-Date).AddSeconds(120)                              # (el instalador aún acaba lo suyo: accesos, fuentes, tarea)
while ((Get-Process Actualizar_Trailer* -ErrorAction SilentlyContinue) -and (Get-Date) -lt $fin) { Start-Sleep 2 }
Copy-Item "$DAT\actualizacion\fondo.log" "$SAL\sola_fondo.log" -ErrorAction SilentlyContinue
"      en {0:N0} s · {1}" -f ((Get-Date) - $t0).TotalSeconds, (Get-Content "$DAT\actualizacion\fondo.log" -ErrorAction SilentlyContinue | Select-Object -Last 1) | Tee-Object -FilePath "$SAL\resultado.txt" -Append
Guardar-Log-Instalador "sola"
Como-Quedo "sola"
Autoprueba "sola" "$DIR\TrailerAutomatico.exe"
Mirar-Programa "sola" "$DIR\TrailerAutomatico.exe" $DAT
Start-Process "$DIR\TrailerAutomatico.exe" -ArgumentList "--tarea", "actualizar_fondo" -Wait
$ult = Get-Content "$DAT\actualizacion\fondo.log" -ErrorAction SilentlyContinue | Select-Object -Last 1
Ver ($ult -match "al_dia") "sola: después dice que está al día" $ult

# ---- 2. con el botón de su ventana, con el programa abierto
Poner-Vieja "boton"
"no se borra" | Set-Content "$DIR\_internal\recursos\audio\$CANCION"
Remove-Item "$DAT\registro\registro.log" -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$DAT\actualizacion" | Out-Null
$nueva = "$DAT\actualizacion\Actualizar_Trailer_automatico_$ver.exe"
if (-not (Test-Path $nueva)) { Invoke-WebRequest $man.estable.archivos.windows.url -OutFile $nueva }
Ver ((Get-FileHash $nueva -Algorithm SHA256).Hash.ToLower() -eq $man.estable.archivos.windows.sha256) "boton: la $ver bajada (huella correcta)"
Start-Process "$DIR\TrailerAutomatico.exe" | Out-Null
Start-Sleep 15
Instalar-Con-Ventana $nueva @() "boton" $false                 # (la $Desde lo abre así, sin opciones: actualizaciones.instalar)
Guardar-Log-Instalador "boton"
Mirar-Programa "boton" "$DIR\TrailerAutomatico.exe" $DAT $false
Como-Quedo "boton"
""
Get-Content "$SAL\resultado.txt"
exit $global:MAL

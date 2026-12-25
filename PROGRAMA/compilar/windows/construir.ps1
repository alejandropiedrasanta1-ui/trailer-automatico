# construir.ps1 - Compila el "Trailer automatico" y crea su instalador .exe para Windows.
#   1. icono   2. PyInstaller (carpeta, sin consola, con ffmpeg y recursos)   3. autoprueba del .exe
#   4. zip del programa   5. instalador C# (csc de Windows)   6. instalador (.exe de 1 MB) + programa (.dat)
# Resultado: <carpeta principal>\3 INSTALADORES\Windows\Instalar Trailer automatico <version>.exe y su .dat
#   El programa va en el .dat de al lado para que el .exe abra AL INSTANTE: con los 560 MB dentro, el antivirus de
#   Windows lo revisaba entero antes de dejarlo arrancar (8 s o mas sin ver nada). Los dos archivos van juntos.
#   La actualizacion publica (datos\publicar) sigue siendo un solo .exe con el zip pegado: se instala sola.
# Uso:  pwsh -File PROGRAMA\compilar\windows\construir.ps1
param([switch]$SoloInstalador)      # -SoloInstalador: reutiliza el programa ya compilado y solo rehace el instalador
$ErrorActionPreference = "Stop"
$win = $PSScriptRoot                        # PROGRAMA\compilar\windows
$compilar = Split-Path $win -Parent
$prog = Split-Path $compilar -Parent
$base = Split-Path $prog -Parent
$icono = Join-Path $compilar "icono"
$ver = (Get-Content "$prog\config\version.txt" -Raw).Trim()
$trabajo = Join-Path $env:TEMP "trailer_automatico_build"
$dist = Join-Path $trabajo "dist"
# (23-dic) el instalador queda SIEMPRE en la carpeta principal: compilando desde un worktree quedaba dentro de él y se
# iba con él al quitarlo
$comun = git -C $base rev-parse --path-format=absolute --git-common-dir 2>$null
$principal = if ($comun -and (Split-Path $comun -Leaf) -eq ".git") { Split-Path $comun -Parent } else { $base }
$salida = Join-Path $principal "3 INSTALADORES\Windows"
$t0 = Get-Date
function Paso($m) { Write-Host ("[{0:mm\:ss}] {1}" -f ((Get-Date) - $t0), $m) }

Paso "Version $ver"
# (23-dic) una zona de pruebas puesta en esta consola no entra en el compilado: las pruebas en seco escribirían en ella y la
# autoprueba miraría otros datos. Para probar las plantillas con ESA zona sin tocarla: TRAILER_SECO_DE=<carpeta de datos>
foreach ($v in "TRAILER_DATOS", "TRAILER_BASE", "TRAILER_SALIDA", "TRAILER_SIN_DAVINCI", "TRAILER_PRUEBA_ARRASTRE") {
    if (Test-Path "Env:$v") { Paso "  sin $v (era de una prueba)"; Remove-Item "Env:$v" }
}
$puesta = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\TrailerAutomatico" -ErrorAction SilentlyContinue).DisplayVersion
if ($puesta -eq $ver) { Write-Warning "La $ver ya está instalada en esta PC: si el programa cambió, sube config\version.txt" }
New-Item -ItemType Directory -Force $trabajo, $salida | Out-Null

if (-not $SoloInstalador) {
# (8-dic, la persona: «animaciones que al compilarse se pierden, o análisis») nada del programa se queda fuera: desde
# un worktree, para si la carpeta principal tiene código/QML/recursos sin commit (herramientas/revisar_compilado.py)
# (23-dic) va lo PRIMERO (el motor de las IAs se copiaba a DATOS antes de saber si era el viejo) y antes trae al worktree
# lo que git no guarda: la música, los SFX, las fuentes y las plantillas con licencia (en la principal no hace nada)
Paso "Que no se pierda nada (lo sin commit y lo que git no guarda)"
python "$prog\herramientas\revisar_compilado.py" traer
if ($LASTEXITCODE -ne 0) { throw "No se pudo traer la música, los SFX, las fuentes y las plantillas con licencia" }
python "$prog\herramientas\revisar_compilado.py" antes
if ($LASTEXITCODE -ne 0) { throw "Se perdería trabajo (lista arriba). TRAILER_COMPILAR_IGUAL=1 compila igual." }

Paso "Icono"
python "$icono\icono.py" "$icono\icono.ico"
python "$prog\herramientas\hacer_portada.py"      # recursos\portada.bmp: lo que se ve al instante al abrir el programa

# (2-dic) las IAs solo de ESTA PC (ia_local.py): su motor no va en el instalador, pero el programa instalado aqui lo
# busca en DATOS\ia_local; se deja la copia al dia solo si esta PC tiene ese Python (en otra PC no pasa nada)
$iaLocal = Join-Path $env:LOCALAPPDATA "TrailerAutomatico\ia_local"
if (Test-Path (Join-Path $iaLocal "venv")) {
    Copy-Item (Join-Path $prog "analisis\motor_local.py") (Join-Path $iaLocal "motor_local.py") -Force
    Paso "Motor de las IAs de esta PC al dia en $iaLocal"
}

# (8-dic, mejora 97, la persona: «aplica el 97») TODAS las plantillas en seco con el evento analizado de esta PC: los
# videos del programa (1, 3, 15 y 30 min y el vertical), cada plantilla preparada y las automáticas. Sin DaVinci ni
# tarjeta, ~3,5 min. Un ERROR para el compilado (los avisos no); sin evento analizado no prueba nada y sigue.
# TRAILER_SIN_PRUEBAS=1 lo salta; TRAILER_COMPILAR_IGUAL=1 compila aunque falle. Desde el código no hay evento: va con una
# COPIA del último del programa instalado o de la zona de TRAILER_SECO_DE (hasta el 21-dic no probaba nada y seguía).
if ($env:TRAILER_SIN_PRUEBAS -ne "1") {
    Paso "Pruebas en seco de todas las plantillas (~3,5 min)"
    python "$prog\herramientas\probar_en_seco.py"
    if ($LASTEXITCODE -ne 0) { throw "Una plantilla falla en seco (lista arriba). TRAILER_COMPILAR_IGUAL=1 compila igual; TRAILER_SIN_PRUEBAS=1 lo salta." }
}

Paso "PyInstaller (unos minutos)"
$env:TRAILER_PROGRAMA = $prog
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
$env:TRAILER_FFMPEG = if ($ff) { Split-Path $ff.Source } else { "" }
if (Test-Path "$dist\TrailerAutomatico") { Remove-Item "$dist\TrailerAutomatico" -Recurse -Force }
python -m PyInstaller --noconfirm --log-level WARN --distpath $dist --workpath "$trabajo\work" "$win\trailer.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller fallo" }
$app = Join-Path $dist "TrailerAutomatico"
Paso "El compilado lleva todo el programa"
python "$prog\herramientas\revisar_compilado.py" despues $app
if ($LASTEXITCODE -ne 0) { throw "Al programa compilado le faltan archivos (lista arriba)" }

Paso "Autoprueba del .exe"
$prueba = Join-Path $trabajo "autoprueba.txt"
$p = Start-Process -FilePath "$app\TrailerAutomatico.exe" -ArgumentList "--tarea", "verificar", "`"$prueba`"" -PassThru -Wait
$fin = (Get-Content $prueba -ErrorAction SilentlyContinue | Select-Object -Last 1)
Paso "  $fin"
if (-not $fin -or -not $fin.StartsWith("OK|")) { throw "La autoprueba fallo: $fin" }

# (25-dic) TRAILER_SOLO_PROGRAMA=1: un ensayo, hasta la autoprueba del .exe; no toca los instaladores que ya hay
if ($env:TRAILER_SOLO_PROGRAMA -eq "1") { Paso "Ensayo: el programa queda en $dist"; return }
Paso "Comprimiendo el programa"
$zip = Join-Path $trabajo "programa.zip"
$zpy = Join-Path $trabajo "zipear.py"
@"
import os, sys, zipfile
app, zipr = sys.argv[1], sys.argv[2]
publico = len(sys.argv) > 3 and sys.argv[3] == 'publico'      # sin musica, SFX ni fuente con licencia (actualizaciones publicas)
guardar = ('.mp3', '.png', '.jpg', '.drp', '.zip', '.pyd', '.dll')
with zipfile.ZipFile(zipr, 'w') as z:
    for raiz, _, fs in os.walk(app):
        for f in fs:
            p = os.path.join(raiz, f)
            rel = os.path.relpath(p, app).replace(os.sep, '/')
            if publico and ('/recursos/audio/' in '/' + rel or f in ('FogtwoNo5.ttf', 'LEMONMILK-Light.otf', 'LEMONMILK-Bold.otf')
                            or ('/recursos/musica/' in '/' + rel and ' - ' in f)   # (1.8.7) canciones con derechos
                            or '/recursos/plantillas_ref/' in '/' + rel       # (26-nov) plantillas de fabrica: su musica tiene dueño
                            or '/recursos/musica/TU MUSICA/' in '/' + rel):   # (1.8.9) Tu música
                continue
            z.write(p, rel, zipfile.ZIP_STORED if f.lower().endswith(guardar) else zipfile.ZIP_DEFLATED)
print('%.0f MB' % (os.path.getsize(zipr) / 1e6))
"@ | Set-Content $zpy -Encoding utf8
python $zpy $app $zip
if ($LASTEXITCODE -ne 0) { throw "No se pudo comprimir" }
python $zpy $app (Join-Path $trabajo "programa_publico.zip") publico
if ($LASTEXITCODE -ne 0) { throw "No se pudo comprimir la version publica" }
}
$zip = Join-Path $trabajo "programa.zip"
$zip_pub = Join-Path $trabajo "programa_publico.zip"
if (-not (Test-Path $zip)) { throw "No hay programa compilado: corre sin -SoloInstalador" }

Paso "Instalador (C#)"
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$cs = Join-Path $trabajo "Instalador.cs"
(Get-Content "$win\Instalador.cs" -Raw -Encoding utf8).Replace("__VERSION__", $ver) | Set-Content $cs -Encoding utf8BOM
$base_exe = Join-Path $trabajo "instalador_base.exe"
$b = Join-Path $win "banner"
# (21-dic) sin banner.jpg ni astro_*.png: eran de la clase Banner (el astrolabio), sin usar desde la 1.9.29 (Pelicula):
# 633 KB de los 1,1 MB del instalador que nadie leía
& $csc /nologo /target:winexe /codepage:65001 /optimize+ "/out:$base_exe" "/win32icon:$icono\icono.ico" `
    "/win32manifest:$win\app.manifest" /reference:System.IO.Compression.dll /reference:System.Windows.Forms.dll `
    /reference:System.Drawing.dll /reference:System.Management.dll "/resource:$icono\icono.png,logo.png" `
    "/resource:$b\marca.png,marca.png" "/resource:$b\peli_fondo.jpg,peli_fondo.jpg" "/resource:$b\peli_1.jpg,peli_1.jpg" "/resource:$b\peli_2.jpg,peli_2.jpg" `
    "/resource:$b\peli_3.jpg,peli_3.jpg" "/resource:$b\peli_4.jpg,peli_4.jpg" "/resource:$b\peli_5.jpg,peli_5.jpg" `
    "/resource:$b\peli_6.jpg,peli_6.jpg" "/resource:$b\peli_7.jpg,peli_7.jpg" $cs
if ($LASTEXITCODE -ne 0) { throw "csc fallo" }

function Unir($destino, $zipr) {          # instalador + programa.zip + pie (posicion del zip y la marca TRAILER1)
    $tmp = "$destino.tmp"
    Copy-Item $base_exe $tmp -Force
    $ini = (Get-Item $tmp).Length
    $s = [System.IO.File]::Open($tmp, "Append")
    $z = [System.IO.File]::OpenRead($zipr)
    $z.CopyTo($s); $z.Close()
    $pie = [BitConverter]::GetBytes([long]$ini) + [Text.Encoding]::ASCII.GetBytes("TRAILER1")
    $s.Write($pie, 0, $pie.Length); $s.Close()
    Move-Item $tmp $destino -Force
}
Paso "Instalador (.exe que abre al instante) + programa (.dat)"
$final = Join-Path $salida ("Instalar Trailer automatico {0}.exe" -f $ver)
$final_dat = [IO.Path]::ChangeExtension($final, ".dat")
Copy-Item $base_exe $final -Force
Copy-Item $zip $final_dat -Force
Get-ChildItem $salida -Filter "Instalar Trailer automatico *" |
    Where-Object { $_.FullName -ne $final -and $_.FullName -ne $final_dat } | Remove-Item -Force
Paso ("Listo: {0} ({1:N1} MB) + {2} ({3:N0} MB)" -f $final, ((Get-Item $final).Length / 1MB),
      (Split-Path $final_dat -Leaf), ((Get-Item $final_dat).Length / 1MB))
# la de las actualizaciones publicas (sin musica, SFX ni fuente con licencia): la sube herramientas\publicar_version.ps1
$pub_dir = Join-Path $prog "datos\publicar"
New-Item -ItemType Directory -Force $pub_dir | Out-Null
$publico = Join-Path $pub_dir ("Actualizar_Trailer_automatico_{0}.exe" -f $ver)
if (Test-Path $zip_pub) {
    Unir $publico $zip_pub
    Get-ChildItem $pub_dir -Filter "Actualizar_Trailer_automatico_*.exe" | Where-Object { $_.FullName -ne $publico } | Remove-Item -Force
    Paso ("Actualizacion publica (sin musica): {0} ({1:N0} MB)" -f $publico, ((Get-Item $publico).Length / 1MB))
}

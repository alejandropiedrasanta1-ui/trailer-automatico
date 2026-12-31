# actualizar_librerias.ps1 - (25-dic-2026, la persona: «actualiza las librerías y código a lo más nuevo y moderno») Pone de una vez las
# librerías ya probadas aparte y guarda lo de antes para volver. Toca SOLO: el Python con que se prueba (python del PATH;
# el de compilar es otro y se hace solo, compilar\windows\python_limpio.ps1) y el
# de las IAs de esta PC (DATOS\ia_local\venv). El programa instalado no cambia hasta compilar; los motores que bajan los clientes
# (compilar\ia\motor*.txt), hasta publicarlos. El motor de la IA grande (llama.cpp) solo con -Solo llama: FALTA MEDIRLO (el 25-dic, con el
# equipo al 100 %, no llegó a encender en el turno de la tarjeta).
#
#   pwsh -File PROGRAMA\herramientas\actualizar_librerias.ps1                 dice qué cambiaría y si algo lo está usando (no toca nada)
#   pwsh -File PROGRAMA\herramientas\actualizar_librerias.ps1 -Hacer          lo pone todo, lo comprueba y, si algo falla, vuelve atrás solo
#   pwsh -File PROGRAMA\herramientas\actualizar_librerias.ps1 -Volver         deja todo como estaba antes del último -Hacer
#   -Solo python | ia_local | llama     solo esa parte (varias, con coma); sin -Solo, python e ia_local
#   -Datos <carpeta>                    los datos del programa instalado, si no los encuentra
#
# Los requisitos, con su versión exacta y por qué está sujeto lo que está sujeto: compilar\requisitos.txt y compilar\ia\ia_local.txt.
# Lo de antes queda en PROGRAMA\datos\librerias (antes_python.txt, antes_ia_local.txt).
param([switch]$Hacer, [switch]$Volver, [string[]]$Solo = @("python", "ia_local"), [string]$Datos, [string]$Guarda)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$env:PYTHONIOENCODING = "utf-8"; $env:PIP_DISABLE_PIP_VERSION_CHECK = "1"; $env:PIP_NO_INPUT = "1"
$Solo = @($Solo | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })
$malas = @($Solo | Where-Object { $_ -notin "python", "ia_local", "llama" })
if ($malas) { throw "-Solo no conoce: $($malas -join ', ') (python, ia_local o llama)" }
if ($Hacer -and $Volver) { throw "-Hacer o -Volver, no los dos" }

$prog = Split-Path $PSScriptRoot -Parent
if (-not $Guarda) { $Guarda = Join-Path $prog "datos\librerias" }      # (-Guarda: para probar el guion con otro Python en el PATH)
if (-not $Datos) {                              # como rutas.casa_instalada(): con «casa», los datos van dentro de ella
    $casa = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\TrailerAutomatico" -ErrorAction SilentlyContinue).InstallLocation
    $casa = if ($casa) { Split-Path $casa.TrimEnd("\/") } else { "" }
    $Datos = if ($casa -and (Test-Path (Join-Path $casa "TrailerAutomatico.casa"))) { Join-Path $casa "Datos" } else { Join-Path $env:LOCALAPPDATA "TrailerAutomatico" }
}
$PYTHONES = @{
    python   = @{ que = "El Python con que se prueba"; exe = (Get-Command python).Source; req = Join-Path $prog "compilar\requisitos.txt" }
    ia_local = @{ que = "El Python de las IAs de esta PC"; exe = Join-Path $Datos "ia_local\venv\Scripts\python.exe"; req = Join-Path $prog "compilar\ia\ia_local.txt" }
}
# llama.cpp: el zip oficial de ggml-org en GitHub y su suma; las librerías de CUDA 13.5 (cudart) ya están en zips\ desde el 8-dic
$LLAMA = "b13710"
$LLAMA_ZIP = "llama-$LLAMA-bin-win-cuda-13.5-x64.zip"
$LLAMA_SUMA = "51E30389B85F3083927A469807A6956231B98CAAD567899DC2A7BC5FF87FC1C7"
$CUDART_ZIP = "cudart-llama-bin-win-cuda-13.5-x64.zip"
$CUDART_SUMA = "C2BF4CC202BFBAAA7A0B75F5082457C3811326947BB216059B72839D844E9CBA"

function Paso($m) { Write-Host ("[{0:HH:mm:ss}] {1}" -f (Get-Date), $m) }
function Correr($exe, [string[]]$orden, [switch]$Callado) {     # una orden de fuera; si falla, para
    if ($Callado) { $s = & $exe @orden 2>&1 | Out-String } else { & $exe @orden 2>&1 | Out-Host }
    if ($LASTEXITCODE) { throw "Falló ($LASTEXITCODE): $exe $($orden -join ' ')`n$s" }
}
function Nombre($n) { ($n -replace "[-_.]+", "-").ToLower() }
function Puesto($exe) {                         # {nombre: versión} de lo que hay en ese Python
    $d = @{}
    foreach ($x in (& $exe -m pip list --format=json | ConvertFrom-Json)) { $d[(Nombre $x.name)] = $x.version }
    $d
}
function Pedido($req) {                         # {nombre: versión} de un archivo de requisitos
    $d = [ordered]@{}
    foreach ($l in Get-Content $req -Encoding utf8) { if (($l -split "#")[0].Trim() -match "^([A-Za-z0-9._-]+)==(\S+)$") { $d[(Nombre $Matches[1])] = $Matches[2] } }
    $d
}
function Carpeta($exe) { & $exe -c "import sysconfig; print(sysconfig.get_paths()['platlib'])" }
function EnUso($carpeta) {                      # los programas que tienen cargado algo de ahí: Windows no deja cambiar esos archivos y la instalación quedaría a medias
    @(Get-Process | Where-Object { $_.Id -ne $PID } | Where-Object { try { @($_.Modules.FileName) -like "$carpeta\*" } catch { $false } })
}
function Libre($carpeta, $que) {
    $u = EnUso $carpeta
    if ($u) { throw "$que está en uso y no se toca: $(($u | ForEach-Object { '{0} ({1})' -f $_.ProcessName, $_.Id }) -join ', '). Ciérralos (o espera) y repite." }
}

function Guardar-Antes($exe, $nombre) {         # solo si no hay ya uno: repetir -Hacer no pisa lo que había de verdad al principio
    New-Item -ItemType Directory -Force $Guarda | Out-Null
    $f = Join-Path $Guarda "antes_$nombre.txt"
    if (Test-Path $f) { Paso "  lo de antes ya estaba guardado: $f"; return }
    $d = Puesto $exe
    $d.Keys | Sort-Object | Where-Object { $_ -notin "pip", "setuptools" } | ForEach-Object { "$_==$($d[$_])" } | Set-Content $f -Encoding utf8
    Paso "  lo de antes, guardado en $f"
}
function Comprobar($nombre) {
    $exe = $PYTHONES[$nombre].exe
    Correr $exe @("-m", "pip", "check")
    if ($nombre -eq "python") {
        Correr $exe @("-c", "import cv2, numpy, PIL, PySide6, qtawesome, PyInstaller, onnxruntime as o; assert 'DmlExecutionProvider' in o.get_available_providers(), 'sin DirectML'; print('importa todo; onnxruntime', o.__version__, 'con DirectML')")
        $env:TRAILER_LIBERAR = "0"
        Correr $exe @((Join-Path $prog "herramientas\probar_oido.py")) -Callado
        Paso "  probar_oido.py: TODO BIEN"
    } else {
        Correr $exe @("-c", "import torch, torchvision, ultralytics, transformers, pyannote.audio; assert torch.cuda.is_available(), 'torch no ve la tarjeta'; print('importa todo; torch', torch.__version__, 'ultralytics', ultralytics.__version__)")
    }
}
function Volver-Python($nombre) {
    $p = $PYTHONES[$nombre]; $f = Join-Path $Guarda "antes_$nombre.txt"
    if (-not (Test-Path $f)) { Paso "$($nombre): no hay nada guardado que devolver"; return }
    Libre (Carpeta $p.exe) $p.que
    $antes = Pedido $f; $hoy = Puesto $p.exe
    $sobran = @($hoy.Keys | Where-Object { $_ -notin "pip", "setuptools" -and -not $antes.Contains($_) })
    if ($sobran) { Correr $p.exe (@("-m", "pip", "uninstall", "-y") + $sobran) -Callado }
    Correr $p.exe @("-m", "pip", "install", "-q", "--no-deps", "--extra-index-url", "https://download.pytorch.org/whl/cu132", "-r", $f)
    Move-Item $f (Join-Path $Guarda ("devuelto_{0}_{1:yyyyMMdd-HHmmss}.txt" -f $nombre, (Get-Date)))
    Paso "$($nombre): como estaba antes"
}
function Poner-Python($nombre) {
    $p = $PYTHONES[$nombre]
    if (-not (Test-Path $p.exe)) { Paso "$($nombre): no está en este equipo ($($p.exe))"; return }
    Libre (Carpeta $p.exe) $p.que
    Guardar-Antes $p.exe $nombre
    try {
        # las variantes de onnxruntime y de OpenCV escriben en la MISMA carpeta: la que ya no se pide se quita antes de poner la otra
        $hoy = Puesto $p.exe; $quiere = Pedido $p.req
        $otras = @($hoy.Keys | Where-Object { $_ -like "onnxruntime*" -and -not $quiere.Contains($_) })
        if ($otras -and ($quiere.Keys -like "onnxruntime*")) { Correr $p.exe (@("-m", "pip", "uninstall", "-y") + $otras) -Callado }
        Paso "$($nombre): poniendo $($p.req)"
        Correr $p.exe @("-m", "pip", "install", "-q", "--upgrade", "pip")
        Correr $p.exe @("-m", "pip", "install", "-q", "-r", $p.req)
        Comprobar $nombre
    } catch {
        Write-Warning "$($nombre): $($_.Exception.Message)"
        Paso "$($nombre): vuelvo a lo de antes"
        Volver-Python $nombre
        throw "$($nombre): no quedó bien y se devolvió lo de antes"
    }
    Paso "$($nombre): listo"
}

function Bases-Llama { foreach ($b in (Join-Path $prog "datos\ia"), (Join-Path $Datos "ia")) { if (Test-Path (Join-Path $b "gguf")) { Join-Path $b "llama_cpp" } } }
function Poner-Llama {
    foreach ($b in Bases-Llama) {
        $dir = Join-Path $b $LLAMA; $zips = Join-Path $b "zips"
        if (Test-Path (Join-Path $dir "llama-server.exe")) { Paso "llama: $LLAMA ya está en $b"; continue }
        New-Item -ItemType Directory -Force $zips | Out-Null
        foreach ($z in @(@($LLAMA_ZIP, $LLAMA_SUMA, $LLAMA), @($CUDART_ZIP, $CUDART_SUMA, $LLAMA))) {
            $f = Join-Path $zips $z[0]
            if (-not (Test-Path $f) -or (Get-FileHash $f).Hash -ne $z[1]) {
                $otro = Bases-Llama | ForEach-Object { Join-Path $_ "zips\$($z[0])" } | Where-Object { $_ -ne $f -and (Test-Path $_) -and (Get-FileHash $_).Hash -eq $z[1] } | Select-Object -First 1
                if ($otro) { Copy-Item $otro $f -Force }
                else { Paso "llama: bajando $($z[0])"; Invoke-WebRequest "https://github.com/ggml-org/llama.cpp/releases/download/$($z[2])/$($z[0])" -OutFile $f }
                if ((Get-FileHash $f).Hash -ne $z[1]) { throw "llama: $($z[0]) no trae la suma esperada" }
            }
        }
        $parte = "$dir.parte"
        if (Test-Path $parte) { Remove-Item $parte -Recurse -Force }
        Expand-Archive (Join-Path $zips $LLAMA_ZIP) $parte; Expand-Archive (Join-Path $zips $CUDART_ZIP) $parte -Force
        $v = & (Join-Path $parte "llama-server.exe") --version 2>&1 | Out-String
        if ($v -notmatch $LLAMA.TrimStart("b")) { throw "llama: el motor no arranca o no es $($LLAMA): $v" }
        Rename-Item $parte $LLAMA                # vision_ia toma la carpeta de nombre más alto: desde aquí, esta
        Paso "llama: $LLAMA en $b (la de antes se queda al lado)"
    }
}
function Volver-Llama {
    foreach ($b in Bases-Llama) {
        $dir = Join-Path $b $LLAMA
        if (Test-Path $dir) {                    # «_» ordena antes que «b»: vision_ia vuelve a la anterior y nada se borra
            Rename-Item $dir ("_{0}_apartada_{1:yyyyMMdd-HHmmss}" -f $LLAMA, (Get-Date)); Paso "llama: vuelve la anterior en $b"
        }
    }
}

if ($Volver) {
    foreach ($s in $Solo) { if ($s -eq "llama") { Volver-Llama } else { Volver-Python $s } }
    return
}
if ($Hacer) {
    foreach ($s in $Solo) { if ($s -eq "llama") { Poner-Llama } else { Poner-Python $s } }
    Paso "Hecho. Lo siguiente: python PROGRAMA\herramientas\probar_en_seco.py, y compilar cuando toque. Para volver: -Volver"
    return
}
foreach ($s in $Solo) {
    if ($s -eq "llama") {
        foreach ($b in Bases-Llama) {
            $usa = Get-ChildItem $b -Directory | Where-Object { Test-Path (Join-Path $_.FullName "llama-server.exe") } | Sort-Object Name -Descending | Select-Object -First 1
            if ($usa.Name -eq $LLAMA) { "llama     ya está al día ($b\$LLAMA)" } else { "llama     {0}: usa {1} -> {2}" -f $b, $usa.Name, $LLAMA }
        }
        continue
    }
    $p = $PYTHONES[$s]
    if (-not (Test-Path $p.exe)) { "{0,-9} no está en este equipo ({1})" -f $s, $p.exe; continue }
    $hoy = Puesto $p.exe; $quiere = Pedido $p.req; $n = 0
    foreach ($k in $quiere.Keys) { if ($hoy[$k] -ne $quiere[$k]) { $n++; "{0,-9} {1,-28} {2} -> {3}" -f $s, $k, ($hoy[$k] ?? "(no está)"), $quiere[$k] } }
    foreach ($k in @($hoy.Keys | Where-Object { $_ -like "onnxruntime*" -and -not $quiere.Contains($_) })) { if ($quiere.Keys -like "onnxruntime*") { $n++; "{0,-9} {1,-28} {2} -> (fuera)" -f $s, $k, $hoy[$k] } }
    if (-not $n) { "{0,-9} ya está al día ({1})" -f $s, $p.exe }
    $u = EnUso (Carpeta $p.exe)
    if ($u) { "{0,-9} EN USO ahora: {1}" -f $s, (($u | ForEach-Object { "{0} ({1})" -f $_.ProcessName, $_.Id }) -join ", ") }
}
"(nada tocado: -Hacer lo pone)"

# python_limpio.ps1 - (30-dic-2026) El Python con que se compila en Windows: UNO APARTE, solo con lo de compilar\requisitos.txt, como ya hacía
# la Mac (construir_mac.sh). Con el Python de la PC, el programa llevaba lo que hubiera en él: MediaPipe (que ya no se usa) dejó puesto
# opencv-contrib-python, que escribe en la MISMA carpeta cv2 que opencv-python-headless, y la 1.9.164 salió con ese (27 MB de más y con las
# licencias nombrando al otro).
# Lo llama construir.ps1. Devuelve la ruta de su python.exe. Se hace la primera vez (baja las librerías de PyPI) y se rehace ENTERO si cambia
# requisitos.txt o la versión de Python, o si su carpeta ya no es la que se hizo (algo de más, o Windows limpió los temporales).
# El Python de la PC no se toca: otros programas lo usan. Solo, para probarlo:  pwsh -File PROGRAMA\compilar\windows\python_limpio.ps1
param([string]$Trabajo = (Join-Path $env:TEMP "trailer_automatico_build"))
$ErrorActionPreference = "Stop"
$req = Join-Path (Split-Path $PSScriptRoot -Parent) "requisitos.txt"
$casa = Join-Path $Trabajo "python"
$exe = Join-Path $casa "Scripts\python.exe"
$marca = Join-Path $Trabajo "python_limpio.txt"

function Cuantos { @(Get-ChildItem $casa -Recurse -File -Force | Where-Object { $_.Extension -ne ".pyc" }).Count }     # los .pyc nacen al usarlo

$v = python -c "import sys; print('%d.%d.%d' % sys.version_info[:3])"
if ($LASTEXITCODE -ne 0) { throw "No hay Python en esta PC (python en el PATH)" }
if (-not $v.StartsWith("3.14.")) { throw "Hace falta Python 3.14 para compilar y el de esta PC es $v (compilar\requisitos.txt dice por qué)" }
# solo las líneas que piden algo: un comentario nuevo, o los finales de línea de un worktree, no son motivo para rehacerlo
$sello = "$v " + ((Get-Content $req -Encoding utf8 | ForEach-Object { ($_ -split "#")[0].Trim() } | Where-Object { $_ }) -join " ")

if ((Test-Path $exe) -and (Test-Path $marca)) {
    if ((Get-Content $marca -Raw).Trim() -eq "$sello $(Cuantos)") { return $exe }
}
Write-Host "        Python limpio para compilar: lo hago con compilar\requisitos.txt (unos minutos, solo cuando cambia)"
if (Test-Path $marca) { Remove-Item $marca -Force }      # lo primero que se quita y lo último que se pone: a medias, se rehace
if (Test-Path $casa) { Remove-Item $casa -Recurse -Force }
New-Item -ItemType Directory -Force $Trabajo | Out-Null
python -m venv $casa | Out-Host
if ($LASTEXITCODE -ne 0) { throw "No se pudo hacer el Python limpio en $casa" }
& $exe -m pip install -q --no-input --disable-pip-version-check --only-binary=:all: -r $req | Out-Host
if ($LASTEXITCODE -ne 0) { throw "No se pudieron poner las librerías de $req (¿sin internet?)" }
& $exe -m pip check --disable-pip-version-check | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Las librerías de requisitos.txt no se llevan bien entre ellas (arriba)" }
"$sello $(Cuantos)" | Set-Content $marca -Encoding utf8
return $exe

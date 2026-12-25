# (1.9.40) Respalda dentro del programa lo que vive fuera (IA, modelos, claves, tokens, datos, DaVinci, fuentes) en
# PROGRAMA/respaldo_pc (en .gitignore). Se puede repetir: robocopy solo copia lo nuevo. Devolverlo: restaurar_pc.py --hacer
# Uso: pwsh -File PROGRAMA/herramientas/respaldar_pc.ps1
$R = Join-Path (Split-Path $PSScriptRoot -Parent) "respaldo_pc"
$u = $env:USERPROFILE; $l = $env:LOCALAPPDATA; $a = $env:APPDATA
$o = "/E", "/XJ", "/R:1", "/W:1", "/NP", "/NFL", "/NDL", "/MT:8"
$dv = "$a\Blackmagic Design\DaVinci Resolve"
$chats = (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -replace "[^A-Za-z0-9]", "-"     # así llama Claude Code a la carpeta de un proyecto
if (Get-Process Resolve -ErrorAction SilentlyContinue) { "AVISO: DaVinci está abierto; su biblioteca de proyectos puede quedar a medias. Mejor cerrarlo y repetir." }
$copias = @(
    @("$u\.cache\huggingface\hub", "$R\ia\huggingface\hub", @("/XD", ".locks")),
    @("$l\TrailerAutomatico\ia_local", "$R\ia\ia_local", @()),
    @("$l\TrailerAutomatico\ia_gemma", "$R\ia\ia_gemma", @()),
    @("$l\CineCaptions", "$R\ia\CineCaptions", @()),
    @("$a\uv\tools\earshot", "$R\ia\earshot", @()),
    @("$l\TrailerAutomatico", "$R\datos_programa", @("/XD", "ia_local", "packs")),
    @("$a\Blackmagic Design\DaVinci Resolve\Support\Fusion\Templates", "$R\davinci\Fusion_Templates", @()),
    @("C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\LUT\MCP", "$R\davinci\LUT_MCP", @()),
    # (23-dic, la persona: «verifica que todo esté en tu carpeta por si se formatea la PC») no iban: los proyectos de DaVinci (el
    # molde EVENTOS CINEMA y cada evento editable), sus ajustes y su galería (los nodos guardados), la licencia y la memoria de Claude
    @("$dv\Support\Resolve Project Library", "$R\davinci\Biblioteca_de_proyectos", @()),
    @("$dv\Preferences", "$R\davinci\Preferencias", @()),
    @("$dv\Support\Fusion", "$R\davinci\Fusion", @("/XD", "Templates")),
    @("C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\LUT", "$R\davinci\LUT", @("/XD", "MCP")),
    @("$u\Videos\.gallery", "$R\davinci\Galeria", @()),
    @("$u\Videos\Resolve Project Backups", "$R\davinci\Copias_de_proyectos", @()),
    @("$u\.trailer_automatico", "$R\claves\.trailer_automatico", @()),
    @("$u\TrailerAutomatico_claves", "$R\claves\TrailerAutomatico_claves", @()),
    @("$u\.claude\projects\$chats", "$R\claude\$chats", @())
)
foreach ($c in $copias) {
    if (Test-Path $c[0]) {
        $t0 = Get-Date
        & robocopy $c[0] $c[1] @o @($c[2]) | Out-Null
        "{0} -> codigo {1} en {2:N0} s" -f $c[0], $LASTEXITCODE, ((Get-Date) - $t0).TotalSeconds
    } else { "falta: " + $c[0] }
}
# claves y tokens (los de la web y la firma ya viven en PROGRAMA/claves_privadas)
New-Item -ItemType Directory -Force "$R\claves\huggingface" | Out-Null
foreach ($f in "token", "stored_tokens") { if (Test-Path "$u\.cache\huggingface\$f") { Copy-Item "$u\.cache\huggingface\$f" "$R\claves\huggingface\" -Force } }
# (23-dic) las de firma van arriba, con robocopy: Copy-Item las metía en una subcarpeta cuando ya había respaldo y arriba faltaban 4
# fuentes que usan los titulos del pack y el programa (instaladas en Windows)
New-Item -ItemType Directory -Force "$R\fuentes" | Out-Null
$fx = "Bodoni", "AutoSignature", "Lato", "Minnadrop", "Crimson", "Roboto", "Fogtwo", "Montserrat", "LEMONMILK", "GreatVibes"
foreach ($d in "C:\Windows\Fonts", "$l\Microsoft\Windows\Fonts") {
    Get-ChildItem $d -File -ErrorAction SilentlyContinue | Where-Object { $n = $_.Name; $fx | Where-Object { $n -like "*$_*" } } | Copy-Item -Destination "$R\fuentes" -Force
}
"fuentes: " + (Get-ChildItem "$R\fuentes").Count
# qué había instalado (para volver a ponerlo: esto no se restaura solo) y los ajustes de Claude Code; su sesión no: se vuelve a entrar
New-Item -ItemType Directory -Force "$R\listas" | Out-Null
if (Test-Path "$u\.claude\settings.json") { Copy-Item "$u\.claude\settings.json" "$R\claude\settings.json" -Force }
python -m pip freeze 2>$null | Set-Content "$R\listas\python.txt" -Encoding utf8
"HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*", "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*", "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" |
    ForEach-Object { Get-ItemProperty $_ -ErrorAction SilentlyContinue } | Where-Object { $_.DisplayName } |
    ForEach-Object { "{0} {1}" -f $_.DisplayName, $_.DisplayVersion } | Sort-Object -Unique | Set-Content "$R\listas\programas.txt" -Encoding utf8
"respaldado el {0:yyyy-MM-dd HH:mm}" -f (Get-Date) | Set-Content "$R\ULTIMO RESPALDO.txt" -Encoding utf8
"LISTO"

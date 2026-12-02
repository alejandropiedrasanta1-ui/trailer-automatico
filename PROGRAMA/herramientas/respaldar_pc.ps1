# (1.9.40) Respalda dentro del programa lo que vive fuera (IA, modelos, claves, tokens, datos, DaVinci, fuentes) en
# PROGRAMA/respaldo_pc (en .gitignore). Se puede repetir: robocopy solo copia lo nuevo. Devolverlo: restaurar_pc.py --hacer
# Uso: pwsh -File PROGRAMA/herramientas/respaldar_pc.ps1
$R = Join-Path (Split-Path $PSScriptRoot -Parent) "respaldo_pc"
$u = $env:USERPROFILE; $l = $env:LOCALAPPDATA; $a = $env:APPDATA
$o = "/E", "/XJ", "/R:1", "/W:1", "/NP", "/NFL", "/NDL", "/MT:8"
$copias = @(
    @("$u\.cache\huggingface\hub", "$R\ia\huggingface\hub", @("/XD", ".locks")),
    @("$l\TrailerAutomatico\ia_local", "$R\ia\ia_local", @()),
    @("$l\TrailerAutomatico\ia_gemma", "$R\ia\ia_gemma", @()),
    @("$l\CineCaptions", "$R\ia\CineCaptions", @()),
    @("$a\uv\tools\earshot", "$R\ia\earshot", @()),
    @("$l\TrailerAutomatico", "$R\datos_programa", @("/XD", "ia_local", "packs")),
    @("$a\Blackmagic Design\DaVinci Resolve\Support\Fusion\Templates", "$R\davinci\Fusion_Templates", @()),
    @("C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\LUT\MCP", "$R\davinci\LUT_MCP", @())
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
Copy-Item "$u\TrailerAutomatico_claves" "$R\claves\TrailerAutomatico_claves" -Recurse -Force
# fuentes que usan los titulos del pack y el programa (instaladas en Windows)
New-Item -ItemType Directory -Force "$R\fuentes" | Out-Null
$fx = "Bodoni", "AutoSignature", "Lato", "Minnadrop", "Crimson", "Roboto", "Fogtwo", "Montserrat", "LEMONMILK", "GreatVibes"
foreach ($d in "C:\Windows\Fonts", "$l\Microsoft\Windows\Fonts") {
    Get-ChildItem $d -File -ErrorAction SilentlyContinue | Where-Object { $n = $_.Name; $fx | Where-Object { $n -like "*$_*" } } | Copy-Item -Destination "$R\fuentes" -Force
}
"fuentes: " + (Get-ChildItem "$R\fuentes").Count
"LISTO"

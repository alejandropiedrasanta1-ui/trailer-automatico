# publicar_version.ps1 - Publica una version de Tráiler automático para que los programas instalados se actualicen solos
# (como Publicar_Version.ps1 de CineCaptions). Todo va al repositorio PUBLICO de versiones trailer-automatico-releases:
#   1. compila Windows (construir.ps1): instalador completo (3 INSTALADORES\Windows) + el publico sin musica (datos\publicar)
#   2. compila los .dmg publicos de Mac en GitHub Actions ("Instaladores Mac" con publico=true) y los baja
#   3. arma version.json (url, sha256 y tamano de cada instalador) y lo FIRMA (firmar_manifiesto.py, clave fuera del repo)
#   4. crea el release vX.Y.Z con los 3 instaladores + version.json (queda como "latest": de ahi leen los programas)
# Los instaladores publicos NO traen musica, SFX ni la fuente con licencia: los programas instalados usan la que ya tienen.
# Uso:  pwsh -File PROGRAMA\herramientas\publicar_version.ps1 -Notas "Lo nuevo en una o dos lineas"
#       -SinCompilar   reusa lo ya compilado en datos\publicar     -SinMac   publica solo Windows
#       -SoloMac       la versión YA está publicada con Windows: le añade el .dmg (25-dic: GitHub sin equipos Mac durante horas)
#       -Ensayo        hace todo menos subir y publicar
#       -SinCorreo     no avisa por correo a los clientes (25-dic: solo si la persona lo pide; -SoloCorreo lo manda después)
param([Parameter(Mandatory = $true)][string]$Notas, [switch]$SinCompilar, [switch]$SinMac, [switch]$SinCorreo, [switch]$SoloCorreo,
      [switch]$SoloMac, [switch]$Ensayo)
$ErrorActionPreference = "Stop"
$herr = $PSScriptRoot
$prog = Split-Path $herr -Parent
$base = Split-Path $prog -Parent
$REPO_CODIGO = "alejandropiedrasanta1-ui/trailer-automatico"
$REPO_VERSIONES = "alejandropiedrasanta1-ui/trailer-automatico-releases"
$ver = (Get-Content "$prog\config\version.txt" -Raw).Trim()
$pub = Join-Path $prog "datos\publicar"
New-Item -ItemType Directory -Force $pub | Out-Null
$t0 = Get-Date
function Paso($m) { Write-Host ("[{0:mm\:ss}] {1}" -f ((Get-Date) - $t0), $m) }

Paso "Version $ver"
if (-not $SoloCorreo) {
# (1.9.34) un BORRADOR (subida cortada) se completa; solo una version ya publicada lo impide
$borrador = gh release view "v$ver" --repo $REPO_VERSIONES --json isDraft --jq .isDraft 2>$null
if ($SoloMac) {
    if ($borrador -ne "false") { throw "-SoloMac es para una version ya publicada, y la $ver no lo esta" }
    if ($SinMac) { throw "-SoloMac y -SinMac no van juntos" }
} elseif ($borrador -eq "false") { throw "La version $ver ya esta publicada: sube PROGRAMA\config\version.txt" }
if (-not (Test-Path "$HOME\TrailerAutomatico_claves\firma_principal.txt") -and -not $env:TRAILER_CLAVE_FIRMA) {
    throw "Falta la clave de firma en $HOME\TrailerAutomatico_claves: sin ella los programas no aceptan la version"
}
if (git -C $base status --porcelain) { throw "Hay cambios sin subir a GitHub: haz commit y push antes de publicar" }
git -C $base push -q 2>$null

if (-not $SinCompilar -and -not $SoloMac) {
    Paso "Windows (construir.ps1)"
    pwsh -NoProfile -File "$prog\compilar\windows\construir.ps1"
    if ($LASTEXITCODE -ne 0) { throw "La compilacion de Windows fallo" }
}
$exe = Join-Path $pub "Actualizar_Trailer_automatico_$ver.exe"
if ($SoloMac) { $exe = $null }               # el de Windows ya está arriba: ni se vuelve a subir ni se mira aquí
elseif (-not (Test-Path $exe)) { throw "No esta $exe" }

$dmgs = @{}
if (-not $SinMac) {
    $listos = Get-ChildItem $pub -Filter "Actualizar_Trailer_automatico_Mac_*_$ver.dmg" -ErrorAction SilentlyContinue
    if ($SinCompilar -and $listos.Count -ge 1) {
        Paso "Mac: reuso los .dmg ya bajados"
    } else {
        Paso "Mac: compilando los .dmg publicos en GitHub (unos 20 min)"
        $sha = (git -C $base rev-parse HEAD).Trim()
        # (1.9.32) en la rama de trabajo: sin --ref corria en main (otro codigo) y no se encontraba por su sha
        $rama = (git -C $base rev-parse --abbrev-ref HEAD).Trim()
        # (4-dic) solo cuenta una compilacion que NO estaba antes de pedir esta: con otra del mismo commit (el .dmg
        # completo de construir_desde_windows.ps1) se podia tomar la equivocada y despues faltaba el «Actualizar_».dmg
        $antes = @(gh run list --repo $REPO_CODIGO --workflow "Instaladores Mac" --limit 20 --json databaseId --jq '.[].databaseId')
        gh workflow run "Instaladores Mac" --repo $REPO_CODIGO --ref $rama -f publico=true | Out-Null
        $id = $null
        for ($i = 0; $i -lt 30 -and -not $id; $i++) {
            Start-Sleep 5
            # (20-dic) y solo la que se llama «publico» (run-name de mac.yml): lanzada en el mismo segundo que la del
            # .dmg completo, las dos eran nuevas y se tomaba la otra
            $id = gh run list --repo $REPO_CODIGO --workflow "Instaladores Mac" --limit 5 --json databaseId,headSha,event,displayTitle `
                --jq "[.[] | select(.headSha == `"$sha`" and .event == `"workflow_dispatch`" and (.displayTitle | endswith(`"publico`")))] | .[].databaseId" |
                Where-Object { $_ -and ($antes -notcontains $_) } | Select-Object -Last 1
        }
        if (-not $id) { throw "No encuentro la compilacion de Mac en GitHub" }
        for ($intento = 1; $intento -le 3; $intento++) {
            gh run watch $id --repo $REPO_CODIGO --exit-status --interval 60 | Out-Null
            $jobs = gh run view $id --repo $REPO_CODIGO --json jobs --jq '[.jobs[] | select(.conclusion != "success")] | length'
            if ($jobs -eq "0") { break }
            Paso "  Mac: alguna compilacion no termino (sin Mac libre en GitHub): reintento $intento de 3"
            gh run rerun $id --failed --repo $REPO_CODIGO | Out-Null
            Start-Sleep 20
        }
        $tmp = Join-Path $pub "dmg_$ver"
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
        gh run download $id --repo $REPO_CODIGO -D $tmp
        Get-ChildItem $tmp -Recurse -File | Where-Object { $_.Name -match "^Actualizar_.*_$([regex]::Escape($ver))\.dmg(\.sha256|\.macos)?$" } |
            Move-Item -Destination $pub -Force
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    }
    # (1.9.32) SOLO Apple Silicon (nada de Intel: CLAUDE.md); antes pedia tambien el de Intel y fallaba sin el
    foreach ($a in @(,@("mac_arm64", "AppleSilicon"))) {
        $d = Join-Path $pub "Actualizar_Trailer_automatico_Mac_$($a[1])_$ver.dmg"
        if (-not (Test-Path $d)) { throw "Falta $d" }
        $dmgs[$a[0]] = $d
    }
}

# (25-dic, PASÓ: la 1.9.146 de Mac salió con el .dmg cortado —una descarga parada a los 100 s— y su huella estaba «bien» porque se
# calculó sobre el trozo) antes de firmar nada, que cada instalador acabe como tiene que acabar: «koly» el disco de Mac y
# «TRAILER1» el .exe, y que lo que hay DENTRO del .exe (un zip) se pueda leer entero
function Entero($ruta) {
    $f = [IO.File]::OpenRead($ruta)
    try {
        $n = if ($ruta -like "*.dmg") { 512 } else { 8 }
        [void]$f.Seek(-$n, "End"); $b = New-Object byte[] $n; [void]$f.Read($b, 0, $n)
        $quiero = if ($ruta -like "*.dmg") { "koly" } else { "TRAILER1" }
        if ([Text.Encoding]::ASCII.GetString($b, 0, $quiero.Length) -ne $quiero) {
            throw "$(Split-Path $ruta -Leaf) NO está entero ({0:N0} bytes, no acaba en «$quiero»): vuelve a bajarlo o a compilarlo" -f $f.Length
        }
    } finally { $f.Close() }
    if ($ruta -like "*.dmg") {              # y la misma huella que calculó GitHub al compilarlo, con el disco ya montado (mac.yml la deja al lado)
        if (-not (Test-Path "$ruta.sha256")) { throw "Falta $(Split-Path $ruta -Leaf).sha256 (va en el mismo artefacto de GitHub que el .dmg)" }
        if ((Get-Content "$ruta.sha256" -Raw).Trim().Substring(0, 64) -ne (Get-FileHash $ruta -Algorithm SHA256).Hash.ToLower()) {
            throw "$(Split-Path $ruta -Leaf) no es el que compiló GitHub: la huella no coincide"
        }
    }
}
$subir = @(@($exe) + @($dmgs.Values) | Where-Object { $_ })
foreach ($x in $subir) { Entero $x; Paso ("  entero: {0} ({1:N0} bytes)" -f (Split-Path $x -Leaf), (Get-Item $x).Length) }

Paso "version.json firmado"
$url = "https://github.com/$REPO_VERSIONES/releases/download/v$ver"
function Archivo($ruta) {
    @{ url = "$url/" + [Uri]::EscapeDataString((Split-Path $ruta -Leaf)); sha256 = (Get-FileHash $ruta -Algorithm SHA256).Hash.ToLower();
       tam = (Get-Item $ruta).Length }
}
if ($SoloMac) {
    # (25-dic) lo de Windows, tal como está publicado y firmado: si la firma o la versión no cuadran, no se toca nada
    $antes = Join-Path $pub "publicado_$ver"
    New-Item -ItemType Directory -Force $antes | Out-Null
    gh release download "v$ver" --repo $REPO_VERSIONES --pattern version.json --dir $antes --clobber
    if ($LASTEXITCODE -ne 0) { throw "No pude bajar el version.json publicado" }
    $win = python "$herr\firmar_manifiesto.py" --windows-de "$antes\version.json" $ver
    if ($LASTEXITCODE -ne 0) { throw "El version.json publicado no sirve de base: $win" }
    $w = ($win -join "`n") | ConvertFrom-Json
    $archivos = [ordered]@{ windows = [ordered]@{ url = $w.url; sha256 = $w.sha256; tam = $w.tam } }
} else { $archivos = [ordered]@{ windows = (Archivo $exe) } }
foreach ($k in $dmgs.Keys) {
    $archivos[$k] = (Archivo $dmgs[$k])
    # (25-dic) el macOS que pide de verdad (sale de los binarios, minimo_macos.py): el actualizador no le baja a una Mac lo que no abriría
    if (Test-Path "$($dmgs[$k]).macos") { $archivos[$k].macos = (Get-Content "$($dmgs[$k]).macos" -Raw).Trim() }
}
$manifiesto = [ordered]@{ estable = [ordered]@{ version = $ver; notas = $Notas; fecha = (Get-Date -Format "yyyy-MM-dd"); archivos = $archivos } }
$json = Join-Path $pub "version.json"
$manifiesto | ConvertTo-Json -Depth 6 | Set-Content $json -Encoding utf8NoBOM
python "$herr\firmar_manifiesto.py" $json
if ($LASTEXITCODE -ne 0) { throw "No se pudo firmar version.json" }
if ($Ensayo) { Paso "ENSAYO: no se sube ni se publica nada"; Get-Content $json -Raw; return }

Paso "Release v$ver en $REPO_VERSIONES"
if (-not (gh repo view $REPO_VERSIONES --json name 2>$null)) {
    gh repo create $REPO_VERSIONES --public --add-readme `
        --description "Instaladores y actualizaciones de Tráiler automático (CINEMA PRODUCTIONS)" | Out-Null
}
# (1.9.34) MEDIDO en la 1.9.33: «HTTP 408: Upload body timed out» subiendo el .exe de 1 GB y el release no quedo. Ahora:
# el release nace como BORRADOR, cada instalador se sube con reintentos (hasta 4) y version.json va AL FINAL; solo
# entonces se publica (los programas instalados nunca ven un version.json sin su instalador)
gh release view "v$ver" --repo $REPO_VERSIONES 2>$null | Out-Null
if ($LASTEXITCODE -ne 0 -and -not $SoloMac) {
    gh release create "v$ver" --repo $REPO_VERSIONES --title "Tráiler automático $ver" --notes $Notas --draft
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el release (borrador)" }
}
foreach ($f in ($subir + @($json))) {
    $ok = $false
    for ($intento = 1; $intento -le 4 -and -not $ok; $intento++) {
        Paso ("  subiendo {0} (intento {1})" -f (Split-Path $f -Leaf), $intento)
        gh release upload "v$ver" $f --repo $REPO_VERSIONES --clobber
        $ok = $LASTEXITCODE -eq 0
        if (-not $ok) { Start-Sleep 20 }
    }
    if (-not $ok) { throw "No se pudo subir $f (queda el borrador v${ver}; vuelve a correr con -SinCompilar)" }
}
# y lo que quedó ARRIBA, con el mismo tamaño que aquí (los dos, antes de que nadie lo vea)
$arriba = gh release view "v$ver" --repo $REPO_VERSIONES --json assets --jq '.assets[] | "\(.name)|\(.size)"'
foreach ($f in ($subir + @($json))) {
    if ($arriba -notcontains ("{0}|{1}" -f (Split-Path $f -Leaf), (Get-Item $f).Length)) { throw "$(Split-Path $f -Leaf) no subió entero (queda el borrador v${ver})" }
}
gh release edit "v$ver" --repo $REPO_VERSIONES --draft=false --latest
if ($LASTEXITCODE -ne 0) { throw "No se pudo publicar el release" }
Paso "Publicada: https://github.com/$REPO_VERSIONES/releases/tag/v$ver (los programas instalados la toman en menos de 4 h)"

}
if ($SinCorreo) { Paso "Sin correo a los clientes (para mandarlo: -SoloCorreo)"; return }

# (1.9.19) Correo a cada cliente con licencia: «salió la versión X». NUNCA en el repo.
# (30-nov) La clave es la UNIFICADA de la app de ventas (CineCaptions_claves\admin_ventas.txt: el servidor guarda su huella
# en pagos/admin_clave.php); admin_web.txt (el ADMIN_CLAVE viejo) solo si esa no esta. Con admin_web.txt el servidor
# contestaba siempre 404 «ok: false» y nunca salio un correo.
$adminWeb = @("$HOME\CineCaptions_claves\admin_ventas.txt", "$HOME\TrailerAutomatico_claves\admin_web.txt") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if ($adminWeb) {
    Paso "Correo de la versión nueva a los clientes"
    $r = Invoke-WebRequest -Method Post -Uri "https://cinemaproductions.shop/pagos/avisar_version.php" -TimeoutSec 120 `
        -Body @{ admin = (Get-Content $adminWeb -Raw).Trim(); version = $ver; notas = $Notas } -SkipHttpErrorCheck
    $j = try { $r.Content | ConvertFrom-Json } catch { $null }
    if ($r.StatusCode -eq 200 -and $j.ok) {
        Write-Host "  Correos enviados: $($j.enviados) (ya avisados: $($j.ya_avisados))"
    } elseif ($r.StatusCode -eq 404) {
        Write-Warning "El servidor no aceptó la clave de administrador (HTTP 404): revisa que pagos/avisar_version.php del servidor sea el nuevo (acepta la clave de la app de ventas)"
    } else {
        Write-Warning "No se pudo mandar el correo de la versión nueva (HTTP $($r.StatusCode)): $($r.Content)"
    }
} else {
    $adminWeb = "$HOME\CineCaptions_claves\admin_ventas.txt"
    Write-Host "  (sin ${adminWeb}: no se manda correo; el programa la anuncia solo)"
}

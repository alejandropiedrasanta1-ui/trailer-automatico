# ventana_instalador.ps1 - (25-dic) Lo común de probar_equipo.ps1 y probar_actualizar.ps1: apuntar, fotografiar y PULSAR en la ventana del
# instalador. Desde la 1.9.145, abierto con doble clic pregunta DÓNDE instalar y espera: la prueba que solo lo abría se quedaba sin
# contestar 4 minutos y daba «el instalador con ventana no se cerró». Se carga con:  . "$PSScriptRoot\ventana_instalador.ps1"
# SOLO para las computadoras de GitHub: instala, cierra y quita el programa del usuario.
if (-not $env:GITHUB_ACTIONS) { throw "Esto instala y desinstala el programa: solo se corre en GitHub (Actions)." }
$ErrorActionPreference = "Continue"
$SAL = Join-Path ($env:GITHUB_WORKSPACE ?? (Get-Location).Path) "prueba"
New-Item -ItemType Directory -Force $SAL | Out-Null
$global:MAL = 0
$REL = "https://github.com/alejandropiedrasanta1-ui/trailer-automatico-releases/releases"
$DIR = "$env:LOCALAPPDATA\Programs\TrailerAutomatico"          # donde vive el programa de los clientes de antes de la 1.9.145
$DAT = "$env:LOCALAPPDATA\TrailerAutomatico"                   # y sus datos
$TAREA = "Trailer automatico Actualizaciones"
$ProgressPreference = "SilentlyContinue"                       # (con la barra, bajar 1,2 GB tarda muchísimo más)
# (25-dic, VISTO en Windows 11 ARM) la bienvenida de Windows («Choose privacy settings») tapa la pantalla entera y se come los clics
Get-Process WWAHost, CloudExperienceHost*, UserOOBEBroker -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
function Ok($t) { "OK     $t" | Tee-Object -FilePath "$SAL\resultado.txt" -Append }
function Falla($t) { "FALLA  $t" | Tee-Object -FilePath "$SAL\resultado.txt" -Append; $global:MAL = 1 }
function Nota($t) { "NOTA   $t" | Tee-Object -FilePath "$SAL\resultado.txt" -Append }
function Ver($bien, $t, $detalle = "") { if ($bien) { Ok $t } else { Falla ($t + $(if ($detalle) { ": $detalle" } else { "" })) } }
function Foto($n) {
    try {
        Add-Type -AssemblyName System.Windows.Forms, System.Drawing
        $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
        [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
        $bmp.Save("$SAL\$n.png"); $bmp.Dispose()
    } catch { }
}

Add-Type @'
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Text;
public static class Ventanas
{
    delegate bool Cada(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(Cada f, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr p, Cada f, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, StringBuilder l, uint f, uint ms, out IntPtr r);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint q);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr tras, int x, int y, int an, int al, uint f);
    static string Texto(IntPtr h)
    {
        StringBuilder s = new StringBuilder(400); IntPtr r;
        SendMessageTimeout(h, 0x0D, (IntPtr)s.Capacity, s, 2, 1000, out r);
        return s.ToString();
    }
    /// <summary>Lo que se puede pulsar o leer en las ventanas de ese proceso: (ventana, texto, ¿activo?).</summary>
    public static List<Tuple<IntPtr, string, bool>> De(int pid)
    {
        List<Tuple<IntPtr, string, bool>> l = new List<Tuple<IntPtr, string, bool>>();
        EnumWindows(delegate (IntPtr h, IntPtr x)
        {
            uint p; GetWindowThreadProcessId(h, out p);
            if (p != (uint)pid || !IsWindowVisible(h)) return true;
            l.Add(Tuple.Create(h, Texto(h), true));
            EnumChildWindows(h, delegate (IntPtr c, IntPtr y)
            {
                if (IsWindowVisible(c)) { string t = Texto(c); if (t.Trim() != "") l.Add(Tuple.Create(c, t, IsWindowEnabled(c))); }
                return true;
            }, IntPtr.Zero);
            return true;
        }, IntPtr.Zero);
        return l;
    }
    /// <summary>Un clic en ese botón. (Windows Forms solo lo cuenta si el botón es lo que se ve en ese punto: su ventana, delante.)</summary>
    public static void Pulsar(IntPtr h)
    {
        SetWindowPos(GetAncestor(h, 2), (IntPtr)(-1), 0, 0, 0, 0, 0x53);
        System.Threading.Thread.Sleep(300);
        IntPtr donde = (IntPtr)((12 << 16) | 24);
        PostMessage(h, 0x201, (IntPtr)1, donde);
        PostMessage(h, 0x202, IntPtr.Zero, donde);
    }
}
'@

# El botón de esa ventana con uno de esos textos, ya activo; $null si no sale en $seg segundos o si el proceso termina.
function Esperar-Boton($proceso, [string[]]$textos, $seg = 40) {
    $fin = (Get-Date).AddSeconds($seg)
    while ((Get-Date) -lt $fin -and -not $proceso.HasExited) {
        $b = [Ventanas]::De($proceso.Id) | Where-Object { $_.Item3 -and $textos -ccontains $_.Item2.Trim() } | Select-Object -First 1
        if ($b) { return $b }
        Start-Sleep -Milliseconds 500
    }
    return $null
}

# Pulsa el botón y mira que haga caso (su texto cambia a «INSTALANDO…»): hasta tres veces.
function Pulsar-Boton($proceso, $boton) {
    foreach ($k in 1..3) {
        [Ventanas]::Pulsar($boton.Item1)
        Start-Sleep 2
        if ($proceso.HasExited -or -not ([Ventanas]::De($proceso.Id) | Where-Object { $_.Item1 -eq $boton.Item1 -and $_.Item2 -ceq $boton.Item2 })) { return $true }
    }
    return $false
}

# Abre el instalador con ventana. $contesta: si pregunta dónde, se pulsa su botón (como la persona que acepta lo que sugiere); sin él, que
# no pregunte (así se abre una actualización). Devuelve $true si se cerró solo.
function Instalar-Con-Ventana($exe, [string[]]$opciones, $nombre, $contesta, $tope = 300) {
    $t0 = Get-Date
    $g = if ($opciones) { Start-Process $exe -ArgumentList $opciones -PassThru } else { Start-Process $exe -PassThru }
    $null = $g.Handle                                          # (sin esto, .NET no da el código al terminar)
    $b = Esperar-Boton $g @("INSTALAR", "ACTUALIZAR", "PASAR TODO AQUÍ") $(if ($contesta) { 60 } else { 12 })
    if ($contesta) {
        if (-not $b) { Falla "$nombre`: no salió la pregunta de dónde instalar"; Foto "$nombre`_sin_pregunta" }
        else {
            Start-Sleep 4                                      # (mide lo que ya había y vuelve a pintarse)
            Foto "$nombre`_pregunta"
            $b = Esperar-Boton $g @("INSTALAR", "ACTUALIZAR", "PASAR TODO AQUÍ") 20
            Ok ("$nombre`: pregunta dónde instalar y ofrece «{0}»" -f $b.Item2.Trim())
            if (-not (Pulsar-Boton $g $b)) { Falla "$nombre`: se pulsó «$($b.Item2.Trim())» y no hizo nada (¿algo tapa la ventana?)" }
        }
    } elseif ($b) { Falla "$nombre`: es una actualización y aun así pregunta dónde («$($b.Item2.Trim())»): el cliente se queda con esa ventana"; Foto "$nombre`_pregunta"; Pulsar-Boton $g $b | Out-Null }
    Start-Sleep 12
    if (-not $g.HasExited) { Foto "$nombre`_instalando" }
    $g.WaitForExit($tope * 1000) | Out-Null
    $solo = $g.HasExited
    $seg = ((Get-Date) - $t0).TotalSeconds
    Foto "$nombre`_al_terminar"
    if ($solo) { Ok ("$nombre`: el instalador se cerró solo ({0:N0} s)" -f $seg) }
    else {
        Falla ("$nombre`: el instalador no se cerró en {0:N0} s; en pantalla: {1}" -f $seg, (([Ventanas]::De($g.Id) | ForEach-Object { $_.Item2.Trim() } | Where-Object { $_ }) -join " · "))
        Stop-Process -Id $g.Id -Force -ErrorAction SilentlyContinue
    }
    return
}

# El registro del instalador: en los temporales (instalación de antes) o en la casa.
function Guardar-Log-Instalador($nombre, $casa = "") {
    $l = if ($casa) { "$casa\Datos\registro\instalador.log" } else { Join-Path ([IO.Path]::GetTempPath()) "trailer_instalador.log" }
    Copy-Item $l "$SAL\$nombre`_instalador.log" -ErrorAction SilentlyContinue
    $mal = Get-Content $l -Encoding utf8 -ErrorAction SilentlyContinue | Where-Object { $_ -match 'NO SE PUDO|ERROR' } | Select-Object -Last 1
    if ($mal) { Falla "$nombre`: el instalador apuntó: $mal" }
}

# El programa abierto: que siga vivo, su foto y que su registro no tenga errores. Lo cierra al final.
function Mirar-Programa($nombre, $exePrograma, $datos, $abrir = $true) {
    if ($abrir) { Start-Process $exePrograma | Out-Null }
    Start-Sleep 25
    Foto "$nombre`_programa"
    $p = Get-Process TrailerAutomatico -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0 | Select-Object -First 1
    if ($p) { Ok ("$nombre`: el programa está abierto (ventana '{0}', responde {1}, desde {2})" -f $p.MainWindowTitle, $p.Responding, $p.Path) }
    else { Falla "$nombre`: el programa no está abierto" }
    if ($p -and $exePrograma -and $p.Path -ne $exePrograma) { Falla "$nombre`: se abrió otro: $($p.Path) y no $exePrograma" }
    $reg = "$datos\registro\registro.log"
    Copy-Item $reg "$SAL\$nombre`_registro.log" -ErrorAction SilentlyContinue
    $err = Select-String -Path $reg -Pattern "Traceback|ERROR " -ErrorAction SilentlyContinue
    if (-not (Test-Path $reg)) { Falla "$nombre`: no hay registro en $datos" }
    elseif (-not $err) { Ok "$nombre`: registro sin errores" }
    else { Falla ("$nombre`: errores en el registro: " + (($err | Select-Object -First 2 | ForEach-Object { $_.Line }) -join " | ")) }
    if ($p) {                                                  # como la X: que se cierre solo y sin quedarse colgado
        $t = Get-Date
        $p.CloseMainWindow() | Out-Null
        if ($p.WaitForExit(30000)) { Ok ("$nombre`: al cerrarlo, termina ({0:N1} s)" -f ((Get-Date) - $t).TotalSeconds) }
        else { Nota "$nombre`: no se cerró en 30 s con «cerrar ventana» (un aviso abierto lo impide): lo termino" }
    }
    Start-Sleep 3
    $quedan = @(Get-Process TrailerAutomatico -ErrorAction SilentlyContinue | Where-Object { (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine -notmatch "actualizar_fondo" })
    if ($quedan) { Falla "$nombre`: al cerrarse dejó $($quedan.Count) proceso(s) suyos abiertos"; Foto "$nombre`_quedan"; $quedan | Stop-Process -Force; Start-Sleep 3 }
}

function Version-De($programa) { (Get-Content "$programa\_internal\version.txt" -Raw -ErrorAction SilentlyContinue ?? "").Trim() }

function Autoprueba($nombre, $exePrograma) {
    $env:TRAILER_SIN_MUSICA = "1"                              # (el instalador público no trae la música)
    $f = "$SAL\$nombre`_autoprueba.txt"
    Start-Process $exePrograma -ArgumentList "--tarea", "verificar", "`"$f`"" -Wait -NoNewWindow -ErrorAction SilentlyContinue
    Remove-Item Env:TRAILER_SIN_MUSICA
    $fin = Get-Content $f -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch '^PROGRESO' } | Select-Object -Last 1
    Ver ($fin -like "OK|*") "$nombre`: autoprueba: $fin"
}

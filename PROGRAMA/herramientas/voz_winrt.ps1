# Windows PowerShell 5.1: voz OneCore (es-MX) a WAV con SSML. Uso: voz_winrt.ps1 <salida.wav> <voz> <texto>
param([string]$Salida, [string]$Voz, [string]$Texto, [string]$Ritmo = "0.95", [string]$Tono = "+0%")
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$tipo) { $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -like "*$Voz*" -and $_.Language -like "es-*" } | Select-Object -First 1
if (-not $v) { [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ForEach-Object { "voz: " + $_.DisplayName + " " + $_.Language }; exit 1 }
$s.Voice = $v
$ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='$($v.Language)'><prosody rate='$Ritmo' pitch='$Tono'>$Texto</prosody></speak>"
$st = Esperar ($s.SynthesizeSsmlToStreamAsync($ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
$r = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
$n = Esperar ($r.LoadAsync([uint32]$st.Size)) ([uint32])
$b = New-Object byte[] $n; $r.ReadBytes($b)
[IO.File]::WriteAllBytes($Salida, $b)
"ok: $($v.DisplayName) -> $Salida ($n bytes)"

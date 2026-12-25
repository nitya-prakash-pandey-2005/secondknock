# A free draft of the narration with the offline voice of Windows, only to find the timing.
# powershell -NoProfile -ExecutionPolicy Bypass -File film/voice_draft.ps1
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$wait = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-For($operation, [type]$type) {
  $task = $wait.MakeGenericMethod($type).Invoke($null, @($operation)); $task.Wait(); $task.Result
}
$speaker = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$speaker.Voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -like '*Heera*' } | Select-Object -First 1
$script = Get-Content (Join-Path $PSScriptRoot 'script.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($line in $script.scenes.lines) {
  if ($line.clip -or $line.lang) { continue }
  $text = if ($line.tts) { $line.tts } else { $line.say }
  $stream = Wait-For ($speaker.SynthesizeTextToStreamAsync($text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
  $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
  $null = Wait-For ($reader.LoadAsync($stream.Size)) ([uint32])
  $bytes = New-Object byte[] $stream.Size
  $reader.ReadBytes($bytes)
  [IO.File]::WriteAllBytes((Join-Path $PSScriptRoot "build/voice/$($line.id).wav"), $bytes)
}

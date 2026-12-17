param([double]$TimeoutSeconds = 86400, [string]$AudioFile = '', [double]$ConfidenceThreshold = 0.35)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Speech
$recognizer = $null
try {
    $culture = [System.Globalization.CultureInfo]::GetCultureInfo('en-US')
    $recognizer = New-Object System.Speech.Recognition.SpeechRecognitionEngine($culture)
    $choices = New-Object System.Speech.Recognition.Choices
    $choices.Add([string[]]@('Jarvis', 'Hey Jarvis', 'Jar vis', 'Hey, Jarvis', 'Hi Jarvis', 'Hello Jarvis', 'OK Jarvis', 'Okay Jarvis', 'Javis', 'Hey Javis'))
    $builder = New-Object System.Speech.Recognition.GrammarBuilder
    $builder.Culture = $culture
    $builder.Append($choices)
    $grammar = New-Object System.Speech.Recognition.Grammar($builder)
    $recognizer.LoadGrammar($grammar)
    if ($AudioFile) { $recognizer.SetInputToWaveFile($AudioFile) }
    else { $recognizer.SetInputToDefaultAudioDevice() }
    Write-Output '{"kind":"state","state":"WakeListening"}'
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        $remaining = $TimeoutSeconds - $timer.Elapsed.TotalSeconds
        $result = $recognizer.Recognize([TimeSpan]::FromSeconds([Math]::Min(2, $remaining)))
        if ($null -ne $result -and $result.Confidence -ge $ConfidenceThreshold) {
            $normalized = $result.Text.Replace(',', '').ToLower().Trim()
            if ($normalized -in @('jarvis', 'hey jarvis', 'jar vis', 'hi jarvis', 'hello jarvis', 'ok jarvis', 'okay jarvis', 'javis', 'hey javis')) {
                Write-Output '{"kind":"wake"}'
                break
            }
        }
        if ($AudioFile -and $null -eq $result) { break }
    }
} finally {
    if ($null -ne $recognizer) { $recognizer.Dispose() }
}

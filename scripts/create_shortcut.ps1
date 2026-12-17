$root = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut("$desktop\Jarvis Reader.lnk")
$sc.TargetPath = Join-Path $root ".venv\Scripts\pythonw.exe"
$sc.Arguments = "`"$(Join-Path $root 'jarvis_reader.pyw')`""
$sc.WorkingDirectory = $root
$sc.IconLocation = "$(Join-Path $root 'ui\assets\jarvis.ico'),0"
$sc.Description = "Jarvis Reader - Boi den chu roi bam F9 hoac Ctrl+Alt+R de doc"
$sc.Save()
Write-Host "Created shortcut successfully: $desktop\Jarvis Reader.lnk"

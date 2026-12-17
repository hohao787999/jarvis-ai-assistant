$ErrorActionPreference = 'Stop'

$Root = $PSScriptRoot
Set-Location $Root
$BuildOutput = Join-Path $Root ('temp\package-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $BuildOutput | Out-Null

$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) {
    throw "Khong tim thay Python environment: $Python"
}

& $Python -m PyInstaller --version
if ($LASTEXITCODE -ne 0) { throw "PyInstaller is missing; install build dependencies first." }
& $Python -c "from ui.assets import build_assets; build_assets()"
if ($LASTEXITCODE -ne 0) { throw "Asset build failed." }
& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name Jarvis `
    --distpath $BuildOutput `
    --icon ui/assets/jarvis.ico `
    --add-data "config;config" `
    --add-data "voice/wake_listener.ps1;voice" `
    --add-data "tools/ocr_helper.ps1;tools" `
    --add-data "ui/assets;ui/assets" `
    --collect-submodules brain `
    --collect-submodules memory `
    --collect-submodules security `
    --collect-submodules tools `
    --collect-submodules ui `
    --collect-submodules voice `
    --collect-all faster_whisper `
    --collect-all ctranslate2 `
    --collect-all sounddevice `
    --collect-all soundfile `
    --collect-all pypdf `
    --collect-all mss `
    --collect-all httpx `
    --hidden-import paths `
    desktop.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$Package = Join-Path $BuildOutput 'Jarvis'
if (-not (Test-Path (Join-Path $Package 'Jarvis.exe'))) { throw 'Missing build executable.' }
New-Item -ItemType Directory -Force -Path (Join-Path $Package 'config') | Out-Null
Copy-Item 'config\settings.json' (Join-Path $Package 'config\settings.json')
& $Python -X utf8 -m scripts.verify_package (Join-Path $Package 'Jarvis.exe')
if ($LASTEXITCODE -ne 0) { throw 'Packaged worker/config smoke test failed; installer was not published.' }

Write-Host "Build xong: $Package\Jarvis.exe"

# Bien dich installer neu co Inno Setup
$Iscc = Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"
if (Test-Path $Iscc) {
    Write-Host "Dang bien dich bo cai dat bang Inno Setup..."
    & $Iscc "/DBuildOutput=$BuildOutput" "installer\Jarvis.iss"
    if ($LASTEXITCODE -ne 0) { throw "Installer build failed." }
    & $Python -m ui.updater --publish
    if ($LASTEXITCODE -ne 0) { throw "Release manifest failed." }
    Write-Host "Bo cai dat da duoc tao tai: $Root\release\Jarvis-Setup-1.0.2.exe"
}
else { throw "Inno Setup is missing; no installer was published." }

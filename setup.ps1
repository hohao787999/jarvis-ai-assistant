<#
.SYNOPSIS
    One-command setup script for Jarvis AI Desktop Assistant (Windows 10/11).
.DESCRIPTION
    Creates a Python virtual environment (.venv), installs dependencies from
    requirements.txt, initializes config/.env from config/.env.example, and
    verifies the installation.
#>
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
Set-Location $Root

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Jarvis AI Assistant - Windows Setup" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# 1. Locate Python 3.11+
$PyCmd = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    $PyCmd = "py"
    $PyArgs = @("-3")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $PyCmd = "python"
    $PyArgs = @()
} else {
    Write-Host "[ERROR] Python 3.11+ not found. Please install Python from https://www.python.org/downloads/" -ForegroundColor Red
    exit 1
}

$VerOut = & $PyCmd @PyArgs -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "[1/4] Found Python $VerOut" -ForegroundColor Green

# 2. Create virtual environment
$VenvDir = Join-Path $Root ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[2/4] Creating virtual environment at .venv..." -ForegroundColor Yellow
    & $PyCmd @PyArgs -m venv $VenvDir
} else {
    Write-Host "[2/4] Virtual environment .venv already exists." -ForegroundColor Green
}

# 3. Install Python dependencies
Write-Host "[3/4] Installing dependencies from requirements.txt..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $Root "requirements.txt")

# 4. Initialize config/.env if missing
$EnvFile = Join-Path $Root "config\.env"
$EnvExample = Join-Path $Root "config\.env.example"
if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "[4/4] Created config/.env from config/.env.example" -ForegroundColor Green
} else {
    Write-Host "[4/4] config/.env already configured." -ForegroundColor Green
}

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. (Cloud AI) Get a free Gemini API key at https://aistudio.google.com/apikey"
Write-Host "     and paste it into config\.env (or directly inside Jarvis Settings UI)."
Write-Host "  2. (Optional Offline AI) Install Ollama from https://ollama.com and run:"
Write-Host "     ollama pull qwen3:4b-q4_K_M"
Write-Host "  3. Launch Jarvis Desktop Dashboard:"
Write-Host "     .\.venv\Scripts\pythonw.exe desktop.py   (or double-click Jarvis.vbs)"
Write-Host "  4. Verify installation with automated tests:"
Write-Host "     .\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v"

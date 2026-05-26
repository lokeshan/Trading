<#
.SYNOPSIS
  One-shot Windows setup for the Trading Video Analysis Agent.

.DESCRIPTION
  Installs system dependencies (Python, ffmpeg, Tesseract + Hindi pack),
  creates a venv, installs Python packages, and runs the doctor.

  Re-running this script is safe — every step is idempotent.

.PARAMETER WithVision
  Also install / configure Ollama for local LLaVA vision analysis.
  Skip this if you don't have a decent GPU.
#>
[CmdletBinding()]
param(
    [switch]$WithVision
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
Set-Location $ProjectRoot

function Write-Section($msg) {
    Write-Host ""
    Write-Host "==[ $msg ]==" -ForegroundColor Cyan
}

function Test-CommandExists($name) {
    $null -ne (Get-Command $name -ErrorAction SilentlyContinue)
}

# ----- 1. winget -----
Write-Section "Checking winget"
if (-not (Test-CommandExists "winget")) {
    Write-Host "winget not found. Install 'App Installer' from the Microsoft Store, then re-run." -ForegroundColor Red
    exit 1
}
Write-Host "winget OK" -ForegroundColor Green

# ----- 2. Python 3.11 -----
Write-Section "Checking Python"
$pythonOk = $false
foreach ($cmd in @("python", "py -3.11", "py -3.12", "py -3.10")) {
    try {
        $out = Invoke-Expression "$cmd --version" 2>$null
        if ($out -match "Python 3\.(1[0-9]|[2-9][0-9])") {
            Write-Host "Found: $out (via '$cmd')" -ForegroundColor Green
            $script:PyCmd = $cmd
            $pythonOk = $true
            break
        }
    } catch {}
}
if (-not $pythonOk) {
    Write-Host "Installing Python 3.11..." -ForegroundColor Yellow
    winget install --id Python.Python.3.11 -e --accept-source-agreements --accept-package-agreements
    Write-Host "Python installed. You MUST open a new PowerShell window for PATH to refresh, then re-run setup.ps1." -ForegroundColor Yellow
    exit 0
}

# ----- 3. ffmpeg -----
Write-Section "Checking ffmpeg"
if (Test-CommandExists "ffmpeg") {
    Write-Host "ffmpeg OK ($(Get-Command ffmpeg | Select-Object -ExpandProperty Source))" -ForegroundColor Green
} else {
    Write-Host "Installing ffmpeg (Gyan.FFmpeg)..." -ForegroundColor Yellow
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
    Write-Host "ffmpeg installed. You may need to open a new shell for PATH to take effect." -ForegroundColor Yellow
}

# ----- 4. Tesseract + Hindi pack -----
Write-Section "Checking Tesseract"
if (Test-CommandExists "tesseract") {
    Write-Host "Tesseract OK ($(Get-Command tesseract | Select-Object -ExpandProperty Source))" -ForegroundColor Green
} else {
    Write-Host "Installing Tesseract (UB-Mannheim build)..." -ForegroundColor Yellow
    winget install --id UB-Mannheim.TesseractOCR -e --accept-source-agreements --accept-package-agreements
    # Ensure PATH for this session
    $tessDir = "C:\Program Files\Tesseract-OCR"
    if (Test-Path $tessDir) {
        $env:Path += ";$tessDir"
    }
}

# Ensure Hindi language pack
Write-Section "Verifying Hindi language pack"
$tessExe = (Get-Command tesseract -ErrorAction SilentlyContinue)
if ($tessExe) {
    $tessdataDir = Join-Path (Split-Path $tessExe.Source -Parent) "tessdata"
    $hinPack = Join-Path $tessdataDir "hin.traineddata"
    if (-not (Test-Path $hinPack)) {
        Write-Host "Downloading hin.traineddata..." -ForegroundColor Yellow
        $url = "https://github.com/tesseract-ocr/tessdata/raw/main/hin.traineddata"
        try {
            Invoke-WebRequest -Uri $url -OutFile $hinPack -UseBasicParsing
            Write-Host "Hindi pack installed at $hinPack" -ForegroundColor Green
        } catch {
            Write-Host "Failed to download Hindi pack: $_" -ForegroundColor Red
            Write-Host "Manually download from $url and drop it in $tessdataDir" -ForegroundColor Red
        }
    } else {
        Write-Host "Hindi pack already present at $hinPack" -ForegroundColor Green
    }
} else {
    Write-Host "Tesseract not on PATH this session. Open a new shell and re-run setup.ps1." -ForegroundColor Yellow
}

# ----- 5. Python venv + packages -----
Write-Section "Creating Python venv"
$venv = Join-Path $ProjectRoot ".venv"
if (-not (Test-Path $venv)) {
    Invoke-Expression "$script:PyCmd -m venv `"$venv`""
    Write-Host "venv created at $venv" -ForegroundColor Green
} else {
    Write-Host "venv already exists" -ForegroundColor Green
}

$venvPy = Join-Path $venv "Scripts\python.exe"
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r (Join-Path $ProjectRoot "requirements.txt")

# ----- 6. .env -----
Write-Section "Bootstrapping .env"
$envFile = Join-Path $ProjectRoot ".env"
$envExample = Join-Path $ProjectRoot ".env.example"
if (-not (Test-Path $envFile) -and (Test-Path $envExample)) {
    Copy-Item $envExample $envFile
    Write-Host ".env created from .env.example" -ForegroundColor Green
}

# ----- 7. Optional: Ollama for vision -----
if ($WithVision) {
    Write-Section "Setting up Ollama (optional vision)"
    if (-not (Test-CommandExists "ollama")) {
        Write-Host "Installing Ollama..." -ForegroundColor Yellow
        winget install --id Ollama.Ollama -e --accept-source-agreements --accept-package-agreements
    }
    Write-Host "Pulling llava:7b (this is ~4.5GB)..." -ForegroundColor Yellow
    ollama pull llava:7b
    Write-Host "Edit config.yaml and set vision.enabled: true to use it." -ForegroundColor Yellow
}

# ----- 8. Run doctor -----
Write-Section "Running doctor"
& $venvPy -m trading_agent doctor

Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Drop your videos into:  $ProjectRoot\videos\"
Write-Host "  2. Activate the venv:      .\.venv\Scripts\Activate.ps1"
Write-Host "  3. Run the pipeline:       python -m trading_agent run"
Write-Host ""

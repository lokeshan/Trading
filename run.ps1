<#
.SYNOPSIS
  Convenience runner: activates the venv and runs the agent CLI.

.EXAMPLE
  .\run.ps1 doctor
  .\run.ps1 list
  .\run.ps1 run
  .\run.ps1 run --only myvideo.mp4
#>
$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$venvPy = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPy)) {
    Write-Host "venv not found. Run setup.ps1 first." -ForegroundColor Red
    exit 1
}

& $venvPy -m trading_agent @args

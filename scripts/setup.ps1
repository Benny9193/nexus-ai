# Creates .venv (Python 3.12) and installs Nexus with dev tools. No elevation, no policy changes.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

if (Get-Command uv -ErrorAction SilentlyContinue) {
    uv venv --python 3.12 .venv
    uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
} else {
    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
}
Write-Host "Done. Start the app with Start-Nexus.bat or scripts\run-dev.ps1"

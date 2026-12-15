# Creates .venv (Python 3.12) and installs Nexus with dev tools. No elevation, no policy changes.
# Safe to rerun. Rerun it after moving or renaming the repository folder: the editable install
# records absolute paths, and `nexus_desktop` stops importing until it is reinstalled.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$py = '.\.venv\Scripts\python.exe'

if (Get-Command uv -ErrorAction SilentlyContinue) {
    if (-not (Test-Path $py)) { uv venv --python 3.12 .venv }
    uv pip install --python $py -e ".[dev]"
} else {
    if (-not (Test-Path $py)) { py -3.12 -m venv .venv }
    & $py -m pip install -e ".[dev]"
}
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Write-Host "Done. Start the app with Start-Nexus.bat or scripts\run-dev.ps1"

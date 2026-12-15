# Runs the desktop app (default) or the loopback coordinator API (-Api) from the project venv.
param([switch]$Api)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

if ($Api) {
    .\.venv\Scripts\python.exe -m nexus.api.server
} else {
    .\.venv\Scripts\python.exe -m nexus_desktop
}

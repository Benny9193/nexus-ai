# Lint, type-check and test. Exits non-zero on the first failure.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$py = '.\.venv\Scripts\python.exe'

& $py -m ruff check .
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m ruff format --check .
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m mypy
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m pytest
exit $LASTEXITCODE

# Run from any directory; installs only into the dedicated external venv.
$ErrorActionPreference = 'Stop'
$aiRoot = Split-Path $PSScriptRoot -Parent
$basePython = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
$venvRoot = Join-Path $env:LOCALAPPDATA 'Fahmak\venvs\ai'
$aiPython = Join-Path $venvRoot 'Scripts\python.exe'
function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $Executable (exit $LASTEXITCODE)" }
}
if (-not (Test-Path $basePython)) { throw 'Install official Python 3.11 per user first.' }
if (-not (Test-Path $aiPython)) {
    Invoke-Checked $basePython @('-m', 'venv', $venvRoot)
}
Invoke-Checked $aiPython @('-m', 'pip', 'install', '--upgrade', 'pip', 'setuptools', 'wheel', '--index-url', 'https://pypi.org/simple')
Invoke-Checked $aiPython @('-m', 'pip', 'install', 'torch>=2.6,<3', '--index-url', 'https://download.pytorch.org/whl/cpu')
Invoke-Checked $aiPython @('-m', 'pip', 'install', '-r', (Join-Path $aiRoot 'requirements.txt'), '--index-url', 'https://pypi.org/simple')
Invoke-Checked $aiPython @('-m', 'ipykernel', 'install', '--user', '--name', 'fahmak-ai', '--display-name', 'Fahmak AI (Python 3.11)')
Invoke-Checked $aiPython @('-m', 'pip', 'check')
Invoke-Checked $aiPython @((Join-Path $PSScriptRoot 'check_environment.py'))

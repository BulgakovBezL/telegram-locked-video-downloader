$ErrorActionPreference = 'Stop'

# Запуск GUI на Windows из venv в корне проекта.
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$srcRoot = Split-Path -Parent $scriptDir
$projectRoot = Split-Path -Parent $srcRoot

$pythonw = Join-Path $projectRoot 'venv\Scripts\pythonw.exe'
if (-not (Test-Path $pythonw)) {
  $pythonw = 'pythonw'
}

& $pythonw (Join-Path $srcRoot 'app.py') @args

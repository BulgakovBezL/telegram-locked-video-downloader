$ErrorActionPreference = 'Stop'

$buildScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$srcRoot = Split-Path -Parent $buildScriptDir
$projectRoot = Split-Path -Parent $srcRoot
Set-Location $srcRoot

$existingPythonPath = [Environment]::GetEnvironmentVariable('PYTHONPATH', 'Process')
if ($existingPythonPath) {
  $env:PYTHONPATH = "$srcRoot;$existingPythonPath"
}
else {
  $env:PYTHONPATH = $srcRoot
}

$python = Join-Path $projectRoot 'venv\Scripts\python.exe'
$pythonModuleRunner = Join-Path $srcRoot 'run_with_platform_workaround.py'
$pyinstaller = Join-Path $projectRoot 'venv\Scripts\pyinstaller.exe'
$distDir = Join-Path $projectRoot 'dist'
$buildDir = Join-Path $projectRoot 'build'
$legacyDistDir = Join-Path $distDir 'tg-downloader'

function Copy-IfMissing {
  param(
    [Parameter(Mandatory = $true)]
    [string] $Source,
    [Parameter(Mandatory = $true)]
    [string] $Destination
  )

  if ((Test-Path $Source) -and -not (Test-Path $Destination)) {
    Copy-Item $Source $Destination -Force
  }
}

function Invoke-PythonModuleWithWorkaround {
  param(
    [Parameter(Mandatory = $true)]
    [string] $ModuleName,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $ModuleArguments
  )

  & $python $pythonModuleRunner $ModuleName @ModuleArguments
}

if (-not (Test-Path $pyinstaller)) {
  Invoke-PythonModuleWithWorkaround pip install pyinstaller
}

Remove-Item $buildDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $distDir -Force | Out-Null

Remove-Item (Join-Path $distDir 'tg-downloader.exe') -Force -ErrorAction SilentlyContinue

# Legacy onedir output from older builds. Best-effort cleanup only.
Remove-Item $legacyDistDir -Recurse -Force -ErrorAction SilentlyContinue

Invoke-PythonModuleWithWorkaround PyInstaller.__main__ `
  --noconfirm `
  --clean `
  --windowed `
  --onefile `
  --distpath $distDir `
  --workpath (Join-Path $buildDir 'work') `
  --specpath $buildDir `
  --name tg-downloader `
  --paths $srcRoot `
  --hidden-import windows.platform_support `
  --hidden-import ubuntu.platform_support `
  --add-data "$srcRoot\\tg-downloader.html;." `
  --add-data "$srcRoot\\assets;assets" `
  (Join-Path $srcRoot 'app.py')

$distEnv = Join-Path $distDir '.env'
$distEnvExample = Join-Path $distDir '.env.example'

if (-not (Test-Path $distEnv)) {
  if (Test-Path (Join-Path $projectRoot '.env')) {
    Copy-Item (Join-Path $projectRoot '.env') $distEnv -Force
  }
  elseif (-not (Test-Path $distEnvExample)) {
    Copy-IfMissing (Join-Path $projectRoot '.env.example') $distEnvExample
  }
}

Copy-IfMissing (Join-Path $projectRoot 'settings.json') (Join-Path $distDir 'settings.json')

Get-ChildItem -Path $projectRoot -Filter '*.session' | ForEach-Object {
  Copy-IfMissing $_.FullName (Join-Path $distDir $_.Name)
}

Remove-Item $buildDir -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "Done: $distDir"

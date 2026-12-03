param([switch]$Adapters)
$ErrorActionPreference = 'Stop'
$repo = $PSScriptRoot
$runtime = Join-Path $env:USERPROFILE '.ai-bridge-manager\source-runtime'
$python = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
& $python -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12 or newer is required"; import tkinter'
if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12+ with Tcl/Tk support first.' }
& $python -m venv $runtime
if ($LASTEXITCODE -ne 0) { throw 'Could not create the private Python environment.' }
$requirements = if ($Adapters) { 'requirements-adapters.txt' } else { 'requirements.txt' }
& (Join-Path $runtime 'Scripts\python.exe') -m pip install -r (Join-Path $repo $requirements)
if ($LASTEXITCODE -ne 0) { throw 'Could not install the project dependencies.' }
Write-Output 'Setup complete. Open Start.cmd to launch AI Bridge Manager.'

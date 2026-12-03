@echo off
cd /d "%~dp0"
set "BRIDGE_PYTHON=%USERPROFILE%\.ai-bridge-manager\source-runtime\Scripts\pythonw.exe"
if not exist "%BRIDGE_PYTHON%" (
    echo Run Setup.ps1 first. See README.md for setup instructions.
    pause
    exit /b 1
)
set "PYTHONDONTWRITEBYTECODE=1"
start "" "%BRIDGE_PYTHON%" "%~dp0manager.pyw"

@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo [ERROR] Runtime environment .venv was not found. Please run install.bat first.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "app.py"

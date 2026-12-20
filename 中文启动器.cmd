@echo off
cd /d "%~dp0"
if exist "ApotheosisLauncher.exe" (
    start "" "ApotheosisLauncher.exe"
    exit /b
)
start "" pythonw.exe -X utf8 "app\launcher.pyw"

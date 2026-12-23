@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
title Apotheosis - Setup
if not exist "program\runtime\python.exe" goto incomplete
if not exist "program\app\installer.py" goto incomplete
set "OPENBLAS_NUM_THREADS=1"
"program\runtime\python.exe" -X utf8 -u "program\app\installer.py" %*
if errorlevel 1 goto failed
if /i "%~1"=="--check" exit /b 0
start "" "program\ApotheosisLauncher.exe"
if errorlevel 1 goto failed
exit /b 0
:incomplete
echo Please extract the entire ZIP before running this file.
:failed
if /i "%~1"=="--check" exit /b 1
pause
exit /b 1

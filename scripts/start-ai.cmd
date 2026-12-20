@echo off
setlocal
pushd "%~dp0..\Apotheosis" || exit /b 1
set "PATH=%~dp0..\.tools\bin;%PATH%"
set "PYTHONUTF8=1"
set "OPENBLAS_NUM_THREADS=1"
set "PY=.venv\Scripts\python.exe"
"%PY%" -X utf8 -u ..\app\run_ai.py %*
if errorlevel 1 goto failed
popd
exit /b 0
:failed
popd
pause
exit /b 1

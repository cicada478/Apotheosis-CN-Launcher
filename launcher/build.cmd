@echo off
setlocal
cd /d "%~dp0"
if exist "..\.tools\cargo" set "CARGO_HOME=%CD%\..\.tools\cargo"
if exist "..\.tools\rustup" set "RUSTUP_HOME=%CD%\..\.tools\rustup"
if defined RUSTUP_HOME set "PATH=%RUSTUP_HOME%\toolchains\stable-x86_64-pc-windows-msvc\bin;%PATH%"
cargo build --locked || exit /b 1
copy /y target\debug\apotheosis.exe ..\ApotheosisLauncher.exe || exit /b 1

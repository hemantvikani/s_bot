@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "PROJECT_ROOT=%~dp0.."
set "SOURCE=%PROJECT_ROOT%\backend\app_copy"
set "DESTINATION=%PROJECT_ROOT%\backend\app"

if not exist "%SOURCE%" (
    echo ERROR: backend\app_copy was not found.
    exit /b 1
)
if exist "%DESTINATION%" (
    echo ERROR: backend\app already exists.
    echo Rename or remove it before restoring app_copy.
    exit /b 1
)

for /r "%SOURCE%" %%F in (*.txt) do (
    set "RELATIVE=%%F"
    set "RELATIVE=!RELATIVE:%SOURCE%=!"
    set "TARGET=%DESTINATION%!RELATIVE!"
    set "TARGET=!TARGET:.txt=.py!"
    for %%D in ("!TARGET!") do if not exist "%%~dpD" mkdir "%%~dpD"
    copy /b "%%F" "!TARGET!" >nul
)

echo Restored backend\app from backend\app_copy.
exit /b 0
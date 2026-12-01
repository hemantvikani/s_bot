@echo off
setlocal

if "%~1"=="" (
    echo Usage: %~nx0 ^<bundle-path^> [project-path]
    echo Example: %~nx0 D:\offline-bundle C:\Apps\SPSD_Bot
    exit /b 1
)

set "BUNDLE_PATH=%~f1"
if "%~2"=="" (
    set "PROJECT_PATH=%CD%"
) else (
    set "PROJECT_PATH=%~f2"
)

if not exist "%BUNDLE_PATH%\MANIFEST.json" (
    echo ERROR: MANIFEST.json was not found in "%BUNDLE_PATH%".
    exit /b 1
)
where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python is not installed or is not on PATH.
    exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
    echo ERROR: Node.js/npm is not installed or is not on PATH.
    exit /b 1
)

if not exist "%PROJECT_PATH%\backend" (
    echo ERROR: Backend directory was not found in "%PROJECT_PATH%".
    exit /b 1
)

set "VENV_PATH=%PROJECT_PATH%\backend\.venv"
set "PYTHON_CMD=python"
where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python is not installed or is not on PATH.
    exit /b 1
)

if not exist "%VENV_PATH%\Scripts\python.exe" (
    echo Creating backend virtual environment using the active Python on PATH...
    "%PYTHON_CMD%" -m venv "%VENV_PATH%"
    if errorlevel 1 exit /b 1
) else (
    echo Validating backend virtual environment...
    "%VENV_PATH%\Scripts\python.exe" -c "import sys; print(sys.executable)" >nul 2>nul
    if errorlevel 1 (
        echo Recreating backend virtual environment because it points to a missing Python install...
        rmdir /s /q "%VENV_PATH%"
        "%PYTHON_CMD%" -m venv "%VENV_PATH%"
        if errorlevel 1 exit /b 1
    )
)

echo Installing backend packages from local wheels...
"%VENV_PATH%\Scripts\python.exe" -m pip install --no-index --find-links "%BUNDLE_PATH%\backend\wheels" -r "%BUNDLE_PATH%\backend\requirements.txt"
if errorlevel 1 exit /b 1

echo Installing frontend packages from local npm cache...
call npm ci --prefix "%PROJECT_PATH%\frontend" --offline --cache "%BUNDLE_PATH%\frontend\npm-cache"
if errorlevel 1 exit /b 1

echo.
echo Offline installation completed successfully.
echo Start services with:
echo   "%PROJECT_PATH%\scripts\start-chroma.cmd"
echo   "%PROJECT_PATH%\scripts\start-backend.cmd"
echo   "%PROJECT_PATH%\scripts\start-frontend.cmd"
exit /b 0
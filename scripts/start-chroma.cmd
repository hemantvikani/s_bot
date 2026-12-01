@echo off
setlocal
set "PROJECT_ROOT=%~dp0.."
set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "CHROMA_PERSIST_DIRECTORY=%BACKEND_DIR%\chroma"

if exist "%BACKEND_DIR%\.venv\Scripts\python.exe" (
    set "PYTHON_CMD=%BACKEND_DIR%\.venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_CMD=python"
    ) else (
        echo ERROR: Python is not installed or is not on PATH. Run install-offline-bundle.cmd first.
        exit /b 1
    )
)

pushd "%BACKEND_DIR%"
set ANONYMIZED_TELEMETRY=False
set "CHROMA_PORT=8010"
echo Starting ChromaDB at http://127.0.0.1:8010 ...
call "%PYTHON_CMD%" -m uvicorn chromadb.app:app --host 127.0.0.1 --port 8010
popd
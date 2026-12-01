@echo off
setlocal
set "PROJECT_ROOT=%~dp0.."
set "BACKEND_DIR=%PROJECT_ROOT%\backend"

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
set "CHROMA_HOST=127.0.0.1"
set "CHROMA_PORT=8010"
set "LLM_MODEL=ollama-llama31-8b"
set "CSV_PATH=./data/BMC_Last_4months_data_along_with_faq.csv"
set "EMBEDDING_MODEL_NAME=granite-embedding:278m"
set "OLLAMA_BASE_URL=http://localhost:11434"
echo Starting backend at http://127.0.0.1:8001 ...
call "%PYTHON_CMD%" -m uvicorn app.main:app --host 127.0.0.1 --port 8001
popd
@echo off
setlocal
set "PROJECT_ROOT=%~dp0.."
pushd "%PROJECT_ROOT%\frontend"
if not exist "node_modules" (
    echo ERROR: Frontend packages are not installed. Run install-offline-bundle.cmd first.
    popd
    exit /b 1
)

echo Starting frontend at http://0.0.0.0:5173 ...
call npm run dev -- --host 0.0.0.0
popd
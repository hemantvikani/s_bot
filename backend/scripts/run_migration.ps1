# Run migration helper to ensure `must_change_password` column exists
Set-StrictMode -Version Latest
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $scriptDir
try {
    Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force
    if (Test-Path .\.venv\Scripts\Activate.ps1) {
        & .\.venv\Scripts\Activate.ps1
    }
    $env:PYTHONPATH = (Get-Location).Path
    python scripts/ensure_must_change_column.py
} finally {
    Pop-Location
}

Write-Host "Migration helper complete."

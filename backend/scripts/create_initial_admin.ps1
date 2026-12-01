# Convenience script to create an initial admin user.
# Usage (from repo root):
#   powershell -ExecutionPolicy RemoteSigned -File .\backend\scripts\create_initial_admin.ps1 -Username admin1 -Email admin1@example.com -FullName "Admin One" -DateOfBirth 1990-01-01 -Password TempPass123
param(
    [string]$Username = "admin",
    [string]$Email = "admin@example.com",
    [string]$FullName = "Administrator",
    [string]$DateOfBirth = "1990-01-01",
    [string]$Password = "TempPass123",
    [string]$ApiHost = "http://localhost:8001"
)

Set-StrictMode -Version Latest
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Resolve-Path (Join-Path $scriptDir "..\..")
$backendDir = Join-Path $repoRoot "backend"
$envPath = Join-Path $repoRoot ".env"

function Ensure-EnvFile {
    if (-not (Test-Path $envPath)) {
        Set-Content -Path $envPath -Value "# Environment variables for SPSD_Bot`n"
    }
}

function Get-Or-Create-AdminKey {
    Ensure-EnvFile
    $envTxt = Get-Content $envPath -Raw
    $adminKey = $null
    if ($envTxt -match 'ADMIN_API_KEY=(.+)') { $adminKey = $Matches[1].Trim() }
    if (-not $adminKey) {
        $bytes = New-Object byte[] 24
        (New-Object System.Security.Cryptography.RNGCryptoServiceProvider).GetBytes($bytes)
        $adminKey = [Convert]::ToBase64String($bytes)
        Add-Content -Path $envPath -Value "ADMIN_API_KEY=$adminKey"
        Write-Host "Generated ADMIN_API_KEY and stored in $envPath"
    } else {
        Write-Host "Using existing ADMIN_API_KEY from $envPath"
    }
    return $adminKey
}

function Run-MigrationHelper {
    Push-Location $backendDir
    try {
        if (Test-Path .\.venv\Scripts\Activate.ps1) { & .\.venv\Scripts\Activate.ps1 }
        Write-Host "Running migration helper..."
        python scripts/ensure_must_change_column.py
    } finally {
        Pop-Location
    }
}

function Wait-For-Backend {
    param([int]$Retries = 6, [int]$DelaySeconds = 2)
    for ($i = 0; $i -lt $Retries; $i++) {
        try {
            $resp = Invoke-RestMethod -Uri "$ApiHost/api/health" -Method Get -TimeoutSec 5 -ErrorAction Stop
            return $true
        } catch {
            Start-Sleep -Seconds $DelaySeconds
        }
    }
    return $false
}

function Create-User($adminKey) {
    $body = @{ username = $Username; email = $Email; full_name = $FullName; date_of_birth = $DateOfBirth; password = $Password } | ConvertTo-Json
    $uri = "$ApiHost/api/admin/users"
    Write-Host "Creating user $Username..."
    $resp = Invoke-RestMethod -Uri $uri -Method Post -Headers @{ 'X-Admin-Key' = $adminKey; 'Content-Type'='application/json' } -Body $body -ErrorAction Stop
    return $resp
}

function Promote-User($adminKey) {
    $body = @{ new_password = $Password; must_change_password = $false; is_admin = $true } | ConvertTo-Json
    $uri = "$ApiHost/api/admin/users/$Username/password"
    Write-Host "Promoting user $Username to admin..."
    $resp = Invoke-RestMethod -Uri $uri -Method Post -Headers @{ 'X-Admin-Key' = $adminKey; 'Content-Type'='application/json' } -Body $body -ErrorAction Stop
    return $resp
}

try {
    $adminKey = Get-Or-Create-AdminKey
    Run-MigrationHelper
    if (-not (Wait-For-Backend -Retries 6 -DelaySeconds 2)) {
        Write-Error "Backend at $ApiHost did not respond. Start the backend (uvicorn) and rerun this script."
        exit 1
    }

    # Try creating the user with a few retries. If we get HTTP 401, likely the running backend
    # hasn't loaded the new ADMIN_API_KEY from the updated .env. In that case, instruct the
    # operator to restart the backend and exit.
    $maxAttempts = 3
    $created = $null
    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        try {
            $created = Create-User $adminKey
            Write-Host "User created: $($created.username)"
            break
        } catch [System.Net.WebException] {
            try {
                $status = [int]$_.Exception.Response.StatusCode
            } catch {
                $status = -1
            }
            if ($status -eq 401) {
                Write-Error "Admin API rejected the key (HTTP 401). This usually means the running backend hasn't loaded the new ADMIN_API_KEY from $envPath.`nRestart the backend (uvicorn) so it reads the updated .env, then rerun this script."
                exit 1
            }
            Write-Warning "Attempt ${attempt}: HTTP error ${status} while creating user. Retrying..."
            Start-Sleep -Seconds 2
        } catch {
            Write-Warning "Attempt ${attempt}: Error creating user: $($_.Exception.Message). Retrying..."
            Start-Sleep -Seconds 2
        }
    }
    if (-not $created) {
        Write-Error "Failed to create user after $maxAttempts attempts."
        exit 1
    }

    # Now promote the user (set password + is_admin)
    $promoted = $null
    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        try {
            $promoted = Promote-User $adminKey
            Write-Host "User promoted to admin."
            break
        } catch [System.Net.WebException] {
            try {
                $status = [int]$_.Exception.Response.StatusCode
            } catch {
                $status = -1
            }
            if ($status -eq 401) {
                Write-Error "Admin API rejected the key (HTTP 401) during promotion. Restart the backend so it reads the updated .env, then rerun this script."
                exit 1
            }
            Write-Warning "Attempt ${attempt}: HTTP error ${status} while promoting user. Retrying..."
            Start-Sleep -Seconds 2
        } catch {
            Write-Warning "Attempt ${attempt}: Error promoting user: $($_.Exception.Message). Retrying..."
            Start-Sleep -Seconds 2
        }
    }
    if (-not $promoted) {
        Write-Error "Failed to promote user after $maxAttempts attempts."
        exit 1
    }
    Write-Host "Credentials: username=$Username  password=$Password"
    Write-Host "You can now login at http://localhost:5173 (frontend) or via API."
} catch {
    Write-Error "Failed: $($_.Exception.Message)"
    exit 1
}

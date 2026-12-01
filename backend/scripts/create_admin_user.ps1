# Create an admin-created user via the admin API using the ADMIN_API_KEY from .env
param(
    [Parameter(Mandatory=$true)] [string]$Username,
    [Parameter(Mandatory=$true)] [string]$Email,
    [Parameter(Mandatory=$true)] [string]$FullName,
    [Parameter(Mandatory=$true)] [string]$DateOfBirth,
    [Parameter(Mandatory=$true)] [string]$Password
)

Set-StrictMode -Version Latest
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Resolve-Path (Join-Path $scriptDir "..\..")
$envPath = Join-Path $repoRoot ".env"
if (-not (Test-Path $envPath)) { Write-Error ".env not found in repo root"; exit 1 }
$envTxt = Get-Content $envPath -Raw
$adminKey = ''
if ($envTxt -match 'ADMIN_API_KEY=(.+)') { $adminKey = $Matches[1].Trim() }
if (-not $adminKey) { $adminKey = Read-Host 'ADMIN_API_KEY not found in .env. Enter admin key' }

$body = @{
    username = $Username
    email = $Email
    full_name = $FullName
    date_of_birth = $DateOfBirth
    password = $Password
} | ConvertTo-Json

Invoke-RestMethod -Uri 'http://localhost:8001/api/admin/users' -Method Post -Headers @{ 'X-Admin-Key' = $adminKey; 'Content-Type'='application/json' } -Body $body

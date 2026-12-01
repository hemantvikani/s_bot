# Create or update ADMIN_API_KEY in the repository .env (workspace root)
param(
    [string]$Key = ''
)

Set-StrictMode -Version Latest
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Resolve-Path (Join-Path $scriptDir "..\..")
$envPath = Join-Path $repoRoot ".env"
if (-not (Test-Path $envPath)) {
    Set-Content -Path $envPath -Value "# Environment variables for SPSD_Bot`n"
}

if (-not $Key) {
    $bytes = New-Object byte[] 24
    (New-Object System.Security.Cryptography.RNGCryptoServiceProvider).GetBytes($bytes)
    $Key = [Convert]::ToBase64String($bytes)
}

$lines = @()
try { $lines = Get-Content $envPath -ErrorAction Stop } catch { $lines = @() }
$found = $false
for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i].TrimStart().StartsWith('ADMIN_API_KEY=')) {
        $lines[$i] = "ADMIN_API_KEY=$Key"
        $found = $true
        break
    }
}
if (-not $found) { $lines += "ADMIN_API_KEY=$Key" }
Set-Content -Path $envPath -Value $lines
Write-Host "ADMIN_API_KEY set in $envPath"
if ($Key) { Write-Host "Value: $Key" } else { Write-Host "Value: (empty)" }

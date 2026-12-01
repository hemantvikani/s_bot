param(
    [string]$OutputPath = (Join-Path (Get-Location) "offline-bundle"),
    [ValidateSet("3.10", "3.11", "3.12", "3.13")]
    [string]$PythonVersion = "3.11",
    [string]$Platform = "win_amd64"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$OutputPath = [IO.Path]::GetFullPath($OutputPath)
$PythonDigits = $PythonVersion.Replace(".", "")
$Abi = "cp$PythonDigits"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python is required on the online machine."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js/npm is required on the online machine."
}

if (Test-Path $OutputPath) {
    Remove-Item $OutputPath -Recurse -Force
}
New-Item -ItemType Directory -Path (Join-Path $OutputPath "backend\wheels") -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $OutputPath "frontend\npm-cache") -Force | Out-Null

$Requirements = Join-Path $ProjectRoot "backend\requirements.txt"
$WheelPath = Join-Path $OutputPath "backend\wheels"

Write-Host "Downloading Python wheels for CPython $PythonVersion ($Platform)..."
python -m pip download `
    --only-binary=:all: `
    --dest $WheelPath `
    --python-version $PythonDigits `
    --platform $Platform `
    --implementation cp `
    --abi $Abi `
    --extra-index-url https://download.pytorch.org/whl/cpu `
    --requirement $Requirements

Copy-Item $Requirements (Join-Path $OutputPath "backend\requirements.txt")

$FrontendBundle = Join-Path $OutputPath "frontend"
Copy-Item (Join-Path $ProjectRoot "frontend\package.json") $FrontendBundle
Copy-Item (Join-Path $ProjectRoot "frontend\package-lock.json") $FrontendBundle

Write-Host "Caching frontend npm packages..."
npm ci --prefix $FrontendBundle --cache (Join-Path $FrontendBundle "npm-cache") --prefer-offline
Remove-Item (Join-Path $FrontendBundle "node_modules") -Recurse -Force

$Manifest = @{
    created_utc = [DateTime]::UtcNow.ToString("o")
    python_version = $PythonVersion
    python_platform = $Platform
    python_abi = $Abi
    frontend_lockfile = "frontend/package-lock.json"
    backend_wheel_count = (Get-ChildItem $WheelPath -Filter "*.whl").Count
} | ConvertTo-Json
Set-Content (Join-Path $OutputPath "MANIFEST.json") $Manifest

Write-Host "Offline bundle created at $OutputPath"
Write-Host "Copy this folder and the project source to the restricted machine."
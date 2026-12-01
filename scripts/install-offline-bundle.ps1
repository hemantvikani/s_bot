param(
    [Parameter(Mandatory = $true)]
    [string]$BundlePath,
    [string]$ProjectPath = (Get-Location).Path
)

$ErrorActionPreference = "Stop"
$BundlePath = (Resolve-Path $BundlePath).Path
$ProjectPath = (Resolve-Path $ProjectPath).Path
$ManifestPath = Join-Path $BundlePath "MANIFEST.json"

if (-not (Test-Path $ManifestPath)) {
    throw "MANIFEST.json was not found in $BundlePath."
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python must be installed on the restricted machine."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js/npm must be installed on the restricted machine."
}

$Manifest = Get-Content $ManifestPath -Raw | ConvertFrom-Json
$VenvPath = Join-Path $ProjectPath "backend\.venv"
$WheelPath = Join-Path $BundlePath "backend\wheels"

if (-not (Test-Path $VenvPath)) {
    python -m venv $VenvPath
}

$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
Write-Host "Installing backend wheels offline..."
& $VenvPython -m pip install --no-index --find-links $WheelPath -r (Join-Path $BundlePath "backend\requirements.txt")

Write-Host "Installing frontend packages offline..."
$FrontendPath = Join-Path $ProjectPath "frontend"
$NpmCache = Join-Path $BundlePath "frontend\npm-cache"
npm ci --prefix $FrontendPath --offline --cache $NpmCache

Write-Host "Offline installation complete."
Write-Host "Python target in bundle: $($Manifest.python_version) / $($Manifest.python_platform)"
Write-Host "Start backend with: .\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8001"
Write-Host "Start frontend with: cd frontend; npm run dev"
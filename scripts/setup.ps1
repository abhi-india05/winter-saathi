$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $RootDir

Write-Host "==> Setting up Winter Saathi workspace at $RootDir"

if (-not (Test-Path "backend\.env") -and (Test-Path "backend\.env.example")) {
    Copy-Item "backend\.env.example" "backend\.env"
    Write-Host "Created backend\.env from backend\.env.example"
}

if (-not (Test-Path "frontend\.env") -and (Test-Path "frontend\.env.example")) {
    Copy-Item "frontend\.env.example" "frontend\.env"
    Write-Host "Created frontend\.env from frontend\.env.example"
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.12 is required and was not found on PATH."
}

Write-Host "==> Creating Python virtual environment (.venv) and installing backend dependencies"
python -m venv .venv
if ($LASTEXITCODE -ne 0) { throw "Failed to create virtual environment." }

& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Failed to upgrade pip." }

& ".\.venv\Scripts\pip.exe" install -r backend\requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Failed to install backend dependencies." }

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js / npm (Node 20+) is required and was not found on PATH."
}

Write-Host "==> Installing frontend dependencies inside frontend/ (aligned with Amplify appRoot: frontend)"
if (Test-Path "frontend\package-lock.json") {
    npm --prefix frontend ci
} else {
    npm --prefix frontend install
}
if ($LASTEXITCODE -ne 0) { throw "Failed to install frontend dependencies." }

Write-Host "==> Seeding local mock database with synthetic Kamala Devi history"
$env:AWS_MODE = "mock"
& ".\.venv\Scripts\python.exe" backend\seed\seed.py --reset
if ($LASTEXITCODE -ne 0) { throw "Failed to seed local database." }

Write-Host "Setup complete."

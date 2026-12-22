# Start chess_training with one double-click (a desktop shortcut points here).
#
#   1. Starts Docker Desktop if it isn't running, and waits for it.
#   2. Starts the database (docker compose) and waits until it is healthy.
#   3. Starts the app server, then opens http://localhost:8000 in the default browser.
#
# Close this window (or press Ctrl+C) to stop the app. The database keeps running; stop it with
# `docker compose down`. If the app is already running, the script only opens the browser.
#
# Run by hand: powershell -NoProfile -File scripts\run_app.ps1

param(
    [int]$Port = 8000,
    [int]$DockerTimeoutSeconds = 180
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Host.UI.RawUI.WindowTitle = "chess_training (close this window to stop the app)"
$Url = "http://localhost:$Port"
# Checks use 127.0.0.1: uvicorn listens on IPv4 only, and "localhost" can resolve to IPv6 first.
$CheckUrl = "http://127.0.0.1:$Port/"

function Stop-WithMessage([string]$Message) {
    Write-Host ""
    Write-Host $Message -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}

function Test-App {
    try {
        Invoke-WebRequest -Uri $CheckUrl -UseBasicParsing -TimeoutSec 3 | Out-Null
        return $true
    } catch {
        return $false
    }
}

function Test-Docker {
    # Via cmd: in Windows PowerShell 5.1, a native command's stderr becomes a terminating error
    # under $ErrorActionPreference = "Stop", so "Docker isn't running" would end the script.
    cmd /c "docker info >nul 2>&1"
    return $LASTEXITCODE -eq 0
}

if (Test-App) {
    Write-Host "The app is already running. Opening $Url"
    Start-Process $Url
    exit 0
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Stop-WithMessage "uv is not installed or not on PATH. Install it from https://docs.astral.sh/uv/"
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-WithMessage "Docker is not installed or not on PATH. Install Docker Desktop."
}

# 1. Docker Desktop
if (-not (Test-Docker)) {
    $desktop = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $desktop)) { Stop-WithMessage "Docker Desktop not found at $desktop" }
    Write-Host "Starting Docker Desktop..."
    Start-Process $desktop
    $waited = 0
    while (-not (Test-Docker)) {
        if ($waited -ge $DockerTimeoutSeconds) {
            Stop-WithMessage ("Docker didn't start within $DockerTimeoutSeconds s. Check the Docker " +
                "Desktop window. 'ERROR_NO_SYSTEM_RESOURCES' has needed a reboot before.")
        }
        Start-Sleep -Seconds 3
        $waited += 3
    }
    Write-Host "Docker is up."
}

# 2. The database
Write-Host "Starting the database..."
cmd /c "docker compose up -d --wait 2>&1"  # via cmd: its progress goes to stderr (see Test-Docker)
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "The database didn't start (docker compose up failed)." }

# 3. The app server, then the browser once it answers
Write-Host "Starting the app on $Url ..."
$server = Start-Process -FilePath "uv" -NoNewWindow -PassThru -ArgumentList @(
    "run", "--env-file", ".env", "uvicorn", "chess_training.app:app", "--port", "$Port"
)
$waited = 0
while (-not (Test-App)) {
    if ($server.HasExited) { Stop-WithMessage "The app server stopped while starting (see above)." }
    if ($waited -ge 60) { Stop-WithMessage "The app didn't answer on $Url within 60 s." }
    Start-Sleep -Milliseconds 500
    $waited += 0.5
}
Write-Host "Ready. Opening $Url" -ForegroundColor Green
Start-Process $Url
Wait-Process -Id $server.Id

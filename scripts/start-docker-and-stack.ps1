# Start Docker Desktop service (needs Admin once), wait for engine, then bring up Postgres + MinIO.
# Usage (from PowerShell):
#   cd C:\Users\HP\Downloads\fyp2\fyp2
#   .\scripts\start-docker-and-stack.ps1

$ErrorActionPreference = "Stop"
$composeDir = Split-Path -Parent $PSScriptRoot

function Test-DockerEngine {
    try {
        docker info 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

if (-not (Test-DockerEngine)) {
    $svc = Get-Service -Name "com.docker.service" -ErrorAction SilentlyContinue
    if ($svc -and $svc.Status -ne "Running") {
        Write-Host "Docker service is stopped. Attempting to start (Administrator rights may be required)..."
        try {
            Start-Service -Name "com.docker.service"
        } catch {
            Write-Host @"
Could not start 'com.docker.service' automatically.

Fix (one-time, as Administrator):
  1. Open PowerShell as Administrator
  2. Run:
       Set-Service -Name com.docker.service -StartupType Automatic
       Start-Service com.docker.service
  3. Open Docker Desktop from the Start menu and wait until it says the engine is running.

Or right-click this script -> Run with PowerShell as Administrator.
"@
        }
    }

    $dd = "${env:ProgramFiles}\Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dd) {
        Write-Host "Launching Docker Desktop..."
        Start-Process $dd
    }

    $deadline = (Get-Date).AddMinutes(4)
    Write-Host "Waiting for Docker engine..."
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 4
        if (Test-DockerEngine) {
            Write-Host "Docker engine is up."
            break
        }
    }
}

if (-not (Test-DockerEngine)) {
    throw "Docker engine is not running yet. Start Docker Desktop manually, wait until it is healthy, then run this script again."
}

Set-Location $composeDir
Write-Host "Running: docker compose up -d"
docker compose up -d
docker compose ps

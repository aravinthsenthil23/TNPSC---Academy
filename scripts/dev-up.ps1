param([switch]$AcademyOnly)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker CLI ('docker') is not installed or not in PATH. Install Docker Desktop (e.g., 'winget install -e --id Docker.DockerDesktop'), launch it, and open a new terminal before running dev-up.ps1."
    exit 1
}

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Desktop is installed but the Docker daemon is not running. Start Docker Desktop and wait until it is ready."
    exit 1
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Update credentials before production use."
}

docker compose version *> $null
$command = "docker"
$arguments = @("compose")
if ($LASTEXITCODE -ne 0) {
    $command = "docker-compose"
    $arguments = @()
}
if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
    throw "Docker Compose is required."
}
if (-not $AcademyOnly) { $arguments += @("--profile", "research") }
& $command @arguments up -d --build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $command @arguments ps
exit $LASTEXITCODE

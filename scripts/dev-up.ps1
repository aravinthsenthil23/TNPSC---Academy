$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Update credentials before production use."
}

docker compose up -d --build
Write-Host "TNPSC AI Academy stack is starting..."
docker compose ps

$ErrorActionPreference = "Stop"

Write-Host "Running backend tests..."
Push-Location "backend"
python -m pytest ../tests/backend -v
Pop-Location

Write-Host "Running frontend typecheck, lint/build, and tests..."
Push-Location "frontend"
npm run typecheck
npm test -- --run
npm run build
Pop-Location

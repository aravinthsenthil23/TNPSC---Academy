#!/usr/bin/env bash
set -euo pipefail

echo "Running backend tests..."
(cd backend && python -m pytest ../tests/backend -v)

echo "Running frontend typecheck, tests, and build..."
(cd frontend && npm run typecheck && npm test -- --run && npm run build)

#!/usr/bin/env bash
set -euo pipefail

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Update credentials before production use."
fi

docker compose up -d --build
docker compose ps

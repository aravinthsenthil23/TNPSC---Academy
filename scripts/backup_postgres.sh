#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "${BACKUP_DIR}"
OUT_FILE="${BACKUP_DIR}/tnpsc_academy_${TIMESTAMP}.dump"

docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-tnpsc_user}" -d "${POSTGRES_DB:-tnpsc_academy}" -Fc > "${OUT_FILE}"
echo "Backup created: ${OUT_FILE}"

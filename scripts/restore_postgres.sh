#!/usr/bin/env bash
set -euo pipefail

DUMP_FILE="${1:?Usage: restore_postgres.sh <dump_file> [target_db]}"
TARGET_DB="${2:-tnpsc_academy_restore_test}"

docker compose exec -T postgres psql -U "${POSTGRES_USER:-tnpsc_user}" -d postgres -c "DROP DATABASE IF EXISTS ${TARGET_DB};"
docker compose exec -T postgres psql -U "${POSTGRES_USER:-tnpsc_user}" -d postgres -c "CREATE DATABASE ${TARGET_DB};"
cat "${DUMP_FILE}" | docker compose exec -T postgres pg_restore -U "${POSTGRES_USER:-tnpsc_user}" -d "${TARGET_DB}" --no-owner --no-privileges
echo "Restore verified into database: ${TARGET_DB}"

# TNPSC AI Academy — Backup & Restore Guide

## 1. Automated Scripts
- **Backup:** `scripts/backup_postgres.sh [backup_dir]` runs `pg_dump -Fc` to produce a compressed custom-format dump preserving PostgreSQL + `pgvector` schemas and data.
- **Restore:** `scripts/restore_postgres.sh <dump_file> [target_db]` creates the target database and restores via `pg_restore --no-owner --no-privileges`.

## 2. Verified Recovery Evidence
- Executed isolated backup and restore verification against `tnpsc_academy` -> `tnpsc_restore_verify` (`144` public tables restored cleanly, exit code `0`, duration `1m13s`, followed by cleanup of `tnpsc_restore_verify`).

#!/usr/bin/env sh
# BunotiQ Pharmacy POS — database backup
#
# Dumps the application database to a timestamped custom-format archive.
#
#   ./backend/docker/backup/backup.sh
#
# Generates land in `backend/docker/backups/` (gitignored). Retaining
# multiple generations, encrypting them, and copying at least one off the
# shop computer are Phase 8 / F-126 — not implemented here. A backup that
# has never been restored is not a verified backup; the restore drill is
# `restore.sh`.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DOCKER_DIR=$(dirname -- "$SCRIPT_DIR")
BACKUP_DIR="$DOCKER_DIR/backups"

COMPOSE_FILE="$DOCKER_DIR/compose.yaml"

if [ ! -f "$DOCKER_DIR/.env" ]; then
    echo "error: $DOCKER_DIR/.env is missing. Copy .env.example and fill it in." >&2
    exit 1
fi

mkdir -p "$BACKUP_DIR"

TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
TARGET="$BACKUP_DIR/bunotiq-${TIMESTAMP}.dump"

# --clean --if-exists so a restore can recreate the schema from scratch.
# Custom format (-Fc) so pg_restore can restore selectively and in parallel.
docker compose -f "$COMPOSE_FILE" exec -T db \
    pg_dump --format=custom --clean --if-exists --no-owner --no-privileges \
    -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-bunotiq_pos}" \
    > "$TARGET"

# A zero-byte archive means the dump failed; pg_dump wrote the error to
# stdout only if it succeeded, so treat emptiness as failure.
if [ ! -s "$TARGET" ]; then
    echo "error: backup archive is empty — dump failed." >&2
    rm -f "$TARGET"
    exit 1
fi

echo "backup written: $TARGET"

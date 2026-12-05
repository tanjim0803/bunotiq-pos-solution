#!/usr/bin/env sh
# BunotiQ Pharmacy POS — database restore
#
# Restores a dump produced by `backup.sh` into the running database.
#
#   ./backend/docker/backup/restore.sh backend/docker/backups/bunotiq-20261205T120000Z.dump
#
# This REPLACES the contents of the target database. Take a backup first.
# The restore drill — restoring into a clean installation and verifying the
# result — is Phase 8 / F-126 (ACC-10).

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DOCKER_DIR=$(dirname -- "$SCRIPT_DIR")
COMPOSE_FILE="$DOCKER_DIR/compose.yaml"

if [ $# -ne 1 ]; then
    echo "usage: $0 <path-to-dump-file>" >&2
    exit 1
fi

ARCHIVE=$1

if [ ! -f "$ARCHIVE" ]; then
    echo "error: archive not found: $ARCHIVE" >&2
    exit 1
fi

if [ ! -f "$DOCKER_DIR/.env" ]; then
    echo "error: $DOCKER_DIR/.env is missing. Copy .env.example and fill it in." >&2
    exit 1
fi

# --clean --if-exists drops existing objects before recreating them, so the
# restore reproduces the archived schema rather than merging into it.
docker compose -f "$COMPOSE_FILE" exec -T db \
    pg_restore --clean --if-exists --no-owner --no-privileges --exit-on-error \
    -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-bunotiq_pos}" \
    < "$ARCHIVE"

echo "restore complete from: $ARCHIVE"
echo "Verify before use: row counts, a login, and one sale end to end."

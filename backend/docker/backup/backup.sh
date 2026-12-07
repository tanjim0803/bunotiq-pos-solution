#!/usr/bin/env sh
# BunotiQ Pharmacy POS — take a backup
#
#   ./backend/docker/backup/backup.sh
#
# **This script is a thin wrapper.** The backup itself — the encryption,
# the manifest, the retention policy and the off-machine copy — lives in
# the application, in `app/services/backup_service.py` and
# `app/workers/backup.py`, so that the same code runs whether it is
# invoked from cron, from the CLI, or from the restore drill.
#
# There is deliberately **no raw, unencrypted dump path** here. A plain
# `pg_dump` writes the pharmacy's records — names, prescriptions, clinical
# notes — to disk in the clear, and the file an operator is most likely to
# run by hand is the file most likely to be left lying around. Every
# generation the application writes is sealed before it touches the disk.
#
# The scheduled backup is this script run from cron — see
# `backend/docker/backup/crontab.example` and the operations runbook.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DOCKER_DIR=$(dirname -- "$SCRIPT_DIR")
COMPOSE_FILE="$DOCKER_DIR/compose.yaml"

if [ ! -f "$DOCKER_DIR/.env" ]; then
    echo "error: $DOCKER_DIR/.env is missing. Copy .env.example and fill it in." >&2
    exit 1
fi

# The application refuses to take a backup without BACKUP_ENCRYPTION_KEY,
# because an archive sealed with a well-known key is not encrypted. The
# check here is only so that the operator gets a clearer message than
# the application's own.
if ! grep -q '^BACKUP_ENCRYPTION_KEY=..\{1,\}' "$DOCKER_DIR/.env" 2>/dev/null; then
    echo "error: BACKUP_ENCRYPTION_KEY is not set in $DOCKER_DIR/.env." >&2
    echo "       It must be a strong passphrase, and it must NOT be the" >&2
    echo "       session secret — rotating SECRET would then make every" >&2
    echo "       archived generation unreadable." >&2
    exit 1
fi

exec docker compose -f "$COMPOSE_FILE" exec -T api python -m app.cli backup

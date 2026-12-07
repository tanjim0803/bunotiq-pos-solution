#!/usr/bin/env sh
# BunotiQ Pharmacy POS — prove a backup can be restored
#
#   ./backend/docker/backup/restore.sh
#
# This **does not** restore into the live database. It runs the restore
# drill, which restores the newest generation into a **scratch** database
# and verifies the result — the row counts against the generation's own
# manifest, the schema version, the audit trail's hash chain and the rows
# a login depends on — then drops the scratch database. The live database
# is never touched (ACC-10).
#
# A `pg_restore` that exits zero has restored *something*; it has not
# proved the something is right. The drill is what proves it, and it is
# what an operator should run before trusting a backup.
#
# To restore into the live database, that is a deliberate, separate act
# with its own runbook entry — see `docs/operations-runbook.md`.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DOCKER_DIR=$(dirname -- "$SCRIPT_DIR")
COMPOSE_FILE="$DOCKER_DIR/compose.yaml"

if [ ! -f "$DOCKER_DIR/.env" ]; then
    echo "error: $DOCKER_DIR/.env is missing. Copy .env.example and fill it in." >&2
    exit 1
fi

exec docker compose -f "$COMPOSE_FILE" exec -T api python -m app.cli restore-drill

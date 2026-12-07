#!/usr/bin/env bash
#
# BunotiQ Pharmacy POS — the upgrade script.
#
#   ./infra/deploy.sh                 # upgrade the running installation
#   ./infra/deploy.sh --no-backup     # only when a backup is known to exist
#   ./infra/deploy.sh --check-only    # report the versions, change nothing
#
# **What it does, in order:**
#
#   1. Take an encrypted backup. Before anything is changed.
#   2. Build the new images.
#   3. Run the migrations — while the OLD application is still serving.
#      Every migration in this project is backward-compatible, so the old
#      code keeps working against the new schema.
#   4. Restart the API on the new images.
#   5. Check that the new application is serving and that the schema
#      still matches it.
#
# **It stops at the first failure.** A failed backup stops before the
# build. A failed migration stops before the restart. The operator is
# told what failed and what to do about it, and the script does not
# decide to restore the database over a shop's live records on its own
# initiative — that needs a human who knows whether anything has been
# sold since.
#
# **It does not roll back by itself.** The rollback is in
# `docs/operations-runbook.md`, and it is a decision.
#
# Run it from the repository root, on the shop computer.

set -euo pipefail

# --- The settings ------------------------------------------------------------

#: The compose file. The LAN stack — the proxy, the frontend and the API.
COMPOSE_FILE="${COMPOSE_FILE:-infra/compose.yaml}"

#: The image tag being deployed. Defaults to the checked-out source.
IMAGE_TAG="${IMAGE_TAG:-}"

#: Whether to take a backup first.
TAKE_BACKUP=1

#: Whether to only report, and change nothing.
CHECK_ONLY=0

# --- The helpers -------------------------------------------------------------

log() {
    printf '\n\033[1m==> %s\033[0m\n' "$1"
}

warn() {
    printf '\033[33mwarning: %s\033[0m\n' "$1" >&2
}

fail() {
    printf '\033[31merror: %s\033[0m\n' "$1" >&2
    exit 1
}

# --- The arguments -----------------------------------------------------------

while [ $# -gt 0 ]; do
    case "$1" in
        --no-backup)
            TAKE_BACKUP=0
            shift
            ;;
        --check-only)
            CHECK_ONLY=1
            shift
            ;;
        --help|-h)
            sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            fail "unknown option $1. Try --help."
            ;;
    esac
done

# --- The checks --------------------------------------------------------------

[ -f "$COMPOSE_FILE" ] || fail "$COMPOSE_FILE was not found."

cd "$(dirname "$0")/.."

log "The versions before the upgrade"
# The CLI reports the application version and the schema side by side,
# and exits non-zero when they do not match — which is the state an
# interrupted upgrade leaves behind.
python -m app.cli check-schema || true

if [ "$CHECK_ONLY" -eq 1 ]; then
    log "Check only — nothing was changed."
    exit 0
fi

# --- 1. The backup -----------------------------------------------------------

if [ "$TAKE_BACKUP" -eq 1 ]; then
    log "Taking a backup"
    # A backup that fails is a stop, not a warning. An upgrade without a
    # way back is not an upgrade.
    if ! python -m app.cli backup; then
        fail "The backup failed. Nothing has been changed. Fix the backup and run this again."
    fi
else
    warn "Skipping the backup because --no-backup was given. Make sure a recent generation exists."
fi

# --- 2. The build ------------------------------------------------------------

log "Building the images"
docker compose -f "$COMPOSE_FILE" build

# --- 3. The migrations -------------------------------------------------------

log "Running the migrations"
# The migrations run **before** the new application starts. The old
# application is still serving at this point, which is safe because every
# migration is backward-compatible.
if ! docker compose -f "$COMPOSE_FILE" run --rm api alembic upgrade head; then
    fail "The migrations failed. The database may be partly changed. The backup taken above is the way back. See docs/operations-runbook.md."
fi

# --- 4. The restart ----------------------------------------------------------

log "Starting the new application"
docker compose -f "$COMPOSE_FILE" up -d

# --- 5. The check ------------------------------------------------------------

log "Waiting for the application to serve"
# The readiness probe is the one that says the application is actually
# working, rather than merely running.
ATTEMPTS=30
until docker compose -f "$COMPOSE_FILE" exec -T api \
        python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/readiness', timeout=4).status == 200 else 1)" \
        >/dev/null 2>&1; do
    ATTEMPTS=$((ATTEMPTS - 1))
    if [ "$ATTEMPTS" -le 0 ]; then
        fail "The application did not become ready. Read the logs: docker compose -f $COMPOSE_FILE logs api"
    fi
    sleep 2
done

log "The versions after the upgrade"
python -m app.cli check-schema

log "The upgrade completed"
printf 'Check the shop still serves: open the till and make a test sale.\n'
printf 'The way back, if it is needed: docs/operations-runbook.md, "Rolling back an upgrade".\n'

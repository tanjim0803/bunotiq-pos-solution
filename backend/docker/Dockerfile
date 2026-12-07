# BunotiQ Pharmacy POS — backend image
#
# Build context is `backend/`, so the Dockerfile lives at `backend/docker/Dockerfile`
# and is invoked with:
#   docker compose -f backend/docker/compose.yaml build
#
# Python 3.14 on Debian slim (glibc), NOT Alpine: argon2-cffi, asyncpg and
# Pillow all ship cp314 manylinux wheels, so the image needs no compiler
# toolchain. Alpine's musl would force source builds of all three.
#
# Only `requirements.txt` is installed. `requirements-dev.txt` (pytest, ruff,
# mypy) is deliberately absent from the runtime image.

# --- Stage 1: dependencies ---------------------------------------------------
FROM python:3.14-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /wheels

COPY requirements.txt .

# --only-binary guards against a silent source build: if a dependency ever
# loses its cp314 wheel, the build fails loudly instead of needing a compiler.
RUN pip wheel --wheel-dir /wheels --only-binary=:all: -r requirements.txt


# --- Stage 2: runtime ---------------------------------------------------------
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    TZ=Asia/Dhaka \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

# Non-root user (spec §10, security-review §8). The uid is fixed so the
# host-side `media` bind mount can be chowned to a known owner.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin app

COPY --from=builder /wheels /wheels

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-index --find-links=/wheels -r requirements.txt \
    && rm -rf /wheels

# The PostgreSQL client tools, for the backup and restore drill.
#
# `pg_dump` and `pg_restore` are what take a generation and what read one
# back. Without them the container cannot back the shop's records up, and
# a backup that cannot be taken is not a backup. They are installed as a
# system package, not a Python wheel, because they are the client for
# the database the container is already talking to.
RUN apt-get update \
    && apt-get install --no-install-recommends --yes postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini ./

# The attachment directory, and the backup directory, must exist and be
# writable by the runtime user.
#
# The comment about `app/main.py` mounting StaticFiles is stale — the
# static mount was removed by DEC-9, and the bytes are served only
# through the authorising endpoint. The directory is still needed.
RUN mkdir -p /app/media/attachments /app/backups \
    && chown -R app:app /app

USER app

WORKDIR /app

EXPOSE 8000

# Probes the liveness endpoint (api-contracts §14.2). Liveness, not
# readiness: the container is alive if the process can serve a request.
# Whether the *dependencies* are healthy is the readiness check's job, and
# Docker Compose gates the `api` service on the `db` service's own
# healthcheck instead.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"

# No --reload and no debug. Access logs are emitted by the structured logger
# (Phase 1), so uvicorn's plain access log is suppressed.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--proxy-headers"]

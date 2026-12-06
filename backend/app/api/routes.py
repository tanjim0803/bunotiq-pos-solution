"""The master router every module router is included on.

`app/main.py` mounts this; per-module routers live in `app/api/routers/` and
are included here as they are written (spec §3).

Every route sits under the `/api/v1` prefix (api-contracts §1.1). The prefix
is applied here rather than on each module router so that it is stated once.
"""

from fastapi import APIRouter

from app.api.routers import health

master_router = APIRouter(prefix="/api/v1")

master_router.include_router(health.router)

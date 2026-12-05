from fastapi import APIRouter

# The master router every module router is included on. `app/main.py`
# mounts this; per-module routers live in `app/api/routers/` and are
# included here as they are written (spec §3).
master_router = APIRouter()

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import master_router

# The interactive API docs and the raw OpenAPI schema describe every
# endpoint, parameter and error code. They are useful while developing and
# unnecessary in a production pharmacy install, so they are switched off
# unless explicitly enabled (spec §10 — do not leak detail to unauthenticated
# callers).
_APP_ENV = os.getenv("APP_ENV", "development").lower()
_ENABLE_DOCS = _APP_ENV != "production" or os.getenv("ENABLE_API_DOCS", "").lower() in {
    "1",
    "true",
    "yes",
}

app = FastAPI(
    title="App Title",
    docs_url="/docs" if _ENABLE_DOCS else None,
    redoc_url="/redoc" if _ENABLE_DOCS else None,
    openapi_url="/openapi.json" if _ENABLE_DOCS else None,
)

app.mount("/media", StaticFiles(directory="media"), name="media")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "Welcome to the App API"}


app.include_router(master_router)

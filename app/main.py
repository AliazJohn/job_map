from fastapi import FastAPI
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.api.v1 import jobs, resumes, scoring, docs
from app.core import config, logger

app = FastAPI(
    title=config.settings.app.title,
    version=config.settings.app.version,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ── Static files (UI) ──────────────────────────────────────────
_STATIC_DIR = Path(__file__).parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

# ── API Routers ────────────────────────────────────────────────
app.include_router(jobs.router,    prefix="/api/v1/jobs",    tags=["jobs"])
app.include_router(resumes.router, prefix="/api/v1/resumes", tags=["resumes"])
app.include_router(scoring.router, prefix="/api/v1/scoring", tags=["scoring"])
app.include_router(docs.router,    prefix="/api/v1/docs",    tags=["docs"])

# ── UI Routes ──────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def root():
    """Serve the main UI."""
    return FileResponse(str(_STATIC_DIR / "index.html"))

@app.get("/api/v1/health", tags=["health"])
async def health_check():
    return {"status": "ok", "graph_backend": config.settings.graph_backend}

@app.on_event("startup")
async def on_startup():
    logger.logger.info(
        "ESCO Talent Intelligence Platform started — "
        "UI: http://127.0.0.1:8000 | "
        "Swagger: http://127.0.0.1:8000/api/docs"
    )

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIST_DIR, UPLOADS_DIR, ensure_directories
from app.database import init_db
from app.routers import groups, items, settings, system


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield


ensure_directories()

app = FastAPI(title="BentoNAS API", lifespan=lifespan)

# 1. Register all /api/... routers first
app.include_router(groups.router)
app.include_router(items.router)
app.include_router(settings.router)
app.include_router(system.router)

# 2. Mount /uploads static directory
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

# 3. Mount built frontend static assets and SPA fallback
_assets_dir = FRONTEND_DIST_DIR / "assets"
if _assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")


@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    normalized = full_path.lstrip("/")
    if (
        normalized == "api"
        or normalized.startswith("api/")
        or normalized == "uploads"
        or normalized.startswith("uploads/")
        or normalized == "assets"
        or normalized.startswith("assets/")
    ):
        raise HTTPException(status_code=404, detail="Not Found")

    dist_root = FRONTEND_DIST_DIR.resolve()
    index_file = dist_root / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=404, detail="Frontend build not found")

    if normalized:
        candidate = (dist_root / normalized).resolve()
        try:
            candidate.relative_to(dist_root)
            if candidate.is_file():
                return FileResponse(candidate)
        except ValueError:
            raise HTTPException(status_code=404, detail="Not Found")

    return FileResponse(index_file)

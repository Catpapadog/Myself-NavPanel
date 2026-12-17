import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).resolve()
DB_PATH = DATA_DIR / "nav.db"
UPLOADS_DIR = DATA_DIR / "uploads"
ICONS_DIR = UPLOADS_DIR / "icons"
WALLPAPERS_DIR = UPLOADS_DIR / "wallpapers"

MONITOR_DISK_PATH = os.getenv("MONITOR_DISK_PATH") or str(DATA_DIR)
MONITOR_DISK_PATHS = [
    p.strip() for p in MONITOR_DISK_PATH.split(",") if p.strip()
] or [str(DATA_DIR)]

# Frontend dist directory (used in Phase 3 single-container / production serving)
_default_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
FRONTEND_DIST_DIR = Path(os.getenv("FRONTEND_DIST_DIR", str(_default_dist))).resolve()


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    WALLPAPERS_DIR.mkdir(parents=True, exist_ok=True)

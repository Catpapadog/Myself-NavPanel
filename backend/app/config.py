import os
from pathlib import Path
from typing import Optional

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).resolve()
DB_PATH = DATA_DIR / "nav.db"
UPLOADS_DIR = DATA_DIR / "uploads"
ICONS_DIR = UPLOADS_DIR / "icons"
WALLPAPERS_DIR = UPLOADS_DIR / "wallpapers"

MAX_DISK_LABEL_LEN = 24


def parse_monitor_disk_entries(
    raw_value: str,
    fallback_path: str,
) -> list[tuple[Optional[str], str]]:
    """Parse MONITOR_DISK_PATH into [(optional_label, path), ...].

    Supports:
    - Plain paths separated by commas: "/nas-vol1,/data"
    - Custom labeled paths via '=' or ':': "存储1:/nas-vol1,存储2:/data" or "主盘=C:\\data"
    - Safely preserves Windows drive letters like "C:\\data".
    """
    entries: list[tuple[Optional[str], str]] = []
    for raw_part in (raw_value or "").split(","):
        part = raw_part.strip()
        if not part:
            continue

        label: Optional[str] = None
        path_str = part

        if "=" in part:
            left, right = part.split("=", 1)
            left_clean = left.strip()
            right_clean = right.strip()
            if right_clean:
                label = left_clean[:MAX_DISK_LABEL_LEN] or None
                path_str = right_clean
            else:
                continue
        elif ":" in part:
            left, right = part.split(":", 1)
            left_clean = left.strip()
            right_clean = right.strip()
            # Avoid splitting Windows drive letters like "C:\data" or "C:/data"
            is_windows_drive = len(left_clean) == 1 and left_clean.isalpha()
            looks_like_path = bool(right_clean) and (
                right_clean.startswith(("/", "\\", "."))
                or "/" in right_clean
                or "\\" in right_clean
            )
            if not is_windows_drive and looks_like_path:
                label = left_clean[:MAX_DISK_LABEL_LEN] or None
                path_str = right_clean
            elif not is_windows_drive and not right_clean:
                continue

        if path_str:
            entries.append((label, path_str))

    return entries or [(None, fallback_path)]


MONITOR_DISK_PATH = os.getenv("MONITOR_DISK_PATH") or str(DATA_DIR)
MONITOR_DISK_ENTRIES = parse_monitor_disk_entries(MONITOR_DISK_PATH, str(DATA_DIR))
MONITOR_DISK_PATHS = [path for _, path in MONITOR_DISK_ENTRIES]

# Frontend dist directory (used in Phase 3 single-container / production serving)
_default_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
FRONTEND_DIST_DIR = Path(os.getenv("FRONTEND_DIST_DIR", str(_default_dist))).resolve()


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    WALLPAPERS_DIR.mkdir(parents=True, exist_ok=True)

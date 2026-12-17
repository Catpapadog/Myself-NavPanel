import asyncio
import hashlib
import ipaddress
import os
import re
import threading
import time
import weakref
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import httpx
import psutil
from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.config import (
    ICONS_DIR,
    MONITOR_DISK_ENTRIES,
    WALLPAPERS_DIR,
    ensure_directories,
)
from app.database import get_db
from app.schemas import FetchIconRequest

router = APIRouter(prefix="/api/system", tags=["system"])

PROBE_CACHE_TTL = 60.0
PROBE_CONCURRENCY = 10
_probe_cache: dict[str, bool] = {}
_probe_cache_time: float = 0.0
_probe_version: int = 0
_probe_locks: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock]" = (
    weakref.WeakKeyDictionary()
)

STATUS_CACHE_TTL = 2.0
_status_cache_lock = threading.Lock()
_status_cache_time: float = 0.0
_status_cache_value: Optional[dict[str, Any]] = None
_cpu_primed: bool = False

DISK_CACHE_TTL = 60.0
_disk_cache_lock = threading.Lock()
_disk_cache_time: float = 0.0
_disk_cache_value: tuple[Optional[float], Optional[float], list[dict[str, Any]]] = (
    None,
    None,
    [],
)

MAX_ICON_BYTES = 2 * 1024 * 1024  # 2MB
ALLOWED_ICON_EXTS = {"png", "jpg", "jpeg", "webp", "svg", "ico"}
SAFE_ICON_NAME_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|webp|svg|ico)$")

MAX_WALLPAPER_BYTES = 15 * 1024 * 1024  # 15MB
ALLOWED_WALLPAPER_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "avif"}
SAFE_WALLPAPER_NAME_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|webp|gif|avif)$")

CONTENT_TYPE_EXT_MAP = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/svg+xml": "svg",
    "image/x-icon": "ico",
    "image/vnd.microsoft.icon": "ico",
}

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
ATTR_RE = re.compile(
    r"""([a-zA-Z0-9_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
    re.IGNORECASE,
)


def _get_probe_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _probe_locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _probe_locks[loop] = lock
    return lock


def invalidate_probe_cache() -> None:
    global _probe_cache_time, _probe_version
    _probe_version += 1
    _probe_cache_time = 0.0


def evict_probe_cache_item(item_id: int) -> None:
    """Remove a single deleted/disabled item from cache without re-probing all other services."""
    global _probe_version
    _probe_version += 1
    _probe_cache.pop(str(item_id), None)


def _is_lan_or_local_host(hostname: Optional[str]) -> bool:
    if not hostname:
        return True
    lower = hostname.lower()
    if lower in ("localhost",) or lower.endswith((".local", ".lan", ".home", ".internal")):
        return True
    if "." not in lower and ":" not in lower:
        return True
    try:
        ip = ipaddress.ip_address(lower)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


async def _tcp_probe(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname
    if not host:
        return False
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=1.0
        )
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return True
    except Exception:
        return False


async def _probe_single(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    item_id: int,
    url: str,
) -> tuple[str, bool]:
    key = str(item_id)
    async with semaphore:
        try:
            resp = await client.head(url)
            status_code = resp.status_code
            if status_code == 405:
                # Stream GET and close immediately after receiving headers to avoid downloading large bodies
                async with client.stream("GET", url) as get_resp:
                    status_code = get_resp.status_code
            return key, status_code < 500
        except Exception:
            online = await _tcp_probe(url)
            return key, online


@router.get("/probe")
async def probe_services(force: int = Query(default=0)):
    global _probe_cache, _probe_cache_time

    now = time.monotonic()
    if not force and _probe_cache_time > 0 and (now - _probe_cache_time) < PROBE_CACHE_TTL:
        return dict(_probe_cache)

    async with _get_probe_lock():
        now = time.monotonic()
        if not force and _probe_cache_time > 0 and (now - _probe_cache_time) < PROBE_CACHE_TTL:
            return dict(_probe_cache)

        snapshot_version = _probe_version
        async with get_db() as db:
            async with db.execute(
                """
                SELECT id, url FROM items
                WHERE check_status = 1
                  AND COALESCE(card_type, 'service') = 'service'
                  AND TRIM(COALESCE(url, '')) != ''
                """
            ) as cur:
                rows = await cur.fetchall()

        if not rows:
            if _probe_version == snapshot_version:
                _probe_cache = {}
                _probe_cache_time = time.monotonic()
            return {}

        semaphore = asyncio.Semaphore(PROBE_CONCURRENCY)
        async with httpx.AsyncClient(
            verify=False, timeout=1.5, follow_redirects=True, trust_env=False
        ) as client:
            tasks = [
                _probe_single(client, semaphore, row["id"], row["url"]) for row in rows
            ]
            results = await asyncio.gather(*tasks)

        result_map = dict(results)
        # Only commit to cache if no item mutation occurred while probing was in-flight
        if _probe_version == snapshot_version:
            _probe_cache = result_map
            _probe_cache_time = time.monotonic()
        return result_map


def _clone_disk_list(disks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(item) for item in disks]


def _get_disk_usage_cached(
    force: bool = False,
) -> tuple[Optional[float], Optional[float], list[dict[str, Any]]]:
    global _disk_cache_time, _disk_cache_value
    with _disk_cache_lock:
        now = time.monotonic()
        if not force and _disk_cache_time > 0 and (now - _disk_cache_time) < DISK_CACHE_TTL:
            cached_pct, cached_free, cached_disks = _disk_cache_value
            return cached_pct, cached_free, _clone_disk_list(cached_disks)

        seen_devs: set[int] = set()
        valid_entries: list[tuple[Optional[str], Any]] = []
        for label, raw_path in MONITOR_DISK_ENTRIES:
            try:
                dev = os.stat(raw_path).st_dev
                if dev in seen_devs:
                    continue
                usage = psutil.disk_usage(raw_path)
                seen_devs.add(dev)
                valid_entries.append((label, usage))
            except Exception:
                continue

        if not valid_entries:
            return None, None, []

        disks: list[dict[str, Any]] = []
        is_multi = len(valid_entries) > 1
        for idx, (label, usage) in enumerate(valid_entries, start=1):
            disk_name = label or (f"存储 {idx}" if is_multi else "存储空间")
            disks.append(
                {
                    "name": disk_name,
                    "percent": round(float(usage.percent), 1),
                    "free_gb": round(float(usage.free) / (1024**3), 1),
                    "total_gb": round(float(usage.total) / (1024**3), 1),
                }
            )

        if len(valid_entries) == 1:
            disk_percent = disks[0]["percent"]
            disk_free_gb = disks[0]["free_gb"]
        else:
            total_bytes = sum(u.total for _, u in valid_entries)
            used_bytes = sum(u.used for _, u in valid_entries)
            free_bytes = sum(u.free for _, u in valid_entries)
            disk_percent = (
                round((float(used_bytes) / float(total_bytes)) * 100.0, 1)
                if total_bytes > 0
                else 0.0
            )
            disk_free_gb = round(float(free_bytes) / (1024**3), 1)

        _disk_cache_value = (disk_percent, disk_free_gb, _clone_disk_list(disks))
        _disk_cache_time = time.monotonic()
        return disk_percent, disk_free_gb, disks


def _read_system_status(force: bool = False) -> dict[str, Any]:
    global _status_cache_time, _status_cache_value, _cpu_primed
    with _status_cache_lock:
        now = time.monotonic()
        if (
            not force
            and _status_cache_value is not None
            and _status_cache_time > 0
            and (now - _status_cache_time) < STATUS_CACHE_TTL
        ):
            cached = dict(_status_cache_value)
            cached["disks"] = _clone_disk_list(_status_cache_value.get("disks", []))
            return cached

        cpu_percent: Optional[float] = None
        memory_percent: Optional[float] = None

        try:
            if not _cpu_primed:
                # First call establishes baseline using a brief 50ms sample,
                # subsequent calls use non-blocking delta sampling (<1ms).
                cpu_percent = round(float(psutil.cpu_percent(interval=0.05)), 1)
                _cpu_primed = True
            else:
                cpu_percent = round(float(psutil.cpu_percent(interval=None)), 1)
        except Exception:
            cpu_percent = None

        try:
            memory_percent = round(float(psutil.virtual_memory().percent), 1)
        except Exception:
            memory_percent = None

        disk_percent, disk_free_gb, disks = _get_disk_usage_cached(force=force)

        result: dict[str, Any] = {
            "cpu_percent": cpu_percent,
            "memory_percent": memory_percent,
            "disk_percent": disk_percent,
            "disk_free_gb": disk_free_gb,
            "disks": disks,
        }
        _status_cache_value = {
            **result,
            "disks": _clone_disk_list(disks),
        }
        _status_cache_time = time.monotonic()
        return result


@router.get("/status")
async def get_system_status(force: int = Query(default=0)):
    return await asyncio.to_thread(_read_system_status, bool(force))


def _extract_icon_links(html: str, base_url: str) -> list[str]:
    candidates: list[str] = []
    for tag in LINK_TAG_RE.findall(html):
        attrs: dict[str, str] = {}
        for name, v1, v2, v3 in ATTR_RE.findall(tag):
            attrs[name.lower()] = v1 or v2 or v3
        rel = attrs.get("rel", "").lower()
        href = attrs.get("href", "").strip()
        if href and "icon" in rel and not href.lower().startswith("javascript:"):
            candidates.append(urljoin(base_url, href))
    return candidates


def detect_icon_magic_ext(data: bytes) -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith((b"\x00\x00\x01\x00", b"\x00\x00\x02\x00")):
        return "ico"

    head = data[:1024].lstrip().lower()
    if b"<!doctype html" in head or b"<html" in head:
        return None
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return "svg"
    return None


_detect_magic_ext = detect_icon_magic_ext


def _detect_icon_ext(content_type: str, url_or_name: str, data: bytes) -> Optional[str]:
    # 1. Always trust binary/SVG magic signatures first and reject HTML fallback pages
    head = data[:1024].lstrip().lower()
    if b"<!doctype html" in head or b"<html" in head:
        return None

    magic_ext = _detect_magic_ext(data)
    if magic_ext:
        return magic_ext

    ct = content_type.split(";")[0].strip().lower()
    if ct.startswith(("text/html", "text/plain", "application/json")):
        return None

    if ct in CONTENT_TYPE_EXT_MAP:
        return CONTENT_TYPE_EXT_MAP[ct]

    # Only fall back to URL extension if content-type is generic binary (e.g. application/octet-stream)
    if ct in ("application/octet-stream", "binary/octet-stream"):
        path = urlparse(url_or_name).path.lower()
        if "." in path:
            ext = path.rsplit(".", 1)[-1]
            if ext in ALLOWED_ICON_EXTS:
                return "jpg" if ext == "jpeg" else ext

    return None


@router.post("/fetch-icon")
async def fetch_icon(payload: FetchIconRequest):
    raw_url = payload.url.strip()
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="请输入有效的 http/https 地址")

    origin = f"{parsed.scheme}://{parsed.netloc}"
    candidates: list[str] = []
    use_env_proxy = not _is_lan_or_local_host(parsed.hostname)

    async with httpx.AsyncClient(
        verify=False,
        timeout=3.0,
        follow_redirects=True,
        trust_env=use_env_proxy,
        headers=BROWSER_HEADERS,
    ) as client:
        # 1. Try parsing <link rel="icon"> from page HTML
        try:
            page_resp = await client.get(raw_url)
            if page_resp.status_code < 400 and "html" in page_resp.headers.get(
                "content-type", ""
            ).lower():
                candidates.extend(
                    _extract_icon_links(page_resp.text[:100_000], str(page_resp.url))
                )
        except Exception:
            pass

        # 2. Always include /favicon.ico as fallback
        favicon_url = f"{origin}/favicon.ico"
        if favicon_url not in candidates:
            candidates.append(favicon_url)

        # 3. Try downloading candidates
        for icon_url in candidates[:6]:
            try:
                resp = await client.get(icon_url)
                if resp.status_code >= 400 or not resp.content:
                    continue
                if len(resp.content) > MAX_ICON_BYTES:
                    continue
                ct = resp.headers.get("content-type", "")
                ext = _detect_icon_ext(ct, str(resp.url), resp.content)
                if not ext:
                    continue

                ensure_directories()
                digest = hashlib.md5(resp.content).hexdigest()
                filename = f"{digest}.{ext}"
                target_path = ICONS_DIR / filename
                if not target_path.exists():
                    target_path.write_bytes(resp.content)
                return {"icon_url": f"/uploads/icons/{filename}"}
            except Exception:
                continue

    raise HTTPException(
        status_code=400, detail="无法自动抓取图标，请尝试手动上传或选择内置图标"
    )


@router.post("/upload-icon")
async def upload_icon(file: UploadFile = File(...)):
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_ICON_EXTS:
        raise HTTPException(
            status_code=400,
            detail="仅支持 png / jpg / jpeg / webp / svg / ico 格式图标",
        )

    # Read in bounded chunks to avoid loading oversized uploads into memory
    chunks: list[bytes] = []
    total_size = 0
    chunk_size = 256 * 1024  # 256KB chunks
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_ICON_BYTES:
            raise HTTPException(status_code=400, detail="图标文件大小不能超过 2MB")
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=400, detail="上传文件为空")

    detected_ext = _detect_magic_ext(data)
    if not detected_ext:
        raise HTTPException(
            status_code=400,
            detail="图标文件内容无效或已损坏，请上传有效的图片/SVG/ICO 文件",
        )

    ensure_directories()
    digest = hashlib.md5(data).hexdigest()
    saved_name = f"{digest}.{detected_ext}"
    target_path = ICONS_DIR / saved_name
    if not target_path.exists():
        target_path.write_bytes(data)

    return {"icon_url": f"/uploads/icons/{saved_name}"}


def detect_wallpaper_magic_ext(data: bytes) -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in (b"avif", b"avis", b"mif1"):
        return "avif"
    return None


_detect_wallpaper_magic_ext = detect_wallpaper_magic_ext


@router.get("/wallpapers")
async def list_wallpapers():
    ensure_directories()
    items = []
    for path in WALLPAPERS_DIR.iterdir():
        if not path.is_file():
            continue
        if not SAFE_WALLPAPER_NAME_RE.match(path.name):
            continue
        stat = path.stat()
        items.append(
            {
                "filename": path.name,
                "url": f"/uploads/wallpapers/{path.name}",
                "size": stat.st_size,
                "updated_at": stat.st_mtime,
            }
        )
    items.sort(key=lambda entry: entry["updated_at"], reverse=True)
    return {"items": items}


@router.post("/upload-wallpaper")
async def upload_wallpaper(file: UploadFile = File(...)):
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_WALLPAPER_EXTS:
        raise HTTPException(
            status_code=400,
            detail="仅支持 png / jpg / jpeg / webp / gif / avif 格式壁纸",
        )

    # Read at most MAX_WALLPAPER_BYTES + 1 bytes to prevent memory exhaustion on huge uploads
    chunks: list[bytes] = []
    total_size = 0
    chunk_size = 1024 * 1024  # 1MB chunks
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_WALLPAPER_BYTES:
            raise HTTPException(status_code=400, detail="壁纸文件大小不能超过 15MB")
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=400, detail="上传文件为空")

    detected_ext = _detect_wallpaper_magic_ext(data)
    if not detected_ext:
        raise HTTPException(
            status_code=400,
            detail="壁纸文件内容无效或已损坏，请上传有效的图片文件",
        )

    ensure_directories()
    digest = hashlib.md5(data).hexdigest()
    saved_name = f"{digest}.{detected_ext}"
    target_path = WALLPAPERS_DIR / saved_name
    target_path.write_bytes(data)

    return {
        "filename": saved_name,
        "wallpaper_url": f"/uploads/wallpapers/{saved_name}",
    }


@router.delete("/wallpapers/{filename}")
async def delete_wallpaper(filename: str):
    if not SAFE_WALLPAPER_NAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="无效的壁纸文件名")

    ensure_directories()
    target_path = (WALLPAPERS_DIR / filename).resolve()
    try:
        target_path.relative_to(WALLPAPERS_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="无效的壁纸路径") from exc

    if target_path.is_file():
        target_path.unlink()

    return {"ok": True}


def _scan_orphan_icon_files(referenced_names: set[str]) -> tuple[list, int]:
    ensure_directories()
    orphans = []
    total_bytes = 0
    for path in ICONS_DIR.iterdir():
        if not path.is_file():
            continue
        if not SAFE_ICON_NAME_RE.match(path.name):
            continue
        if path.name not in referenced_names:
            try:
                size = path.stat().st_size
            except OSError:
                continue
            orphans.append((path, size))
            total_bytes += size
    return orphans, total_bytes


def _unlink_orphan_files(orphans: list) -> tuple[int, int]:
    deleted_count = 0
    freed_bytes = 0
    icons_root = ICONS_DIR.resolve()
    for path, size in orphans:
        try:
            resolved = path.resolve()
            resolved.relative_to(icons_root)
            resolved.unlink()
            deleted_count += 1
            freed_bytes += size
        except (ValueError, OSError):
            continue
    return deleted_count, freed_bytes


async def _find_orphan_icons() -> tuple[list, int]:
    referenced_names: set[str] = set()
    async with get_db() as db:
        async with db.execute(
            "SELECT icon_value FROM items WHERE icon_type = 'local'"
        ) as cur:
            for row in await cur.fetchall():
                raw = (row["icon_value"] or "").strip()
                if not raw:
                    continue
                path_part = urlparse(raw).path
                if path_part.startswith("/uploads/icons/"):
                    referenced_names.add(path_part[len("/uploads/icons/") :])

    return await asyncio.to_thread(_scan_orphan_icon_files, referenced_names)


@router.get("/storage/orphans")
async def get_orphan_storage():
    orphans, total_bytes = await _find_orphan_icons()
    return {
        "orphan_icon_count": len(orphans),
        "orphan_icon_bytes": total_bytes,
    }


@router.post("/storage/cleanup-icons")
async def cleanup_orphan_icons():
    orphans, _ = await _find_orphan_icons()
    deleted_count, freed_bytes = await asyncio.to_thread(_unlink_orphan_files, orphans)
    return {
        "ok": True,
        "deleted_count": deleted_count,
        "freed_bytes": freed_bytes,
    }

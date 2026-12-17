import asyncio
import errno
import json
import os
import re
import shutil
import tempfile
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError
from starlette.background import BackgroundTask

from app.config import DATA_DIR, ICONS_DIR, WALLPAPERS_DIR, ensure_directories
from app.database import DEFAULT_SETTINGS, get_db
from app.routers.system import (
    MAX_ICON_BYTES,
    MAX_WALLPAPER_BYTES,
    SAFE_WALLPAPER_NAME_RE,
    detect_icon_magic_ext,
    detect_wallpaper_magic_ext,
    invalidate_probe_cache,
)
from app.schemas import BackupPayload, SettingValue, normalize_host_input, validate_http_url

router = APIRouter(tags=["settings"])

ALLOWED_SETTING_KEYS = frozenset(DEFAULT_SETTINGS.keys())

MAX_BACKUP_ARCHIVE_BYTES = 100 * 1024 * 1024  # 100MB upload limit
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 150 * 1024 * 1024  # 150MB total extracted limit
MAX_BACKUP_JSON_BYTES = 16 * 1024 * 1024  # 16MB backup.json limit
MAX_ARCHIVE_ENTRIES = 1000
ARCHIVE_READ_CHUNK_BYTES = 256 * 1024  # 256KB streaming chunk
UPLOAD_READ_CHUNK_BYTES = 1024 * 1024  # 1MB upload chunk

SAFE_BACKUP_ICON_NAME_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.(png|jpg|jpeg|webp|svg|ico)$",
    re.IGNORECASE,
)


def _normalize_setting_value(val: SettingValue) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


def _validate_setting_entry(key: str, value: str) -> str:
    max_len = 16384 if key == "clock_screensaver" else 2048
    if len(value) > max_len:
        raise HTTPException(status_code=422, detail=f"配置项 {key} 内容过长")
    if key == "search_engine":
        trimmed = value.strip()
        if not trimmed:
            return DEFAULT_SETTINGS["search_engine"]
        try:
            return validate_http_url(trimmed, "搜索引擎地址")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if key in ("lan_host", "remote_host"):
        label = "内网主机地址" if key == "lan_host" else "远程主机地址"
        try:
            return normalize_host_input(value, label)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return value


def _safe_unlink_path(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _is_safe_backup_icon_name(filename: str) -> bool:
    return bool(filename) and ".." not in filename and bool(SAFE_BACKUP_ICON_NAME_RE.match(filename))


def _collect_referenced_icon_names(items: list[dict[str, Any]]) -> list[str]:
    names: set[str] = set()
    for item in items:
        if item.get("icon_type") != "local":
            continue
        raw = str(item.get("icon_value") or "").strip()
        if not raw:
            continue
        path_part = urlparse(raw).path
        if not path_part.startswith("/uploads/icons/"):
            continue
        candidate = path_part[len("/uploads/icons/") :]
        if _is_safe_backup_icon_name(candidate):
            names.add(candidate)
    return sorted(names)


async def _collect_backup_data(version: int = 1) -> dict[str, Any]:
    async with get_db() as db:
        async with db.execute(
            "SELECT id, name, sort_order FROM groups ORDER BY sort_order ASC, id ASC"
        ) as cur:
            groups = [dict(row) for row in await cur.fetchall()]

        async with db.execute(
            """
            SELECT id, group_id, title, subtitle, url, COALESCE(alt_url, '') AS alt_url,
                   icon_type, icon_value, icon_color, size, sort_order, check_status, open_in_new_tab,
                   COALESCE(card_type, 'service') AS card_type,
                   COALESCE(widget_config, '{}') AS widget_config
            FROM items ORDER BY sort_order ASC, id ASC
            """
        ) as cur:
            items = [dict(row) for row in await cur.fetchall()]

        settings = dict(DEFAULT_SETTINGS)
        async with db.execute("SELECT key, value FROM settings") as cur:
            for row in await cur.fetchall():
                settings[row["key"]] = row["value"]

    return {
        "version": version,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "groups": groups,
        "items": items,
        "settings": settings,
    }


async def _restore_backup_payload(payload: BackupPayload) -> dict[str, Any]:
    valid_group_ids = {group.id for group in payload.groups}

    async with get_db() as db:
        try:
            await db.execute("DELETE FROM items")
            await db.execute("DELETE FROM groups")
            await db.execute("DELETE FROM settings")

            for group in payload.groups:
                await db.execute(
                    "INSERT INTO groups (id, name, sort_order) VALUES (?, ?, ?)",
                    (group.id, group.name, group.sort_order),
                )

            for item in payload.items:
                group_id = item.group_id if item.group_id in valid_group_ids else None
                if item.id is not None:
                    await db.execute(
                        """
                        INSERT INTO items (
                            id, group_id, title, subtitle, url, alt_url, icon_type, icon_value,
                            icon_color, size, sort_order, check_status, open_in_new_tab,
                            card_type, widget_config
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item.id,
                            group_id,
                            item.title,
                            item.subtitle,
                            item.url,
                            item.alt_url,
                            item.icon_type,
                            item.icon_value,
                            item.icon_color,
                            item.size,
                            item.sort_order,
                            item.check_status,
                            item.open_in_new_tab,
                            item.card_type,
                            item.widget_config,
                        ),
                    )
                else:
                    await db.execute(
                        """
                        INSERT INTO items (
                            group_id, title, subtitle, url, alt_url, icon_type, icon_value,
                            icon_color, size, sort_order, check_status, open_in_new_tab,
                            card_type, widget_config
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            group_id,
                            item.title,
                            item.subtitle,
                            item.url,
                            item.alt_url,
                            item.icon_type,
                            item.icon_value,
                            item.icon_color,
                            item.size,
                            item.sort_order,
                            item.check_status,
                            item.open_in_new_tab,
                            item.card_type,
                            item.widget_config,
                        ),
                    )

            merged_settings = dict(DEFAULT_SETTINGS)
            for raw_k, raw_v in payload.settings.items():
                k = str(raw_k)
                if k not in ALLOWED_SETTING_KEYS:
                    continue
                merged_settings[k] = _validate_setting_entry(
                    k, _normalize_setting_value(raw_v)
                )
            for key, value in merged_settings.items():
                await db.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?)",
                    (key, value),
                )

            await db.commit()
            invalidate_probe_cache()
        except HTTPException as exc:
            await db.rollback()
            raise HTTPException(
                status_code=400, detail=f"备份导入失败，已自动回滚: {exc.detail}"
            ) from exc
        except Exception as exc:
            await db.rollback()
            raise HTTPException(
                status_code=400, detail=f"备份导入失败，已自动回滚: {exc}"
            ) from exc

    return {
        "ok": True,
        "groups": len(payload.groups),
        "items": len(payload.items),
    }


def _build_backup_archive_file(backup_data: dict[str, Any]) -> Path:
    ensure_directories()
    icons_root = ICONS_DIR.resolve()
    wallpapers_root = WALLPAPERS_DIR.resolve()

    fd, tmp_path_str = tempfile.mkstemp(
        prefix="catpapadog-navpanel-backup-",
        suffix=".zip",
    )
    os.close(fd)
    tmp_path = Path(tmp_path_str)

    try:
        json_bytes = json.dumps(backup_data, ensure_ascii=False, indent=2).encode("utf-8")
        referenced_icons = _collect_referenced_icon_names(backup_data.get("items", []))

        with zipfile.ZipFile(tmp_path, mode="w", allowZip64=True) as zf:
            zf.writestr("backup.json", json_bytes, compress_type=zipfile.ZIP_DEFLATED)

            for icon_name in referenced_icons:
                icon_path = (ICONS_DIR / icon_name).resolve()
                try:
                    icon_path.relative_to(icons_root)
                except ValueError:
                    continue
                if not icon_path.is_file():
                    continue
                compress_type = (
                    zipfile.ZIP_DEFLATED
                    if icon_name.lower().endswith(".svg")
                    else zipfile.ZIP_STORED
                )
                try:
                    zf.write(
                        icon_path,
                        arcname=f"uploads/icons/{icon_name}",
                        compress_type=compress_type,
                    )
                except FileNotFoundError:
                    continue

            wallpaper_paths = sorted(WALLPAPERS_DIR.iterdir(), key=lambda p: p.name)
            for wp_path in wallpaper_paths:
                if not wp_path.is_file():
                    continue
                if not SAFE_WALLPAPER_NAME_RE.match(wp_path.name):
                    continue
                resolved_wp = wp_path.resolve()
                try:
                    resolved_wp.relative_to(wallpapers_root)
                except ValueError:
                    continue
                try:
                    zf.write(
                        resolved_wp,
                        arcname=f"uploads/wallpapers/{wp_path.name}",
                        compress_type=zipfile.ZIP_STORED,
                    )
                except FileNotFoundError:
                    continue

        return tmp_path
    except Exception:
        _safe_unlink_path(tmp_path)
        raise


def _read_zip_member_bounded(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    max_entry_bytes: int,
    total_extracted: int,
) -> tuple[bytes, int]:
    chunks: list[bytes] = []
    entry_read = 0
    with zf.open(info, "r") as src:
        while True:
            chunk = src.read(ARCHIVE_READ_CHUNK_BYTES)
            if not chunk:
                break
            entry_read += len(chunk)
            total_extracted += len(chunk)
            if entry_read > max_entry_bytes:
                raise ValueError(f"压缩包内文件 {info.filename} 超出允许体积上限")
            if total_extracted > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                raise ValueError("压缩包解压后总体积超过 150MB 上限")
            chunks.append(chunk)
    return b"".join(chunks), total_extracted


def _extract_and_stage_archive(zip_path: Path, stage_dir: Path) -> tuple[BackupPayload, int]:
    stage_icons_dir = (stage_dir / "icons").resolve()
    stage_wallpapers_dir = (stage_dir / "wallpapers").resolve()
    stage_icons_dir.mkdir(parents=True, exist_ok=True)
    stage_wallpapers_dir.mkdir(parents=True, exist_ok=True)

    backup_payload: BackupPayload | None = None
    seen_paths: set[str] = set()
    skipped_files = 0
    total_extracted = 0

    try:
        with zipfile.ZipFile(zip_path, mode="r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ARCHIVE_ENTRIES:
                raise ValueError(f"压缩包内文件数量超过上限（最多 {MAX_ARCHIVE_ENTRIES} 项）")

            for info in infos:
                if info.is_dir():
                    continue

                if info.flag_bits & 0x1:
                    raise ValueError("暂不支持加密的 ZIP 备份包")

                # Reject Unix symlinks inside archives
                if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError(f"压缩包包含非法符号链接: {info.filename}")

                raw_name = info.filename.replace("\\", "/")
                if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw_name):
                    raise ValueError("压缩包包含非法控制字符路径")
                if raw_name.startswith("/") or ":" in raw_name:
                    raise ValueError(f"压缩包包含非法绝对路径: {info.filename}")

                parts = raw_name.split("/")
                if any(part in ("", ".", "..") for part in parts):
                    raise ValueError(f"压缩包包含非法路径: {info.filename}")

                if parts[0] == "__MACOSX" or parts[-1] in (".DS_Store", "Thumbs.db"):
                    continue

                norm_key = "/".join(parts)
                if norm_key in seen_paths:
                    raise ValueError(f"压缩包包含重复条目: {norm_key}")
                seen_paths.add(norm_key)

                if parts == ["backup.json"]:
                    raw_json, total_extracted = _read_zip_member_bounded(
                        zf, info, MAX_BACKUP_JSON_BYTES, total_extracted
                    )
                    try:
                        parsed = json.loads(raw_json.decode("utf-8-sig"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise ValueError(f"backup.json 解析失败: {exc}") from exc
                    if not isinstance(parsed, dict):
                        raise ValueError("backup.json 顶层必须为 JSON 对象")
                    try:
                        backup_payload = BackupPayload.model_validate(parsed)
                    except ValidationError as exc:
                        first_err = exc.errors()[0].get("msg") if exc.errors() else str(exc)
                        raise ValueError(f"backup.json 配置校验失败: {first_err}") from exc
                    continue

                if len(parts) == 3 and parts[0] == "uploads" and parts[1] == "icons":
                    filename = parts[2]
                    if not _is_safe_backup_icon_name(filename):
                        skipped_files += 1
                        continue
                    data, total_extracted = _read_zip_member_bounded(
                        zf, info, MAX_ICON_BYTES, total_extracted
                    )
                    ext = filename.rsplit(".", 1)[-1].lower()
                    expected_ext = "jpg" if ext == "jpeg" else ext
                    detected_ext = detect_icon_magic_ext(data) if data else None
                    if not detected_ext or detected_ext != expected_ext:
                        skipped_files += 1
                        continue
                    target = (stage_icons_dir / filename).resolve()
                    target.relative_to(stage_icons_dir)
                    target.write_bytes(data)
                    continue

                if len(parts) == 3 and parts[0] == "uploads" and parts[1] == "wallpapers":
                    filename = parts[2]
                    if not SAFE_WALLPAPER_NAME_RE.match(filename):
                        skipped_files += 1
                        continue
                    data, total_extracted = _read_zip_member_bounded(
                        zf, info, MAX_WALLPAPER_BYTES, total_extracted
                    )
                    ext = filename.rsplit(".", 1)[-1].lower()
                    expected_ext = "jpg" if ext == "jpeg" else ext
                    detected_ext = detect_wallpaper_magic_ext(data) if data else None
                    if not detected_ext or detected_ext != expected_ext:
                        skipped_files += 1
                        continue
                    target = (stage_wallpapers_dir / filename).resolve()
                    target.relative_to(stage_wallpapers_dir)
                    target.write_bytes(data)
                    continue

                skipped_files += 1
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, RuntimeError) as exc:
        raise ValueError(f"无效或损坏的 ZIP 备份包: {exc}") from exc

    if backup_payload is None:
        raise ValueError("压缩包中缺少 backup.json 配置文件")

    return backup_payload, skipped_files


def _files_identical(src: Path, dst: Path) -> bool:
    try:
        if not dst.is_file():
            return False
        if src.stat().st_size != dst.stat().st_size:
            return False
        with src.open("rb") as f1, dst.open("rb") as f2:
            while True:
                b1 = f1.read(ARCHIVE_READ_CHUNK_BYTES)
                b2 = f2.read(ARCHIVE_READ_CHUNK_BYTES)
                if b1 != b2:
                    return False
                if not b1:
                    return True
    except OSError:
        return False


def _move_staged_dir(src_dir: Path, dst_dir: Path) -> int:
    dst_root = dst_dir.resolve()
    count = 0
    if not src_dir.is_dir():
        return 0
    for src_file in sorted(src_dir.iterdir(), key=lambda p: p.name):
        if not src_file.is_file():
            continue
        target = (dst_dir / src_file.name).resolve()
        target.relative_to(dst_root)
        if _files_identical(src_file, target):
            _safe_unlink_path(src_file)
            count += 1
            continue
        try:
            os.replace(src_file, target)
        except OSError as exc:
            if exc.errno == errno.EXDEV:
                shutil.move(str(src_file), str(target))
            else:
                raise
        count += 1
    return count


def _commit_staged_uploads(stage_dir: Path) -> tuple[int, int]:
    ensure_directories()
    icons_restored = _move_staged_dir(stage_dir / "icons", ICONS_DIR)
    wallpapers_restored = _move_staged_dir(stage_dir / "wallpapers", WALLPAPERS_DIR)
    return icons_restored, wallpapers_restored


@router.get("/api/settings")
async def get_settings():
    result = dict(DEFAULT_SETTINGS)
    async with get_db() as db:
        async with db.execute("SELECT key, value FROM settings") as cur:
            rows = await cur.fetchall()
            for row in rows:
                result[row["key"]] = row["value"]
    return result


@router.put("/api/settings")
async def update_settings(payload: dict[str, SettingValue]):
    normalized_entries: list[tuple[str, str]] = []
    for raw_key, value in payload.items():
        key = str(raw_key)
        if key not in ALLOWED_SETTING_KEYS:
            raise HTTPException(status_code=422, detail=f"不支持的配置项: {key}")
        normalized_value = _validate_setting_entry(key, _normalize_setting_value(value))
        normalized_entries.append((key, normalized_value))

    async with get_db() as db:
        try:
            for key, normalized_value in normalized_entries:
                await db.execute(
                    """
                    INSERT INTO settings (key, value) VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (key, normalized_value),
                )
            await db.commit()
        except Exception as exc:
            await db.rollback()
            raise HTTPException(status_code=500, detail=f"配置保存失败: {exc}") from exc

    return await get_settings()


@router.get("/api/backup/export")
async def export_backup():
    return await _collect_backup_data(version=1)


@router.get("/api/backup/export-archive")
async def export_backup_archive():
    backup_data = await _collect_backup_data(version=2)
    archive_path = await asyncio.to_thread(_build_backup_archive_file, backup_data)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    download_name = f"catpapadog-navpanel-backup-{stamp}.zip"
    return FileResponse(
        path=str(archive_path),
        media_type="application/zip",
        filename=download_name,
        headers={"Cache-Control": "no-store"},
        background=BackgroundTask(_safe_unlink_path, archive_path),
    )


@router.post("/api/backup/import")
async def import_backup(payload: BackupPayload):
    return await _restore_backup_payload(payload)


@router.post("/api/backup/import-archive")
async def import_backup_archive(file: UploadFile = File(...)):
    ensure_directories()
    tmp_upload_path: Path | None = None
    stage_dir: Path | None = None

    try:
        fd, tmp_upload_str = tempfile.mkstemp(
            prefix="catpapadog-navpanel-upload-",
            suffix=".zip",
            dir=str(DATA_DIR),
        )
        os.close(fd)
        tmp_upload_path = Path(tmp_upload_str)

        total_size = 0
        with tmp_upload_path.open("wb") as dst:
            while True:
                chunk = await file.read(UPLOAD_READ_CHUNK_BYTES)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > MAX_BACKUP_ARCHIVE_BYTES:
                    raise HTTPException(
                        status_code=400, detail="完整备份包大小不能超过 100MB"
                    )
                await asyncio.to_thread(dst.write, chunk)

        if total_size == 0:
            raise HTTPException(status_code=400, detail="上传的备份文件为空")

        stage_dir = Path(
            tempfile.mkdtemp(prefix=".backup-stage-", dir=str(DATA_DIR))
        )

        try:
            payload, skipped_files = await asyncio.to_thread(
                _extract_and_stage_archive, tmp_upload_path, stage_dir
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        db_result = await _restore_backup_payload(payload)

        try:
            icons_restored, wallpapers_restored = await asyncio.to_thread(
                _commit_staged_uploads, stage_dir
            )
        except OSError as exc:
            raise HTTPException(
                status_code=500, detail=f"配置已恢复，但写入本地资源文件失败: {exc}"
            ) from exc

        return {
            **db_result,
            "icons_restored": icons_restored,
            "wallpapers_restored": wallpapers_restored,
            "skipped_files": skipped_files,
        }
    finally:
        await file.close()
        if tmp_upload_path is not None:
            _safe_unlink_path(tmp_upload_path)
        if stage_dir is not None:
            shutil.rmtree(stage_dir, ignore_errors=True)

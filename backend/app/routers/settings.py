from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import DEFAULT_SETTINGS, get_db
from app.routers.system import invalidate_probe_cache
from app.schemas import BackupPayload, SettingValue, normalize_host_input, validate_http_url

router = APIRouter(tags=["settings"])

ALLOWED_SETTING_KEYS = frozenset(DEFAULT_SETTINGS.keys())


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
        "version": 1,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "groups": groups,
        "items": items,
        "settings": settings,
    }


@router.post("/api/backup/import")
async def import_backup(payload: BackupPayload):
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

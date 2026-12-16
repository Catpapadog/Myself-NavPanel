from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import DEFAULT_SETTINGS, get_db
from app.routers.system import invalidate_probe_cache
from app.schemas import BackupPayload, SettingValue

router = APIRouter(tags=["settings"])


def _normalize_setting_value(val: SettingValue) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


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
    async with get_db() as db:
        try:
            for key, value in payload.items():
                await db.execute(
                    """
                    INSERT INTO settings (key, value) VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (str(key), _normalize_setting_value(value)),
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
            SELECT id, group_id, title, subtitle, url, icon_type, icon_value,
                   icon_color, size, sort_order, check_status, open_in_new_tab,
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
                            id, group_id, title, subtitle, url, icon_type, icon_value,
                            icon_color, size, sort_order, check_status, open_in_new_tab,
                            card_type, widget_config
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item.id,
                            group_id,
                            item.title,
                            item.subtitle,
                            item.url,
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
                            group_id, title, subtitle, url, icon_type, icon_value,
                            icon_color, size, sort_order, check_status, open_in_new_tab,
                            card_type, widget_config
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            group_id,
                            item.title,
                            item.subtitle,
                            item.url,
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
            merged_settings.update(
                {
                    str(k): _normalize_setting_value(v)
                    for k, v in payload.settings.items()
                }
            )
            for key, value in merged_settings.items():
                await db.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?)",
                    (key, value),
                )

            await db.commit()
            invalidate_probe_cache()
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

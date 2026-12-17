from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.database import get_db
from app.routers.system import evict_probe_cache_item, invalidate_probe_cache
from app.schemas import (
    SERVICE_CARD_SIZES,
    WIDGET_CARD_SIZES,
    ItemCreate,
    ItemOut,
    ItemReorderEntry,
    ItemUpdate,
    validate_http_url,
    validate_local_icon_value,
)

router = APIRouter(prefix="/api/items", tags=["items"])


ITEM_SELECT_COLUMNS = (
    "id, group_id, title, subtitle, url, COALESCE(alt_url, '') AS alt_url, "
    "icon_type, icon_value, icon_color, size, sort_order, check_status, open_in_new_tab, "
    "COALESCE(card_type, 'service') AS card_type, "
    "COALESCE(widget_config, '{}') AS widget_config"
)


@router.get("", response_model=list[ItemOut])
async def list_items(group_id: Optional[int] = Query(default=None)):
    async with get_db() as db:
        if group_id is not None:
            query = (
                f"SELECT {ITEM_SELECT_COLUMNS} "
                "FROM items WHERE group_id = ? ORDER BY sort_order ASC, id ASC"
            )
            params = (group_id,)
        else:
            query = (
                f"SELECT {ITEM_SELECT_COLUMNS} "
                "FROM items ORDER BY sort_order ASC, id ASC"
            )
            params = ()

        async with db.execute(query, params) as cur:
            rows = await cur.fetchall()
            return [dict(row) for row in rows]


async def _next_sort_order(db, group_id: Optional[int]) -> int:
    if group_id is None:
        async with db.execute(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM items WHERE group_id IS NULL"
        ) as cur:
            return (await cur.fetchone())[0]
    async with db.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM items WHERE group_id = ?",
        (group_id,),
    ) as cur:
        return (await cur.fetchone())[0]


@router.post("", response_model=ItemOut, status_code=201)
async def create_item(payload: ItemCreate):
    async with get_db() as db:
        if payload.group_id is not None:
            async with db.execute(
                "SELECT id FROM groups WHERE id = ?", (payload.group_id,)
            ) as cur:
                if not await cur.fetchone():
                    raise HTTPException(status_code=400, detail="指定的分类不存在")

        sort_order = (
            payload.sort_order
            if payload.sort_order is not None
            else await _next_sort_order(db, payload.group_id)
        )

        cur = await db.execute(
            """
            INSERT INTO items (
                group_id, title, subtitle, url, alt_url, icon_type, icon_value,
                icon_color, size, sort_order, check_status, open_in_new_tab,
                card_type, widget_config
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.group_id,
                payload.title,
                payload.subtitle,
                payload.url,
                payload.alt_url,
                payload.icon_type,
                payload.icon_value,
                payload.icon_color,
                payload.size,
                sort_order,
                payload.check_status,
                payload.open_in_new_tab,
                payload.card_type,
                payload.widget_config,
            ),
        )
        item_id = cur.lastrowid
        await db.commit()
        if payload.card_type == "service" and payload.check_status == 1:
            invalidate_probe_cache()

        async with db.execute(
            f"SELECT {ITEM_SELECT_COLUMNS} FROM items WHERE id = ?",
            (item_id,),
        ) as row_cur:
            return dict(await row_cur.fetchone())


@router.put("/reorder")
async def reorder_items(entries: list[ItemReorderEntry]):
    if not entries:
        return {"ok": True, "updated": 0}

    target_group_ids = {
        entry.group_id
        for entry in entries
        if "group_id" in entry.model_fields_set and entry.group_id is not None
    }

    async with get_db() as db:
        if target_group_ids:
            placeholders = ",".join("?" for _ in target_group_ids)
            async with db.execute(
                f"SELECT id FROM groups WHERE id IN ({placeholders})",
                tuple(target_group_ids),
            ) as cur:
                existing_ids = {row["id"] for row in await cur.fetchall()}
            if existing_ids != target_group_ids:
                raise HTTPException(status_code=400, detail="目标分类不存在")

        with_group: list[tuple[int, Optional[int], int]] = []
        order_only: list[tuple[int, int]] = []
        for entry in entries:
            if "group_id" in entry.model_fields_set:
                with_group.append((entry.sort_order, entry.group_id, entry.id))
            else:
                order_only.append((entry.sort_order, entry.id))

        try:
            if with_group:
                await db.executemany(
                    "UPDATE items SET sort_order = ?, group_id = ? WHERE id = ?",
                    with_group,
                )
            if order_only:
                await db.executemany(
                    "UPDATE items SET sort_order = ? WHERE id = ?",
                    order_only,
                )
            await db.commit()
        except Exception as exc:
            await db.rollback()
            raise HTTPException(status_code=500, detail=f"排序更新失败: {exc}") from exc

    return {"ok": True, "updated": len(entries)}


@router.put("/{item_id}", response_model=ItemOut)
async def update_item(item_id: int, payload: ItemUpdate):
    async with get_db() as db:
        async with db.execute(
            f"SELECT {ITEM_SELECT_COLUMNS} FROM items WHERE id = ?",
            (item_id,),
        ) as cur:
            existing = await cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="服务卡片不存在")

        updates = payload.model_dump(exclude_unset=True)
        if "group_id" in updates and updates["group_id"] is not None:
            async with db.execute(
                "SELECT id FROM groups WHERE id = ?", (updates["group_id"],)
            ) as cur:
                if not await cur.fetchone():
                    raise HTTPException(status_code=400, detail="指定的分类不存在")

        # When moving to another group without specifying sort_order, append to target group
        if (
            "group_id" in updates
            and updates["group_id"] != existing["group_id"]
            and "sort_order" not in updates
        ):
            updates["sort_order"] = await _next_sort_order(db, updates["group_id"])

        merged = dict(existing)
        merged.update(updates)
        merged["card_type"] = merged.get("card_type") or "service"
        merged["widget_config"] = (
            merged.get("widget_config")
            if merged.get("widget_config") is not None
            else "{}"
        )

        if merged["card_type"] == "service":
            if merged.get("size") not in SERVICE_CARD_SIZES:
                raise HTTPException(status_code=422, detail="服务卡片仅支持 1x1 / 2x1 / 1x2 / 2x2 尺寸")
            if not (merged.get("url") or "").strip():
                raise HTTPException(status_code=422, detail="服务卡片的访问地址不能为空")
            try:
                validate_http_url(merged["url"].strip())
                if (merged.get("alt_url") or "").strip():
                    validate_http_url(merged["alt_url"].strip(), "远程访问地址")
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            merged["alt_url"] = (merged.get("alt_url") or "").strip()
        else:
            if merged.get("size") not in WIDGET_CARD_SIZES:
                merged["size"] = "1x2"
            merged["alt_url"] = ""
            merged["check_status"] = 0

        if merged.get("icon_type") == "local":
            try:
                validate_local_icon_value((merged.get("icon_value") or "").strip())
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

        await db.execute(
            """
            UPDATE items
            SET group_id = ?, title = ?, subtitle = ?, url = ?, alt_url = ?, icon_type = ?,
                icon_value = ?, icon_color = ?, size = ?, sort_order = ?,
                check_status = ?, open_in_new_tab = ?, card_type = ?, widget_config = ?
            WHERE id = ?
            """,
            (
                merged["group_id"],
                merged["title"],
                merged["subtitle"],
                merged["url"],
                merged["alt_url"],
                merged["icon_type"],
                merged["icon_value"],
                merged["icon_color"],
                merged["size"],
                merged["sort_order"],
                merged["check_status"],
                merged["open_in_new_tab"],
                merged["card_type"],
                merged["widget_config"],
                item_id,
            ),
        )
        await db.commit()
        url_changed = "url" in updates and merged["url"] != existing["url"]
        check_changed = "check_status" in updates and merged["check_status"] != existing["check_status"]
        type_changed = "card_type" in updates and merged["card_type"] != existing["card_type"]
        if url_changed or check_changed or type_changed:
            if merged["card_type"] == "service" and merged["check_status"] == 1:
                invalidate_probe_cache()
            else:
                evict_probe_cache_item(item_id)

        async with db.execute(
            f"SELECT {ITEM_SELECT_COLUMNS} FROM items WHERE id = ?",
            (item_id,),
        ) as cur:
            return dict(await cur.fetchone())


@router.delete("/{item_id}")
async def delete_item(item_id: int):
    async with get_db() as db:
        cur = await db.execute("DELETE FROM items WHERE id = ?", (item_id,))
        await db.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="服务卡片不存在")
        evict_probe_cache_item(item_id)
        return {"ok": True, "id": item_id}

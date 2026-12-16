from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.database import get_db
from app.routers.system import invalidate_probe_cache
from app.schemas import ItemCreate, ItemOut, ItemReorderEntry, ItemUpdate

router = APIRouter(prefix="/api/items", tags=["items"])


ITEM_SELECT_COLUMNS = (
    "id, group_id, title, subtitle, url, icon_type, icon_value, "
    "icon_color, size, sort_order, check_status, open_in_new_tab, "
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
                group_id, title, subtitle, url, icon_type, icon_value,
                icon_color, size, sort_order, check_status, open_in_new_tab,
                card_type, widget_config
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.group_id,
                payload.title,
                payload.subtitle,
                payload.url,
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

    async with get_db() as db:
        try:
            await db.executemany(
                "UPDATE items SET sort_order = ? WHERE id = ?",
                [(entry.sort_order, entry.id) for entry in entries],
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
            if not (merged.get("url") or "").strip():
                raise HTTPException(status_code=422, detail="服务卡片的访问地址不能为空")
        else:
            merged["check_status"] = 0

        await db.execute(
            """
            UPDATE items
            SET group_id = ?, title = ?, subtitle = ?, url = ?, icon_type = ?,
                icon_value = ?, icon_color = ?, size = ?, sort_order = ?,
                check_status = ?, open_in_new_tab = ?, card_type = ?, widget_config = ?
            WHERE id = ?
            """,
            (
                merged["group_id"],
                merged["title"],
                merged["subtitle"],
                merged["url"],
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
        if "url" in updates or "check_status" in updates or "card_type" in updates:
            invalidate_probe_cache()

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
        invalidate_probe_cache()
        return {"ok": True, "id": item_id}

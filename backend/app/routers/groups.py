from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.schemas import GroupCreate, GroupOut, GroupReorderEntry, GroupUpdate

router = APIRouter(prefix="/api/groups", tags=["groups"])


@router.get("", response_model=list[GroupOut])
async def list_groups():
    async with get_db() as db:
        async with db.execute(
            "SELECT id, name, sort_order FROM groups ORDER BY sort_order ASC, id ASC"
        ) as cur:
            rows = await cur.fetchall()
            return [dict(row) for row in rows]


@router.post("", response_model=GroupOut, status_code=201)
async def create_group(payload: GroupCreate):
    async with get_db() as db:
        sort_order = payload.sort_order
        if sort_order is None:
            async with db.execute(
                "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM groups"
            ) as cur:
                sort_order = (await cur.fetchone())[0]

        cur = await db.execute(
            "INSERT INTO groups (name, sort_order) VALUES (?, ?)",
            (payload.name.strip(), sort_order),
        )
        group_id = cur.lastrowid
        await db.commit()

        async with db.execute(
            "SELECT id, name, sort_order FROM groups WHERE id = ?",
            (group_id,),
        ) as row_cur:
            return dict(await row_cur.fetchone())


@router.put("/reorder")
async def reorder_groups(entries: list[GroupReorderEntry]):
    if not entries:
        return {"ok": True, "updated": 0}

    async with get_db() as db:
        try:
            await db.executemany(
                "UPDATE groups SET sort_order = ? WHERE id = ?",
                [(entry.sort_order, entry.id) for entry in entries],
            )
            await db.commit()
        except Exception as exc:
            await db.rollback()
            raise HTTPException(status_code=500, detail=f"分类排序更新失败: {exc}") from exc

    return {"ok": True, "updated": len(entries)}


@router.put("/{group_id}", response_model=GroupOut)
async def update_group(group_id: int, payload: GroupUpdate):
    async with get_db() as db:
        async with db.execute(
            "SELECT id, name, sort_order FROM groups WHERE id = ?",
            (group_id,),
        ) as cur:
            existing = await cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="分类不存在")

        name = payload.name.strip() if payload.name is not None else existing["name"]
        sort_order = (
            payload.sort_order
            if payload.sort_order is not None
            else existing["sort_order"]
        )

        await db.execute(
            "UPDATE groups SET name = ?, sort_order = ? WHERE id = ?",
            (name, sort_order, group_id),
        )
        await db.commit()

        async with db.execute(
            "SELECT id, name, sort_order FROM groups WHERE id = ?",
            (group_id,),
        ) as cur:
            return dict(await cur.fetchone())


@router.delete("/{group_id}")
async def delete_group(group_id: int):
    async with get_db() as db:
        cur = await db.execute("DELETE FROM groups WHERE id = ?", (group_id,))
        await db.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="分类不存在")
        return {"ok": True, "id": group_id}

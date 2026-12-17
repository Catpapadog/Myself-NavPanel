from contextlib import asynccontextmanager
from typing import AsyncIterator

import aiosqlite

from app.config import DB_PATH, ensure_directories

DEFAULT_SETTINGS: dict[str, str] = {
    "site_title": "catpapadog-navpanel",
    "theme": "dark",
    "density": "compact",
    "show_stats": "true",
    "search_engine": "https://www.google.com/search?q=",
    "lan_host": "",
    "remote_host": "",
    "clock_screensaver": '{"style":"flip","wallpaperType":"preset","wallpaperPreset":"aurora","wallpaperUrl":"","overlayOpacity":32,"backgroundBlur":0,"use24Hour":true,"showSeconds":true,"showDate":true,"showSiteBadge":true,"clockScale":"lg","accentColor":"#FFFFFF","burnInProtection":false,"keepAwake":true}',
}

SEED_GROUPS = [
    ("核心服务", 0),
    ("影音娱乐", 1),
    ("系统工具", 2),
]

# (group_index, title, subtitle, url, icon_type, icon_value, icon_color, size, sort_order, check_status, open_in_new_tab, card_type, widget_config)
SEED_ITEMS = [
    (0, "NAS 管理面板", "系统与存储总控", "http://192.168.1.10:5000", "lucide", "Server", "#3B82F6", "2x1", 0, 1, 1, "service", "{}"),
    (0, "Portainer", "Docker 容器编排", "http://192.168.1.10:9000", "lucide", "Container", "#0EA5E9", "1x1", 1, 1, 1, "service", "{}"),
    (0, "私有网盘", "文件浏览与同步", "http://192.168.1.10:5244", "lucide", "FolderOpen", "#10B981", "1x1", 2, 1, 1, "service", "{}"),
    (0, "系统状态", "", "", "lucide", "Activity", "#3B82F6", "1x2", 3, 0, 0, "widget_stats", '{"refresh_interval": 10}'),
    (1, "Jellyfin", "家庭影院媒体库", "http://192.168.1.10:8096", "lucide", "Film", "#8B5CF6", "2x1", 0, 1, 1, "service", "{}"),
    (1, "Immich 相册", "照片与视频备份", "http://192.168.1.10:2283", "lucide", "Image", "#EC4899", "1x1", 1, 1, 1, "service", "{}"),
    (2, "qBittorrent", "PT / BT 下载中心", "http://192.168.1.10:8080", "lucide", "Download", "#F59E0B", "1x1", 0, 1, 1, "service", "{}"),
    (2, "AdGuard Home", "局域网 DNS 过滤", "http://192.168.1.10:3000", "lucide", "Shield", "#22C55E", "1x1", 1, 1, 1, "service", "{}"),
]


@asynccontextmanager
async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    ensure_directories()
    conn = await aiosqlite.connect(DB_PATH, timeout=10.0)
    conn.row_factory = aiosqlite.Row
    try:
        await conn.execute("PRAGMA busy_timeout=5000;")
        await conn.execute("PRAGMA foreign_keys=ON;")
        yield conn
    finally:
        await conn.close()


async def init_db() -> None:
    ensure_directories()
    async with get_db() as db:
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                sort_order INTEGER DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER REFERENCES groups(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                subtitle TEXT DEFAULT '',
                url TEXT NOT NULL DEFAULT '',
                alt_url TEXT DEFAULT '',
                icon_type TEXT DEFAULT 'lucide',
                icon_value TEXT DEFAULT 'Globe',
                icon_color TEXT DEFAULT '#3B82F6',
                size TEXT DEFAULT '1x1',
                sort_order INTEGER DEFAULT 0,
                check_status INTEGER DEFAULT 1,
                open_in_new_tab INTEGER DEFAULT 1,
                card_type TEXT DEFAULT 'service',
                widget_config TEXT DEFAULT '{}'
            )
            """
        )

        # Incremental schema migration for existing nav.db
        async with db.execute("PRAGMA table_info(items)") as cursor:
            item_columns = {row["name"] for row in await cursor.fetchall()}
        if "card_type" not in item_columns:
            await db.execute(
                "ALTER TABLE items ADD COLUMN card_type TEXT DEFAULT 'service'"
            )
        if "widget_config" not in item_columns:
            await db.execute(
                "ALTER TABLE items ADD COLUMN widget_config TEXT DEFAULT '{}'"
            )
        if "alt_url" not in item_columns:
            await db.execute(
                "ALTER TABLE items ADD COLUMN alt_url TEXT DEFAULT ''"
            )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        # Insert default settings if missing
        for key, value in DEFAULT_SETTINGS.items():
            await db.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )

        # Seed sample data only when both groups and items are empty
        async with db.execute("SELECT COUNT(*) FROM groups") as cursor:
            group_count = (await cursor.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM items") as cursor:
            item_count = (await cursor.fetchone())[0]

        if group_count == 0 and item_count == 0:
            group_ids: list[int] = []
            for name, sort_order in SEED_GROUPS:
                cur = await db.execute(
                    "INSERT INTO groups (name, sort_order) VALUES (?, ?)",
                    (name, sort_order),
                )
                group_ids.append(cur.lastrowid)

            for (
                group_idx,
                title,
                subtitle,
                url,
                icon_type,
                icon_value,
                icon_color,
                size,
                sort_order,
                check_status,
                open_in_new_tab,
                card_type,
                widget_config,
            ) in SEED_ITEMS:
                await db.execute(
                    """
                    INSERT INTO items (
                        group_id, title, subtitle, url, icon_type, icon_value,
                        icon_color, size, sort_order, check_status, open_in_new_tab,
                        card_type, widget_config
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        group_ids[group_idx],
                        title,
                        subtitle,
                        url,
                        icon_type,
                        icon_value,
                        icon_color,
                        size,
                        sort_order,
                        check_status,
                        open_in_new_tab,
                        card_type,
                        widget_config,
                    ),
                )

        await db.commit()

# catpapadog-navpanel 接口与数据协作文档

> 本文档严格依据当前项目源码生成，供后续功能扩展与多人协作直接查阅。

---

## 1. 数据存储与表结构

### 1.1 `/data` 目录结构

存储根目录由环境变量 `DATA_DIR` 指定（本地默认 `./data`，Docker 部署为 `/data`），应用启动时通过 `ensure_directories()` 自动创建：

```text
/data
├── nav.db              # SQLite 主数据库（启用 WAL 模式与外键约束；运行时可能生成 nav.db-wal / nav.db-shm）
└── uploads/            # 静态资源挂载目录（FastAPI 挂载路径：/uploads）
    └── icons/          # 自动抓取或手动上传的图标文件，按内容 MD5 命名（<md5>.<ext>）
```

> 说明：系统监控接口读取的磁盘目录由 `MONITOR_DISK_PATH` 控制，未设置时默认回退到 `DATA_DIR`。

---

### 1.2 SQLite (`nav.db`) 表结构

数据库连接每次开启 `PRAGMA journal_mode=WAL;` 与 `PRAGMA foreign_keys=ON;`。`init_db()` 建表后会自动通过 `PRAGMA table_info(items)` 检查并执行增量迁移（缺失时自动补充 `card_type` 与 `widget_config` 列，平滑兼容旧版 `nav.db`）。当 `groups` 与 `items` 同时为空时，`init_db()` 会自动写入 3 个默认分类与 8 张预置卡片（7 个示例服务卡片 + 1 张归属“核心服务”的 `1x2` 系统状态小组件）。

#### `groups`（服务分类表）

| 字段名 | SQLite 类型 | 约束 / 默认值 | 业务含义 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 分类主键 ID |
| `name` | `TEXT` | `NOT NULL` | 分类名称（接口校验去首尾空白后 1~64 字符） |
| `sort_order` | `INTEGER` | `DEFAULT 0` | 分类排序权重（升序排列；新建未传时自动取 `MAX(sort_order) + 1`） |

#### `items`（服务卡片表）

| 字段名 | SQLite 类型 | 约束 / 默认值 | 业务含义 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 卡片主键 ID |
| `group_id` | `INTEGER` | `REFERENCES groups(id) ON DELETE SET NULL` | 所属分类 ID；允许为 `NULL`（未分类），删除分类时自动置空 |
| `title` | `TEXT` | `NOT NULL` | 卡片标题（接口校验去首尾空白后 1~80 字符） |
| `subtitle` | `TEXT` | `DEFAULT ''` | 卡片副标题/说明（接口校验去首尾空白后 ≤ 120 字符） |
| `url` | `TEXT` | `NOT NULL DEFAULT ''` | 服务跳转及探活地址（`card_type == 'service'` 时接口校验去首尾空白后 1~1024 字符；小组件允许为 `""`） |
| `icon_type` | `TEXT` | `DEFAULT 'lucide'` | 图标类型：`'lucide'`（内置图标）或 `'local'`（本地图片 URL） |
| `icon_value` | `TEXT` | `DEFAULT 'Globe'` | Lucide 图标名（如 `'Server'`）或本地图标路径（如 `'/uploads/icons/xxx.png'`），1~512 字符 |
| `icon_color` | `TEXT` | `DEFAULT '#3B82F6'` | 图标与卡片强调色（HEX/颜色字符串，1~32 字符） |
| `size` | `TEXT` | `DEFAULT '1x1'` | Bento 卡片栅格尺寸：`'1x1'` \| `'2x1'` \| `'1x2'` \| `'2x2'`（`widget_stats` 固定为 `'1x2'`） |
| `sort_order` | `INTEGER` | `DEFAULT 0` | 同分组内排序权重（升序排列；新建未传时取目标分组 `MAX(sort_order) + 1`） |
| `check_status` | `INTEGER` | `DEFAULT 1` | 是否参与在线状态探活：`1` 启用，`0` 关闭（`card_type != 'service'` 时强制为 `0`） |
| `open_in_new_tab` | `INTEGER` | `DEFAULT 1` | 点击是否在新标签页打开：`1` 是，`0` 否 |
| `card_type` | `TEXT` | `DEFAULT 'service'` | 卡片类型：`'service'`（普通服务入口）或 `'widget_stats'`（`1x2` 系统状态小组件） |
| `widget_config` | `TEXT` | `DEFAULT '{}'` | 小组件 JSON 配置字符串（如 `'{"refresh_interval": 10}'`，`0` 表示仅手动刷新） |

#### `settings`（全局配置键值表）

| 字段名 | SQLite 类型 | 约束 / 默认值 | 业务含义 |
| --- | --- | --- | --- |
| `key` | `TEXT` | `PRIMARY KEY` | 配置键名 |
| `value` | `TEXT` | `NOT NULL` | 配置值（统一以字符串落库；写入时布尔值转 `"true"` / `"false"`） |

`init_db()` 默认初始化的预置键值（`DEFAULT_SETTINGS`）：

| `key` | 默认 `value` | 业务含义 |
| --- | --- | --- |
| `site_title` | `"catpapadog-navpanel"` | 站点/面板标题 |
| `theme` | `"dark"` | 界面主题（`"dark"` / `"light"`） |
| `density` | `"compact"` | 卡片布局密度（如 `"compact"` / `"comfortable"`） |
| `show_stats` | `"true"` | （历史兼容保留键，前端已由独立 `WidgetStatsCard` 网格小组件替代） |
| `search_engine` | `"https://www.google.com/search?q="` | 顶栏外部搜索引擎前缀 URL |

---

## 2. 后端接口总览表

> 静态挂载说明：除下述 `/api/...` 接口外，后端还将 `/data/uploads` 挂载至 `/uploads`（用于访问图标文件），并在存在前端构建产物时将 `frontend/dist/assets` 挂载至 `/assets` 及提供 SPA Fallback。

### 2.1 分类管理（`/api/groups`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/groups` | 获取全部分类列表 | 无 | `[{"id": 1, "name": "核心服务", "sort_order": 0}]` | 按 `sort_order ASC, id ASC` 排序 |
| `POST` | `/api/groups` | 新建服务分类 | `{"name": "开发工具", "sort_order": 3}`（`sort_order` 可选） | `{"id": 4, "name": "开发工具", "sort_order": 3}` | 状态码 `201`；`name` 自动 `strip()`；未传 `sort_order` 时自动取 `MAX + 1` |
| `PUT` | `/api/groups/{group_id}` | 更新指定分类 | `{"name": "常用工具", "sort_order": 1}`（字段均可选） | `{"id": 4, "name": "常用工具", "sort_order": 1}` | 分类不存在返回 `404`（`"分类不存在"`）；仅覆盖传入的非 `null` 字段 |
| `DELETE` | `/api/groups/{group_id}` | 删除指定分类 | 路径参数 `group_id` | `{"ok": true, "id": 4}` | 分类不存在返回 `404`；受外键 `ON DELETE SET NULL` 影响，下属卡片 `group_id` 自动置为 `null` |

### 2.2 服务卡片管理（`/api/items`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/items` | 获取服务卡片列表 | 可选 Query：`?group_id=1` | `[{"id": 1, "group_id": 1, "title": "Portainer", "subtitle": "Docker 容器编排", "url": "http://192.168.1.10:9000", "icon_type": "lucide", "icon_value": "Container", "icon_color": "#0EA5E9", "size": "1x1", "sort_order": 1, "check_status": 1, "open_in_new_tab": 1, "card_type": "service", "widget_config": "{}"}]` | 按 `sort_order ASC, id ASC` 排序；传 `group_id` 时仅返回该分类卡片；缺失列值自动 `COALESCE` 回填默认值 |
| `POST` | `/api/items` | 新建服务卡片或系统组件 | `{"group_id": 1, "title": "系统状态", "url": "", "size": "1x2", "check_status": 0, "card_type": "widget_stats", "widget_config": "{\"refresh_interval\": 10}"}` | 同单条 `ItemOut` 结构（见上） | 状态码 `201`；`card_type == 'service'` 时校验 `url` 非空，非 `service` 时允许 `url=""` 且强制 `check_status=0`；校验 `group_id` 存在性（否则 `400`）；未传 `sort_order` 追加到目标组末尾；触发探活缓存失效 |
| `PUT` | `/api/items/reorder` | 批量更新卡片排序 | `[{"id": 2, "sort_order": 0}, {"id": 1, "sort_order": 1}]` | `{"ok": true, "updated": 2}` | 空数组直接返回 `updated: 0`；单事务批量更新，失败回滚并返回 `500` |
| `PUT` | `/api/items/{item_id}` | 更新服务卡片或系统组件 | `{"size": "2x1", "title": "新标题"}` 或 `{"widget_config": "{\"refresh_interval\": 30}"}`（支持部分更新） | 更新后的完整 `ItemOut` 对象 | 卡片不存在返回 `404`；合并后若 `card_type == 'service'` 校验 `url` 非空，非 `service` 时强制 `check_status=0`；修改 `group_id` 校验目标分类（否则 `400`）；修改 `url` / `check_status` / `card_type` 时使探活缓存失效 |
| `DELETE` | `/api/items/{item_id}` | 删除服务卡片 | 路径参数 `item_id` | `{"ok": true, "id": 1}` | 卡片不存在返回 `404`；触发探活缓存失效 |

### 2.3 配置与备份恢复（`/api/settings`、`/api/backup`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/settings` | 获取全量全局配置 | 无 | `{"site_title": "catpapadog-navpanel", "theme": "dark", "density": "compact", "show_stats": "true", "search_engine": "https://www.google.com/search?q="}` | 以 `DEFAULT_SETTINGS` 为底板合并数据库键值，所有 value 均为字符串 |
| `PUT` | `/api/settings` | 批量更新/新增配置项 | `{"theme": "light", "show_stats": false}`（值可为 `str \| int \| float \| bool`） | 更新后的完整配置对象（结构同 `GET /api/settings`，布尔转为 `"true"` / `"false"`） | 使用 `ON CONFLICT(key) DO UPDATE` 增量写入；异常回滚返回 `500` |
| `GET` | `/api/backup/export` | 导出全量配置备份 JSON | 无 | `{"version": 1, "exported_at": "2026-12-16T13:30:00+00:00", "groups": [...], "items": [{"id": 1, ..., "card_type": "service", "widget_config": "{}"}], "settings": {...}}` | `exported_at` 为 UTC ISO-8601 时间戳；`items` 完整包含 `card_type` 与 `widget_config` 字段；`settings` 已合并默认项 |
| `POST` | `/api/backup/import` | 全量导入并覆盖恢复 | `{"version": 1, "groups": [...], "items": [...], "settings": {...}}` | `{"ok": true, "groups": 3, "items": 8}` | 单事务清空并重建 `items`/`groups`/`settings`；兼容旧版无 `card_type`/`widget_config` 备份 JSON（自动回填 `'service'` 与 `'{}'`）；若 `card_type != 'service'` 允许 `url=""` 且强制 `check_status=0`；若 `item.group_id` 不在导入分类中则置 `null`；自动补齐 `DEFAULT_SETTINGS` 并使探活缓存失效；任意异常回滚并返回 `400` |

### 2.4 系统状态、探活与图标（`/api/system`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/system/status` | 获取宿主机资源占用 | 无 | `{"cpu_percent": 12.5, "memory_percent": 48.2, "disk_percent": 61.0, "disk_free_gb": 512.4}` | 通过 `asyncio.to_thread` 调用 `psutil`（CPU 采样间隔 `0.1s` 与内存实时读取；**仅对 `psutil.disk_usage(...)` 增加 60s 内存 TTL 缓存**，避免前端轮询影响 NAS 机械硬盘休眠；数值保留 1 位小数）；单项采集异常降级为 `null` |
| `GET` | `/api/system/probe` | 并发探测服务在线状态 | 可选 Query：`?force=1`（默认 `force=0`） | `{"1": true, "2": false}`（键为卡片 ID 字符串） | **内存缓存 TTL = 60s**（`force` 非 0 或卡片变更时强制刷新）；仅探测 `check_status = 1 AND COALESCE(card_type, 'service') = 'service'` 且 `url` 非空的卡片；先发 HTTP `HEAD`（允许重定向、忽略 TLS 校验、超时 `1.5s`、不走环境代理），遇 `405` 回退 `GET`，**HTTP 状态码 `< 500` 判为在线（`true`）**，`>= 500` 判为离线；HTTP 异常时回退 TCP 端口连通性探测（超时 `1.0s`，默认端口 443/80） |
| `POST` | `/api/system/fetch-icon` | 从目标服务 URL 自动抓取图标 | `{"url": "http://192.168.1.10:8096"}` | `{"icon_url": "/uploads/icons/<md5>.png"}` | 仅允许 `http`/`https`（否则 `400`）；内网/本地域名自动禁用环境代理；解析 HTML 前 100KB 的 `<link rel="*icon*">` 并追加 `/favicon.ico`，最多尝试前 6 个候选；限制单文件 `≤ 2MB`，通过魔数与 Content-Type 校验拒绝 HTML 错误页，失败返回 `400` |
| `POST` | `/api/system/upload-icon` | 手动上传本地图标文件 | `multipart/form-data`，字段名 `file` | `{"icon_url": "/uploads/icons/<md5>.png"}` | 仅允许扩展名 `png` / `jpg` / `jpeg` / `webp` / `svg` / `ico`，文件非空且 `≤ 2MB`；校验文件二进制魔数或 SVG 头防止伪造后缀（无效返回 `400`），按内容 MD5 去重保存 |

---

## 3. 前后端调用映射

所有前端请求封装在 `frontend/src/api/index.js` 的 `api` 对象中，统一由内部 `request()` 处理：`FormData` 直接透传，其余 `body` 自动序列化为 JSON；响应非 `2xx` 时优先提取后端 `detail` 字段并抛出 `Error`。

| 前端导出方法 | HTTP Method & 路径 | 说明 |
| --- | --- | --- |
| `api.getGroups()` | `GET /api/groups` | 获取全部分类 |
| `api.createGroup(payload)` | `POST /api/groups` | 创建分类 |
| `api.updateGroup(id, payload)` | `PUT /api/groups/{id}` | 修改分类名称或排序 |
| `api.deleteGroup(id)` | `DELETE /api/groups/{id}` | 删除分类 |
| `api.getItems(groupId)` | `GET /api/items` 或 `GET /api/items?group_id={groupId}` | `groupId` 非空时按分类过滤 |
| `api.createItem(payload)` | `POST /api/items` | 创建服务卡片 |
| `api.updateItem(id, payload)` | `PUT /api/items/{id}` | 更新服务卡片或切换卡片尺寸 |
| `api.deleteItem(id)` | `DELETE /api/items/{id}` | 删除服务卡片 |
| `api.reorderItems(entries)` | `PUT /api/items/reorder` | 拖拽排序后批量提交 `[{ id, sort_order }]` |
| `api.getSettings()` | `GET /api/settings` | 读取全局配置 |
| `api.updateSettings(payload)` | `PUT /api/settings` | 保存全局配置 / 切换主题 |
| `api.exportBackup()` | `GET /api/backup/export` | 导出全量 JSON 备份 |
| `api.importBackup(payload)` | `POST /api/backup/import` | 导入恢复 JSON 备份 |
| `api.getSystemStatus()` | `GET /api/system/status` | 轮询宿主机 CPU/内存/磁盘状态 |
| `api.probeServices(force = false)` | `GET /api/system/probe` 或 `GET /api/system/probe?force=1` | 批量获取/强制刷新服务在线状态 |
| `api.fetchIcon(url)` | `POST /api/system/fetch-icon` | 自动抓取远程服务图标 |
| `api.uploadIcon(file)` | `POST /api/system/upload-icon` | 通过 `FormData` 上传本地图标文件 |

---

## 4. 扩展开发约定

### 4.1 选型原则：`settings` 键值表 vs 扩展 `items.size` / 表字段

- **优先复用 `settings` 键值表**：适用于**全局级小组件或开关配置**（如顶栏组件显隐、天气城市代码、监控刷新间隔、搜索引擎扩展等）。`settings` 表与 `PUT /api/settings` 支持任意键值动态写入，且 `GET /api/backup/export` 与 `POST /api/backup/import` 会自动覆盖备份与恢复，**无需改动 SQLite 表结构**。注意前端读取布尔值时需兼容字符串 `"true"` / `"false"`。
- **扩展 `items.size`（或扩展 `items` 表）**：仅适用于**单张服务卡片维度**的展示形态或属性扩展。
  - 若仅增加新的栅格规格（如 `3x1`、`2x3`），只需扩展 Pydantic 枚举 `CardSize` 及前端网格映射，**同样无需改数据库 DDL**（`items.size` 在 SQLite 中为 `TEXT`）。
  - 若需为卡片绑定小组件类型或独立配置字段（如 `widget_type`、`widget_config`），则需修改 `items` 表结构并在 `init_db()` 中补充增量迁移逻辑（检查 `PRAGMA table_info(items)` 后执行 `ALTER TABLE`），同时在 `schemas.py`、`routers/items.py` 与 `routers/settings.py`（备份导出/导入 SQL）中同步读写新列。

### 4.2 同步修改文件清单

#### 场景 A：新增全局配置项 / 顶栏小组件

1. `backend/app/database.py`：在 `DEFAULT_SETTINGS` 中补充新键与默认字符串值。
2. `backend/app/routers/system.py`（若需新数据源）：新增 `/api/system/...` 接口；若独立新建路由模块，需在 `backend/app/main.py` 调用 `app.include_router(...)`。
3. `frontend/src/api/index.js`：若新增后端接口，在 `api` 对象中补充对应方法。
4. `frontend/src/App.vue`：在 `settings` 初始对象及展示控制逻辑中接入新配置键。
5. `frontend/src/components/SettingsDrawer.vue`：在 `localSettings`、表单控件及保存提交逻辑中暴露设置项。
6. `frontend/src/components/TopBentoBar.vue`（或新建对应组件）：实现小组件 UI 与交互渲染。

#### 场景 B：扩展卡片 `items.size` 规格

1. `backend/app/schemas.py`：更新 `CardSize = Literal[...]`（`ItemCreate`、`ItemUpdate`、`BackupItem` 均自动生效）。
2. `frontend/src/components/ServiceCard.vue`：更新 `SIZE_ORDER`、`SIZE_LABELS`、`gridSpanClass` 及布局样式 `cardLayoutClass`。
3. `frontend/src/components/ItemModal.vue`：更新 `SIZE_OPTIONS` 选项与预览尺寸样式。
4. `frontend/src/App.vue`：更新 `CARD_SIZE_ORDER`（编辑模式下点击切换卡片尺寸的循环数组）。

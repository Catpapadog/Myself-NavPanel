# catpapadog-navpanel 接口与数据协作文档

> 本文档严格依据当前项目源码（`v1.2.5`）编写，覆盖全部数据表结构、环境变量、26 个后端 API 接口、静态安全策略及前后端调用映射，供后续功能扩展与维护直接查阅。

---

## 1. 数据存储、环境变量与表结构

### 1.1 `/data` 目录结构与核心环境变量

存储根目录由环境变量 `DATA_DIR` 指定（本地默认 `./data`，Docker 部署为 `/data`），应用启动时通过 `ensure_directories()` 自动创建：

```text
/data
├── nav.db                  # SQLite 主数据库（启用 WAL 模式与外键约束；运行时可能生成 nav.db-wal / nav.db-shm）
└── uploads/                # 静态资源挂载目录（FastAPI 挂载路径：/uploads）
    ├── icons/              # 自动抓取或手动上传的服务图标，按内容 MD5 命名（<md5>.<ext>）
    └── wallpapers/         # 时钟屏保自定义上传壁纸，按内容 MD5 命名（<md5>.<ext>）
```

核心环境变量：

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `DATA_DIR` | `./data`（容器内 `/data`） | 数据库与上传资源持久化根目录 |
| `MONITOR_DISK_PATH` | 回退至 `DATA_DIR` | 磁盘监控路径，支持英文逗号 `,` 分隔多个挂载路径；支持可选自定义名称（如 `存储1:/nas-vol1,存储2:/data` 或 `机械盘=/nas-vol1`，安全兼容 Windows 盘符）；后端按设备号 `st_dev` 去重，单路径默认名 `"存储空间"`，多路径未命名时自动编号 `"存储 1"`、`"存储 2"` |
| `FRONTEND_DIST_DIR` | `<repo>/frontend/dist` | 前端构建产物静态目录（容器内为 `/app/frontend/dist`） |

---

### 1.2 SQLite (`nav.db`) 表结构

- `init_db()` 启动时一次性开启 `PRAGMA journal_mode=WAL;`，每次数据库连接设置 `timeout=10.0`、`PRAGMA busy_timeout=5000;` 与 `PRAGMA foreign_keys=ON;`。
- `init_db()` 建表后自动通过 `PRAGMA table_info(items)` 检查并执行增量迁移，缺失时自动补充 `card_type`、`widget_config`、`alt_url` 列，平滑兼容旧版 `nav.db`。
- 当 `groups` 与 `items` 同时为空时，`init_db()` 自动写入 3 个默认分类与 8 张预置卡片（7 个示例服务卡片 + 1 张归属“核心服务”的 `1x2` 系统状态小组件）。

#### `groups`（服务分类表）

| 字段名 | SQLite 类型 | 约束 / 默认值 | 业务含义 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 分类主键 ID |
| `name` | `TEXT` | `NOT NULL` | 分类名称（去首尾空白后 1~64 字符） |
| `sort_order` | `INTEGER` | `DEFAULT 0` | 分类排序权重（升序排列；新建未传时自动取 `MAX(sort_order) + 1`） |

#### `items`（服务卡片表）

| 字段名 | SQLite 类型 | 约束 / 默认值 | 业务含义 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 卡片主键 ID |
| `group_id` | `INTEGER` | `REFERENCES groups(id) ON DELETE SET NULL` | 所属分类 ID；允许为 `NULL`（未分类），删除分类时自动置空 |
| `title` | `TEXT` | `NOT NULL` | 卡片标题（去首尾空白后 1~80 字符） |
| `subtitle` | `TEXT` | `DEFAULT ''` | 卡片副标题/说明（去首尾空白后 ≤ 120 字符） |
| `url` | `TEXT` | `NOT NULL DEFAULT ''` | 内网访问及探活地址（`card_type == 'service'` 时必填且严格校验 `http://` / `https://`、1~1024 字符；小组件允许为 `""`） |
| `alt_url` | `TEXT` | `DEFAULT ''` | 可选单卡远程 / Tailscale 覆盖地址（非空时校验 `http://` / `https://`、≤ 1024 字符；非 `service` 强制清空为 `""`；修改不触发内网探活缓存失效） |
| `icon_type` | `TEXT` | `DEFAULT 'lucide'` | 图标类型：`'lucide'`（内置图标）或 `'local'`（本地图片或合法 HTTP/HTTPS URL） |
| `icon_value` | `TEXT` | `DEFAULT 'Globe'` | Lucide 图标名（如 `'Server'`）或本地图标路径（如 `'/uploads/icons/<md5>.png'`，校验安全单斜杠相对路径或 `http/https`），1~512 字符 |
| `icon_color` | `TEXT` | `DEFAULT '#3B82F6'` | 图标与卡片强调色（HEX/颜色字符串，1~32 字符） |
| `size` | `TEXT` | `DEFAULT '1x1'` | Bento 卡片栅格尺寸：服务卡片支持 `'1x1'` \| `'2x1'` \| `'1x2'` \| `'2x2'`；`widget_stats` 支持 `'1x2'`（竖卡）或 `'5x1'`（横版满宽仪表条） |
| `sort_order` | `INTEGER` | `DEFAULT 0` | 同分组内排序权重（升序排列；新建或跨组未传时取目标分组 `MAX(sort_order) + 1`） |
| `check_status` | `INTEGER` | `DEFAULT 1` | 是否参与在线状态探活：`1` 启用，`0` 关闭（`card_type != 'service'` 时强制为 `0`） |
| `open_in_new_tab` | `INTEGER` | `DEFAULT 1` | 点击是否在新标签页打开：`1` 是，`0` 否 |
| `card_type` | `TEXT` | `DEFAULT 'service'` | 卡片类型：`'service'`（普通服务入口）或 `'widget_stats'`（`1x2` 系统状态小组件） |
| `widget_config` | `TEXT` | `DEFAULT '{}'` | 小组件 JSON 配置字符串（如 `'{"refresh_interval": 10}'`，`0` 表示仅手动刷新） |

#### `settings`（全局配置键值表）

| 字段名 | SQLite 类型 | 约束 / 默认值 | 业务含义 |
| --- | --- | --- | --- |
| `key` | `TEXT` | `PRIMARY KEY` | 配置键名（受白名单 `ALLOWED_SETTING_KEYS = DEFAULT_SETTINGS.keys()` 约束） |
| `value` | `TEXT` | `NOT NULL` | 配置值（统一以字符串落库；写入时布尔值转 `"true"` / `"false"`；长度上限 `clock_screensaver` ≤ 16384 字符，其余 ≤ 2048 字符） |

`init_db()` 默认初始化的预置键值（`DEFAULT_SETTINGS`）：

| `key` | 默认 `value` | 业务含义与校验规则 |
| --- | --- | --- |
| `site_title` | `"catpapadog-navpanel"` | 站点/面板标题 |
| `theme` | `"dark"` | 界面主题（`"dark"` / `"light"`） |
| `density` | `"compact"` | 卡片布局密度（`"compact"` 88px 行高 / `"comfortable"` 96px 行高） |
| `show_stats` | `"true"` | 历史兼容保留键（前端已由独立 `WidgetStatsCard` 网格小组件替代） |
| `search_engine` | `"https://www.google.com/search?q="` | 顶栏外部搜索引擎前缀 URL（非空时强制校验 `http://` / `https://`；为空回退默认值） |
| `lan_host` | `""` | NAS 内网主机 / IP（经 `normalize_host_input` 清洗校验，支持 IPv4 / 域名 / IPv6，自动剥离协议与端口） |
| `remote_host` | `""` | 可选远程 / Tailscale 主机（规则同 `lan_host`；留空时前端自动跟随当前浏览器访问主机） |
| `clock_screensaver` | 默认 JSON 字符串（翻页时钟 + 极光壁纸等） | 全屏电子时钟屏保配置 JSON（长度上限 16KB） |

---

## 2. 静态资源、安全响应头与健康检查

除下述 `/api/...` 接口外，`backend/app/main.py` 还提供以下静态挂载、中间件响应头与探针接口：

- **健康检查**：`GET /api/health` → 返回 `{"status": "ok"}`（供 Docker `HEALTHCHECK` 使用，不查库、零磁盘唤醒）。
- **`/uploads/*` 静态挂载**（对应 `/data/uploads`）：
  - 始终附加 `X-Content-Type-Options: nosniff`。
  - `.svg` 文件或 `image/svg` 响应强制附加 `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; sandbox` 防 XSS。
  - 状态码为 `200` / `304` 时附加 `Cache-Control: public, max-age=31536000, immutable`（404 等错误响应不加长缓存）。
- **`/assets/*` 静态挂载**（对应 `frontend/dist/assets`）：状态码为 `200` / `304` 时附加 `Cache-Control: public, max-age=31536000, immutable`。
- **SPA Fallback**（`GET /{full_path:path}`）：对 `api/*`、`uploads/*`、`assets/*` 未命中路径严格返回 `404`；对 `/` 及 `index.html` 返回 `Cache-Control: no-cache`；其余前端静态文件经 `relative_to(dist_root)` 防越界校验后返回。

---

## 3. 后端接口总览表

### 3.1 系统探针与分类管理（`/api/health`、`/api/groups`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/health` | 容器存活健康检查 | 无 | `{"status": "ok"}` | 极轻量响应，不访问 SQLite 或挂载磁盘 |
| `GET` | `/api/groups` | 获取全部分类列表 | 无 | `[{"id": 1, "name": "核心服务", "sort_order": 0}]` | 按 `sort_order ASC, id ASC` 排序 |
| `POST` | `/api/groups` | 新建服务分类 | `{"name": "开发工具", "sort_order": 3}`（`sort_order` 可选） | `{"id": 4, "name": "开发工具", "sort_order": 3}` | 状态码 `201`；`name` 去首尾空白（1~64 字符）；未传 `sort_order` 取 `MAX + 1` |
| `PUT` | `/api/groups/reorder` | 单事务批量更新分类排序 | `[{"id": 2, "sort_order": 0}, {"id": 1, "sort_order": 1}]` | `{"ok": true, "updated": 2}` | 空数组直接返回 `updated: 0`；单事务 `executemany` 更新，异常回滚返回 `500` |
| `PUT` | `/api/groups/{group_id}` | 更新指定分类 | `{"name": "常用工具", "sort_order": 1}`（字段均可选） | `{"id": 4, "name": "常用工具", "sort_order": 1}` | 分类不存在返回 `404`（`"分类不存在"`）；仅覆盖传入的非 `null` 字段 |
| `DELETE` | `/api/groups/{group_id}` | 删除指定分类 | 路径参数 `group_id` | `{"ok": true, "id": 4}` | 分类不存在返回 `404`；受外键 `ON DELETE SET NULL` 约束，下属卡片 `group_id` 自动置为 `null` |

---

### 3.2 服务卡片管理（`/api/items`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/items` | 获取服务卡片列表 | 可选 Query：`?group_id=1` | `[{"id": 1, "group_id": 1, "title": "Portainer", "subtitle": "Docker 容器编排", "url": "http://192.168.1.10:9000", "alt_url": "", "icon_type": "lucide", "icon_value": "Container", "icon_color": "#0EA5E9", "size": "1x1", "sort_order": 1, "check_status": 1, "open_in_new_tab": 1, "card_type": "service", "widget_config": "{}"}]` | 按 `sort_order ASC, id ASC` 排序；传 `group_id` 时仅返回该分类卡片；缺失列值自动 `COALESCE` 回填默认值 |
| `POST` | `/api/items` | 新建服务卡片或系统组件 | `{"group_id": 1, "title": "Emby", "url": "http://192.168.1.10:8096", "alt_url": "https://emby.ts.net", "size": "1x1"}` | 同单条 `ItemOut` 结构 | 状态码 `201`；`service` 校验 `url` 必填及 `http/https`、`alt_url` 可选且校验 `http/https`；非 `service` 强制 `alt_url=""` 与 `check_status=0`；校验 `group_id` 存在性（否则 `400`）；仅新建启用探活的 `service` 时触发全量探活缓存失效 |
| `PUT` | `/api/items/reorder` | 批量更新卡片排序（支持跨组） | `[{"id": 2, "sort_order": 0, "group_id": 1}, {"id": 1, "sort_order": 1, "group_id": null}]` | `{"ok": true, "updated": 2}` | `group_id` 可选（通过 `model_fields_set` 区分未传 vs 显式传 `null` 移入未分组）；校验所有非空目标 `group_id` 存在性（否则 `400`）；单事务批量提交，失败回滚返回 `500` |
| `PUT` | `/api/items/{item_id}` | 更新服务卡片或系统组件 | `{"size": "2x1", "alt_url": "https://nas.ts.net:8096"}`（支持部分更新） | 更新后的完整 `ItemOut` 对象 | 不存在返回 `404`；跨组移动未指定 `sort_order` 时自动追加至目标组末尾；仅在 `url` / `check_status` / `card_type` 实质变更时更新探活缓存（禁用探活或转小组件仅精准淘汰单条 `evict_probe_cache_item`，修改标题/颜色/尺寸/`alt_url` 不重探局域网） |
| `DELETE` | `/api/items/{item_id}` | 删除服务卡片 | 路径参数 `item_id` | `{"ok": true, "id": 1}` | 不存在返回 `404`；仅调用 `evict_probe_cache_item(item_id)` 精准移除缓存，不触发其他服务重探 |

---

### 3.3 配置与备份恢复（`/api/settings`、`/api/backup`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/settings` | 获取全量全局配置 | 无 | `{"site_title": "catpapadog-navpanel", "theme": "dark", "density": "compact", "show_stats": "true", "search_engine": "...", "lan_host": "", "remote_host": "", "clock_screensaver": "{...}"}` | 以 `DEFAULT_SETTINGS` 为底板合并数据库键值，所有 value 均为字符串 |
| `PUT` | `/api/settings` | 批量更新配置项 | `{"theme": "light", "lan_host": "192.168.1.10", "remote_host": "100.64.0.10"}` | 更新后的完整配置对象 | 严格校验键白名单 `ALLOWED_SETTING_KEYS`（非法键返回 `422`）、值长度上限、`search_engine` 协议及 `lan_host` / `remote_host` 合法主机名或 IPv4/IPv6；事务提交，异常回滚返回 `500` |
| `GET` | `/api/backup/export` | 导出纯 JSON 配置备份 | 无 | `{"version": 1, "exported_at": "2026-12-18T00:00:00+00:00", "groups": [...], "items": [...], "settings": {...}}` | 纯文本配置备份（不含图片文件），`items` 包含 `alt_url`、`card_type`、`widget_config` 等全部列；`settings` 已合并默认项 |
| `GET` | `/api/backup/export-archive` | 导出完整 ZIP 备份包（含图标与壁纸） | 无 | 二进制 `application/zip` 文件流（`catpapadog-navpanel-backup-YYYYMMDD-HHMM.zip`） | 打包 `backup.json`（`version: 2`，`ZIP_DEFLATED`）、所有被卡片引用的本地 `uploads/icons/*`（SVG 用 `ZIP_DEFLATED`，其余已压缩图片用 `ZIP_STORED` 零多余 CPU 开销；不带入孤儿图标）及 `uploads/wallpapers/*` 全部合法壁纸；`FileResponse` 流式发送 + `Cache-Control: no-store` + `BackgroundTask` 自动清理临时文件 |
| `POST` | `/api/backup/import` | 导入纯 JSON 配置备份 | `{"version": 1, "groups": [...], "items": [...], "settings": {...}}` | `{"ok": true, "groups": 3, "items": 8}` | 单事务清空并重建 `items` / `groups` / `settings`；兼容旧版缺少 `alt_url` / `card_type` / `widget_config` 的备份；忽略非白名单配置键并严格校验所有 URL/主机配置；任意异常自动回滚并返回 `400`；成功后失效探活缓存 |
| `POST` | `/api/backup/import-archive` | 导入完整 ZIP 备份包并恢复本地资源 | `multipart/form-data`，字段名 `file`（`.zip` 文件） | `{"ok": true, "groups": 3, "items": 8, "icons_restored": 12, "wallpapers_restored": 2, "skipped_files": 0}` | 流式限流上传（≤ 100MB）至同分区临时文件；流式累计真实解压体积防 Zip Bomb（≤ 150MB，≤ 1000 条目，单 `backup.json` ≤ 16MB）；拦截加密包、符号链接、绝对路径、盘符、路径穿越（Zip Slip）、控制字符及重复条目；对每个图标（≤ 2MB）与壁纸（≤ 15MB）校验安全文件名及「扩展名与文件头魔数完全一致」；采用**同分区暂存 → SQLite 事务提交 → `os.replace` 原子落盘**（同内容跳过写盘），任一失败不污染现网 DB 与 `uploads/`，`finally` 无条件清理临时目录 |

---

### 3.4 系统监控、探活、图标、壁纸与存储清理（`/api/system`）

| Method | 路径 | 用途说明 | 请求参数 / Body 示例 | 返回数据结构示例 | 特殊逻辑 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/system/status` | 获取宿主机资源占用与多存储池状态 | 可选 Query：`?force=1`（默认 `force=0`） | `{"cpu_percent": 4.7, "memory_percent": 40.6, "disk_percent": 54.6, "disk_free_gb": 3234.8, "disks": [{"name": "存储 1", "percent": 42.1, "free_gb": 1820.5, "total_gb": 3144.2}, {"name": "存储 2", "percent": 68.5, "free_gb": 1414.3, "total_gb": 4489.8}]}` | `asyncio.to_thread` 异步采样；CPU 首采样 50ms 建基线，后续非阻塞 `interval=None` 差值读取，整体结果 2s 短缓存；磁盘按 `MONITOR_DISK_PATH` 统计并按 `st_dev` 去重，默认 60s TTL 缓存保护 NAS 机械硬盘休眠；`?force=1` 绕过状态与磁盘缓存实时刷新；保留汇总 `disk_percent` / `disk_free_gb` 向下兼容 |
| `GET` | `/api/system/probe` | 并发探测服务在线状态 | 可选 Query：`?force=1`（默认 `force=0`） | `{"1": true, "2": false}`（键为卡片 ID 字符串） | **内存缓存 TTL = 60s**；按事件循环隔离 `asyncio.Lock` 实现 Singleflight 并发合并；`asyncio.Semaphore(10)` 限制并发度；`_probe_version` 版本守卫防止飞行中遇卡片变更产生脏写回；仅探测 `check_status = 1 AND card_type = 'service'` 且 `url` 非空的卡片；先发 HTTP `HEAD`（忽略 TLS、超时 `1.5s`、禁用环境代理），遇 `405` 降级流式 `GET`（只读状态码即关闭），状态码 `< 500` 判在线，异常回退 TCP 端口探测（超时 `1.0s`） |
| `POST` | `/api/system/fetch-icon` | 从目标服务 URL 自动抓取图标 | `{"url": "http://192.168.1.10:8096"}` | `{"icon_url": "/uploads/icons/<md5>.png"}` | 仅允许 `http` / `https`（否则 `400`）；内网/本地域名自动禁用环境代理；解析 HTML 前 100KB 的 `<link rel="*icon*">` 并追加 `/favicon.ico`，最多尝试前 6 个候选；单文件 `≤ 2MB`，优先魔数校验并拒绝 HTML 错误页，按内容 MD5 去重保存（已存在跳过写盘） |
| `POST` | `/api/system/upload-icon` | 手动上传本地图标文件 | `multipart/form-data`，字段名 `file` | `{"icon_url": "/uploads/icons/<md5>.png"}` | 仅允许 `png` / `jpg` / `jpeg` / `webp` / `svg` / `ico`；256KB 分块流式读取，超过 `2MB` 立即拦截返回 `400`；以真实文件头魔数决定落盘后缀（防止后缀欺骗），按内容 MD5 去重跳过重复写盘 |
| `GET` | `/api/system/wallpapers` | 获取已上传自定义屏保壁纸列表 | 无 | `{"items": [{"filename": "<md5>.jpg", "url": "/uploads/wallpapers/<md5>.jpg", "size": 1048576, "updated_at": 1766000000.0}]}` | 仅列举匹配 `^[a-f0-9]{32}\.(png\|jpg\|webp\|gif\|avif)$` 的合法文件，按 `updated_at` 倒序排列 |
| `POST` | `/api/system/upload-wallpaper` | 上传自定义屏保壁纸 | `multipart/form-data`，字段名 `file` | `{"filename": "<md5>.webp", "wallpaper_url": "/uploads/wallpapers/<md5>.webp"}` | 支持 `png` / `jpg` / `jpeg` / `webp` / `gif` / `avif`；1MB 分块流式读取，超过 `15MB` 拦截返回 `400`；强制魔数校验文件头并按内容 MD5 命名落盘 |
| `DELETE` | `/api/system/wallpapers/{filename}` | 删除指定自定义壁纸 | 路径参数 `filename`（如 `<md5>.jpg`） | `{"ok": true}` | 严格校验 `SAFE_WALLPAPER_NAME_RE` 与 `relative_to(WALLPAPERS_DIR)` 防路径穿越；文件不存在幂等返回 `{"ok": true}` |
| `GET` | `/api/system/storage/orphans` | 扫描未被引用的本地冗余图标 | 无 | `{"orphan_icon_count": 3, "orphan_icon_bytes": 18432}` | 比对 `items` 表中 `icon_type = 'local'` 的引用，通过 `asyncio.to_thread` 扫描 `ICONS_DIR` 中符合 MD5 命名规范但无引用的图标文件数量与字节数 |
| `POST` | `/api/system/storage/cleanup-icons` | 一键清理未引用的本地冗余图标 | 无 | `{"ok": true, "deleted_count": 3, "freed_bytes": 18432}` | 在线程池中逐个校验 `relative_to(ICONS_DIR)` 后安全删除孤儿图标并返回释放统计 |

---

## 4. 前后端调用映射

所有前端请求封装在 `frontend/src/api/index.js` 的 `api` 对象中，统一由内部 `request()` 与 `extractErrorMessage()` 处理：`FormData` 直接透传，其余 `body` 自动序列化为 JSON；响应非 `2xx` 时优先提取后端 `detail` 字段并抛出 `Error`。

| 前端导出方法 | HTTP Method & 路径 | 说明 |
| --- | --- | --- |
| `api.getGroups()` | `GET /api/groups` | 获取全部分类 |
| `api.createGroup(payload)` | `POST /api/groups` | 创建分类 |
| `api.updateGroup(id, payload)` | `PUT /api/groups/{id}` | 修改分类名称或排序 |
| `api.reorderGroups(entries)` | `PUT /api/groups/reorder` | 分类拖拽/上下移后原子提交 `[{ id, sort_order }]` |
| `api.deleteGroup(id)` | `DELETE /api/groups/{id}` | 删除分类 |
| `api.getItems(groupId)` | `GET /api/items` 或 `GET /api/items?group_id={groupId}` | `groupId` 非空时按分类过滤 |
| `api.createItem(payload)` | `POST /api/items` | 创建服务卡片或小组件 |
| `api.updateItem(id, payload)` | `PUT /api/items/{id}` | 更新服务卡片/小组件或切换尺寸 |
| `api.deleteItem(id)` | `DELETE /api/items/{id}` | 删除服务卡片或小组件 |
| `api.reorderItems(entries)` | `PUT /api/items/reorder` | 同组或跨组拖拽排序后提交 `[{ id, sort_order, group_id? }]` |
| `api.getSettings()` | `GET /api/settings` | 读取全局配置 |
| `api.updateSettings(payload)` | `PUT /api/settings` | 保存全局配置 / 切换主题 / 保存双地址映射 |
| `api.exportBackup()` | `GET /api/backup/export` | 导出纯 JSON 配置备份 |
| `api.exportBackupArchive()` | `GET /api/backup/export-archive` | 导出完整 ZIP 备份包（返回 `{ blob, filename }`） |
| `api.importBackup(payload)` | `POST /api/backup/import` | 导入恢复纯 JSON 配置备份 |
| `api.importBackupArchive(file)` | `POST /api/backup/import-archive` | 通过 `FormData` 导入完整 ZIP 备份包 |
| `api.getSystemStatus(force = false)` | `GET /api/system/status` 或 `?force=1` | 获取/强制刷新宿主机 CPU、内存与多存储池状态 |
| `api.probeServices(force = false)` | `GET /api/system/probe` 或 `?force=1` | 批量获取/强制刷新服务在线状态 |
| `api.fetchIcon(url)` | `POST /api/system/fetch-icon` | 自动抓取远程服务图标 |
| `api.uploadIcon(file)` | `POST /api/system/upload-icon` | 通过 `FormData` 上传本地图标文件 |
| `api.listWallpapers()` | `GET /api/system/wallpapers` | 获取自定义屏保壁纸列表 |
| `api.uploadWallpaper(file)` | `POST /api/system/upload-wallpaper` | 通过 `FormData` 上传自定义屏保壁纸 |
| `api.deleteWallpaper(filename)` | `DELETE /api/system/wallpapers/{filename}` | 删除指定自定义壁纸 |
| `api.getOrphanStorage()` | `GET /api/system/storage/orphans` | 扫描未引用图标数量与占用字节 |
| `api.cleanupOrphanIcons()` | `POST /api/system/storage/cleanup-icons` | 一键清理未引用本地图标 |

---

## 5. 扩展开发约定

### 5.1 选型原则：`settings` 键值表 vs 扩展 `items` 表字段

- **优先复用 `settings` 键值表**：适用于**全局级配置或功能开关**（如主题、密度、双地址主机映射、时钟屏保 JSON 配置等）。在 `backend/app/database.py` 的 `DEFAULT_SETTINGS` 中登记新键后，`ALLOWED_SETTING_KEYS` 白名单、`GET /api/settings`、`PUT /api/settings` 及 JSON/ZIP 备份导出导入都会自动纳入支持，**无需改动 SQLite 表结构**。若新键有特殊格式要求（如 URL、主机名或更长 JSON），需在 `backend/app/routers/settings.py` 的 `_validate_setting_entry()` 中补充校验。
- **扩展 `items` 表或 `items.size`**：仅适用于**单张卡片维度**的属性扩展。
  - 若仅增加新的栅格规格（如 `3x1`、`2x3`），只需扩展 `schemas.py` 的 `CardSize` 及前端网格映射，**无需改数据库 DDL**。
  - 若需增加新列（例如此前的 `card_type`、`widget_config`、`alt_url`），须在 `database.py` 的 `init_db()` 建表语句及 `PRAGMA table_info(items)` 增量迁移中同步添加，并在 `schemas.py`、`routers/items.py` 与 `routers/settings.py`（备份导出/导入 SQL）中同步读写。

### 5.2 同步修改文件清单

#### 场景 A：新增全局配置项

1. `backend/app/database.py`：在 `DEFAULT_SETTINGS` 中补充新键与默认字符串值（同步进入 `ALLOWED_SETTING_KEYS` 白名单）。
2. `backend/app/routers/settings.py`（若需格式校验或特殊长度上限）：在 `_validate_setting_entry()` 中补充规则。
3. `frontend/src/App.vue`：在 `settings` 初始对象及对应业务逻辑中接入新键。
4. `frontend/src/components/SettingsDrawer.vue`（或对应配置面板）：暴露表单控件与保存逻辑。

#### 场景 B：扩展卡片 `items.size` 规格

1. `backend/app/schemas.py`：更新 `CardSize = Literal[...]`（`ItemCreate`、`ItemUpdate`、`BackupItem` 均自动生效）。
2. `frontend/src/components/ServiceCard.vue`：更新 `SIZE_LABELS`、`gridSpanClass` 及布局样式 `cardLayoutClass`。
3. `frontend/src/components/ItemModal.vue`：更新 `SIZE_OPTIONS` 选项与预览尺寸样式。
4. `frontend/src/App.vue`：更新 `CARD_SIZE_ORDER`（编辑模式下点击切换卡片尺寸的循环数组）。

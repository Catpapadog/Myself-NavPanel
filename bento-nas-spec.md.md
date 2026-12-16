# 项目开发规格书：BentoNAS（纯本地极简 Bento 风格 NAS 导航面板）

> **给开发 Agent（Antigravity / Neon）的执行说明**：
> 本规格书已锁定全部技术栈、版本防雷项、视觉尺寸与接口契约。请严格按照第 7 节的 **Phase 1 → Phase 2 → Phase 3** 顺序分阶段实现，每完成一个阶段先自行运行命令验证无报错，再进入下一阶段。

## 1. 核心定位与反膨胀红线

* **定位**：纯局域网、单人自用的 NAS 导航首页，追求“精致紧凑的 Bento（便当盒）美学”，兼顾 NAS 机械硬盘休眠友好与零维护成本。

* **技术栈（严格锁定版本防踩坑）**：

  * **前端**：Vue 3 (`<script setup>`) + Vite + **Tailwind CSS v3（必须锁定 `tailwindcss@^3.4.17`，严禁安装 v4）** + `lucide-vue-next` + `sortablejs`

  * **后端**：Python 3.11+ + FastAPI + Uvicorn + `aiosqlite` + `httpx` + `psutil` + `python-multipart`

  * **存储**：单文件 SQLite（启用 WAL 模式），持久化目录统一由环境变量 `DATA_DIR` 指定（本地开发默认 `./data`，Docker 默认 `/data`）。

  * **部署**：单容器多阶段 `Dockerfile`（Node 构建前端 -> FastAPI 托管静态文件，单端口运行）。

* **明确不做（严禁擅自加戏）**：

  * ❌ 不做登录、注册、JWT 鉴权、多账号隔离。

  * ❌ 不做后台定时轮询任务（避免频繁请求唤醒 NAS 机械硬盘导致无法休眠）。

  * ❌ 不手写原生 HTML5 拖拽排序，也不引入复杂的二维坐标碰撞网格库（同组拖拽排序统一使用轻量的 `sortablejs` 实现）。

  * ❌ 不引入 ECharts、Alembic、重型 ORM 或过度分层的后端抽象。

## 2. 项目目录结构

```
bento-nas/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 入口、lifespan 初始化 DB、路由注册、静态挂载与 SPA 回退
│   │   ├── config.py          # 环境变量：DATA_DIR, MONITOR_DISK_PATH
│   │   ├── database.py        # aiosqlite 连接、WAL 模式、建表与首次运行种子数据
│   │   ├── schemas.py         # Pydantic v2 请求/响应模型
│   │   └── routers/
│   │       ├── groups.py      # 分类 CRUD
│   │       ├── items.py       # 服务卡片 CRUD、批量排序更新
│   │       ├── settings.py    # 键值配置读写、事务级 JSON 备份导出与导入
│   │       └── system.py      # 按需异步探活(60s缓存)、NAS状态监控、Favicon抓取、图标上传
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js     # darkMode: 'class'
│   ├── vite.config.js         # 开发代理 /api 与 /uploads -> http://127.0.0.1:8000
│   └── src/
│       ├── main.js
│       ├── App.vue
│       ├── api/index.js       # 封装 fetch 请求
│       ├── utils/icons.js     # 按需静态导入的 32 个精选 NAS 场景 Lucide 图标映射表
│       ├── components/
│       │   ├── TopBentoBar.vue    # 顶部紧凑信息带（站点标题与时钟 + 智能搜索 + 带微进度条的状态胶囊 + 深浅色与编辑模式按钮）
│       │   ├── ServiceCard.vue    # 核心 Bento 卡片（1x1 / 2x1 / 1x2 / 2x2 差异化排版、规范化图标底座、品牌色微辉光、在线绿点、拖拽手柄与编辑浮层）
│       │   └── ItemModal.vue      # 新增/编辑弹窗（卡片实时预览 + 32精选图标点选 + 主题色 + 上传/抓 Favicon + 开关控件）
│       └── styles/main.css
├── Dockerfile
├── docker-compose.yml
└── README.md

```

## 3. 视觉、紧凑网格与交互规范

### 3.1 布局结构（上下解耦，避免筛选跳动）

* **居中容器**：`max-w-[1220px] mx-auto px-4 sm:px-5 py-5 sm:py-6`。

* **顶层 `TopBentoBar`**：

  * 桌面端为高度 `84px` 的紧凑水平 Bento 双卡信息带；手机端自动折叠为两行（第一行显示站点标题、时钟日期与操作按钮，第二行显示全宽搜索框，隐藏状态胶囊）。

  * **左**：站点标题微标（`site_title`）+ 极简数字时钟与日期（强制 `tabular-nums` 等宽数字防抖动，时分加粗、秒数弱化）。

  * **中**：智能搜索框（全局按 `/` 聚焦，`Esc` 失焦）。

    * 输入时实时过滤下方服务卡片。

    * **智能回车逻辑**：若有匹配的本地服务，第一个匹配卡片显示微高亮边框，搜索框右侧提示 `↵ 直达`，按 `Enter` 直接打开该服务；按 `Shift + Enter` 强制网页搜索。若无本地匹配项，右侧提示 `↵ 网页搜索`，按 `Enter` 跳转配置的搜索引擎。

  * **右**：轻量 NAS 状态胶囊（CPU / 内存 / 磁盘余量，配微进度条与负载色阶，支持一键手动刷新）+ 深浅色切换、编辑模式开关（不设设置抽屉入口，保持主界面纯粹极简）。

* **分类胶囊栏**：

  * 紧贴顶栏下方，提供 `全部` + 各自定义分类胶囊（带各分类服务数量微标）。

  * 选中 `全部` 时，下方**按分类分组垂直渲染**（精致分类小标题 + 数量微标 + 渐隐细分割线 + 各自独立的 Bento 网格），避免服务过多混成一团。

* **紧凑型 Bento 服务网格**：

  * 桌面端 **5 列**：`grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 grid-flow-dense`。

  * **默认“紧凑模式”**：

    * 间距：`gap-3` (12px)

    * 基础行高：`auto-rows-[88px]`（舒适模式为 `auto-rows-[96px]`）

    * 卡片圆角：`rounded-2xl` (16px)，内边距 `p-3.5` (14px)

  * 卡片尺寸支持 `1x1`（`col-span-1 row-span-1`）、`2x1`（`col-span-2 row-span-1`）、`1x2`（`col-span-1 row-span-2`）和 `2x2`（`col-span-2 row-span-2`）四种，统一遵循「顶部图标 + 右侧等比居中对齐主标题，下方排布副标题与地址胶囊」的视觉语法，随卡片尺寸分级放大图标与主标题字号。

### 3.2 色彩质感与图标防丑化

* **浅色模式**：背景 `#F4F5F7`（配极淡顶部径向环境光晕），卡片 `#FFFFFF`，边框 `1px solid rgba(0, 0, 0, 0.06)`，悬停微抬升 `-translate-y-0.5`（遵循 `prefers-reduced-motion`）+ 柔和投影与品牌色微辉光。

* **深色模式**：背景 `#0B0B0D`（配极淡顶部径向环境光晕），卡片 `#16161A`（配 1px 顶部微内高光），边框 `1px solid rgba(255, 255, 255, 0.075)`，悬停边框提亮至 `rgba(255, 255, 255, 0.15)` + 品牌色角落柔光。

* **视觉规范化图标底座**：

  * `1x1` / `2x1` 使用 `w-9 h-9 rounded-xl`，`1x2` 使用 `w-10 h-10 rounded-xl`，`2x2` 使用 `w-12 h-12 rounded-2xl` 统一容器，主标题始终位于图标右侧并与图标高度居中对齐。

  * Lucide 图标配品牌色柔和微渐变底色 + 同色系淡边框与微内高光；上传/抓取的外部图片配中性微底色 + `p-1.5 object-contain`，防止低清带白边的 Favicon 破坏暗黑界面。

* **平时极简 + 编辑态防误删**：

  * 非编辑模式下，页面绝不出现任何“编辑、删除、拖拽、添加”按钮。

  * 开启“编辑模式”后，卡片浮现无遮挡紧凑磨砂工具条：**拖拽手柄**（基于 `sortablejs` 实现同组内平滑拖拽排序，非编辑模式禁用拖拽）、`1×1/2×1/1×2/2×2`（循环切尺寸）、编辑、删除；分组末尾出现虚线 `+ 添加服务` 卡片（需在 `sortablejs` 中排除 `+ 添加服务` 卡片不被拖动）；弹窗支持四档尺寸的卡片实时预览、无障碍开关控件与顶层平滑动效。

  * **删除二次确认**：不使用丑陋的 `window.confirm()`，首次点击删除图标原地变为红色微胶囊 `确认?`（3 秒未点击自动复原），再次点击才执行删除。

## 4. SQLite 数据库设计（`{DATA_DIR}/nav.db`）

启动初始化时必须执行 `PRAGMA journal_mode=WAL;` 与 `PRAGMA foreign_keys=ON;`。

1. **`groups`（分类表）**

   * `id` INTEGER PRIMARY KEY AUTOINCREMENT

   * `name` TEXT NOT NULL

   * `sort_order` INTEGER DEFAULT 0

2. **`items`（服务卡片表）**

   * `id` INTEGER PRIMARY KEY AUTOINCREMENT

   * `group_id` INTEGER REFERENCES `groups(id)` ON DELETE SET NULL

   * `title` TEXT NOT NULL

   * `subtitle` TEXT DEFAULT ''

   * `url` TEXT NOT NULL

   * `icon_type` TEXT DEFAULT 'lucide'  -- `'lucide' | 'local'`

   * `icon_value` TEXT DEFAULT 'Globe'  -- Lucide 图标键名或 `/uploads/icons/xxx.png`

   * `icon_color` TEXT DEFAULT '#3B82F6'

   * `size` TEXT DEFAULT '1x1'          -- `'1x1' | '2x1' | '1x2' | '2x2'`

   * `sort_order` INTEGER DEFAULT 0

   * `check_status` INTEGER DEFAULT 1   -- `1` 开启按需探活, `0` 关闭

   * `open_in_new_tab` INTEGER DEFAULT 1

3. **`settings`（全局键值对表）**

   * `key` TEXT PRIMARY KEY

   * `value` TEXT NOT NULL

   * 默认值：`site_title`("BentoNAS"), `theme`("dark"), `density`("compact"), `show_stats`("true"), `search_engine`("https://www.google.com/search?q=")

*首次启动若 `groups` 和 `items` 为空，自动插入 3 个示例分类（核心服务、影音娱乐、系统工具）和 7 个示例服务卡片（混合 `2x1` 和 `1x1`）。*

## 5. 后端 API 契约与核心实现要点

* **CRUD 与排序**：

  * `GET/POST/PUT/DELETE /api/groups`

  * `GET/POST/PUT/DELETE /api/items`

  * `PUT /api/items/reorder`：接收 `[{"id": 1, "sort_order": 0}, ...]` 在单个事务中批量更新。

  * `GET/PUT /api/settings`

* **按需异步探活（保护 NAS 硬盘休眠）**：

  * `GET /api/system/probe`：

    * **严禁启动后台定时循环**。仅在前端请求时触发，并带 **60 秒内存 TTL 缓存**（支持 `?force=1` 强制刷新）。

    * 使用 `asyncio.gather` 并发探测所有 `check_status=1` 的服务：`httpx.AsyncClient(verify=False, timeout=1.5, follow_redirects=True)`，优先 `HEAD`（若 `405` 降级 `GET`），**响应状态码 `< 500` 均视为在线**；若 HTTP 异常，再尝试 `asyncio.open_connection` 做 1 秒 TCP 端口兜底探测。返回 `{ "<item_id>": true/false }`。

* **NAS 系统状态监控**：

  * `GET /api/system/status`：用 `psutil` 读取 `cpu_percent`、`memory_percent`，根据环境变量 `MONITOR_DISK_PATH`（默认 `DATA_DIR`）读取 `disk_percent`、`disk_free_gb`。任意项异常返回 `null`，绝不抛 500。

* **图标抓取与上传**：

  * `POST /api/system/fetch-icon`：辅助功能，接收 `{"url": "..."}`，用 `httpx`（`verify=False`, 超时 3 秒）尝试拉取 `/favicon.ico` 或简单解析 `<link rel="icon">`，成功落盘 `{DATA_DIR}/uploads/icons/{md5}.{ext}` 返回 `{"icon_url": "/uploads/icons/..."}`，失败返回 `400` 提示手动上传。

  * `POST /api/system/upload-icon`：限制 2MB，仅允许 `png/jpg/jpeg/webp/svg/ico`，落盘 `{DATA_DIR}/uploads/icons/`。

* **事务级 JSON 备份与恢复（防损库）**：

  * `GET /api/backup/export`：导出包含 `version`, `groups`, `items`, `settings` 的 JSON。

  * `POST /api/backup/import`：校验 JSON 结构，在**单个 SQLite 事务**中清空并重写三张表（异常自动回滚，绝不直接覆盖 `.db` 文件）。

## 6. 关键工程防雷清单（务必遵守）

1. **Tailwind v3 锁版本**：前端初始化时必须明确安装 `tailwindcss@^3.4.17 postcss autoprefixer`，并使用标准 `tailwind.config.js` 与 `@tailwind base/components/utilities;`。

2. **FastAPI 路由挂载顺序**：

   * 先注册所有 `/api/...` 路由；

   * 再挂载 `/uploads` 静态目录（指向 `{DATA_DIR}/uploads`）；

   * 最后挂载前端 `dist` 静态资源，且 SPA 回退路由 `@app.get("/{full_path:path}")` 必须显式跳过 `api/` 和 `uploads/`（不存在时返回 404 而非 `index.html`）。

3. **局域网 URL 提示**：在 `ItemModal.vue` 的地址输入框下方提示用户填写 NAS 局域网 IP（如 `http://192.168.1.10:8096`），不要填 `localhost`，避免 Docker 容器探活指向自身。

## 7. 分阶段执行与自检计划

请严格按顺序推进，每阶段验证通过后再进入下一阶段：

### Phase 1：后端完整实现与自检

1. 搭建 `backend/`，完成 `config.py`、`database.py`（WAL + 建表 + 种子数据）、`schemas.py` 及全部 4 个路由模块。

2. 本地启动 `uvicorn app.main:app --port 8000`，验证 `/api/items`、`/api/system/status`、`/api/system/probe`、`/api/backup/export` 均返回正常 JSON 且无报错。

### Phase 2：前端紧凑型 Bento 界面与自检

1. 初始化 `frontend/`（Vue 3 + Vite + `tailwindcss@^3.4.17` + `lucide-vue-next` + `sortablejs`），配置 `vite.config.js` 代理。

2. 实现 `utils/icons.js`（32 个精选 NAS 场景 Lucide 图标静态映射）及 3 个核心组件（`TopBentoBar`、`ServiceCard`、`ItemModal`，不提供设置抽屉入口）。

3. 实现智能搜索回车逻辑、编辑模式（含 `sortablejs` 同组拖拽排序并调用 `/api/items/reorder` 持久化、尺寸切换、内联二次确认删除、弹窗实时预览）及深浅色切换。

4. 运行 `npm run build` 确保零报错。

### Phase 3：单容器一体化部署与交付

1. 完善 `backend/app/main.py` 中的静态文件托管与 SPA 回退逻辑（严格遵守第 6 节路由顺序）。

2. 编写多阶段 `Dockerfile`（`node:20-alpine` 构建前端 -> `python:3.11-slim` 运行后端）与 `docker-compose.yml`（默认端口 `8080:8000`，挂载 `./data:/data`，环境变量 `DATA_DIR=/data`、`MONITOR_DISK_PATH=/data`）。

3. 编写简洁明了的 `README.md`（包含本地开发启动命令、Docker Compose 一键部署说明以及挂载额外磁盘监控的示例）。
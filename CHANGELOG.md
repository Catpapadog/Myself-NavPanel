# 更新日志（CHANGELOG）

本文档记录 BentoNAS 的主要版本演进与变更说明。

## [v1.1.0] - 2026-12-18

本版本聚焦**安全性加固、NAS 低功耗性能优化、前端架构模块化重构与拖拽交互增强**。

### 安全性与 Bug 修复
- **协议安全与配置白名单**：前后端统一校验服务卡片 `url`、本地图标路径及搜索引擎 `search_engine` 仅允许安全的 `http://` / `https://`（或单斜杠站内相对路径），拦截控制字符与非法协议；`/api/settings` 增加键白名单与值长度上限；`import_backup` 回滚异常返回清晰错误提示。
- **SVG 托管 XSS 防护与缓存策略**：为 `/uploads/` 增加 `X-Content-Type-Options: nosniff` 与不可变长缓存，对 SVG 响应强制添加 `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; sandbox`；为 `/assets/*` 开启长缓存，为 `/` 与 `/index.html` 配置 `Cache-Control: no-cache`。
- **图标上传修复**：修复 `.jpeg` 后缀覆盖真实魔数检测结果（如 PNG）的逻辑缺陷；改为 256KB 分块流式读取，超过 2MB 立即拦截；同 MD5 图标已存在时跳过重复写盘。
- **本地图标裂图降级**：本地图标加载失败或缺失时自动回退至内置 Lucide 图标，不再显示破图占位。
- **翻页时钟排版修复**：优化 `FlipDigitCard` 数字垂直居中（`text-box: trim-both` 及降级偏移）与内阴影边框渲染。

### 性能与 NAS 低功耗优化
- **探活并发安全与精准缓存**：`/api/system/probe` 新增按事件循环隔离的 `asyncio.Lock`（Singleflight 并发合并）、`asyncio.Semaphore(10)` 并发限流、`_probe_version` 版本号防飞行中脏写回，以及 405 降级流式 `GET`；删除卡片、关闭探活、新建小组件或仅修改标题/颜色/尺寸时不再全量重探局域网服务。
- **系统监控非阻塞采样与共享调度**：后端 `/api/system/status` 改用首采样后非阻塞 `psutil.cpu_percent(interval=None)` 差值读取并增加 2 秒短缓存（支持 `?force=1` 手动实时刷新）；前端抽离 `useSystemStatus` 共享请求去重，支持全屏时钟屏保期间暂停主页状态轮询与顶栏 1 秒时钟。
- **时钟屏保深度降功耗**：后台标签页自动暂停时钟与防烧屏计时器；按样式与“显示秒数”开关动态对齐整秒/整分唤醒（关闭秒数时每 60 秒唤醒一次，并同步隐藏 `neon` 秒进度条）；自定义图片壁纸时自动关闭被遮挡的底层极光动画；极光漂移背景改为 `::before` + `transform: translate3d` GPU 合成层动画；节流 `mousemove` 回调。
- **首屏防闪烁与按需懒加载**：在 `index.html` 中加入同步主题脚本配合 `localStorage` 消除浅色模式首屏闪黑（FOUC）；将 `ItemModal`、`SettingsDrawer`、`ClockScreensaver` 改为按需异步加载并附带失败容错提示。
- **SQLite 与容器运维优化**：将 `PRAGMA journal_mode=WAL` 移至 `init_db()` 一次性执行，为每次连接设置 `timeout=10.0` 与 `PRAGMA busy_timeout=5000`；新增轻量 `/api/health` 接口与绕过代理直连本机的 Docker `HEALTHCHECK`。
- **本地孤儿图标一键清理**：新增 `GET /api/system/storage/orphans` 与 `POST /api/system/storage/cleanup-icons`（线程池异步扫描与路径越界校验），并在设置抽屉提供按需检测与一键释放磁盘空间入口。

### 架构重构与交互增强
- **共享 Composables**：抽离 `useTopLayerDialog`（原生 `<dialog>` Top-Layer 生命周期与动画降级）和 `useConfirmAction`（3 秒内联二次确认）。
- **组件模块化拆分**：
  - 抽离 `ServiceIcon` 与 `CardEditToolbar`，消除 `ServiceCard` 与 `WidgetStatsCard` 大量重复模板。
  - 将 1600+ 行的 `ClockScreensaver` 拆分为 `ClockDisplayStage`、`ClockBottomHud`、`ClockSettingsDrawer`，实现高频表盘刷新与设置抽屉解耦。
- **分类原子排序 & 跨分类拖拽**：新增单事务 `PUT /api/groups/reorder` 接口；扩展 `PUT /api/items/reorder` 支持可选 `group_id` 变更；前端编辑模式支持跨分类拖拽卡片（含空分类拖入与失败自动回滚），并收窄 `SortableJS` 重建监听范围。
- **辅助脚本清理**：修复 `backend/scripts/gen_api_doc.py` 的工作目录路径依赖与冗余导入。

---

## [v1.0.0] - 初始里程碑
- Bento 风格 NAS 导航面板核心框架（FastAPI + SQLite WAL + Vue 3 + Tailwind CSS + Docker 单容器部署）。
- 支持 `1×1` / `2×1` / `1×2` / `2×2` 多尺寸服务卡片、智能搜索、分类管理、JSON 事务级备份恢复。
- 支持独立可拖拽 `1×2` 系统状态监控小组件（`WidgetStatsCard`）与 6 样式全屏电子时钟屏保及自定义壁纸。

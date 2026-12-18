# 更新日志（CHANGELOG）

本文档记录 catpapadog-navpanel 的主要版本演进与变更说明。

## [v1.2.7] - 2026-12-18

### 全屏时钟屏保右侧滚动条修复
- **沉浸无边全屏屏保**：修复 `v1.2.6` 打开全屏时钟屏保时底层主页右侧滚动条仍暴露显示的问题；打开屏保时幂等隐藏 `<html>` 根滚动条并按实际滚动条宽度给 `body` 补齐 `padding-right` 防止页面水平抖动，退出或组件卸载时完整恢复原状。

---

## [v1.2.6] - 2026-12-18

### 前端交互、无障碍（A11y）与现代 Web 规范全面打磨
- **屏保焦点隔离与语义修复**：打开全屏时钟屏保时将 `#app` 设为 `inert` 并自动移交/恢复键盘焦点，移除 `body.overflow` 改动避免滚动条消失引发页面抖动，并拦截非抽屉区域滚轮防底层误滚；将 `ClockDisplayStage` 重复 `<main>` 改为 `<div>`；壁纸库由 `<div @click>` 拆分为独立可键盘聚焦的选择按钮与删除按钮；顶栏时钟卡片消除嵌套点击容器并保持整卡可点。
- **现代 Web 规范对齐**：同步更新 `<meta name="color-scheme">` 与首屏内联脚本，新增跨标签页 `storage` 主题实时同步；为 `ItemModal` 开关补充原生 HTML `switch` 属性。
- **Toast、焦点环与表单体验升级**：将 Toast 通过 `<Teleport to="body">` 移出 `#app` 避免被屏保 `inert` 屏蔽，错误类提示自动延长至 4.5s、支持悬停/聚焦暂停倒计时与手动关闭并区分 `role="alert"` / `role="status"`；补全屏保 HUD 与抽屉全部按钮 `:focus-visible` 焦点环、`:aria-pressed` 动态状态、滑块 `aria-valuetext`、装饰性图标 `aria-hidden="true"`、分类重命名自动聚焦全选与主页唯一 `<h1>`。
- **浅色模式对比度与减弱动效**：提升浅色模式下分类计数、多盘剩余容量小字与搜索栏占位符对比度；为屏保、HUD、抽屉过渡及服务卡片副标题滑动补全 `prefers-reduced-motion` 适配。

---

## [v1.2.5] - 2026-12-18

### 系统状态小组件 `5×1` 横版满宽条 & 主页整卡左键拖拽
- **系统状态小组件横版满宽形态（`5×1`）**：后端 `CardSize` 扩展支持 `5x1`（专用于 `widget_stats`），小组件支持在编辑模式或配置弹窗中一键切换 `1×2` 竖卡与 `5×1` 横版满宽仪表条；横条模式与顶栏左右对齐，横向一字排开 CPU、内存与多块存储池状态，彻底消除独立置顶时的右侧大片留白。
- **主页编辑模式整卡左键拖动**：移除必须按住右上角 6 点手柄的限制，编辑模式下按住卡片任意区域即可直接同组或跨分类拖拽排序（自动排除操作按钮区并阻止 `<a>` / `<img>` 原生拖拽干扰，移动端启用 `delayOnTouchOnly` 防滑屏误触）。

---

## [v1.2.4] - 2026-12-18

### 设置抽屉分类管理支持拖拽排序
- **按住左键拖拽排序**：设置抽屉「分类管理」接入 `SortableJS`，支持按住鼠标左键整行拖动快速调整分类顺序（附左侧抓手图标与拖拽高亮反馈），与原有上移/下移按钮无缝共存。
- **状态同步与防误触保护**：拖拽时自动乐观更新顺序并调用单事务 `PUT /api/groups/reorder` 持久化，异常自动回滚；右侧操作按钮区、重命名输入态及单分类场景自动屏蔽拖拽，避免冲突与误操作。

---

## [v1.2.3] - 2026-12-18

### 系统状态小组件多硬盘独立显示
- **多存储池独立统计与自定义标签**：`MONITOR_DISK_PATH` 支持可选自定义名称（如 `存储1:/nas-vol1,存储2:/data` 或 `存储1=/nas-vol1`，并安全兼容 Windows 盘符路径），不指定名称时多盘自动编号为 `存储 1`、`存储 2`；`GET /api/system/status` 新增 `disks` 数组返回每块存储池的独立名称、占用率、可用与总容量，同时保留汇总 `disk_percent` / `disk_free_gb` 向下兼容，`?force=1` 手动刷新同步刷新磁盘缓存。
- **小组件自适应多盘排版**：`WidgetStatsCard` 在单盘时保持经典视图；监测到 2 块存储空间时展示各自独立进度条、百分比与剩余容量（自动按 GB / TB 格式化）及底部总可用空间；3 块及以上硬盘或编辑模式下自动将 CPU / 内存并排为紧凑两列，确保 `1×2` 卡片不溢出、不裁切。

---

## [v1.2.2] - 2026-12-18

### 完整 ZIP 备份与恢复（含本地图标与屏保壁纸）
- **后端完整备份接口**：新增 `GET /api/backup/export-archive`（流式输出 `.zip`，打包 `backup.json`、所有被卡片引用的本地图标及全部自定义屏保壁纸；已压缩图片采用 `ZIP_STORED` 零多余 CPU 压缩开销，响应后自动清理临时文件）与 `POST /api/backup/import-archive`（流式限流上传、同分区暂存 + SQLite 事务先提交后原子 `os.replace` 落盘、同内容跳过写盘）。
- **多层压缩包安全防护**：导入严格校验 ZIP 魔数与体积上限（100MB 上传 / 150MB 真实流式解压计数防 Zip Bomb），拦截加密包、符号链接、绝对路径、路径穿越（Zip Slip）、重复条目，并对每个图标和壁纸执行真实文件头魔数检测；完整保留旧版 `/api/backup/export` 与 `/api/backup/import` 接口向下兼容。
- **前端体验与无刷新图标恢复**：设置抽屉默认导出 `.zip` 完整备份包（并保留「仅导出纯 JSON」入口），导入自动识别 `.zip` 与 `.json`；恢复完成后自动递增资源版本号重置 `ServiceIcon` 裂图状态，无需手动刷新页面即可立即显示恢复后的图标。
- **部署文档优化**：在 `README.md` 补充群晖首次部署 `mkdir -p data` 说明与空目录最小权限挂载技巧。

---

## [v1.2.1] - 2026-12-18

### 项目重命名与多存储空间监控
- **统一项目命名**：全仓库配置、Docker 服务/容器名、默认站点标题、包名、本地存储键前缀、备份文件名及文档统一更名为 `catpapadog-navpanel`。
- **多存储空间汇总监控**：`MONITOR_DISK_PATH` 支持英文逗号 `,` 分隔多个容器内挂载路径（如 `/nas-vol1,/nas-vol2`），后端自动按设备号去重并汇总计算总可用空间与综合使用率，单条路径不可达时自动容错跳过。
- **文档与部署示例完善**：更新 `README.md` 功能一览与 `docker-compose.yml` 注释，补充单存储空间及双/多存储空间只读挂载教程。

---

## [v1.2.0] - 2026-12-18

本版本新增**内网 / 远程（Tailscale）双地址自动识别与切换**，针对群晖 NAS 局域网与异地 Tailscale 访问 IP 不一致的场景实现零重复维护与无缝切换。

### 新增功能
- **全局内网 / 远程主机映射**：在「面板设置 → 双地址与远程访问」中配置 NAS 内网主机 / IP（支持一键填入当前访问主机）及可选的远程 / Tailscale 主机（留空自动跟随浏览器地址栏主机）；远程模式下自动将匹配内网主机的卡片替换为远程主机并保留原协议、端口、路径、查询参数与 hash。
- **单卡可选远程地址覆盖（`alt_url`）**：在卡片编辑弹窗新增可选的「远程 / Tailscale 地址」输入框，用于为非 NAS 设备或独立 HTTPS 域名等特例单独指定远程链接；远程模式下优先使用单卡 `alt_url`。
- **自动环境识别 + 顶栏一键切换**：前端自动识别 Tailscale CGNAT 网段（`100.64.0.0/10`）、MagicDNS（`*.ts.net`）、Tailscale IPv6 及已配置主机；顶栏桌面与移动端新增「内网 / 远程」切换按钮，手动覆盖仅保存在当前标签页会话（`sessionStorage`），切换网络入口或重开页面自动回归智能检测。
- **搜索与跳转联动**：服务卡片点击跳转、悬停 `host:port` 展示、智能搜索匹配与 `Enter` 直达均同步使用当前网络模式解析后的有效地址。

### 架构、性能与兼容性
- **低耦合与高性能设计**：抽离纯函数模块 `utils/networkMode.js` 与状态管理 `composables/useNetworkMode.js`，通过 `computed` 缓存卡片解析映射表，高频搜索与悬停零重复 `URL` 解析；合并 `ServiceCard` 内部重复 `new URL()` 调用。
- **零侵入探活与平滑升级**：后端 `items` 表启动时自动增量迁移 `alt_url` 列，JSON 备份导入导出同步支持 `alt_url` 及 `lan_host` / `remote_host` 且兼容旧版备份；前后端统一严格校验 `http/https` 协议及合法主机名/IPv6；修改 `alt_url` 不触发内网探活缓存失效。

---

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

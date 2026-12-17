# catpapadog-navpanel

纯本地、个人自用的极简 Bento（便当盒）风格 NAS 导航面板。无账号登录、无后台常驻探活轮询（不唤醒 NAS 机械硬盘）、单容器开箱即用。

## 特性一览

- **多尺寸 Bento 网格**：桌面端 5 列自适应网格，支持 `1×1` / `2×1` / `1×2` / `2×2` 卡片尺寸混排、紧凑/舒适密度切换与独立可拖拽 `1×2` 系统状态监控小组件。
- **内网 / 远程（Tailscale）双地址自动切换**：配置 NAS 内网 IP 后，出门通过 Tailscale（`100.64.0.0/10`、`*.ts.net`）或远程域名访问面板时自动切换为远程模式并替换主机保留端口，同时支持单卡自定义远程地址覆盖与顶栏一键手动切换。
- **全屏电子时钟屏保**：内置 6 种时钟样式（机械翻页、极简大字、堆叠海报、瑞士表盘、赛博霓虹、玻璃环表）、内置氛围与自定义上传壁纸、防烧屏微移、Wake Lock 常亮及低功耗自适应休眠调度。
- **智能搜索**：全局按 `/` 聚焦搜索框，`Esc` 失焦；有本地匹配时 `Enter` 直达首个匹配服务，`Shift + Enter` 强制网页搜索。
- **平时极简，编辑防误删**：默认隐藏所有管理按钮；开启编辑模式后支持同组及跨分类拖拽排序、切换尺寸与 3 秒内联二次确认删除。
- **硬盘休眠友好**：无后台定时探活任务，仅在页面请求时按需异步探活（60 秒缓存 + Singleflight 并发合并）；磁盘容量监控内置 60 秒缓存，支持多存储池自动去重并在小组件中分别独立展示。
- **单文件 SQLite + 完整 ZIP 备份（含图标与壁纸）**：默认 WAL 模式，支持一键导出/原子恢复包含全部分类、卡片、站点设置、本地图标与屏保壁纸的 `.zip` 完整备份包（向下兼容旧版 `.json`），并内置未引用图标一键清理。

## 本地开发启动

### 1. 启动后端（端口 `8000`）

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. 启动前端（端口 `5173`）

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`，Vite 已自动代理 `/api` 与 `/uploads` 至 `http://127.0.0.1:8000`。

## Docker Compose 一键部署

在项目根目录执行（群晖等 NAS 首次部署请先创建 `./data` 目录以避免 bind mount 报错）：

```bash
mkdir -p data
docker compose up -d --build
```

部署完成后访问：`http://<你的NAS局域网IP>:8080`

> **提示**：添加服务卡片时建议填写 NAS 局域网 IP（如 `http://192.168.1.10:8096`），不要填写 `localhost`，避免容器内探活指向容器自身。如需异地通过 Tailscale 访问，可在「面板设置 → 双地址与远程访问」填写 NAS 内网 IP，出门打开 Tailscale 地址即可自动切换。

## 挂载 NAS 存储空间监控示例

默认情况下，系统状态小组件监控 `DATA_DIR`（`/data`）所在分区的剩余空间。如需监控群晖 / 飞牛 / Unraid 等 NAS 的主存储池，可按以下方式修改 `docker-compose.yml`：

### 示例 1：挂载单个存储空间（例如 `/volume1`）

```yaml
services:
  catpapadog-navpanel:
    build: .
    container_name: catpapadog-navpanel
    restart: unless-stopped
    ports:
      - "8080:8000"
    environment:
      - DATA_DIR=/data
      - MONITOR_DISK_PATH=/nas-vol1
    volumes:
      - ./data:/data
      - /volume1:/nas-vol1:ro
```

### 示例 2：同时挂载两个（或多个）存储空间（例如 `/volume1` 与 `/volume2`）

将多个宿主机存储空间分别以只读（`:ro`）挂载到容器内的不同目录，然后在 `MONITOR_DISK_PATH` 中用**英文逗号 `,`** 分隔即可（支持 `名称:路径` 自定义显示名；不写名称时自动显示为「存储 1」「存储 2」），系统状态小组件会自动**分开显示**每块存储空间的使用率与剩余容量：

```yaml
services:
  catpapadog-navpanel:
    build: .
    container_name: catpapadog-navpanel
    restart: unless-stopped
    ports:
      - "8080:8000"
    environment:
      - DATA_DIR=/data
      # 多个存储空间路径用英文逗号分隔（可选 "名称:路径" 自定义标签），小组件将分开显示各存储池占用率与剩余空间
      - MONITOR_DISK_PATH=存储1:/nas-vol1,存储2:/nas-vol2
    volumes:
      - ./data:/data
      - /volume1:/nas-vol1:ro
      - /volume2:/nas-vol2:ro
      # 如有第 3 个存储空间可继续追加：
      # - /volume3:/nas-vol3:ro
```

> **说明**：
> - 挂载路径末尾建议保留 `:ro`（只读挂载），更安全且仅用于读取空间统计。
> - **最小权限技巧**：Linux 按所在分区统计容量，不必挂载整个存储卷根路径，可在对应存储空间下新建一个空目录挂载（例如 `- /volume1/你的共享文件夹/disk-probe:/nas-vol1:ro`），同样能准确统计整个存储池容量且不暴露卷内其他文件。
> - 后端会自动按文件系统设备号去重（避免把同一存储池下的两个子目录重复相加），并内置 60 秒内存缓存，尽量减少对 NAS 机械硬盘休眠的影响。

修改完成后重新应用配置：

```bash
docker compose up -d
```

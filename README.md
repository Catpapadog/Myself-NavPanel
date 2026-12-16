# BentoNAS

纯本地、单人自用的极简 Bento（便当盒）风格 NAS 导航面板。无账号登录、无后台轮询（不唤醒 NAS 机械硬盘）、单容器开箱即用。

## 特性一览

- **紧凑 Bento 网格**：桌面端 5 列自适应网格，支持 `1×1` / `2×1` 卡片尺寸混排与紧凑/舒适密度切换。
- **智能搜索**：全局按 `/` 聚焦搜索框，`Esc` 失焦；有本地匹配时 `Enter` 直达首个匹配服务，`Shift + Enter` 强制网页搜索。
- **平时极简，编辑防误删**：默认隐藏所有管理按钮；开启编辑模式后支持 `sortablejs` 同组拖拽排序、切换尺寸及 3 秒内联二次确认删除。
- **硬盘休眠友好**：无后台定时轮询任务，仅在页面请求时触发按需异步探活（内置 60 秒内存缓存）。
- **单文件 SQLite + 事务级 JSON 备份**：默认启用 WAL 模式，支持导出与事务级原子恢复 JSON 备份。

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

在项目根目录执行：

```bash
docker compose up -d --build
```

部署完成后访问：`http://<你的NAS局域网IP>:8080`

> **提示**：添加服务卡片时建议填写 NAS 局域网 IP（如 `http://192.168.1.10:8096`），不要填写 `localhost`，避免容器内探活指向容器自身。

## 挂载额外 NAS 磁盘监控示例

默认情况下，顶栏状态胶囊监控 `DATA_DIR`（`/data`）所在分区的剩余空间。如需监控群晖/飞牛/Unraid 等 NAS 主存储池（例如 `/volume1`），修改 `docker-compose.yml`：

```yaml
services:
  bento-nas:
    build: .
    container_name: bento-nas
    restart: unless-stopped
    ports:
      - "8080:8000"
    environment:
      - DATA_DIR=/data
      - MONITOR_DISK_PATH=/nas-storage
    volumes:
      - ./data:/data
      - /volume1:/nas-storage:ro
```

然后重新应用配置：

```bash
docker compose up -d
```

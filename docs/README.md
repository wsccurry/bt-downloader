# BT Downloader

基于 Web 的 BitTorrent 下载管理器，支持磁力链接和 .torrent 文件上传，内置流媒体播放功能。

## 功能特性

### 任务管理

- 添加下载任务（磁力链接 / .torrent 文件上传）
- 任务列表实时展示（名称、进度、速度、种子/连接数、状态）
- 暂停 / 恢复 / 删除任务
- 全部暂停
- 任务详情页查看完整信息和文件列表

### 文件管理

- 查看种子内文件列表（文件名、大小、下载进度）
- 单文件优先级设置（忽略 / 低 / 正常 / 高）
- 仅下载指定文件

### 流媒体播放

- 支持边下边播，无需等待下载完成
- 按 Range 请求分片传输，支持拖动进度条
- 自动识别常见媒体格式（MP4 / MKV / AVI / MP3 / FLAC / WAV / WebM）
- 优先下载播放所需分片，减少缓冲等待

### 设置

| 设置项 | 说明 | 默认值 |
|--------|------|--------|
| 监听端口 | BT 协议监听端口 | 6881 |
| 加密模式 | prefer / force / disabled | prefer |
| uTP | 基于 UDP 的传输协议，抗运营商限速 | 开启 |
| DHT | 分布式哈希表，无 Tracker 时发现节点 | 开启 |
| 下载限速 | 0 = 不限（字节/秒） | 0 |
| 上传限速 | 0 = 不限（字节/秒） | 0 |
| 磁盘缓存 | 磁盘读写缓存大小（MB） | 256 |
| 最大连接数 | 全局最大连接数 | 800 |
| 活跃下载数 | 同时活跃的下载任务数 | 10 |
| 下载目录 | 文件保存路径 | ~/Downloads/bt-downloader |
| 自动更新 Tracker | 从公共列表自动更新 Tracker 服务器 | 开启 |

### 实时状态

- WebSocket 推送任务状态变更（每秒更新）
- 页面顶栏实时显示全局下载/上传速率
- 无需刷新页面

## 技术栈

| 层 | 技术 |
|----|------|
| 后端 | Python 3.11 + FastAPI + libtorrent + uvicorn |
| 前端 | Vue 3 + Vite + Element Plus + Vue Router + Axios |
| 下载引擎 | libtorrent（C++ 库，Python 绑定） |
| 部署 | Docker 多阶段构建 |

## 项目结构

```
bt-downloader/
├── Dockerfile              # Docker 多阶段构建
├── docker-compose.yml      # Docker Compose 配置
├── backend/
│   ├── main.py             # FastAPI 入口，生命周期管理
│   ├── config.py           # 配置模型，JSON 持久化
│   ├── models.py           # Pydantic 数据模型
│   ├── engine.py           # libtorrent 引擎（单例）
│   ├── requirements.txt    # Python 依赖
│   ├── api/
│   │   ├── tasks.py        # 任务 CRUD 接口
│   │   ├── stream.py       # 流媒体播放接口
│   │   ├── settings.py     # 设置读写接口
│   │   └── ws.py           # WebSocket 实时推送
│   └── services/
│       └── tracker_updater.py  # Tracker 列表自动更新
├── frontend/
│   ├── package.json
│   ├── vite.config.js      # Vite 配置（含 API 代理）
│   └── src/
│       ├── main.js         # Vue 应用入口
│       ├── App.vue         # 根组件（顶栏 + 全局速率）
│       ├── api/index.js    # Axios HTTP 客户端 + WebSocket
│       ├── router/index.js # 路由配置
│       ├── components/
│       │   └── AddTaskDialog.vue  # 添加任务对话框
│       └── views/
│           ├── TaskList.vue    # 任务列表页
│           ├── TaskDetail.vue  # 任务详情页
│           ├── Player.vue      # 流媒体播放页
│           └── Settings.vue    # 设置页
└── docs/
    └── README.md           # 本文档
```

## 部署方式

### 方式一：Docker 部署（推荐）

#### 前提条件

- Docker 20.10+
- Docker Compose V2

#### 启动

```bash
docker-compose up -d --build
```

启动后访问 `http://localhost:8080`。

#### 配置说明

容器内配置：

| 路径 | 说明 |
|------|------|
| `/home/appuser/.bt-downloader/config.json` | 应用配置（自动创建） |
| `/home/appuser/Downloads/bt-downloader` | 下载文件存储目录 |

通过 Docker Volume 持久化，容器重建后数据不丢失。

#### 端口说明

| 端口 | 协议 | 用途 |
|------|------|------|
| 8080 | TCP | Web UI + API |
| 6881 | TCP | BT 数据传输 |
| 6881 | UDP | uTP / DHT |

#### 资源需求

| 资源 | 最低 | 推荐 |
|------|------|------|
| CPU | 1 核 | 2 核 |
| 内存 | 512 MB | 1 GB |
| 磁盘 | 1 GB（镜像） | 取决于下载量 |

默认 `docker-compose.yml` 设置了 512MB 内存限制。默认磁盘缓存 256MB，低配服务器可在设置页调低到 64-128MB。

#### 常用命令

```bash
# 启动
docker-compose up -d --build

# 查看日志
docker-compose logs -f

# 停止
docker-compose down

# 停止并删除数据
docker-compose down -v
```

#### 自定义配置

编辑 `docker-compose.yml` 按需修改：

```yaml
services:
  bt-downloader:
    ports:
      - "9090:8080"    # 修改 Web 端口
      - "6881:6881/tcp"
      - "6881:6881/udp"
    mem_limit: 1g       # 调整内存限制
```

修改后重新启动：

```bash
docker-compose up -d --build
```

---

### 方式二：本地开发

前后端分别启动，Vite 自动代理 API 和 WebSocket 请求到后端。

#### 后端（端口 8080）

需要 **Python 3.11**（libtorrent 在 Windows 上仅对 3.11 提供预编译 wheel）。

```bash
cd backend

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Linux / macOS:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 启动
uvicorn main:app --host 0.0.0.0 --port 8080
```

> **Windows 用户注意**：`libtorrent-rasterbar` 在 Python 3.12 上没有预编译 wheel。如果安装失败，请使用 Python 3.11 或直接用 Docker 部署。

#### 前端（端口 5173）

需要 Node.js 20+。

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

访问 `http://localhost:5173`，API 请求自动代理到后端 8080 端口。

---

### 方式三：生产模式（后端托管前端）

先构建前端，然后由 FastAPI 直接托管静态文件，无需 Nginx。

```bash
# 构建前端
cd frontend
npm run build

# 启动后端（自动检测 frontend/dist/ 并托管）
cd ../backend
uvicorn main:app --host 0.0.0.0 --port 8080
```

访问 `http://localhost:8080`。

## API 接口

### 任务管理

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/tasks` | 添加任务（magnet URI 或 .torrent 文件上传） |
| `GET` | `/api/tasks` | 获取所有任务列表 |
| `GET` | `/api/tasks/{id}` | 获取单个任务状态 |
| `DELETE` | `/api/tasks/{id}` | 删除任务 |
| `POST` | `/api/tasks/{id}/pause` | 暂停任务 |
| `POST` | `/api/tasks/{id}/resume` | 恢复任务 |
| `GET` | `/api/tasks/{id}/files` | 获取文件列表 |
| `PUT` | `/api/tasks/{id}/files/{index}/priority` | 设置文件优先级 |

### 流媒体

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/tasks/{id}/stream/{file_index}` | 流式播放文件，支持 Range 请求 |

### 设置与统计

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/settings` | 获取设置 |
| `PUT` | `/api/settings` | 更新设置 |
| `GET` | `/api/stats` | 获取全局统计（速率、任务数） |

### WebSocket

| 路径 | 说明 |
|------|------|
| `/ws/tasks` | 实时任务状态推送（每秒更新，JSON 格式） |

### 添加任务示例

**磁力链接：**

```bash
curl -X POST http://localhost:8080/api/tasks \
  -F "source=magnet:?xt=urn:btih:..."
```

**上传种子文件：**

```bash
curl -X POST http://localhost:8080/api/tasks \
  -F "file=@example.torrent"
```

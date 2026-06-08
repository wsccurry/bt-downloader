# BT Downloader

基于 Web 的 BitTorrent 下载管理器，支持磁力链接和 .torrent 文件上传，内置流媒体播放功能。

提供 Windows 安装包、便携版、Docker 三种部署方式。

## 功能特性

### 任务管理

- 添加下载任务（磁力链接 / .torrent 文件上传）
- 任务列表实时展示（名称、进度、速度、种子/连接数、状态）
- 暂停 / 恢复 / 删除任务
- 全部暂停
- 任务详情页查看完整信息和文件列表
- **下载任务持久化** — 关闭应用后任务自动恢复，不丢失进度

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

| 设置项 | 说明 | 默认值 | 即时生效 |
|--------|------|--------|----------|
| 监听端口 | BT 协议监听端口 | 6881 | 是 |
| 加密模式 | prefer / force / disabled | prefer | 是 |
| uTP | 基于 UDP 的传输协议，抗运营商限速 | 开启（Docker 下禁用） | 是 |
| DHT | 分布式哈希表，无 Tracker 时发现节点 | 开启（Docker 下禁用） | 是 |
| LSD | 本地服务发现 | 开启（Docker 下禁用） | 是 |
| SSRF Mitigation | SSRF 防护，某些网络下可能导致 tracker 不可达 | 开启（Docker 下强制关闭） | 是 |
| 下载限速 | 0 = 不限（字节/秒） | 0 | 是 |
| 上传限速 | 0 = 不限（字节/秒） | 0 | 是 |
| 磁盘缓存 | 磁盘读写缓存大小（MB） | 128 | 是 |
| 最大连接数 | 全局最大连接数 | 800 | 是 |
| 活跃下载数 | 同时活跃的下载任务数 | 10 | 是 |
| 下载目录 | 文件保存路径 | ~/Downloads/bt-downloader | 是 |
| 自动更新 Tracker | 从公共列表自动更新 Tracker 服务器 | 开启 | 是 |

> 所有设置保存后即时生效，无需重启。

### Tracker 管理

- 自动从 4 个公共 Tracker 列表源获取并合并（XIU2、ngosang best/all）
- 去重后保留可靠性排序（优先使用高质量源）
- Docker 环境下自动过滤仅保留 HTTPS Tracker
- 默认每小时自动更新

### 实时状态

- WebSocket 推送任务状态变更（每秒更新）
- 页面顶栏实时显示全局下载/上传速率
- 无需刷新页面

### 下载引擎性能优化

基于 libtorrent 官方调优指南和 qBittorrent 高性能配置，内置以下优化：

| 参数 | 值 | 作用 |
|------|---|------|
| 磁盘 I/O 线程 | 16 | 并行磁盘读写，跟上高速下载 |
| 磁盘队列上限 | 7 MB | 避免下载速率被磁盘瓶颈限速 |
| 连接速率 | 200/s | 快速建立 peer 连接 |
| 初始连接加速 | 60 | tracker 响应后立即发起大量连接 |
| Socket 缓冲区 | 1 MB | 高延迟高吞吐连接的关键优化 |
| 发送缓冲水位 | 3 MB | 提升上下行吞吐量上限 |
| 请求队列 | 1500 | 单 peer 最大流水线请求数 |
| 块亲和性 | 开启 | 4MB 连续块下载，减少磁盘寻道 |
| 缓存推荐 | 开启 | 向 peer 推荐已缓存 piece，提升做种效率 |

## 技术栈

| 层 | 技术 |
|----|------|
| 后端 | Python 3.12 + FastAPI + libtorrent 2.0 + uvicorn |
| 前端 | Vue 3 + Vite + Element Plus + Vue Router + Axios |
| 下载引擎 | libtorrent（C++ 库，Python 绑定） |
| 桌面客户端 | pyWebView（系统 WebView2）+ pystray（系统托盘） |
| 打包 | PyInstaller + Inno Setup 6 |

## 项目结构

```
bt-downloader/
├── desktop.py              # 桌面客户端入口（pyWebView + 系统托盘）
├── bt-downloader.spec      # PyInstaller 打包配置
├── build.bat               # Windows 一键构建脚本
├── installer.iss           # Inno Setup 安装程序配置
├── start.bat               # Windows 一键启动脚本（开发用）
├── Dockerfile              # Docker 多阶段构建
├── docker-compose.yml      # Docker Compose 配置
├── backend/
│   ├── main.py             # FastAPI 入口，生命周期管理
│   ├── config.py           # 配置模型，运行时检测
│   ├── models.py           # Pydantic 数据模型
│   ├── engine.py           # libtorrent 引擎（单例，含性能调优）
│   ├── requirements.txt    # Python 依赖
│   ├── api/
│   │   ├── tasks.py        # 任务 CRUD 接口
│   │   ├── stream.py       # 流媒体播放接口
│   │   ├── settings.py     # 设置读写（即时生效）+ 系统信息接口
│   │   └── ws.py           # WebSocket 实时推送
│   └── services/
│       ├── tracker_updater.py  # 多源 Tracker 列表自动更新
│       └── task_store.py       # 任务持久化存储（原子写入）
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
│           └── Settings.vue    # 设置页（含运行模式 + 实时状态）
└── docs/
    └── README.md           # 本文档
```

## 部署方式

### 方式一：Windows 安装包（推荐）

下载安装包，双击安装即可使用，无需安装 Python/Node.js。

#### 下载

- `BT-Downloader-Setup-x.x.x.exe` — 安装版（开始菜单 + 桌面快捷方式 + 可选开机自启）
- `BT-Downloader-Portable-x.x.x.zip` — 便携版（解压即用）

#### 从源码构建

前置条件：
- Python 3.12（Anaconda 或官方安装）
- Node.js 20+
- Inno Setup 6（可选，用于生成安装包）

```bash
build.bat
```

脚本自动完成：前端构建 → PyInstaller 打包 → 生成安装包 + 便携版 ZIP。

输出：
- `dist/BT-Downloader/` — 便携版目录
- `output/BT-Downloader-Setup-x.x.x.exe` — 安装程序
- `output/BT-Downloader-Portable-x.x.x.zip` — 便携版压缩包

#### 桌面客户端特性

- 原生窗口（系统 WebView2），无浏览器地址栏
- 关闭窗口最小化到系统托盘，右键托盘图标可恢复/退出
- 自动检测可用端口（默认 8088）
- WebView2 运行时缺失时自动提示安装
- 单实例运行（防止重复启动）
- 退出时自动保存任务进度

---

### 方式二：Windows 原生运行（开发/调试）

原生模式下所有 BT 功能完整可用（DHT、uTP、LSD、所有类型 Tracker），下载速度和 peer 发现能力最优。

#### 前提条件

- **Python 3.12**（libtorrent Windows 预编译包）— [下载](https://www.python.org/downloads/)
- **Node.js 20+**（仅首次运行需要，用于构建前端）— [下载](https://nodejs.org/)

#### 一键启动

双击 `start.bat`，脚本会自动：
1. 检测 Python 版本
2. 创建虚拟环境并安装依赖
3. 构建前端（如未构建）
4. 启动后端服务

启动后访问 `http://localhost:8088`。

#### 手动启动

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8088
```

如需前端开发模式（热重载）：

```bash
cd frontend
npm install
npm run dev
# 访问 http://localhost:5173，API 自动代理到后端 8088
```

---

### 方式三：Docker 部署

#### 前提条件

- Docker 20.10+
- Docker Compose V2

#### 启动

```bash
docker-compose up -d --build
```

启动后访问 `http://localhost:8088`。

> **Docker Desktop for Windows 用户注意：** Docker Desktop 在 Windows 上通过 WSL2/Hyper-V 虚拟化运行，存在以下限制：
>
> - **UDP 网络不通**：DHT、uTP、LSD 等 UDP 协议功能无法使用
> - **仅 HTTPS Tracker 可用**：UDP Tracker 和非标准端口 HTTP Tracker 无法连接
> - **Peer 发现受限**：DHT 是 BT 最重要的 peer 发现机制，在 Docker 中不可用会导致热门资源也可能找不到 peer
>
> 如需完整的 BT 功能，推荐使用 **Windows 安装包（方式一）** 或 **Windows 原生运行（方式二）**。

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
| 8088 | TCP | Web UI + API |
| 6881 | TCP | BT 数据传输 |
| 6881 | UDP | uTP / DHT（Docker Desktop Windows 下不可用） |

#### 资源需求

| 资源 | 最低 | 推荐 |
|------|------|------|
| CPU | 1 核 | 2 核 |
| 内存 | 512 MB | 1 GB |
| 磁盘 | 1 GB（镜像） | 取决于下载量 |

默认 `docker-compose.yml` 设置了 1GB 内存限制。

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

---

### 方式四：WSL2 原生部署

在 WSL2 中直接运行（不使用 Docker Desktop），绕过 Docker 网络限制，获得完整的 BT 功能。

```bash
# 在 WSL2 Ubuntu 中
cd /path/to/bt-downloader/backend

# 安装依赖
sudo apt update
sudo apt install python3.12 python3.12-venv python3-pip
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 构建前端（如需要）
cd ../frontend
npm install
npm run build

# 启动
cd ../backend
uvicorn main:app --host 0.0.0.0 --port 8088
```

从 Windows 浏览器访问 `http://localhost:8088`。

---

### 方式五：本地开发

前后端分别启动，Vite 自动代理 API 和 WebSocket 请求到后端。

#### 后端（端口 8088）

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8088
```

#### 前端（端口 5173）

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`，API 请求自动代理到后端 8088 端口。

---

### 方式六：生产模式（后端托管前端）

先构建前端，然后由 FastAPI 直接托管静态文件，无需 Nginx。

```bash
cd frontend
npm run build
cd ../backend
uvicorn main:app --host 0.0.0.0 --port 8088
```

访问 `http://localhost:8088`。

## 部署方式对比

| 特性 | 安装包 | Windows 原生 | Docker | WSL2 原生 |
|------|--------|-------------|--------|-----------|
| 需安装依赖 | 否 | Python + Node | Docker | Python + Node |
| DHT | 可用 | 可用 | 不可用 | 可用 |
| uTP | 可用 | 可用 | 不可用 | 可用 |
| LSD | 可用 | 可用 | 不可用 | 可用 |
| 所有 Tracker 类型 | 可用 | 可用 | 仅 HTTPS | 可用 |
| 下载速度 | 最优 | 最优 | 受限 | 接近原生 |
| 系统托盘 | 有 | 无 | 无 | 无 |
| 原生窗口 | 有 | 无（浏览器） | 无（浏览器） | 无（浏览器） |
| 部署复杂度 | 最低 | 低 | 低 | 中 |
| 环境隔离 | 无 | 无 | 完全隔离 | 部分 |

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
| `PUT` | `/api/settings` | 更新设置（即时生效） |
| `GET` | `/api/system-info` | 获取运行模式、功能启用状态（读取 libtorrent 实际运行时值） |
| `GET` | `/api/stats` | 获取全局统计（速率、任务数） |

### WebSocket

| 路径 | 说明 |
|------|------|
| `/ws/tasks` | 实时任务状态推送（每秒更新，JSON 格式） |

### 添加任务示例

**磁力链接：**

```bash
curl -X POST http://localhost:8088/api/tasks \
  -F "source=magnet:?xt=urn:btih:..."
```

**上传种子文件：**

```bash
curl -X POST http://localhost:8088/api/tasks \
  -F "file=@example.torrent"
```

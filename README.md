# PetCare-Agent

宠物医院智能分诊、建档与服务咨询 Agent 系统 MVP。

第一阶段目标是跑通核心闭环：

```text
用户预问诊 -> 结构化摘要和风险分级 -> 建档入库 -> 预约 -> 后台可见
```

当前版本已支持接入真实 Dify workflow，并保留内置规则分诊作为回退，避免 Agent 平台异常阻塞业务系统演示。

## 技术栈

- 前端：Vue 3 + Vite
- 后端：FastAPI + SQLAlchemy
- 数据库：MySQL 8 Docker 容器
- Agent：真实 Dify workflow + 内置规则回退，后续接入 RagFlow

## 目录结构

```text
backend/        FastAPI 后端
frontend/       Vue 前端和后台 MVP
docs/           Dify 契约、演示验收、部署说明
.github/        PR 模板
docker-compose.yml
.env.example
```

## 本地启动

### 1. 启动 MySQL

```powershell
docker compose up -d mysql
```

默认连接信息：

- Host: `127.0.0.1`
- Port: `3306`
- Database: `petcare_agent`
- User: `petcare`
- Password: `petcare123`

### 2. 准备环境变量

```powershell
copy .env.example .env
```

### 3. 启动后端

建议使用 Python 3.12 创建虚拟环境。先确认当前 `python` 指向：

```powershell
python --version
where.exe python
```

如果显示的是 Python 3.12，可以直接执行：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

如果 `python` 指向 Miniconda Python 3.13，且创建 venv 时遇到 `ensurepip` 权限问题，请改用本机 Python 3.12 解释器创建：

```powershell
cd backend
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端地址：

- API: http://127.0.0.1:8000
- OpenAPI: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/health

说明：如果需要让 Docker 中的 Dify 调用本机 FastAPI 工具，后端必须监听
`0.0.0.0:8000`。只监听 `127.0.0.1:8000` 时，浏览器本机访问正常，但 Dify
容器会连接失败。

### 4. 启动前端

PowerShell 默认可能禁止执行 `npm.ps1`，请使用 `npm.cmd`：

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

前端地址：http://127.0.0.1:5173

## 本地验证

后端核心闭环测试使用 Python 内置 `unittest`，不需要额外安装 pytest：

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

前端构建验证：

```powershell
cd frontend
npm.cmd run build
```

真实 Dify 演示前检查：

```powershell
cd backend
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe scripts\check_demo_readiness.py
```

该脚本会检查后端 health、Dify 配置、`source=dify` 和中文风险等级；如果任一关键项失败，会以非 0 状态退出。

## 演示流程

1. 打开前端。
2. 在“用户问诊”页使用默认示例数据，点击“预问诊”。
3. 点击“建档入库”。
4. 点击“创建预约”。
5. 自动切到“后台查看”，确认宠物档案、问诊记录、预约列表都有数据。

## GitHub 协作

分支策略：

- `main`：稳定演示和交付分支。
- `dev`：日常集成分支。
- `feature/*`：功能分支。

建议功能分支：

- `feature/project-bootstrap`
- `feature/backend-core-api`
- `feature/frontend-mvp-flow`
- `feature/docs-dify-contract`

提交规范：

- `feat:` 新功能
- `fix:` 修复问题
- `docs:` 文档
- `refactor:` 小范围重构

## 后续路线

1. 接入 RagFlow 知识库，实现 RAG 优先、搜索兜底。
2. 增加医生信息、服务价格、在售宠物、RBAC 和运营统计。
3. 持续记录 `source` 字段，监控 Dify 命中和回退比例。
4. 按 `docs/deployment.md` 升级到真实宠物医院生产部署。

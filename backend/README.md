# Backend

## Windows PowerShell

建议使用 Python 3.12。先确认解释器：

```powershell
python --version
where.exe python
```

如果 `python` 是 Python 3.12：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example ..\.env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

如果 `python` 指向 Miniconda Python 3.13，且创建 venv 时遇到 `ensurepip` 权限问题：

```powershell
cd backend
C:\Users\LTY\AppData\Local\Programs\Python\Python312\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy ..\.env.example ..\.env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

OpenAPI: http://127.0.0.1:8000/docs

如果 Dify 在 Docker 中调用本机后端工具，必须用 `--host 0.0.0.0` 启动后端；
否则 FastAPI 只监听 `127.0.0.1`，容器侧无法访问。

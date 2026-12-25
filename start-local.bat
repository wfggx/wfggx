@echo off
REM 条令知识工程平台 · 单端口一键启动（Windows 双击即可）
REM 无需 Docker 与前端编译：使用随包前端构建产物与真实知识图谱快照
setlocal
cd /d "%~dp0"

REM 优先使用已有虚拟环境，没有则自动创建
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto :err
)

REM 核心依赖缺失时自动安装
".venv\Scripts\python.exe" -c "import uvicorn" >nul 2>&1
if errorlevel 1 (
  echo ==^> 安装 Python 依赖...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto :err
)

REM 幂等准备随机密钥与管理员口令，不回显明文
".venv\Scripts\python.exe" scripts\prepare_env.py
if errorlevel 1 goto :err

REM 启动单端口服务（API 与前端同源）
".venv\Scripts\python.exe" scripts\start_server.py
goto :eof

:err
echo 启动失败，请确认已安装 Python 3.11+ 且可访问 PyPI 后重试。
pause

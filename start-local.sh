#!/usr/bin/env bash
# 条令知识工程平台 · 单端口一键启动（Linux / macOS / Git Bash）
# 无需 Docker 与前端编译：使用随包附带的前端构建产物与真实知识图谱快照
# 用法：./start-local.sh
set -euo pipefail  # 严格错误模式：任一命令失败即中止

ROOT="$(cd "$(dirname "$0")" && pwd)"  # 定位部署包根目录
cd "$ROOT"  # 切换工作目录到部署包根目录

# 选择 Python 解释器：优先已有虚拟环境，避免污染系统 Python
if [ -x "$ROOT/.venv/bin/python" ]; then  # Linux/macOS 现有虚拟环境
  PY="$ROOT/.venv/bin/python"  # 使用该虚拟环境解释器
elif [ -x "$ROOT/.venv/Scripts/python.exe" ]; then  # Git Bash 下的 Windows 虚拟环境
  PY="$ROOT/.venv/Scripts/python.exe"  # 使用该虚拟环境解释器
else  # 无虚拟环境时创建
  python3 -m venv "$ROOT/.venv"  # 新建隔离虚拟环境
  PY="$ROOT/.venv/bin/python"  # 默认指向新建解释器
  if [ ! -x "$PY" ]; then PY="$ROOT/.venv/Scripts/python.exe"; fi  # Windows 路径兼容
fi  # 解释器选择结束

# 依赖检查与自动安装：仅缺少核心依赖时执行
if ! "$PY" -c "import uvicorn" >/dev/null 2>&1; then  # 缺少核心依赖
  echo "==> 安装 Python 依赖..."  # 提示安装进度
  "$PY" -m pip install --disable-pip-version-check -r requirements.txt  # 安装依赖清单
fi  # 依赖就绪

# 环境初始化：首次启动生成随机密钥与管理员口令并写入 .env
"$PY" scripts/prepare_env.py  # 幂等准备安全配置，不回显明文口令

# 启动单端口服务：由 start_server.py 加载 .env 并托管前端构建产物
exec "$PY" scripts/start_server.py  # 启动服务并接管当前进程

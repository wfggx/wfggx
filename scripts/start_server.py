"""交付包单端口服务启动器（M37）。

跨平台统一入口：加载 .env 到进程环境后启动 uvicorn，同时提供 API 与
随包前端构建产物（SERVE_FRONTEND=1），并触发空库真实快照自举。
"""
from __future__ import annotations  # 延迟注解求值，兼容低版本 Python

import os  # 向进程注入环境配置
import sys  # 控制进程退出码与解释器路径
from pathlib import Path  # 定位部署包根目录

import uvicorn  # ASGI 服务器

ROOT = Path(__file__).resolve().parents[1]  # 部署包根目录
SCRIPTS_DIR = ROOT / "scripts"  # 辅助脚本目录
if str(SCRIPTS_DIR) not in sys.path:  # 避免重复加入模块搜索路径
    sys.path.insert(0, str(SCRIPTS_DIR))  # 保证同目录模块可导入

from prepare_env import parse_env  # 复用环境文件解析器


def load_env() -> None:  # 将环境文件注入当前进程
    """显式加载 .env，确保 main.py 直接读取的 DEFAULT_ADMIN_PASSWORD 生效。"""
    env_path = ROOT / ".env"  # 环境配置文件路径
    if not env_path.exists():  # 无环境文件时保持默认配置
        return  # 直接返回
    for key, value in parse_env(env_path.read_text(encoding="utf-8")).items():  # 遍历键值对
        os.environ.setdefault(key, value)  # 不覆盖调用方已显式传入的环境变量
    os.environ["SERVE_FRONTEND"] = "1"  # 强制单端口同源托管随包前端


def main() -> int:  # 启动服务并返回退出码
    """加载配置后启动单端口服务。"""
    os.chdir(ROOT)  # 统一工作目录到部署包根
    load_env()  # 注入 .env 配置
    port = int(os.getenv("PORT", "8765"))  # 支持通过 PORT 覆盖默认单端口
    print(f"==> 启动条令知识工程平台（单端口 {port}）...")  # 启动提示
    print(f"==> 访问 http://127.0.0.1:{port}")  # 访问地址
    uvicorn.run(  # 启动 ASGI 服务器
        "app.main:app",  # 应用导入路径
        host="0.0.0.0",  # 监听所有网卡，便于客户内网访问
        port=port,  # 默认单端口，可由 PORT 覆盖
        app_dir=str(ROOT / "backend"),  # 后端源码目录
    )  # 服务退出后返回
    return 0  # 正常退出码


if __name__ == "__main__":  # 仅作为脚本直接执行时进入主流程
    sys.exit(main())  # 执行启动器并返回退出码

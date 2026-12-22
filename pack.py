"""客户交付打包脚本。

生成 dist-package/条令知识工程平台-<版本>-<日期>.zip：
- 包含：后端源码、迁移、种子、前端源码、Docker 部署配置、部署手册、依赖清单
- 排除：.env 密钥、*.db 数据库、真实条令原文、node_modules、.venv、缓存、截图、走查报告
- 客户拿到 zip 后：按《部署手册.md》执行 deploy.sh / deploy.bat 即可一键部署（空库自建）
用法：python pack.py
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import zipfile  # 引入 zipfile：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parent # 定义模块级常量 ROOT，约束处理边界
OUT_DIR = ROOT / "dist-package" # 定义模块级常量 OUT_DIR，约束处理边界
VERSION = "v1.0.0-M30" # 定义模块级常量 VERSION，约束处理边界
STAMP = datetime.now(timezone.utc).strftime("%Y%m%d") # 定义模块级常量 STAMP，约束处理边界

# 顶部包含的文件
INCLUDE_FILES = [
    "Dockerfile", "docker-compose.yml", ".env.docker.example", # 按业务契约完成当前步骤处理
    "requirements.txt", "README.md", "部署手册.md", "启动说明.md", # 按业务契约完成当前步骤处理
    "deploy.sh", "deploy.bat", "pack.py", ".gitignore", # 按业务契约完成当前步骤处理
]
# 整目录包含（相对 ROOT）
INCLUDE_DIRS = ["backend", "frontend", "deploy", "scripts", "docs/openapi.yaml"]

# 二次过滤：这些片段出现在路径中即排除
EXCLUDE_PARTS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", # 按业务契约完成当前步骤处理
    "dist", "build", ".e2e-shots", "walkthrough", ".env", "data", # 按业务契约完成当前步骤处理
}
EXCLUDE_SUFFIX = (".pyc", ".pyo", ".db", ".db-wal", ".db-shm", ".log", ".tsbuildinfo") # 定义模块级常量 EXCLUDE_SUFFIX，约束处理边界
EXCLUDE_NAMES = {".env", ".env.local", ".env.production"} # 定义模块级常量 EXCLUDE_NAMES，约束处理边界


def excluded(rel: Path) -> bool: # 调用 excluded：执行对应业务步骤
    parts = set(rel.parts) # 调用 set：设定字段值
    if parts & EXCLUDE_PARTS:  # 条件判定：parts & EXCLUDE_PARTS:，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    # 前端走查脚本不是产品运行所需，不进交付包；根 scripts/（导入工具）保留
    if rel.parts[:2] == ("frontend", "scripts"):
        return True # 返回当前计算或渲染结果
    if rel.name in EXCLUDE_NAMES:  # 条件判定：名称，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    # 任何 .env* 环境配置都不进交付包，唯一例外是模板文件
    if rel.name.startswith(".env") and not rel.name.endswith(".example"):
        return True # 返回当前计算或渲染结果
    if rel.name.endswith(EXCLUDE_SUFFIX):  # 条件判定：名称，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    # 真实条令原文
    if any(s in rel.name for s in ("ADRP_", "真实条令", "_result.json")):
        return True # 返回当前计算或渲染结果
    return False # 返回当前计算或渲染结果


def collect() -> list[Path]: # 调用 collect：执行对应业务步骤
    files: list[Path] = [] # 接口入参 files，由调用方按契约传入
    for f in INCLUDE_FILES:  # 遍历处理：f in INCLUDE_FILES:，逐项执行下方逻辑
        p = ROOT / f # 设定 p：保存当前步骤处理结果
        if p.is_file() and not excluded(p.relative_to(ROOT)):  # 条件判定：p.is_file() and not excluded(p.relative_to(RO，命中后进入对应处理分支
            files.append(p) # 调用 append：追加条目到集合
    for d in INCLUDE_DIRS:  # 遍历处理：d in INCLUDE_DIRS:，逐项执行下方逻辑
        p = ROOT / d # 设定 p：保存当前步骤处理结果
        if p.is_file():  # 条件判定：p.is_file():，命中后进入对应处理分支
            files.append(p) # 调用 append：追加条目到集合
        elif p.is_dir():  # 条件判定：f p.is_dir():，命中后进入对应处理分支
            for f in p.rglob("*"):  # 遍历处理：f in p.rglob("*"):，逐项执行下方逻辑
                if f.is_file() and not excluded(f.relative_to(ROOT)):  # 条件判定：f.is_file() and not excluded(f.relative_to(RO，命中后进入对应处理分支
                    files.append(f) # 调用 append：追加条目到集合
    return sorted(set(files)) # 调用 set：设定字段值


def main(): # 调用 main：执行对应业务步骤
    OUT_DIR.mkdir(exist_ok=True) # 调用 mkdir：确保目标目录存在
    zip_name = f"条令知识工程平台-{VERSION}-{STAMP}.zip" # 设定 zip_name：保存当前步骤处理结果
    zip_path = OUT_DIR / zip_name # 设定 zip_path：保存当前步骤处理结果
    files = collect() # 调用 collect：执行对应业务步骤
    base = f"条令知识工程平台-{VERSION}" # 设定 base：保存当前步骤处理结果
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:  # 上下文管理：自动获取并释放资源
        for f in files:  # 遍历处理：f in files:，逐项执行下方逻辑
            z.write(f, arcname=f"{base}/{f.relative_to(ROOT).as_posix()}") # 调用 as_posix：执行对应业务步骤
    size_mb = zip_path.stat().st_size / 1024 / 1024 # 调用 stat：执行对应业务步骤
    print(f"打包完成: {zip_path}") # 按业务契约完成当前步骤处理
    print(f"文件数: {len(files)}  大小: {size_mb:.2f} MB") # 调用 len：获取集合长度
    print("排除项: .env / *.db / 真实条令原文 / node_modules / .venv / 缓存 / 截图 / 走查报告") # 按业务契约完成当前步骤处理


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

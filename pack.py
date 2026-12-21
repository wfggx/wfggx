"""客户交付打包脚本。

生成 dist-package/条令知识工程平台-<版本>-<日期>.zip：
- 包含：后端源码、迁移、种子、前端源码、Docker 部署配置、部署手册、依赖清单
- 排除：.env 密钥、*.db 数据库、真实条令原文、node_modules、.venv、缓存、截图、走查报告
- 客户拿到 zip 后：按《部署手册.md》执行 deploy.sh / deploy.bat 即可一键部署（空库自建）
用法：python pack.py
"""
from __future__ import annotations

import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "dist-package"
VERSION = "v1.0.0-M30"
STAMP = datetime.now(timezone.utc).strftime("%Y%m%d")

# 顶部包含的文件
INCLUDE_FILES = [
    "Dockerfile", "docker-compose.yml", ".env.docker.example",
    "requirements.txt", "README.md", "部署手册.md", "启动说明.md",
    "deploy.sh", "deploy.bat", "pack.py", ".gitignore",
]
# 整目录包含（相对 ROOT）
INCLUDE_DIRS = ["backend", "frontend", "deploy", "scripts", "docs/openapi.yaml"]

# 二次过滤：这些片段出现在路径中即排除
EXCLUDE_PARTS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    "dist", "build", ".e2e-shots", "walkthrough", ".env", "data",
}
EXCLUDE_SUFFIX = (".pyc", ".pyo", ".db", ".db-wal", ".db-shm", ".log", ".tsbuildinfo")
EXCLUDE_NAMES = {".env", ".env.local", ".env.production"}


def excluded(rel: Path) -> bool:
    parts = set(rel.parts)
    if parts & EXCLUDE_PARTS:
        return True
    # 前端走查脚本不是产品运行所需，不进交付包；根 scripts/（导入工具）保留
    if rel.parts[:2] == ("frontend", "scripts"):
        return True
    if rel.name in EXCLUDE_NAMES:
        return True
    # 任何 .env* 环境配置都不进交付包，唯一例外是模板文件
    if rel.name.startswith(".env") and not rel.name.endswith(".example"):
        return True
    if rel.name.endswith(EXCLUDE_SUFFIX):
        return True
    # 真实条令原文
    if any(s in rel.name for s in ("ADRP_", "真实条令", "_result.json")):
        return True
    return False


def collect() -> list[Path]:
    files: list[Path] = []
    for f in INCLUDE_FILES:
        p = ROOT / f
        if p.is_file() and not excluded(p.relative_to(ROOT)):
            files.append(p)
    for d in INCLUDE_DIRS:
        p = ROOT / d
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for f in p.rglob("*"):
                if f.is_file() and not excluded(f.relative_to(ROOT)):
                    files.append(f)
    return sorted(set(files))


def main():
    OUT_DIR.mkdir(exist_ok=True)
    zip_name = f"条令知识工程平台-{VERSION}-{STAMP}.zip"
    zip_path = OUT_DIR / zip_name
    files = collect()
    base = f"条令知识工程平台-{VERSION}"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:
            z.write(f, arcname=f"{base}/{f.relative_to(ROOT).as_posix()}")
    size_mb = zip_path.stat().st_size / 1024 / 1024
    print(f"打包完成: {zip_path}")
    print(f"文件数: {len(files)}  大小: {size_mb:.2f} MB")
    print("排除项: .env / *.db / 真实条令原文 / node_modules / .venv / 缓存 / 截图 / 走查报告")


if __name__ == "__main__":
    main()

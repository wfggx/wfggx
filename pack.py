"""客户交付打包脚本（M37 上线版）。

生成 dist-package/条令知识工程平台-<版本>-<日期>.zip：
- 包含：后端源码、迁移、真实知识图谱快照、前端构建产物与源码、Docker/本地一键启动脚本、部署手册
- 排除：.env 密钥、*.db 数据库、真实条令原文、node_modules、.venv、缓存、截图、走查报告
- 客户拿到 zip 后可直接执行 start-local.sh / start-local.bat 单端口启动，
  或按《部署手册.md》执行 deploy.sh / deploy.bat 用 Docker 一键部署（空库自动导入真实快照）
用法：python pack.py
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import zipfile  # 引入 zipfile：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parent  # 定义模块级常量 ROOT，约束处理边界
OUT_DIR = ROOT / "dist-package"  # 定义模块级常量 OUT_DIR，约束处理边界
VERSION = "v1.0.0-M43"  # 定义模块级常量 VERSION，约束处理边界
STAMP = datetime.now(timezone.utc).strftime("%Y%m%d")  # 定义模块级常量 STAMP，约束处理边界

# 顶部包含的文件
INCLUDE_FILES = [
    "Dockerfile", "docker-compose.yml", ".env.docker.example",  # 容器部署配置与模板
    "requirements.txt", "README.md", "部署手册.md", "启动说明.md",  # 依赖清单与交付文档
    "deploy.sh", "deploy.bat", "start-local.sh", "start-local.bat",  # 一键部署与本地启动脚本
    "pack.py", ".gitignore",  # 打包工具与忽略规则
]
# 整目录包含（相对 ROOT）；frontend/dist 为随包前端构建产物，支持无 Docker 单端口启动
INCLUDE_DIRS = ["backend", "frontend", "frontend/dist", "deploy", "scripts", "docs/openapi.yaml"]
# backend/data 下仅放行脱敏后的真实快照与基础字典，排除数据库、上传件与条令原文
DATA_ALLOW = {
    "kg_seed.json",  # 真实知识图谱快照（脱敏，不含条令全文与密钥）
    "dodaf_views_seed.json",  # 52 视图标准配置
    "foundation_relations_37.json",  # DM2 L0 12 组 / R01~R37 关系契约
    "ontology_layer_definitions.json",  # 本体层级定义
    "standard_terminology.json",  # 标准术语集主数据
    "term_seed.json",  # 术语种子
    "zh_label_overrides.json",  # 中文译名确定性字典
    "open_glossary_zh.json",  # M43：开源军语权威英→中译名词典
}
# 二次过滤：这些片段出现在路径中即排除
EXCLUDE_PARTS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",  # 版本与依赖缓存
    "build", ".e2e-shots", "walkthrough", ".env", "data_sources", "_walk_tmp",  # 临时与走查产物
    "dist-package", "uploads", "backups",  # 已有交付包与运行时上传/备份目录
}
EXCLUDE_SUFFIX = (".pyc", ".pyo", ".db", ".db-wal", ".db-shm", ".sqlite", ".log", ".tsbuildinfo")  # 排除二进制与日志
EXCLUDE_NAMES = {".env", ".env.local", ".env.production"}  # 排除真实环境配置


def excluded(rel: Path) -> bool:  # 调用 excluded：执行对应业务步骤
    """按交付安全口径判定单个相对路径是否应排除。"""
    parts = set(rel.parts)  # 调用 set：设定字段值
    if parts & EXCLUDE_PARTS:  # 条件判定：命中任一排除目录片段
        return True  # 返回当前计算或渲染结果
    # 仅对 backend/data 做白名单放行，其余数据目录文件一律排除
    if len(rel.parts) >= 3 and rel.parts[0] == "backend" and rel.parts[1] == "data":  # 命中后端数据目录
        if rel.name not in DATA_ALLOW:  # 不在白名单内
            return True  # 返回当前计算或渲染结果
        return False  # 返回当前计算或渲染结果
    # 前端走查脚本不是产品运行所需，不进交付包；根 scripts/（导入工具）保留
    if rel.parts[:2] == ("frontend", "scripts"):  # 命中前端走查脚本目录
        return True  # 返回当前计算或渲染结果
    if rel.name in EXCLUDE_NAMES:  # 条件判定：名称，命中后进入对应处理分支
        return True  # 返回当前计算或渲染结果
    # 任何 .env* 环境配置都不进交付包，唯一例外是模板文件
    if rel.name.startswith(".env") and not rel.name.endswith(".example"):  # 命中非模板环境文件
        return True  # 返回当前计算或渲染结果
    if rel.name.endswith(EXCLUDE_SUFFIX):  # 条件判定：名称，命中后进入对应处理分支
        return True  # 返回当前计算或渲染结果
    # 真实条令原文与一次性导入结果
    if any(s in rel.name for s in ("ADRP_", "ATP_", "真实条令", "_result.json")):  # 命中原文特征
        return True  # 返回当前计算或渲染结果
    return False  # 返回当前计算或渲染结果


def collect() -> list[Path]:  # 调用 collect：执行对应业务步骤
    """收集所有需要写入交付包的绝对路径文件。"""
    files: list[Path] = []  # 接口入参 files，由调用方按契约传入
    for f in INCLUDE_FILES:  # 遍历处理：顶层文件
        p = ROOT / f  # 设定 p：保存当前步骤处理结果
        if p.is_file() and not excluded(p.relative_to(ROOT)):  # 条件判定：文件存在且未被排除
            files.append(p)  # 调用 append：追加条目到集合
    for d in INCLUDE_DIRS:  # 遍历处理：目录与单文件路径
        p = ROOT / d  # 设定 p：保存当前步骤处理结果
        if p.is_file():  # 条件判定：单文件
            files.append(p)  # 调用 append：追加条目到集合
        elif p.is_dir():  # 条件判定：目录
            for f in p.rglob("*"):  # 遍历处理：递归子项
                if f.is_file() and not excluded(f.relative_to(ROOT)):  # 条件判定：文件且未被排除
                    files.append(f)  # 调用 append：追加条目到集合
    return sorted(set(files))  # 调用 set：设定字段值


def main():  # 调用 main：执行对应业务步骤
    """生成 zip 交付包并输出打包摘要。"""
    OUT_DIR.mkdir(exist_ok=True)  # 调用 mkdir：确保目标目录存在
    zip_name = f"条令知识工程平台-{VERSION}-{STAMP}.zip"  # 设定 zip_name：保存当前步骤处理结果
    zip_path = OUT_DIR / zip_name  # 设定 zip_path：保存当前步骤处理结果
    files = collect()  # 调用 collect：执行对应业务步骤
    base = f"条令知识工程平台-{VERSION}"  # 设定 base：保存当前步骤处理结果
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:  # 上下文管理：自动获取并释放资源
        for f in files:  # 遍历处理：写入每个文件
            z.write(f, arcname=f"{base}/{f.relative_to(ROOT).as_posix()}")  # 调用 as_posix：执行对应业务步骤
    size_mb = zip_path.stat().st_size / 1024 / 1024  # 调用 stat：执行对应业务步骤
    print(f"打包完成: {zip_path}")  # 按业务契约完成当前步骤处理
    print(f"文件数: {len(files)}  大小: {size_mb:.2f} MB")  # 调用 len：获取集合长度
    print("包含: 真实知识图谱快照 kg_seed.json / 随包前端构建产物 frontend/dist")  # 输出关键交付内容
    print("排除项: .env / *.db / 真实条令原文 / node_modules / .venv / 缓存 / 截图 / 走查报告")  # 按业务契约完成当前步骤处理


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

"""数据库迁移执行器（Phase 2：可回滚迁移的版本化脚本）。

- 按文件名顺序执行 db/migrations/*.sql，记录 schema_migrations 版本。
- 迁移在事务内执行，失败整体回滚。
- 幂等：已应用的版本跳过。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.engine import Engine  # 引入 sqlalchemy.engine：提供本模块所需的基础能力

from app.core.logging import get_logger  # 引入 app.core.logging：提供本模块所需的基础能力

logger = get_logger(__name__) # 初始化模块日志器，用于运行留痕与故障追踪
# backend/app/db/migrate.py -> backend/db/migrations（与部署脚本、文档同目录）
_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"


def _strip_inline_comment(line: str) -> str:  # 剥离 SQL 行尾注释
    """忽略字符串字面量内的双连字符，只切除真正的 -- 行尾注释。"""
    quote: str | None = None  # 当前字符串定界符
    i = 0  # 扫描下标
    while i < len(line) - 1:  # 逐字符扫描至倒数第二位
        ch = line[i]  # 当前字符
        if quote:  # 位于字符串字面量内部
            if ch == quote:  # 遇到配对引号
                quote = None  # 结束字符串
            i += 1  # 前进
            continue  # 跳过字符串内容
        if ch in ("'", '"'):  # 开启字符串字面量
            quote = ch  # 记录定界符
            i += 1  # 前进
            continue  # 跳过引号本身
        if ch == "-" and line[i + 1] == "-":  # SQL 行注释起点
            return line[:i].rstrip()  # 返回注释前的可执行片段
        i += 1  # 前进
    return line  # 无行尾注释时原样返回


def _split_statements(sql: str) -> list[str]: # 调用 _split_statements：执行对应业务步骤
    """按分号拆分语句，忽略整行与行尾注释；SQLite 触发器体含分号，使用行尾分号智能切分。"""
    # 先剥离行尾注释，保证以分号结尾的 DDL 仍能被按行尾分号正确切分
    lines = []
    for raw in sql.splitlines():  # 遍历处理：line in sql.splitlines():，逐项执行下方逻辑
        line = _strip_inline_comment(raw)  # 去掉行尾 -- 注释（保留字符串内的 --）
        stripped = line.strip() # 调用 strip：执行对应业务步骤
        if stripped.startswith("--"):  # 条件判定：stripped.startswith("--"):，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        lines.append(line) # 调用 append：追加条目到集合
    cleaned = "\n".join(lines) # 调用 join：执行对应业务步骤
    # 触发器 BEGIN...END; 需整体保留：用状态机
    statements: list[str] = []
    buf: list[str] = [] # 接口入参 buf，由调用方按契约传入
    in_trigger = False # 设定 in_trigger：保存当前步骤处理结果
    for line in cleaned.splitlines():  # 遍历处理：line in cleaned.splitlines():，逐项执行下方逻辑
        buf.append(line) # 调用 append：追加条目到集合
        upper = line.upper() # 调用 upper：执行对应业务步骤
        if re.search(r"\bCREATE\s+TRIGGER\b", upper):  # 条件判定：re.search(r"\bCREATE\s+TRIGGER\b", upper):，命中后进入对应处理分支
            in_trigger = True # 设定 in_trigger：保存当前步骤处理结果
        if in_trigger and re.search(r"\bEND\s*;", upper):  # 条件判定：in_trigger and re.search(r"\bEND\s*;", upper)，命中后进入对应处理分支
            in_trigger = False # 设定 in_trigger：保存当前步骤处理结果
        if not in_trigger and line.rstrip().endswith(";"):  # 条件判定：not in_trigger and line.rstrip().endswith(";"，命中后进入对应处理分支
            stmt = "\n".join(buf).strip() # 调用 strip：执行对应业务步骤
            if stmt:  # 条件判定：stmt:，命中后进入对应处理分支
                statements.append(stmt) # 调用 append：追加条目到集合
            buf = [] # 设定 buf：保存当前步骤处理结果
    tail = "\n".join(buf).strip() # 调用 strip：执行对应业务步骤
    if tail:  # 条件判定：tail:，命中后进入对应处理分支
        statements.append(tail) # 调用 append：追加条目到集合
    return statements # 返回当前计算或渲染结果


def applied_versions(engine: Engine) -> set[str]: # 调用 applied_versions：执行对应业务步骤
    with engine.connect() as conn:  # 上下文管理：自动获取并释放资源
        conn.execute(text( # 调用 text：执行对应业务步骤
            "CREATE TABLE IF NOT EXISTS schema_migrations (" # 调用 schema_migrations：执行对应业务步骤
            "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"  # 处理版本
        ))
        conn.commit() # 调用 commit：提交事务落库
        rows = conn.execute(text("SELECT version FROM schema_migrations")).scalars().all()  # 设定 rows：版本
    return set(rows) # 调用 set：设定字段值


_ADD_COLUMN = re.compile(r"ALTER\s+TABLE\s+[\"`\[]?(\w+)[\"`\]]?\s+ADD\s+COLUMN\s+[\"`\[]?(\w+)", re.I)  # 识别幂等加列语句


def _skip_existing_column(conn, stmt: str) -> bool:  # 已存在列跳过重复加列
    """SQLite 无 ADD COLUMN IF NOT EXISTS；已存在同名列时跳过，保证迁移部分失败后可安全重跑。"""
    m = _ADD_COLUMN.search(stmt)  # 解析表名与列名
    if not m:  # 非加列语句
        return False  # 不跳过
    table, column = m.group(1), m.group(2)  # 表名与列名
    rows = conn.execute(text(f"PRAGMA table_info({table})")).mappings().all()  # 读取现有列
    return column.lower() in {str(r["name"]).lower() for r in rows}  # 已存在则跳过


def migrate(engine: Engine) -> list[str]: # 调用 migrate：执行对应业务步骤
    """执行所有未应用的迁移，返回本次应用的版本列表。"""
    from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

    applied = applied_versions(engine) # 调用 applied_versions：执行对应业务步骤
    pending = sorted( # 调用 sorted：执行对应业务步骤
        p for p in _MIGRATIONS_DIR.glob("*.sql") if p.stem not in applied # 调用 glob：执行对应业务步骤
    )
    just_applied: list[str] = [] # 接口入参 just_applied，由调用方按契约传入
    for path in pending:  # 遍历处理：path in pending:，逐项执行下方逻辑
        version = path.stem  # 设定 版本：版本
        sql = path.read_text(encoding="utf-8") # 调用 read_text：读取文件内容
        statements = _split_statements(sql) # 调用 _split_statements：执行对应业务步骤
        logger.info("执行迁移 %s（%d 条语句）", version, len(statements))  # 执行调用：版本
        with engine.begin() as conn:  # 上下文管理：自动获取并释放资源
            for stmt in statements:  # 遍历处理：stmt in statements:，逐项执行下方逻辑
                if _skip_existing_column(conn, stmt):  # 已存在列安全跳过，保证迁移可重跑
                    continue  # 下一条语句
                conn.execute(text(stmt)) # 调用 text：执行对应业务步骤
            conn.execute( # 调用 execute：执行数据库语句
                text("INSERT INTO schema_migrations(version, applied_at) VALUES (:v, :t)"),  # 处理版本
                {"v": version, "t": datetime.now(timezone.utc).isoformat()},  # 处理版本
            )
        just_applied.append(version)  # 执行调用：版本
        logger.info("迁移 %s 完成", version)  # 执行调用：版本
    return just_applied # 返回当前计算或渲染结果

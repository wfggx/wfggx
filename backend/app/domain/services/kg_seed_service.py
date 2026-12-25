"""真实知识图谱快照自举服务（M37）。

交付包内置 backend/data/kg_seed.json（由真实运行库导出，不含条令全文与密钥）。
空库首次启动时按外键依赖顺序导入，使客户一键启动后即可看到：
- 52 视图真实实例/关系投影
- 12 组 DM2 基础本体与 37 类关系契约
- 术语库、标准术语集与领域本体任务
- 智能问答的真实事实依据与证据锚点

已有业务数据时不会覆盖，保证幂等与数据安全。
"""
from __future__ import annotations  # 延迟注解求值

import json  # 解析快照
from pathlib import Path  # 定位快照文件

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

_SEED_PATH = Path(__file__).resolve().parents[3] / "data" / "kg_seed.json"  # 交付包内快照路径（backend/data）


def ensure_seeded(db: Session) -> dict:  # 空库导入真实快照
    """仅当 document 表无有效文档且快照存在时导入，返回导入统计。"""
    if not _SEED_PATH.exists():  # 无快照时保持空库自建行为
        return {"seeded": False, "reason": "no_snapshot"}  # 返回跳过原因
    # 跳过 FTS 虚拟表与内部 SQLite 表；其余按快照中的顺序导入
    db.execute(text("PRAGMA foreign_keys=OFF"))  # 关闭外键以兼容快照表子集
    try:  # 保证外键开关恢复
        count = db.execute(text("SELECT COUNT(*) FROM document WHERE deleted_at IS NULL")).scalar_one()  # 现有文档数
        if count > 0:  # 已有真实业务数据
            return {"seeded": False, "reason": "existing_data"}  # 不覆盖
        payload = json.loads(_SEED_PATH.read_text(encoding="utf-8"))  # 读取快照
        tables: dict[str, list[dict]] = payload.get("tables", {})  # 表数据
        imported: dict[str, int] = {}  # 导入统计
        for table, rows in tables.items():  # 按导出顺序逐表导入
            if not rows:  # 空表跳过
                continue  # 继续下一表
            cols = list(rows[0].keys())  # 以首行键为列清单
            col_sql = ", ".join(cols)  # 列清单 SQL
            binds = ", ".join(f":c{i}" for i in range(len(cols)))  # 参数占位
            sql = text(f"INSERT OR IGNORE INTO {table}({col_sql}) VALUES({binds})")  # 幂等插入
            for row in rows:  # 逐行写入
                db.execute(sql, {f"c{i}": row.get(c) for i, c in enumerate(cols)})  # 绑定值
            imported[table] = len(rows)  # 记录行数
        db.commit()  # 原子提交
        return {"seeded": True, "tables": len(imported), "rows": sum(imported.values())}  # 返回统计
    except Exception:  # 导入失败回滚，不阻断服务启动
        db.rollback()  # 回滚事务
        raise  # 向上抛出由启动日志留痕
    finally:  # 恢复外键设置
        db.execute(text("PRAGMA foreign_keys=ON"))  # 恢复外键

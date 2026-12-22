"""把中文译名字典回填到运行库：任务、术语、本体节点、实例主名称统一中文。

运行（先执行迁移 007，再执行本脚本）：
    ../.venv/Scripts/python.exe scripts/backfill_zh_labels.py
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤
from app.core.config import settings  # 引入 app.core.config：提供本模块所需的基础能力

BASE = Path(__file__).resolve().parents[1] # 定义模块级常量 BASE，约束处理边界
OVERRIDES = BASE / "data" / "zh_label_overrides.json" # 定义模块级常量 OVERRIDES，约束处理边界


def has_zh(s: str) -> bool: # 调用 has_zh：执行对应业务步骤
    return any("\u4e00" <= ch <= "\u9fff" for ch in (s or "")) # 调用 in：执行对应业务步骤


def main() -> None: # 调用 main：执行对应业务步骤
    mapping = json.loads(OVERRIDES.read_text(encoding="utf-8")) if OVERRIDES.exists() else {} # 调用 exists：执行对应业务步骤
    engine = create_engine(f"sqlite:///{(BASE / 'data' / 'kg_real.db')}") # 调用 create_engine：执行对应业务步骤
    with engine.begin() as c:  # 上下文管理：自动获取并释放资源
        tasks = 0 # 设定 tasks：保存当前步骤处理结果
        for code, title_en, title_zh in c.execute(text(  # 遍历处理：编码，逐项执行下方逻辑
            "SELECT task_code,title_en,title_zh FROM domain_ontology_task"  # 处理ART 任务码
        )).all(): # 调用 all：执行对应业务步骤
            zh = mapping.get((title_en or "").strip()) # 调用 strip：执行对应业务步骤
            if zh and not has_zh(title_zh or ""):  # 条件判定：zh and not has_zh(title_zh or ""):，命中后进入对应处理分支
                c.execute(text("UPDATE domain_ontology_task SET title_zh=:z WHERE task_code=:c"), # 传入或设定 对应字段：ART 任务码
                          {"z": zh, "c": code})  # 处理编码
                c.execute(text( # 调用 text：执行对应业务步骤
                    "UPDATE ontology_node SET label_zh=:z,label_en=:e,frozen=1 "  # 设定 本体节点表、中文标签：英文标签、冻结不可编辑
                    "WHERE code=:c"), {"z": zh, "e": title_en, "c": f"ART-{code}"})  # 接收编码入参，供本步骤按该维度处理
                tasks += 1 # 传入 tasks + 参数

        terms = 0 # 设定 terms：保存当前步骤处理结果
        for tid, canonical, label_en in c.execute(text(  # 遍历处理：英文标签，逐项执行下方逻辑
            "SELECT id,canonical,label_en FROM term WHERE deleted_at IS NULL"  # 处理软删除时间、英文标签、运行术语库
        )).all(): # 调用 all：执行对应业务步骤
            if has_zh(canonical or ""):  # 条件判定：has_zh(canonical or ""):，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            zh = mapping.get((canonical or "").strip()) # 调用 strip：执行对应业务步骤
            alt = c.execute(text( # 调用 text：执行对应业务步骤
                "SELECT label FROM term_alt_label WHERE term_id=:t AND label GLOB '*[一-龥]*' "  # 设定 术语别称表、中文字段标签映射：中文字段标签映射
                "ORDER BY id LIMIT 1"), {"t": tid}).first() # 调用 first：执行对应业务步骤
            if alt:  # 条件判定：alt:，命中后进入对应处理分支
                zh = alt[0] # 设定 zh：保存当前步骤处理结果
            if not zh or not has_zh(zh):  # 条件判定：not zh or not has_zh(zh):，命中后进入对应处理分支
                zh = (label_en or "").strip()  # 设定 zh：英文标签
            if not zh or not has_zh(zh):  # 条件判定：not zh or not has_zh(zh):，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            c.execute(text( # 调用 text：执行对应业务步骤
                "UPDATE term SET canonical=:z,label_en=:e,language='zh',updated_at=CURRENT_TIMESTAMP "  # 设定 运行术语库：更新时间、英文标签
                "WHERE id=:t"), {"z": zh, "e": canonical, "t": tid}) # 传入 "WHERE id 参数
            c.execute(text( # 调用 text：执行对应业务步骤
                "UPDATE ontology_node SET label_zh=:z,label_en=:e,frozen=1 "  # 设定 本体节点表、中文标签：英文标签、冻结不可编辑
                "WHERE id IN (SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t)"),  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
                {"z": zh, "e": canonical, "t": tid}) # 按业务契约完成当前步骤处理
            terms += 1 # 传入 terms + 参数

        instances = 0 # 设定 instances：保存当前步骤处理结果
        for iid, label in c.execute(text(  # 遍历处理：中文字段标签映射，逐项执行下方逻辑
            "SELECT id,label FROM instance WHERE label NOT GLOB '*[一-龥]*' AND deleted_at IS NULL"  # 处理软删除时间、知识实例、中文字段标签映射
        )).all(): # 调用 all：执行对应业务步骤
            zh = mapping.get((label or "").strip())  # 设定 zh：中文字段标签映射
            if not zh or not has_zh(zh):  # 条件判定：not zh or not has_zh(zh):，命中后进入对应处理分支
                term_hit = c.execute(text( # 调用 text：执行对应业务步骤
                    "SELECT canonical FROM term WHERE label_en=:e AND canonical GLOB '*[一-龥]*' "  # 设定 英文标签、运行术语库：英文标签、运行术语库
                    "LIMIT 1"), {"e": label}).first()  # 执行调用：中文字段标签映射
                zh = term_hit[0] if term_hit else None # 设定 zh：保存当前步骤处理结果
            if not zh or not has_zh(zh):  # 条件判定：not zh or not has_zh(zh):，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            c.execute(text( # 调用 text：执行对应业务步骤
                "UPDATE instance SET label=:z,label_en=:e,updated_at=CURRENT_TIMESTAMP WHERE id=:i"),  # 设定 知识实例、中文字段标签映射：更新时间、英文标签
                {"z": zh, "e": label, "i": iid})  # 处理中文字段标签映射
            instances += 1 # 传入 instances + 参数

        c.execute(text("UPDATE ontology_node SET frozen=1 WHERE layer='L1'"))  # 设定 本体节点表、冻结不可编辑：本体层级
    print(f"backfilled tasks={tasks} terms={terms} instances={instances}; " # 传入或设定 对应字段：按业务契约赋值
          f"dictionary={len(mapping)}; db={settings.db_path}") # 调用 len：获取集合长度


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

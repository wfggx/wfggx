"""把中文译名字典回填到运行库：任务、术语、本体节点、实例主名称统一中文。

运行（先执行迁移 007，再执行本脚本）：
    ../.venv/Scripts/python.exe scripts/backfill_zh_labels.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings

BASE = Path(__file__).resolve().parents[1]
OVERRIDES = BASE / "data" / "zh_label_overrides.json"


def has_zh(s: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in (s or ""))


def main() -> None:
    mapping = json.loads(OVERRIDES.read_text(encoding="utf-8")) if OVERRIDES.exists() else {}
    engine = create_engine(f"sqlite:///{(BASE / 'data' / 'kg_real.db')}")
    with engine.begin() as c:
        tasks = 0
        for code, title_en, title_zh in c.execute(text(
            "SELECT task_code,title_en,title_zh FROM domain_ontology_task"
        )).all():
            zh = mapping.get((title_en or "").strip())
            if zh and not has_zh(title_zh or ""):
                c.execute(text("UPDATE domain_ontology_task SET title_zh=:z WHERE task_code=:c"),
                          {"z": zh, "c": code})
                c.execute(text(
                    "UPDATE ontology_node SET label_zh=:z,label_en=:e,frozen=1 "
                    "WHERE code=:c"), {"z": zh, "e": title_en, "c": f"ART-{code}"})
                tasks += 1

        terms = 0
        for tid, canonical, label_en in c.execute(text(
            "SELECT id,canonical,label_en FROM term WHERE deleted_at IS NULL"
        )).all():
            if has_zh(canonical or ""):
                continue
            zh = mapping.get((canonical or "").strip())
            alt = c.execute(text(
                "SELECT label FROM term_alt_label WHERE term_id=:t AND label GLOB '*[一-龥]*' "
                "ORDER BY id LIMIT 1"), {"t": tid}).first()
            if alt:
                zh = alt[0]
            if not zh or not has_zh(zh):
                zh = (label_en or "").strip()
            if not zh or not has_zh(zh):
                continue
            c.execute(text(
                "UPDATE term SET canonical=:z,label_en=:e,language='zh',updated_at=CURRENT_TIMESTAMP "
                "WHERE id=:t"), {"z": zh, "e": canonical, "t": tid})
            c.execute(text(
                "UPDATE ontology_node SET label_zh=:z,label_en=:e,frozen=1 "
                "WHERE id IN (SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t)"),
                {"z": zh, "e": canonical, "t": tid})
            terms += 1

        instances = 0
        for iid, label in c.execute(text(
            "SELECT id,label FROM instance WHERE label NOT GLOB '*[一-龥]*' AND deleted_at IS NULL"
        )).all():
            zh = mapping.get((label or "").strip())
            if not zh or not has_zh(zh):
                term_hit = c.execute(text(
                    "SELECT canonical FROM term WHERE label_en=:e AND canonical GLOB '*[一-龥]*' "
                    "LIMIT 1"), {"e": label}).first()
                zh = term_hit[0] if term_hit else None
            if not zh or not has_zh(zh):
                continue
            c.execute(text(
                "UPDATE instance SET label=:z,label_en=:e,updated_at=CURRENT_TIMESTAMP WHERE id=:i"),
                {"z": zh, "e": label, "i": iid})
            instances += 1

        c.execute(text("UPDATE ontology_node SET frozen=1 WHERE layer='L1'"))
    print(f"backfilled tasks={tasks} terms={terms} instances={instances}; "
          f"dictionary={len(mapping)}; db={settings.db_path}")


if __name__ == "__main__":
    main()

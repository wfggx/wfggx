"""从真实运行库导出可交付的知识图谱快照（不含条令全文与密钥）。

导出范围：
- 52 视图定义、展示配置、DM2 关系契约
- 文档画像与版本元数据（source_path 置空，不携带条令原文文件）
- 段落元数据（text 置空）、证据短句（用于真实问答与来源追溯）
- 本体节点/边、领域本体任务、标准术语集、运行术语库及别名关系
- 知识实例、四维归属、真实实例关系、抽取任务/结果、复核记录

用法：backend 目录下 ../.venv/Scripts/python.exe ../scripts/export_kg_seed.py
输出：backend/data/kg_seed.json
"""
from __future__ import annotations  # 延迟注解求值

import json  # 序列化快照
import sqlite3  # 读取真实库
from pathlib import Path  # 定位路径

ROOT = Path(__file__).resolve().parent.parent  # 项目根目录
SRC_DB = ROOT / "backend" / "data" / "kg_real.db"  # 真实运行库
OUT_JSON = ROOT / "backend" / "data" / "kg_seed.json"  # 交付快照

# 按外键依赖顺序导出；text/source_path 等原文列在 REDACT 中清空
TABLES = [
    "dodaf_viewpoint", "dodaf_view", "view_display_config", "view_blueprint",  # 视图定义
    "relation_contract", "ontology_closure", "dm2_foundation_audit",  # DM2 契约
    "document", "document_version", "doctrine_profile", "document_relation",  # 文档与画像
    "paragraph", "evidence",  # 段落与证据（仅保留被证据引用的段落定位）
    "ontology_node", "ontology_edge",  # 本体
    "domain_ontology_task", "domain_task_element",  # 领域本体任务
    "standard_term", "standard_term_alias", "term_translation_candidate",  # 标准术语集与译名候选
    "term", "term_alt_label", "term_see_also", "term_ontology_link", "term_alignment_candidate",  # 运行术语库
    "extraction_job", "review_decision",  # 抽取任务与复核结论
    "instance", "instance_evidence", "instance_node_link", "instance_view",  # 实例与归属
    "instance_domain", "instance_task", "instance_relation", "instance_relation_edit",  # 关系与归属
    "knowledge_lifecycle", "view_node_binding", "view_node_edit", "view_edge_edit",  # 生命周期与修订
    "knowledge_subset",  # 知识子集
    "doctrine_statement",  # M41：规定级条令知识条目（五槽 + 原文证据 + 实例挂接）
    "statement_relation",  # M42：规定级语义关系（证据门控，支持规定级语义网）
]

# 原文脱敏规则：表 → 需要置空的列（保留结构用于演示，不携带条令全文与本地路径）
REDACT = {
    "document": ["source_path"],  # 不指向本机条令文件
    "paragraph": ["text"],  # 不携带条令正文，仅保留页码/定位元数据
    "document_structure_node": ["title", "text"],  # 结构节点标题与正文清空
    "translation": ["text_zh", "text_en"],  # 译文正文清空
}


def export() -> dict:  # 导出真实快照
    if not SRC_DB.exists():  # 无真实库则报错，避免导出空快照
        raise FileNotFoundError(f"未找到真实运行库：{SRC_DB}")  # 明确失败
    conn = sqlite3.connect(str(SRC_DB))  # 只读连接
    conn.row_factory = sqlite3.Row  # 字典行
    data: dict[str, list[dict]] = {}  # 快照主体
    for table in TABLES:  # 逐表导出
        try:  # 兼容不同迁移版本缺失的表
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]  # 列名
        except sqlite3.Error:  # 表不存在
            continue  # 跳过
        if not cols:  # 空表定义
            continue  # 跳过
        blank = [c for c in REDACT.get(table, []) if c in cols]  # 需脱敏的列
        if table == "paragraph":  # 仅保留证据引用的段落定位，不携带 5 万段正文
            keep_cols = [c for c in ("id", "version_id", "page_no", "paragraph_no") if c in cols]  # 定位列
            col_sql = ", ".join(keep_cols)  # 列清单
            rows = [dict(r) for r in conn.execute(  # 按证据段落集合过滤
                f"SELECT {col_sql} FROM paragraph WHERE id IN (SELECT DISTINCT paragraph_id FROM evidence WHERE paragraph_id IS NOT NULL)"  # 仅证据段落
            ).fetchall()]  # 取得行
        else:  # 其余表全量导出
            rows = []  # 行集合
            for r in conn.execute(f"SELECT * FROM {table}").fetchall():  # 逐行读取
                d = dict(r)  # 字典化
                for c in blank:  # 清空原文列
                    d[c] = ""  # 置空
                rows.append(d)  # 追加
        data[table] = rows  # 写入快照
    conn.close()  # 关闭连接
    payload = {"version": "M42-real-snapshot", "tables": data}  # 封装版本信息
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)  # 确保目录存在
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")  # 落盘
    return {k: len(v) for k, v in data.items()}  # 返回表行数统计


if __name__ == "__main__":  # 脚本入口
    counts = export()  # 执行导出
    size_mb = OUT_JSON.stat().st_size / 1024 / 1024  # 文件大小
    print(f"快照导出完成：{OUT_JSON}（{size_mb:.2f} MB，{sum(counts.values())} 行）")  # 摘要
    for k, v in counts.items():  # 逐表打印
        if v:  # 仅打印非空表
            print(f"  {k}: {v}")  # 表名与行数

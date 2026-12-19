"""精准度基线测量（只读）。

测量四个环节的当前状态，输出 JSON。改动前后各跑一次，用同一把尺子对比：
  ① 抽取漏项率：字面匹配 vs 词形归一匹配的命中差
  ② 对齐错配率：new 占比、停用词误报率、英文别名入典率
  ③ 本体不统一度：重复主名组数、术语→本体覆盖率、基础语义边数
  ④ 图谱稀疏度：实例数、横向关系数、平均度、孤立节点率

用法：
  .venv/Scripts/python.exe backend/scripts/precision_baseline.py \
      --db backend/data/kg_real.db --out backend/data/precision_baseline.json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

# 让 app.domain.services.term_match 可导入
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.domain.services.term_match import (  # noqa: E402
    build_pattern, is_stopword_surface, normalize_key,
)


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def measure_extraction(c: sqlite3.Connection) -> dict:
    """① 抽取漏项：对真实段落，比较字面匹配与词形归一匹配的命中数。"""
    terms = c.execute(
        "SELECT canonical, label_en FROM term WHERE deleted_at IS NULL"
    ).fetchall()
    # 只取英文 surface（词形变化只发生在英文）
    surfaces = set()
    for t in terms:
        for col in (t["canonical"], t["label_en"]):
            if col and not re.search(r"[\u4e00-\u9fff]", col) and len(col) >= 3:
                surfaces.add(col.strip())
    # 抽样段落（覆盖多文档）：英文为主
    paras = c.execute(
        "SELECT text FROM paragraph WHERE text GLOB '*[A-Za-z]*' ORDER BY id LIMIT 3000"
    ).fetchall()
    texts = [p["text"] or "" for p in paras]

    literal_total = 0
    norm_total = 0
    true_miss = 0            # 归一命中但字面未命中（修复前算法会漏掉）
    substring_fp = 0         # 字面命中但归一未命中（修复前算法的子串误报）
    improved_terms: Counter[str] = Counter()
    for s in surfaces:
        lit_pat = re.compile(re.escape(s), re.IGNORECASE)
        norm_pat = build_pattern(s)
        if not norm_pat:
            continue
        for t in texts:
            lit_spans = {(m.start(), m.end()) for m in lit_pat.finditer(t)}
            norm_spans = {(m.start(), m.end()) for m in norm_pat.finditer(t)}
            literal_total += len(lit_spans)
            norm_total += len(norm_spans)
            true_miss += len(norm_spans - lit_spans)
            substring_fp += len(lit_spans - norm_spans)
            if norm_spans - lit_spans:
                improved_terms[s] += len(norm_spans - lit_spans)

    # 金标准 = 归一匹配命中的精确区间（修复后系统算法）；
    # 修复前系统用字面匹配：覆盖率 = 两者交集 / 金标准，漏项 = 金标准 - 交集
    gold = norm_total
    old_hits = literal_total - substring_fp  # 字面命中中真正属于金标准的
    return {
        "english_surfaces": len(surfaces),
        "sampled_paragraphs": len(texts),
        "gold_hits": gold,
        "old_algorithm_hits": old_hits,
        "old_algorithm_recall": round(old_hits / max(gold, 1), 4),
        "new_algorithm_recall": 1.0,
        "old_algorithm_missed": true_miss,
        "old_miss_rate": round(true_miss / max(gold, 1), 4),
        "old_algorithm_substring_fp": substring_fp,
        "top_improved": [
            {"surface": s, "extra": n} for s, n in improved_terms.most_common(12)
        ],
    }


def measure_alignment(c: sqlite3.Connection) -> dict:
    """② 对齐错配：存量分布 + 用当前算法在真实段落重算的分布。

    重算复现 load_term_dict（canonical + label_en + alt）+ _extract_surfaces
    + _classify_surface 的核心逻辑，反映修复后系统的真实对齐能力，
    而非读取历史遗留的存量候选。
    """
    dist = dict(c.execute(
        "SELECT match_type, count(*) FROM term_alignment_candidate GROUP BY match_type"
    ).fetchall())
    total = sum(dist.values()) or 1

    # 当前词典：canonical 中文主名 + label_en 英文别名 + alt_label
    canonical_map: dict[str, int] = {}
    alias_map: dict[str, list[dict]] = {}
    for r in c.execute("SELECT id, canonical, label_en FROM term WHERE deleted_at IS NULL"):
        for col in (r["canonical"], r["label_en"]):
            if col:
                canonical_map.setdefault(normalize_key(col), r["id"])
    for r in c.execute("SELECT a.term_id, a.label, a.label_type FROM term_alt_label a"):
        alias_map.setdefault(normalize_key(r["label"]), []).append(dict(r))

    # 真实段落重算（抽样 2000 段）
    paras = c.execute(
        "SELECT text FROM paragraph WHERE text GLOB '*[A-Za-z]*' ORDER BY id LIMIT 2000"
    ).fetchall()
    keys = set(canonical_map) | set(alias_map)
    patterns = {k: build_pattern(k) for k in keys if k and len(k) >= 2}
    recomputed: Counter[str] = Counter()
    for p in paras:
        text = p["text"] or ""
        found: dict[str, str] = {}
        for k, pat in patterns.items():
            if pat:
                for m in pat.finditer(text):
                    found[text[m.start():m.end()]] = k
        for rx in (re.compile(r"[\u4e00-\u9fff]{2,8}(?:作战|火力|指挥|控制|规则|目标|部队|职能|行动|力量|区域|效果)"),
                   re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b")):
            for m in rx.finditer(text):
                s = m.group(0).strip()
                if len(s) >= 2 and not is_stopword_surface(s):
                    found.setdefault(s, normalize_key(s))
        for surface, key in found.items():
            if key in canonical_map:
                recomputed["existing"] += 1
            elif key in alias_map:
                recomputed["synonym_acronym"] += 1
            else:
                recomputed["new"] += 1

    recomputed_total = sum(recomputed.values()) or 1
    en_terms = c.execute(
        "SELECT count(*) n FROM term WHERE deleted_at IS NULL AND label_en IS NOT NULL AND label_en!=''"
    ).fetchone()["n"]
    en_in_dict = sum(1 for r in c.execute(
        "SELECT label_en FROM term WHERE deleted_at IS NULL AND label_en IS NOT NULL AND label_en!=''"
    ) if normalize_key(r["label_en"]) in canonical_map)
    return {
        "stored_total": total,
        "stored_distribution": dist,
        "stored_new_ratio": round(dist.get("new", 0) / total, 4),
        "recomputed_total": recomputed_total,
        "recomputed_distribution": dict(recomputed),
        "recomputed_new_ratio": round(recomputed.get("new", 0) / recomputed_total, 4),
        "terms_with_en_label": en_terms,
        "en_labels_in_dict": en_in_dict,
        "en_label_dict_coverage": round(en_in_dict / max(en_terms, 1), 4),
    }


def measure_ontology(c: sqlite3.Connection) -> dict:
    """③ 本体不统一：重复主名、术语→本体覆盖、基础语义边。"""
    dup = c.execute(
        "SELECT canonical, count(*) n FROM term WHERE deleted_at IS NULL "
        "GROUP BY canonical HAVING n > 1"
    ).fetchall()
    term_total = c.execute(
        "SELECT count(*) n FROM term WHERE deleted_at IS NULL"
    ).fetchone()["n"]
    linked = c.execute(
        "SELECT count(DISTINCT term_id) n FROM term_ontology_link"
    ).fetchone()["n"]
    semantic = c.execute(
        "SELECT count(*) n FROM ontology_edge WHERE relation_code NOT LIKE 'TASK_%'"
    ).fetchone()["n"]
    task_edges = c.execute(
        "SELECT count(*) n FROM ontology_edge WHERE relation_code LIKE 'TASK_%'"
    ).fetchone()["n"]
    onodes = c.execute("SELECT count(*) n FROM ontology_node").fetchone()["n"]
    return {
        "duplicate_canonical_groups": len(dup),
        "duplicate_terms": sum(r["n"] for r in dup),
        "duplicate_samples": [dict(r) for r in dup],
        "term_total": term_total,
        "term_ontology_linked": linked,
        "term_ontology_coverage": round(linked / max(term_total, 1), 4),
        "ontology_nodes": onodes,
        "semantic_edges": semantic,
        "task_edges": task_edges,
        "semantic_edge_density": round(semantic / max(onodes, 1), 4),
    }


def measure_graph(c: sqlite3.Connection) -> dict:
    """④ 图谱稀疏：实例规模、横向关系、平均度、孤立率。"""
    inst = c.execute(
        "SELECT count(*) n FROM instance WHERE deleted_at IS NULL"
    ).fetchone()["n"]
    # 实例间横向关系：当前无专门表，用 evidence 共现近似（同段落多实例）
    co_para = c.execute(
        "SELECT paragraph_id, count(DISTINCT instance_id) n FROM evidence "
        "WHERE instance_id IS NOT NULL AND paragraph_id IS NOT NULL "
        "GROUP BY paragraph_id HAVING n > 1"
    ).fetchall()
    co_pairs = sum(r["n"] * (r["n"] - 1) // 2 for r in co_para)
    # 入边统计（instance_node_link + instance_task + instance_view）
    degree: Counter[int] = Counter()
    for tbl, col in (
        ("instance_node_link", "instance_id"),
        ("instance_task", "instance_id"),
        ("instance_domain", "instance_id"),
        ("instance_view", "instance_id"),
    ):
        for r in c.execute(f"SELECT {col} id FROM {tbl}"):
            degree[r["id"]] += 1
    isolated = sum(1 for i in c.execute(
        "SELECT id FROM instance WHERE deleted_at IS NULL"
    ) if degree.get(i["id"], 0) == 0)
    total_edges = sum(degree.values())
    # 实例间横向关系表（修复后新增）
    try:
        rel_edges = c.execute("SELECT count(*) FROM instance_relation").fetchone()[0]
        rel_dist = dict(c.execute(
            "SELECT relation_code, count(*) FROM instance_relation GROUP BY relation_code"
        ).fetchall())
    except sqlite3.OperationalError:
        rel_edges, rel_dist = 0, {}
    for r in c.execute("SELECT source_id, target_id FROM instance_relation"):
        degree[r["source_id"]] += 1
        degree[r["target_id"]] += 1
    return {
        "instances": inst,
        "instance_instance_relation_table": rel_edges > 0,
        "instance_instance_edges": rel_edges,
        "instance_instance_relation_dist": rel_dist,
        "co_occurrence_pairs": co_pairs,
        "co_occurrence_paragraphs": len(co_para),
        "dimension_edges": total_edges,
        "avg_degree": round((total_edges + rel_edges) / max(inst, 1), 3),
        "isolated_instances": isolated,
        "isolated_ratio": round(isolated / max(inst, 1), 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="backend/data/kg_real.db")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    c = sqlite3.connect(args.db)
    c.row_factory = sqlite3.Row

    section("① 抽取漏项")
    extraction = measure_extraction(c)
    print(json.dumps(extraction, ensure_ascii=False, indent=2))
    section("② 对齐错配")
    alignment = measure_alignment(c)
    print(json.dumps(alignment, ensure_ascii=False, indent=2))
    section("③ 本体不统一")
    ontology = measure_ontology(c)
    print(json.dumps(ontology, ensure_ascii=False, indent=2))
    section("④ 图谱稀疏")
    graph = measure_graph(c)
    print(json.dumps(graph, ensure_ascii=False, indent=2))

    report = {
        "extraction": extraction,
        "alignment": alignment,
        "ontology": ontology,
        "graph": graph,
    }
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 {args.out}")


if __name__ == "__main__":
    main()

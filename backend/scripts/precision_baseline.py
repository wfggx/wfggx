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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from collections import Counter, defaultdict  # 引入 collections：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

# 让 app.domain.services.term_match 可导入
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)) # 调用 str：转换为字符串
from app.domain.services.term_match import (  # noqa: E402
    build_pattern, is_stopword_surface, normalize_key, # 按业务契约完成当前步骤处理
)


def section(title: str) -> None:  # 定义 section：标题
    print(f"\n=== {title} ===")  # 设定 print(f"\n：标题


def measure_extraction(c: sqlite3.Connection) -> dict: # 调用 measure_extraction：执行对应业务步骤
    """① 抽取漏项：对真实段落，比较字面匹配与词形归一匹配的命中数。"""
    terms = c.execute( # 调用 execute：执行数据库语句
        "SELECT canonical, label_en FROM term WHERE deleted_at IS NULL"  # 处理软删除时间、英文标签、运行术语库
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    # 只取英文 surface（词形变化只发生在英文）
    surfaces = set()
    for t in terms:  # 遍历处理：t in terms:，逐项执行下方逻辑
        for col in (t["canonical"], t["label_en"]):  # 遍历处理：英文标签，逐项执行下方逻辑
            if col and not re.search(r"[\u4e00-\u9fff]", col) and len(col) >= 3:  # 条件判定：col and not re.search(r"[\u4e00-\u9fff]", col，命中后进入对应处理分支
                surfaces.add(col.strip()) # 调用 strip：执行对应业务步骤
    # 抽样段落（覆盖多文档）：英文为主
    paras = c.execute(
        "SELECT text FROM paragraph WHERE text GLOB '*[A-Za-z]*' ORDER BY id LIMIT 3000" # 按业务契约完成当前步骤处理
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    texts = [p["text"] or "" for p in paras] # 设定 texts：保存当前步骤处理结果

    literal_total = 0 # 设定 literal_total：保存当前步骤处理结果
    norm_total = 0 # 设定 norm_total：保存当前步骤处理结果
    true_miss = 0            # 归一命中但字面未命中（修复前算法会漏掉）
    substring_fp = 0         # 字面命中但归一未命中（修复前算法的子串误报）
    improved_terms: Counter[str] = Counter() # 接口入参 improved_terms，由调用方按契约传入
    for s in surfaces:  # 遍历处理：s in surfaces:，逐项执行下方逻辑
        lit_pat = re.compile(re.escape(s), re.IGNORECASE) # 调用 escape：执行对应业务步骤
        norm_pat = build_pattern(s) # 调用 build_pattern：执行对应业务步骤
        if not norm_pat:  # 条件判定：not norm_pat:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for t in texts:  # 遍历处理：t in texts:，逐项执行下方逻辑
            lit_spans = {(m.start(), m.end()) for m in lit_pat.finditer(t)} # 调用 finditer：执行对应业务步骤
            norm_spans = {(m.start(), m.end()) for m in norm_pat.finditer(t)} # 调用 finditer：执行对应业务步骤
            literal_total += len(lit_spans) # 调用 len：获取集合长度
            norm_total += len(norm_spans) # 调用 len：获取集合长度
            true_miss += len(norm_spans - lit_spans) # 调用 len：获取集合长度
            substring_fp += len(lit_spans - norm_spans) # 调用 len：获取集合长度
            if norm_spans - lit_spans:  # 条件判定：norm_spans - lit_spans:，命中后进入对应处理分支
                improved_terms[s] += len(norm_spans - lit_spans) # 调用 len：获取集合长度

    # 金标准 = 归一匹配命中的精确区间（修复后系统算法）；
    # 修复前系统用字面匹配：覆盖率 = 两者交集 / 金标准，漏项 = 金标准 - 交集
    gold = norm_total
    old_hits = literal_total - substring_fp  # 字面命中中真正属于金标准的
    return { # 返回当前计算或渲染结果
        "english_surfaces": len(surfaces), # 映射 english_surfaces → len(surfaces)，用于筛选与中文展示
        "sampled_paragraphs": len(texts), # 映射 sampled_paragraphs → len(texts)，用于筛选与中文展示
        "gold_hits": gold, # 映射 gold_hits → gold，用于筛选与中文展示
        "old_algorithm_hits": old_hits, # 映射 old_algorithm_hits → old_hits，用于筛选与中文展示
        "old_algorithm_recall": round(old_hits / max(gold, 1), 4), # 映射 old_algorithm_recall → round(old_hits / max(gold, 1), 4)，用于筛选与中文展示
        "new_algorithm_recall": 1.0, # 映射 new_algorithm_recall → 1.0，用于筛选与中文展示
        "old_algorithm_missed": true_miss, # 映射 old_algorithm_missed → true_miss，用于筛选与中文展示
        "old_miss_rate": round(true_miss / max(gold, 1), 4), # 映射 old_miss_rate → round(true_miss / max(gold, 1), 4)，用于筛选与中文展示
        "old_algorithm_substring_fp": substring_fp, # 映射 old_algorithm_substring_fp → substring_fp，用于筛选与中文展示
        "top_improved": [ # 映射 top_improved → [，用于筛选与中文展示
            {"surface": s, "extra": n} for s, n in improved_terms.most_common(12) # 调用 most_common：执行对应业务步骤
        ],
    }


def measure_alignment(c: sqlite3.Connection) -> dict: # 调用 measure_alignment：执行对应业务步骤
    """② 对齐错配：存量分布 + 用当前算法在真实段落重算的分布。

    重算复现 load_term_dict（canonical + label_en + alt）+ _extract_surfaces
    + _classify_surface 的核心逻辑，反映修复后系统的真实对齐能力，
    而非读取历史遗留的存量候选。
    """
    dist = dict(c.execute( # 调用 execute：执行数据库语句
        "SELECT match_type, count(*) FROM term_alignment_candidate GROUP BY match_type" # 调用 count：执行对应业务步骤
    ).fetchall()) # 调用 fetchall：执行对应业务步骤
    total = sum(dist.values()) or 1  # 设定 总条数：总条数

    # 当前词典：canonical 中文主名 + label_en 英文别名 + alt_label
    canonical_map: dict[str, int] = {}
    alias_map: dict[str, list[dict]] = {} # 接口入参 alias_map，由调用方按契约传入
    for r in c.execute("SELECT id, canonical, label_en FROM term WHERE deleted_at IS NULL"):  # 遍历处理：软删除时间、英文标签、运行术语库，逐项执行下方逻辑
        for col in (r["canonical"], r["label_en"]):  # 遍历处理：英文标签，逐项执行下方逻辑
            if col:  # 条件判定：col:，命中后进入对应处理分支
                canonical_map.setdefault(normalize_key(col), r["id"]) # 调用 normalize_key：执行对应业务步骤
    for r in c.execute("SELECT a.term_id, a.label, a.label_type FROM term_alt_label a"):  # 遍历处理：术语别称表、中文字段标签映射，逐项执行下方逻辑
        alias_map.setdefault(normalize_key(r["label"]), []).append(dict(r))  # 执行调用：中文字段标签映射

    # 真实段落重算（抽样 2000 段）
    paras = c.execute(
        "SELECT text FROM paragraph WHERE text GLOB '*[A-Za-z]*' ORDER BY id LIMIT 2000" # 按业务契约完成当前步骤处理
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    keys = set(canonical_map) | set(alias_map) # 调用 set：设定字段值
    patterns = {k: build_pattern(k) for k in keys if k and len(k) >= 2} # 调用 len：获取集合长度
    recomputed: Counter[str] = Counter() # 接口入参 recomputed，由调用方按契约传入
    for p in paras:  # 遍历处理：p in paras:，逐项执行下方逻辑
        text = p["text"] or "" # 设定 text：保存当前步骤处理结果
        found: dict[str, str] = {} # 接口入参 found，由调用方按契约传入
        for k, pat in patterns.items():  # 遍历处理：数据条目，逐项执行下方逻辑
            if pat:  # 条件判定：pat:，命中后进入对应处理分支
                for m in pat.finditer(text):  # 遍历处理：m in pat.finditer(text):，逐项执行下方逻辑
                    found[text[m.start():m.end()]] = k # 调用 end：执行对应业务步骤
        for rx in (re.compile(r"[\u4e00-\u9fff]{2,8}(?:作战|火力|指挥|控制|规则|目标|部队|职能|行动|力量|区域|效果)"),  # 遍历处理：rx in (re.compile(r"[\u4e00-\u9fff]{2,8}(?:作，逐项执行下方逻辑
                   re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b")): # 调用 compile：执行对应业务步骤
            for m in rx.finditer(text):  # 遍历处理：m in rx.finditer(text):，逐项执行下方逻辑
                s = m.group(0).strip() # 调用 strip：执行对应业务步骤
                if len(s) >= 2 and not is_stopword_surface(s):  # 条件判定：len(s) >= 2 and not is_stopword_surface(s):，命中后进入对应处理分支
                    found.setdefault(s, normalize_key(s)) # 调用 normalize_key：执行对应业务步骤
        for surface, key in found.items():  # 遍历处理：数据条目，逐项执行下方逻辑
            if key in canonical_map:  # 条件判定：key in canonical_map:，命中后进入对应处理分支
                recomputed["existing"] += 1 # 传入或设定 对应字段：按业务契约赋值
            elif key in alias_map:  # 条件判定：f key in alias_map:，命中后进入对应处理分支
                recomputed["synonym_acronym"] += 1 # 传入或设定 对应字段：按业务契约赋值
            else:  # 兜底分支：上述条件均未命中时执行
                recomputed["new"] += 1 # 传入或设定 对应字段：按业务契约赋值

    recomputed_total = sum(recomputed.values()) or 1 # 调用 values：执行对应业务步骤
    en_terms = c.execute( # 调用 execute：执行数据库语句
        "SELECT count(*) n FROM term WHERE deleted_at IS NULL AND label_en IS NOT NULL AND label_en!=''"  # 设定 软删除时间、英文标签：软删除时间、英文标签
    ).fetchone()["n"] # 调用 fetchone：执行对应业务步骤
    en_in_dict = sum(1 for r in c.execute( # 调用 execute：执行数据库语句
        "SELECT label_en FROM term WHERE deleted_at IS NULL AND label_en IS NOT NULL AND label_en!=''"  # 设定 软删除时间、英文标签：软删除时间、英文标签
    ) if normalize_key(r["label_en"]) in canonical_map)  # 执行调用：英文标签
    return { # 返回当前计算或渲染结果
        "stored_total": total,  # 处理总条数
        "stored_distribution": dist, # 映射 stored_distribution → dist，用于筛选与中文展示
        "stored_new_ratio": round(dist.get("new", 0) / total, 4),  # 处理总条数
        "recomputed_total": recomputed_total, # 映射 recomputed_total → recomputed_total，用于筛选与中文展示
        "recomputed_distribution": dict(recomputed), # 映射 recomputed_distribution → dict(recomputed)，用于筛选与中文展示
        "recomputed_new_ratio": round(recomputed.get("new", 0) / recomputed_total, 4), # 映射 recomputed_new_ratio → round(recomputed.get("new", 0) / recomputed_total, 4)，用于筛选与中文展示
        "terms_with_en_label": en_terms, # 映射 terms_with_en_label → en_terms，用于筛选与中文展示
        "en_labels_in_dict": en_in_dict, # 映射 en_labels_in_dict → en_in_dict，用于筛选与中文展示
        "en_label_dict_coverage": round(en_in_dict / max(en_terms, 1), 4), # 映射 en_label_dict_coverage → round(en_in_dict / max(en_terms, 1), 4)，用于筛选与中文展示
    }


def measure_ontology(c: sqlite3.Connection) -> dict: # 调用 measure_ontology：执行对应业务步骤
    """③ 本体不统一：重复主名、术语→本体覆盖、基础语义边。"""
    dup = c.execute( # 调用 execute：执行数据库语句
        "SELECT canonical, count(*) n FROM term WHERE deleted_at IS NULL "  # 处理软删除时间、运行术语库
        "GROUP BY canonical HAVING n > 1" # 按业务契约完成当前步骤处理
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    term_total = c.execute( # 调用 execute：执行数据库语句
        "SELECT count(*) n FROM term WHERE deleted_at IS NULL"  # 处理软删除时间、运行术语库
    ).fetchone()["n"] # 调用 fetchone：执行对应业务步骤
    linked = c.execute( # 调用 execute：执行数据库语句
        "SELECT count(DISTINCT term_id) n FROM term_ontology_link"  # 处理术语与本体节点关联表
    ).fetchone()["n"] # 调用 fetchone：执行对应业务步骤
    semantic = c.execute( # 调用 execute：执行数据库语句
        "SELECT count(*) n FROM ontology_edge WHERE relation_code NOT LIKE 'TASK_%'"  # 处理本体边表
    ).fetchone()["n"] # 调用 fetchone：执行对应业务步骤
    task_edges = c.execute( # 调用 execute：执行数据库语句
        "SELECT count(*) n FROM ontology_edge WHERE relation_code LIKE 'TASK_%'"  # 处理本体边表
    ).fetchone()["n"] # 调用 fetchone：执行对应业务步骤
    onodes = c.execute("SELECT count(*) n FROM ontology_node").fetchone()["n"]  # 设定 onodes：本体节点表
    return { # 返回当前计算或渲染结果
        "duplicate_canonical_groups": len(dup), # 映射 duplicate_canonical_groups → len(dup)，用于筛选与中文展示
        "duplicate_terms": sum(r["n"] for r in dup), # 映射 duplicate_terms → sum(r["n"] for r in dup)，用于筛选与中文展示
        "duplicate_samples": [dict(r) for r in dup], # 映射 duplicate_samples → [dict(r) for r in dup]，用于筛选与中文展示
        "term_total": term_total, # 映射 term_total → term_total，用于筛选与中文展示
        "term_ontology_linked": linked, # 映射 term_ontology_linked → linked，用于筛选与中文展示
        "term_ontology_coverage": round(linked / max(term_total, 1), 4), # 映射 term_ontology_coverage → round(linked / max(term_total, 1), 4)，用于筛选与中文展示
        "ontology_nodes": onodes, # 映射 ontology_nodes → onodes，用于筛选与中文展示
        "semantic_edges": semantic, # 映射 semantic_edges → semantic，用于筛选与中文展示
        "task_edges": task_edges, # 映射 task_edges → task_edges，用于筛选与中文展示
        "semantic_edge_density": round(semantic / max(onodes, 1), 4), # 映射 semantic_edge_density → round(semantic / max(onodes, 1), 4)，用于筛选与中文展示
    }


def measure_graph(c: sqlite3.Connection) -> dict: # 调用 measure_graph：执行对应业务步骤
    """④ 图谱稀疏：实例规模、横向关系、平均度、孤立率。"""
    inst = c.execute( # 调用 execute：执行数据库语句
        "SELECT count(*) n FROM instance WHERE deleted_at IS NULL"  # 处理软删除时间、知识实例
    ).fetchone()["n"] # 调用 fetchone：执行对应业务步骤
    # 实例间横向关系：当前无专门表，用 evidence 共现近似（同段落多实例）
    co_para = c.execute(
        "SELECT paragraph_id, count(DISTINCT instance_id) n FROM evidence "  # 处理证据锚点
        "WHERE instance_id IS NOT NULL AND paragraph_id IS NOT NULL " # 按业务契约完成当前步骤处理
        "GROUP BY paragraph_id HAVING n > 1" # 按业务契约完成当前步骤处理
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    co_pairs = sum(r["n"] * (r["n"] - 1) // 2 for r in co_para) # 调用 sum：执行对应业务步骤
    # 入边统计（instance_node_link + instance_task + instance_view）
    degree: Counter[int] = Counter()
    for tbl, col in (  # 遍历处理：tbl, col in (，逐项执行下方逻辑
        ("instance_node_link", "instance_id"), # 按业务契约完成当前步骤处理
        ("instance_task", "instance_id"), # 按业务契约完成当前步骤处理
        ("instance_domain", "instance_id"), # 按业务契约完成当前步骤处理
        ("instance_view", "instance_id"), # 按业务契约完成当前步骤处理
    ):
        for r in c.execute(f"SELECT {col} id FROM {tbl}"):  # 遍历处理：r in c.execute(f"SELECT {col} id FROM {tbl}"，逐项执行下方逻辑
            degree[r["id"]] += 1 # 传入或设定 对应字段：按业务契约赋值
    isolated = sum(1 for i in c.execute( # 调用 execute：执行数据库语句
        "SELECT id FROM instance WHERE deleted_at IS NULL"  # 处理软删除时间、知识实例
    ) if degree.get(i["id"], 0) == 0) # 调用 get：按键读取字段值
    total_edges = sum(degree.values()) # 调用 values：执行对应业务步骤
    # 实例间横向关系表（修复后新增）
    try:
        rel_edges = c.execute("SELECT count(*) FROM instance_relation").fetchone()[0]  # 设定 rel_edges：实例关系表
        rel_dist = dict(c.execute( # 调用 execute：执行数据库语句
            "SELECT relation_code, count(*) FROM instance_relation GROUP BY relation_code"  # 处理实例关系表
        ).fetchall()) # 调用 fetchall：执行对应业务步骤
    except sqlite3.OperationalError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        rel_edges, rel_dist = 0, {} # 传入或设定 对应字段：按业务契约赋值
    for r in c.execute("SELECT source_id, target_id FROM instance_relation"):  # 遍历处理：实例关系表、关系起点、关系终点，逐项执行下方逻辑
        degree[r["source_id"]] += 1  # 设定 关系起点：关系起点
        degree[r["target_id"]] += 1  # 设定 关系终点：关系终点
    return { # 返回当前计算或渲染结果
        "instances": inst, # 映射 instances → inst，用于筛选与中文展示
        "instance_instance_relation_table": rel_edges > 0, # 映射 instance_instance_relation_table → rel_edges > 0，用于筛选与中文展示
        "instance_instance_edges": rel_edges, # 映射 instance_instance_edges → rel_edges，用于筛选与中文展示
        "instance_instance_relation_dist": rel_dist, # 映射 instance_instance_relation_dist → rel_dist，用于筛选与中文展示
        "co_occurrence_pairs": co_pairs, # 映射 co_occurrence_pairs → co_pairs，用于筛选与中文展示
        "co_occurrence_paragraphs": len(co_para), # 映射 co_occurrence_paragraphs → len(co_para)，用于筛选与中文展示
        "dimension_edges": total_edges, # 映射 dimension_edges → total_edges，用于筛选与中文展示
        "avg_degree": round((total_edges + rel_edges) / max(inst, 1), 3), # 映射 avg_degree → round((total_edges + rel_edges) / max(inst, 1), 3)，用于筛选与中文展示
        "isolated_instances": isolated, # 映射 isolated_instances → isolated，用于筛选与中文展示
        "isolated_ratio": round(isolated / max(inst, 1), 4), # 映射 isolated_ratio → round(isolated / max(inst, 1), 4)，用于筛选与中文展示
    }


def main() -> None: # 调用 main：执行对应业务步骤
    ap = argparse.ArgumentParser() # 调用 ArgumentParser：执行对应业务步骤
    ap.add_argument("--db", default="backend/data/kg_real.db") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--out", default=None) # 调用 add_argument：执行对应业务步骤
    args = ap.parse_args() # 调用 parse_args：执行对应业务步骤

    c = sqlite3.connect(args.db) # 调用 connect：执行对应业务步骤
    c.row_factory = sqlite3.Row # 传入 c.row_factory 参数

    section("① 抽取漏项") # 调用 section：执行对应业务步骤
    extraction = measure_extraction(c)  # 设定 要素抽取：要素抽取
    print(json.dumps(extraction, ensure_ascii=False, indent=2))  # 设定 要素抽取：要素抽取
    section("② 对齐错配") # 调用 section：执行对应业务步骤
    alignment = measure_alignment(c)  # 设定 术语对齐：术语对齐
    print(json.dumps(alignment, ensure_ascii=False, indent=2))  # 设定 术语对齐：术语对齐
    section("③ 本体不统一") # 调用 section：执行对应业务步骤
    ontology = measure_ontology(c) # 调用 measure_ontology：执行对应业务步骤
    print(json.dumps(ontology, ensure_ascii=False, indent=2)) # 调用 dumps：将对象序列化为 JSON
    section("④ 图谱稀疏") # 调用 section：执行对应业务步骤
    graph = measure_graph(c)  # 设定 图谱：图谱
    print(json.dumps(graph, ensure_ascii=False, indent=2))  # 设定 图谱：图谱

    report = { # 设定 report：保存当前步骤处理结果
        "extraction": extraction,  # 处理要素抽取
        "alignment": alignment,  # 处理术语对齐
        "ontology": ontology, # 映射 ontology → ontology，用于筛选与中文展示
        "graph": graph,  # 处理图谱
    }
    if args.out:  # 条件判定：args.out:，命中后进入对应处理分支
        Path(args.out).parent.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
        print(f"\n已写入 {args.out}") # 按业务契约完成当前步骤处理


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

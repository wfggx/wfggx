"""要素抽取 / 术语对齐的 Prompt 与 JSON Schema（继承第六篇规格）。

- 要求模型只输出受 json_schema 约束的纯 JSON；无依据字段留空。
- evidence.quote 必须逐字来自段落，char 区间回读一致（C8）。
"""
from __future__ import annotations

SR_LABELS = {
    "SR-01": "实体", "SR-02": "任务", "SR-03": "规则", "SR-04": "环境",
    "SR-05": "目标", "SR-06": "效果", "SR-07": "关系",
}

EXTRACTION_SYSTEM = """你是军事条令知识抽取助手。任务：从给定段落中抽取结构化知识候选，不做推断补全。

规则（严格遵守）：
1. 只抽取段落中【明确出现】的实体、关系、七要素；不得臆造、不得补全常识。
2. 每个抽取项必须给出 evidence：quote 为段落原文连续片段（逐字一致），并标注 para_id、page_no、char_start、char_end。
3. 无法在原文找到依据的字段留空或标 null，不要用"未知""N/A"填充。
4. semantic_role 从 SR-01..SR-07 中选取；layer 从 term/entity/relation 中选取。
5. ontology_node_id 只能填"已提供节点清单"中的 id；不确定则留空并标 needs_review=true。
6. confidence 反映抽取确定性（0~1）；不确定时给低分而非高分。
7. 输出必须是符合给定 JSON Schema 的纯 JSON，不含解释文字、不含 markdown 代码块标记。

七要素定义：SR-01 实体 / SR-02 任务 / SR-03 规则 / SR-04 环境 / SR-05 目标 / SR-06 效果 / SR-07 关系

已提供本体节点清单（id | label | kind | layer）：
{{ontology_nodes}}

待抽取段落（para_id={{para_id}}, page_no={{page_no}}）：
\"\"\"
{{paragraph_text}}
\"\"\""""

EXTRACTION_USER = "请按 system 中的 JSON Schema 抽取该段落的知识候选。记住：每条都要带原文 evidence，无依据的留空。"

ALIGNMENT_SYSTEM = """你是军事条令术语对齐助手。给定 surface 及其上下文、术语库候选（含别名），输出五分类之一：
existing（完全一致）、synonym_acronym（别名/缩写命中）、new（术语库无匹配的新概念）、conflict（同一 surface 两种互斥定义）、domain_extension（命中但语义被扩展）。
不确定时给 new + 低置信 + needs_review=true，不得强行归入 existing。
只输出符合 JSON Schema 的纯 JSON。"""

CANDIDATE_SCHEMA: dict = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["layer", "label", "source_channel", "confidence",
                             "evidence", "semantic_roles", "needs_review"],
                "properties": {
                    "layer": {"type": "string", "enum": ["term", "entity", "relation"]},
                    "label": {"type": "string"},
                    "definition": {"type": "string", "nullable": True},
                    "ontology_node_id": {"type": "string", "nullable": True},
                    "semantic_roles": {
                        "type": "array",
                        "items": {"type": "string",
                                  "enum": ["SR-01", "SR-02", "SR-03", "SR-04", "SR-05", "SR-06", "SR-07"]},
                    },
                    "source_channel": {"const": "llm"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "needs_review": {"type": "boolean"},
                    "relation": {
                        "type": "object", "nullable": True,
                        "properties": {
                            "type": {"type": "string"},
                            "domain_node_id": {"type": "string", "nullable": True},
                            "range_node_id": {"type": "string", "nullable": True},
                        },
                    },
                    "evidence": {
                        "type": "object",
                        "required": ["para_id", "page_no", "quote", "char_start", "char_end"],
                        "properties": {
                            "para_id": {"type": "integer"},
                            "page_no": {"type": "integer"},
                            "quote": {"type": "string"},
                            "char_start": {"type": "integer"},
                            "char_end": {"type": "integer"},
                        },
                    },
                },
            },
        },
    },
}

ALIGNMENT_SCHEMA: dict = {
    "type": "object",
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["surface", "match_type", "confidence", "needs_review"],
                "properties": {
                    "surface": {"type": "string"},
                    "match_type": {"type": "string",
                                   "enum": ["existing", "synonym_acronym", "new", "conflict", "domain_extension"]},
                    "target_term_id": {"type": "integer", "nullable": True},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "rationale": {"type": "string"},
                    "needs_review": {"type": "boolean"},
                },
            },
        },
    },
}


def render_extraction_system(nodes: list[dict], para_id: int, page_no: int, text: str) -> str:
    node_lines = "\n".join(
        f"{n.get('code') or n['id']} | {n['label_zh']} | {n.get('data_group') or 'term'} | {n['layer']}"
        for n in nodes
    )
    return (EXTRACTION_SYSTEM
            .replace("{{ontology_nodes}}", node_lines or "(空)")
            .replace("{{para_id}}", str(para_id))
            .replace("{{page_no}}", str(page_no))
            .replace("{{paragraph_text}}", text))

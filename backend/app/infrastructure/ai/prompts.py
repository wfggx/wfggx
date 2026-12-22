"""要素抽取 / 术语对齐的 Prompt 与 JSON Schema（继承第六篇规格）。

- 要求模型只输出受 json_schema 约束的纯 JSON；无依据字段留空。
- evidence.quote 必须逐字来自段落，char 区间回读一致（C8）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

SR_LABELS = { # 定义模块级常量 SR_LABELS，约束处理边界
    "SR-01": "实体", "SR-02": "任务", "SR-03": "规则", "SR-04": "环境", # 映射 SR-01 → 实体", "SR-02": "任务", "SR-03": "规则", "SR-04": "环境，用于筛选与中文展示
    "SR-05": "目标", "SR-06": "效果", "SR-07": "关系", # 映射 SR-05 → 目标", "SR-06": "效果", "SR-07": "关系，用于筛选与中文展示
}

EXTRACTION_SYSTEM = """你是军事条令知识抽取助手。任务：从给定段落中抽取结构化知识候选，不做推断补全。

规则（严格遵守）：
1. 只抽取段落中【明确出现】的实体、关系、七要素；不得臆造、不得补全常识。
2. 每个抽取项必须给出 evidence：quote 为段落原文连续片段（逐字一致），并标注 para_id、page_no、char_start、char_end。
3. 无法在原文找到依据的字段留空或标 null，不要用"未知""N/A"填充。
4. semantic_role 从 SR-01..SR-07 中选取；layer 从 term/entity/relation 中选取。
5. ontology_node_id 只能填"已提供节点清单"中的 id；不确定则留空并标 needs_review=true。
6. 若文本出现陆军通用任务清单（ART）任务码，taskCode 必须填该任务码，ontology_node_id 优先绑定对应 ART 任务节点。
7. semantic_roles 必须覆盖该任务在领域本体中的期望七要素；缺失时标 needs_review=true，不得臆造证据。
8. confidence 反映抽取确定性（0~1）；不确定时给低分而非高分。
9. label 必须是中文主名称；原文为英文时把英文原文填入 labelEn，label 字段禁止填英文。
10. 输出必须是符合给定 JSON Schema 的纯 JSON，不含解释文字、不含 markdown 代码块标记。

七要素定义：SR-01 实体 / SR-02 任务 / SR-03 规则 / SR-04 环境 / SR-05 目标 / SR-06 效果 / SR-07 关系

已提供基础本体节点清单（id | label | dataGroup | layer）：
{{ontology_nodes}}

本段命中的领域本体任务（taskCode | 名称 | 层级 | 期望七要素）：
{{domain_tasks}}

待抽取段落（para_id={{para_id}}, page_no={{page_no}}）：
\"\"\"
{{paragraph_text}}
\"\"\""""

EXTRACTION_USER = "请按 system 中的 JSON Schema 抽取该段落的知识候选。记住：每条都要带原文 evidence，无依据的留空。"  # 设定 EXTRACTION_USER：证据锚点、JSON 编解码

ALIGNMENT_SYSTEM = """你是军事条令术语对齐助手。给定 surface 及其上下文、术语库候选（含别名），输出五分类之一：
existing（完全一致）、synonym_acronym（别名/缩写命中）、new（术语库无匹配的新概念）、conflict（同一 surface 两种互斥定义）、domain_extension（命中但语义被扩展）。
不确定时给 new + 低置信 + needs_review=true，不得强行归入 existing。
只输出符合 JSON Schema 的纯 JSON。"""

CANDIDATE_SCHEMA: dict = { # 接口入参 CANDIDATE_SCHEMA，由调用方按契约传入
    "type": "object", # 映射 type → object，用于筛选与中文展示
    "required": ["items"],  # 处理数据条目
    "properties": { # 映射 properties → {，用于筛选与中文展示
        "items": {  # 处理数据条目
            "type": "array", # 映射 type → array，用于筛选与中文展示
            "items": {  # 处理数据条目
                "type": "object", # 映射 type → object，用于筛选与中文展示
                "required": ["layer", "label", "source_channel", "confidence",  # 处理抽取通道、置信度、本体层级、中文字段标签映射
                             "evidence", "semantic_roles", "needs_review"],  # 处理证据锚点
                "properties": { # 映射 properties → {，用于筛选与中文展示
                    "layer": {"type": "string", "enum": ["term", "entity", "relation"]},  # 处理关系、实体要素、本体层级、运行术语库
                    "label": {"type": "string"},  # 处理中文字段标签映射
                    "labelEn": {"type": "string", "nullable": True},  # 处理英文标签
                    "definition": {"type": "string", "nullable": True},  # 处理权威定义
                    "ontology_node_id": {"type": "string", "nullable": True},  # 处理本体节点锚点
                    "taskCode": {"type": "string", "nullable": True}, # 映射 taskCode → {"type": "string", "nullable": True}，用于筛选与中文展示
                    "semantic_roles": { # 映射 semantic_roles → {，用于筛选与中文展示
                        "type": "array", # 映射 type → array，用于筛选与中文展示
                        "items": {"type": "string",  # 处理数据条目
                                  "enum": ["SR-01", "SR-02", "SR-03", "SR-04", "SR-05", "SR-06", "SR-07"]}, # 映射 enum → ["SR-01", "SR-02", "SR-03", "SR-04", "SR-05", "SR-06", "SR-07"]}，用于筛选与中文展示
                    },
                    "source_channel": {"const": "llm"},  # 处理抽取通道、大模型通道
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},  # 处理置信度
                    "needs_review": {"type": "boolean"}, # 映射 needs_review → {"type": "boolean"}，用于筛选与中文展示
                    "relation": {  # 处理关系
                        "type": "object", "nullable": True, # 映射 type → object", "nullable": True，用于筛选与中文展示
                        "properties": { # 映射 properties → {，用于筛选与中文展示
                            "type": {"type": "string"}, # 映射 type → {"type": "string"}，用于筛选与中文展示
                            "domain_node_id": {"type": "string", "nullable": True}, # 映射 domain_node_id → {"type": "string", "nullable": True}，用于筛选与中文展示
                            "range_node_id": {"type": "string", "nullable": True}, # 映射 range_node_id → {"type": "string", "nullable": True}，用于筛选与中文展示
                        },
                    },
                    "evidence": {  # 处理证据锚点
                        "type": "object", # 映射 type → object，用于筛选与中文展示
                        "required": ["para_id", "page_no", "quote", "char_start", "char_end"],  # 处理字符起始偏移、字符结束偏移
                        "properties": { # 映射 properties → {，用于筛选与中文展示
                            "para_id": {"type": "integer"}, # 映射 para_id → {"type": "integer"}，用于筛选与中文展示
                            "page_no": {"type": "integer"}, # 映射 page_no → {"type": "integer"}，用于筛选与中文展示
                            "quote": {"type": "string"}, # 映射 quote → {"type": "string"}，用于筛选与中文展示
                            "char_start": {"type": "integer"},  # 处理字符起始偏移
                            "char_end": {"type": "integer"},  # 处理字符结束偏移
                        },
                    },
                },
            },
        },
    },
}

ALIGNMENT_SCHEMA: dict = { # 接口入参 ALIGNMENT_SCHEMA，由调用方按契约传入
    "type": "object", # 映射 type → object，用于筛选与中文展示
    "required": ["items"],  # 处理数据条目
    "properties": { # 映射 properties → {，用于筛选与中文展示
        "items": {  # 处理数据条目
            "type": "array", # 映射 type → array，用于筛选与中文展示
            "items": {  # 处理数据条目
                "type": "object", # 映射 type → object，用于筛选与中文展示
                "required": ["surface", "match_type", "confidence", "needs_review"],  # 处理置信度
                "properties": { # 映射 properties → {，用于筛选与中文展示
                    "surface": {"type": "string"}, # 映射 surface → {"type": "string"}，用于筛选与中文展示
                    "match_type": {"type": "string", # 映射 match_type → {"type": "string，用于筛选与中文展示
                                   "enum": ["existing", "synonym_acronym", "new", "conflict", "domain_extension"]},  # 处理冲突检测
                    "target_term_id": {"type": "integer", "nullable": True}, # 映射 target_term_id → {"type": "integer", "nullable": True}，用于筛选与中文展示
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},  # 处理置信度
                    "rationale": {"type": "string"}, # 映射 rationale → {"type": "string"}，用于筛选与中文展示
                    "needs_review": {"type": "boolean"}, # 映射 needs_review → {"type": "boolean"}，用于筛选与中文展示
                },
            },
        },
    },
}


def render_extraction_system(nodes: list[dict], para_id: int, page_no: int, text: str, # 调用 render_extraction_system：执行对应业务步骤
                             task_nodes: list[dict] | None = None) -> str: # 接口入参 task_nodes，由调用方按契约传入
    node_lines = "\n".join( # 调用 join：执行对应业务步骤
        f"{n.get('code') or n['id']} | {n['label_zh']} | {n.get('data_group') or 'term'} | {n['layer']}"  # 处理DM2 数据组、中文标签、本体层级、运行术语库、编码
        for n in nodes  # 遍历处理：n in nodes，逐项执行下方逻辑
    )
    task_lines = "\n".join( # 调用 join：执行对应业务步骤
        f"{t.get('task_code')} | {t.get('title_zh') or t.get('title_en')} | L{t.get('level')} | "  # 处理ART 任务码
        f"{','.join(t.get('semanticRoles') or [])}" # 调用 get：按键读取字段值
        for t in (task_nodes or [])  # 遍历处理：t in (task_nodes or [])，逐项执行下方逻辑
    )
    return (EXTRACTION_SYSTEM # 返回当前计算或渲染结果
            .replace("{{ontology_nodes}}", node_lines or "(空)") # 调用 replace：执行对应业务步骤
            .replace("{{domain_tasks}}", task_lines or "(本段未命中 ART 任务码)") # 调用 replace：执行对应业务步骤
            .replace("{{para_id}}", str(para_id)) # 调用 str：转换为字符串
            .replace("{{page_no}}", str(page_no)) # 调用 str：转换为字符串
            .replace("{{paragraph_text}}", text)) # 调用 replace：执行对应业务步骤

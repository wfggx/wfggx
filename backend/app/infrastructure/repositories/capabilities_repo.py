"""能力扩展仓储门面（facade）。

历史单文件 840 行，已按领域拆分为 5 个聚焦模块：
- doc_attrs_repo     文档属性 / 画像标签
- translation_repo   译文管理
- term_repo          术语 / 本体 / 确认冻结 / 抽取采纳
- term_extraction_repo 术语定向抽取任务
- graph_repo         全要素语义网（图构建委托 graph_builder）

本文件仅做符号重导出，对外函数签名与导入路径保持不变，确保零回归。
新代码建议直接导入对应领域模块。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from app.infrastructure.repositories.doc_attrs_repo import (  # 引入 app.infrastructure.repositories.doc_attrs_repo：提供本模块所需的基础能力
    get_attributes, patch_attributes, # 按业务契约完成当前步骤处理
)
from app.infrastructure.repositories.translation_repo import (  # 引入 app.infrastructure.repositories.translation_repo：提供本模块所需的基础能力
    list_translations, upsert_translation, update_translation, get_translation, compare_segments, # 按业务契约完成当前步骤处理
)
from app.infrastructure.repositories.term_repo import (  # 引入 app.infrastructure.repositories.term_repo：提供本模块所需的基础能力
    list_terms, create_term, link_term_ontology, list_ontology_nodes, # 按业务契约完成当前步骤处理
    ensure_ontology_node_for_term, update_term, confirm_term, adopt_results_to_terms, # 按业务契约完成当前步骤处理
)
from app.infrastructure.repositories.term_extraction_repo import (  # 引入 app.infrastructure.repositories.term_extraction_repo：提供本模块所需的基础能力
    create_term_job, set_term_job_extraction_id, get_term_job_extraction_id, # 按业务契约完成当前步骤处理
    finish_term_job, get_term_job, list_term_results, # 按业务契约完成当前步骤处理
)
from app.infrastructure.repositories.graph_repo import (  # 引入 app.infrastructure.repositories.graph_repo：提供本模块所需的基础能力
    graph_data, graph_subgraph, graph_neighbor, graph_documents, # 按业务契约完成当前步骤处理
)

__all__ = [ # 设定 __all__：保存当前步骤处理结果
    "get_attributes", "patch_attributes", # 按业务契约完成当前步骤处理
    "list_translations", "upsert_translation", "update_translation", "get_translation", "compare_segments", # 按业务契约完成当前步骤处理
    "list_terms", "create_term", "link_term_ontology", "list_ontology_nodes", # 按业务契约完成当前步骤处理
    "ensure_ontology_node_for_term", "update_term", "confirm_term", "adopt_results_to_terms", # 按业务契约完成当前步骤处理
    "create_term_job", "set_term_job_extraction_id", "get_term_job_extraction_id", # 按业务契约完成当前步骤处理
    "finish_term_job", "get_term_job", "list_term_results", # 按业务契约完成当前步骤处理
    "graph_data", "graph_subgraph", "graph_neighbor", "graph_documents", # 按业务契约完成当前步骤处理
]

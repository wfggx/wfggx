"""全要素语义网仓储：全图构建 / 子图裁剪 / 单点邻居。

图构建逻辑（节点/边装配）委托给 graph_builder，本模块只负责查询裁剪与组装入口。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 解析规定条目关联实例与本体编号
from collections import Counter, defaultdict, deque  # 邻接索引与子图遍历，O(N+E) 裁剪支撑大规模实例
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.domain.services import bilingual_dict_service as bds  # M43：全系统中英双语字典与图谱标签
from app.infrastructure.repositories import graph_builder as gb  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力


def _build_domain_set(db: Session, domain: str | None) -> set[int] | None:  # 定义 _build_domain_set：领域来源
    """按领域组过滤时，返回可见 instance_id 集合（None = 不过滤）。"""
    if not domain:  # 条件判定：领域来源，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT DISTINCT instance_id FROM instance_domain WHERE domain_group=:d"), {"d": domain} # 传入或设定 对应字段：领域来源
    ).all()  # 执行调用：).all()
    return {r[0] for r in rows} # 返回当前计算或渲染结果


def _apply_focus(nodes: dict[str, dict], edges: list[dict], focus: str,  # 按观察口径裁剪语义网
                 max_instances: int = 10000, max_ontology: int = 1200,  # M40：覆盖全量实例，避免 1000 硬截断
                 max_tasks: int = 120, max_terms: int = 120) -> tuple[dict[str, dict], list[dict]]:
    """按真实边做一层邻域裁剪，只减少展示范围，不新增或伪造任何节点与边。

    M40 性能修复：旧版对每个任务/术语节点全量扫描 edges（O(N×E)），
    在 6600 实例 / 11708 边规模下耗时约 19 秒；改为一次构建无向邻接表 O(E)，
    再用集合交集判定邻域，整体降至 O(N+E)。
    """
    if focus == "full":  # 全量语义网：保持原始行为
        return nodes, edges  # 直接返回
    adj: dict[str, set[str]] = defaultdict(set)  # 无向邻接表：节点键 → 相邻节点键
    for e in edges:  # 一次遍历构建邻接索引
        s, t = e.get("source"), e.get("target")  # 读取两端
        if isinstance(s, str) and isinstance(t, str):  # 仅处理字符串节点键
            adj[s].add(t)  # 正向邻接
            adj[t].add(s)  # 反向邻接
    keep: set[str] = set()  # 允许展示的节点键
    if focus == "instance":  # 实例聚焦：按真实实例全集（受 max_instances 上限约束）
        inst_keys = sorted(k for k in nodes if k.startswith("i:"))  # 稳定排序实例节点
        keep.update(inst_keys[:max_instances])  # 应用实例上限
    seed = keep.copy()  # 保存种子集合
    onodes: set[str] = set()  # 与种子直接相连的本体节点
    for k in seed:  # 遍历种子节点
        onodes.update(n for n in adj.get(k, ()) if n.startswith("o:"))  # 收集本体锚点
    onode_set = set(sorted(onodes)[:max_ontology])  # 稳定截断并转为集合
    keep.update(onode_set)  # 纳入本体锚点
    if focus in ("instance", "ontology"):  # 实例聚焦/本体骨架带一层任务节点
        tkeys = [k for k, n in nodes.items()  # 任务节点
                 if n.get("kind") == "task" and (adj.get(k, set()) & onode_set)]  # 集合交集判定邻域
        keep.update(sorted(tkeys)[:max_tasks])  # 任务节点限流
    if focus in ("instance", "term"):  # 术语锚点仅保留与有效本体直接相连的术语
        term_keys = [k for k, n in nodes.items()  # 术语节点
                     if n.get("kind") == "term" and (adj.get(k, set()) & onode_set)]  # 集合交集判定邻域
        keep.update(sorted(term_keys)[:max_terms])  # 术语节点限流
    # M42：保留与可见实例直接相连的规定级条目及其来源文档节点
    if focus == "instance":  # 仅实例聚焦口径联动规定
        for k, n in nodes.items():  # 遍历节点
            if n.get("kind") == "statement" and any(f"i:{iid}" in keep for iid in n.get("instanceIds", [])):
                keep.add(k)  # 保留规定节点
        for k, n in nodes.items():  # 遍历文档节点
            if n.get("kind") == "document" and any(  # 被保留规定引用
                e.get("source", "").startswith("s:") and e.get("target") == k and e["source"] in keep
                for e in edges
            ):
                keep.add(k)  # 保留来源文档节点
    kept_edges = [e for e in edges if e.get("source") in keep and e.get("target") in keep]  # 只保留两端可见的真实边
    return {k: v for k, v in nodes.items() if k in keep}, kept_edges  # 返回聚焦后的子图


def _statement_graph_data(db: Session, *, max_clearance: int,  # 规定级知识网络
                          document_id: int | None, keyword: str | None,
                          grade: str | None, limit: int) -> dict:
    """构建"条令→规定→实例→本体"规定级语义子图，全部节点与边来自真实库。"""
    lim = max(1, min(int(limit), 2000))  # 限制单次展示规模
    where = ["s.deleted_at IS NULL", "d.classification<=:mc"]  # 密级与软删过滤
    params: dict[str, Any] = {"mc": max_clearance, "lim": lim}  # 查询参数
    if document_id:  # 文档范围
        where.append("s.document_id=:did"); params["did"] = document_id  # 绑定文档
    if keyword:  # 关键词检索规定原文与五槽
        where.append("(LOWER(s.statement_text) LIKE :kw OR LOWER(COALESCE(s.rule,'')) LIKE :kw "
                     "OR LOWER(COALESCE(s.subject,'')) LIKE :kw OR LOWER(COALESCE(s.task,'')) LIKE :kw)")
        params["kw"] = f"%{keyword.strip().lower()}%"  # 绑定关键词
    if grade:  # 分级筛选
        where.append("s.grade=:gr"); params["gr"] = str(grade).strip().upper()  # 绑定分级
    st_rows = db.execute(text(  # 查询真实规定条目
        "SELECT s.* FROM doctrine_statement s LEFT JOIN document d ON d.id=s.document_id "
        f"WHERE {' AND '.join(where)} ORDER BY CASE s.grade WHEN 'A' THEN 0 WHEN 'B' THEN 1 ELSE 2 END, "
        "s.document_id, s.page_no, s.id LIMIT :lim"
    ), params).mappings().all()  # 取得规定条目
    allowed = {f"s:{r['id']}" for r in st_rows}  # 已载入规定节点键
    st_ids = {int(r["id"]) for r in st_rows}  # 已载入规定编号
    rel_rows = []  # 规定间关系
    if st_ids:  # 存在规定
        marks = ",".join(f":r{i}" for i in range(len(st_ids)))  # 参数占位
        rparams = {f"r{i}": x for i, x in enumerate(st_ids)}  # 绑定参数
        rel_rows = db.execute(text(  # 只取两端均已载入的关系
            f"SELECT source_id,target_id,relation_code,confidence,source_ref FROM statement_relation "
            f"WHERE source_id IN ({marks}) AND target_id IN ({marks})"
        ), rparams).mappings().all()  # 取得关系
    inst_ids: set[int] = set()  # 关联实例编号
    onto_ids: set[int] = set()  # 关联本体编号
    doc_ids: set[int] = set()  # 关联文档编号
    for r in st_rows:  # 汇总关联编号
        if r["document_id"]:  # 文档
            doc_ids.add(int(r["document_id"]))  # 收录
        for key, target in (("instance_ids_json", inst_ids), ("ontology_node_ids_json", onto_ids)):  # 两类锚点
            try:  # 容错解析
                for x in json.loads(r[key] or "[]"):  # 逐编号
                    target.add(int(x))  # 收录
            except (TypeError, ValueError):  # 非法 JSON
                continue  # 跳过
    nodes: dict[str, dict] = {}  # 节点集合
    edges: list[dict] = []  # 边集合
    if doc_ids:  # 加载文档节点
        dmarks = ",".join(f":d{i}" for i in range(len(doc_ids)))  # 占位符
        drows = db.execute(text(f"SELECT id,title,doc_no FROM document WHERE id IN ({dmarks})"),  # 查询文档
                           {f"d{i}": x for i, x in enumerate(doc_ids)}).mappings().all()  # 取得文档
        gb.add_document_nodes(nodes, drows)  # 装配文档节点
    if onto_ids:  # 加载本体节点
        omarks = ",".join(f":o{i}" for i in range(len(onto_ids)))  # 占位符
        orows = db.execute(text(f"SELECT * FROM ontology_node WHERE id IN ({omarks})"),  # 查询本体
                           {f"o{i}": x for i, x in enumerate(onto_ids)}).mappings().all()  # 取得本体
        gb.add_ontology_nodes(nodes, orows)  # 装配本体节点
    if inst_ids:  # 加载关联实例节点
        imarks = ",".join(f":i{i}" for i in range(len(inst_ids)))  # 占位符
        irows = db.execute(text(  # 查询实例与文档归属
            f"SELECT i.*, ond.data_group AS data_group, ond.semantic_role AS semantic_role "
            f"FROM instance i LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "
            f"WHERE i.id IN ({imarks}) AND i.deleted_at IS NULL AND i.classification<=:mc"
        ), {**{f"i{i}": x for i, x in enumerate(inst_ids)}, "mc": max_clearance}).mappings().all()  # 取得实例
        gb.add_instance_nodes(nodes, irows, inst_ids)  # 装配实例节点
    gb.add_statement_nodes(nodes, edges, [dict(r) for r in st_rows], visible_inst=inst_ids)  # 装配规定节点
    gb.add_statement_relation_edges(edges, [dict(r) for r in rel_rows], allowed)  # 装配规定间关系
    uniq = gb.dedupe_edges(edges)  # 去重边
    counts = Counter(n["kind"] for n in nodes.values())  # 分类统计
    payload = {"nodes": list(nodes.values()), "edges": uniq,  # 返回子图
            "domains": [], "focus": "statement",  # 观察口径
            "fullStats": {"statements": counts.get("statement", 0), "instances": counts.get("instance", 0),  # 全量规模
                          "ontologyNodes": counts.get("ontology", 0), "documents": counts.get("document", 0),
                          "terms": 0, "domainTasks": 0, "edges": len(uniq)},  # 边数
            "stats": {"statements": counts.get("statement", 0), "instances": counts.get("instance", 0),  # 当前规模
                      "ontologyNodes": counts.get("ontology", 0), "documents": counts.get("document", 0),
                      "terms": 0, "domainTasks": 0, "edges": len(uniq)},  # 边数
            "clipping": {"documentId": document_id, "keyword": keyword, "grade": grade, "focus": "statement"}}  # 裁剪口径
    return bds.decorate_graph(payload, bds.dictionary(db))  # M43：补齐节点与边的中英双语字段


def graph_data(db: Session, *, max_clearance: int, domain: str | None, view_code: str | None,  # 定义 graph_data：最高密级权限、DoDAF 视图码、领域来源
               layer: str | None, keyword: str | None, max_nodes: int,  # 处理本体层级
               task_code: str | None = None, max_tasks: int = 120,  # 设定 ART 任务码：ART 任务码
               include_weak: bool = False, document_id: int | None = None,  # 文档范围过滤
               focus: str = "instance", statement_limit: int = 400) -> dict: # 观察口径：instance/ontology/term/statement/full
    """返回全要素语义网：本体 + 任务 + 实例 + 术语 + 规定级条目，按业务领域边界裁剪。"""
    # M42 规定级口径：只加载真实规定条目及其挂接的实例/本体/文档/条目间关系，
    # 避免把 6600 个词汇级实例与 1488 条规定混在一张图里导致不可读。
    if focus == "statement":  # 规定级知识网络
        return _statement_graph_data(db, max_clearance=max_clearance,  # 委托规定级子图构建
                                     document_id=document_id, keyword=keyword,  # 文档与关键词过滤
                                     grade=layer, limit=statement_limit)  # 分级过滤与上限
    domain_ids = _build_domain_set(db, domain)  # 设定 domain_ids：领域来源
    nodes: dict[str, dict] = {} # 接口入参 nodes，由调用方按契约传入
    edges: list[dict] = [] # 接口入参 edges，由调用方按契约传入

    # 0) 任务领域本体节点（ART 任务清单）
    task_where, task_params = ["1=1"], {}
    if task_code:  # 条件判定：ART 任务码，命中后进入对应处理分支
        task_where.append("t.task_code LIKE :tc"); task_params["tc"] = f"{task_code}%"  # 接收ART 任务码入参，供本步骤按该维度处理
    if layer:  # 条件判定：本体层级，命中后进入对应处理分支
        task_where.append("t.level=:lv"); task_params["lv"] = int(layer[1:]) if layer.startswith("L") and layer[1:].isdigit() else -1 # 传入或设定 对应字段：本体层级
    if keyword:  # 条件判定：keyword:，命中后进入对应处理分支
        task_where.append("(t.title_zh LIKE :kw OR t.title_en LIKE :kw)"); task_params["kw"] = f"%{keyword}%" # 调用 append：追加条目到集合
    task_rows = db.execute(text( # 调用 text：执行对应业务步骤
        f"SELECT t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,t.semantic_roles_json,"  # 处理ART 任务码
        f"onl.id AS node_id FROM domain_ontology_task t " # 按业务契约完成当前步骤处理
        f"LEFT JOIN ontology_node onl ON onl.code='ART-'||t.task_code "  # 设定 本体节点表、编码：ART 任务码
        f"WHERE {' AND '.join(task_where)} ORDER BY t.level,t.task_code LIMIT :lim"  # 处理ART 任务码
    ), {**task_params, "lim": min(max(1, max_tasks), 500)}).mappings().all() # 调用 all：执行对应业务步骤
    task_ids = gb.add_task_nodes(nodes, task_rows) # 调用 add_task_nodes：执行对应业务步骤
    gb.add_task_hierarchy_edges(edges, task_rows, task_ids) # 调用 add_task_hierarchy_edges：执行对应业务步骤

    # 1) 本体节点 + 本体边（含实现状态）
    gb.add_ontology_nodes(nodes, db.execute(text("SELECT * FROM ontology_node")).mappings().all())
    oedges = db.execute( # 调用 execute：执行数据库语句
        text("SELECT source_id,target_id,relation_code,impl_status FROM ontology_edge "  # 处理本体边表、实现状态、关系起点、关系终点
             "WHERE relation_code NOT IN ('TASK_SUBTASK','TASK_FOUNDATION')") # 调用 IN：执行对应业务步骤
    ).mappings().all() # 调用 all：执行对应业务步骤
    gb.add_ontology_edges(edges, oedges) # 调用 add_ontology_edges：执行对应业务步骤

    # 1.1) 任务 → 基础本体映射边（必须在本体节点加载后构造）
    if task_ids:
        tmap = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT n.code,e.source_id,e.target_id FROM ontology_edge e "  # 处理本体边表、关系起点、关系终点、编码
            "JOIN ontology_node n ON n.id=e.source_id WHERE e.relation_code='TASK_FOUNDATION'"  # 设定 本体节点表：关系起点
        )).all() # 调用 all：执行对应业务步骤
        gb.add_task_foundation_edges(edges, tmap, task_ids, nodes) # 调用 add_task_foundation_edges：执行对应业务步骤

    # 2) 知识实例节点（密级过滤 + 领域/视图/关键词裁剪）
    where = ["i.classification <= :mc", "i.deleted_at IS NULL",  # 密级与软删过滤
             "(d.deleted_at IS NULL OR d.id IS NULL)"]  # 已删除文档的实例不进入实时语义网
    params: dict[str, Any] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if view_code:  # 条件判定：DoDAF 视图码，命中后进入对应处理分支
        where.append("i.id IN (SELECT instance_id FROM instance_view WHERE view_code=:vc)")  # 设定 DoDAF 视图码：DoDAF 视图码
        params["vc"] = view_code  # 设定 请求参数：DoDAF 视图码
    if document_id:  # 条件判定：文档归属，命中后进入对应处理分支
        where.append("i.version_id IN (SELECT id FROM document_version WHERE document_id=:did)")  # 设定 文档版本表、文档归属：文档版本表、文档归属
        params["did"] = document_id  # 设定 请求参数：文档归属
    if layer:  # 条件判定：本体层级，命中后进入对应处理分支
        where.append("i.layer=:ly"); params["ly"] = layer  # 设定 本体层级：请求参数、本体层级
    if keyword:  # 条件判定：keyword:，命中后进入对应处理分支
        where.append("i.label LIKE :kw"); params["kw"] = f"%{keyword}%"  # 设定 请求参数、中文字段标签映射：请求参数、中文字段标签映射
    if task_code:  # 条件判定：ART 任务码，命中后进入对应处理分支
        where.append("i.id IN (SELECT instance_id FROM instance_task WHERE task_code LIKE :tc)")  # 执行调用：ART 任务码
        params["tc"] = f"{task_code}%"  # 设定 请求参数：ART 任务码
    # 按文档均衡抽样：默认限流时每份条令都有代表实例进入语义网，
    # 避免新导入文档因实例编号靠后被 ORDER BY id LIMIT 截断而“看不见”。
    inst_rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT * FROM ("  # 子查询按文档编号轮转
            f"SELECT i.*, dv.document_id AS document_id, d.title AS document_title, "  # 处理文档归属、标题
            f"dv.version_no AS version_no, ond.data_group AS data_group, "  # 处理版本与 DM2 数据组
            f"ond.semantic_role AS semantic_role, "  # 处理语义角色
            "ROW_NUMBER() OVER (PARTITION BY dv.document_id ORDER BY i.id) AS doc_rn "  # 文档内行号，供均衡轮转
            f"FROM instance i "  # 处理语义角色与知识实例
            f"LEFT JOIN document_version dv ON dv.id=i.version_id "  # 设定 文档版本表：版本归属
            f"LEFT JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
            f"LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "  # 关联本体锚点取得真实数据组
            f"WHERE {' AND '.join(where)}"  # 调用 join：执行对应业务步骤
            ") t ORDER BY doc_rn, id LIMIT :lim"  # 逐文档轮转取实例，保证新文档即时可见
        ),
        {**params, "lim": max_nodes},  # 处理请求参数
    ).mappings().all() # 调用 all：执行对应业务步骤
    visible_inst = {r["id"] for r in inst_rows} # 设定 visible_inst：保存当前步骤处理结果
    if domain_ids is not None:  # 条件判定：domain_ids is not None:，命中后进入对应处理分支
        visible_inst &= domain_ids # 传入 visible_inst & 参数
    gb.add_instance_nodes(nodes, inst_rows, visible_inst) # 调用 add_instance_nodes：执行对应业务步骤

    # 3~4.1) 实例相关边
    gb.add_instance_edges(db, edges, nodes, visible_inst, include_weak=include_weak)

    # 5) 术语节点 + realizes 边
    term_rows = db.execute(
        text("SELECT t.id, t.canonical, t.domain, l.ontology_node_id "  # 处理本体节点锚点、领域来源
             "FROM term_ontology_link l JOIN term t ON t.id=l.term_id "  # 设定 术语与本体节点关联表、运行术语库：术语与本体节点关联表、运行术语库
             "WHERE t.deleted_at IS NULL")  # 处理软删除时间
    ).all()  # 执行调用：).all()
    gb.add_term_nodes(nodes, edges, term_rows) # 调用 add_term_nodes：执行对应业务步骤

    # 领域视图清单（供裁剪）：M44 归一 L1 单数别名并去重，避免重复英文按钮
    domains = sorted({bds.canonical_group(r[0]) for r in db.execute(
        text("SELECT DISTINCT domain_group FROM instance_domain WHERE domain_group IS NOT NULL " # 调用 text：执行对应业务步骤
             "ORDER BY domain_group") # 按业务契约完成当前步骤处理
    ).all() if r[0]}) # 调用 all：执行对应业务步骤

    # 4.3) 规定级条目节点：把真实条令规定挂接到当前可见实例，形成"规定→实例→本体"链路
    if visible_inst and focus in ("instance", "full"):  # 实例口径下联动规定级知识
        imarks = ",".join(f":vi{n}" for n, _ in enumerate(visible_inst))  # 可见实例占位
        vparams = {f"vi{n}": iid for n, iid in enumerate(visible_inst)}  # 绑定可见实例
        vparams["st_lim"] = max(1, min(int(statement_limit), 1000))  # 语义网默认规定展示上限
        vparams["mc"] = max_clearance  # 密级过滤
        st_rows = db.execute(text(  # 仅取关联当前可见实例的真实规定条目
            "SELECT s.* FROM doctrine_statement s LEFT JOIN document d ON d.id=s.document_id "
            "WHERE s.deleted_at IS NULL AND d.classification<=:mc AND EXISTS ("
            f"SELECT 1 FROM json_each(s.instance_ids_json) WHERE value IN ({imarks})) "
            "ORDER BY CASE s.grade WHEN 'A' THEN 0 WHEN 'B' THEN 1 ELSE 2 END, s.id LIMIT :st_lim"
        ), vparams).mappings().all()  # 取得规定条目
        doc_ids = {int(r["document_id"]) for r in st_rows if r["document_id"]}  # 关联文档编号
        if doc_ids:  # 加载文档节点
            dmarks = ",".join(f":sd{n}" for n in range(len(doc_ids)))  # 占位符
            drows = db.execute(text(f"SELECT id,title,doc_no FROM document WHERE id IN ({dmarks})"),  # 查询文档
                               {f"sd{n}": x for n, x in enumerate(doc_ids)}).mappings().all()  # 取得文档
            gb.add_document_nodes(nodes, drows)  # 装配文档节点
        gb.add_statement_nodes(nodes, edges, [dict(r) for r in st_rows], visible_inst=visible_inst)  # 装配规定节点

    uniq = gb.dedupe_edges(edges) # 调用 dedupe_edges：执行对应业务步骤
    full_stats = {  # 裁剪前真实规模，供用户判断是否需要切换全量
        "ontologyNodes": sum(1 for n in nodes.values() if n["kind"] == "ontology"),  # 本体节点总数
        "domainTasks": sum(1 for n in nodes.values() if n["kind"] == "task"),  # 领域任务总数
        "instances": sum(1 for n in nodes.values() if n["kind"] == "instance"),  # 实例总数
        "terms": sum(1 for n in nodes.values() if n["kind"] == "term"),  # 术语总数
        "statements": sum(1 for n in nodes.values() if n["kind"] == "statement"),  # 规定级条目数
        "documents": sum(1 for n in nodes.values() if n["kind"] == "document"),  # 条令文档数
        "edges": len(uniq),  # 关系边总数
    }  # 结束统计
    if focus in ("instance", "ontology", "term"):  # 按口径做真实邻域裁剪
        nodes, uniq = _apply_focus(nodes, uniq, focus)  # 返回可读聚焦子图
    payload = { # 返回当前计算或渲染结果
        "nodes": list(nodes.values()), "edges": uniq, "domains": domains,  # 处理领域来源集合
        "focus": focus,  # 当前观察口径
        "fullStats": full_stats,  # 裁剪前全量规模
        "stats": { # 映射 stats → {，用于筛选与中文展示
            "ontologyNodes": sum(1 for n in nodes.values() if n["kind"] == "ontology"), # 映射 ontologyNodes → sum(1 for n in nodes.values() if n["kind"] == "ontology")，用于筛选与中文展示
            "domainTasks": sum(1 for n in nodes.values() if n["kind"] == "task"), # 映射 domainTasks → sum(1 for n in nodes.values() if n["kind"] == "task")，用于筛选与中文展示
            "instances": sum(1 for n in nodes.values() if n["kind"] == "instance"), # 映射 instances → sum(1 for n in nodes.values() if n["kind"] == "instance")，用于筛选与中文展示
            "terms": sum(1 for n in nodes.values() if n["kind"] == "term"), # 映射 terms → sum(1 for n in nodes.values() if n["kind"] == "term")，用于筛选与中文展示
            "statements": sum(1 for n in nodes.values() if n["kind"] == "statement"),  # 规定级条目数
            "documents": sum(1 for n in nodes.values() if n["kind"] == "document"),  # 来源文档数
            "edges": len(uniq), # 映射 edges → len(uniq)，用于筛选与中文展示
        },
        "clipping": {"domain": domain, "viewCode": view_code, "layer": layer,  # 处理DoDAF 视图码、领域来源、本体层级
                     "keyword": keyword, "taskCode": task_code, "focus": focus},  # 处理ART 任务码与观察口径
    }
    return bds.decorate_graph(payload, bds.dictionary(db))  # M43：补齐节点与边的中英双语字段


def graph_documents(db: Session, *, max_clearance: int) -> list[dict]:  # 定义 graph_documents：最高密级权限
    """图谱中出现的条令/文档清单（含各自实例数），供前端按文档筛选。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT d.id AS document_id, d.title AS document_title, "  # 处理文档归属、标题
            "COUNT(i.id) AS instance_count " # 调用 COUNT：执行对应业务步骤
            "FROM instance i "  # 处理知识实例
            "JOIN document_version dv ON dv.id=i.version_id "  # 设定 文档版本表：版本归属
            "JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
            "WHERE i.deleted_at IS NULL AND i.classification <= :mc "  # 设定 密级、软删除时间：密级、软删除时间
            "AND d.deleted_at IS NULL "  # 处理软删除时间
            "GROUP BY d.id, d.title ORDER BY instance_count DESC, d.id"  # 处理标题
        ),
        {"mc": max_clearance},  # 处理最高密级权限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [ # 返回当前计算或渲染结果
        {"documentId": r["document_id"], "documentTitle": r["document_title"],  # 处理文档归属、文档标识
         "instanceCount": r["instance_count"]} # 映射 instanceCount → r["instance_count"]，用于筛选与中文展示
        for r in rows  # 遍历处理：r in rows，逐项执行下方逻辑
    ]


def graph_subgraph(db: Session, *, node_key: str, hops: int, # 调用 graph_subgraph：执行对应业务步骤
                   relations: list[str] | None, max_clearance: int,  # 处理最高密级权限
                   max_nodes: int = 600, max_tasks: int = 500) -> dict: # 接口入参 max_nodes，由调用方按契约传入
    """按起点、跳数和链路类型裁剪子图，用于图谱多样式展示。"""
    # M42：N 跳链路基于全量真实图构建，避免内部 max_nodes=600 把远端节点提前裁掉
    data = graph_data(db, max_clearance=max_clearance, domain=None, view_code=None,  # 设定 data：最高密级权限、DoDAF 视图码、领域来源
                      layer=None, keyword=None, max_nodes=max(max_nodes, 10000),  # 全量实例参与链路裁剪
                      task_code=None, max_tasks=max_tasks, focus="full")  # 设定 ART 任务码：ART 任务码
    nodes = {n["id"]: n for n in data["nodes"]} # 设定 nodes：保存当前步骤处理结果
    if node_key not in nodes:  # 条件判定：node_key not in nodes:，命中后进入对应处理分支
        return {"nodes": [], "edges": [], "root": node_key, "hops": hops, # 返回当前计算或渲染结果
                "relations": relations or [], "stats": {"nodes": 0, "edges": 0},  # 空子图统计
                "dictionary": data.get("dictionary", {})}  # M43：空态仍保留双语字典
    allowed = set(relations or []) # 调用 set：设定字段值
    adj: dict[str, list[tuple[str, dict]]] = {} # 接口入参 adj，由调用方按契约传入
    for e in data["edges"]:  # 遍历处理：e in data["edges"]:，逐项执行下方逻辑
        if allowed and e["type"] not in allowed and e["relation"] not in allowed:  # 条件判定：关系，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        adj.setdefault(e["source"], []).append((e["target"], e)) # 调用 append：追加条目到集合
        adj.setdefault(e["target"], []).append((e["source"], e)) # 调用 append：追加条目到集合
    seen_nodes = {node_key} # 设定 seen_nodes：保存当前步骤处理结果
    seen_edges: set[tuple] = set() # 接口入参 seen_edges，由调用方按契约传入
    queue = deque([(node_key, 0)]) # 调用 deque：执行对应业务步骤
    while queue:  # 遍历处理：e queue:，逐项执行下方逻辑
        cur, depth = queue.popleft() # 调用 popleft：执行对应业务步骤
        if depth >= hops:  # 条件判定：depth >= hops:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for nxt, e in adj.get(cur, []):  # 遍历处理：nxt, e in adj.get(cur, []):，逐项执行下方逻辑
            sig = (e["source"], e["target"], e["relation"], e["type"])  # 设定 sig：关系
            if sig in seen_edges:  # 条件判定：sig in seen_edges:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            seen_edges.add(sig) # 调用 add：执行对应业务步骤
            seen_nodes.add(nxt) # 调用 add：执行对应业务步骤
            if nxt not in nodes:  # 条件判定：nxt not in nodes:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            if depth + 1 < hops:  # 条件判定：depth + 1 < hops:，命中后进入对应处理分支
                queue.append((nxt, depth + 1)) # 调用 append：追加条目到集合
    return { # 返回当前计算或渲染结果
        "nodes": [nodes[k] for k in nodes if k in seen_nodes], # 映射 nodes → [nodes[k] for k in nodes if k in seen_nodes]，用于筛选与中文展示
        "edges": [e for e in data["edges"] # 映射 edges → [e for e in data["edges"]，用于筛选与中文展示
                  if (e["source"], e["target"], e["relation"], e["type"]) in seen_edges],  # 条件判定：关系，命中后进入对应处理分支
        "root": node_key, "hops": hops, "relations": relations or [], # 映射 root → node_key, "hops": hops, "relations": relations or []，用于筛选与中文展示
        "stats": {"nodes": len(seen_nodes), "edges": len(seen_edges)}, # 映射 stats → {"nodes": len(seen_nodes), "edges": len(seen_edges)}，用于筛选与中文展示
        "dictionary": data.get("dictionary", {}),  # M43：沿用双语字典供前端渲染
    }


def graph_neighbor(db: Session, kind: str, ref_id: int, max_clearance: int) -> dict:  # 定义 graph_neighbor：最高密级权限
    """单点邻居：返回节点详情 + 一跳邻居 + 证据链。"""
    prefixes = {"ontology": "o", "instance": "i", "term": "t", "task": "task",  # 设定 prefixes：知识实例、运行术语库、任务要素
                "statement": "s", "document": "d"}  # M42：规定级条目与来源文档节点
    p = prefixes.get(kind, kind[0]) # 调用 get：按键读取字段值
    node_key = f"{p}:{ref_id}" # 设定 node_key：保存当前步骤处理结果
    detail: dict = {"kind": kind, "refId": ref_id} # 接口入参 detail，由调用方按契约传入

    if kind == "task":  # 条件判定：任务要素，命中后进入对应处理分支
        neighbor_ids = gb.task_neighbors(db, ref_id, detail) # 调用 task_neighbors：执行对应业务步骤
    elif kind == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
        neighbor_ids = gb.instance_neighbors(db, ref_id, max_clearance, detail)  # 设定 neighbor_ids：最高密级权限
    elif kind == "term":  # 条件判定：运行术语库，命中后进入对应处理分支
        neighbor_ids = gb.term_neighbors(db, ref_id, detail) # 调用 term_neighbors：执行对应业务步骤
    elif kind == "statement":  # M42：规定级条目邻居
        neighbor_ids = gb.statement_neighbors(db, ref_id, max_clearance, detail)  # 规定详情与一跳邻居
    else:  # 兜底分支：上述条件均未命中时执行
        neighbor_ids = gb.ontology_neighbors(db, ref_id, max_clearance, detail)  # 设定 neighbor_ids：最高密级权限

    detail["neighborIds"] = neighbor_ids # 传入或设定 对应字段：按业务契约赋值
    detail["nodeKey"] = node_key # 传入或设定 对应字段：按业务契约赋值
    dic = bds.dictionary(db)  # M43：双语字典
    detail["displayLabel"] = bds.bilingual_node_label(  # 中英并列节点标签
        detail.get("label"), detail.get("labelEn"), detail.get("dataGroup"), dic)  # 标签与分组
    detail["dataGroupZh"] = bds.data_group_label(detail.get("dataGroup"), dic)["zh"]  # 中文数据组
    detail["kindZh"] = bds.KIND_ZH.get(kind, kind)  # 中文节点类型
    return detail # 返回当前计算或渲染结果

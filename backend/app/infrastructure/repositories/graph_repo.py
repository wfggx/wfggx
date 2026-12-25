"""全要素语义网仓储：全图构建 / 子图裁剪 / 单点邻居。

图构建逻辑（节点/边装配）委托给 graph_builder，本模块只负责查询裁剪与组装入口。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from collections import defaultdict, deque  # 邻接索引与子图遍历，O(N+E) 裁剪支撑大规模实例
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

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
    kept_edges = [e for e in edges if e.get("source") in keep and e.get("target") in keep]  # 只保留两端可见的真实边
    return {k: v for k, v in nodes.items() if k in keep}, kept_edges  # 返回聚焦后的子图


def graph_data(db: Session, *, max_clearance: int, domain: str | None, view_code: str | None,  # 定义 graph_data：最高密级权限、DoDAF 视图码、领域来源
               layer: str | None, keyword: str | None, max_nodes: int,  # 处理本体层级
               task_code: str | None = None, max_tasks: int = 120,  # 设定 ART 任务码：ART 任务码
               include_weak: bool = False, document_id: int | None = None,  # 文档范围过滤
               focus: str = "instance") -> dict: # 观察口径：instance/ontology/term/full
    """返回全要素语义网：基础本体 + 任务领域本体 + 知识实例 + 术语，按业务领域边界裁剪。"""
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

    # 领域视图清单（供裁剪）
    domains = [r[0] for r in db.execute(
        text("SELECT DISTINCT domain_group FROM instance_domain WHERE domain_group IS NOT NULL " # 调用 text：执行对应业务步骤
             "ORDER BY domain_group") # 按业务契约完成当前步骤处理
    ).all()] # 调用 all：执行对应业务步骤

    uniq = gb.dedupe_edges(edges) # 调用 dedupe_edges：执行对应业务步骤
    full_stats = {  # 裁剪前真实规模，供用户判断是否需要切换全量
        "ontologyNodes": sum(1 for n in nodes.values() if n["kind"] == "ontology"),  # 本体节点总数
        "domainTasks": sum(1 for n in nodes.values() if n["kind"] == "task"),  # 领域任务总数
        "instances": sum(1 for n in nodes.values() if n["kind"] == "instance"),  # 实例总数
        "terms": sum(1 for n in nodes.values() if n["kind"] == "term"),  # 术语总数
        "edges": len(uniq),  # 关系边总数
    }  # 结束统计
    if focus in ("instance", "ontology", "term"):  # 按口径做真实邻域裁剪
        nodes, uniq = _apply_focus(nodes, uniq, focus)  # 返回可读聚焦子图
    return { # 返回当前计算或渲染结果
        "nodes": list(nodes.values()), "edges": uniq, "domains": domains,  # 处理领域来源集合
        "focus": focus,  # 当前观察口径
        "fullStats": full_stats,  # 裁剪前全量规模
        "stats": { # 映射 stats → {，用于筛选与中文展示
            "ontologyNodes": sum(1 for n in nodes.values() if n["kind"] == "ontology"), # 映射 ontologyNodes → sum(1 for n in nodes.values() if n["kind"] == "ontology")，用于筛选与中文展示
            "domainTasks": sum(1 for n in nodes.values() if n["kind"] == "task"), # 映射 domainTasks → sum(1 for n in nodes.values() if n["kind"] == "task")，用于筛选与中文展示
            "instances": sum(1 for n in nodes.values() if n["kind"] == "instance"), # 映射 instances → sum(1 for n in nodes.values() if n["kind"] == "instance")，用于筛选与中文展示
            "terms": sum(1 for n in nodes.values() if n["kind"] == "term"), # 映射 terms → sum(1 for n in nodes.values() if n["kind"] == "term")，用于筛选与中文展示
            "edges": len(uniq), # 映射 edges → len(uniq)，用于筛选与中文展示
        },
        "clipping": {"domain": domain, "viewCode": view_code, "layer": layer,  # 处理DoDAF 视图码、领域来源、本体层级
                     "keyword": keyword, "taskCode": task_code, "focus": focus},  # 处理ART 任务码与观察口径
    }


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
    data = graph_data(db, max_clearance=max_clearance, domain=None, view_code=None,  # 设定 data：最高密级权限、DoDAF 视图码、领域来源
                      layer=None, keyword=None, max_nodes=max_nodes,  # 设定 本体层级：本体层级
                      task_code=None, max_tasks=max_tasks)  # 设定 ART 任务码：ART 任务码
    nodes = {n["id"]: n for n in data["nodes"]} # 设定 nodes：保存当前步骤处理结果
    if node_key not in nodes:  # 条件判定：node_key not in nodes:，命中后进入对应处理分支
        return {"nodes": [], "edges": [], "root": node_key, "hops": hops, # 返回当前计算或渲染结果
                "relations": relations or [], "stats": {"nodes": 0, "edges": 0}} # 映射 relations → relations or [], "stats": {"nodes": 0, "edges": 0}，用于筛选与中文展示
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
    }


def graph_neighbor(db: Session, kind: str, ref_id: int, max_clearance: int) -> dict:  # 定义 graph_neighbor：最高密级权限
    """单点邻居：返回节点详情 + 一跳邻居 + 证据链。"""
    prefixes = {"ontology": "o", "instance": "i", "term": "t", "task": "task"}  # 设定 prefixes：知识实例、运行术语库、任务要素
    p = prefixes.get(kind, kind[0]) # 调用 get：按键读取字段值
    node_key = f"{p}:{ref_id}" # 设定 node_key：保存当前步骤处理结果
    detail: dict = {"kind": kind, "refId": ref_id} # 接口入参 detail，由调用方按契约传入

    if kind == "task":  # 条件判定：任务要素，命中后进入对应处理分支
        neighbor_ids = gb.task_neighbors(db, ref_id, detail) # 调用 task_neighbors：执行对应业务步骤
    elif kind == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
        neighbor_ids = gb.instance_neighbors(db, ref_id, max_clearance, detail)  # 设定 neighbor_ids：最高密级权限
    elif kind == "term":  # 条件判定：运行术语库，命中后进入对应处理分支
        neighbor_ids = gb.term_neighbors(db, ref_id, detail) # 调用 term_neighbors：执行对应业务步骤
    else:  # 兜底分支：上述条件均未命中时执行
        neighbor_ids = gb.ontology_neighbors(db, ref_id, max_clearance, detail)  # 设定 neighbor_ids：最高密级权限

    detail["neighborIds"] = neighbor_ids # 传入或设定 对应字段：按业务契约赋值
    detail["nodeKey"] = node_key # 传入或设定 对应字段：按业务契约赋值
    return detail # 返回当前计算或渲染结果

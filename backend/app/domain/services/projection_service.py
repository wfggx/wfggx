"""严格视图投影服务：按 52 视图的要素定义（mode/entityTypes/relCodes/cap）投影知识实例。

展现形式（mode 11 类）：
- stats    AV-1  统计卡
- table    AV-2  集成字典表
- radial   E-07 中心辐射
- chain    关系链
- network  关系网络
- layer    分层
- step     步骤序列
- org      组织树
- semantic 语义网
- lineage  谱系
- gap      三件套（无数据原因/需补源/跳转）
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from collections import Counter  # 引入 collections：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.infrastructure.repositories import view_edit_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.domain.services import instance_relation_service as rel_svc  # 真实实例关系服务
from app.domain.services import real_projection  # 真实数据投影构建器
from app.domain.services import view_presentation as vp  # 引入 app.domain.services：视图投影服务
from app.domain.services.projection_renderers import _apply_edits  # 人工修订叠加层


def _get_view(db: Session, code: str) -> dict | None:  # 定义 _get_view：编码
    row = db.execute(text("SELECT * FROM dodaf_view WHERE code=:c"), {"c": code}).mappings().first()  # 设定 row：编码
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def _get_display(db: Session, code: str) -> dict:  # 定义 _get_display：编码
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT config_json FROM view_display_config WHERE view_code=:c"), {"c": code}  # 设定 DoDAF 视图码：编码
    ).first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return {} # 返回当前计算或渲染结果
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return json.loads(row[0]) # 调用 loads：解析 JSON 文本为对象
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return {} # 返回当前计算或渲染结果


def _instances_for_view(db: Session, code: str, max_clearance: int, cap: int,  # 定义 _instances_for_view：最高密级权限、编码
                        domain: str | None = None, data_type: str | None = None,  # 设定 领域来源：领域来源
                        link: str | None = None) -> list[dict]: # 接口入参 link，由调用方按契约传入
    where = ["iv.view_code=:c", "i.classification <= :mc", "i.deleted_at IS NULL"]  # 设定 where：密级、软删除时间、DoDAF 视图码
    params: dict = {"c": code, "mc": max_clearance, "cap": cap}  # 设定 请求参数：最高密级权限、编码
    if domain:  # 条件判定：领域来源，命中后进入对应处理分支
        where.append("EXISTS (SELECT 1 FROM instance_domain d WHERE d.instance_id=i.id " # 调用 EXISTS：执行对应业务步骤
                     "AND d.domain_group=:dm)") # 传入或设定 对应字段：按业务契约赋值
        params["dm"] = domain  # 设定 请求参数：领域来源
    if data_type:  # 条件判定：data_type:，命中后进入对应处理分支
        if data_type.startswith("SR-"):  # 条件判定：data_type.startswith("SR-"):，命中后进入对应处理分支
            where.append("ond.semantic_role=:dt")  # 设定 语义角色码：语义角色码
        else:  # 兜底分支：上述条件均未命中时执行
            where.append("i.layer=:dt")  # 设定 本体层级：本体层级
        params["dt"] = data_type  # 设定 请求参数：请求参数
    if link:  # 条件判定：link:，命中后进入对应处理分支
        where.append("EXISTS (SELECT 1 FROM instance_node_link il " # 调用 EXISTS：执行对应业务步骤
                     "JOIN ontology_edge e ON e.source_id=il.ontology_node_id "  # 设定 本体边表、关系起点：本体节点锚点
                     "OR e.target_id=il.ontology_node_id "  # 设定 关系终点：本体节点锚点
                     "WHERE il.instance_id=i.id AND e.relation_code=:lk)") # 传入或设定 对应字段：按业务契约赋值
        params["lk"] = link  # 设定 请求参数：请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT i.id, i.label, i.label_en, i.ontology_node_id, i.layer, "  # 处理本体节点锚点、英文标签、本体层级、中文字段标签映射
            "ond.semantic_role AS semantic_role, i.classification, i.lifecycle_state, i.confidence, "  # 处理密级、语义角色码、置信度
            "i.source_channel, ond.label_zh AS node_label, ond.data_group AS node_group "  # 处理抽取通道、DM2 数据组、中文标签
            "FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "  # 设定 知识实例：知识实例
            "LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "  # 设定 本体节点表：本体节点锚点
            f"WHERE {' AND '.join(where)} ORDER BY i.id LIMIT :cap" # 调用 join：执行对应业务步骤
        ),
        params,  # 处理请求参数
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def facets(db: Session, max_clearance: int) -> dict:  # 定义 facets：最高密级权限
    """视图选择维度：领域 / 类型 / 链路。"""
    from app.domain.services import bilingual_dict_service as bds  # M44：延迟导入归一别名
    domains = sorted({bds.canonical_group(r[0]) for r in db.execute(text(  # 设定 领域来源集合：领域来源集合
        "SELECT DISTINCT d.domain_group FROM instance_domain d " # 按业务契约完成当前步骤处理
        "JOIN instance i ON i.id=d.instance_id WHERE i.classification<=:mc "  # 设定 知识实例：密级
        "AND d.domain_group IS NOT NULL ORDER BY d.domain_group"), {"mc": max_clearance}).all() if r[0]})  # 处理最高密级权限
    types = [r[0] for r in db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT DISTINCT ond.semantic_role FROM instance i "  # 处理语义角色码、知识实例
        "JOIN ontology_node ond ON ond.id=i.ontology_node_id "  # 设定 本体节点表：本体节点锚点
        "WHERE i.classification<=:mc AND ond.semantic_role IS NOT NULL "  # 设定 密级：语义角色码
        "ORDER BY ond.semantic_role"), {"mc": max_clearance}).all()]  # 处理语义角色码、最高密级权限
    links = [r[0] for r in db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT DISTINCT e.relation_code FROM ontology_edge e "  # 处理本体边表
        "JOIN instance_node_link il ON il.ontology_node_id=e.source_id "  # 设定 本体节点锚点：关系起点
        "OR il.ontology_node_id=e.target_id "  # 设定 本体节点锚点：关系终点
        "JOIN instance i ON i.id=il.instance_id WHERE i.classification<=:mc "  # 设定 知识实例：密级
        "ORDER BY e.relation_code"), {"mc": max_clearance}).all()]  # 处理最高密级权限
    return {"domains": domains, "types": types, "links": links}  # 返回领域来源集合，作为本步骤输出


def projection(db: Session, code: str, max_clearance: int,  # 定义 projection：最高密级权限、编码
               domain: str | None = None, data_type: str | None = None,  # 设定 领域来源：领域来源
               link: str | None = None) -> dict: # 接口入参 link，由调用方按契约传入
    view = _get_view(db, code)  # 设定 视图：编码
    if not view:  # 条件判定：视图，命中后进入对应处理分支
        raise NotFoundError("视图不存在")  # 抛出异常：NotFoundError("视图不存在")，中止当前流程并向上层传播
    display = _get_display(db, code)  # 设定 display：编码
    mode = display.get("mode") or view.get("mode") or "table"  # 设定 mode：视图
    kind = view.get("kind") or "table"  # 设定 kind：视图
    # 视图配置中的 cap（40/50/60）仅为旧版展示密度上限，不能截断真实实例反馈
    cap = max(int(view.get("cap") or 60), 10000)  # 保证视图投影展示全部真实实例

    # 标准展示形式（依据 DoDAF 2.02 官方 View type 映射），覆盖旧的 mode 字段
    presentation = vp.presentation_of(code)
    is_gap = view.get("coverage") == "gap" or kind == "gap"  # 设定 is_gap：视图

    base = { # 设定 base：保存当前步骤处理结果
        "viewCode": code,  # 处理编码
        "mode": mode, # 映射 mode → mode，用于筛选与中文展示
        "kind": kind, # 映射 kind → kind，用于筛选与中文展示
        "presentation": presentation, # 映射 presentation → presentation，用于筛选与中文展示
        "presentationLabel": vp.PRESENTATION_LABEL.get(presentation, presentation), # 映射 presentationLabel → vp.PRESENTATION_LABEL.get(presentation, presentation)，用于筛选与中文展示
        "presentationBasis": vp.PRESENTATION_BASIS.get(presentation, ""), # 映射 presentationBasis → vp.PRESENTATION_BASIS.get(presentation, "")，用于筛选与中文展示
        "nameZh": view.get("name_zh"),  # 处理视图
        "nameEn": view.get("name_en"),  # 处理视图
        "definition": view.get("definition"),  # 处理权威定义、视图
        "questionZh": view.get("question_zh"),  # 处理视图
        "coverage": view.get("coverage"),  # 处理视图
        "coverageLabel": view.get("coverage_label"),  # 处理视图
        "display": { # 映射 display → {，用于筛选与中文展示
            "entityTypes": display.get("entityTypes", []), # 映射 entityTypes → display.get("entityTypes", [])，用于筛选与中文展示
            "relCodes": display.get("relCodes", []), # 映射 relCodes → display.get("relCodes", [])，用于筛选与中文展示
            "mode": mode, # 映射 mode → mode，用于筛选与中文展示
        },
    }

    instances = _instances_for_view(db, code, max_clearance, cap, domain, data_type, link)  # 设定 instances：最高密级权限、领域来源、编码
    task_dim = _task_dimension(db, instances) # 调用 _task_dimension：执行对应业务步骤
    # 按关系码放宽配额，避免每码 8 条截断导致 52 视图只露出极少数真实关系
    # 无筛选时视图归属已限定两端，无需再传 6600 个实例编号构造超长 IN 子句
    clipped_ids = [int(i["id"]) for i in instances] if (domain or data_type or link) else None
    rels = rel_svc.relations_for_view(db, code, max_clearance,  # 查询该视图真实实例关系
                                      clipped_ids,  # 仅在筛选时进一步收紧实例范围
                                      limit=20000, per_code=3000)  # 全量展示真实关系，按码轮转防单一码淹没
    # 视图真实关系总数与列表口径一致，展示条数另行标注，避免"计数与图形不一致"
    total_rels = int(db.execute(text(  # 统计视图内两端均归属的真实关系总数
        "SELECT COUNT(DISTINCT r.id) FROM instance_relation r "  # 真实关系表
        "JOIN instance_view iv1 ON iv1.instance_id=r.source_id AND iv1.view_code=:c "  # 源端视图归属
        "JOIN instance_view iv2 ON iv2.instance_id=r.target_id AND iv2.view_code=:c"  # 目标端视图归属
    ), {"c": code}).scalar_one())  # 取得真实总数
    total_instances = int(db.execute(text(  # 统计视图真实实例总数（不受展示密度限制）
        "SELECT COUNT(DISTINCT iv.instance_id) FROM instance_view iv "  # 视图归属表
        "JOIN instance i ON i.id=iv.instance_id "  # 关联有效实例
        "WHERE iv.view_code=:c AND i.classification<=:mc AND i.deleted_at IS NULL"  # 视图与密级过滤
    ), {"c": code, "mc": max_clearance}).scalar_one())  # 取得真实总数
    base["taskDimension"] = task_dim # 传入或设定 对应字段：按业务契约赋值
    base["clipping"] = {"domain": domain, "type": data_type, "link": link} # 传入或设定 对应字段：领域来源
    base["instanceCount"] = total_instances  # 视图真实实例总数，与列表口径统一
    base["displayedInstanceCount"] = len(instances)  # 当前投影实际展示的实例数
    base["relationCount"] = total_rels  # 视图真实关系总数，与列表口径统一
    base["displayedRelationCount"] = len(rels)  # 当前投影实际展示的真实关系数
    base["dataSource"] = "real"  # 明确标记真实数据，不再提供演示数据
    gap_notice = {  # 缺口三件套，所有视图都可展示
        "whyGap": view.get("why_gap") or "",  # 无数据原因
        "needSource": view.get("need_source") or "",  # 需补数据源
        "related": view.get("related") or "",  # 关联视图
    }  # 组装缺口说明

    # 缺口视图：不生成演示数据，明确返回空态与缺口三件套
    if is_gap:
        base.update({"data": None, "gapNotice": gap_notice,  # 空数据 + 缺口说明
                     "emptyReason": "该视图在当前条令语料中为数据缺口，未生成演示数据"})  # 空态原因
        return base  # 返回当前计算或渲染结果

    # 按 DoDAF 标准形式分发真实数据；无真实数据时返回明确空态
    data = real_projection.build(db, code, presentation, instances, task_dim, max_clearance, rels=rels)  # 真实投影
    if data is None:  # 无映射实例或可追溯关系
        base.update({"data": None, "gapNotice": gap_notice,  # 空数据 + 缺口说明
                     "emptyReason": "当前真实库中该视图无映射实例或可追溯关系，未生成演示数据"})  # 空态原因
        return base  # 返回空态投影
    if isinstance(data, dict) and isinstance(data.get("links"), list):  # 图类投影按实际渲染边数标注展示口径
        base["displayedRelationCount"] = len(data["links"])  # 避免展示口径与图中边数不一致
    base["data"] = data  # 传入真实投影数据
    edits = view_edit_repo.load(db, code)  # 设定 edits：编码
    if isinstance(base.get("data"), dict):  # 条件判定：isinstance(base.get("data"), dict):，命中后进入对应处理分支
        base["data"] = _apply_edits(base["data"], edits) # 调用 _apply_edits：执行对应业务步骤
    base["edits"] = edits # 传入 base["edits"] 参数
    base["editable"] = True # 传入或设定 对应字段：按业务契约赋值
    return base # 返回当前计算或渲染结果


def _task_dimension(db: Session, instances: list[dict]) -> dict: # 调用 _task_dimension：执行对应业务步骤
    """52 视图的任务维度：实例挂接的 ART 任务 + 期望七要素 + 任务层级。"""
    if not instances:  # 条件判定：not instances:，命中后进入对应处理分支
        return {"taskCodes": [], "tasks": [], "coveredInstances": 0, # 返回当前计算或渲染结果
                "taskCoverage": 0.0, "expectedRoles": [], "taskNodes": [], "taskLinks": []} # 映射 taskCoverage → 0.0, "expectedRoles": [], "taskNodes": [], "taskLinks": []，用于筛选与中文展示
    ids = [int(i["id"]) for i in instances] # 调用 int：转换为整数
    marks = ",".join(f":i{n}" for n in range(len(ids))) # 调用 len：获取集合长度
    params = {f"i{n}": v for n, v in enumerate(ids)}  # 设定 请求参数：请求参数
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        f"SELECT it.instance_id,t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,"  # 处理ART 任务码
        f"t.semantic_roles_json FROM instance_task it " # 按业务契约完成当前步骤处理
        f"JOIN domain_ontology_task t ON t.task_code=it.task_code "  # 接收ART 任务码入参，供本步骤按该维度处理
        f"WHERE it.instance_id IN ({marks}) ORDER BY t.level,t.task_code"  # 处理ART 任务码
    ), params).mappings().all()  # 执行调用：请求参数
    tasks: dict[str, dict] = {} # 接口入参 tasks，由调用方按契约传入
    codes_by_instance: dict[int, list[str]] = {} # 接口入参 codes_by_instance，由调用方按契约传入
    expected: list[str] = [] # 接口入参 expected，由调用方按契约传入
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        code = d["task_code"]  # 设定 编码：ART 任务码
        codes_by_instance.setdefault(int(d["instance_id"]), []).append(code)  # 执行调用：编码
        if code not in tasks:  # 条件判定：编码，命中后进入对应处理分支
            try:  # 进入异常保护块，捕获下游依赖或数据异常
                roles = json.loads(d.get("semantic_roles_json") or "[]") # 调用 get：按键读取字段值
            except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                roles = [] # 设定 roles：保存当前步骤处理结果
            tasks[code] = {  # 设定 编码：编码
                "code": code, "parentCode": d.get("parent_code"), "level": d["level"],  # 处理编码
                "label": d["title_zh"] or d["title_en"], "labelEn": d["title_en"],  # 处理英文标签、中文字段标签映射
                "expectedRoles": roles, "instanceIds": [], # 映射 expectedRoles → roles, "instanceIds": []，用于筛选与中文展示
            }
            for role in roles:  # 遍历处理：角色，逐项执行下方逻辑
                if role not in expected:  # 条件判定：角色，命中后进入对应处理分支
                    expected.append(role)  # 执行调用：角色
        tasks[code]["instanceIds"].append(int(d["instance_id"]))  # 执行调用：编码
    task_nodes = [{ # 设定 task_nodes：保存当前步骤处理结果
        "id": f"task:{code}", "label": v["label"], "kind": "task",  # 处理中文字段标签映射、编码、任务要素
        "layer": f"L{v['level']}", "group": "Task", "expectedRoles": v["expectedRoles"],  # 处理本体层级
    } for code, v in tasks.items()]  # 处理数据条目、编码
    task_links = [{ # 设定 task_links：保存当前步骤处理结果
        "source": f"task:{v['parentCode']}", "target": f"task:{code}", "relation": "subtask_of"  # 处理关系、编码、任务要素
    } for code, v in tasks.items() if v.get("parentCode") and v["parentCode"] in tasks]  # 处理数据条目、编码
    covered = len(codes_by_instance) # 调用 len：获取集合长度
    return { # 返回当前计算或渲染结果
        "taskCodes": list(tasks.keys()), # 映射 taskCodes → list(tasks.keys())，用于筛选与中文展示
        "tasks": list(tasks.values()), # 映射 tasks → list(tasks.values())，用于筛选与中文展示
        "coveredInstances": covered, # 映射 coveredInstances → covered，用于筛选与中文展示
        "taskCoverage": round(covered / max(1, len(instances)), 3), # 映射 taskCoverage → round(covered / max(1, len(instances)), 3)，用于筛选与中文展示
        "expectedRoles": expected, # 映射 expectedRoles → expected，用于筛选与中文展示
        "taskNodes": task_nodes, # 映射 taskNodes → task_nodes，用于筛选与中文展示
        "taskLinks": task_links, # 映射 taskLinks → task_links，用于筛选与中文展示
    }


def _stats_projection(db: Session, max_clearance: int, instances: list[dict]) -> dict:  # 定义 _stats_projection：最高密级权限
    """AV-1：实体类型分布 / 关系类型频次 / 七要素覆盖度。"""
    layer_counter = Counter(i.get("layer") or "未分层" for i in instances)  # 设定 layer_counter：本体层级
    group_counter = Counter( # 调用 Counter：执行对应业务步骤
        i.get("node_group") or i.get("data_group") or "未分类" for i in instances  # 处理DM2 数据组
    )
    role_counter = Counter(i.get("semantic_role") or "未标注" for i in instances)  # 设定 role_counter：语义角色码
    edge_total = db.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()  # 设定 edge_total：本体边表
    rel_freq = [{"code": r[0], "count": r[1]} for r in db.execute(  # 设定 rel_freq：编码
        text("SELECT relation_code, COUNT(*) c FROM ontology_edge GROUP BY relation_code ORDER BY c DESC LIMIT 12")  # 执行调用：本体边表
    ).all()] # 调用 all：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "cards": [ # 映射 cards → [，用于筛选与中文展示
            {"label": "知识实例", "value": len(instances)},  # 处理中文字段标签映射
            {"label": "本体关系边", "value": edge_total},  # 处理中文字段标签映射
            {"label": "L1 领域节点", "value": db.execute(  # 处理中文字段标签映射
                text("SELECT COUNT(*) FROM ontology_node WHERE layer='L1'")).scalar_one()},  # 设定 本体节点表、本体层级：本体节点表、本体层级
        ],
        "entityTypeDistribution": [{"name": k, "value": v} for k, v in group_counter.most_common()],  # 处理名称
        "layerDistribution": [{"name": k, "value": v} for k, v in layer_counter.most_common()],  # 处理名称
        "relationFrequency": rel_freq, # 映射 relationFrequency → rel_freq，用于筛选与中文展示
        "semanticRoleCoverage": [{"role": k, "count": v} for k, v in sorted(role_counter.items())],  # 处理数据条目、角色
    }


# 渲染函数 _table_projection / _instance_task_map / _node_of /
# _graph_projection / _semantic_projection / _lineage_projection
# 已抽离到 projection_renderers，本模块顶部直接导入。

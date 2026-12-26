"""语义网图构建纯函数：节点/边装配与单点邻居查询。

只依赖 db 与入参，无跨函数状态；供 graph_repo 调用，便于单测与复用。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from collections import defaultdict  # 按关系码分组轮转，保证每类真实关系都能呈现
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _json_loads(value: Any, default: Any) -> Any: # 调用 _json_loads：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return json.loads(value or "[]") # 调用 loads：解析 JSON 文本为对象
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return default # 返回当前计算或渲染结果


# ---------------- 节点装配 ----------------

def add_task_nodes(nodes: dict[str, dict], task_rows: list) -> dict[str, int]: # 调用 add_task_nodes：执行对应业务步骤
    task_ids: dict[str, int] = {} # 接口入参 task_ids，由调用方按契约传入
    for r in task_rows:  # 遍历处理：r in task_rows:，逐项执行下方逻辑
        key = f"task:{r['task_code']}"  # 设定 key：ART 任务码、任务要素
        if r.get("node_id"):  # 条件判定：r.get("node_id"):，命中后进入对应处理分支
            task_ids[r["task_code"]] = int(r["node_id"])  # 设定 ART 任务码：ART 任务码
        nodes[key] = { # 传入 nodes[key] 参数
            "id": key, "kind": "task", "refId": int(r["node_id"] or 0),  # 处理任务要素
            "label": r["title_zh"] or r["title_en"], "labelEn": r["title_en"],  # 处理英文标签、中文字段标签映射
            "taskCode": r["task_code"], "parentCode": r["parent_code"],  # 处理ART 任务码
            "layer": f"L{r['level']}", "dataGroup": "Task",  # 处理DM2 数据组、本体层级
            "semanticRoles": _json_loads(r.get("semantic_roles_json"), []), # 映射 semanticRoles → _json_loads(r.get("semantic_roles_json"), [])，用于筛选与中文展示
        }
    return task_ids # 返回当前计算或渲染结果


def add_task_hierarchy_edges(edges: list[dict], task_rows: list, task_ids: dict[str, int]) -> None: # 调用 add_task_hierarchy_edges：执行对应业务步骤
    for code, parent in [(r["task_code"], r["parent_code"]) for r in task_rows]:  # 遍历处理：ART 任务码、编码，逐项执行下方逻辑
        if parent and parent in task_ids:  # 条件判定：parent and parent in task_ids:，命中后进入对应处理分支
            edges.append({ # 调用 append：追加条目到集合
                "source": f"task:{parent}", "target": f"task:{code}",  # 处理编码、任务要素
                "relation": "subtask_of", "type": "task_hierarchy",  # 处理关系
            })


def add_ontology_nodes(nodes: dict[str, dict], onodes: list) -> None: # 调用 add_ontology_nodes：执行对应业务步骤
    for r in onodes:  # 遍历处理：r in onodes:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        key = f"o:{d['id']}" # 设定 key：保存当前步骤处理结果
        if key in nodes:  # 条件判定：key in nodes:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        nodes[key] = { # 传入 nodes[key] 参数
            "id": key, "kind": "ontology", "refId": d["id"], # 映射 id → key, "kind": "ontology", "refId": d["id"]，用于筛选与中文展示
            "label": d.get("label_zh") or d.get("code") or "", "labelEn": d.get("label_en"),  # 处理中文标签、英文标签、中文字段标签映射、编码
            "layer": d["layer"], "dataGroup": d.get("data_group"),  # 处理DM2 数据组、本体层级
            "semanticRole": d.get("semantic_role"), "frozen": bool(d.get("frozen")),  # 处理语义角色码、冻结不可编辑
        }


def add_ontology_edges(edges: list[dict], oedges: list) -> None: # 调用 add_ontology_edges：执行对应业务步骤
    for e in oedges:  # 遍历处理：e in oedges:，逐项执行下方逻辑
        edges.append({ # 调用 append：追加条目到集合
            "source": f"o:{e['source_id']}", "target": f"o:{e['target_id']}",  # 处理关系起点、关系终点
            "relation": e["relation_code"], "type": "ontology",  # 处理关系
            "implStatus": e["impl_status"],  # 处理实现状态
        })


def add_task_foundation_edges(edges: list[dict], tmap: list, # 调用 add_task_foundation_edges：执行对应业务步骤
                              task_ids: dict[str, int], nodes: dict[str, dict]) -> None: # 字段 task_ids，定义数据结构契约
    for r in tmap:  # 遍历处理：r in tmap:，逐项执行下方逻辑
        src_code = (r[0] or "").replace("ART-", "") # 调用 replace：执行对应业务步骤
        if src_code in task_ids and f"o:{r[2]}" in nodes:  # 条件判定：src_code in task_ids and f"o:{r[2]}" in nodes，命中后进入对应处理分支
            edges.append({ # 调用 append：追加条目到集合
                "source": f"task:{src_code}", "target": f"o:{r[2]}",  # 处理任务要素
                "relation": "maps_to_foundation", "type": "task_foundation",  # 处理关系
            })


def add_instance_nodes(nodes: dict[str, dict], inst_rows: list, visible_inst: set[int]) -> None: # 调用 add_instance_nodes：执行对应业务步骤
    for r in inst_rows:  # 遍历处理：r in inst_rows:，逐项执行下方逻辑
        if r["id"] not in visible_inst:  # 条件判定：r["id"] not in visible_inst:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        d = dict(r) # 调用 dict：执行对应业务步骤
        key = f"i:{d['id']}" # 设定 key：保存当前步骤处理结果
        nodes[key] = { # 传入 nodes[key] 参数
            "id": key, "kind": "instance", "refId": d["id"], "label": d["label"],  # 处理知识实例、中文字段标签映射
            "labelEn": d.get("label_en"),  # M43：保留英文原名，与中文主名并列展示
            "layer": d.get("layer"), "sourceChannel": d["source_channel"],  # 处理抽取通道、本体层级
            "dataGroup": d.get("data_group"), "semanticRole": d.get("semantic_role"),  # 真实 DM2 数据组与七要素语义角色
            "confidence": d.get("confidence"), "lifecycleState": d.get("lifecycle_state"),  # 处理置信度
            "classification": d["classification"], "ontologyNodeId": d.get("ontology_node_id"),  # 处理本体节点锚点、密级
            "documentId": d.get("document_id"), "documentTitle": d.get("document_title"),  # 处理文档归属、文档标识
            "versionNo": d.get("version_no"), # 映射 versionNo → d.get("version_no")，用于筛选与中文展示
        }


def add_instance_edges(db: Session, edges: list[dict], nodes: dict[str, dict], # 调用 add_instance_edges：执行对应业务步骤
                       visible_inst: set[int], *, include_weak: bool = False,  # 是否展开全量真实关系
                       max_instance_edges: int = 20000) -> None:  # M42：证据门控后关系规模可控，默认全量呈现
    # 3) 实例 → 本体节点挂载边
    for r in db.execute(text("SELECT instance_id, ontology_node_id FROM instance_node_link")).all():
        iid, nid = r[0], r[1] # 传入 iid, nid 参数
        if iid in visible_inst and f"o:{nid}" in nodes:  # 条件判定：iid in visible_inst and f"o:{nid}" in nodes:，命中后进入对应处理分支
            edges.append({ # 调用 append：追加条目到集合
                "source": f"i:{iid}", "target": f"o:{nid}", # 映射 source → f"i:{iid}", "target": f"o:{nid}，用于筛选与中文展示
                "relation": "belongs_to", "type": "instance_ontology",  # 处理关系
            })
    # 4) 主本体归属边
    for key, n in list(nodes.items()):
        if n.get("kind") == "instance" and n.get("ontologyNodeId"):  # 条件判定：知识实例，命中后进入对应处理分支
            tk = f"o:{n['ontologyNodeId']}" # 设定 tk：保存当前步骤处理结果
            if tk in nodes:  # 条件判定：tk in nodes:，命中后进入对应处理分支
                edges.append({ # 调用 append：追加条目到集合
                    "source": key, "target": tk, # 映射 source → key, "target": tk，用于筛选与中文展示
                    "relation": "instance_of", "type": "instance_ontology",  # 处理关系
                })
    # 4.1) 实例 → 任务领域本体节点边
    for r in db.execute(text("SELECT instance_id,task_code FROM instance_task")).all():
        iid, code = r[0], r[1]  # 设定 编码：编码
        if iid in visible_inst and f"task:{code}" in nodes:  # 条件判定：编码、任务要素，命中后进入对应处理分支
            edges.append({ # 调用 append：追加条目到集合
                "source": f"i:{iid}", "target": f"task:{code}",  # 处理编码、任务要素
                "relation": "instance_of_task", "type": "instance_task",  # 处理关系
            })
    # 4.2) 实例 ↔ 实例 真实语义边（CO_OCCUR 同段共现 + DM2 R01~R37 本体派生）
    # M40 修复：旧版按 CO_PARAGRAPH/SAME_TASK 过滤，而真实关系表中根本没有这两个码，
    # 导致语义网默认一条实例间关系都不显示。现按真实关系码分组轮转抽样，
    # 默认保证每类关系都呈现；include_weak=True 时展开全部真实关系。
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        buckets: dict[str, list[dict]] = defaultdict(list)  # 按真实关系码分组
        for r in db.execute(text(  # 遍历处理真实实例关系
            "SELECT source_id,target_id,relation_code,confidence FROM instance_relation"  # 关系字段
        )).all():  # 执行查询
            sid, tid, rel, conf = r[0], r[1], r[2], r[3]  # 读取单条关系
            if sid in visible_inst and tid in visible_inst:  # 两端均在可见实例集合
                buckets[str(rel)].append({  # 记录真实关系边
                    "source": f"i:{sid}", "target": f"i:{tid}",  # 端点节点编号
                    "relation": str(rel), "type": "instance_instance",  # 真实关系码与类型
                    "confidence": conf,  # 真实置信度
                })
        if include_weak:  # 展开模式：展示全部真实关系
            for bucket in buckets.values():  # 遍历各关系码
                edges.extend(bucket)  # 全量追加
        else:  # 默认模式：按关系码轮转，保证 36 类关系均 visible
            codes = sorted(buckets)  # 稳定排序关系码
            max_round = max((len(buckets[c]) for c in codes), default=0)  # 最大桶深度
            picked = 0  # 已选真实实例边计数
            for round_no in range(max_round):  # 逐轮抽样
                for code in codes:  # 遍历每类关系码
                    bucket = buckets[code]  # 当前关系码的关系列表
                    if round_no < len(bucket):  # 尚有未选关系
                        edges.append(bucket[round_no])  # 追加真实关系
                        picked += 1  # 累计实例边
                        if picked >= max_instance_edges:  # 达到展示上限
                            break  # 达到展示上限
                if picked >= max_instance_edges:  # 达到展示上限
                    break  # 结束轮转
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        # 迁移未执行时降级：不阻断图谱
        pass


def add_term_nodes(nodes: dict[str, dict], edges: list[dict], term_rows: list) -> None: # 调用 add_term_nodes：执行对应业务步骤
    for tid, canonical, dom, nid in term_rows:  # 遍历处理：tid, canonical, dom, nid in term_rows:，逐项执行下方逻辑
        tkey = f"t:{tid}" # 设定 tkey：保存当前步骤处理结果
        nodes[tkey] = { # 传入 nodes[tkey] 参数
            "id": tkey, "kind": "term", "refId": tid, "label": canonical,  # 处理中文字段标签映射、运行术语库
            "domain": dom,  # 处理领域来源
        }
        if f"o:{nid}" in nodes:  # 条件判定：f"o:{nid}" in nodes:，命中后进入对应处理分支
            edges.append({ # 调用 append：追加条目到集合
                "source": tkey, "target": f"o:{nid}", # 映射 source → tkey, "target": f"o:{nid}，用于筛选与中文展示
                "relation": "realizes", "type": "term_ontology",  # 处理关系
            })


# ---------------- M42 规定级知识节点与链路 ----------------

def add_document_nodes(nodes: dict[str, dict], doc_rows: list) -> None:  # 文档来源节点
    """把条令文档作为语义网来源节点，形成"条令→规定→实例→本体"完整链路。"""
    for r in doc_rows:  # 遍历文档
        key = f"d:{r['id']}"  # 文档节点键
        nodes[key] = {  # 写入节点详情
            "id": key, "kind": "document", "refId": int(r["id"]),  # 节点键与引用编号
            "label": r.get("title") or r.get("doc_no") or "",  # 条令标题
            "docNo": r.get("doc_no"),  # 条令文号
        }  # 结束节点


def statement_summary(row) -> str:  # 规定摘要标签
    """生成图谱节点可读标签：优先主体+任务+规则，超长截断。"""
    parts = [row.get("subject"), row.get("task"), row.get("rule")]  # 五槽核心
    text = " · ".join(str(p).strip() for p in parts if p)  # 拼接非空槽位
    return (text or str(row.get("statement_text") or ""))[:90]  # 超长截断


def add_statement_nodes(nodes: dict[str, dict], edges: list[dict], rows: list,
                        visible_inst: set[int] | None = None) -> None:  # 规定级条目节点
    """加载规定级条令知识节点，并挂接其实例/本体/文档链路。"""
    for r in rows:  # 遍历规定条目
        d = dict(r)  # 字典化
        sid = int(d["id"])  # 条目编号
        key = f"s:{sid}"  # 节点键
        try:  # 容错解析实例集合
            iids = [int(x) for x in json.loads(d.get("instance_ids_json") or "[]")]  # 关联实例
        except (TypeError, ValueError):  # 非法 JSON
            iids = []  # 空集合兜底
        try:  # 容错解析本体集合
            oids = [int(x) for x in json.loads(d.get("ontology_node_ids_json") or "[]")]  # 关联本体
        except (TypeError, ValueError):  # 非法 JSON
            oids = []  # 空集合兜底
        if visible_inst is not None:  # 按可见实例收敛
            iids = [i for i in iids if i in visible_inst]  # 仅保留可见实例
            if not iids:  # 无可见实例关联的规定不加入当前子图
                continue  # 跳过
        nodes[key] = {  # 写入规定节点
            "id": key, "kind": "statement", "refId": sid,  # 节点键与引用编号
            "label": statement_summary(d), "labelEn": d.get("statement_text"),  # M43：摘要与英文原文并列
            "statementText": d.get("statement_text"),  # 原文证据
            "subject": d.get("subject"), "task": d.get("task"), "rule": d.get("rule"),  # 五核心槽
            "condition": d.get("condition"), "effect": d.get("effect"),  # 环境与效果
            "normativeStrength": d.get("normative_strength"), "polarity": d.get("polarity"),  # 强度与极性
            "grade": d.get("grade"), "confidence": d.get("confidence"),  # 分级与置信度
            "docNo": d.get("doc_no"), "pageNo": d.get("page_no"),  # 出处与页码
            "instanceIds": iids, "ontologyNodeIds": oids,  # 实例与本体挂接
        }  # 结束节点
        if d.get("document_id"):  # 文档节点存在
            edges.append({"source": key, "target": f"d:{d['document_id']}",  # 规定出自条令
                          "relation": "stated_in", "type": "statement_document"})  # 来源边
        for iid in iids[:8]:  # 限制单条规定的图谱扇出，保持可读
            edges.append({"source": key, "target": f"i:{iid}",  # 规定锚定知识实例
                          "relation": "statement_anchor", "type": "statement_instance"})  # 实例链路
        for oid in oids[:5]:  # 本体锚点
            if f"o:{oid}" in nodes:  # 仅连接已加载本体节点
                edges.append({"source": key, "target": f"o:{oid}",  # 规定锚定本体节点
                              "relation": "statement_ontology", "type": "statement_ontology"})  # 本体链路


def add_statement_relation_edges(edges: list[dict], rel_rows: list,
                                 allowed: set[str] | None = None) -> None:  # 规定间语义链路
    """在两端规定节点均可见时写入规定条目间真实关系。"""
    for r in rel_rows:  # 遍历关系
        src, tgt = f"s:{r['source_id']}", f"s:{r['target_id']}"  # 两端节点键
        if allowed is not None and (src not in allowed or tgt not in allowed):  # 端点过滤
            continue  # 跳过
        edges.append({"source": src, "target": tgt,  # 规定 → 规定
                      "relation": str(r["relation_code"]), "type": "statement_relation",  # 关系码
                      "confidence": r.get("confidence"), "sourceRef": r.get("source_ref")})  # 依据


def dedupe_edges(edges: list[dict]) -> list[dict]: # 调用 dedupe_edges：执行对应业务步骤
    seen, uniq = set(), [] # 调用 set：设定字段值
    for e in edges:  # 遍历处理：e in edges:，逐项执行下方逻辑
        sig = (e["source"], e["target"], e["relation"], e["type"])  # 设定 sig：关系
        if sig not in seen:  # 条件判定：sig not in seen:，命中后进入对应处理分支
            seen.add(sig); uniq.append(e) # 调用 append：追加条目到集合
    return uniq # 返回当前计算或渲染结果


# ---------------- 单点邻居 ----------------

def task_neighbors(db: Session, ref_id: int, detail: dict) -> list[str]: # 调用 task_neighbors：执行对应业务步骤
    row = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,t.semantic_roles_json,"  # 处理ART 任务码
        "t.foundation_group,t.source_doc,t.source_page " # 按业务契约完成当前步骤处理
        "FROM domain_ontology_task t JOIN ontology_node n ON n.code='ART-'||t.task_code "  # 设定 本体节点表、编码：ART 任务码
        "WHERE n.id=:id" # 传入 "WHERE n.id 参数
    ), {"id": ref_id}).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        row = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT task_code,parent_code,level,title_zh,title_en,semantic_roles_json,"  # 处理ART 任务码
            "foundation_group,source_doc,source_page FROM domain_ontology_task WHERE task_code=:c"  # 设定 ART 任务码：ART 任务码
        ), {"c": str(ref_id)}).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    code = d["task_code"]  # 设定 编码：ART 任务码
    detail.update({ # 调用 update：更新已有记录
        "label": d["title_zh"] or d["title_en"], "labelEn": d["title_en"],  # 处理英文标签、中文字段标签映射
        "taskCode": code, "parentCode": d.get("parent_code"), "level": d["level"],  # 处理编码
        "semanticRoles": _json_loads(d.get("semantic_roles_json"), []), # 映射 semanticRoles → _json_loads(d.get("semantic_roles_json"), [])，用于筛选与中文展示
        "foundationGroup": d.get("foundation_group"), # 映射 foundationGroup → d.get("foundation_group")，用于筛选与中文展示
        "sourceDoc": d.get("source_doc"), "sourcePage": d.get("source_page"), # 映射 sourceDoc → d.get("source_doc"), "sourcePage": d.get("source_page")，用于筛选与中文展示
    })
    nids: list[str] = [] # 接口入参 nids，由调用方按契约传入
    if d.get("parent_code"):  # 条件判定：d.get("parent_code"):，命中后进入对应处理分支
        nids.append(f"task:{d['parent_code']}")  # 执行调用：任务要素
    for r in db.execute(text(  # 遍历处理：r in db.execute(text(，逐项执行下方逻辑
        "SELECT task_code FROM domain_ontology_task WHERE parent_code=:c ORDER BY task_code"  # 接收ART 任务码入参，供本步骤按该维度处理
    ), {"c": code}).all():  # 处理编码
        nids.append(f"task:{r[0]}")  # 执行调用：任务要素
    for r in db.execute(text(  # 遍历处理：r in db.execute(text(，逐项执行下方逻辑
        "SELECT n.id FROM ontology_node n JOIN ontology_edge e ON e.target_id=n.id "  # 设定 本体节点表、本体边表：本体节点表、本体边表
        "WHERE e.source_id=:id AND e.relation_code='TASK_FOUNDATION'"  # 设定 关系起点：关系起点
    ), {"id": ref_id}).all(): # 调用 all：执行对应业务步骤
        nids.append(f"o:{r[0]}") # 调用 append：追加条目到集合
    for r in db.execute(text(  # 遍历处理：r in db.execute(text(，逐项执行下方逻辑
        "SELECT instance_id FROM instance_task WHERE task_code=:c"  # 设定 ART 任务码：ART 任务码
    ), {"c": code}).all():  # 处理编码
        nids.append(f"i:{r[0]}") # 调用 append：追加条目到集合
    return list(dict.fromkeys(nids)) # 调用 fromkeys：执行对应业务步骤


def instance_neighbors(db: Session, ref_id: int, max_clearance: int, detail: dict) -> list[str]:  # 定义 instance_neighbors：最高密级权限
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT i.*, ond.data_group AS data_group FROM instance i "
             "LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "
             "WHERE i.id=:id AND i.classification <= :mc"),  # 设定 知识实例：密级与数据组
        {"id": ref_id, "mc": max_clearance},  # 处理最高密级权限
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    detail.update({ # 调用 update：更新已有记录
        "label": d["label"], "labelEn": d.get("label_en"),  # M43：中英双语标签
        "dataGroup": d.get("data_group"), "layer": d.get("layer"),  # 处理本体层级、中文字段标签映射
        "sourceChannel": d["source_channel"], "confidence": d.get("confidence"),  # 处理抽取通道、置信度
        "lifecycleState": d.get("lifecycle_state"), # 映射 lifecycleState → d.get("lifecycle_state")，用于筛选与中文展示
    })
    neighbor_ids = [f"o:{r[0]}" for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": ref_id}  # 设定 本体节点锚点：本体节点锚点
    ).all()] # 调用 all：执行对应业务步骤
    detail["evidence"] = [dict(r) for r in db.execute(  # 设定 证据锚点：证据锚点
        text("SELECT e.quote, e.page_no, e.char_start, e.char_end, p.text AS para_text "  # 处理字符起始偏移、字符结束偏移
             "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "  # 设定 证据锚点：证据锚点
             "LEFT JOIN paragraph p ON p.id=e.paragraph_id WHERE ie.instance_id=:i " # 传入或设定 对应字段：按业务契约赋值
             "ORDER BY e.page_no LIMIT 20"), {"i": ref_id} # 按业务契约完成当前步骤处理
    ).mappings().all()] # 调用 all：执行对应业务步骤
    return neighbor_ids # 返回当前计算或渲染结果


def term_neighbors(db: Session, ref_id: int, detail: dict) -> list[str]: # 调用 term_neighbors：执行对应业务步骤
    row = db.execute(text("SELECT * FROM term WHERE id=:id"), {"id": ref_id}).mappings().first()  # 设定 row：运行术语库
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    detail.update({"label": d["canonical"], "definition": d.get("definition"), "domain": d.get("domain")})  # 执行调用：权威定义、领域来源、中文字段标签映射
    return [f"o:{r[0]}" for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"), {"t": ref_id}  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
    ).all()] # 调用 all：执行对应业务步骤


def ontology_neighbors(db: Session, ref_id: int, max_clearance: int, detail: dict) -> list[str]:  # 定义 ontology_neighbors：最高密级权限
    row = db.execute(text("SELECT * FROM ontology_node WHERE id=:id"), {"id": ref_id}).mappings().first()  # 设定 row：本体节点表
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    detail.update({ # 调用 update：更新已有记录
        "label": d.get("label_zh"), "labelEn": d.get("label_en"),  # 处理中文标签、英文标签、中文字段标签映射
        "layer": d["layer"], "dataGroup": d.get("data_group"),  # 处理DM2 数据组、本体层级
        "definition": d.get("definition"),  # 处理权威定义
    })
    nids: list[str] = [] # 接口入参 nids，由调用方按契约传入
    for r in db.execute(  # 遍历处理：r in db.execute(，逐项执行下方逻辑
        text("SELECT source_id,target_id FROM ontology_edge WHERE source_id=:id OR target_id=:id"),  # 设定 本体边表、关系起点：关系终点
        {"id": ref_id}, # 按业务契约完成当前步骤处理
    ).all(): # 调用 all：执行对应业务步骤
        nids.append(f"o:{r[1] if r[0] == ref_id else r[0]}") # 调用 append：追加条目到集合
    for r in db.execute(  # 遍历处理：r in db.execute(，逐项执行下方逻辑
        text("SELECT instance_id FROM instance_node_link WHERE ontology_node_id=:id"), {"id": ref_id}  # 设定 本体节点锚点：本体节点锚点
    ).all(): # 调用 all：执行对应业务步骤
        nids.append(f"i:{r[0]}") # 调用 append：追加条目到集合
    for r in db.execute(  # 遍历处理：r in db.execute(，逐项执行下方逻辑
        text("SELECT id FROM instance WHERE ontology_node_id=:id AND classification <= :mc"),  # 设定 本体节点锚点、知识实例：密级
        {"id": ref_id, "mc": max_clearance},  # 处理最高密级权限
    ).all(): # 调用 all：执行对应业务步骤
        nids.append(f"i:{r[0]}") # 调用 append：追加条目到集合
    for r in db.execute(  # 遍历处理：r in db.execute(，逐项执行下方逻辑
        text("SELECT term_id FROM term_ontology_link WHERE ontology_node_id=:id"), {"id": ref_id}  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
    ).all(): # 调用 all：执行对应业务步骤
        nids.append(f"t:{r[0]}") # 调用 append：追加条目到集合
    return list(dict.fromkeys(nids)) # 调用 fromkeys：执行对应业务步骤


def statement_neighbors(db: Session, ref_id: int, max_clearance: int, detail: dict) -> list[str]:  # 规定级邻居
    """单点规定条目详情 + 一跳邻居（实例/本体/文档/关联规定）。"""
    row = db.execute(text(  # 读取规定条目与密级
        "SELECT s.* FROM doctrine_statement s LEFT JOIN document d ON d.id=s.document_id "
        "WHERE s.id=:id AND s.deleted_at IS NULL AND d.classification<=:mc"
    ), {"id": ref_id, "mc": max_clearance}).mappings().first()  # 取得单行
    if not row:  # 不可见
        return []  # 空邻居
    d = dict(row)  # 字典化
    detail.update({  # 回填详情
        "label": statement_summary(d), "statementText": d.get("statement_text"),  # 摘要与原文
        "subject": d.get("subject"), "task": d.get("task"), "rule": d.get("rule"),  # 核心槽
        "condition": d.get("condition"), "effect": d.get("effect"),  # 环境与效果
        "normativeStrength": d.get("normative_strength"), "polarity": d.get("polarity"),  # 强度与极性
        "grade": d.get("grade"), "docNo": d.get("doc_no"), "pageNo": d.get("page_no"),  # 出处与分级
    })  # 结束回填
    nids: list[str] = []  # 一跳邻居
    if d.get("document_id"):  # 来源文档
        nids.append(f"d:{d['document_id']}")  # 文档节点
    for key in ("instance_ids_json", "ontology_node_ids_json"):  # 实例与本体挂接
        for x in _json_loads(d.get(key), []):  # 解析编号
            prefix = "i" if key.startswith("instance") else "o"  # 节点前缀
            nids.append(f"{prefix}:{int(x)}")  # 追加邻居
    for r in db.execute(text(  # 规定条目间关系两端
        "SELECT source_id,target_id FROM statement_relation WHERE source_id=:id OR target_id=:id"
    ), {"id": ref_id}).all():  # 取得关系
        other = int(r[1] if r[0] == ref_id else r[0])  # 另一端编号
        nids.append(f"s:{other}")  # 追加规定邻居
    return list(dict.fromkeys(nids))  # 去重返回

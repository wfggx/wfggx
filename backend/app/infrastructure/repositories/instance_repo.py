"""实例仓储：instance + 四维归属（本体/证据/视图/领域/任务）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def promote(db: Session, *, ontology_node_id: int, label: str, label_en: str | None = None,  # 定义 promote：本体节点锚点、英文标签、提升为正式知识实例、中文字段标签映射
            layer: str | None,  # 处理本体层级
            source_channel: str, confidence: float | None, version_id: int | None,  # 处理抽取通道、版本归属、置信度
            result_id: int, classification: int, evidence_ids: list[int],  # 处理密级
            node_links: list[int], views: list[str], domains: list[str],  # 处理领域来源集合
            tasks: list[str], element_type: str | None = None) -> int:  # 设定 本体要素类型：本体要素类型
    """approved 候选提升为正式实例，并写入四维归属。返回 instance_id。"""
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO instance(ontology_node_id,label,label_en,layer,source_channel,confidence,"  # 处理本体节点锚点、抽取通道、置信度、知识实例、英文标签
            "review_status,classification,lifecycle_state,version_id,result_id,element_type,"  # 处理密级、复核状态、本体要素类型、版本归属
            "created_at,updated_at) "  # 处理创建时间、更新时间
            "VALUES(:on,:lb,:lbe,:ly,:sc,:cf,'approved',:cl,'candidate',:vi,:ri,:et,:ca,:ua)" # 调用 VALUES：执行对应业务步骤
        ),
        {"on": ontology_node_id, "lb": label, "lbe": label_en, "ly": layer, "sc": source_channel,  # 处理本体节点锚点、抽取通道、英文标签、本体层级、中文字段标签映射
         "cf": confidence, "cl": classification, "vi": version_id, "ri": result_id,  # 处理密级、版本归属、置信度
         "et": element_type, "ca": _now(), "ua": _now()},  # 处理本体要素类型
    )
    iid = r.lastrowid # 设定 iid：保存当前步骤处理结果
    for eid in evidence_ids:  # 遍历处理：eid in evidence_ids:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"), # 调用 VALUES：执行对应业务步骤
            {"i": iid, "e": eid}, # 按业务契约完成当前步骤处理
        )
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE evidence SET instance_id=:i WHERE id=:e"), {"i": iid, "e": eid}  # 设定 证据锚点：证据锚点
        )
    for nid in node_links:  # 遍历处理：nid in node_links:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),  # 处理本体节点锚点
            {"i": iid, "n": nid}, # 按业务契约完成当前步骤处理
        )
    for v in views:  # 遍历处理：v in views:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),  # 处理DoDAF 视图码
            {"i": iid, "v": v}, # 按业务契约完成当前步骤处理
        )
    for d in domains:  # 遍历处理：领域来源集合，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"), # 调用 VALUES：执行对应业务步骤
            {"i": iid, "d": d}, # 按业务契约完成当前步骤处理
        )
    for t in tasks:  # 遍历处理：t in tasks:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),  # 处理ART 任务码
            {"i": iid, "t": t}, # 按业务契约完成当前步骤处理
        )
    # M44：确定性补齐领域维与任务维，保证新文档入库后四维归属完整
    from app.domain.services import dimension_backfill_service as dbs  # 延迟导入避免循环依赖
    dbs.backfill_single(db, int(iid))  # 基于本体节点与证据段落回填
    return int(iid) # 调用 int：转换为整数


def get_instance(db: Session, iid: int) -> dict | None: # 调用 get_instance：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM instance WHERE id=:id AND deleted_at IS NULL"), {"id": iid}  # 设定 知识实例：软删除时间
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def get_dimensions(db: Session, iid: int) -> dict: # 调用 get_dimensions：执行对应业务步骤
    def col(sql: str) -> list: # 调用 col：执行对应业务步骤
        return [r[0] for r in db.execute(text(sql), {"i": iid}).all()] # 调用 all：执行对应业务步骤

    return { # 返回当前计算或渲染结果
        "nodeLinks": col("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"),  # 设定 本体节点锚点：本体节点锚点
        "views": col("SELECT view_code FROM instance_view WHERE instance_id=:i"),  # 设定 DoDAF 视图码：DoDAF 视图码
        "domains": col("SELECT domain_group FROM instance_domain WHERE instance_id=:i"),  # 设定 领域来源集合：领域来源集合
        "tasks": col("SELECT task_code FROM instance_task WHERE instance_id=:i"),  # 设定 ART 任务码：ART 任务码
    }


def search(db: Session, *, max_clearance: int, view_code: str | None, node_id: int | None,  # 定义 search：最高密级权限、DoDAF 视图码
           domain_group: str | None, task_code: str | None, q: str | None,  # 处理ART 任务码
           review_status: str | None, lifecycle_state: str | None,  # 处理复核状态
           document_id: int | None = None, version_id: int | None = None,  # 设定 文档归属：版本归属
           limit: int, offset: int) -> tuple[list[dict], int]:  # 处理偏移量、分页上限
    where = ["i.classification <= :mc", "i.deleted_at IS NULL"]  # 设定 where：密级、软删除时间
    params: dict[str, Any] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    joins: list[str] = [ # 接口入参 joins，由调用方按契约传入
        "LEFT JOIN document_version dv ON dv.id=i.version_id",  # 设定 文档版本表：版本归属
        "LEFT JOIN document d ON d.id=dv.document_id",  # 设定 浏览器文档对象：文档归属
    ]
    if document_id:  # 条件判定：文档归属，命中后进入对应处理分支
        where.append("dv.document_id=:did"); params["did"] = document_id  # 设定 文档归属：文档归属、请求参数
    if version_id:  # 条件判定：版本归属，命中后进入对应处理分支
        where.append("i.version_id=:vid"); params["vid"] = version_id  # 设定 版本归属：版本归属、请求参数
    if view_code:  # 条件判定：DoDAF 视图码，命中后进入对应处理分支
        joins.append("JOIN instance_view iv ON iv.instance_id=i.id") # 调用 append：追加条目到集合
        where.append("iv.view_code=:vc"); params["vc"] = view_code  # 设定 DoDAF 视图码：DoDAF 视图码、请求参数
    if node_id:  # 条件判定：node_id:，命中后进入对应处理分支
        joins.append("JOIN instance_node_link il ON il.instance_id=i.id") # 调用 append：追加条目到集合
        where.append("il.ontology_node_id=:nid"); params["nid"] = node_id  # 设定 本体节点锚点：请求参数
    if domain_group:  # 条件判定：domain_group:，命中后进入对应处理分支
        joins.append("JOIN instance_domain idm ON idm.instance_id=i.id") # 调用 append：追加条目到集合
        where.append("idm.domain_group=:dg"); params["dg"] = domain_group # 传入或设定 对应字段：请求参数
    if task_code:  # 条件判定：ART 任务码，命中后进入对应处理分支
        joins.append("JOIN instance_task it ON it.instance_id=i.id") # 调用 append：追加条目到集合
        where.append("it.task_code=:tc"); params["tc"] = task_code  # 设定 ART 任务码：ART 任务码、请求参数
    if q:  # 条件判定：q:，命中后进入对应处理分支
        where.append("i.label LIKE :q"); params["q"] = f"%{q}%"  # 设定 请求参数、中文字段标签映射：请求参数、中文字段标签映射
    if review_status:  # 条件判定：复核状态，命中后进入对应处理分支
        where.append("i.review_status=:rs"); params["rs"] = review_status  # 设定 复核状态：复核状态、请求参数
    if lifecycle_state:  # 条件判定：lifecycle_state:，命中后进入对应处理分支
        where.append("i.lifecycle_state=:ls"); params["ls"] = lifecycle_state # 传入或设定 对应字段：请求参数
    wsql = " AND ".join(where) # 调用 join：执行对应业务步骤
    jsql = " ".join(dict.fromkeys(joins))  # 去重 join
    base = f"FROM instance i {jsql} WHERE {wsql}"  # 设定 base：知识实例
    total = db.execute(text(f"SELECT COUNT(DISTINCT i.id) {base}"), params).scalar_one()  # 设定 总条数：请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT DISTINCT i.*, dv.document_id AS document_id, "  # 处理文档归属
             f"d.title AS document_title {base} ORDER BY i.id LIMIT :lim OFFSET :off"),  # 处理标题
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


def patch_dimensions(db: Session, iid: int, *, node_links: list[int] | None, # 调用 patch_dimensions：执行对应业务步骤
                     views: list[str] | None, domains: list[str] | None,  # 处理领域来源集合
                     tasks: list[str] | None, classification: int | None,  # 处理密级
                     label: str | None = None, label_en: str | None = None) -> None:  # 设定 中文字段标签映射：英文标签
    if label is not None or label_en is not None:  # 条件判定：英文标签、中文字段标签映射，命中后进入对应处理分支
        sets, params = [], {}  # 设定 请求参数：请求参数
        if label is not None:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
            sets.append("label=:lb"); params["lb"] = label  # 设定 中文字段标签映射：请求参数、中文字段标签映射
        if label_en is not None:  # 条件判定：英文标签，命中后进入对应处理分支
            sets.append("label_en=:lbe"); params["lbe"] = label_en  # 设定 英文标签：英文标签、请求参数
        sets.append("updated_at=:u"); params["u"] = _now(); params["i"] = iid  # 设定 更新时间：请求参数
        db.execute(text(f"UPDATE instance SET {','.join(sets)} WHERE id=:i"), params)  # 写入数据库：知识实例、请求参数
    if classification is not None:  # 条件判定：密级，命中后进入对应处理分支
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE instance SET classification=:c, updated_at=:u WHERE id=:i"),  # 设定 密级、知识实例：更新时间
            {"c": classification, "u": _now(), "i": iid},  # 处理密级
        )
    for table, colname, values in (  # 遍历处理：table, colname, values in (，逐项执行下方逻辑
        ("instance_node_link", "ontology_node_id", node_links),  # 处理本体节点锚点
        ("instance_view", "view_code", views),  # 处理DoDAF 视图码
        ("instance_domain", "domain_group", domains),  # 处理领域来源集合
        ("instance_task", "task_code", tasks),  # 处理ART 任务码
    ):
        if values is None:  # 条件判定：values is None:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        db.execute(text(f"DELETE FROM {table} WHERE instance_id=:i"), {"i": iid})  # 写入数据库：按业务条件操作真实数据
        for val in values:  # 遍历处理：val in values:，逐项执行下方逻辑
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text(f"INSERT OR IGNORE INTO {table}(instance_id,{colname}) VALUES(:i,:v)"), # 调用 VALUES：执行对应业务步骤
                {"i": iid, "v": val}, # 按业务契约完成当前步骤处理
            )


def evidence_chain(db: Session, iid: int) -> list[dict]: # 调用 evidence_chain：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT e.*, p.text AS para_text, dv.version_no " # 按业务契约完成当前步骤处理
            "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "  # 设定 证据锚点：证据锚点
            "LEFT JOIN paragraph p ON p.id=e.paragraph_id " # 传入或设定 对应字段：按业务契约赋值
            "LEFT JOIN document_version dv ON dv.id=p.version_id "  # 设定 文档版本表：版本归属
            "WHERE ie.instance_id=:i ORDER BY e.page_no, e.char_start" # 传入或设定 对应字段：字符起始偏移
        ),
        {"i": iid}, # 按业务契约完成当前步骤处理
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def set_lifecycle_state(db: Session, iid: int, state: str) -> None: # 调用 set_lifecycle_state：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE instance SET lifecycle_state=:s, updated_at=:u WHERE id=:i"),  # 设定 知识实例：更新时间
        {"s": state, "u": _now(), "i": iid}, # 调用 _now：执行对应业务步骤
    )

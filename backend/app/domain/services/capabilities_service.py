"""能力扩展领域服务：文档属性 / 术语↔本体 / 抽取结果进术语 / 术语抽取进实例 / 语义网。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ConflictError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务
from app.domain.services.term_match import build_pattern, normalize_key  # 引入 app.domain.services.term_match：提供本模块所需的基础能力
from app.infrastructure.repositories import capabilities_repo as repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.infrastructure.repositories import document_repo, extraction_repo  # 引入 app.infrastructure.repositories：抽取仓储、文档仓储


# ---------- 文档管理属性 ----------

def get_attributes(db: Session, document_id: int, max_clearance: int) -> dict:  # 定义 get_attributes：最高密级权限、文档归属
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT classification FROM document WHERE id=:id AND deleted_at IS NULL"),  # 设定 密级、浏览器文档对象：软删除时间
        {"id": document_id},  # 处理文档归属
    ).first() # 调用 first：执行对应业务步骤
    if not row or row[0] > max_clearance:  # 条件判定：最高密级权限，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    attrs = repo.get_attributes(db, document_id)  # 设定 attrs：文档归属
    if not attrs:  # 条件判定：not attrs:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    return attrs # 返回当前计算或渲染结果


def patch_attributes(db: Session, document_id: int, data: dict,  # 定义 patch_attributes：文档归属
                     user_id: int, user_name: str, max_clearance: int) -> dict:  # 处理最高密级权限、操作人名称、操作人标识
    before = get_attributes(db, document_id, max_clearance)  # 设定 before：最高密级权限、文档归属
    if data.get("classification") is not None and data["classification"] > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise BadRequestError("密级不得高于当前用户权限")  # 抛出异常：BadRequestError("密级不得高于当前用户权限")，中止当前流程并向上层传播
    updated = repo.patch_attributes(db, document_id, data)  # 设定 updated：文档归属
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "patch_attributes", "document",  # 处理操作人名称、浏览器文档对象、操作人标识
        resource_id=str(document_id), before={"classification": before.get("classification"),  # 设定 resource_id：密级、文档归属
                                              "title": before.get("title")},  # 处理标题
        after={"classification": updated.get("classification"), "title": updated.get("title")},  # 设定 after：密级、标题
        clearance=updated.get("classification", 0),  # 设定 密级权限：密级
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return updated  # type: ignore[return-value]


# ---------- 术语 ----------

def list_terms(db: Session, search: str | None, language: str | None, # 调用 list_terms：执行对应业务步骤
               limit: int, offset: int, max_clearance: int,  # 处理最高密级权限、偏移量、分页上限
               workflow_status: str | None = None) -> dict: # 接口入参 workflow_status，由调用方按契约传入
    items, total = repo.list_terms(db, search, language, limit, offset,  # 设定 数据条目、总条数：偏移量、分页上限
                                   max_clearance, workflow_status)  # 处理最高密级权限
    return {"items": items, "total": total, "page": offset // max(1, limit) + 1, "limit": limit}  # 返回偏移量、数据条目、总条数，作为本步骤输出


def create_term(db: Session, *, canonical: str, language: str, definition: str | None,  # 定义 create_term：权威定义
                domain: str | None, classification: int, alts: list[str],  # 处理密级、领域来源
                user_id: int, user_name: str) -> dict:  # 处理操作人名称、操作人标识
    if not canonical or not canonical.strip():  # 条件判定：not canonical or not canonical.strip():，命中后进入对应处理分支
        raise BadRequestError("术语不能为空")  # 抛出异常：BadRequestError("术语不能为空")，中止当前流程并向上层传播
    tid = repo.create_term( # 调用 create_term：执行对应业务步骤
        db, canonical=canonical.strip(), language=language, definition=definition,  # 设定 db, canonical：权威定义
        domain=domain, classification=classification, alts=alts, user_id=user_id,  # 设定 领域来源：密级、操作人标识、领域来源
    )
    audit_service.record(db, user_id, user_name, "term_create", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                         resource_id=str(tid), after={"canonical": canonical}) # 调用 str：转换为字符串
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"id": tid, "canonical": canonical, "language": language} # 返回当前计算或渲染结果


def update_term(db: Session, term_id: int, *, canonical: str | None, label_en: str | None,  # 定义 update_term：英文标签
                definition: str | None, domain: str | None,  # 处理权威定义、领域来源
                user_id: int, user_name: str, max_clearance: int) -> dict:  # 处理最高密级权限、操作人名称、操作人标识
    """人工编辑术语候选；确认后或已进本体的术语不可改写。"""
    term = db.execute(  # 设定 运行术语库：运行术语库
        text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL AND classification <= :mc"),  # 设定 运行术语库：密级、软删除时间
        {"t": term_id, "mc": max_clearance},  # 处理最高密级权限
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not term:  # 条件判定：运行术语库，命中后进入对应处理分支
        raise NotFoundError("术语不存在")  # 抛出异常：NotFoundError("术语不存在")，中止当前流程并向上层传播
    linked = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT COUNT(*) FROM term_ontology_link WHERE term_id=:t"), {"t": term_id}).scalar_one()  # 设定 术语与本体节点关联表：术语与本体节点关联表
    if (term.get("workflow_status") or "confirmed") != "candidate" or linked:  # 条件判定：运行术语库，命中后进入对应处理分支
        raise ConflictError("该术语已确认或已进入领域本体，不可修订；请新建候选")  # 抛出异常：ConflictError("该术语已确认或已进入领域本体，不可修订；请新建候选")，中止当前流程并向上层传播
    if canonical is not None and canonical.strip() and not any(  # 条件判定：canonical is not None and canonical.strip() a，命中后进入对应处理分支
        "\u4e00" <= ch <= "\u9fff" for ch in canonical # 传入 "\u4e00" < 参数
    ):
        raise BadRequestError("领域本体主名称必须使用中文，英文名请填写在英文名称字段")  # 抛出异常：BadRequestError("领域本体主名称必须使用中文，英文名请填写在英文名称字段")，中止当前流程并向上层传播
    before = {"canonical": term["canonical"], "labelEn": term.get("label_en"),  # 设定 before：英文标签、运行术语库
              "definition": term.get("definition"), "domain": term.get("domain")}  # 处理权威定义、领域来源、运行术语库
    updated = repo.update_term(db, term_id, canonical=canonical, label_en=label_en,  # 设定 updated：英文标签
                               definition=definition, domain=domain)  # 设定 权威定义：权威定义、领域来源
    audit_service.record(db, user_id, user_name, "term_edit", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                         resource_id=str(term_id), before=before, # 调用 str：转换为字符串
                         after={k: updated.get(k) for k in before}) # 调用 get：按键读取字段值
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return updated # 返回当前计算或渲染结果


def confirm_term(db: Session, term_id: int, user_id: int, user_name: str,  # 定义 confirm_term：操作人名称、操作人标识
                 max_clearance: int) -> dict:  # 处理最高密级权限
    """最终确认候选术语：发布为稳定的冻结领域本体节点。"""
    term = db.execute(  # 设定 运行术语库：运行术语库
        text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL AND classification <= :mc"),  # 设定 运行术语库：密级、软删除时间
        {"t": term_id, "mc": max_clearance},  # 处理最高密级权限
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not term:  # 条件判定：运行术语库，命中后进入对应处理分支
        raise NotFoundError("术语不存在")  # 抛出异常：NotFoundError("术语不存在")，中止当前流程并向上层传播
    if not any("\u4e00" <= ch <= "\u9fff" for ch in term["canonical"]):  # 条件判定：运行术语库，命中后进入对应处理分支
        raise BadRequestError("请先填写中文主名称再确认")  # 抛出异常：BadRequestError("请先填写中文主名称再确认")，中止当前流程并向上层传播
    linked = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t LIMIT 1"),  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
        {"t": term_id}).first() # 调用 first：执行对应业务步骤
    if linked:  # 条件判定：linked:，命中后进入对应处理分支
        raise ConflictError("该术语已发布到领域本体，不可重复确认")  # 抛出异常：ConflictError("该术语已发布到领域本体，不可重复确认")，中止当前流程并向上层传播
    node_id = repo.confirm_term(db, term_id, user_id)  # 设定 node_id：操作人标识
    audit_service.record(db, user_id, user_name, "term_confirm", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                         resource_id=str(term_id), # 调用 str：转换为字符串
                         after={"canonical": term["canonical"], "ontologyNodeId": node_id,  # 设定 after：运行术语库
                                "frozen": True})  # 处理冻结不可编辑
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"termId": term_id, "canonical": term["canonical"],  # 返回运行术语库，作为本步骤输出
            "ontologyNodeId": node_id, "frozen": True}  # 处理冻结不可编辑


def to_ontology(db: Session, term_id: int, user_id: int, user_name: str,  # 定义 to_ontology：操作人名称、操作人标识
                max_clearance: int) -> dict:  # 处理最高密级权限
    term = db.execute(  # 设定 运行术语库：运行术语库
        text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL AND classification <= :mc"),  # 设定 运行术语库：密级、软删除时间
        {"t": term_id, "mc": max_clearance},  # 处理最高密级权限
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not term:  # 条件判定：运行术语库，命中后进入对应处理分支
        raise NotFoundError("术语不存在")  # 抛出异常：NotFoundError("术语不存在")，中止当前流程并向上层传播
    if (term.get("workflow_status") or "confirmed") == "candidate":  # 条件判定：运行术语库，命中后进入对应处理分支
        raise ConflictError("候选术语需先人工编辑并最终确认，才能形成领域本体")  # 抛出异常：ConflictError("候选术语需先人工编辑并最终确认，才能形成领域本体")，中止当前流程并向上层传播
    node_id = repo.ensure_ontology_node_for_term(db, term_id, user_id)  # 设定 node_id：操作人标识
    audit_service.record(db, user_id, user_name, "term_to_ontology", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                         resource_id=str(term_id), after={"ontologyNodeId": node_id}) # 调用 str：转换为字符串
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"termId": term_id, "canonical": term["canonical"], "ontologyNodeId": node_id}  # 返回运行术语库，作为本步骤输出


def batch_to_ontology(db: Session, term_ids: list[int], all_terms: bool, # 调用 batch_to_ontology：执行对应业务步骤
                      user_id: int, user_name: str, max_clearance: int) -> dict:  # 处理最高密级权限、操作人名称、操作人标识
    if all_terms:  # 条件判定：all_terms:，命中后进入对应处理分支
        term_ids = [r[0] for r in db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM term WHERE deleted_at IS NULL AND classification <= :mc"),  # 设定 密级、软删除时间：密级、软删除时间
            {"mc": max_clearance},  # 处理最高密级权限
        ).all()] # 调用 all：执行对应业务步骤
    done, skipped = 0, 0 # 传入 done, skipped 参数
    for tid in term_ids:  # 遍历处理：tid in term_ids:，逐项执行下方逻辑
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            to_ontology(db, tid, user_id, user_name, max_clearance)  # 执行调用：最高密级权限、操作人名称、操作人标识
            done += 1 # 传入 done + 参数
        except (NotFoundError, ConflictError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            skipped += 1 # 传入 skipped + 参数
    return {"converted": done, "skipped": skipped, "termCount": len(term_ids)} # 调用 len：获取集合长度


def ontology_nodes(db: Session, layer: str | None, search: str | None,  # 定义 ontology_nodes：本体层级
                   limit: int, offset: int) -> dict:  # 处理偏移量、分页上限
    items, total = repo.list_ontology_nodes(db, layer, search, limit, offset)  # 设定 数据条目、总条数：偏移量、分页上限、本体层级
    return {"items": items, "total": total, "page": offset // max(1, limit) + 1, "limit": limit}  # 返回偏移量、数据条目、总条数，作为本步骤输出


# ---------- 抽取结果 → 术语 ----------

def adopt_results_to_terms(db: Session, job_id: int, result_ids: list[int] | None, # 调用 adopt_results_to_terms：执行对应业务步骤
                           all_results: bool, user_id: int, user_name: str,  # 处理操作人名称、操作人标识
                           max_clearance: int) -> dict:  # 处理最高密级权限
    job = extraction_repo.get_job(db, job_id)  # 设定 job：抽取仓储
    if not job:  # 条件判定：not job:，命中后进入对应处理分支
        raise NotFoundError("任务不存在")  # 抛出异常：NotFoundError("任务不存在")，中止当前流程并向上层传播
    if all_results or result_ids is None:  # 条件判定：all_results or result_ids is None:，命中后进入对应处理分支
        rows = db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM extraction_result WHERE job_id=:j"), {"j": job_id}  # 设定 抽取候选结果表：抽取候选结果表
        ).all()  # 执行调用：).all()
        result_ids = [r[0] for r in rows] # 设定 result_ids：保存当前步骤处理结果
    if not result_ids:  # 条件判定：not result_ids:，命中后进入对应处理分支
        raise BadRequestError("无可采纳的抽取结果")  # 抛出异常：BadRequestError("无可采纳的抽取结果")，中止当前流程并向上层传播
    result = repo.adopt_results_to_terms(db, result_ids, user_id)  # 设定 结果：操作人标识
    audit_service.record(db, user_id, user_name, "extraction_to_terms", "extraction_job",  # 记录审计：抽取任务表、审计服务、操作人名称、操作人标识
                         resource_id=str(job_id), after=result)  # 设定 resource_id：结果
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出


# ---------- 术语定向抽取 → 保存进知识实例 ----------

def _load_terms_for_extraction(db: Session, terms: list[str], max_clearance: int) -> list[dict]:  # 定义 _load_terms_for_extraction：最高密级权限
    """待抽取术语：显式给定 or 术语库全量（canonical + 英文别名 + 别名）。

    M14 后术语主名称统一为中文，而原文多为英文条令。抽取必须同时以中文主名与
    ``label_en`` 作为 surface，否则中文 surface 去英文文档匹配会 0 命中。
    """
    out: list[dict] = [] # 接口入参 out，由调用方按契约传入
    seen: set[tuple[str, str]] = set() # 接口入参 seen，由调用方按契约传入

    def add(surface: str, canonical: str, term_id: int | None, # 调用 add：执行对应业务步骤
            meta: dict | None = None) -> None: # 接口入参 meta，由调用方按契约传入
        surface = (surface or "").strip() # 调用 strip：执行对应业务步骤
        if len(surface) < 2:  # 条件判定：len(surface) < 2:，命中后进入对应处理分支
            return  # 处理return
        key = (surface.lower(), canonical) # 调用 lower：执行对应业务步骤
        if key in seen:  # 条件判定：key in seen:，命中后进入对应处理分支
            return  # 处理return
        seen.add(key) # 调用 add：执行对应业务步骤
        out.append({"surface": surface, "canonical": canonical, "term_id": term_id, # 调用 append：追加条目到集合
                    **(meta or {})}) # 按业务契约完成当前步骤处理

    def std_meta(standard_code: str | None, tid: int | None) -> dict: # 调用 std_meta：执行对应业务步骤
        if not standard_code:  # 条件判定：not standard_code:，命中后进入对应处理分支
            return {} # 返回当前计算或渲染结果
        row = db.execute( # 调用 execute：执行数据库语句
            text("SELECT element_type,dm2_group,dm2_relation_code,semantic_role,canonical_en "  # 处理语义角色码、本体要素类型、英文标准名
                 "FROM standard_term WHERE term_code=:c"), {"c": standard_code}  # 设定 标准术语集主数据表：标准术语集主数据表
        ).mappings().first() # 调用 first：执行对应业务步骤
        link = db.execute( # 调用 execute：执行数据库语句
            text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t LIMIT 1"),  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
            {"t": tid}, # 按业务契约完成当前步骤处理
        ).first() if tid else None # 调用 first：执行对应业务步骤
        return { # 返回当前计算或渲染结果
            "elementType": (row or {}).get("element_type") or "entity",  # 处理本体要素类型、实体要素
            "labelEn": (row or {}).get("canonical_en"),  # 处理英文标准名、英文标签
            "dm2Group": (row or {}).get("dm2_group"), # 映射 dm2Group → (row or {}).get("dm2_group")，用于筛选与中文展示
            "dm2RelationCode": (row or {}).get("dm2_relation_code"), # 映射 dm2RelationCode → (row or {}).get("dm2_relation_code")，用于筛选与中文展示
            "semanticRole": (row or {}).get("semantic_role") or "SR-01",  # 处理语义角色码
            "standardTermCode": standard_code, # 映射 standardTermCode → standard_code，用于筛选与中文展示
            "nodeId": str(link[0]) if link else None, # 映射 nodeId → str(link[0]) if link else None，用于筛选与中文展示
        }

    if terms:  # 条件判定：terms:，命中后进入对应处理分支
        # 显式给定：既可能是中文主名，也可能是英文别名；查库补全另一语种 surface
        for t in terms:
            t = (t or "").strip() # 调用 strip：执行对应业务步骤
            if not t:  # 条件判定：not t:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            row = db.execute( # 调用 execute：执行数据库语句
                text("SELECT id, canonical, label_en, standard_term_code FROM term "  # 处理标准术语编码、英文标签、运行术语库
                     "WHERE deleted_at IS NULL "  # 处理软删除时间
                     "AND classification <= :mc AND (canonical = :t OR label_en = :t "  # 设定 密级：英文标签
                     "OR id IN (SELECT term_id FROM term_alt_label WHERE label=:t)) "  # 设定 术语别称表、中文字段标签映射：术语别称表、中文字段标签映射
                     "ORDER BY CASE WHEN canonical=:t THEN 0 WHEN label_en=:t THEN 1 ELSE 2 END, id LIMIT 1"), # 传入或设定 对应字段：英文标签
                {"mc": max_clearance, "t": t},  # 处理最高密级权限
            ).mappings().first() # 调用 first：执行对应业务步骤
            if row:  # 条件判定：row:，命中后进入对应处理分支
                canonical = row["canonical"] # 设定 canonical：保存当前步骤处理结果
                tid = row["id"] # 设定 tid：保存当前步骤处理结果
                meta = std_meta(row["standard_term_code"], tid)  # 设定 meta：标准术语编码
                add(t, canonical, tid, meta) # 调用 add：执行对应业务步骤
                if row["label_en"]:  # 条件判定：英文标签，命中后进入对应处理分支
                    add(row["label_en"], canonical, tid, meta)  # 执行调用：英文标签
                for (alt,) in db.execute(  # 遍历处理：(alt,) in db.execute(，逐项执行下方逻辑
                    text("SELECT label FROM term_alt_label WHERE term_id=:t"), {"t": tid}  # 设定 术语别称表、中文字段标签映射：术语别称表、中文字段标签映射
                ).all(): # 调用 all：执行对应业务步骤
                    add(alt, canonical, tid, meta) # 调用 add：执行对应业务步骤
            else:  # 兜底分支：上述条件均未命中时执行
                add(t, t, None) # 调用 add：执行对应业务步骤
        return out # 返回当前计算或渲染结果

    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id, canonical, label_en, standard_term_code FROM term "  # 处理标准术语编码、英文标签、运行术语库
             "WHERE deleted_at IS NULL AND classification <= :mc"),  # 设定 密级、软删除时间：密级、软删除时间
        {"mc": max_clearance},  # 处理最高密级权限
    ).mappings().all() # 调用 all：执行对应业务步骤
    for row in rows:  # 遍历处理：row in rows:，逐项执行下方逻辑
        meta = std_meta(row["standard_term_code"], row["id"])  # 设定 meta：标准术语编码
        add(row["canonical"], row["canonical"], row["id"], meta) # 调用 add：执行对应业务步骤
        if row["label_en"]:  # 条件判定：英文标签，命中后进入对应处理分支
            add(row["label_en"], row["canonical"], row["id"], meta)  # 执行调用：英文标签
    alts = db.execute( # 调用 execute：执行数据库语句
        text("SELECT a.label, a.term_id, t.canonical, t.standard_term_code "  # 处理标准术语编码、中文字段标签映射
             "FROM term_alt_label a JOIN term t ON t.id=a.term_id "  # 设定 术语别称表、运行术语库：术语别称表、运行术语库
             "WHERE t.deleted_at IS NULL AND t.classification <= :mc"),  # 设定 密级、软删除时间：密级、软删除时间
        {"mc": max_clearance},  # 处理最高密级权限
    ).all()  # 执行调用：).all()
    for label, tid, canonical, scode in alts:  # 遍历处理：中文字段标签映射，逐项执行下方逻辑
        add(label, canonical, tid, std_meta(scode, tid))  # 执行调用：中文字段标签映射
    return out # 返回当前计算或渲染结果


def run_term_extraction(db: Session, *, document_id: int, version_id: int,  # 定义 run_term_extraction：文档归属、版本归属
                        terms: list[str], user_id: int, user_name: str,  # 处理操作人名称、操作人标识
                        max_clearance: int) -> dict:  # 处理最高密级权限
    doc = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL AND classification <= :mc"),  # 设定 浏览器文档对象：密级、软删除时间
        {"id": document_id, "mc": max_clearance},  # 处理最高密级权限、文档归属
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    ver = document_repo.get_version(db, version_id)  # 设定 ver：文档仓储、版本归属
    if not ver or ver["document_id"] != document_id:  # 条件判定：文档归属，命中后进入对应处理分支
        raise BadRequestError("版本不属于该文档")  # 抛出异常：BadRequestError("版本不属于该文档")，中止当前流程并向上层传播

    term_defs = _load_terms_for_extraction(db, terms, max_clearance)  # 设定 term_defs：最高密级权限
    if not term_defs:  # 条件判定：not term_defs:，命中后进入对应处理分支
        raise BadRequestError("无可抽取术语，请先维护术语库或显式传入")  # 抛出异常：BadRequestError("无可抽取术语，请先维护术语库或显式传入")，中止当前流程并向上层传播

    paragraphs, _ = document_repo.list_paragraphs(db, version_id, None, 10000, 0)  # 设定 paragraphs, _：文档仓储、版本归属
    if not paragraphs:  # 条件判定：not paragraphs:，命中后进入对应处理分支
        raise BadRequestError("无可抽取段落，请先解析分段")  # 抛出异常：BadRequestError("无可抽取段落，请先解析分段")，中止当前流程并向上层传播

    job_id = repo.create_term_job( # 调用 create_term_job：执行对应业务步骤
        db, document_id=document_id, version_id=version_id,  # 设定 文档归属：文档归属、版本归属
        term_count=len(term_defs), params={"terms": terms}, user_id=user_id,  # 设定 term_count：操作人标识、请求参数
    )
    # 复用 extraction_job 作为候选容器（保持 evidence 外键链一致）
    ejob = extraction_repo.create_job(
        db, document_id=document_id, version_id=version_id,  # 设定 文档归属：文档归属、版本归属
        key=f"term-extract:{job_id}", source_range={"term_job_id": job_id},  # 设定 key：运行术语库
        params={"source": "term_targeted"},  # 设定 请求参数：请求参数
    )
    repo.set_term_job_extraction_id(db, job_id, ejob["id"], {"terms": terms}) # 调用 set_term_job_extraction_id：执行对应业务步骤
    extraction_repo.update_job(db, ejob["id"], status="running")  # 设定 抽取仓储、状态：抽取仓储、状态

    candidate_count = 0 # 设定 candidate_count：保存当前步骤处理结果
    # 去重：同一 (段落, 术语) 只记一次
    seen: set[tuple[int, str]] = set()
    for p in paragraphs:  # 遍历处理：p in paragraphs:，逐项执行下方逻辑
        text_content = p["text"] # 设定 text_content：保存当前步骤处理结果
        for td in term_defs:  # 遍历处理：td in term_defs:，逐项执行下方逻辑
            surface = td["surface"] # 设定 surface：保存当前步骤处理结果
            pattern = build_pattern(surface) # 调用 build_pattern：执行对应业务步骤
            if not pattern:  # 条件判定：not pattern:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            for m in pattern.finditer(text_content):  # 遍历处理：m in pattern.finditer(text_content):，逐项执行下方逻辑
                # 用原文实际命中串归一化去重：同一术语的复数/连字符变体只记一次
                key = (p["id"], td["canonical"], normalize_key(m.group(0)))
                if key in seen:  # 条件判定：key in seen:，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                seen.add(key) # 调用 add：执行对应业务步骤
                start, end = m.start(), m.end() # 调用 end：执行对应业务步骤
                quote = text_content[max(0, start - 20): min(len(text_content), end + 20)] # 调用 len：获取集合长度
                payload = {  # 设定 结构化载荷：结构化载荷
                    "label": td["canonical"],  # 处理中文字段标签映射
                    "term": surface,  # 处理运行术语库
                    "term_id": td["term_id"], # 映射 term_id → td["term_id"]，用于筛选与中文展示
                    "layer": "term",  # 处理本体层级、运行术语库
                    "element_type": td.get("elementType") or "entity",  # 处理本体要素类型、实体要素
                    "elementType": td.get("elementType") or "entity",  # 处理本体要素类型、实体要素
                    "dm2Group": td.get("dm2Group"), # 映射 dm2Group → td.get("dm2Group")，用于筛选与中文展示
                    "dm2RelationCode": td.get("dm2RelationCode"), # 映射 dm2RelationCode → td.get("dm2RelationCode")，用于筛选与中文展示
                    "standardTermCode": td.get("standardTermCode"), # 映射 standardTermCode → td.get("standardTermCode")，用于筛选与中文展示
                    "labelEn": td.get("labelEn"),  # 处理英文标签
                    "semantic_role": td.get("semanticRole") or "SR-01",  # 处理语义角色码
                    "semantic_roles": [td.get("semanticRole") or "SR-01"], # 映射 semantic_roles → [td.get("semanticRole") or "SR-01"]，用于筛选与中文展示
                    "ontology_node_id": td.get("nodeId"),  # 处理本体节点锚点
                    "evidence": {  # 处理证据锚点
                        "quote": quote, "char_start": start, "char_end": end,  # 处理字符起始偏移、字符结束偏移
                        "page_no": p["page_no"], # 映射 page_no → p["page_no"]，用于筛选与中文展示
                    },
                }
                rid = extraction_repo.insert_result(  # 设定 rid：抽取仓储
                    db, job_id=ejob["id"], para_id=p["id"], source_channel="llm",  # 设定 db, job_id：抽取通道、大模型通道
                    provider="term-targeted", confidence=0.9, payload=payload,  # 设定 provider：置信度、结构化载荷、运行术语库
                    conforms=True, violations=[],  # 设定 七要素合规校验：校核违规项
                )
                extraction_repo.insert_evidence(  # 处理抽取仓储
                    db, result_id=rid, para_id=p["id"], quote=quote, # 传入 db, result_id 参数
                    char_start=start, char_end=end, page_no=p["page_no"], source_hash="",  # 设定 字符起始偏移：字符结束偏移
                )
                candidate_count += 1 # 传入或设定 对应字段：按业务契约赋值
    extraction_repo.update_job(db, ejob["id"], status="done", channel_used="rule",  # 设定 抽取仓储、状态：规则通道
                               progress_json=json.dumps( # 调用 dumps：将对象序列化为 JSON
                                   {"total": len(paragraphs), "done": len(paragraphs),  # 处理总条数
                                    "candidates": candidate_count}, ensure_ascii=False)) # 映射 candidates → candidate_count}, ensure_ascii=False))，用于筛选与中文展示
    repo.finish_term_job(db, job_id, candidate_count=candidate_count, instance_count=0) # 调用 finish_term_job：执行对应业务步骤
    result = {  # 设定 结果：结果
        "jobId": job_id, "extractionJobId": ejob["id"], "documentId": document_id,  # 处理文档归属、文档标识、任务标识
        "versionId": version_id, "termCount": len(term_defs),  # 处理版本归属、版本标识
        "candidateCount": candidate_count, "status": "done",  # 处理状态
    }
    audit_service.record(db, user_id, user_name, "term_extraction", "document",  # 记录审计：审计服务、操作人名称、浏览器文档对象、操作人标识
                         resource_id=str(document_id), after=result,  # 设定 resource_id：文档归属、结果
                         clearance=doc["classification"])  # 设定 密级权限：密级
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出


def save_term_results_to_instances(db: Session, job_id: int, # 调用 save_term_results_to_instances：执行对应业务步骤
                                   result_ids: list[int] | None, all_results: bool, # 字段 result_ids，定义数据结构契约
                                   classification: int | None, user_id: int, user_name: str,  # 处理密级、操作人名称、操作人标识
                                   max_clearance: int) -> dict:  # 处理最高密级权限
    tjob = repo.get_term_job(db, job_id) # 调用 get_term_job：执行对应业务步骤
    if not tjob:  # 条件判定：not tjob:，命中后进入对应处理分支
        raise NotFoundError("术语抽取任务不存在")  # 抛出异常：NotFoundError("术语抽取任务不存在")，中止当前流程并向上层传播
    ejob_id = repo.get_term_job_extraction_id(db, job_id) # 调用 get_term_job_extraction_id：执行对应业务步骤
    if not ejob_id:  # 条件判定：not ejob_id:，命中后进入对应处理分支
        raise NotFoundError("关联抽取任务不存在")  # 抛出异常：NotFoundError("关联抽取任务不存在")，中止当前流程并向上层传播
    if all_results or result_ids is None:  # 条件判定：all_results or result_ids is None:，命中后进入对应处理分支
        rows = db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM extraction_result WHERE job_id=:j AND conforms=1"), {"j": ejob_id}  # 设定 抽取候选结果表：七要素合规校验
        ).all()  # 执行调用：).all()
        result_ids = [r[0] for r in rows] # 设定 result_ids：保存当前步骤处理结果
    doc_cls = int(classification if classification is not None else 0)  # 设定 doc_cls：密级
    if doc_cls > max_clearance:  # 条件判定：最高密级权限，命中后进入对应处理分支
        raise BadRequestError("密级超出权限")  # 抛出异常：BadRequestError("密级超出权限")，中止当前流程并向上层传播
    promoted, skipped = 0, 0  # 设定 已提升为正式知识实例：已提升为正式知识实例
    from app.domain.services.review_service import promote_result  # 引入 app.domain.services.review_service：提供本模块所需的基础能力
    for rid in result_ids:  # 遍历处理：rid in result_ids:，逐项执行下方逻辑
        r = db.execute( # 调用 execute：执行数据库语句
            text("SELECT * FROM extraction_result WHERE id=:id AND job_id=:j"),  # 设定 抽取候选结果表：抽取候选结果表
            {"id": rid, "j": ejob_id}, # 按业务契约完成当前步骤处理
        ).mappings().first() # 调用 first：执行对应业务步骤
        if not r:  # 条件判定：not r:，命中后进入对应处理分支
            skipped += 1 # 传入 skipped + 参数
            continue # 按业务契约完成当前步骤处理
        ev = db.execute(text("SELECT COUNT(*) FROM evidence WHERE result_id=:r"), {"r": rid}).scalar_one()  # 设定 ev：证据锚点
        if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
            skipped += 1 # 传入 skipped + 参数
            continue # 按业务契约完成当前步骤处理
        iid = promote_result(db, dict(r), classification=doc_cls, version_id=tjob["versionId"])  # 设定 iid：密级、版本归属、版本标识
        _assign_term_views_domains(db, iid, dict(r)) # 调用 dict：执行对应业务步骤
        promoted += 1  # 设定 已提升为正式知识实例：已提升为正式知识实例
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE term_extraction_job SET instance_count=:n WHERE id=:j"), # 调用 text：执行对应业务步骤
        {"n": promoted, "j": job_id},  # 处理已提升为正式知识实例
    )
    result = {"promoted": promoted, "skipped": skipped, "instanceCount": promoted}  # 设定 结果：已提升为正式知识实例
    audit_service.record(db, user_id, user_name, "term_results_to_instances", "term_extraction_job",  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id=str(job_id), after=result, clearance=doc_cls)  # 设定 resource_id：密级权限、结果
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出


def _assign_term_views_domains(db: Session, instance_id: int, result: dict) -> None:  # 定义 _assign_term_views_domains：结果
    """为术语实例补齐归属：领域/节点按术语的真实语义映射，视图挂 AV-2 集成字典。

    修复：术语抽取 payload 只含 term_id，不含 domain；原实现读 payload['domain']
    永远取不到，导致领域与本体节点挂接缺失。现从 term_id 反查 term.domain 与
    term_ontology_link（realizes 映射到 L0 本体节点），均为真实语义关联。
    """
    payload = json.loads(result.get("payload_json") or "{}")  # 设定 结构化载荷：结果
    term_id = payload.get("term_id")  # 设定 term_id：结构化载荷
    domain = payload.get("dm2Group") or payload.get("domain")  # 设定 领域来源：结构化载荷、领域来源
    element_type = payload.get("elementType") or payload.get("element_type")  # 设定 本体要素类型：本体要素类型、结构化载荷
    roles = payload.get("semantic_roles") or ([payload["semantic_role"]] if payload.get("semantic_role") else [])  # 设定 roles：语义角色码、结构化载荷
    if term_id:  # 条件判定：term_id:，命中后进入对应处理分支
        row = db.execute( # 调用 execute：执行数据库语句
            text("SELECT domain,element_type,standard_term_code FROM term WHERE id=:t"),  # 设定 标准术语编码、本体要素类型：标准术语编码、本体要素类型
            {"t": term_id}, # 按业务契约完成当前步骤处理
        ).mappings().first() # 调用 first：执行对应业务步骤
        if row:  # 条件判定：row:，命中后进入对应处理分支
            domain = domain or row["domain"]  # 接收领域来源入参，供本步骤按该维度处理
            element_type = element_type or row["element_type"]  # 接收本体要素类型入参，供本步骤按该维度处理
        # 术语 realizes 的本体节点 -> 实例节点挂接
        links = db.execute(
            text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"),  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
            {"t": term_id}, # 按业务契约完成当前步骤处理
        ).all()  # 执行调用：).all()
        for (nid,) in links:  # 遍历处理：(nid,) in links:，逐项执行下方逻辑
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text("INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),  # 处理本体节点锚点
                {"i": instance_id, "n": nid}, # 按业务契约完成当前步骤处理
            )
    if payload.get("ontology_node_id"):  # 条件判定：本体节点锚点、结构化载荷，命中后进入对应处理分支
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),  # 处理本体节点锚点
            {"i": instance_id, "n": str(payload["ontology_node_id"])},  # 处理本体节点锚点、结构化载荷
        )
    if domain:  # 条件判定：领域来源，命中后进入对应处理分支
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"), # 调用 VALUES：执行对应业务步骤
            {"i": instance_id, "d": domain},  # 处理领域来源
        )
    if element_type:  # 条件判定：本体要素类型，命中后进入对应处理分支
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE instance SET element_type=:e WHERE id=:i"),  # 设定 本体要素类型、知识实例：本体要素类型、知识实例
            {"e": element_type, "i": instance_id},  # 处理本体要素类型
        )
    # 术语实例挂 AV-2 集成字典，并按六类要素语义角色投影到对应 DoDAF 视图
    views = {"AV-2"}
    if roles:  # 条件判定：roles:，命中后进入对应处理分支
        from app.domain.services import domain_ontology_service  # 引入 app.domain.services：领域本体服务
        views.update(domain_ontology_service.role_views(roles))  # 执行调用：领域本体服务
    if element_type == "rule":  # 条件判定：本体要素类型、规则通道，命中后进入对应处理分支
        views.update({"OV-6a", "OV-6b"}) # 调用 update：更新已有记录
    elif element_type == "axiom":  # 条件判定：本体要素类型、公理要素，命中后进入对应处理分支
        views.update({"AV-1", "AV-2"}) # 调用 update：更新已有记录
    elif element_type == "function":  # 条件判定：本体要素类型、函数要素，命中后进入对应处理分支
        views.update({"OV-6b", "OV-6c"}) # 调用 update：更新已有记录
    elif element_type == "relation":  # 条件判定：本体要素类型、关系，命中后进入对应处理分支
        views.update({"OV-3", "OV-4"}) # 调用 update：更新已有记录
    for v in views:  # 遍历处理：v in views:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),  # 处理DoDAF 视图码
            {"i": instance_id, "v": v}, # 按业务契约完成当前步骤处理
        )

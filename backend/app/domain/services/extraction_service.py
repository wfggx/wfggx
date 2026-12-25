"""要素抽取领域服务（灌数段5-6）：三级降级 → 契约闸门 → 入库。

- 前置：画像 confirmed（未确认禁止抽取，42200）。
- 逐段调用 DegradedProvider.complete，产出 CandidatePayload → 逐条过 C1~C9。
- conforms 判定：存在 error 违规→不入库正式知识，候选仍以 pending 落 extraction_result 供复核。
- evidence 必入库（有 evidence 的候选），无证据候选 C8 拒绝但保留审计轨迹。
- 幂等键 + progress_json 支持断点续跑；通道轨迹（channel_used/degraded_from）写审计。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import logging  # 引入 logging：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import (  # 引入 app.domain.services：标准术语主数据服务、领域本体服务、审计服务
    audit_service, domain_ontology_service, reading_text_service, standard_terminology_service,  # 阅读文本服务支撑译文先行
)
from app.domain.services.validator import ValidationContext, validate_candidate  # 引入 app.domain.services.validator：提供本模块所需的基础能力
from app.infrastructure.ai.provider import DegradedProvider  # 引入 app.infrastructure.ai.provider：提供本模块所需的基础能力
from app.infrastructure.ai.prompts import CANDIDATE_SCHEMA, render_extraction_system  # 引入 app.infrastructure.ai.prompts：提供本模块所需的基础能力
from app.infrastructure.ai import rule_extractor  # 引入 app.infrastructure.ai：规则锚定抽取器
from app.infrastructure.repositories import document_repo, extraction_repo, review_repo  # 引入 app.infrastructure.repositories：抽取仓储、文档仓储

# 单例降级编排器（熔断状态跨请求保持）
_provider: DegradedProvider | None = None


def _get_provider() -> DegradedProvider: # 调用 _get_provider：执行对应业务步骤
    global _provider # 按业务契约完成当前步骤处理
    if _provider is None:  # 条件判定：_provider is None:，命中后进入对应处理分支
        _provider = DegradedProvider(rule_extract_fn=rule_extractor.extract)  # 设定 _provider：规则锚定抽取器
    return _provider # 返回当前计算或渲染结果


def _build_context(db: Session) -> ValidationContext: # 调用 _build_context：执行对应业务步骤
    """从 DB 装配闸门上下文（本体节点、关系契约、已有边、术语库）。"""
    nodes, node_ids, node_kinds = [], set(), {} # 调用 set：设定字段值
    for r in db.execute(text("SELECT id,code,iri,label_zh,layer,data_group FROM ontology_node")):  # 遍历处理：本体节点表、DM2 数据组、中文标签、本体层级、编码，逐项执行下方逻辑
        nid = r[1] or r[2] # 设定 nid：保存当前步骤处理结果
        node_ids.add(str(r[0]))  # 数据库主键 ID（标准术语 L1 节点绑定用）
        node_ids.add(str(nid)) # 调用 str：转换为字符串
        node_ids.add(str(r[2])) # 调用 str：转换为字符串
        node_kinds[str(r[0])] = r[5] or "" # 调用 str：转换为字符串
        node_kinds[str(nid)] = r[5] or "" # 调用 str：转换为字符串
        nodes.append({"id": r[0], "code": r[1], "iri": r[2], "label_zh": r[3],  # 处理中文标签、编码
                      "layer": r[4], "data_group": r[5]})  # 处理DM2 数据组、本体层级
    rdom, rrange = {}, {} # 传入 rdom, rrange 参数
    for r in db.execute(text("SELECT code,domain_group,range_group FROM relation_contract")):  # 遍历处理：DM2 关系契约表、编码，逐项执行下方逻辑
        rdom[r[0]] = r[1] or "" # 传入 rdom[r[0]] 参数
        rrange[r[0]] = r[2] or "" # 传入 rrange[r[0]] 参数
    edges = {(r[0], r[1]) for r in db.execute(text("SELECT source_id,target_id FROM ontology_edge"))}  # 设定 edges：本体边表、关系起点、关系终点
    terms = {r[0].strip().lower() for r in db.execute(text("SELECT canonical FROM term"))}  # 设定 terms：运行术语库
    for r in db.execute(text("SELECT canonical_zh, canonical_en FROM standard_term")):  # 遍历处理：标准术语集主数据表、中文标准名、英文标准名，逐项执行下方逻辑
        terms.add((r[0] or "").strip().lower()) # 调用 lower：执行对应业务步骤
        terms.add((r[1] or "").strip().lower()) # 调用 lower：执行对应业务步骤
    return ValidationContext(node_ids=node_ids, node_kinds=node_kinds, # 调用 ValidationContext：执行对应业务步骤
                             relation_domains=rdom, relation_ranges=rrange, # 传入或设定 对应字段：按业务契约赋值
                             edges=edges, known_terms=terms) # 设定 edges：保存当前步骤处理结果


def create_job(db: Session, *, document_id: int, version_id: int, idempotency_key: str,  # 定义 create_job：幂等键、文档归属、版本归属
               user_id: int, user_name: str, ontology_scope: dict | None = None,  # 设定 操作人名称、操作人标识、本体范围
               prefer_zh: bool = False) -> dict:  # 译文先行：中文译文参与语义扫描
    """段5-6：创建并执行抽取任务（幂等）。"""
    # 画像确认门禁
    profile = document_repo.get_profile(db, version_id)
    if not profile or profile.get("profile_status") != "confirmed":  # 条件判定：not profile or profile.get("profile_status") ，命中后进入对应处理分支
        raise BadRequestError("画像未确认，禁止抽取")  # 抛出异常：BadRequestError("画像未确认，禁止抽取")，中止当前流程并向上层传播
    doc_classification = int(profile.get("classification") or 0) # 传入或设定 对应字段：密级
    ver = document_repo.get_version(db, version_id)  # 设定 ver：文档仓储、版本归属
    if not ver or ver["document_id"] != document_id:  # 条件判定：文档归属，命中后进入对应处理分支
        raise BadRequestError("版本不属于该文档")  # 抛出异常：BadRequestError("版本不属于该文档")，中止当前流程并向上层传播

    existing = extraction_repo.get_job_by_key(db, idempotency_key)  # 设定 existing：幂等键、抽取仓储
    if existing:  # 条件判定：existing:，命中后进入对应处理分支
        return existing # 返回当前计算或渲染结果

    paragraphs = reading_text_service.effective_paragraphs(db, version_id, prefer_zh=prefer_zh)  # 按译文先行策略取语义扫描段落
    if not paragraphs:  # 条件判定：not paragraphs:，命中后进入对应处理分支
        raise BadRequestError("无可抽取段落，请先解析分段")  # 抛出异常：BadRequestError("无可抽取段落，请先解析分段")，中止当前流程并向上层传播

    ctx = _build_context(db) # 调用 _build_context：执行对应业务步骤
    # 通用要素抽取严格依据领域本体（L1 概念/六类要素/DM2 关系契约）构建锚点索引
    scope = {k: v for k, v in (ontology_scope or {}).items()
             if k in ("elementTypes", "dataGroups", "domains") and v}  # 条件判定：本体要素类型集合、DM2 数据组范围集合、领域来源集合，命中后进入对应处理分支
    std_index = standard_terminology_service.extraction_index(db, scope=scope or None)  # 设定 std_index：标准术语主数据服务
    # 所选领域本体的 L1 节点进入校验上下文（不进提示词，避免淹没 LLM 上下文）
    std_node_codes = [str(v) for v in std_index["l1ByCode"].values()]
    # 词典索引注入规则通道常驻缓存，避免每段重复序列化上万条 surface
    rule_extractor.configure(std_index)
    # 提示词节点：冻结 L0 基础本体 + 本段命中的 ART 领域任务节点，避免 899 节点淹没上下文。
    foundation_nodes = [
        dict(r) for r in db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT code,label_zh,data_group,layer FROM ontology_node WHERE layer='L0' ORDER BY id"  # 设定 本体节点表、DM2 数据组：本体节点表、DM2 数据组
        )).mappings().all() # 调用 all：执行对应业务步骤
    ]

    job = extraction_repo.create_job(  # 设定 job：抽取仓储
        db, document_id=document_id, version_id=version_id, key=idempotency_key,  # 设定 文档归属：幂等键、文档归属、版本归属
        source_range={"para_count": len(paragraphs), "version_id": version_id},  # 设定 source_range：版本归属
        params={"llm_mode": _get_provider().channel_used or "rule",  # 设定 请求参数：规则通道
                "basis": "domain_ontology", "ontologyScope": scope,  # 处理领域本体抽取范围
                "anchorCount": std_index.get("anchorCount", 0)}, # 映射 anchorCount → std_index.get("anchorCount", 0)}，用于筛选与中文展示
    )
    extraction_repo.update_job(db, job["id"], status="running",  # 设定 抽取仓储、状态：抽取仓储、状态
                               started_at=datetime.now(timezone.utc).isoformat()) # 调用 isoformat：执行对应业务步骤

    provider = _get_provider() # 调用 _get_provider：执行对应业务步骤
    done = failed = conform_count = 0 # 设定 done：保存当前步骤处理结果
    channels: set[str] = set() # 接口入参 channels，由调用方按契约传入
    for p in paragraphs:  # 遍历处理：p in paragraphs:，逐项执行下方逻辑
        para_text = p["text"] # 设定 para_text：保存当前步骤处理结果
        task_codes = domain_ontology_service.task_codes_in_text(para_text)  # 设定 task_codes：领域本体服务
        task_nodes = domain_ontology_service.task_nodes_for_codes(db, task_codes)  # 设定 task_nodes：领域本体服务
        prompt_nodes = foundation_nodes + [ # 设定 prompt_nodes：保存当前步骤处理结果
            {"code": f"ART-{t['task_code']}", "label_zh": t["title_zh"],  # 处理ART 任务码、中文标签、编码
             "data_group": "Task", "layer": "L1"} for t in task_nodes  # 处理DM2 数据组、本体层级
        ]
        node_codes = [n["code"] for n in prompt_nodes if n.get("code")] + std_node_codes  # 设定 node_codes：编码
        messages = [ # 设定 messages：保存当前步骤处理结果
            {"role": "system", "content": render_extraction_system(  # 处理角色
                prompt_nodes, p["id"], p["page_no"], para_text, task_nodes)}, # 按业务契约完成当前步骤处理
            {"role": "user", "content": "请抽取知识候选。"  # 处理角色
             + "__KG_CONTEXT__" + json.dumps({ # 调用 dumps：将对象序列化为 JSON
                 "text": para_text, "para_id": p["id"], "page_no": p["page_no"], # 映射 text → para_text, "para_id": p["id"], "page_no": p["page_no"]，用于筛选与中文展示
                 "node_codes": node_codes, "task_nodes": task_nodes, # 映射 node_codes → node_codes, "task_nodes": task_nodes，用于筛选与中文展示
                 "ontologyScope": scope,  # 处理领域本体抽取范围
             }, ensure_ascii=False)}, # 传入 }, ensure_ascii 参数
        ]
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            env = provider.complete(messages, CANDIDATE_SCHEMA, temperature=0) # 调用 complete：执行对应业务步骤
            channels.add(env.meta.get("channel_used", "rule"))  # 执行调用：规则通道
            items = (env.data or {}).get("items", [])  # 接收数据条目入参，供本步骤按该维度处理
            pctx = ValidationContext(**{**ctx.__dict__, "paragraph_text": para_text}) # 调用 ValidationContext：执行对应业务步骤
            for item in items:  # 遍历处理：数据条目，逐项执行下方逻辑
                r = validate_candidate(item, pctx) # 调用 validate_candidate：执行对应业务步骤
                conforms = r.conforms  # 接收七要素合规校验入参，供本步骤按该维度处理
                # 领域本体核对：ART 任务码 + 七要素期望覆盖
                task_code = item.get("taskCode") or domain_ontology_service.task_code_from_label(
                    str(item.get("label") or ""))  # 执行调用：中文字段标签映射
                domain_check = domain_ontology_service.check_candidate(  # 设定 domain_check：领域本体服务
                    db, task_code=task_code, semantic_roles=list(item.get("semantic_roles") or []))  # 接收ART 任务码入参，供本步骤按该维度处理
                item["domainCheck"] = domain_check # 传入或设定 对应字段：按业务契约赋值
                if domain_check.get("status") == "partial":  # 条件判定：状态，命中后进入对应处理分支
                    r.violations.append({  # 处理校核违规项
                        "rule": "DOMAIN", "severity": "warning", "target_id": task_code,  # 处理ART 任务码、关系终点、规则通道
                        "message_zh": "领域本体七要素未覆盖：" + "、".join(domain_check["missingRoles"]), # 映射 message_zh → 领域本体七要素未覆盖：" + "、".join(domain_check["missingRoles"])，用于筛选与中文展示
                    })
                # 机器候选统一记 source_channel='llm'，provider 记真实通道
                result_id = extraction_repo.insert_result(
                    db, job_id=job["id"], para_id=p["id"], source_channel="llm",  # 设定 db, job_id：抽取通道、大模型通道
                    provider=env.meta.get("provider"), confidence=item.get("confidence"),  # 设定 provider：置信度
                    payload=item, conforms=conforms,  # 设定 结构化载荷：七要素合规校验
                    violations=[v.__dict__ for v in r.violations],  # 接收校核违规项入参，供本步骤按该维度处理
                )
                domain_ontology_service.save_check(db, result_id=result_id, check=domain_check)  # 设定 领域本体服务：领域本体服务
                ev = item.get("evidence") or {}  # 设定 ev：证据锚点
                has_evidence = bool(ev.get("quote")) # 调用 get：按键读取字段值
                if has_evidence:  # 条件判定：has_evidence:，命中后进入对应处理分支
                    extraction_repo.insert_evidence(  # 处理抽取仓储
                        db, result_id=result_id, para_id=p["id"], quote=ev["quote"], # 传入 db, result_id 参数
                        char_start=ev.get("char_start", 0), char_end=ev.get("char_end", 0),  # 设定 字符起始偏移：字符起始偏移、字符结束偏移
                        page_no=ev.get("page_no", p["page_no"]), source_hash="", # 调用 get：按键读取字段值
                    )
                # 段6->段7 衔接：conforming 且有证据的候选自动入复核队列
                if conforms and has_evidence:
                    review_repo.upsert_queue( # 调用 upsert_queue：执行对应业务步骤
                        db, target_type="extraction_result", target_id=result_id,  # 设定 db, target_type：抽取候选结果表、关系终点
                        classification=doc_classification, priority=1,  # 设定 密级：密级
                    )
                conform_count += int(conforms)  # 设定 conform_count +：七要素合规校验
            done += 1 # 传入 done + 参数
        except Exception as exc:  # noqa: BLE001 - 单段失败记 error 可续跑
            failed += 1 # 传入 failed + 参数
            logging.getLogger(__name__).warning("段落 %s 抽取失败: %s", p["id"], exc) # 调用 warning：执行对应业务步骤

    progress = {"total": len(paragraphs), "done": done, "failed": failed, "conforms": conform_count,
                "preferZh": prefer_zh}  # 设定 progress：七要素合规校验、总条数、译文先行标记
    channel_used = sorted(channels)[0] if channels else "rule"  # 设定 channel_used：规则通道
    extraction_repo.update_job(  # 处理抽取仓储
        db, job["id"], status="done", channel_used=channel_used,  # 设定 状态：状态
        degraded_from_json=json.dumps(provider.degraded_from, ensure_ascii=False), # 调用 dumps：将对象序列化为 JSON
        progress_json=json.dumps(progress, ensure_ascii=False), # 调用 dumps：将对象序列化为 JSON
        finished_at=datetime.now(timezone.utc).isoformat(), # 调用 isoformat：执行对应业务步骤
    )
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "extraction_run", "extraction_job",  # 处理抽取任务表、操作人名称、操作人标识
        resource_id=str(job["id"]), # 调用 str：转换为字符串
        after={"channel": channel_used, "degraded_from": provider.degraded_from, # 设定 after：保存当前步骤处理结果
               "basis": "domain_ontology", "ontologyScope": scope,  # 处理领域本体抽取范围
               "anchorCount": std_index.get("anchorCount", 0), **progress}, # 映射 anchorCount → std_index.get("anchorCount", 0), **progress}，用于筛选与中文展示
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return extraction_repo.get_job(db, job["id"])  # type: ignore[return-value]


def llm_status() -> dict: # 调用 llm_status：执行对应业务步骤
    """供 /health 反映当前通道与熔断状态。"""
    p = _get_provider() # 调用 _get_provider：执行对应业务步骤
    return {"channel": p.channel_used, "breakers": p.breaker_states()} # 调用 breaker_states：执行对应业务步骤


def save_extraction_results_to_instances( # 调用 save_extraction_results_to_instances：执行对应业务步骤
    db: Session, *, job_id: int, result_ids: list[int] | None = None, # 接口入参 db，由调用方按契约传入
    all_results: bool = False, user_id: int, user_name: str, max_clearance: int, # 接口入参 all_results，由调用方按契约传入
) -> dict: # 按业务契约完成当前步骤处理
    """通用要素抽取（基于领域本体）的合规候选 → 正式知识实例。

    仅提升 conforms=1 且带真实证据锚点的候选；复用复核提升链路，保证
    本体节点链接、四维归属（版本/任务/视图/领域）、来源与生命周期完整。
    """
    from app.core.errors import ForbiddenError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
    from app.domain.services import lifecycle_service, review_service  # 引入 app.domain.services：生命周期服务、候选复核提升服务
    from app.infrastructure.repositories import instance_repo  # 引入 app.infrastructure.repositories：知识实例仓储

    job = extraction_repo.get_job(db, job_id)  # 设定 job：抽取仓储
    if not job:  # 条件判定：not job:，命中后进入对应处理分支
        raise NotFoundError("抽取任务不存在")  # 抛出异常：NotFoundError("抽取任务不存在")，中止当前流程并向上层传播
    if job["status"] != "done":  # 条件判定：状态，命中后进入对应处理分支
        raise BadRequestError("抽取任务尚未完成")  # 抛出异常：BadRequestError("抽取任务尚未完成")，中止当前流程并向上层传播
    doc = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id,classification FROM document WHERE id=:id AND deleted_at IS NULL"  # 设定 密级、浏览器文档对象：软删除时间
    ), {"id": job["document_id"]}).mappings().first()  # 执行调用：文档归属
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    doc_cls = int(doc["classification"] or 0)  # 设定 doc_cls：密级
    if doc_cls > max_clearance:  # 条件判定：最高密级权限，命中后进入对应处理分支
        raise ForbiddenError("密级超出权限")  # 抛出异常：ForbiddenError("密级超出权限")，中止当前流程并向上层传播

    if all_results or result_ids is None:  # 条件判定：all_results or result_ids is None:，命中后进入对应处理分支
        rows = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT * FROM extraction_result WHERE job_id=:j AND conforms=1 ORDER BY id"),  # 设定 抽取候选结果表：七要素合规校验
            {"j": job_id}, # 按业务契约完成当前步骤处理
        ).mappings().all() # 调用 all：执行对应业务步骤
    else:  # 兜底分支：上述条件均未命中时执行
        ids = [int(x) for x in result_ids] # 调用 int：转换为整数
        if not ids:  # 条件判定：not ids:，命中后进入对应处理分支
            return {"promoted": 0, "skipped": 0, "alreadyPromoted": 0, "instanceCount": 0}  # 返回已提升数量、已提升为正式知识实例，作为本步骤输出
        marks = ",".join(f":r{i}" for i in range(len(ids))) # 调用 len：获取集合长度
        rows = db.execute(text( # 调用 text：执行对应业务步骤
            f"SELECT * FROM extraction_result WHERE job_id=:j AND conforms=1 AND id IN ({marks}) ORDER BY id"),  # 设定 抽取候选结果表：七要素合规校验
            {"j": job_id, **{f"r{i}": v for i, v in enumerate(ids)}}, # 调用 enumerate：带序号遍历集合
        ).mappings().all() # 调用 all：执行对应业务步骤

    existing = {int(r[0]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT result_id FROM instance WHERE result_id IS NOT NULL AND deleted_at IS NULL")  # 执行调用：软删除时间、知识实例
    ).all()} # 调用 all：执行对应业务步骤
    promoted = skipped = already = merged = 0  # 设定提升、跳过、已存在与同义合并计数
    # 同一文档内相同名称/要素类型的候选只提升一次，避免规则通道在大量段落重复命中
    # 同一术语时产生数万重复实例；被合并候选仍保留在抽取结果与证据表中可逐条追溯。
    seen_keys: set[tuple] = set()  # 同版本去重键集合：(版本, 名称, 要素类型, DM2 数据组)
    for row in rows:  # 遍历处理：row in rows:，逐项执行下方逻辑
        rid = int(row["id"]) # 调用 int：转换为整数
        if rid in existing:  # 条件判定：rid in existing:，命中后进入对应处理分支
            already += 1 # 传入 already + 参数
            continue # 按业务契约完成当前步骤处理
        ev = db.execute(text("SELECT COUNT(*) FROM evidence WHERE result_id=:r"), {"r": rid}).scalar_one()  # 设定 ev：证据锚点
        if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
            skipped += 1 # 传入 skipped + 参数
            continue # 按业务契约完成当前步骤处理
        payload = json.loads(row["payload_json"] or "{}")  # 解析真实候选载荷用于去重
        label = str(payload.get("label") or "").strip().lower()  # 规范化实例名称
        dedup_key = (int(job["version_id"]), label,  # 同版本同名去重
                     str(payload.get("elementType") or ""),  # 同要素类型
                     str(payload.get("dm2Group") or ""))  # 同 DM2 数据组
        if not label or dedup_key in seen_keys:  # 无名称或同版本重复概念
            merged += 1  # 累计同义合并的候选数
            continue  # 跳过重复实例，原始候选与证据仍完整保留
        seen_keys.add(dedup_key)  # 记录已提升概念
        iid = review_service.promote_result(  # 设定 iid：候选复核提升服务
            db, dict(row), classification=doc_cls, version_id=job["version_id"])  # 设定 密级：版本归属
        db.execute(text("UPDATE extraction_result SET review_status='approved' WHERE id=:id"), {"id": rid})  # 写入数据库：抽取候选结果表、复核状态
        lifecycle_service.on_review_approved(db, "instance", iid, reviewer_id=user_id)  # 设定 生命周期服务、复核人标识：操作人标识
        instance_repo.set_lifecycle_state(db, iid, "approved")  # 执行调用：知识实例仓储
        existing.add(rid) # 调用 add：执行对应业务步骤
        promoted += 1  # 设定 已提升为正式知识实例：已提升为正式知识实例
    result = {"promoted": promoted, "skipped": skipped,  # 设定 结果：已提升为正式知识实例
              "alreadyPromoted": already, "merged": merged,  # 同义候选合并数（证据仍可追溯）
              "instanceCount": promoted}  # 处理已提升数量、已提升为正式知识实例
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "extraction_results_to_instances", "extraction_job",  # 处理抽取任务表、操作人名称、操作人标识
        resource_id=str(job_id), after=result, clearance=doc_cls,  # 设定 resource_id：密级权限、结果
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出

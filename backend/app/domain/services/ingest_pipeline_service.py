"""新文档导入即全链路自动加工编排（M37）。

上线目标：用户导入任意条令文本后，系统自动闭环以下能力，无需人工逐步触发，
也不依赖外部脚本或定制开发：
1. 画像抽取与自动确认（管理属性回填）
2. 规范化分段与证据锚点校验
3. 术语对齐（基于标准术语集与运行术语库）
4. 通用要素抽取（严格依据 L1 领域本体与 DM2 R01~R37 契约）
5. 合规候选提升为正式知识实例（四维归属、证据锚点、生命周期）
6. 真实实例关系重建（证据同段共现 + DM2 本体边派生）
7. 视图投影、语义网、智能问答实时读取同一真实库，直接反馈新数据

所有步骤幂等且可追溯，失败时保留已完成步骤并记录明确错误，不产生演示数据。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import json  # 解析抽取任务进度 JSON

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.core.errors import BadRequestError, NotFoundError  # 统一业务异常
from app.domain.services import (  # 复用既有领域服务，避免重复实现
    alignment_service,  # 术语对齐服务
    audit_service,  # 审计留痕服务
    bilingual_label_service,  # 权威中文标准名回填服务
    doctrine_statement_service,  # 规定级条令知识条目构建服务
    document_service,  # 文档与画像服务
    extraction_service,  # 基于领域本体的要素抽取服务
    instance_anchor_service,  # M42：实例主类锚点治理（防止全部落入 Goals）
    instance_relation_service,  # 真实实例关系服务（M42 证据门控）
    translation_service,  # 真实翻译通道服务（ollama/cloud/rule 三级降级）
    view_coverage_service,  # 视图真实关系挂接服务
)
from app.infrastructure.repositories import document_repo  # 文档仓储


def _latest_version(db: Session, document_id: int) -> dict:  # 定位最新文档版本
    """返回文档最新版本，缺失时抛出明确业务错误。"""
    row = db.execute(  # 读取最新版本
        text("SELECT * FROM document_version WHERE document_id=:d ORDER BY version_no DESC, id DESC LIMIT 1"),
        {"d": document_id},  # 绑定文档编号
    ).mappings().first()  # 取单行映射
    if not row:  # 版本不存在
        raise NotFoundError("文档无版本，无法加工")  # 明确拒绝
    return dict(row)  # 返回可变字典


def _paragraph_count(db: Session, version_id: int) -> int:  # 统计已解析段落
    """统计该版本已落库的真实段落数。"""
    return int(db.execute(  # 查询段落总数
        text("SELECT COUNT(*) FROM paragraph WHERE version_id=:v"),  # 统计语句
        {"v": version_id},  # 绑定版本编号
    ).scalar_one())  # 取得标量结果


def _ensure_confirmed_profile(db: Session, *, document_id: int, version_id: int,
                              user_id: int, user_name: str, max_clearance: int) -> dict:
    """画像未确认时自动重抽并确认，达标才继续下游。"""
    profile = document_repo.get_profile(db, version_id)  # 读取当前画像
    if profile and profile.get("profile_status") == "confirmed":  # 已确认直接复用
        return {"status": "confirmed", "autoExtracted": False}  # 返回现状
    result = document_service.extract_profile_for_document(  # 自动重抽画像并回填管理属性
        db, document_id=document_id, confirm=True,  # 达标即自动确认
        user_id=user_id, user_name=user_name, max_clearance=max_clearance,  # 操作人与密级权限
    )  # 取得重抽结果
    status = (result.get("profile") or {}).get("profileStatus")  # 读取确认状态
    if status != "confirmed":  # 画像仍不达标
        raise BadRequestError("画像未达自动确认阈值，请先在文档管理→管理属性确认画像")  # 明确门禁
    return {"status": status, "autoExtracted": True, "docNo": result.get("docNo")}  # 返回画像摘要


def run_for_document(db: Session, *, document_id: int, version_id: int | None = None,
                     user_id: int, user_name: str, max_clearance: int,
                     ontology_scope: dict | None = None,
                     translate_first: bool = False, translate_limit: int = 30) -> dict:
    """一键执行导入后全链路加工，返回每步真实统计与最终状态。"""
    ver = _latest_version(db, document_id) if version_id is None else document_repo.get_version(db, version_id)
    if not ver or ver["document_id"] != document_id:  # 版本归属校验
        raise NotFoundError("文档版本不存在")  # 明确拒绝
    vid = int(ver["id"])  # 规范化版本编号
    doc = db.execute(  # 校验文档存在与密级
        text("SELECT id,classification FROM document WHERE id=:id AND deleted_at IS NULL"),
        {"id": document_id},
    ).mappings().first()
    if not doc:  # 文档不存在或已删除
        raise NotFoundError("文档不存在")  # 明确拒绝
    if int(doc["classification"] or 0) > max_clearance:  # 密级鉴权
        from app.core.errors import ForbiddenError  # 引入权限异常
        raise ForbiddenError("密级超出权限")  # 明确拒绝

    steps: dict[str, object] = {}  # 各步骤真实统计
    steps["profile"] = _ensure_confirmed_profile(  # 步骤1：画像确认
        db, document_id=document_id, version_id=vid,  # 文档与版本
        user_id=user_id, user_name=user_name, max_clearance=max_clearance,  # 操作人与权限
    )  # 写入画像结果

    # 步骤2：解析分段（下游已有证据时服务内部幂等跳过，不破坏锚点）
    parsed = document_service.parse_structure(  # 调用解析分段
        db, document_id=document_id, version_id=vid,  # 文档与版本
        idempotency_key=f"pipeline:parse:v{vid}",  # 确定性幂等键
        user_id=user_id, user_name=user_name,  # 操作人
    )  # 取得解析结果
    steps["parse"] = {"paragraphCount": parsed.get("paragraphCount", _paragraph_count(db, vid)),
                      "idempotent": parsed.get("idempotent", False)}  # 记录段落统计

    # 步骤2.5：可选「先译后抽」——真实模型生成段落译文，原文证据锚点始终保留
    prefer_zh = False  # 默认按原文证据扫描
    if translate_first:  # 用户显式开启译文先行
        cap = max(1, min(int(translate_limit), 300))  # 单文档译文上限，避免异常长文阻塞
        tr = translation_service.generate(  # 调用三级降级翻译链
            db, document_id=document_id, version_id=vid,  # 文档与版本
            target_lang="zh", method="auto",  # 自动选择 ollama/cloud，规则仅兜底
            limit=cap,  # 限量控制导入耗时
            user_id=user_id, user_name=user_name,  # 操作人
        )  # 取得真实翻译通道统计
        prefer_zh = str(tr.get("channel") or "") in ("ollama", "cloud")  # 仅真实模型译文用于中文对齐
        steps["translation"] = {k: tr.get(k) for k in ("generated", "channel", "avgConfidence", "model")}
        steps["translation"]["preferZh"] = prefer_zh  # 明确是否真正按中文译文抽取
        if not prefer_zh:  # 无真实模型时如实说明，不把规则伪译文当中文主链路
            steps["translation"]["reason"] = "未接入真实翻译模型，维持原文证据链路"
    else:  # 默认保留原文证据链路，不阻塞导入
        steps["translation"] = {"enabled": False, "reason": "默认原文证据锚定；可在文档管理生成 AI 译文或在全链路开启先译后抽"}  # 明确说明

    mode_tag = ":zh" if prefer_zh else ""  # 译文先行使用独立幂等键，避免复用原文结果
    # 步骤3：术语对齐（严格基于标准术语集与运行术语库）
    aligned = alignment_service.analyze(  # 调用术语对齐
        db, document_id=document_id,  # 文档编号
        idempotency_key=f"pipeline:align:v{vid}{mode_tag}",  # 确定性幂等键
        user_id=user_id, user_name=user_name,  # 操作人
        prefer_zh=prefer_zh,  # 采用可信中文译文扫描
    )  # 取得对齐统计
    steps["alignment"] = {"candidates": aligned.get("total", 0),
                          "termDictSize": aligned.get("term_dict_size", 0),
                          "preferZh": prefer_zh}  # 记录对齐统计

    # 步骤4：依据领域本体执行通用要素抽取
    job = extraction_service.create_job(  # 创建并执行抽取任务
        db, document_id=document_id, version_id=vid,  # 文档与版本
        idempotency_key=f"pipeline:extract:v{vid}{mode_tag}",  # 确定性幂等键
        user_id=user_id, user_name=user_name,  # 操作人
        ontology_scope=ontology_scope,  # 可选的本体范围过滤
        prefer_zh=prefer_zh,  # 采用可信中文译文扫描
    )  # 取得抽取任务
    progress = json.loads(job.get("progress_json") or "{}")  # 解析抽取任务真实进度
    steps["extraction"] = {"jobId": job["id"], "channel": job.get("channel_used"),
                           **progress}  # 记录抽取统计

    # 步骤5：合规候选自动提升为正式知识实例（带四维归属与证据锚点）
    promoted = extraction_service.save_extraction_results_to_instances(  # 提升为知识实例
        db, job_id=job["id"], all_results=True,  # 全部合规候选
        user_id=user_id, user_name=user_name, max_clearance=max_clearance,  # 操作人与权限
    )  # 取得提升统计
    steps["instances"] = promoted  # 记录实例统计
    steps["instanceAnchors"] = instance_anchor_service.ensure(db)  # 按真实侧面选定主类锚点

    # 步骤6：重建证据门控的真实实例关系，使 52 视图/语义网/问答即时反映新实例
    rels = instance_relation_service.rebuild(db)  # 重建实例关系
    steps["relations"] = rels  # 记录关系统计
    steps["viewCoverage"] = view_coverage_service.rebuild_views(db)  # 按真实主类与证据关系重算视图归属
    steps["bilingualLabels"] = bilingual_label_service.ensure(db)  # 回填权威中文标准名
    # 步骤7：规定级条令知识条目自动构建（五槽 + 原文证据锚点 + 实例挂接）
    steps["statements"] = doctrine_statement_service.build_for_document(
        db, document_id=document_id, version_id=vid,  # 限定当前文档版本
        user_id=user_id, user_name=user_name, max_clearance=max_clearance,  # 操作人与密级
        audit=False,  # 全链路统一审计，避免重复日志
    )

    result = {  # 汇总全链路结果
        "documentId": document_id, "versionId": vid,  # 文档与版本
        "status": "ready",  # 真实数据已就绪
        "steps": steps,  # 各步骤统计
        "feedback": "52 视图、语义网、条令知识条目与智能问答已同步真实数据",  # 反馈说明
    }  # 结束汇总
    audit_service.record(  # 记录全链路加工审计
        db, user_id, user_name, "ingest_pipeline_run", "document",  # 操作与对象
        resource_id=str(document_id), after=result,  # 审计结果
        clearance=int(doc["classification"] or 0),  # 密级
    )  # 审计完成
    db.commit()  # 原子提交全链路结果
    return result  # 返回汇总

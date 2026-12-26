"""条令知识条目端点（M41：规定级知识的检索、问答、修订与重建）。"""
from __future__ import annotations  # 延迟注解求值

from fastapi import APIRouter, Depends, Query  # 路由与依赖注入
from pydantic import BaseModel  # 请求模型
from sqlalchemy.orm import Session  # 会话类型

from app.api.deps import CurrentUser, require_role_at_least  # 鉴权依赖
from app.core.errors import ok  # 统一响应包装
from app.db.session import get_db  # 数据库会话工厂
from app.domain.services import doctrine_statement_service as dss  # 条令知识条目服务

router = APIRouter(prefix="/statements", tags=["statement"])  # 路由前缀


class StatementPatch(BaseModel):  # 条目修订请求体
    subject: str | None = None  # 执行主体槽位
    task: str | None = None  # 任务行动槽位
    rule: str | None = None  # 遵循规则槽位
    condition: str | None = None  # 环境条件槽位
    effect: str | None = None  # 预期效果槽位
    normativeStrength: str | None = None  # 规范强度
    polarity: str | None = None  # 极性
    basis: str | None = None  # 依据出处
    timing: str | None = None  # 时机阶段
    location: str | None = None  # 空间地域
    target: str | None = None  # 作用对象
    means: str | None = None  # 手段资源
    exceptions: str | None = None  # 约束例外
    measure: str | None = None  # 量化指标
    command: str | None = None  # 指挥协同
    status: str | None = None  # 状态：auto/confirmed/edited/disabled


class StatementBuild(BaseModel):  # 条目重建请求体
    documentId: int | None = None  # 指定文档编号，空表示全库重建


class StatementQuestion(BaseModel):  # 自然语言查询请求体
    question: str  # 用户问题
    limit: int = 12  # 返回条目上限


@router.get("/stats")  # 条目规模统计，必须先于 /{statement_id}
def statement_stats(  # 统计真实条目规模与槽位覆盖
    db: Session = Depends(get_db),  # 注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("analyst")),  # 最低角色
):
    return ok(dss.stats(db))  # 返回统计


@router.post("/query")  # 自然语言解析为五槽并检索规定级条目
def statement_query(  # 按自然语言问题检索条令规定
    body: StatementQuestion,  # 查询请求体
    db: Session = Depends(get_db),  # 注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("analyst")),  # 最低角色
):
    return ok(dss.query_from_question(db, body.question,  # 解析并检索
                                      max_clearance=user.max_clearance,  # 密级权限
                                      limit=body.limit))  # 条目上限


@router.post("/build")  # 手动重建单文档或全库规定级条目
def statement_build(  # 从真实段落重建条令知识条目
    body: StatementBuild | None = None,  # 可选文档编号
    db: Session = Depends(get_db),  # 注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("engineer")),  # 工程角色
):
    body = body or StatementBuild()  # 空请求体按全库处理
    if body.documentId:  # 指定文档
        result = dss.build_for_document(db, document_id=int(body.documentId),  # 单文档构建
                                        user_id=user.id, user_name=user.username,  # 操作人
                                        max_clearance=user.max_clearance)  # 权限
    else:  # 全库构建
        result = dss.build_all(db, user_id=user.id, user_name=user.username,  # 全库构建
                               max_clearance=user.max_clearance)  # 权限
    return ok(result)  # 返回真实构建统计


@router.get("")  # 结构化五槽检索
def list_statements(  # 按五槽与文档条件检索条目
    subject: str | None = None,  # 执行主体
    task: str | None = None,  # 任务行动
    rule: str | None = None,  # 遵循规则
    condition: str | None = None,  # 环境条件
    effect: str | None = None,  # 预期效果
    docNo: str | None = None,  # 条令文号
    keyword: str | None = None,  # 原文关键词
    grade: str | None = None,  # 质量等级
    status: str | None = None,  # 复核状态
    instanceId: int | None = None,  # 关联知识实例反查
    normativeStrength: str | None = None,  # 规范强度：mandatory/recommended/permissive/prohibitive
    polarity: str | None = None,  # 极性：positive/negative
    basis: str | None = None,  # 依据出处
    timing: str | None = None,  # 时机阶段
    location: str | None = None,  # 空间地域
    target: str | None = None,  # 作用对象
    means: str | None = None,  # 手段资源
    exceptions: str | None = None,  # 约束例外
    measure: str | None = None,  # 量化指标
    command: str | None = None,  # 指挥协同
    page: int = Query(1, ge=1),  # 页码
    limit: int = Query(20, ge=1, le=100),  # 每页条数
    db: Session = Depends(get_db),  # 注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("analyst")),  # 最低角色
):
    ext = {"normative_strength": normativeStrength, "polarity": polarity,  # 强度与极性
           "basis": basis, "timing": timing, "location": location, "target": target,  # 扩展维度
           "means": means, "exceptions": exceptions, "measure": measure, "command": command}
    return ok(dss.query(db, subject=subject, task=task, rule=rule,  # 五槽
                        condition=condition, effect=effect, doc_no=docNo,  # 环境与文号
                        keyword=keyword, grade=grade, status=status,  # 关键词与分级
                        instance_id=instanceId, max_clearance=user.max_clearance,  # 实例与密级
                        page=page, limit=limit, **ext))  # 分页与扩展维度


@router.get("/{statement_id}")  # 条目详情
def get_statement(  # 读取单条条令知识条目
    statement_id: int,  # 条目编号
    db: Session = Depends(get_db),  # 注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("analyst")),  # 最低角色
):
    return ok(dss.get(db, statement_id))  # 返回详情


@router.patch("/{statement_id}")  # 人工修订或确认条目
def patch_statement(  # 修订五槽或状态
    statement_id: int,  # 条目编号
    body: StatementPatch,  # 修订请求体
    db: Session = Depends(get_db),  # 注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("analyst")),  # 分析角色
):
    ext = {"normative_strength": body.normativeStrength, "polarity": body.polarity,  # 强度与极性
           "basis": body.basis, "timing": body.timing, "location": body.location,  # 扩展维度
           "target": body.target, "means": body.means, "exceptions": body.exceptions,
           "measure": body.measure, "command": body.command}
    return ok(dss.update(db, statement_id=statement_id,  # 执行修订
                         user_id=user.id, user_name=user.username,  # 操作人
                         subject=body.subject, task=body.task, rule=body.rule,  # 五槽
                         condition=body.condition, effect=body.effect,  # 环境与效果
                         status=body.status, **ext))  # 状态与扩展维度

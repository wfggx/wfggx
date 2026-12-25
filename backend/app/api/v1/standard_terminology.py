"""内部标准术语集 API：六类要素、DM2 关系契约与本体构建状态。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import (  # 引入 app.domain.services：标准术语主数据服务、候选译名服务
    standard_terminology_service as svc,  # 标准术语主数据服务
    term_translation_service as tts,  # 中文候选译名复核服务
)

router = APIRouter(prefix="/standard-terminology", tags=["standard-terminology"])  # 设定 路由：API 路由、标准


@router.get("/stats")  # 声明装饰器 @router.get：路由
def stats(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):  # 定义 stats：依赖注入
    return ok(svc.stats(db)) # 调用 stats：执行对应业务步骤


@router.get("/terms")  # 声明装饰器 @router.get：路由
def list_terms( # 调用 list_terms：执行对应业务步骤
    elementType: str | None = None,  # 设定 本体要素类型：本体要素类型
    search: str | None = None, # 接口入参 search，由调用方按契约传入
    page: int = Query(1, ge=1),  # 设定 页码：页码
    limit: int = Query(50, ge=1, le=200),  # 设定 分页上限：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    where, params = ["1=1"], {}  # 设定 请求参数：请求参数
    if elementType:  # 条件判定：本体要素类型，命中后进入对应处理分支
        where.append("s.element_type=:et")  # 设定 本体要素类型：本体要素类型
        params["et"] = elementType  # 设定 请求参数：本体要素类型
    if search:  # 条件判定：search:，命中后进入对应处理分支
        where.append("(s.canonical_zh LIKE :q OR s.canonical_en LIKE :q "  # 处理中文标准名、英文标准名
                     "OR s.term_code LIKE :q OR EXISTS (SELECT 1 FROM standard_term_alias a "  # 处理标准术语别名表
                     "WHERE a.term_id=s.id AND a.alias LIKE :q))") # 传入或设定 对应字段：别名
        params["q"] = f"%{search}%"  # 设定 请求参数：请求参数
    wsql = " AND ".join(where) # 调用 join：执行对应业务步骤
    total = int(db.execute(text(f"SELECT COUNT(*) FROM standard_term s WHERE {wsql}"), params).scalar_one())  # 设定 总条数：标准术语集主数据表、请求参数
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        f"SELECT s.*, (SELECT ontology_node_id FROM term_ontology_link l "  # 处理术语与本体节点关联表、本体节点锚点
        f"JOIN term t ON t.id=l.term_id WHERE t.standard_term_code=s.term_code LIMIT 1) AS node_id "  # 设定 运行术语库：标准术语编码
        f"FROM standard_term s WHERE {wsql} ORDER BY s.element_type, s.id "  # 处理标准术语集主数据表、本体要素类型
        f"LIMIT :lim OFFSET :off" # 按业务契约完成当前步骤处理
    ), {**params, "lim": limit, "off": (page - 1) * limit}).mappings().all()  # 执行调用：请求参数、分页上限、页码
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        aliases = [dict(a) for a in db.execute( # 调用 execute：执行数据库语句
            text("SELECT alias,language,alias_type FROM standard_term_alias WHERE term_id=:t"),  # 设定 标准术语别名表、别名：标准术语别名表、别名
            {"t": d["id"]}, # 按业务契约完成当前步骤处理
        ).mappings().all()] # 调用 all：执行对应业务步骤
        d["aliases"] = aliases # 传入 d["aliases"] 参数
        items.append(d)  # 执行调用：数据条目
    return ok({"items": items, "total": total, "page": page, "limit": limit})  # 返回数据条目、总条数、分页上限，作为本步骤输出


@router.get("/relations")  # 声明装饰器 @router.get：路由
def relations(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):  # 定义 relations：依赖注入
    return ok({"items": svc.dm2_contract(), "total": len(svc.dm2_contract())})  # 返回数据条目、总条数，作为本步骤输出


@router.post("/rebuild")  # 声明装饰器 @router.post：路由
def rebuild(db: Session = Depends(get_db),  # 定义 rebuild：依赖注入
            user: CurrentUser = Depends(require_role_at_least("engineer"))): # 接口入参 user，由调用方按契约传入
    return ok(svc.ensure_built(db, user_id=user.id, user_name=user.username))  # 返回操作人名称、操作人标识，作为本步骤输出


@router.get("/translation-candidates")  # 候选中文译名列表（机器候选，不直接覆盖权威主名）
def translation_candidates(  # 查询候选译名
    status: str = "draft",  # 复核状态筛选，空串表示全部
    page: int = Query(1, ge=1),  # 页码
    limit: int = Query(50, ge=1, le=200),  # 分页上限
    db: Session = Depends(get_db),  # 依赖注入
    user: CurrentUser = Depends(get_current_user),  # 当前用户
):
    """返回模型生成的中文译名候选与复核状态统计。"""
    return ok(tts.list_candidates(db, status=status, page=page, limit=limit))  # 返回结果


@router.post("/translation-candidates/generate")  # 真实模型批量生成候选译名
def generate_translation_candidates(  # 触发批量翻译入队
    limit: int = Query(50, ge=1, le=500),  # 单次处理条数
    db: Session = Depends(get_db),  # 依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")),  # 工程及以上角色
):
    """调用真实 Ollama 模型生成候选译名，仅入 draft 队列。"""
    return ok(tts.generate_candidates(db, limit=limit, user_id=user.id,
                                      user_name=user.username,
                                      max_clearance=user.max_clearance))  # 返回结果


@router.post("/translation-candidates/{candidate_id}/decide")  # 人工复核候选译名
def decide_translation_candidate(  # 批准或拒绝候选译名
    candidate_id: int,  # 候选编号
    decision: str = Query(..., pattern="^(approved|rejected)$"),  # 复核决策
    db: Session = Depends(get_db),  # 依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")),  # 工程及以上角色
):
    """批准才回写权威中文主名并回填实例；拒绝仅留痕。"""
    return ok(tts.decide(db, candidate_id=candidate_id, decision=decision,
                         user_id=user.id, user_name=user.username,
                         max_clearance=user.max_clearance))  # 返回结果

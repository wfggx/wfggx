"""DoDAF 视图真实关系挂接补齐（M38）。

问题背景：M37 已把 52 视图投影切换为真实数据，但 instance_view 只按
七要素角色与少量 element_type 固定挂接，导致部分"非缺口"视图即便在
真实实例关系表中已有对应 DM2 关系码，仍显示为 0。

本服务严格基于已存在的真实关系做视图归属补齐：
- 读取 dodaf_view.rel_codes_json 中的 DM2 关系码（R-06 规范为 R06）；
- 从 instance_relation 中筛选同码真实关系，把两端已有实例挂入该视图；
- 只写 instance_view 关联表，不新增实例、不新增关系、不生成演示数据；
- 明确标注为 gap 的视图不参与挂接，保持客观空态与缺口说明。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import json  # 解析视图关系码配置

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型


def _norm_rel_code(raw: str) -> str:
    """把视图配置中的 R-06 规范为本体关系码 R06。"""
    code = str(raw or "").strip().upper().replace("-", "")  # 去连字符并转大写
    return code  # 返回规范关系码


def _view_rel_codes(db: Session) -> list[tuple[str, list[str], str]]:
    """读取所有非缺口视图的关系码配置与覆盖类型。"""
    rows = db.execute(text(  # 查询视图定义
        "SELECT code, rel_codes_json, coverage FROM dodaf_view "  # 视图码、关系码、覆盖标签
        "WHERE coverage != 'gap' ORDER BY code"  # 缺口视图保持客观空态
    )).mappings().all()  # 取映射行
    out: list[tuple[str, list[str], str]] = []  # 结果列表
    for r in rows:  # 遍历视图
        try:  # 容错解析 json
            raw = json.loads(r["rel_codes_json"] or "[]")  # 解析关系码数组
        except (ValueError, TypeError):  # 非法配置视作空
            raw = []  # 容错为空列表
        codes = [_norm_rel_code(x) for x in raw if _norm_rel_code(x)]  # 规范化关系码
        out.append((str(r["code"]), codes, str(r["coverage"])))  # 收集视图配置
    return out  # 返回视图配置清单


def project_views(db: Session) -> dict:
    """用真实实例关系补齐视图挂接，返回变更统计。"""
    added = 0  # 新增挂接计数
    touched_views: list[str] = []  # 发生变化的视图
    for code, codes, _coverage in _view_rel_codes(db):  # 遍历非缺口视图
        if not codes:  # 无关系码定义不臆造挂接
            continue  # 跳过
        marks = ",".join(f":c{i}" for i in range(len(codes)))  # 构造参数占位
        params = {f"c{i}": c for i, c in enumerate(codes)}  # 绑定关系码参数
        params["vc"] = code  # 绑定视图码
        rows = db.execute(text(  # 读取同码真实关系两端实例
            f"SELECT DISTINCT r.source_id, r.target_id FROM instance_relation r "  # 真实实例关系
            f"JOIN instance s ON s.id=r.source_id AND s.deleted_at IS NULL "  # 源实例有效
            f"JOIN instance t ON t.id=r.target_id AND t.deleted_at IS NULL "  # 目标实例有效
            f"WHERE r.relation_code IN ({marks})"  # 按视图定义的关系码筛选
        ), params).all()  # 取得关系行
        before = db.execute(text("SELECT COUNT(*) FROM instance_view WHERE view_code=:vc"),
                            {"vc": code}).scalar_one()  # 记录挂接前数量
        for src, dst in rows:  # 逐条关系挂接两端实例
            for iid in (int(src), int(dst)):  # 两端实例
                db.execute(text(  # 幂等写入视图归属
                    "INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"
                ), {"i": iid, "v": code})  # 绑定参数
        after = db.execute(text("SELECT COUNT(*) FROM instance_view WHERE view_code=:vc"),
                           {"vc": code}).scalar_one()  # 记录挂接后数量
        if after > before:  # 有真实新增
            added += int(after - before)  # 累计新增
            touched_views.append(code)  # 记录视图
    db.commit()  # 提交挂接变更
    return {"addedLinks": added, "views": touched_views}  # 返回统计


def ensure(db: Session) -> dict:
    """幂等自举入口：启动与导入全链路末尾调用，不改变既有人工修订。"""
    return project_views(db)  # 复用挂接逻辑

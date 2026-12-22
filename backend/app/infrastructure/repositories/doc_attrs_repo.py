"""文档管理属性仓储：属性读写 + 画像标签。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.infrastructure.repositories.repo_common import _now  # 引入 app.infrastructure.repositories.repo_common：提供本模块所需的基础能力

_ATTR_FIELDS = { # 定义模块级常量 _ATTR_FIELDS，约束处理边界
    "title": "title", "doc_no": "doc_no", "revision_no": "revision_no",  # 处理版本号、标题
    "issuing_org": "issuing_org", "effective_from": "effective_from", # 映射 issuing_org → issuing_org", "effective_from": "effective_from，用于筛选与中文展示
    "effective_to": "effective_to", "language": "language", # 映射 effective_to → effective_to", "language": "language，用于筛选与中文展示
    "classification": "classification",  # 处理密级
}


def get_attributes(db: Session, document_id: int) -> dict | None:  # 定义 get_attributes：文档归属
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL"), {"id": document_id}  # 设定 浏览器文档对象：文档归属、软删除时间
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    ver = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document_version WHERE document_id=:d "  # 设定 文档版本表、文档归属：文档版本表、文档归属
             "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}  # 处理文档归属
    ).first() # 调用 first：执行对应业务步骤
    profile = None # 设定 profile：保存当前步骤处理结果
    if ver:  # 条件判定：ver:，命中后进入对应处理分支
        prow = db.execute( # 调用 execute：执行数据库语句
            text("SELECT domain_tags_json,business_types_json,level_tags_json FROM doctrine_profile " # 调用 text：执行对应业务步骤
                 "WHERE version_id=:v"), {"v": ver[0]}  # 设定 版本归属：版本归属
        ).mappings().first() # 调用 first：执行对应业务步骤
        if prow:  # 条件判定：prow:，命中后进入对应处理分支
            profile = { # 设定 profile：保存当前步骤处理结果
                "domainTags": json.loads(prow["domain_tags_json"] or "[]"), # 映射 domainTags → json.loads(prow["domain_tags_json"] or "[]")，用于筛选与中文展示
                "businessTypes": json.loads(prow["business_types_json"] or "[]"), # 映射 businessTypes → json.loads(prow["business_types_json"] or "[]")，用于筛选与中文展示
                "levelTags": json.loads(prow["level_tags_json"] or "[]"), # 映射 levelTags → json.loads(prow["level_tags_json"] or "[]")，用于筛选与中文展示
            }
    return { # 返回当前计算或渲染结果
        "id": d["id"], "title": d["title"], "docNo": d.get("doc_no"),  # 处理标题
        "revisionNo": d.get("revision_no"), "issuingOrg": d.get("issuing_org"),  # 处理版本号
        "effectiveFrom": d.get("effective_from"), "effectiveTo": d.get("effective_to"), # 映射 effectiveFrom → d.get("effective_from"), "effectiveTo": d.get("effective_to")，用于筛选与中文展示
        "language": d.get("language"), "classification": d["classification"],  # 处理密级
        "fmt": d["fmt"], "pageCount": d.get("page_count"), # 映射 fmt → d["fmt"], "pageCount": d.get("page_count")，用于筛选与中文展示
        "versionId": ver[0] if ver else None,  # 处理版本标识
        "tags": profile or {"domainTags": [], "businessTypes": [], "levelTags": []}, # 映射 tags → profile or {"domainTags": [], "businessTypes": [], "levelTags": []}，用于筛选与中文展示
    }


def patch_attributes(db: Session, document_id: int, data: dict) -> dict | None:  # 定义 patch_attributes：文档归属
    sets, params = [], {"id": document_id}  # 设定 请求参数：文档归属
    for key, col in _ATTR_FIELDS.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        if key in data and data[key] is not None:  # 条件判定：key in data and data[key] is not None:，命中后进入对应处理分支
            sets.append(f"{col}=:{key}") # 调用 append：追加条目到集合
            params[key] = data[key]  # 设定 请求参数：请求参数
    if sets:  # 条件判定：sets:，命中后进入对应处理分支
        sets.append("updated_at=:ua")  # 设定 更新时间：更新时间
        params["ua"] = _now()  # 设定 请求参数：请求参数
        db.execute(text(f"UPDATE document SET {','.join(sets)} WHERE id=:id"), params)  # 写入数据库：浏览器文档对象、请求参数
    tag_fields = {k: data[k] for k in ("domain_tags", "business_types", "level_tags") if k in data and data[k] is not None} # 调用 in：执行对应业务步骤
    if tag_fields:  # 条件判定：tag_fields:，命中后进入对应处理分支
        ver = db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM document_version WHERE document_id=:d "  # 设定 文档版本表、文档归属：文档版本表、文档归属
                 "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}  # 处理文档归属
        ).first() # 调用 first：执行对应业务步骤
        if ver:  # 条件判定：ver:，命中后进入对应处理分支
            cols = { # 设定 cols：保存当前步骤处理结果
                "domain_tags": "domain_tags_json", "business_types": "business_types_json", # 映射 domain_tags → domain_tags_json", "business_types": "business_types_json，用于筛选与中文展示
                "level_tags": "level_tags_json", # 映射 level_tags → level_tags_json，用于筛选与中文展示
            }
            tsets, tparams = [], {"v": ver[0]} # 传入 tsets, tparams 参数
            for k, v in tag_fields.items():  # 遍历处理：数据条目，逐项执行下方逻辑
                tsets.append(f"{cols[k]}=:{k}") # 调用 append：追加条目到集合
                tparams[k] = json.dumps(v, ensure_ascii=False) # 调用 dumps：将对象序列化为 JSON
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text(f"UPDATE doctrine_profile SET {','.join(tsets)}, updated_at=:ua WHERE version_id=:v"),  # 设定 更新时间：版本归属
                {**tparams, "ua": _now()}, # 调用 _now：执行对应业务步骤
            )
    return get_attributes(db, document_id)  # 返回文档归属，作为本步骤输出

"""标准术语集与 DM2 领域本体构建服务（M32 根基层）。

业务闭环：
1. 内部标准术语集（中英双语 + 六类本体要素：实体/关系/规则/公理/函数/动作）
   -> standard_term / standard_term_alias；
2. 同步进 term / term_alt_label，让现有对齐、术语管理、定向抽取全部共享同一锚点；
3. 依托 DM2 基础本体（12 数据组 + R01~R37 关系契约）构建 L1 领域本体节点与
   语义边，节点不冻结，可在语义网/52 视图中查看、修订、校核后回写；
4. 为抽取链路提供统一词典索引（含中英 surface、别名、要素类型、DM2 归属与关系域值）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from functools import lru_cache  # 引入 functools：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.domain.services import audit_service  # 引入 app.domain.services：审计服务
from app.domain.services.dm2_foundation_service import GROUP_ALIAS as _DM2_GROUP_ALIAS, normalize_group  # 引入 app.domain.services.dm2_foundation_service：提供本模块所需的基础能力
from app.domain.services.term_match import build_pattern, normalize_key  # 引入 app.domain.services.term_match：提供本模块所需的基础能力

_DATA_DIR = Path(__file__).resolve().parents[3] / "data" # 定义模块级常量 _DATA_DIR，约束处理边界
_CATALOG = _DATA_DIR / "standard_terminology.json" # 定义模块级常量 _CATALOG，约束处理边界
_DM2_CONTRACT = _DATA_DIR / "foundation_relations_37.json" # 定义模块级常量 _DM2_CONTRACT，约束处理边界

ELEMENT_TYPES = { # 定义模块级常量 ELEMENT_TYPES，约束处理边界
    "entity": "实体", "relation": "关系", "rule": "规则", # 处理关系、实体要素、规则通道
    "axiom": "公理", "function": "函数", "action": "动作",  # 处理函数要素、动作要素、公理要素
}

# DM2 契约域值词 → L0 12 数据组（唯一权威映射见 dm2_foundation_service）
_GROUP_ALIAS = {k: (v if v != "*" else "") for k, v in _DM2_GROUP_ALIAS.items()}


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


@lru_cache(maxsize=1)  # 声明装饰器 @lru_cache：附加路由、校验或缓存等横切能力
def load_catalog() -> dict: # 调用 load_catalog：执行对应业务步骤
    if not _CATALOG.exists():  # 条件判定：not _CATALOG.exists():，命中后进入对应处理分支
        return {"version": "0", "total": 0, "terms": []}  # 返回版本、总条数，作为本步骤输出
    return json.loads(_CATALOG.read_text(encoding="utf-8")) # 调用 read_text：读取文件内容


@lru_cache(maxsize=1)  # 声明装饰器 @lru_cache：附加路由、校验或缓存等横切能力
def dm2_contract() -> dict[str, dict]: # 调用 dm2_contract：执行对应业务步骤
    """R01~R37 → {name, labelZh, domainGroups, rangeGroups}。"""
    if not _DM2_CONTRACT.exists():  # 条件判定：not _DM2_CONTRACT.exists():，命中后进入对应处理分支
        return {} # 返回当前计算或渲染结果
    raw = json.loads(_DM2_CONTRACT.read_text(encoding="utf-8")) # 调用 read_text：读取文件内容
    out: dict[str, dict] = {} # 接口入参 out，由调用方按契约传入
    for rec in raw.get("records", []):  # 遍历处理：rec in raw.get("records", []):，逐项执行下方逻辑
        dr = rec.get("domainRange", "") # 调用 get：按键读取字段值
        left, _, right = dr.partition("→") # 调用 partition：执行对应业务步骤
        if "→" not in dr:  # 条件判定："→" not in dr:，命中后进入对应处理分支
            left, _, right = dr.partition("↔") # 调用 partition：执行对应业务步骤
        out[rec["relationId"]] = { # 传入或设定 对应字段：按业务契约赋值
            "name": rec.get("name", ""),  # 处理名称
            "labelZh": rec.get("labelZh", ""),  # 处理中文标签
            "domainRange": dr, # 映射 domainRange → dr，用于筛选与中文展示
            "domainGroups": _parse_groups(left), # 映射 domainGroups → _parse_groups(left)，用于筛选与中文展示
            "rangeGroups": _parse_groups(right), # 映射 rangeGroups → _parse_groups(right)，用于筛选与中文展示
        }
    return out # 返回当前计算或渲染结果


def _parse_groups(raw: str) -> list[str]: # 调用 _parse_groups：执行对应业务步骤
    tokens = re.split(r"[/、,，]+", raw or "") # 调用 split：执行对应业务步骤
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    for tok in tokens:  # 遍历处理：tok in tokens:，逐项执行下方逻辑
        tok = tok.strip() # 调用 strip：执行对应业务步骤
        g = _GROUP_ALIAS.get(tok) # 调用 get：按键读取字段值
        if g and g not in out:  # 条件判定：g and g not in out:，命中后进入对应处理分支
            out.append(g) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def _l0_groups(db: Session) -> dict[str, int]: # 调用 _l0_groups：执行对应业务步骤
    return {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT data_group,id FROM ontology_node WHERE layer='L0' AND data_group IS NOT NULL")  # 设定 本体节点表、DM2 数据组：DM2 数据组
    ).all()} # 调用 all：执行对应业务步骤


def _l1_by_code(db: Session) -> dict[str, int]: # 调用 _l1_by_code：执行对应业务步骤
    return {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT standard_term_code,id FROM ontology_node WHERE standard_term_code IS NOT NULL")  # 执行调用：标准术语编码、本体节点表
    ).all()} # 调用 all：执行对应业务步骤


def _upsert_standard_term(db: Session, t: dict) -> int: # 调用 _upsert_standard_term：执行对应业务步骤
    now = _now() # 调用 _now：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM standard_term WHERE term_code=:c"), {"c": t["termCode"]}  # 设定 标准术语集主数据表：标准术语集主数据表
    ).first() # 调用 first：执行对应业务步骤
    if row:  # 条件判定：row:，命中后进入对应处理分支
        tid = int(row[0]) # 调用 int：转换为整数
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE standard_term SET canonical_zh=:z,canonical_en=:e,element_type=:et,"  # 设定 标准术语集主数据表、中文标准名：本体要素类型、英文标准名
                 "dm2_group=:g,dm2_relation_code=:rc,semantic_role=:sr,definition_zh=:df,"  # 设定 "dm2_group：语义角色码
                 "source_ref=:sf,updated_at=:ua WHERE id=:id"),  # 设定 "source_ref：更新时间
            {"z": t["canonicalZh"], "e": t["canonicalEn"], "et": t["elementType"],  # 处理本体要素类型
             "g": t.get("dm2Group"), "rc": t.get("dm2RelationCode"), # 映射 g → t.get("dm2Group"), "rc": t.get("dm2RelationCode")，用于筛选与中文展示
             "sr": t.get("semanticRole", "SR-01"), "df": t.get("definitionZh"), # 映射 sr → t.get("semanticRole", "SR-01"), "df": t.get("definitionZh")，用于筛选与中文展示
             "sf": t.get("sourceRef"), "ua": now, "id": tid},  # 处理来源引用
        )
    else:  # 兜底分支：上述条件均未命中时执行
        r = db.execute( # 调用 execute：执行数据库语句
            text("INSERT INTO standard_term(term_code,canonical_zh,canonical_en,element_type,"  # 处理标准术语集主数据表、本体要素类型、中文标准名、英文标准名
                 "dm2_group,dm2_relation_code,semantic_role,definition_zh,source_ref,status,"  # 处理语义角色码、状态
                 "classification,created_at,updated_at) "  # 处理密级、创建时间、更新时间
                 "VALUES(:c,:z,:e,:et,:g,:rc,:sr,:df,:sf,'standard',0,:ca,:ua)"),  # 处理标准
            {"c": t["termCode"], "z": t["canonicalZh"], "e": t["canonicalEn"], # 按业务契约完成当前步骤处理
             "et": t["elementType"], "g": t.get("dm2Group"),  # 处理本体要素类型
             "rc": t.get("dm2RelationCode"), "sr": t.get("semanticRole", "SR-01"), # 映射 rc → t.get("dm2RelationCode"), "sr": t.get("semanticRole", "SR-01")，用于筛选与中文展示
             "df": t.get("definitionZh"), "sf": t.get("sourceRef"), "ca": now, "ua": now},  # 处理来源引用
        )
        tid = int(r.lastrowid) # 调用 int：转换为整数
    db.execute(text("DELETE FROM standard_term_alias WHERE term_id=:t"), {"t": tid})  # 写入数据库：标准术语别名表
    for a in t.get("aliases", []):  # 遍历处理：a in t.get("aliases", []):，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO standard_term_alias(term_id,alias,language,alias_type) "  # 处理标准术语别名表、别名
                 "VALUES(:t,:a,:l,:at)"), # 调用 VALUES：执行对应业务步骤
            {"t": tid, "a": a["label"], "l": a.get("language", "zh"),  # 处理中文字段标签映射
             "at": a.get("alias_type", "synonym")}, # 映射 at → a.get("alias_type", "synonym")}，用于筛选与中文展示
        )
    return tid # 返回当前计算或渲染结果


def _sync_term_and_ontology(db: Session, *, t: dict, # 调用 _sync_term_and_ontology：执行对应业务步骤
                            l0: dict[str, int], user_id: int) -> int | None:  # 处理操作人标识
    """同步标准术语到 term 与 L1 领域本体节点，并绑定 DM2 关系骨架。"""
    now = _now() # 调用 _now：执行对应业务步骤
    group = t.get("dm2Group") # 调用 get：按键读取字段值
    # 1) term 表（中文主名 + 英文别名 + 标准术语码 + 六类要素）
    row = db.execute(
        text("SELECT id FROM term WHERE canonical=:z AND deleted_at IS NULL LIMIT 1"),  # 设定 运行术语库：软删除时间
        {"z": t["canonicalZh"]}, # 按业务契约完成当前步骤处理
    ).first() # 调用 first：执行对应业务步骤
    if row:  # 条件判定：row:，命中后进入对应处理分支
        tid = int(row[0]) # 调用 int：转换为整数
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE term SET label_en=:e,definition=:df,domain=:g,workflow_status='confirmed',"  # 设定 英文标签、运行术语库：权威定义、领域来源
                 "source='seed',element_type=:et,standard_term_code=:sc,dm2_relation_code=:rc,"  # 设定 "source：标准术语编码、本体要素类型、初始化数据
                 "updated_at=:ua WHERE id=:id"),  # 设定 更新时间：更新时间
            {"e": t["canonicalEn"], "df": t.get("definitionZh"), "g": group, # 调用 get：按键读取字段值
             "et": t["elementType"], "sc": t["termCode"], "rc": t.get("dm2RelationCode"),  # 处理本体要素类型
             "ua": now, "id": tid}, # 映射 ua → now, "id": tid}，用于筛选与中文展示
        )
    else:  # 兜底分支：上述条件均未命中时执行
        r = db.execute( # 调用 execute：执行数据库语句
            text("INSERT INTO term(source,canonical,language,label_en,workflow_status,definition,"  # 处理权威定义、英文标签、运行术语库
                 "domain,classification,created_at,updated_at,element_type,standard_term_code,"  # 处理标准术语编码、密级、本体要素类型、创建时间、更新时间
                 "dm2_relation_code) VALUES('seed',:z,'zh',:e,'confirmed',:df,:g,0,:ca,:ua,:et,:sc,:rc)"),  # 处理初始化数据
            {"z": t["canonicalZh"], "e": t["canonicalEn"], "df": t.get("definitionZh"), # 调用 get：按键读取字段值
             "g": group, "ca": now, "ua": now, "et": t["elementType"],  # 处理本体要素类型
             "sc": t["termCode"], "rc": t.get("dm2RelationCode")}, # 映射 sc → t["termCode"], "rc": t.get("dm2RelationCode")}，用于筛选与中文展示
        )
        tid = int(r.lastrowid) # 调用 int：转换为整数
    for a in t.get("aliases", []):  # 遍历处理：a in t.get("aliases", []):，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "  # 处理术语别称表、中文字段标签映射
                 "VALUES(:t,:l,:lt,:lg)"), # 调用 VALUES：执行对应业务步骤
            {"t": tid, "l": a["label"], "lt": a.get("alias_type", "synonym"),  # 处理中文字段标签映射
             "lg": a.get("language", "zh")}, # 映射 lg → a.get("language", "zh")}，用于筛选与中文展示
        )
    # 英文标准名也入 term_alt_label，保证对齐/搜索能反查
    db.execute(
        text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "  # 处理术语别称表、中文字段标签映射
             "VALUES(:t,:l,'synonym','en')"), # 调用 VALUES：执行对应业务步骤
        {"t": tid, "l": t["canonicalEn"]}, # 按业务契约完成当前步骤处理
    )

    # 2) L1 领域本体节点（不冻结，允许语义网/视图修订后再校核入库）
    iri = f"kg:std:{t['termCode']}"
    row = db.execute(text("SELECT id FROM ontology_node WHERE iri=:i"), {"i": iri}).first()  # 设定 row：本体节点表
    if row:  # 条件判定：row:，命中后进入对应处理分支
        nid = int(row[0]) # 调用 int：转换为整数
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE ontology_node SET label_zh=:z,label_en=:e,data_group=:g,"  # 设定 本体节点表、中文标签：DM2 数据组、英文标签
                 "semantic_role=:sr,definition=:df,source_ref=:sf,element_type=:et,"  # 设定 语义角色码：本体要素类型、权威定义
                 "standard_term_code=:sc WHERE id=:id"),  # 设定 标准术语编码：标准术语编码
            {"z": t["canonicalZh"], "e": t["canonicalEn"], "g": group, # 按业务契约完成当前步骤处理
             "sr": t.get("semanticRole", "SR-01"), "df": t.get("definitionZh"), # 映射 sr → t.get("semanticRole", "SR-01"), "df": t.get("definitionZh")，用于筛选与中文展示
             "sf": t.get("sourceRef"), "et": t["elementType"],  # 处理本体要素类型、来源引用
             "sc": t["termCode"], "id": nid}, # 映射 sc → t["termCode"], "id": nid}，用于筛选与中文展示
        )
    else:  # 兜底分支：上述条件均未命中时执行
        r = db.execute( # 调用 execute：执行数据库语句
            text("INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"  # 处理本体节点表、DM2 数据组、中文标签、英文标签、本体层级
                 "semantic_role,definition,source_ref,frozen,created_at,element_type,"  # 处理语义角色码、本体要素类型、创建时间、权威定义、冻结不可编辑
                 "standard_term_code) VALUES(:c,:i,:z,:e,'L1',:g,:sr,:df,:sf,0,:ca,:et,:sc)"),  # 处理标准术语编码
            {"c": t["termCode"], "i": iri, "z": t["canonicalZh"], "e": t["canonicalEn"], # 按业务契约完成当前步骤处理
             "g": group, "sr": t.get("semanticRole", "SR-01"), # 映射 g → group, "sr": t.get("semanticRole", "SR-01")，用于筛选与中文展示
             "df": t.get("definitionZh"), "sf": t.get("sourceRef"), "ca": now,  # 处理来源引用
             "et": t["elementType"], "sc": t["termCode"]},  # 处理本体要素类型
        )
        nid = int(r.lastrowid) # 调用 int：转换为整数
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,"  # 处理术语与本体节点关联表、本体节点锚点
             "created_by,created_at) VALUES(:t,:n,'realizes',:u,:ca)"),  # 处理创建时间
        {"t": tid, "n": nid, "u": user_id, "ca": now},  # 处理操作人标识
    )
    # 3) L1 -> L0 DM2 类型继承边（R02 superSubtype）
    contract = dm2_contract()
    target_group = group # 设定 target_group：保存当前步骤处理结果
    if not target_group and t.get("dm2RelationCode"):  # 条件判定：not target_group and t.get("dm2RelationCode")，命中后进入对应处理分支
        rc = contract.get(t["dm2RelationCode"], {}) # 调用 get：按键读取字段值
        gs = rc.get("domainGroups") or [] # 调用 get：按键读取字段值
        target_group = gs[0] if gs else None # 设定 target_group：保存当前步骤处理结果
    l0_id = l0.get(target_group or "") # 调用 get：按键读取字段值
    if l0_id and l0_id != nid:  # 条件判定：l0_id and l0_id != nid:，命中后进入对应处理分支
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,"  # 处理本体边表、关系起点、关系终点
                 "impl_status,source_ref,created_at) VALUES(:s,:t,'R02','implemented',:sr,:ca)"),  # 处理实现状态、创建时间
            {"s": nid, "t": l0_id, "sr": "DM2 基础本体 + 内部标准术语集", "ca": now}, # 按业务契约完成当前步骤处理
        )
    return nid # 返回当前计算或渲染结果


def _ensure_dm2_skeleton(db: Session, *, l0: dict[str, int], l1: dict[str, int]) -> int: # 调用 _ensure_dm2_skeleton：执行对应业务步骤
    """按 DM2 R01~R37 域值契约补 L0 骨架边与 L1 代表节点关系边。"""
    now = _now() # 调用 _now：执行对应业务步骤
    added = 0 # 设定 added：保存当前步骤处理结果
    for code, spec in dm2_contract().items():  # 遍历处理：数据条目、编码，逐项执行下方逻辑
        doms, ranges = spec["domainGroups"], spec["rangeGroups"] # 传入 doms, ranges 参数
        if not doms or not ranges:  # 条件判定：not doms or not ranges:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        # L0 骨架边
        for dg in doms:
            for rg in ranges:  # 遍历处理：rg in ranges:，逐项执行下方逻辑
                s, t = l0.get(dg), l0.get(rg) # 调用 get：按键读取字段值
                if not s or not t or s == t:  # 条件判定：not s or not t or s == t:，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                cur = db.execute( # 调用 execute：执行数据库语句
                    text("SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t "  # 设定 本体边表、关系起点：关系终点
                         "AND relation_code=:c"), {"s": s, "t": t, "c": code} # 传入或设定 对应字段：编码
                ).first() # 调用 first：执行对应业务步骤
                if cur:  # 条件判定：cur:，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                db.execute(  # 执行数据库：按业务条件操作真实数据
                    text("INSERT INTO ontology_edge(source_id,target_id,relation_code,"  # 处理本体边表、关系起点、关系终点
                         "impl_status,source_ref,created_at) VALUES(:s,:t,:c,'implemented',:sr,:ca)"),  # 处理实现状态、创建时间
                    {"s": s, "t": t, "c": code, "sr": "DM2 基础本体关系契约", "ca": now},  # 处理编码
                )
                added += 1 # 传入 added + 参数
        # L1 代表节点关系边：该关系术语节点 -> 值域代表术语节点
        rel_node = l1.get(f"STD-REL-{int(code[1:]):04d}")
        for rg in ranges:  # 遍历处理：rg in ranges:，逐项执行下方逻辑
            rep = db.execute( # 调用 execute：执行数据库语句
                text("SELECT id FROM ontology_node WHERE layer='L1' AND data_group=:g "  # 设定 本体节点表、本体层级：DM2 数据组
                     "ORDER BY id LIMIT 1"), {"g": rg} # 按业务契约完成当前步骤处理
            ).first() # 调用 first：执行对应业务步骤
            if not rel_node or not rep or int(rep[0]) == rel_node:  # 条件判定：not rel_node or not rep or int(rep[0]) == rel，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            cur = db.execute( # 调用 execute：执行数据库语句
                text("SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t "  # 设定 本体边表、关系起点：关系终点
                     "AND relation_code=:c"), {"s": rel_node, "t": int(rep[0]), "c": code} # 传入或设定 对应字段：编码
            ).first() # 调用 first：执行对应业务步骤
            if cur:  # 条件判定：cur:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text("INSERT INTO ontology_edge(source_id,target_id,relation_code,"  # 处理本体边表、关系起点、关系终点
                     "impl_status,source_ref,created_at) VALUES(:s,:t,:c,'implemented',:sr,:ca)"),  # 处理实现状态、创建时间
                {"s": rel_node, "t": int(rep[0]), "c": code,  # 处理编码
                 "sr": "DM2 关系骨架 + 标准术语集", "ca": now}, # 映射 sr → DM2 关系骨架 + 标准术语集", "ca": now}，用于筛选与中文展示
            )
            added += 1 # 传入 added + 参数
    return added # 返回当前计算或渲染结果


def ensure_built(db: Session, *, user_id: int = 1, user_name: str = "system") -> dict:  # 定义 ensure_built：操作人名称、操作人标识
    """幂等自举标准术语集与 DM2 领域本体。"""
    catalog = load_catalog() # 调用 load_catalog：执行对应业务步骤
    terms = catalog.get("terms", []) # 调用 get：按键读取字段值
    if not terms:  # 条件判定：not terms:，命中后进入对应处理分支
        return {"standardTerms": 0, "addedEdges": 0, "rebuilt": False} # 返回当前计算或渲染结果
    existing = int(db.execute(text("SELECT COUNT(*) FROM standard_term")).scalar_one())  # 设定 existing：标准术语集主数据表
    for t in terms:  # 遍历处理：t in terms:，逐项执行下方逻辑
        _upsert_standard_term(db, t) # 按业务契约完成当前步骤处理
    l0 = _l0_groups(db) # 调用 _l0_groups：执行对应业务步骤
    for t in terms:  # 遍历处理：t in terms:，逐项执行下方逻辑
        _sync_term_and_ontology(db, t=t, l0=l0, user_id=user_id) # 传入或设定 对应字段：操作人标识
    l1 = _l1_by_code(db) # 调用 _l1_by_code：执行对应业务步骤
    added_edges = _ensure_dm2_skeleton(db, l0=l0, l1=l1) # 调用 _ensure_dm2_skeleton：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    if existing != len(terms) or added_edges:  # 条件判定：existing != len(terms) or added_edges:，命中后进入对应处理分支
        audit_service.record(  # 记录审计：审计服务
            db, user_id, user_name, "standard_terminology_ensure", "standard_term",  # 处理标准术语集主数据表、操作人名称、操作人标识
            after={"standardTerms": len(terms), "addedEdges": added_edges, # 调用 len：获取集合长度
                   "firstBootstrap": existing == 0}, # 映射 firstBootstrap → existing == 0}，用于筛选与中文展示
        )
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"standardTerms": len(terms), "addedEdges": added_edges, # 调用 len：获取集合长度
            "rebuilt": existing != len(terms)} # 映射 rebuilt → existing != len(terms)，用于筛选与中文展示


def extraction_index(db: Session, *, scope: dict | None = None) -> dict[str, Any]: # 调用 extraction_index：执行对应业务步骤
    """装配抽取锚点索引：中英 surface + 别名 + 六类要素 + DM2 归属 + 关系域值。

    返回结构供 rule_extractor 与 capabilities_service 共用，确保抽取与本体
    使用同一套标准术语，不再各查各的字典。scope 可限定领域本体范围
    （elementTypes / dataGroups / domains），使抽取严格依据所选 L1 本体。
    """
    scope = scope or {} # 设定 scope：保存当前步骤处理结果
    ets = set(scope.get("elementTypes") or [])  # 设定 ets：本体要素类型集合
    dgs = set(scope.get("dataGroups") or [])  # 设定 dgs：DM2 数据组范围集合
    doms = set(scope.get("domains") or [])  # 设定 doms：领域来源集合
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT term_code,canonical_zh,canonical_en,element_type,dm2_group,"  # 处理本体要素类型、中文标准名、英文标准名
        "dm2_relation_code,semantic_role,status FROM standard_term "  # 处理标准术语集主数据表、语义角色码、状态
        "WHERE status IN ('standard','dod_official')"  # 处理标准、状态
    )).mappings().all() # 调用 all：执行对应业务步骤
    l1 = _l1_by_code(db) # 调用 _l1_by_code：执行对应业务步骤
    alias_rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT s.term_code,a.alias,a.language,a.alias_type FROM standard_term_alias a "  # 处理标准术语别名表、别名
        "JOIN standard_term s ON s.id=a.term_id WHERE s.status IN ('standard','dod_official')"  # 设定 标准术语集主数据表：标准、状态
    )).all() # 调用 all：执行对应业务步骤
    aliases: dict[str, list[tuple[str, str, str]]] = {} # 接口入参 aliases，由调用方按契约传入
    for code, alias, lang, atype in alias_rows:  # 遍历处理：别名、编码，逐项执行下方逻辑
        aliases.setdefault(code, []).append((alias, lang, atype))  # 执行调用：别名、编码

    surfaces: list[dict] = [] # 接口入参 surfaces，由调用方按契约传入
    seen: set[tuple[str, str]] = set() # 接口入参 seen，由调用方按契约传入
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        code, zh, en = r["term_code"], r["canonical_zh"], r["canonical_en"]  # 设定 编码：中文标准名、英文标准名
        nid = l1.get(code)  # 设定 nid：编码
        # 归一到 L0 数据组名，保证与 DM2 关系契约的域值集合一致
        group = _GROUP_ALIAS.get(r["dm2_group"] or "", r["dm2_group"])
        if ets and r["element_type"] not in ets:  # 条件判定：本体要素类型，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if dgs and group not in dgs:  # 条件判定：dgs and group not in dgs:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if doms and ("internal_standard" if r["status"] == "standard" else "dod_official") not in doms:  # 条件判定：标准、状态，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for surface, lang, weight in [(zh, "zh", 0.95), (en, "en", 0.92)]:  # 遍历处理：surface, lang, weight in [(zh, "zh", 0.95), ，逐项执行下方逻辑
            key = (normalize_key(surface), code)  # 设定 key：编码
            if key in seen:  # 条件判定：key in seen:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            seen.add(key) # 调用 add：执行对应业务步骤
            surfaces.append({ # 调用 append：追加条目到集合
                "surface": surface, "canonical": zh, "labelEn": en,  # 处理英文标签
                "termCode": code, "elementType": r["element_type"],  # 处理本体要素类型、编码
                "dm2Group": group, "dm2RelationCode": r["dm2_relation_code"], # 映射 dm2Group → group, "dm2RelationCode": r["dm2_relation_code"]，用于筛选与中文展示
                "semanticRole": r["semantic_role"], "nodeId": nid,  # 处理语义角色码
                "language": lang, "confidence": weight, "aliasType": "canonical",  # 处理置信度
            })
        for alias, lang, atype in aliases.get(code, []):  # 遍历处理：别名、编码，逐项执行下方逻辑
            key = (normalize_key(alias), code)  # 设定 key：别名、编码
            if key in seen:  # 条件判定：key in seen:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            seen.add(key) # 调用 add：执行对应业务步骤
            surfaces.append({ # 调用 append：追加条目到集合
                "surface": alias, "canonical": zh, "labelEn": en,  # 处理英文标签、别名
                "termCode": code, "elementType": r["element_type"],  # 处理本体要素类型、编码
                "dm2Group": group, "dm2RelationCode": r["dm2_relation_code"], # 映射 dm2Group → group, "dm2RelationCode": r["dm2_relation_code"]，用于筛选与中文展示
                "semanticRole": r["semantic_role"], "nodeId": nid,  # 处理语义角色码
                "language": lang or "zh", # 映射 language → lang or "zh，用于筛选与中文展示
                "confidence": 0.86 if atype == "abbr" else 0.80,  # 设定 置信度：置信度
                "aliasType": atype, # 映射 aliasType → atype，用于筛选与中文展示
            })
    # DoD 权威缩写词典（无对应正式术语词条的缩写独立词）同样作为抽取锚点
    abbrev_rows = db.execute(text(
        "SELECT standard_term_code,canonical,definition FROM term "  # 处理标准术语编码、权威定义、运行术语库
        "WHERE standard_term_code LIKE 'DOD-AB-%' AND deleted_at IS NULL"  # 处理标准术语编码、软删除时间
    )).all() # 调用 all：执行对应业务步骤
    for code, abbr, dfn in abbrev_rows:  # 遍历处理：编码，逐项执行下方逻辑
        if (ets and "entity" not in ets) or (dgs and "InformationAndData" not in dgs) \
                or (doms and "dod_official" not in doms): # 调用 or：执行对应业务步骤
            continue # 按业务契约完成当前步骤处理
        key = (normalize_key(abbr), code)  # 设定 key：编码
        if key in seen:  # 条件判定：key in seen:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen.add(key) # 调用 add：执行对应业务步骤
        surfaces.append({ # 调用 append：追加条目到集合
            "surface": abbr, "canonical": abbr, "labelEn": dfn or abbr,  # 处理英文标签
            "termCode": code, "elementType": "entity",  # 处理本体要素类型、实体要素、编码
            "dm2Group": "InformationAndData", "dm2RelationCode": None, # 映射 dm2Group → InformationAndData", "dm2RelationCode": None，用于筛选与中文展示
            "semanticRole": "SR-01", "nodeId": None, # 映射 semanticRole → SR-01", "nodeId": None，用于筛选与中文展示
            "language": "en", "confidence": 0.84, "aliasType": "abbr",  # 处理置信度
        })
    # 按 surface 长度降序，优先长术语（避免 "fire" 抢占 "fire support"）
    surfaces.sort(key=lambda x: -len(x["surface"]))
    compiled = [] # 设定 compiled：保存当前步骤处理结果
    used_codes: set[str] = set() # 接口入参 used_codes，由调用方按契约传入
    for s in surfaces:  # 遍历处理：s in surfaces:，逐项执行下方逻辑
        pat = build_pattern(s["surface"]) # 调用 build_pattern：执行对应业务步骤
        if pat:  # 条件判定：pat:，命中后进入对应处理分支
            compiled.append({**s, "pattern": pat}) # 调用 append：追加条目到集合
            if s.get("nodeId"):  # 条件判定：s.get("nodeId"):，命中后进入对应处理分支
                used_codes.add(s["termCode"]) # 调用 add：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "surfaces": compiled, # 映射 surfaces → compiled，用于筛选与中文展示
        "relations": dm2_contract(), # 映射 relations → dm2_contract()，用于筛选与中文展示
        "l0Groups": _l0_groups(db),  # 处理DM2 L0 十二个数据组
        "l1ByCode": {k: v for k, v in l1.items() if k in used_codes} if scope else l1,  # 处理标准术语码到 L1 节点的映射、数据条目
        "anchorCount": len(compiled), # 映射 anchorCount → len(compiled)，用于筛选与中文展示
        "scope": scope, # 映射 scope → scope，用于筛选与中文展示
    }


def stats(db: Session) -> dict: # 调用 stats：执行对应业务步骤
    by_type = {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT element_type,COUNT(*) FROM standard_term GROUP BY element_type")  # 执行调用：标准术语集主数据表、本体要素类型
    ).all()} # 调用 all：执行对应业务步骤
    aliases = int(db.execute(text("SELECT COUNT(*) FROM standard_term_alias")).scalar_one())  # 设定 aliases：标准术语别名表
    linked = int(db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM term t JOIN term_ontology_link l ON l.term_id=t.id "  # 设定 术语与本体节点关联表、运行术语库：术语与本体节点关联表、运行术语库
             "WHERE t.standard_term_code IS NOT NULL")  # 处理标准术语编码
    ).scalar_one()) # 调用 scalar_one：执行对应业务步骤
    by_status = {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT status,COUNT(*) FROM standard_term GROUP BY status")  # 执行调用：标准术语集主数据表、状态
    ).all()} # 调用 all：执行对应业务步骤
    running_terms = int(db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM term WHERE deleted_at IS NULL")  # 执行调用：软删除时间、运行术语库
    ).scalar_one()) # 调用 scalar_one：执行对应业务步骤
    mapped_terms = int(db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM term WHERE standard_term_code IS NOT NULL AND deleted_at IS NULL")  # 执行调用：标准术语编码、软删除时间、运行术语库
    ).scalar_one()) # 调用 scalar_one：执行对应业务步骤
    l1_nodes = int(db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM ontology_node WHERE layer='L1'")  # 设定 本体节点表、本体层级：本体节点表、本体层级
    ).scalar_one()) # 调用 scalar_one：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "total": sum(by_type.values()),  # 处理总条数
        "byType": {k: by_type.get(k, 0) for k in ELEMENT_TYPES}, # 映射 byType → {k: by_type.get(k, 0) for k in ELEMENT_TYPES}，用于筛选与中文展示
        "byStatus": {"internalStandard": by_status.get("standard", 0),  # 处理标准
                     "dodOfficial": by_status.get("dod_official", 0)}, # 映射 dodOfficial → by_status.get("dod_official", 0)}，用于筛选与中文展示
        "elementTypeLabels": ELEMENT_TYPES, # 映射 elementTypeLabels → ELEMENT_TYPES，用于筛选与中文展示
        "aliasCount": aliases, # 映射 aliasCount → aliases，用于筛选与中文展示
        "runningTermCount": running_terms, # 映射 runningTermCount → running_terms，用于筛选与中文展示
        "standardMappedTermCount": mapped_terms, # 映射 standardMappedTermCount → mapped_terms，用于筛选与中文展示
        "l1NodeCount": l1_nodes, # 映射 l1NodeCount → l1_nodes，用于筛选与中文展示
        "linkedOntologyNodes": linked, # 映射 linkedOntologyNodes → linked，用于筛选与中文展示
        "dm2Relations": len(dm2_contract()),  # 处理DM2 R01~R37 关系契约
    }

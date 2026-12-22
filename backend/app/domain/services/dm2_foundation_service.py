"""DM2 基础本体严格核实与加固服务（12 数据组 + 37 关系）。

基础本体是领域本体挂载的唯一底座，必须与 foundation_relations_37.json 逐条一致：
- L0 恰好 12 个节点，严格对应 DM2 官方 12 数据组（冻结、不可编辑）；
- relation_contract 官方契约恰好 R01~R37 共 37 条，逐条带来源层级；
- L0 骨架边按 37 条契约的域值生成，A 类 OWL 原生构念单独标注；
- 旧 12 类命名（Activity/Organization/...）作为兼容别名平移到 DM2 12 组，
  避免历史实例、视图、图谱投影出现孤岛。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
from collections import Counter  # 引入 collections：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from functools import lru_cache  # 引入 functools：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

_DATA_DIR = Path(__file__).resolve().parents[3] / "data" # 定义模块级常量 _DATA_DIR，约束处理边界
_CONTRACT_FILE = _DATA_DIR / "foundation_relations_37.json" # 定义模块级常量 _CONTRACT_FILE，约束处理边界

# DM2 12 数据组规范中文名
GROUP_LABELS_ZH: dict[str, str] = {
    "Goals": "目标", # 映射 Goals → 目标，用于筛选与中文展示
    "Capability": "能力", # 映射 Capability → 能力，用于筛选与中文展示
    "Activities": "活动", # 映射 Activities → 活动，用于筛选与中文展示
    "Performer": "执行者", # 映射 Performer → 执行者，用于筛选与中文展示
    "Services": "服务", # 映射 Services → 服务，用于筛选与中文展示
    "ResourceFlows": "资源流", # 映射 ResourceFlows → 资源流，用于筛选与中文展示
    "InformationAndData": "信息与数据", # 映射 InformationAndData → 信息与数据，用于筛选与中文展示
    "Project": "项目", # 映射 Project → 项目，用于筛选与中文展示
    "TrainingSkillEducation": "训练技能教育", # 映射 TrainingSkillEducation → 训练技能教育，用于筛选与中文展示
    "Rules": "规则", # 映射 Rules → 规则，用于筛选与中文展示
    "Measures": "度量", # 映射 Measures → 度量，用于筛选与中文展示
    "Locations": "位置", # 映射 Locations → 位置，用于筛选与中文展示
}

# 兼容别名：旧系统 12 类 / 契约域值词 -> DM2 12 数据组
GROUP_ALIAS: dict[str, str] = {
    "Goals": "Goals", "Goal": "Goals", "Objective": "Goals", "Objectives": "Goals", # 映射 Goals → Goals", "Goal": "Goals", "Objective": "Goals", "Objectives": "Goals，用于筛选与中文展示
    "DesiredEffect": "Goals", "Effect": "Goals", "Responsibility": "Goals", # 映射 DesiredEffect → Goals", "Effect": "Goals", "Responsibility": "Goals，用于筛选与中文展示
    "Capability": "Capability", "Capabilities": "Capability", # 映射 Capability → Capability", "Capabilities": "Capability，用于筛选与中文展示
    "Activities": "Activities", "Activity": "Activities", "Action": "Activities", # 映射 Activities → Activities", "Activity": "Activities", "Action": "Activities，用于筛选与中文展示
    "Task": "Activities", "ART Task": "Activities", # 映射 Task → Activities", "ART Task": "Activities，用于筛选与中文展示
    "Performer": "Performer", "Organization": "Performer", "Person": "Performer", # 映射 Performer → Performer", "Organization": "Performer", "Person": "Performer，用于筛选与中文展示
    "Commander": "Performer", "Force": "Performer", # 映射 Commander → Performer", "Force": "Performer，用于筛选与中文展示
    "Services": "Services", "Service": "Services", # 映射 Services → Services", "Service": "Services，用于筛选与中文展示
    "ResourceFlows": "ResourceFlows", "ResourceFlow": "ResourceFlows", # 映射 ResourceFlows → ResourceFlows", "ResourceFlow": "ResourceFlows，用于筛选与中文展示
    "Resource": "ResourceFlows", "System": "ResourceFlows", # 映射 Resource → ResourceFlows", "System": "ResourceFlows，用于筛选与中文展示
    "InformationAndData": "InformationAndData", "Information": "InformationAndData", # 映射 InformationAndData → InformationAndData", "Information": "InformationAndData，用于筛选与中文展示
    "Data": "InformationAndData", "Event": "InformationAndData", # 映射 Data → InformationAndData", "Event": "InformationAndData，用于筛选与中文展示
    "Evidence": "InformationAndData", "Pedigree": "InformationAndData", # 映射 Evidence → InformationAndData", "Pedigree": "InformationAndData，用于筛选与中文展示
    "Tuple": "InformationAndData", "Term": "InformationAndData", # 映射 Tuple → InformationAndData", "Term": "InformationAndData，用于筛选与中文展示
    "Assertion": "InformationAndData", "AuthoritySource": "InformationAndData", # 映射 Assertion → InformationAndData", "AuthoritySource": "InformationAndData，用于筛选与中文展示
    "BusinessClass": "InformationAndData", "NewVersion": "InformationAndData", # 映射 BusinessClass → InformationAndData", "NewVersion": "InformationAndData，用于筛选与中文展示
    "OldVersion": "InformationAndData", "DataGroup": "InformationAndData", # 映射 OldVersion → InformationAndData", "DataGroup": "InformationAndData，用于筛选与中文展示
    "Project": "Project", # 映射 Project → Project，用于筛选与中文展示
    "TrainingSkillEducation": "TrainingSkillEducation", "Training": "TrainingSkillEducation", # 映射 TrainingSkillEducation → TrainingSkillEducation", "Training": "TrainingSkillEducation，用于筛选与中文展示
    "Skill": "TrainingSkillEducation", "Education": "TrainingSkillEducation", # 映射 Skill → TrainingSkillEducation", "Education": "TrainingSkillEducation，用于筛选与中文展示
    "Rules": "Rules", "Rule": "Rules", "Condition": "Rules", # 映射 Rules → Rules", "Rule": "Rules", "Condition": "Rules，用于筛选与中文展示
    "Measures": "Measures", "Measure": "Measures", # 映射 Measures → Measures", "Measure": "Measures，用于筛选与中文展示
    "Locations": "Locations", "Location": "Locations", # 映射 Locations → Locations", "Location": "Locations，用于筛选与中文展示
    "Thing": "*", "Individual": "*", "Type": "*", "Any": "*", "任何要素": "*", # 映射 Thing → *", "Individual": "*", "Type": "*", "Any": "*", "任何要素": "*，用于筛选与中文展示
}


def normalize_group(raw: str | None) -> str | None: # 调用 normalize_group：执行对应业务步骤
    """把任意历史/契约数据组名归一到 DM2 12 组；'*' 表示任意组。"""
    if not raw:  # 条件判定：not raw:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    return GROUP_ALIAS.get(str(raw).strip(), None) # 调用 strip：执行对应业务步骤


@lru_cache(maxsize=1)  # 声明装饰器 @lru_cache：附加路由、校验或缓存等横切能力
def contract() -> dict: # 调用 contract：执行对应业务步骤
    return json.loads(_CONTRACT_FILE.read_text(encoding="utf-8")) # 调用 read_text：读取文件内容


def groups() -> list[str]: # 调用 groups：执行对应业务步骤
    return list(contract()["dataGroups"])  # 返回DM2 数据组范围集合，作为本步骤输出


@lru_cache(maxsize=1)  # 声明装饰器 @lru_cache：附加路由、校验或缓存等横切能力
def relations() -> dict[str, dict[str, Any]]: # 调用 relations：执行对应业务步骤
    """R01~R37 -> 结构化契约。"""
    out: dict[str, dict[str, Any]] = {} # 接口入参 out，由调用方按契约传入
    for rec in contract()["records"]:  # 遍历处理：rec in contract()["records"]:，逐项执行下方逻辑
        dr = rec["domainRange"] # 设定 dr：保存当前步骤处理结果
        if "→" in dr:  # 条件判定："→" in dr:，命中后进入对应处理分支
            left, _, right = dr.partition("→") # 调用 partition：执行对应业务步骤
        elif "↔" in dr:  # 条件判定：f "↔" in dr:，命中后进入对应处理分支
            left, _, right = dr.partition("↔") # 调用 partition：执行对应业务步骤
        else:  # 兜底分支：上述条件均未命中时执行
            left = right = "" # 设定 left：保存当前步骤处理结果
        out[rec["relationId"]] = { # 传入或设定 对应字段：按业务契约赋值
            "code": rec["relationId"],  # 处理编码
            "name": rec["name"],  # 处理名称
            "labelZh": rec["labelZh"],  # 处理中文标签
            "domainRange": dr, # 映射 domainRange → dr，用于筛选与中文展示
            "domainGroups": _parse_side(left), # 映射 domainGroups → _parse_side(left)，用于筛选与中文展示
            "rangeGroups": _parse_side(right), # 映射 rangeGroups → _parse_side(right)，用于筛选与中文展示
            "sourceTier": rec["sourceTier"], # 映射 sourceTier → rec["sourceTier"]，用于筛选与中文展示
            "sourceNote": rec["sourceNote"], # 映射 sourceNote → rec["sourceNote"]，用于筛选与中文展示
            "definition": rec["definition"],  # 处理权威定义
            "implementation": rec["implementation"], # 映射 implementation → rec["implementation"]，用于筛选与中文展示
        }
    return out # 返回当前计算或渲染结果


def _parse_side(raw: str) -> list[str]: # 调用 _parse_side：执行对应业务步骤
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    for tok in re.split(r"[/、,，]+", raw or ""):  # 遍历处理：tok in re.split(r"[/、,，]+", raw or ""):，逐项执行下方逻辑
        g = normalize_group(tok.strip()) # 调用 strip：执行对应业务步骤
        if g and g not in out:  # 条件判定：g and g not in out:，命中后进入对应处理分支
            out.append(g) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def _ensure_l0(db: Session) -> dict[str, int]: # 调用 _ensure_l0：执行对应业务步骤
    """将 L0 严格校准为 DM2 12 数据组（复用 id 1..12，避免外键断裂）。"""
    now = _now() # 调用 _now：执行对应业务步骤
    gs = groups() # 调用 groups：执行对应业务步骤
    existing = {r[1]: int(r[0]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT id,data_group FROM ontology_node WHERE layer='L0'")  # 设定 本体节点表、DM2 数据组：本体节点表、DM2 数据组
    ).all()} # 调用 all：执行对应业务步骤
    ordered_ids = [int(r[0]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM ontology_node WHERE layer='L0' ORDER BY id")  # 设定 本体节点表、本体层级：本体节点表、本体层级
    ).all()] # 调用 all：执行对应业务步骤
    out: dict[str, int] = {} # 接口入参 out，由调用方按契约传入
    for idx, g in enumerate(gs):  # 遍历处理：idx, g in enumerate(gs):，逐项执行下方逻辑
        code = f"DM2-G{idx+1:02d}"  # 设定 编码：编码
        iri = f"dm2:{g}"  # 设定 iri：DM2 基础本体
        if g in existing:  # 条件判定：g in existing:，命中后进入对应处理分支
            nid = existing[g] # 设定 nid：保存当前步骤处理结果
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "UPDATE ontology_node SET code=:c,iri=:i,label_zh=:z,label_en=:e,"  # 设定 本体节点表、编码：中文标签、英文标签
                "data_group=:g,layer='L0',frozen=1,source_ref=:sr,updated_at=:u WHERE id=:id"  # 设定 DM2 数据组：更新时间、冻结不可编辑、本体层级
            ), {"c": code, "i": iri, "z": GROUP_LABELS_ZH[g], "e": g, "g": g,  # 处理编码
                "sr": "DoDAF v2.02 Vol.II DM2 12 Data Groups", "u": now, "id": nid}) # 映射 sr → DoDAF v2.02 Vol.II DM2 12 Data Groups", "u": now, "id": nid})，用于筛选与中文展示
        elif idx < len(ordered_ids):  # 条件判定：f idx < len(ordered_ids):，命中后进入对应处理分支
            nid = ordered_ids[idx] # 设定 nid：保存当前步骤处理结果
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "UPDATE ontology_node SET code=:c,iri=:i,label_zh=:z,label_en=:e,"  # 设定 本体节点表、编码：中文标签、英文标签
                "data_group=:g,layer='L0',frozen=1,source_ref=:sr,updated_at=:u WHERE id=:id"  # 设定 DM2 数据组：更新时间、冻结不可编辑、本体层级
            ), {"c": code, "i": iri, "z": GROUP_LABELS_ZH[g], "e": g, "g": g,  # 处理编码
                "sr": "DoDAF v2.02 Vol.II DM2 12 Data Groups", "u": now, "id": nid}) # 映射 sr → DoDAF v2.02 Vol.II DM2 12 Data Groups", "u": now, "id": nid})，用于筛选与中文展示
        else:  # 兜底分支：上述条件均未命中时执行
            r = db.execute(text( # 调用 text：执行对应业务步骤
                "INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"  # 处理本体节点表、DM2 数据组、中文标签、英文标签、本体层级
                "frozen,source_ref,created_at) VALUES(:c,:i,:z,:e,'L0',:g,1,:sr,:ca)"  # 处理创建时间、冻结不可编辑
            ), {"c": code, "i": iri, "z": GROUP_LABELS_ZH[g], "e": g, "g": g,  # 处理编码
                "sr": "DoDAF v2.02 Vol.II DM2 12 Data Groups", "ca": now}) # 映射 sr → DoDAF v2.02 Vol.II DM2 12 Data Groups", "ca": now})，用于筛选与中文展示
            nid = int(r.lastrowid) # 调用 int：转换为整数
        out[g] = nid # 传入 out[g] 参数
    # 删除多余的 L0 节点（正常不会发生）
    for g, nid in existing.items():
        if g not in gs and nid not in out.values():  # 条件判定：g not in gs and nid not in out.values():，命中后进入对应处理分支
            db.execute(text("DELETE FROM ontology_edge WHERE source_id=:n OR target_id=:n"), {"n": nid})  # 写入数据库：本体边表、关系起点、关系终点
            db.execute(text("DELETE FROM ontology_node WHERE id=:n"), {"n": nid})  # 写入数据库：本体节点表
    return out # 返回当前计算或渲染结果


def _ensure_contract(db: Session) -> int: # 调用 _ensure_contract：执行对应业务步骤
    """把 relation_contract 严格校准为 R01~R37 官方契约。"""
    now = _now() # 调用 _now：执行对应业务步骤
    rels = relations() # 调用 relations：执行对应业务步骤
    existing = {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT code,id FROM relation_contract")  # 执行调用：DM2 关系契约表、编码
    ).all()} # 调用 all：执行对应业务步骤
    for code, spec in rels.items():  # 遍历处理：数据条目、编码，逐项执行下方逻辑
        impl = "implemented" if (spec["sourceTier"] == "B_datasemantic" # 设定 impl：保存当前步骤处理结果
                                 or code in ("R01", "R02", "R06", "R07")) else "contract_only"  # 处理编码
        if code in existing:  # 条件判定：编码，命中后进入对应处理分支
            cid = existing[code]  # 设定 cid：编码
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "UPDATE relation_contract SET name_zh=:z,name_en=:e,category=:cat,"  # 设定 DM2 关系契约表：DM2 关系契约表
                "is_official_dm2=1,impl_status=:st,domain_group=:dg,range_group=:rg,"  # 设定 是否 DM2 官方关系：实现状态
                "definition=:df,source_ref=:sr,version='1.0',updated_at=:u WHERE id=:id"  # 设定 权威定义：更新时间、版本
            ), {"z": spec["labelZh"], "e": spec["name"], "cat": spec["sourceTier"],  # 处理中文标签、名称
                "st": impl, "dg": spec["domainRange"], "rg": None, # 映射 st → impl, "dg": spec["domainRange"], "rg": None，用于筛选与中文展示
                "df": spec["definition"], "sr": spec["sourceNote"], "u": now, "id": cid})  # 处理权威定义
        else:  # 兜底分支：上述条件均未命中时执行
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO relation_contract(code,name_zh,name_en,category,is_official_dm2,"  # 处理DM2 关系契约表、是否 DM2 官方关系、编码
                "impl_status,domain_group,definition,source_ref,version,created_at,updated_at) "  # 处理实现状态、创建时间、更新时间、权威定义、版本
                "VALUES(:c,:z,:e,:cat,1,:st,:dg,:df,:sr,'1.0',:ca,:ua)" # 调用 VALUES：执行对应业务步骤
            ), {"c": code, "z": spec["labelZh"], "e": spec["name"], "cat": spec["sourceTier"],  # 处理中文标签、编码、名称
                "st": impl, "dg": spec["domainRange"], "df": spec["definition"],  # 处理权威定义
                "sr": spec["sourceNote"], "ca": now, "ua": now}) # 映射 sr → spec["sourceNote"], "ca": now, "ua": now})，用于筛选与中文展示
    return len(rels) # 调用 len：获取集合长度


def _ensure_l0_edges(db: Session, l0: dict[str, int]) -> int: # 调用 _ensure_l0_edges：执行对应业务步骤
    """按 37 条契约逐条落 L0 骨架边；任意组('*')以代表组落边。"""
    now = _now() # 调用 _now：执行对应业务步骤
    reps = ["Activities", "Performer", "ResourceFlows", "InformationAndData", "Goals", "Rules"] # 设定 reps：保存当前步骤处理结果
    added = 0 # 设定 added：保存当前步骤处理结果
    for code, spec in relations().items():  # 遍历处理：数据条目、编码，逐项执行下方逻辑
        all_wild = "*" in spec["domainGroups"] and "*" in spec["rangeGroups"] # 设定 all_wild：保存当前步骤处理结果
        doms = [g for g in spec["domainGroups"] if g in l0] # 设定 doms：保存当前步骤处理结果
        rngs = [g for g in spec["rangeGroups"] if g in l0] # 设定 rngs：保存当前步骤处理结果
        if all_wild:  # 条件判定：all_wild:，命中后进入对应处理分支
            # 通用构念（Thing/Any）：只在代表组上落自环，避免 30 条交叉边污染图谱
            doms = rngs = [g for g in reps if g in l0]
        elif "*" in spec["domainGroups"]:  # 条件判定：f "*" in spec["domainGroups"]:，命中后进入对应处理分支
            doms = [g for g in reps if g in l0] # 设定 doms：保存当前步骤处理结果
        elif "*" in spec["rangeGroups"]:  # 条件判定：f "*" in spec["rangeGroups"]:，命中后进入对应处理分支
            rngs = [g for g in reps if g in l0] # 设定 rngs：保存当前步骤处理结果
        if not doms or not rngs:  # 条件判定：not doms or not rngs:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for dg in doms:  # 遍历处理：dg in doms:，逐项执行下方逻辑
            for rg in rngs:  # 遍历处理：rg in rngs:，逐项执行下方逻辑
                s, t = l0[dg], l0[rg] # 传入 s, t 参数
                if s == t and not (all_wild or dg == rg):  # 条件判定：s == t and not (all_wild or dg == rg):，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                cur = db.execute(text( # 调用 text：执行对应业务步骤
                    "SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t "  # 设定 本体边表、关系起点：关系终点
                    "AND relation_code=:c" # 传入或设定 对应字段：按业务契约赋值
                ), {"s": s, "t": t, "c": code}).first()  # 执行调用：编码
                if cur:  # 条件判定：cur:，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "INSERT INTO ontology_edge(source_id,target_id,relation_code,impl_status,"  # 处理本体边表、实现状态、关系起点、关系终点
                    "source_ref,created_at) VALUES(:s,:t,:c,:st,:sr,:ca)"  # 处理创建时间
                ), {"s": s, "t": t, "c": code,  # 处理编码
                    "st": "implemented" if spec["sourceTier"] != "C_engineering" else "partial", # 映射 st → implemented" if spec["sourceTier"] != "C_engineering" else "partial，用于筛选与中文展示
                    "sr": f"DM2 基础本体契约 {code} ({spec['domainRange']})", "ca": now})  # 执行调用：编码
                added += 1 # 传入 added + 参数
    # 清理非 DM2 契约的 L0 边（旧版按旧 12 类映射生成的边）
    codes = list(relations().keys())
    code_literals = ",".join("'" + c + "'" for c in codes) # 调用 join：执行对应业务步骤
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "DELETE FROM ontology_edge "  # 处理本体边表
        "WHERE source_id IN (SELECT id FROM ontology_node WHERE layer='L0') "  # 设定 本体节点表、关系起点：本体节点表、关系起点
        "AND target_id IN (SELECT id FROM ontology_node WHERE layer='L0') "  # 设定 本体节点表、关系终点：本体节点表、关系终点
        f"AND (relation_code NOT IN ({code_literals}) OR relation_code IS NULL)" # 调用 IN：执行对应业务步骤
    ))
    return added # 返回当前计算或渲染结果


def normalize_existing_groups(db: Session) -> int: # 调用 normalize_existing_groups：执行对应业务步骤
    """把 L1 节点、术语、实例域归属中的旧数据组名平移到 DM2 12 组。"""
    changed = 0 # 设定 changed：保存当前步骤处理结果
    for table, col in [  # 遍历处理：table, col in [，逐项执行下方逻辑
        ("ontology_node", "data_group"),  # 处理本体节点表、DM2 数据组
        ("standard_term", "dm2_group"),  # 处理标准术语集主数据表
        ("term", "domain"),  # 处理领域来源、运行术语库
        ("instance_domain", "domain_group"), # 按业务契约完成当前步骤处理
    ]:
        rows = db.execute(text(f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL")).all() # 调用 all：执行对应业务步骤
        for (val,) in rows:  # 遍历处理：(val,) in rows:，逐项执行下方逻辑
            target = normalize_group(val) # 调用 normalize_group：执行对应业务步骤
            if target and target != "*" and target != val:  # 条件判定：target and target != "*" and target != val:，命中后进入对应处理分支
                db.execute(text(f"UPDATE {table} SET {col}=:t WHERE {col}=:v"),  # 写入数据库：按业务条件操作真实数据
                           {"t": target, "v": val}) # 按业务契约完成当前步骤处理
                changed += 1 # 传入 changed + 参数
    return changed # 返回当前计算或渲染结果


def verify(db: Session) -> dict: # 调用 verify：执行对应业务步骤
    """严格核实基础本体，返回可审计的校验报告。"""
    gs = groups() # 调用 groups：执行对应业务步骤
    rels = relations() # 调用 relations：执行对应业务步骤
    l0_rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id,code,label_en,data_group,frozen FROM ontology_node WHERE layer='L0' ORDER BY id"  # 设定 本体节点表、DM2 数据组：本体节点表、DM2 数据组
    )).all() # 调用 all：执行对应业务步骤
    actual_groups = [r[3] for r in l0_rows] # 设定 actual_groups：保存当前步骤处理结果
    l0 = {r[3]: int(r[0]) for r in l0_rows} # 调用 int：转换为整数
    contract_rows = {r[0]: r for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT code,name_en,impl_status FROM relation_contract WHERE is_official_dm2=1")  # 设定 DM2 关系契约表、是否 DM2 官方关系：DM2 关系契约表、是否 DM2 官方关系
    ).all()} # 调用 all：执行对应业务步骤
    edge_rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT e.relation_code,COUNT(*) FROM ontology_edge e "  # 处理本体边表
        "JOIN ontology_node a ON a.id=e.source_id JOIN ontology_node b ON b.id=e.target_id "  # 设定 本体节点表：本体节点表、关系起点、关系终点
        "WHERE a.layer='L0' AND b.layer='L0' GROUP BY e.relation_code"  # 接收本体层级入参，供本步骤按该维度处理
    )).all() # 调用 all：执行对应业务步骤
    edge_counts = {r[0]: int(r[1]) for r in edge_rows} # 调用 int：转换为整数
    missing_groups = [g for g in gs if g not in actual_groups] # 设定 missing_groups：保存当前步骤处理结果
    extra_groups = [g for g in actual_groups if g not in gs] # 设定 extra_groups：保存当前步骤处理结果
    missing_rels = [c for c in rels if c not in contract_rows] # 设定 missing_rels：保存当前步骤处理结果
    extra_rels = [c for c in contract_rows if c not in rels] # 设定 extra_rels：保存当前步骤处理结果
    # A 类 OWL 原生承载的 R01/R06/R07 不要求 L0 边
    owl_native = {"R01", "R06", "R07"}
    uncovered_rels = [c for c in rels if c not in owl_native and edge_counts.get(c, 0) == 0] # 调用 get：按键读取字段值
    ok = not (missing_groups or extra_groups or missing_rels or extra_rels or uncovered_rels) # 调用 not：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "ok": ok, # 映射 ok → ok，用于筛选与中文展示
        "dataGroups": {"expected": 12, "actual": len(actual_groups),  # 处理DM2 数据组范围集合
                       "missing": missing_groups, "extra": extra_groups, "values": actual_groups}, # 映射 missing → missing_groups, "extra": extra_groups, "values": actual_groups}，用于筛选与中文展示
        "relations": {"expected": 37, "actual": len(contract_rows), # 映射 relations → {"expected": 37, "actual": len(contract_rows)，用于筛选与中文展示
                      "missing": missing_rels, "extra": extra_rels}, # 映射 missing → missing_rels, "extra": extra_rels}，用于筛选与中文展示
        "l0Edges": {"total": sum(edge_counts.values()), "byRelation": edge_counts,  # 处理总条数
                    "uncovered": uncovered_rels, "owlNative": sorted(owl_native)}, # 映射 uncovered → uncovered_rels, "owlNative": sorted(owl_native)}，用于筛选与中文展示
        "frozenAll": all(bool(r[4]) for r in l0_rows), # 映射 frozenAll → all(bool(r[4]) for r in l0_rows)，用于筛选与中文展示
    }


def harden(db: Session, *, normalize: bool = True) -> dict: # 调用 harden：执行对应业务步骤
    """一次性加固并返回校验报告。"""
    if normalize:  # 条件判定：normalize:，命中后进入对应处理分支
        normalize_existing_groups(db) # 按业务契约完成当前步骤处理
    l0 = _ensure_l0(db) # 调用 _ensure_l0：执行对应业务步骤
    _ensure_contract(db) # 按业务契约完成当前步骤处理
    _ensure_l0_edges(db, l0) # 按业务契约完成当前步骤处理
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    report = verify(db) # 调用 verify：执行对应业务步骤
    if not report["ok"]:  # 条件判定：not report["ok"]:，命中后进入对应处理分支
        raise RuntimeError(f"DM2 基础本体校验未通过: {json.dumps(report, ensure_ascii=False)}")  # 抛出异常：RuntimeError(f"DM2 基础本体校验未通过: {json.dumps(report, ，中止当前流程并向上层传播
    return report # 返回当前计算或渲染结果

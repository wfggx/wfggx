"""任务领域本体服务：把 ADRP 1-03 任务清单编译成领域本体语义网络。

设计要点：
- L0 基础本体冻结不动；任务编译为 L1 领域本体节点。
- 任务码（1 / 1.1 / 1.1.1 ...）形成层级关系 TASK_SUBTASK。
- 每条任务按标题语义映射到 L0 数据组，形成 TASK_FOUNDATION 边。
- 七要素 SR-01..07 作为任务期望要素，供抽取候选核对与 52 视图覆盖统计。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务

SR_LABELS = { # 定义模块级常量 SR_LABELS，约束处理边界
    "SR-01": "实体", "SR-02": "任务", "SR-03": "规则", "SR-04": "环境", # 映射 SR-01 → 实体", "SR-02": "任务", "SR-03": "规则", "SR-04": "环境，用于筛选与中文展示
    "SR-05": "目标", "SR-06": "效果", "SR-07": "关系", # 映射 SR-05 → 目标", "SR-06": "效果", "SR-07": "关系，用于筛选与中文展示
}
# 七要素 → 基础本体数据组（优先顺序）
SR_FOUNDATION: dict[str, list[str]] = {
    "SR-01": ["Organization", "System", "Person", "Information", "Data", "Measure"], # 映射 SR-01 → ["Organization", "System", "Person", "Information", "Data", "Measure"]，用于筛选与中文展示
    "SR-02": ["Activity", "Capability", "ResourceFlow"], # 映射 SR-02 → ["Activity", "Capability", "ResourceFlow"]，用于筛选与中文展示
    "SR-03": ["Rule", "Information"], # 映射 SR-03 → ["Rule", "Information"]，用于筛选与中文展示
    "SR-04": ["Location", "Event", "Data"], # 映射 SR-04 → ["Location", "Event", "Data"]，用于筛选与中文展示
    "SR-05": ["Objective", "Goals", "Capability"], # 映射 SR-05 → ["Objective", "Goals", "Capability"]，用于筛选与中文展示
    "SR-06": ["Measure", "Event", "Information"], # 映射 SR-06 → ["Measure", "Event", "Information"]，用于筛选与中文展示
    "SR-07": ["ResourceFlow", "Activity", "Information"], # 映射 SR-07 → ["ResourceFlow", "Activity", "Information"]，用于筛选与中文展示
}
_RULES: list[tuple[str, str]] = [ # 接口入参 _RULES，由调用方按契约传入
    ("SR-03", r"\b(rule|rules|prohibit|prohibited|require|required|must|shall|control|command)\b"),  # 处理规则通道
    ("SR-04", r"\b(terrain|weather|environment|area|zone|location|position|danger|obstacle|route)\b"),  # 处理位置
    ("SR-05", r"\b(objective|goal|purpose|secure|seize|defend|protect|target)\b"),  # 处理目标
    ("SR-06", r"\b(effect|effects|destroy|neutralize|suppress|defeat|delay|overcome|enhance)\b"), # 调用 b：执行对应业务步骤
    ("SR-07", r"\b(support|coordinate|synchronize|link|passage|relief|integrate|maintain|employ|provide)\b"), # 调用 b：执行对应业务步骤
    ("SR-01", r"\b(unit|units|force|forces|commander|soldier|team|organism|organization|system|personnel)\b"), # 调用 b：执行对应业务步骤
]
_ART_RE = re.compile(r"\bART\s+(\d+(?:\.\d+)*)\s*:?\s*([A-Za-z][A-Za-z0-9 ,'\-–/]{2,120})") # 定义模块级常量 _ART_RE，约束处理边界
_PAGE_RE = re.compile(r"=====\s*PAGE\s+(\d+)\s*=====", re.I) # 定义模块级常量 _PAGE_RE，约束处理边界

# 中文章节名（一级任务的业务语义锚点）
_SECTION_ZH = {
    "1.0": "机动与机动战职能", "1.1": "与部队投送和部署相关的战术行动", # 映射 1.0 → 机动与机动战职能", "1.1": "与部队投送和部署相关的战术行动，用于筛选与中文展示
    "1.2": "战术机动", "1.3": "战术部队机动", "1.4": "直接火力", # 映射 1.2 → 战术机动", "1.3": "战术部队机动", "1.4": "直接火力，用于筛选与中文展示
    "1.5": "占领地域", "1.6": "机动行动", "1.7": "反机动行动", # 映射 1.5 → 占领地域", "1.6": "机动行动", "1.7": "反机动行动，用于筛选与中文展示
    "1.8": "侦察", "1.9": "遮蔽", "1.10": "机动支援行动", # 映射 1.8 → 侦察", "1.9": "遮蔽", "1.10": "机动支援行动，用于筛选与中文展示
}


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def _clean_title(value: str) -> str: # 调用 _clean_title：执行对应业务步骤
    title = re.split(r"\.{3,}|\s+\d+-\d+\s*$", value)[0]  # 设定 标题：标题
    return title.strip(" .\t-–:")  # 返回标题，作为本步骤输出


def expected_roles(title: str) -> list[str]:  # 定义 expected_roles：标题
    """按任务标题推导七要素期望；任务角色 SR-02 恒存在。"""
    text = f" {title.lower()} "  # 设定 text：标题
    roles = {"SR-02"} # 设定 roles：保存当前步骤处理结果
    for role, pattern in _RULES:  # 遍历处理：角色，逐项执行下方逻辑
        if re.search(pattern, text):  # 条件判定：re.search(pattern, text):，命中后进入对应处理分支
            roles.add(role)  # 执行调用：角色
    if len(roles) == 1:  # 条件判定：len(roles) == 1:，命中后进入对应处理分支
        roles.add("SR-01") # 调用 add：执行对应业务步骤
    return [r for r in SR_LABELS if r in roles] # 返回当前计算或渲染结果


def task_title_zh(code: str, title_en: str, level: int) -> str:  # 定义 task_title_zh：编码
    """主名称必须是中文；英文只保留在 title_en 详情字段。"""
    from app.domain.services import label_service  # 引入 app.domain.services：提供本模块所需的基础能力

    translated = label_service.zh_label(title_en) # 调用 zh_label：执行对应业务步骤
    if translated and translated != title_en:  # 条件判定：translated and translated != title_en:，命中后进入对应处理分支
        return translated # 返回当前计算或渲染结果
    section = ".".join(code.split(".")[:2]) if code.count(".") >= 1 else code  # 设定 section：编码
    prefix = _SECTION_ZH.get(section) # 调用 get：按键读取字段值
    if level <= 1 and prefix:  # 条件判定：level <= 1 and prefix:，命中后进入对应处理分支
        return f"{prefix} · {title_en}" # 返回当前计算或渲染结果
    return f"{code} · {title_en}"  # 返回编码，作为本步骤输出


def parse_catalog(path: Path) -> list[dict]: # 调用 parse_catalog：执行对应业务步骤
    """从 ADRP 1-03 文本解析 ART 任务清单（目录 + 正文标题）。"""
    if not path.exists():  # 条件判定：not path.exists():，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    tasks: dict[str, dict] = {} # 接口入参 tasks，由调用方按契约传入
    page = 0  # 设定 页码：页码
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():  # 遍历处理：raw in path.read_text(encoding="utf-8", erro，逐项执行下方逻辑
        line = raw.strip() # 调用 strip：执行对应业务步骤
        pm = _PAGE_RE.search(line) # 调用 search：执行对应业务步骤
        if pm:  # 条件判定：pm:，命中后进入对应处理分支
            page = int(pm.group(1))  # 设定 页码：页码
            continue # 按业务契约完成当前步骤处理
        for m in _ART_RE.finditer(line):  # 遍历处理：m in _ART_RE.finditer(line):，逐项执行下方逻辑
            code = m.group(1)  # 设定 编码：编码
            title = _clean_title(m.group(2))  # 设定 标题：标题
            if not title or len(title) < 3:  # 条件判定：标题，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            old = tasks.get(code)  # 设定 old：编码
            # 目录标题优先：更完整、少噪声；正文标题出现时仅补全为空场景
            if old is None or (len(title) > len(old["title_en"]) and not title.isupper()):
                tasks[code] = {"code": code, "title_en": title, "source_page": page}  # 设定 编码：标题、编码、页码
    return sorted(tasks.values(), key=lambda r: [int(x) for x in r["code"].split(".")])  # 返回编码，作为本步骤输出


def source_catalog_path() -> Path: # 调用 source_catalog_path：执行对应业务步骤
    """优先读取灌数时的真实条令文本。"""
    base = Path(__file__).resolve().parents[3]  # backend/
    candidates = [ # 设定 candidates：保存当前步骤处理结果
        base / "data" / "ADRP_1-03_真实条令.txt", # 按业务契约完成当前步骤处理
        base / "data" / "uploads" / "ADRP_1-03_真实条令.txt", # 按业务契约完成当前步骤处理
    ]
    for p in candidates:  # 遍历处理：p in candidates:，逐项执行下方逻辑
        if p.exists():  # 条件判定：p.exists():，命中后进入对应处理分支
            return p # 返回当前计算或渲染结果
    return candidates[0] # 返回当前计算或渲染结果


def _parent_code(code: str) -> str | None:  # 定义 _parent_code：编码
    parts = code.split(".")  # 设定 parts：编码
    if len(parts) == 1:  # 条件判定：len(parts) == 1:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    return ".".join(parts[:-1]) # 调用 join：执行对应业务步骤


def _upsert_node(db: Session, *, code: str, title_zh: str, title_en: str,  # 定义 _upsert_node：编码
                 level: int, roles: list[str], source_page: int | None) -> int: # 字段 level，定义数据结构契约
    iri = f"kg:art:{code}"  # 设定 iri：编码、ART 任务清单
    row = db.execute(text("SELECT id FROM ontology_node WHERE iri=:i"), {"i": iri}).first()  # 设定 row：本体节点表
    now = _now() # 调用 _now：执行对应业务步骤
    if row:  # 条件判定：row:，命中后进入对应处理分支
        nid = int(row[0]) # 调用 int：转换为整数
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE ontology_node SET code=:c,label_zh=:lz,label_en=:le,layer='L1',"  # 设定 本体节点表、编码：中文标签、英文标签、本体层级
                 "data_group='Task',semantic_role='SR-02',source_ref=:sr WHERE id=:id"),  # 设定 DM2 数据组：语义角色码
            {"c": f"ART-{code}", "lz": title_zh, "le": title_en,  # 处理编码
             "sr": f"ADRP 1-03 p.{source_page or '-'}", "id": nid}, # 映射 sr → f"ADRP 1-03 p.{source_page or '-'}", "id": nid}，用于筛选与中文展示
        )
        return nid # 返回当前计算或渲染结果
    r = db.execute( # 调用 execute：执行数据库语句
        text("INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,semantic_role,"  # 处理本体节点表、语义角色码、DM2 数据组、中文标签、英文标签
             "definition,source_ref,frozen,created_at) "  # 处理创建时间、权威定义、冻结不可编辑
             "VALUES(:c,:i,:lz,:le,'L1','Task','SR-02',:df,:sr,0,:ca)"), # 调用 VALUES：执行对应业务步骤
        {"c": f"ART-{code}", "i": iri, "lz": title_zh, "le": title_en,  # 处理编码
         "df": " / ".join(f"{r}:{SR_LABELS[r]}" for r in roles), # 映射 df →  / ".join(f"{r}:{SR_LABELS[r]}" for r in roles)，用于筛选与中文展示
         "sr": f"ADRP 1-03 p.{source_page or '-'}", "ca": now}, # 映射 sr → f"ADRP 1-03 p.{source_page or '-'}", "ca": now}，用于筛选与中文展示
    )
    return int(r.lastrowid) # 调用 int：转换为整数


def rebuild(db: Session, *, user_id: int, user_name: str) -> dict:  # 定义 rebuild：操作人名称、操作人标识
    """幂等重建任务领域本体：任务节点 + 层级边 + 七要素 + 基础本体映射。"""
    catalog = parse_catalog(source_catalog_path()) # 调用 source_catalog_path：执行对应业务步骤
    if not catalog:  # 条件判定：not catalog:，命中后进入对应处理分支
        return {"tasks": 0, "edges": 0, "reason": "未找到 ADRP 1-03 任务清单原文"} # 返回当前计算或渲染结果
    node_ids: dict[str, int] = {} # 接口入参 node_ids，由调用方按契约传入
    role_rows = 0 # 设定 role_rows：保存当前步骤处理结果
    foundation_edges = 0 # 传入或设定 对应字段：按业务契约赋值
    for item in catalog:  # 遍历处理：item in catalog:，逐项执行下方逻辑
        code = item["code"]  # 接收编码入参，供本步骤按该维度处理
        level = max(0, len(code.split(".")) - 1)  # 设定 level：编码
        roles = expected_roles(item["title_en"]) # 调用 expected_roles：执行对应业务步骤
        zh = task_title_zh(code, item["title_en"], level)  # 设定 zh：编码
        nid = _upsert_node(db, code=code, title_zh=zh, title_en=item["title_en"],  # 设定 nid：编码
                           level=level, roles=roles, source_page=item.get("source_page")) # 调用 get：按键读取字段值
        node_ids[code] = nid  # 设定 编码：编码
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT INTO domain_ontology_task(task_code,parent_code,level,title_zh,title_en,"  # 处理ART 任务码
                 "foundation_group,semantic_roles_json,source_doc,source_page,created_at,updated_at) "  # 处理创建时间、更新时间
                 "VALUES(:c,:p,:l,:tz,:te,:fg,:rj,'ADRP 1-03',:sp,:ca,:ua) " # 调用 VALUES：执行对应业务步骤
                 "ON CONFLICT(task_code) DO UPDATE SET parent_code=excluded.parent_code,"  # 设定 ART 任务码：ART 任务码
                 "level=excluded.level,title_zh=excluded.title_zh,title_en=excluded.title_en," # 传入 "level 参数
                 "foundation_group=excluded.foundation_group,semantic_roles_json=excluded.semantic_roles_json," # 传入或设定 对应字段：按业务契约赋值
                 "source_page=excluded.source_page,updated_at=excluded.updated_at"),  # 设定 "source_page：更新时间
            {"c": code, "p": _parent_code(code), "l": level, "tz": zh, "te": item["title_en"],  # 处理编码
             "fg": SR_FOUNDATION[roles[0]][0] if roles else "Activity", # 映射 fg → SR_FOUNDATION[roles[0]][0] if roles else "Activity，用于筛选与中文展示
             "rj": json.dumps(roles, ensure_ascii=False), "sp": item.get("source_page"), # 映射 rj → json.dumps(roles, ensure_ascii=False), "sp": item.get("source_page")，用于筛选与中文展示
             "ca": _now(), "ua": _now()}, # 映射 ca → _now(), "ua": _now()}，用于筛选与中文展示
        )
        db.execute(text("DELETE FROM domain_task_element WHERE task_code=:c"), {"c": code})  # 写入数据库：ART 任务码、编码
        for role in roles:  # 遍历处理：角色，逐项执行下方逻辑
            groups = SR_FOUNDATION.get(role, [])  # 设定 groups：角色
            fid = None # 设定 fid：保存当前步骤处理结果
            fgroup = groups[0] if groups else None # 设定 fgroup：保存当前步骤处理结果
            for g in groups:  # 遍历处理：g in groups:，逐项执行下方逻辑
                found = db.execute( # 调用 execute：执行数据库语句
                    text("SELECT id FROM ontology_node WHERE layer='L0' AND data_group=:g LIMIT 1"), {"g": g}  # 设定 本体节点表、本体层级：DM2 数据组
                ).first() # 调用 first：执行对应业务步骤
                if found:  # 条件判定：found:，命中后进入对应处理分支
                    fid, fgroup = int(found[0]), g # 调用 int：转换为整数
                    break  # 处理break
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text("INSERT OR REPLACE INTO domain_task_element(task_code,semantic_role,foundation_group,"  # 处理语义角色码、ART 任务码
                     "foundation_node_id,expected,evidence_hint,created_at) "  # 处理创建时间
                     "VALUES(:c,:r,:fg,:fn,1,:eh,:ca)"), # 调用 VALUES：执行对应业务步骤
                {"c": code, "r": role, "fg": fgroup, "fn": fid,  # 处理编码、角色
                 "eh": SR_LABELS[role], "ca": _now()},  # 处理角色
            )
            role_rows += 1 # 传入 role_rows + 参数
            if fid:  # 条件判定：fid:，命中后进入对应处理分支
                db.execute(  # 执行数据库：按业务条件操作真实数据
                    text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,"  # 处理本体边表、关系起点、关系终点
                         "impl_status,source_ref,created_at) VALUES(:s,:t,'TASK_FOUNDATION','implemented',:sr,:ca)"),  # 处理实现状态、创建时间
                    {"s": nid, "t": fid, "sr": "ADRP 1-03 + DM2", "ca": _now()}, # 调用 _now：执行对应业务步骤
                )
                foundation_edges += 1 # 传入或设定 对应字段：按业务契约赋值

    hierarchy_edges = 0 # 设定 hierarchy_edges：保存当前步骤处理结果
    for code in node_ids:  # 遍历处理：编码，逐项执行下方逻辑
        parent = _parent_code(code)  # 设定 parent：编码
        if parent in node_ids:  # 条件判定：parent in node_ids:，命中后进入对应处理分支
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,"  # 处理本体边表、关系起点、关系终点
                     "impl_status,source_ref,created_at) VALUES(:s,:t,'TASK_SUBTASK','implemented',:sr,:ca)"),  # 处理实现状态、创建时间
                {"s": node_ids[parent], "t": node_ids[code], "sr": "ADRP 1-03 AUL", "ca": _now()},  # 处理编码
            )
            hierarchy_edges += 1 # 传入或设定 对应字段：按业务契约赋值
    # 清理旧任务节点边（只清任务节点发出的关系，避免触碰冻结 L0）
    db.execute(
        text("DELETE FROM ontology_edge WHERE relation_code IN ('TASK_SUBTASK','TASK_FOUNDATION') "  # 处理本体边表
             "AND source_id NOT IN (SELECT id FROM ontology_node WHERE iri LIKE 'kg:art:%')")  # 执行调用：本体节点表、关系起点、ART 任务清单
    )
    backfill = backfill_instances(db, node_ids) # 调用 backfill_instances：执行对应业务步骤
    # M44：按领域本体节点与真实证据确定性补齐全部有效实例的领域维与任务维
    from app.domain.services import dimension_backfill_service as dbs  # 延迟导入避免循环依赖
    dim_backfill = dbs.backfill_all(db)  # 存量四维归属回填
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    audit_service.record(db, user_id, user_name, "domain_ontology_rebuild", "ontology",  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id="ADRP-1-03", after={ # 设定 resource_id：保存当前步骤处理结果
                             "tasks": len(node_ids), "hierarchyEdges": hierarchy_edges, # 映射 tasks → len(node_ids), "hierarchyEdges": hierarchy_edges，用于筛选与中文展示
                             "foundationEdges": foundation_edges, "elementRows": role_rows, # 映射 foundationEdges → foundation_edges, "elementRows": role_rows，用于筛选与中文展示
                             "dimensionRate": dim_backfill["rate"], # M44：四维归属完整率
                         })
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"tasks": len(node_ids), "hierarchyEdges": hierarchy_edges, # 调用 len：获取集合长度
            "foundationEdges": foundation_edges, "elementRows": role_rows, # 映射 foundationEdges → foundation_edges, "elementRows": role_rows，用于筛选与中文展示
            "instancesBackfilled": backfill["instances"],  # 回填 ART 标签实例数
            "dimensionBackfill": dim_backfill}  # M44：四维归属回填统计


def ensure_built(db: Session, *, user_id: int = 1, user_name: str = "system") -> dict:  # 定义 ensure_built：操作人名称、操作人标识
    count = db.execute(text("SELECT COUNT(*) FROM domain_ontology_task")).scalar_one() # 调用 scalar_one：执行对应业务步骤
    if count > 0:  # 条件判定：count > 0:，命中后进入对应处理分支
        return {"tasks": int(count), "rebuilt": False} # 调用 int：转换为整数
    result = rebuild(db, user_id=user_id, user_name=user_name)  # 设定 结果：操作人名称、操作人标识
    return {**result, "rebuilt": True}  # 返回结果，作为本步骤输出


def stats(db: Session) -> dict: # 调用 stats：执行对应业务步骤
    task_count = int(db.execute(text("SELECT COUNT(*) FROM domain_ontology_task")).scalar_one()) # 调用 scalar_one：执行对应业务步骤
    levels = {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT level,COUNT(*) FROM domain_ontology_task GROUP BY level"))} # 调用 COUNT：执行对应业务步骤
    edges = {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT relation_code,COUNT(*) FROM ontology_edge WHERE relation_code LIKE 'TASK_%' GROUP BY relation_code"))}  # 处理本体边表
    covered = int(db.execute(text("SELECT COUNT(DISTINCT instance_id) FROM instance_task")).scalar_one()) # 调用 scalar_one：执行对应业务步骤
    checks = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT COUNT(*), AVG(coverage), SUM(conforms) FROM extraction_domain_check")).first()  # 执行调用：七要素合规校验
    return { # 返回当前计算或渲染结果
        "tasks": task_count, "levels": levels, "edges": edges, # 映射 tasks → task_count, "levels": levels, "edges": edges，用于筛选与中文展示
        "coveredInstances": covered, # 映射 coveredInstances → covered，用于筛选与中文展示
        "checks": int(checks[0] or 0), # 映射 checks → int(checks[0] or 0)，用于筛选与中文展示
        "avgCoverage": round(float(checks[1] or 0), 3), # 映射 avgCoverage → round(float(checks[1] or 0), 3)，用于筛选与中文展示
        "conformedChecks": int(checks[2] or 0), # 映射 conformedChecks → int(checks[2] or 0)，用于筛选与中文展示
    }


def list_tasks(db: Session, *, search: str | None, level: int | None, # 调用 list_tasks：执行对应业务步骤
               parent_code: str | None, page: int, limit: int) -> dict:  # 处理分页上限、页码
    where, params = ["1=1"], {}  # 设定 请求参数：请求参数
    if search:  # 条件判定：search:，命中后进入对应处理分支
        where.append("(t.task_code LIKE :q OR t.title_en LIKE :q OR t.title_zh LIKE :q)")  # 执行调用：ART 任务码
        params["q"] = f"%{search}%"  # 设定 请求参数：请求参数
    if level is not None:  # 条件判定：level is not None:，命中后进入对应处理分支
        where.append("t.level=:lv"); params["lv"] = level # 传入或设定 对应字段：请求参数
    if parent_code is not None:  # 条件判定：parent_code is not None:，命中后进入对应处理分支
        where.append("t.parent_code=:pc"); params["pc"] = parent_code # 传入或设定 对应字段：请求参数
    wsql = " AND ".join(where) # 调用 join：执行对应业务步骤
    total = db.execute(text(f"SELECT COUNT(*) FROM domain_ontology_task t WHERE {wsql}"), params).scalar_one()  # 设定 总条数：请求参数
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        f"SELECT t.*, (SELECT COUNT(*) FROM instance_task it WHERE it.task_code=t.task_code) AS instance_count "  # 接收ART 任务码入参，供本步骤按该维度处理
        f"FROM domain_ontology_task t WHERE {wsql} ORDER BY t.level, t.task_code LIMIT :lim OFFSET :off"  # 处理ART 任务码
    ), {**params, "lim": limit, "off": (page - 1) * limit}).mappings().all()  # 执行调用：请求参数、分页上限、页码
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        d["semanticRoles"] = json.loads(d.pop("semantic_roles_json") or "[]") # 调用 pop：执行对应业务步骤
        items.append(d)  # 执行调用：数据条目
    return {"items": items, "total": int(total), "page": page, "limit": limit}  # 返回数据条目、总条数、分页上限，作为本步骤输出


def task_detail(db: Session, code: str) -> dict:  # 定义 task_detail：编码
    row = db.execute(text("SELECT * FROM domain_ontology_task WHERE task_code=:c"), {"c": code}).mappings().first()  # 设定 row：ART 任务码、编码
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        raise NotFoundError("任务不存在")  # 抛出异常：NotFoundError("任务不存在")，中止当前流程并向上层传播
    d = dict(row) # 调用 dict：执行对应业务步骤
    d["semanticRoles"] = json.loads(d.pop("semantic_roles_json") or "[]") # 调用 pop：执行对应业务步骤
    elements = [dict(r) for r in db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT de.semantic_role,de.foundation_group,onl.label_zh AS foundationLabel "  # 处理语义角色码、中文标签
        "FROM domain_task_element de LEFT JOIN ontology_node onl ON onl.id=de.foundation_node_id "  # 设定 本体节点表：本体节点表
        "WHERE de.task_code=:c AND de.expected=1 ORDER BY de.semantic_role"), {"c": code}).mappings().all()]  # 设定 ART 任务码：语义角色码、编码
    for e in elements:  # 遍历处理：e in elements:，逐项执行下方逻辑
        e["roleLabel"] = SR_LABELS.get(e["semantic_role"], e["semantic_role"])  # 设定 e["roleLabel"]：语义角色码
    children = [dict(r) for r in db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT task_code,title_zh FROM domain_ontology_task WHERE parent_code=:c ORDER BY task_code"), {"c": code}).mappings().all()]  # 设定 ART 任务码：ART 任务码、编码
    instances = [dict(r) for r in db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT i.id,i.label,i.lifecycle_state FROM instance_task it JOIN instance i ON i.id=it.instance_id "  # 设定 知识实例、中文字段标签映射：知识实例、中文字段标签映射
        "WHERE it.task_code=:c AND i.deleted_at IS NULL ORDER BY i.id LIMIT 50"), {"c": code}).mappings().all()]  # 设定 ART 任务码：软删除时间、编码
    return {"task": d, "elements": elements, "children": children, "instances": instances}  # 返回任务要素，作为本步骤输出


def check_candidate(db: Session, *, task_code: str | None,  # 定义 check_candidate：ART 任务码
                    semantic_roles: list[str]) -> dict: # 字段 semantic_roles，定义数据结构契约
    """用领域本体核对抽取候选的七要素覆盖。"""
    if not task_code:  # 条件判定：ART 任务码，命中后进入对应处理分支
        return {"taskCode": None, "expectedRoles": [], "observedRoles": semantic_roles, # 返回当前计算或渲染结果
                "missingRoles": [], "coverage": 0.0, "conforms": False, "status": "no_task"}  # 处理七要素合规校验、状态
    row = db.execute(text("SELECT semantic_roles_json FROM domain_ontology_task WHERE task_code=:c"),  # 设定 row：ART 任务码
                     {"c": task_code}).first()  # 执行调用：ART 任务码
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return {"taskCode": task_code, "expectedRoles": [], "observedRoles": semantic_roles,  # 返回ART 任务码，作为本步骤输出
                "missingRoles": [], "coverage": 0.0, "conforms": False, "status": "unknown_task"}  # 处理七要素合规校验、状态
    expected = json.loads(row[0] or "[]") # 调用 loads：解析 JSON 文本为对象
    observed = [r for r in semantic_roles if r in expected] # 设定 observed：保存当前步骤处理结果
    missing = [r for r in expected if r not in semantic_roles] # 设定 missing：保存当前步骤处理结果
    coverage = round(len(observed) / max(1, len(expected)), 3) # 调用 len：获取集合长度
    return {"taskCode": task_code, "expectedRoles": expected,  # 返回ART 任务码，作为本步骤输出
            "observedRoles": semantic_roles, "missingRoles": missing, # 映射 observedRoles → semantic_roles, "missingRoles": missing，用于筛选与中文展示
            "coverage": coverage, "conforms": not missing,  # 处理七要素合规校验
            "status": "covered" if not missing else "partial"}  # 处理状态


def save_check(db: Session, *, result_id: int, check: dict) -> None: # 调用 save_check：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("INSERT OR REPLACE INTO extraction_domain_check(result_id,task_code,expected_roles_json,"  # 处理ART 任务码
             "observed_roles_json,missing_roles_json,coverage,conforms,created_at) "  # 处理创建时间、七要素合规校验
             "VALUES(:r,:t,:e,:o,:m,:cv,:cf,:ca)"), # 调用 VALUES：执行对应业务步骤
        {"r": result_id, "t": check.get("taskCode"), # 调用 get：按键读取字段值
         "e": json.dumps(check.get("expectedRoles", []), ensure_ascii=False), # 映射 e → json.dumps(check.get("expectedRoles", []), ensure_ascii=False)，用于筛选与中文展示
         "o": json.dumps(check.get("observedRoles", []), ensure_ascii=False), # 映射 o → json.dumps(check.get("observedRoles", []), ensure_ascii=False)，用于筛选与中文展示
         "m": json.dumps(check.get("missingRoles", []), ensure_ascii=False), # 映射 m → json.dumps(check.get("missingRoles", []), ensure_ascii=False)，用于筛选与中文展示
         "cv": check.get("coverage", 0), "cf": int(bool(check.get("conforms"))), "ca": _now()},  # 处理七要素合规校验
    )


def task_code_from_label(label: str) -> str | None:  # 定义 task_code_from_label：中文字段标签映射
    m = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", label or "")  # 设定 m：中文字段标签映射
    return m.group(1) if m else None # 调用 group：执行对应业务步骤


def task_codes_in_text(text: str) -> list[str]: # 调用 task_codes_in_text：执行对应业务步骤
    """从段落中解析出现的 ART 任务码（去重，按层级排序）。"""
    codes = set(re.findall(r"\bART\s+(\d+(?:\.\d+)*)\b", text or "", flags=re.I)) # 调用 findall：执行对应业务步骤
    return sorted(codes, key=lambda s: [int(x) for x in s.split(".")]) # 调用 split：执行对应业务步骤


def role_views(roles: list[str]) -> list[str]: # 调用 role_views：执行对应业务步骤
    """七要素 → 推荐 DoDAF 视图（不超过 52 视图范围）。"""
    mapping = { # 设定 mapping：保存当前步骤处理结果
        "SR-01": ["AV-2", "OV-4"], # 映射 SR-01 → ["AV-2", "OV-4"]，用于筛选与中文展示
        "SR-02": ["OV-5a", "OV-5b", "DIV-1"], # 映射 SR-02 → ["OV-5a", "OV-5b", "DIV-1"]，用于筛选与中文展示
        "SR-03": ["OV-6a"], # 映射 SR-03 → ["OV-6a"]，用于筛选与中文展示
        "SR-04": ["OV-2"], # 映射 SR-04 → ["OV-2"]，用于筛选与中文展示
        "SR-05": ["CV-1", "CV-2"], # 映射 SR-05 → ["CV-1", "CV-2"]，用于筛选与中文展示
        "SR-06": ["OV-6b", "OV-6c"], # 映射 SR-06 → ["OV-6b", "OV-6c"]，用于筛选与中文展示
        "SR-07": ["OV-3", "SV-5a"], # 映射 SR-07 → ["OV-3", "SV-5a"]，用于筛选与中文展示
    }
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    for role in roles:  # 遍历处理：角色，逐项执行下方逻辑
        for code in mapping.get(role, []):  # 遍历处理：编码、角色，逐项执行下方逻辑
            if code not in out:  # 条件判定：编码，命中后进入对应处理分支
                out.append(code)  # 执行调用：编码
    return out or ["AV-1", "AV-2"] # 返回当前计算或渲染结果


def backfill_instances(db: Session, task_ids: dict[str, int]) -> dict: # 调用 backfill_instances：执行对应业务步骤
    """把已有实例的标签任务码回填到任务维/本体维/视图维。"""
    updated = 0 # 设定 updated：保存当前步骤处理结果
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id,label FROM instance WHERE deleted_at IS NULL AND label LIKE 'ART %'")).all()  # 执行调用：软删除时间、知识实例、中文字段标签映射
    for iid, label in rows:  # 遍历处理：中文字段标签映射，逐项执行下方逻辑
        code = task_code_from_label(str(label))  # 设定 编码：中文字段标签映射
        if not code or code not in task_ids:  # 条件判定：编码，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        db.execute(text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),  # 写入数据库：ART 任务码
                   {"i": int(iid), "t": code})  # 执行调用：编码
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),  # 处理本体节点锚点
            {"i": int(iid), "n": task_ids[code]})  # 执行调用：编码
        roles_row = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT semantic_roles_json FROM domain_ontology_task WHERE task_code=:c"), {"c": code}).first()  # 设定 ART 任务码：编码
        roles = json.loads(roles_row[0] or "[]") if roles_row else ["SR-02"] # 调用 loads：解析 JSON 文本为对象
        groups = [r[0] for r in db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT DISTINCT foundation_group FROM domain_task_element " # 按业务契约完成当前步骤处理
            "WHERE task_code=:c AND foundation_group IS NOT NULL"), {"c": code}).all()]  # 设定 ART 任务码：编码
        for g in groups:  # 遍历处理：g in groups:，逐项执行下方逻辑
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"), # 调用 VALUES：执行对应业务步骤
                {"i": int(iid), "d": g}) # 调用 int：转换为整数
        for v in role_views(roles):  # 遍历处理：v in role_views(roles):，逐项执行下方逻辑
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),  # 处理DoDAF 视图码
                {"i": int(iid), "v": v}) # 调用 int：转换为整数
        updated += 1 # 传入 updated + 参数
    return {"instances": updated} # 返回当前计算或渲染结果


def task_nodes_for_codes(db: Session, codes: list[str]) -> list[dict]: # 调用 task_nodes_for_codes：执行对应业务步骤
    """供抽取提示词使用：只带命中的任务，避免 899 节点淹没上下文。"""
    if not codes:  # 条件判定：not codes:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    marks = ",".join(f":c{i}" for i in range(len(codes))) # 调用 len：获取集合长度
    params = {f"c{i}": c for i, c in enumerate(codes)}  # 设定 请求参数：请求参数
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        f"SELECT task_code,title_zh,title_en,level,semantic_roles_json FROM domain_ontology_task "  # 处理ART 任务码
        f"WHERE task_code IN ({marks}) ORDER BY task_code"), params).mappings().all()  # 执行调用：ART 任务码、请求参数
    nodes = [] # 设定 nodes：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        d["semanticRoles"] = json.loads(d.pop("semantic_roles_json") or "[]") # 调用 pop：执行对应业务步骤
        nodes.append(d) # 调用 append：追加条目到集合
    return nodes # 返回当前计算或渲染结果

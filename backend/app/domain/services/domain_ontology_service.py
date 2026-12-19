"""任务领域本体服务：把 ADRP 1-03 任务清单编译成领域本体语义网络。

设计要点：
- L0 基础本体冻结不动；任务编译为 L1 领域本体节点。
- 任务码（1 / 1.1 / 1.1.1 ...）形成层级关系 TASK_SUBTASK。
- 每条任务按标题语义映射到 L0 数据组，形成 TASK_FOUNDATION 边。
- 七要素 SR-01..07 作为任务期望要素，供抽取候选核对与 52 视图覆盖统计。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.services import audit_service

SR_LABELS = {
    "SR-01": "实体", "SR-02": "任务", "SR-03": "规则", "SR-04": "环境",
    "SR-05": "目标", "SR-06": "效果", "SR-07": "关系",
}
# 七要素 → 基础本体数据组（优先顺序）
SR_FOUNDATION: dict[str, list[str]] = {
    "SR-01": ["Organization", "System", "Person", "Information", "Data", "Measure"],
    "SR-02": ["Activity", "Capability", "ResourceFlow"],
    "SR-03": ["Rule", "Information"],
    "SR-04": ["Location", "Event", "Data"],
    "SR-05": ["Objective", "Goals", "Capability"],
    "SR-06": ["Measure", "Event", "Information"],
    "SR-07": ["ResourceFlow", "Activity", "Information"],
}
_RULES: list[tuple[str, str]] = [
    ("SR-03", r"\b(rule|rules|prohibit|prohibited|require|required|must|shall|control|command)\b"),
    ("SR-04", r"\b(terrain|weather|environment|area|zone|location|position|danger|obstacle|route)\b"),
    ("SR-05", r"\b(objective|goal|purpose|secure|seize|defend|protect|target)\b"),
    ("SR-06", r"\b(effect|effects|destroy|neutralize|suppress|defeat|delay|overcome|enhance)\b"),
    ("SR-07", r"\b(support|coordinate|synchronize|link|passage|relief|integrate|maintain|employ|provide)\b"),
    ("SR-01", r"\b(unit|units|force|forces|commander|soldier|team|organism|organization|system|personnel)\b"),
]
_ART_RE = re.compile(r"\bART\s+(\d+(?:\.\d+)*)\s*:?\s*([A-Za-z][A-Za-z0-9 ,'\-–/]{2,120})")
_PAGE_RE = re.compile(r"=====\s*PAGE\s+(\d+)\s*=====", re.I)

# 中文章节名（一级任务的业务语义锚点）
_SECTION_ZH = {
    "1.0": "机动与机动战职能", "1.1": "与部队投送和部署相关的战术行动",
    "1.2": "战术机动", "1.3": "战术部队机动", "1.4": "直接火力",
    "1.5": "占领地域", "1.6": "机动行动", "1.7": "反机动行动",
    "1.8": "侦察", "1.9": "遮蔽", "1.10": "机动支援行动",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_title(value: str) -> str:
    title = re.split(r"\.{3,}|\s+\d+-\d+\s*$", value)[0]
    return title.strip(" .\t-–:")


def expected_roles(title: str) -> list[str]:
    """按任务标题推导七要素期望；任务角色 SR-02 恒存在。"""
    text = f" {title.lower()} "
    roles = {"SR-02"}
    for role, pattern in _RULES:
        if re.search(pattern, text):
            roles.add(role)
    if len(roles) == 1:
        roles.add("SR-01")
    return [r for r in SR_LABELS if r in roles]


def task_title_zh(code: str, title_en: str, level: int) -> str:
    """主名称必须是中文；英文只保留在 title_en 详情字段。"""
    from app.domain.services import label_service

    translated = label_service.zh_label(title_en)
    if translated and translated != title_en:
        return translated
    section = ".".join(code.split(".")[:2]) if code.count(".") >= 1 else code
    prefix = _SECTION_ZH.get(section)
    if level <= 1 and prefix:
        return f"{prefix} · {title_en}"
    return f"{code} · {title_en}"


def parse_catalog(path: Path) -> list[dict]:
    """从 ADRP 1-03 文本解析 ART 任务清单（目录 + 正文标题）。"""
    if not path.exists():
        return []
    tasks: dict[str, dict] = {}
    page = 0
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        pm = _PAGE_RE.search(line)
        if pm:
            page = int(pm.group(1))
            continue
        for m in _ART_RE.finditer(line):
            code = m.group(1)
            title = _clean_title(m.group(2))
            if not title or len(title) < 3:
                continue
            old = tasks.get(code)
            # 目录标题优先：更完整、少噪声；正文标题出现时仅补全为空场景
            if old is None or (len(title) > len(old["title_en"]) and not title.isupper()):
                tasks[code] = {"code": code, "title_en": title, "source_page": page}
    return sorted(tasks.values(), key=lambda r: [int(x) for x in r["code"].split(".")])


def source_catalog_path() -> Path:
    """优先读取灌数时的真实条令文本。"""
    base = Path(__file__).resolve().parents[3]  # backend/
    candidates = [
        base / "data" / "ADRP_1-03_真实条令.txt",
        base / "data" / "uploads" / "ADRP_1-03_真实条令.txt",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


def _parent_code(code: str) -> str | None:
    parts = code.split(".")
    if len(parts) == 1:
        return None
    return ".".join(parts[:-1])


def _upsert_node(db: Session, *, code: str, title_zh: str, title_en: str,
                 level: int, roles: list[str], source_page: int | None) -> int:
    iri = f"kg:art:{code}"
    row = db.execute(text("SELECT id FROM ontology_node WHERE iri=:i"), {"i": iri}).first()
    now = _now()
    if row:
        nid = int(row[0])
        db.execute(
            text("UPDATE ontology_node SET code=:c,label_zh=:lz,label_en=:le,layer='L1',"
                 "data_group='Task',semantic_role='SR-02',source_ref=:sr WHERE id=:id"),
            {"c": f"ART-{code}", "lz": title_zh, "le": title_en,
             "sr": f"ADRP 1-03 p.{source_page or '-'}", "id": nid},
        )
        return nid
    r = db.execute(
        text("INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,semantic_role,"
             "definition,source_ref,frozen,created_at) "
             "VALUES(:c,:i,:lz,:le,'L1','Task','SR-02',:df,:sr,0,:ca)"),
        {"c": f"ART-{code}", "i": iri, "lz": title_zh, "le": title_en,
         "df": " / ".join(f"{r}:{SR_LABELS[r]}" for r in roles),
         "sr": f"ADRP 1-03 p.{source_page or '-'}", "ca": now},
    )
    return int(r.lastrowid)


def rebuild(db: Session, *, user_id: int, user_name: str) -> dict:
    """幂等重建任务领域本体：任务节点 + 层级边 + 七要素 + 基础本体映射。"""
    catalog = parse_catalog(source_catalog_path())
    if not catalog:
        return {"tasks": 0, "edges": 0, "reason": "未找到 ADRP 1-03 任务清单原文"}
    node_ids: dict[str, int] = {}
    role_rows = 0
    foundation_edges = 0
    for item in catalog:
        code = item["code"]
        level = max(0, len(code.split(".")) - 1)
        roles = expected_roles(item["title_en"])
        zh = task_title_zh(code, item["title_en"], level)
        nid = _upsert_node(db, code=code, title_zh=zh, title_en=item["title_en"],
                           level=level, roles=roles, source_page=item.get("source_page"))
        node_ids[code] = nid
        db.execute(
            text("INSERT INTO domain_ontology_task(task_code,parent_code,level,title_zh,title_en,"
                 "foundation_group,semantic_roles_json,source_doc,source_page,created_at,updated_at) "
                 "VALUES(:c,:p,:l,:tz,:te,:fg,:rj,'ADRP 1-03',:sp,:ca,:ua) "
                 "ON CONFLICT(task_code) DO UPDATE SET parent_code=excluded.parent_code,"
                 "level=excluded.level,title_zh=excluded.title_zh,title_en=excluded.title_en,"
                 "foundation_group=excluded.foundation_group,semantic_roles_json=excluded.semantic_roles_json,"
                 "source_page=excluded.source_page,updated_at=excluded.updated_at"),
            {"c": code, "p": _parent_code(code), "l": level, "tz": zh, "te": item["title_en"],
             "fg": SR_FOUNDATION[roles[0]][0] if roles else "Activity",
             "rj": json.dumps(roles, ensure_ascii=False), "sp": item.get("source_page"),
             "ca": _now(), "ua": _now()},
        )
        db.execute(text("DELETE FROM domain_task_element WHERE task_code=:c"), {"c": code})
        for role in roles:
            groups = SR_FOUNDATION.get(role, [])
            fid = None
            fgroup = groups[0] if groups else None
            for g in groups:
                found = db.execute(
                    text("SELECT id FROM ontology_node WHERE layer='L0' AND data_group=:g LIMIT 1"), {"g": g}
                ).first()
                if found:
                    fid, fgroup = int(found[0]), g
                    break
            db.execute(
                text("INSERT OR REPLACE INTO domain_task_element(task_code,semantic_role,foundation_group,"
                     "foundation_node_id,expected,evidence_hint,created_at) "
                     "VALUES(:c,:r,:fg,:fn,1,:eh,:ca)"),
                {"c": code, "r": role, "fg": fgroup, "fn": fid,
                 "eh": SR_LABELS[role], "ca": _now()},
            )
            role_rows += 1
            if fid:
                db.execute(
                    text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,"
                         "impl_status,source_ref,created_at) VALUES(:s,:t,'TASK_FOUNDATION','implemented',:sr,:ca)"),
                    {"s": nid, "t": fid, "sr": "ADRP 1-03 + DM2", "ca": _now()},
                )
                foundation_edges += 1

    hierarchy_edges = 0
    for code in node_ids:
        parent = _parent_code(code)
        if parent in node_ids:
            db.execute(
                text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,"
                     "impl_status,source_ref,created_at) VALUES(:s,:t,'TASK_SUBTASK','implemented',:sr,:ca)"),
                {"s": node_ids[parent], "t": node_ids[code], "sr": "ADRP 1-03 AUL", "ca": _now()},
            )
            hierarchy_edges += 1
    # 清理旧任务节点边（只清任务节点发出的关系，避免触碰冻结 L0）
    db.execute(
        text("DELETE FROM ontology_edge WHERE relation_code IN ('TASK_SUBTASK','TASK_FOUNDATION') "
             "AND source_id NOT IN (SELECT id FROM ontology_node WHERE iri LIKE 'kg:art:%')")
    )
    backfill = backfill_instances(db, node_ids)
    db.commit()
    audit_service.record(db, user_id, user_name, "domain_ontology_rebuild", "ontology",
                         resource_id="ADRP-1-03", after={
                             "tasks": len(node_ids), "hierarchyEdges": hierarchy_edges,
                             "foundationEdges": foundation_edges, "elementRows": role_rows,
                         })
    db.commit()
    return {"tasks": len(node_ids), "hierarchyEdges": hierarchy_edges,
            "foundationEdges": foundation_edges, "elementRows": role_rows,
            "instancesBackfilled": backfill["instances"]}


def ensure_built(db: Session, *, user_id: int = 1, user_name: str = "system") -> dict:
    count = db.execute(text("SELECT COUNT(*) FROM domain_ontology_task")).scalar_one()
    if count > 0:
        return {"tasks": int(count), "rebuilt": False}
    result = rebuild(db, user_id=user_id, user_name=user_name)
    return {**result, "rebuilt": True}


def stats(db: Session) -> dict:
    task_count = int(db.execute(text("SELECT COUNT(*) FROM domain_ontology_task")).scalar_one())
    levels = {r[0]: int(r[1]) for r in db.execute(
        text("SELECT level,COUNT(*) FROM domain_ontology_task GROUP BY level"))}
    edges = {r[0]: int(r[1]) for r in db.execute(
        text("SELECT relation_code,COUNT(*) FROM ontology_edge WHERE relation_code LIKE 'TASK_%' GROUP BY relation_code"))}
    covered = int(db.execute(text("SELECT COUNT(DISTINCT instance_id) FROM instance_task")).scalar_one())
    checks = db.execute(text(
        "SELECT COUNT(*), AVG(coverage), SUM(conforms) FROM extraction_domain_check")).first()
    return {
        "tasks": task_count, "levels": levels, "edges": edges,
        "coveredInstances": covered,
        "checks": int(checks[0] or 0),
        "avgCoverage": round(float(checks[1] or 0), 3),
        "conformedChecks": int(checks[2] or 0),
    }


def list_tasks(db: Session, *, search: str | None, level: int | None,
               parent_code: str | None, page: int, limit: int) -> dict:
    where, params = ["1=1"], {}
    if search:
        where.append("(t.task_code LIKE :q OR t.title_en LIKE :q OR t.title_zh LIKE :q)")
        params["q"] = f"%{search}%"
    if level is not None:
        where.append("t.level=:lv"); params["lv"] = level
    if parent_code is not None:
        where.append("t.parent_code=:pc"); params["pc"] = parent_code
    wsql = " AND ".join(where)
    total = db.execute(text(f"SELECT COUNT(*) FROM domain_ontology_task t WHERE {wsql}"), params).scalar_one()
    rows = db.execute(text(
        f"SELECT t.*, (SELECT COUNT(*) FROM instance_task it WHERE it.task_code=t.task_code) AS instance_count "
        f"FROM domain_ontology_task t WHERE {wsql} ORDER BY t.level, t.task_code LIMIT :lim OFFSET :off"
    ), {**params, "lim": limit, "off": (page - 1) * limit}).mappings().all()
    items = []
    for r in rows:
        d = dict(r)
        d["semanticRoles"] = json.loads(d.pop("semantic_roles_json") or "[]")
        items.append(d)
    return {"items": items, "total": int(total), "page": page, "limit": limit}


def task_detail(db: Session, code: str) -> dict:
    row = db.execute(text("SELECT * FROM domain_ontology_task WHERE task_code=:c"), {"c": code}).mappings().first()
    if not row:
        raise NotFoundError("任务不存在")
    d = dict(row)
    d["semanticRoles"] = json.loads(d.pop("semantic_roles_json") or "[]")
    elements = [dict(r) for r in db.execute(text(
        "SELECT de.semantic_role,de.foundation_group,onl.label_zh AS foundationLabel "
        "FROM domain_task_element de LEFT JOIN ontology_node onl ON onl.id=de.foundation_node_id "
        "WHERE de.task_code=:c AND de.expected=1 ORDER BY de.semantic_role"), {"c": code}).mappings().all()]
    for e in elements:
        e["roleLabel"] = SR_LABELS.get(e["semantic_role"], e["semantic_role"])
    children = [dict(r) for r in db.execute(text(
        "SELECT task_code,title_zh FROM domain_ontology_task WHERE parent_code=:c ORDER BY task_code"), {"c": code}).mappings().all()]
    instances = [dict(r) for r in db.execute(text(
        "SELECT i.id,i.label,i.lifecycle_state FROM instance_task it JOIN instance i ON i.id=it.instance_id "
        "WHERE it.task_code=:c AND i.deleted_at IS NULL ORDER BY i.id LIMIT 50"), {"c": code}).mappings().all()]
    return {"task": d, "elements": elements, "children": children, "instances": instances}


def check_candidate(db: Session, *, task_code: str | None,
                    semantic_roles: list[str]) -> dict:
    """用领域本体核对抽取候选的七要素覆盖。"""
    if not task_code:
        return {"taskCode": None, "expectedRoles": [], "observedRoles": semantic_roles,
                "missingRoles": [], "coverage": 0.0, "conforms": False, "status": "no_task"}
    row = db.execute(text("SELECT semantic_roles_json FROM domain_ontology_task WHERE task_code=:c"),
                     {"c": task_code}).first()
    if not row:
        return {"taskCode": task_code, "expectedRoles": [], "observedRoles": semantic_roles,
                "missingRoles": [], "coverage": 0.0, "conforms": False, "status": "unknown_task"}
    expected = json.loads(row[0] or "[]")
    observed = [r for r in semantic_roles if r in expected]
    missing = [r for r in expected if r not in semantic_roles]
    coverage = round(len(observed) / max(1, len(expected)), 3)
    return {"taskCode": task_code, "expectedRoles": expected,
            "observedRoles": semantic_roles, "missingRoles": missing,
            "coverage": coverage, "conforms": not missing,
            "status": "covered" if not missing else "partial"}


def save_check(db: Session, *, result_id: int, check: dict) -> None:
    db.execute(
        text("INSERT OR REPLACE INTO extraction_domain_check(result_id,task_code,expected_roles_json,"
             "observed_roles_json,missing_roles_json,coverage,conforms,created_at) "
             "VALUES(:r,:t,:e,:o,:m,:cv,:cf,:ca)"),
        {"r": result_id, "t": check.get("taskCode"),
         "e": json.dumps(check.get("expectedRoles", []), ensure_ascii=False),
         "o": json.dumps(check.get("observedRoles", []), ensure_ascii=False),
         "m": json.dumps(check.get("missingRoles", []), ensure_ascii=False),
         "cv": check.get("coverage", 0), "cf": int(bool(check.get("conforms"))), "ca": _now()},
    )


def task_code_from_label(label: str) -> str | None:
    m = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", label or "")
    return m.group(1) if m else None


def task_codes_in_text(text: str) -> list[str]:
    """从段落中解析出现的 ART 任务码（去重，按层级排序）。"""
    codes = set(re.findall(r"\bART\s+(\d+(?:\.\d+)*)\b", text or "", flags=re.I))
    return sorted(codes, key=lambda s: [int(x) for x in s.split(".")])


def role_views(roles: list[str]) -> list[str]:
    """七要素 → 推荐 DoDAF 视图（不超过 52 视图范围）。"""
    mapping = {
        "SR-01": ["AV-2", "OV-4"],
        "SR-02": ["OV-5a", "OV-5b", "DIV-1"],
        "SR-03": ["OV-6a"],
        "SR-04": ["OV-2"],
        "SR-05": ["CV-1", "CV-2"],
        "SR-06": ["OV-6b", "OV-6c"],
        "SR-07": ["OV-3", "SV-5a"],
    }
    out: list[str] = []
    for role in roles:
        for code in mapping.get(role, []):
            if code not in out:
                out.append(code)
    return out or ["AV-1", "AV-2"]


def backfill_instances(db: Session, task_ids: dict[str, int]) -> dict:
    """把已有实例的标签任务码回填到任务维/本体维/视图维。"""
    updated = 0
    rows = db.execute(text(
        "SELECT id,label FROM instance WHERE deleted_at IS NULL AND label LIKE 'ART %'")).all()
    for iid, label in rows:
        code = task_code_from_label(str(label))
        if not code or code not in task_ids:
            continue
        db.execute(text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),
                   {"i": int(iid), "t": code})
        db.execute(text(
            "INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),
            {"i": int(iid), "n": task_ids[code]})
        roles_row = db.execute(text(
            "SELECT semantic_roles_json FROM domain_ontology_task WHERE task_code=:c"), {"c": code}).first()
        roles = json.loads(roles_row[0] or "[]") if roles_row else ["SR-02"]
        groups = [r[0] for r in db.execute(text(
            "SELECT DISTINCT foundation_group FROM domain_task_element "
            "WHERE task_code=:c AND foundation_group IS NOT NULL"), {"c": code}).all()]
        for g in groups:
            db.execute(text(
                "INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"),
                {"i": int(iid), "d": g})
        for v in role_views(roles):
            db.execute(text(
                "INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),
                {"i": int(iid), "v": v})
        updated += 1
    return {"instances": updated}


def task_nodes_for_codes(db: Session, codes: list[str]) -> list[dict]:
    """供抽取提示词使用：只带命中的任务，避免 899 节点淹没上下文。"""
    if not codes:
        return []
    marks = ",".join(f":c{i}" for i in range(len(codes)))
    params = {f"c{i}": c for i, c in enumerate(codes)}
    rows = db.execute(text(
        f"SELECT task_code,title_zh,title_en,level,semantic_roles_json FROM domain_ontology_task "
        f"WHERE task_code IN ({marks}) ORDER BY task_code"), params).mappings().all()
    nodes = []
    for r in rows:
        d = dict(r)
        d["semanticRoles"] = json.loads(d.pop("semantic_roles_json") or "[]")
        nodes.append(d)
    return nodes

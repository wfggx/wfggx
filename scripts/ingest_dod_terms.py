"""从配置数据源真实引接美国国防部 JP 1-02 军事术语。

流程：
1. 读取 data_sources/dod_terms.source.json
2. 校验/下载主源（开源 JP 1-02 SQLite）与权威交叉核验源（NPS 官方 JP 1-02 PDF）
3. 真实解析词条、定义、出处、Also called 缩写、See also 参见
4. 按 DM2 12 数据组 + 六类本体要素做可解释分类（记录命中证据词）
5. 与系统已有中英双语标准术语精确匹配，补充真实中文译名（不臆造）
6. 输出 backend/data/dod_terms.json 与引接报告

所有数据来自配置的数据源文件，无硬编码词条。
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CONFIG = ROOT / "data_sources" / "dod_terms.source.json"
OUT_DATA = ROOT / "backend" / "data" / "dod_terms.json"
OUT_REPORT = ROOT / "data_sources" / "dod" / "ingest_report.json"

# DM2 12 数据组分类词表：按 specificity 从高到低匹配，命中即记录证据
GROUP_KEYWORDS: dict[str, list[str]] = {
    "Goals": [
        "desired effect", "end state", "objective", "goal", "purpose", "aim",
        "strategic objective", "campaign objective", "effect",
    ],
    "Capability": [
        "capability", "capacity to", "ability to", "readiness", "proficiency",
        "core competency", "essential task",
    ],
    "Activities": [
        "operation", "activity", "maneuver", "attack", "defense", "reconnaissance",
        "movement", "engagement", "exercise of", "conduct of", "employment of",
        "action", "task", "mission", "campaign", "battle", "airlift", "strike",
        "interdiction", "surveillance", "collection", "assessment", "coordination",
    ],
    "Performer": [
        "commander", "command", "force", "unit", "organization", "component",
        "headquarters", "staff", "agency", "service", "soldier", "marine",
        "airman", "sailor", "personnel", "team", "group", "squad", "battalion",
        "brigade", "division", "corps", "army", "navy", "air force", "person",
        "leader", "officer", "element", "detachment",
    ],
    "Services": [
        "service", "support provided", "medical service", "logistics service",
        "communications service", "intelligence service", "transportation service",
        "facility", "maintenance", "supply service", "engineering support",
    ],
    "ResourceFlows": [
        "equipment", "weapon", "system", "material", "supply", "supplies",
        "ammunition", "fuel", "vehicle", "aircraft", "ship", "vessel", "missile",
        "resource", "asset", "platform", "sENSOR", "radar", "weapon system",
        "transport", "lift", "cargo", "munitions", "force flow",
    ],
    "InformationAndData": [
        "information", "data", "intelligence", "report", "estimate", "message",
        "order", "directive", "plan", "doctrine", "publication", "map", "chart",
        "imagery", "database", "record", "document", "knowledge", "analysis",
        "assessment", "indicator", "signature", "term", "definition", "acronym",
    ],
    "Project": [
        "program", "project", "acquisition", "procurement", "development program",
        "modernization", "fielding", "deployment schedule", "milestone",
    ],
    "TrainingSkillEducation": [
        "training", "exercise", "drill", "education", "skill", "qualification",
        "certification", "proficiency training", "school", "instruction",
        "rehearsal", "readiness training",
    ],
    "Rules": [
        "law of war", "policy", "rule", "procedure", "regulation", "directive",
        "authority", "authorization", "prohibition", "restriction", "principle",
        "doctrinal principle", "constraint", "criteria", "standard", "must",
        "shall", "prohibited", "governs", "legal",
    ],
    "Measures": [
        "measure", "metric", "indicator of effectiveness", "measure of effectiveness",
        "measure of performance", "assessment criteria", "benchmark", "threshold",
        "rating", "scale", "percentage", "rate", "probability", "score",
    ],
    "Locations": [
        "area", "region", "zone", "location", "base", "site", "facility",
        "territory", "theater", "geographic", "geographical", "boundary",
        "airspace", "sea", "port", "airfield", "airport", "position", "sector",
        "corridor", "route", "lines of communication", "forward operating",
    ],
}
GROUP_KEYWORDS["ResourceFlows"] = [x.lower() for x in GROUP_KEYWORDS["ResourceFlows"]]

# 六类本体要素判定
ELEMENT_PATTERNS: list[tuple[str, list[str]]] = [
    ("relation", [
        "relationship between", "relationship among", "relates to", "association between",
        "command relationship", "coordinating authority", "operational control",
        "administrative control", "tactical control", "support relationship",
    ]),
    ("rule", [
        "prohibited", "must be", "shall be", "is authorized", "are authorized",
        "policy", "governs", "law of war", "rules of engagement", "procedure for",
        "restriction", "constraint", "criteria for", "standard for", "principle that",
    ]),
    ("axiom", [
        "fundamental principle", "basic principle", "doctrinal premise", "axiom",
        "self-evident", "cornerstone of", "foundational",
    ]),
    ("function", [
        "function of", "method of", "means of", "process for", "formula",
        "calculation", "mechanism for", "process by which", "system for",
    ]),
    ("action", [
        "the act of", "the process of", "employment of", "conduct of",
        "execution of", "performance of", "providing", "conducting",
        "attacking", "defending", "moving", "maneuvering", "collecting",
        "assessing", "coordinating", "controlling", "planning", "directing",
    ]),
]

# 官方 DM2 关系名 -> 关系码
DM2_REL_EN = {
    "instanceOf": "R01", "superSubtype": "R02", "wholePart": "R03",
    "temporalWholePart": "R04", "interface": "R05", "tuple": "R06", "identity": "R07",
    "supports": "R08", "enables": "R09", "performedBy": "R10", "performs": "R11",
    "produces": "R12", "consumes": "R13", "constrains": "R14", "locatedAt": "R15",
    "measuredBy": "R16", "describes": "R17", "realizes": "R18", "delivers": "R19",
    "requiresSkill": "R20", "dependsOn": "R21", "affects": "R22", "uses": "R23",
    "governs": "R24", "participatesIn": "R25", "constrainedBy": "R26",
    "capableOf": "R27", "derivedFrom": "R28", "hasAspect": "R29", "alignedTo": "R30",
    "relatedTerm": "R31", "basedOnAuthority": "R32", "responsibleFor": "R33",
    "requires": "R34", "conflictsWith": "R35", "supersedes": "R36", "hasPedigree": "R37",
}

AC_RE = re.compile(r"\bAlso called\s+([^.;]+)", re.I)
SA_RE = re.compile(r"\bSee also\s+([^.;]+)", re.I)
PDF_ENTRY_RE = re.compile(r"^([a-z][a-z0-9 ,\-/()&'.]+?)\s+[—–-]\s+")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_file(url: str, path: Path, expected_sha: str) -> None:
    if path.exists() and sha256(path) == expected_sha:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "doctrine-kg-ingest/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp, path.open("wb") as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    actual = sha256(path)
    if actual != expected_sha:
        raise RuntimeError(f"校验失败 {path.name}: expected {expected_sha}, got {actual}")


def load_primary(cfg: dict) -> list[dict]:
    primary = next(s for s in cfg["sources"] if s["role"] == "primary")
    ensure_file(primary["downloadUrl"], ROOT / primary["localArchive"], primary["archiveSha256"])
    archive = ROOT / primary["localArchive"]
    local = ROOT / primary["localFile"]
    with zipfile.ZipFile(archive) as z:
        member = primary["memberPath"]
        if not local.exists() or sha256(local) != primary["sha256"]:
            data = z.read(member)
            local.write_bytes(data)
    if sha256(local) != primary["sha256"]:
        raise RuntimeError("主源 SQLite SHA256 校验失败")
    conn = sqlite3.connect(str(local))
    rows = conn.execute(
        f"SELECT {','.join(primary['columns'])} FROM {primary['table']}"
    ).fetchall()
    conn.close()
    if len(rows) != primary["expectedRecords"]:
        raise RuntimeError(f"主源记录数不符: {len(rows)} != {primary['expectedRecords']}")
    return [
        {"word": (w or "").strip(), "isAbbrev": int(a or 0),
         "definition": (d or "").strip(), "source": (s or "").strip()}
        for w, a, d, s in rows
    ]


def pdf_entries(cfg: dict) -> set[str]:
    from pypdf import PdfReader
    src = next(s for s in cfg["sources"] if s["role"] == "authority_crosscheck")
    pdf = ROOT / src["localFile"]
    ensure_file(src["downloadUrl"], pdf, src["sha256"])
    reader = PdfReader(str(pdf))
    out: set[str] = set()
    for page in reader.pages[:430]:
        for line in (page.extract_text() or "").splitlines():
            m = PDF_ENTRY_RE.match(line.strip())
            if m:
                out.add(m.group(1).strip().lower())
    return out


def classify(word: str, definition: str, relation_code: str | None) -> tuple[str, str, list[str]]:
    """返回 (elementType, dm2Group, evidence)。"""
    low_def = (definition or "").lower()
    low_word = (word or "").lower()
    text = low_word + " " + low_def

    if relation_code:
        etype = "relation"
    else:
        etype = "entity"
        for candidate, pats in ELEMENT_PATTERNS:
            if any(p in low_def for p in pats):
                etype = candidate
                break
        # 动作名词判定：以 -ing / -ion / -ment 结尾且定义描述行动
        if etype == "entity" and re.search(r"\b(operation|maneuver|attack|defense|reconnaissance|movement|assessment|coordination| employment|execution|conduct)\b", low_word):
            etype = "action"

    scores: dict[str, list[str]] = {}
    for group, kws in GROUP_KEYWORDS.items():
        hits = [k for k in kws if k in text]
        if hits:
            # 词条本身命中权重更高
            scores[group] = hits
    if scores:
        # 词条命中优先于定义命中
        def rank(item: tuple[str, list[str]]) -> tuple[int, int, str]:
            g, hits = item
            in_word = sum(1 for k in hits if k in low_word)
            return (in_word, len(hits), g)
        group = max(scores.items(), key=rank)[0]
        evidence = scores[group][:5]
    else:
        # 无关键词命中：归入 InformationAndData（术语/概念最中性的语义容器）
        group = "InformationAndData"
        evidence = ["fallback:concept"]
    return etype, group, evidence


def main() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    contract = json.loads((ROOT / cfg["ontology"]["foundationContract"]).read_text(encoding="utf-8"))
    groups = contract["dataGroups"]
    assert groups == cfg["ontology"]["dataGroups"], "DM2 12 数据组契约不一致"
    assert len(contract["records"]) == 37, "DM2 关系契约必须为 37 条"

    rows = load_primary(cfg)
    verified = pdf_entries(cfg)

    # 中英双语锚点（仅精确匹配已有真实译名）
    bilingual = json.loads((ROOT / cfg["bilingualAnchor"]["file"]).read_text(encoding="utf-8"))
    zh_by_en: dict[str, dict] = {}
    for t in bilingual.get("terms", []):
        en = (t.get("canonicalEn") or "").strip().lower()
        if en:
            zh_by_en[en] = t

    formal = [r for r in rows if r["isAbbrev"] == 0 and r["word"]]
    abbrevs = [r for r in rows if r["isAbbrev"] == 1 and r["word"]]
    formal_by_lower: dict[str, dict] = {}
    for r in formal:
        formal_by_lower.setdefault(r["word"].lower(), r)

    # 缩写 -> 正式术语别名（定义精确等于正式术语名）
    aliases_by_formal: dict[str, list[dict]] = {}
    orphan_aliases: list[dict] = []
    for a in abbrevs:
        defn = a["definition"].strip().rstrip(".;").lower()
        target = formal_by_lower.get(defn)
        if target:
            aliases_by_formal.setdefault(target["word"].lower(), []).append(
                {"label": a["word"], "aliasType": "abbr", "language": "en",
                 "source": a["source"] or "JP 1-02"}
            )
        else:
            orphan_aliases.append(a)

    terms: list[dict] = []
    seen_words: set[str] = set()
    for idx, r in enumerate(formal, 1):
        w = r["word"]
        key = w.lower()
        if key in seen_words:
            continue
        seen_words.add(key)
        defn = r["definition"]
        ac = AC_RE.search(defn)
        sa = SA_RE.search(defn)
        aliases = list(aliases_by_formal.get(key, []))
        if ac:
            for piece in re.split(r";|,| and ", ac.group(1)):
                lbl = piece.strip().rstrip(".)")
                if lbl and len(lbl) >= 2 and lbl.lower() != key:
                    aliases.append({"label": lbl, "aliasType": "abbr",
                                    "language": "en", "source": "Also called"})
        see_also = []
        if sa:
            for piece in re.split(r";|,", sa.group(1)):
                lbl = piece.strip().rstrip(".)")
                if lbl and len(lbl) >= 2:
                    see_also.append(lbl)
        # 去重别名
        uniq, seen_a = [], set()
        for a in aliases:
            k = a["label"].lower()
            if k not in seen_a and k != key:
                seen_a.add(k)
                uniq.append(a)

        rel_code = None
        code_hit = DM2_REL_EN.get(w.lower())
        if code_hit:
            rel_code = code_hit
        else:
            for en, rc in DM2_REL_EN.items():
                if re.search(r"\b" + re.escape(en.lower()) + r"\b", w.lower()):
                    rel_code = rc
                    break

        anchor = zh_by_en.get(key)
        etype, group, evidence = classify(w, defn, rel_code)
        canonical_zh = anchor["canonicalZh"] if anchor else None
        if anchor:
            # 已有真实双语锚点的分类优先
            ag = anchor.get("dm2Group")
            if ag in groups:
                group = ag
            if anchor.get("elementType"):
                etype = anchor["elementType"]
            evidence = ["bilingualAnchor"] + evidence
        terms.append({
            "termCode": f"DOD-{idx:05d}",
            "word": w,
            "canonicalEn": w,
            "canonicalZh": canonical_zh,
            "definitionEn": defn,
            "definitionZh": anchor.get("definitionZh") if anchor else None,
            "source": r["source"] or "JP 1-02",
            "sourceRef": f"JP 1-02 / {r['source'] or 'JP 1-02'}",
            "isAbbrev": 0,
            "aliases": uniq,
            "seeAlso": see_also,
            "elementType": etype,
            "dm2Group": group,
            "dm2RelationCode": rel_code,
            "classificationEvidence": evidence,
            "pdfVerified": key in verified,
            "bilingualAnchor": bool(anchor),
            "status": "dod_official",
        })

    # 缩写独立词条（未匹配正式术语定义者），作为别名型术语供抽取命中
    orphan_terms = []
    for a in orphan_aliases:
        key = a["word"].lower()
        if key in seen_words:
            continue
        seen_words.add(key)
        orphan_terms.append({
            "termCode": f"DOD-AB-{len(orphan_terms)+1:05d}",
            "word": a["word"],
            "canonicalEn": a["word"],
            "canonicalZh": None,
            "definitionEn": a["definition"],
            "definitionZh": None,
            "source": a["source"] or "JP 1-02",
            "sourceRef": f"JP 1-02 Abbreviations / {a['source'] or '1-02'}",
            "isAbbrev": 1,
            "aliases": [],
            "seeAlso": [],
            "elementType": "entity",
            "dm2Group": "InformationAndData",
            "dm2RelationCode": None,
            "classificationEvidence": ["abbreviation"],
            "pdfVerified": False,
            "bilingualAnchor": False,
            "status": "dod_abbrev",
        })

    payload = {
        "version": "1.0",
        "sourceConfig": "data_sources/dod_terms.source.json",
        "authority": cfg["authority"],
        "dm2Groups": groups,
        "dm2RelationCount": 37,
        "total": len(terms) + len(orphan_terms),
        "formalCount": len(terms),
        "abbrevCount": len(orphan_terms),
        "terms": terms + orphan_terms,
    }
    OUT_DATA.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    report = {
        "sourceSha256": {s["id"]: sha256(ROOT / s["localFile"]) if (ROOT / s["localFile"]).exists() else None
                         for s in cfg["sources"]},
        "rawRecords": len(rows),
        "formalRecords": len(formal),
        "abbrevRecords": len(abbrevs),
        "formalTermsImported": len(terms),
        "abbrevTermsImported": len(orphan_terms),
        "aliasCount": sum(len(t["aliases"]) for t in terms),
        "seeAlsoCount": sum(len(t["seeAlso"]) for t in terms),
        "pdfVerifiedFormal": sum(1 for t in terms if t["pdfVerified"]),
        "bilingualAnchored": sum(1 for t in terms if t["bilingualAnchor"]),
        "byGroup": dict(Counter(t["dm2Group"] for t in terms)),
        "byElementType": dict(Counter(t["elementType"] for t in terms)),
        "byRelationCode": dict(Counter(t["dm2RelationCode"] for t in terms if t["dm2RelationCode"])),
        "sourceDistribution": dict(Counter(t["source"] for t in terms).most_common(12)),
    }
    OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

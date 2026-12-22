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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import hashlib  # 引入 hashlib：提供本模块所需的基础能力
import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
import zipfile  # 引入 zipfile：提供本模块所需的基础能力
from collections import Counter  # 引入 collections：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
sys.path.insert(0, str(ROOT)) # 调用 str：转换为字符串

CONFIG = ROOT / "data_sources" / "dod_terms.source.json" # 定义模块级常量 CONFIG，约束处理边界
OUT_DATA = ROOT / "backend" / "data" / "dod_terms.json" # 定义模块级常量 OUT_DATA，约束处理边界
OUT_REPORT = ROOT / "data_sources" / "dod" / "ingest_report.json"  # 设定 OUT_REPORT：美国防部

# DM2 12 数据组分类词表：按 specificity 从高到低匹配，命中即记录证据
GROUP_KEYWORDS: dict[str, list[str]] = {
    "Goals": [ # 映射 Goals → [，用于筛选与中文展示
        "desired effect", "end state", "objective", "goal", "purpose", "aim",  # 处理目标
        "strategic objective", "campaign objective", "effect", # 按业务契约完成当前步骤处理
    ],
    "Capability": [ # 映射 Capability → [，用于筛选与中文展示
        "capability", "capacity to", "ability to", "readiness", "proficiency",  # 处理能力
        "core competency", "essential task",  # 处理任务要素
    ],
    "Activities": [ # 映射 Activities → [，用于筛选与中文展示
        "operation", "activity", "maneuver", "attack", "defense", "reconnaissance",  # 处理活动
        "movement", "engagement", "exercise of", "conduct of", "employment of", # 按业务契约完成当前步骤处理
        "action", "task", "mission", "campaign", "battle", "airlift", "strike",  # 处理动作要素、任务要素
        "interdiction", "surveillance", "collection", "assessment", "coordination", # 按业务契约完成当前步骤处理
    ],
    "Performer": [ # 映射 Performer → [，用于筛选与中文展示
        "commander", "command", "force", "unit", "organization", "component", # 按业务契约完成当前步骤处理
        "headquarters", "staff", "agency", "service", "soldier", "marine",  # 处理服务
        "airman", "sailor", "personnel", "team", "group", "squad", "battalion", # 按业务契约完成当前步骤处理
        "brigade", "division", "corps", "army", "navy", "air force", "person", # 按业务契约完成当前步骤处理
        "leader", "officer", "element", "detachment", # 按业务契约完成当前步骤处理
    ],
    "Services": [ # 映射 Services → [，用于筛选与中文展示
        "service", "support provided", "medical service", "logistics service",  # 处理服务
        "communications service", "intelligence service", "transportation service",  # 处理服务
        "facility", "maintenance", "supply service", "engineering support",  # 处理服务
    ],
    "ResourceFlows": [ # 映射 ResourceFlows → [，用于筛选与中文展示
        "equipment", "weapon", "system", "material", "supply", "supplies", # 按业务契约完成当前步骤处理
        "ammunition", "fuel", "vehicle", "aircraft", "ship", "vessel", "missile", # 按业务契约完成当前步骤处理
        "resource", "asset", "platform", "sENSOR", "radar", "weapon system",  # 处理资源
        "transport", "lift", "cargo", "munitions", "force flow", # 按业务契约完成当前步骤处理
    ],
    "InformationAndData": [ # 映射 InformationAndData → [，用于筛选与中文展示
        "information", "data", "intelligence", "report", "estimate", "message",  # 处理信息
        "order", "directive", "plan", "doctrine", "publication", "map", "chart",  # 处理排序
        "imagery", "database", "record", "document", "knowledge", "analysis",  # 处理浏览器文档对象
        "assessment", "indicator", "signature", "term", "definition", "acronym",  # 处理权威定义、运行术语库
    ],
    "Project": [ # 映射 Project → [，用于筛选与中文展示
        "program", "project", "acquisition", "procurement", "development program",  # 处理项目
        "modernization", "fielding", "deployment schedule", "milestone", # 按业务契约完成当前步骤处理
    ],
    "TrainingSkillEducation": [ # 映射 TrainingSkillEducation → [，用于筛选与中文展示
        "training", "exercise", "drill", "education", "skill", "qualification",  # 处理训练
        "certification", "proficiency training", "school", "instruction",  # 处理训练
        "rehearsal", "readiness training",  # 处理训练
    ],
    "Rules": [ # 映射 Rules → [，用于筛选与中文展示
        "law of war", "policy", "rule", "procedure", "regulation", "directive",  # 处理规则通道
        "authority", "authorization", "prohibition", "restriction", "principle", # 按业务契约完成当前步骤处理
        "doctrinal principle", "constraint", "criteria", "standard", "must",  # 处理标准
        "shall", "prohibited", "governs", "legal", # 按业务契约完成当前步骤处理
    ],
    "Measures": [ # 映射 Measures → [，用于筛选与中文展示
        "measure", "metric", "indicator of effectiveness", "measure of effectiveness",  # 处理度量
        "measure of performance", "assessment criteria", "benchmark", "threshold",  # 处理度量
        "rating", "scale", "percentage", "rate", "probability", "score", # 按业务契约完成当前步骤处理
    ],
    "Locations": [ # 映射 Locations → [，用于筛选与中文展示
        "area", "region", "zone", "location", "base", "site", "facility",  # 处理位置
        "territory", "theater", "geographic", "geographical", "boundary", # 按业务契约完成当前步骤处理
        "airspace", "sea", "port", "airfield", "airport", "position", "sector", # 按业务契约完成当前步骤处理
        "corridor", "route", "lines of communication", "forward operating", # 按业务契约完成当前步骤处理
    ],
}
GROUP_KEYWORDS["ResourceFlows"] = [x.lower() for x in GROUP_KEYWORDS["ResourceFlows"]] # 调用 lower：执行对应业务步骤

# 六类本体要素判定
ELEMENT_PATTERNS: list[tuple[str, list[str]]] = [
    ("relation", [  # 处理关系
        "relationship between", "relationship among", "relates to", "association between", # 按业务契约完成当前步骤处理
        "command relationship", "coordinating authority", "operational control", # 按业务契约完成当前步骤处理
        "administrative control", "tactical control", "support relationship", # 按业务契约完成当前步骤处理
    ]),
    ("rule", [  # 处理规则通道
        "prohibited", "must be", "shall be", "is authorized", "are authorized", # 按业务契约完成当前步骤处理
        "policy", "governs", "law of war", "rules of engagement", "procedure for", # 按业务契约完成当前步骤处理
        "restriction", "constraint", "criteria for", "standard for", "principle that",  # 处理标准
    ]),
    ("axiom", [  # 处理公理要素
        "fundamental principle", "basic principle", "doctrinal premise", "axiom",  # 处理公理要素
        "self-evident", "cornerstone of", "foundational", # 按业务契约完成当前步骤处理
    ]),
    ("function", [  # 处理函数要素
        "function of", "method of", "means of", "process for", "formula",  # 处理函数要素
        "calculation", "mechanism for", "process by which", "system for", # 按业务契约完成当前步骤处理
    ]),
    ("action", [  # 处理动作要素
        "the act of", "the process of", "employment of", "conduct of", # 按业务契约完成当前步骤处理
        "execution of", "performance of", "providing", "conducting", # 按业务契约完成当前步骤处理
        "attacking", "defending", "moving", "maneuvering", "collecting", # 按业务契约完成当前步骤处理
        "assessing", "coordinating", "controlling", "planning", "directing", # 按业务契约完成当前步骤处理
    ]),
]

# 官方 DM2 关系名 -> 关系码
DM2_REL_EN = {
    "instanceOf": "R01", "superSubtype": "R02", "wholePart": "R03", # 映射 instanceOf → R01", "superSubtype": "R02", "wholePart": "R03，用于筛选与中文展示
    "temporalWholePart": "R04", "interface": "R05", "tuple": "R06", "identity": "R07", # 映射 temporalWholePart → R04", "interface": "R05", "tuple": "R06", "identity": "R07，用于筛选与中文展示
    "supports": "R08", "enables": "R09", "performedBy": "R10", "performs": "R11", # 映射 supports → R08", "enables": "R09", "performedBy": "R10", "performs": "R11，用于筛选与中文展示
    "produces": "R12", "consumes": "R13", "constrains": "R14", "locatedAt": "R15", # 映射 produces → R12", "consumes": "R13", "constrains": "R14", "locatedAt": "R15，用于筛选与中文展示
    "measuredBy": "R16", "describes": "R17", "realizes": "R18", "delivers": "R19", # 映射 measuredBy → R16", "describes": "R17", "realizes": "R18", "delivers": "R19，用于筛选与中文展示
    "requiresSkill": "R20", "dependsOn": "R21", "affects": "R22", "uses": "R23", # 映射 requiresSkill → R20", "dependsOn": "R21", "affects": "R22", "uses": "R23，用于筛选与中文展示
    "governs": "R24", "participatesIn": "R25", "constrainedBy": "R26", # 映射 governs → R24", "participatesIn": "R25", "constrainedBy": "R26，用于筛选与中文展示
    "capableOf": "R27", "derivedFrom": "R28", "hasAspect": "R29", "alignedTo": "R30", # 映射 capableOf → R27", "derivedFrom": "R28", "hasAspect": "R29", "alignedTo": "R30，用于筛选与中文展示
    "relatedTerm": "R31", "basedOnAuthority": "R32", "responsibleFor": "R33", # 映射 relatedTerm → R31", "basedOnAuthority": "R32", "responsibleFor": "R33，用于筛选与中文展示
    "requires": "R34", "conflictsWith": "R35", "supersedes": "R36", "hasPedigree": "R37", # 映射 requires → R34", "conflictsWith": "R35", "supersedes": "R36", "hasPedigree": "R37，用于筛选与中文展示
}

AC_RE = re.compile(r"\bAlso called\s+([^.;]+)", re.I) # 定义模块级常量 AC_RE，约束处理边界
SA_RE = re.compile(r"\bSee also\s+([^.;]+)", re.I) # 定义模块级常量 SA_RE，约束处理边界
PDF_ENTRY_RE = re.compile(r"^([a-z][a-z0-9 ,\-/()&'.]+?)\s+[—–-]\s+") # 定义模块级常量 PDF_ENTRY_RE，约束处理边界


def sha256(path: Path) -> str: # 调用 sha256：执行对应业务步骤
    h = hashlib.sha256() # 调用 sha256：执行对应业务步骤
    with path.open("rb") as f:  # 上下文管理：自动获取并释放资源
        for chunk in iter(lambda: f.read(1 << 20), b""):  # 遍历处理：chunk in iter(lambda: f.read(1 << 20), b""):，逐项执行下方逻辑
            h.update(chunk) # 调用 update：更新已有记录
    return h.hexdigest() # 调用 hexdigest：执行对应业务步骤


def ensure_file(url: str, path: Path, expected_sha: str) -> None: # 调用 ensure_file：执行对应业务步骤
    if path.exists() and sha256(path) == expected_sha:  # 条件判定：path.exists() and sha256(path) == expected_sh，命中后进入对应处理分支
        return  # 处理return
    path.parent.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
    req = urllib.request.Request(url, headers={"User-Agent": "doctrine-kg-ingest/1.0"})  # 设定 req：请求头、HTTP 请求封装
    with urllib.request.urlopen(req, timeout=180) as resp, path.open("wb") as f:  # 上下文管理：HTTP 请求封装
        while True:  # 遍历处理：e True:，逐项执行下方逻辑
            chunk = resp.read(1 << 20) # 调用 read：执行对应业务步骤
            if not chunk:  # 条件判定：not chunk:，命中后进入对应处理分支
                break  # 处理break
            f.write(chunk) # 调用 write：执行对应业务步骤
    actual = sha256(path) # 调用 sha256：执行对应业务步骤
    if actual != expected_sha:  # 条件判定：actual != expected_sha:，命中后进入对应处理分支
        raise RuntimeError(f"校验失败 {path.name}: expected {expected_sha}, got {actual}")  # 抛出异常：名称，中止当前流程并向上层传播


def load_primary(cfg: dict) -> list[dict]: # 调用 load_primary：执行对应业务步骤
    primary = next(s for s in cfg["sources"] if s["role"] == "primary")  # 设定 primary：角色
    ensure_file(primary["downloadUrl"], ROOT / primary["localArchive"], primary["archiveSha256"]) # 调用 ensure_file：执行对应业务步骤
    archive = ROOT / primary["localArchive"] # 设定 archive：保存当前步骤处理结果
    local = ROOT / primary["localFile"] # 设定 local：保存当前步骤处理结果
    with zipfile.ZipFile(archive) as z:  # 上下文管理：自动获取并释放资源
        member = primary["memberPath"] # 设定 member：保存当前步骤处理结果
        if not local.exists() or sha256(local) != primary["sha256"]:  # 条件判定：not local.exists() or sha256(local) != primar，命中后进入对应处理分支
            data = z.read(member) # 调用 read：执行对应业务步骤
            local.write_bytes(data) # 调用 write_bytes：执行对应业务步骤
    if sha256(local) != primary["sha256"]:  # 条件判定：sha256(local) != primary["sha256"]:，命中后进入对应处理分支
        raise RuntimeError("主源 SQLite SHA256 校验失败")  # 抛出异常：RuntimeError("主源 SQLite SHA256 校验失败")，中止当前流程并向上层传播
    conn = sqlite3.connect(str(local)) # 调用 str：转换为字符串
    rows = conn.execute( # 调用 execute：执行数据库语句
        f"SELECT {','.join(primary['columns'])} FROM {primary['table']}" # 调用 join：执行对应业务步骤
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    conn.close() # 调用 close：执行对应业务步骤
    if len(rows) != primary["expectedRecords"]:  # 条件判定：len(rows) != primary["expectedRecords"]:，命中后进入对应处理分支
        raise RuntimeError(f"主源记录数不符: {len(rows)} != {primary['expectedRecords']}")  # 抛出异常：RuntimeError(f"主源记录数不符: {len(rows)} != {primary['e，中止当前流程并向上层传播
    return [ # 返回当前计算或渲染结果
        {"word": (w or "").strip(), "isAbbrev": int(a or 0), # 调用 int：转换为整数
         "definition": (d or "").strip(), "source": (s or "").strip()}  # 处理权威定义
        for w, a, d, s in rows  # 遍历处理：w, a, d, s in rows，逐项执行下方逻辑
    ]


def pdf_entries(cfg: dict) -> set[str]: # 调用 pdf_entries：执行对应业务步骤
    from pypdf import PdfReader  # 引入 pypdf：提供本模块所需的基础能力
    src = next(s for s in cfg["sources"] if s["role"] == "authority_crosscheck")  # 设定 src：角色
    pdf = ROOT / src["localFile"] # 设定 pdf：保存当前步骤处理结果
    ensure_file(src["downloadUrl"], pdf, src["sha256"]) # 调用 ensure_file：执行对应业务步骤
    reader = PdfReader(str(pdf)) # 调用 str：转换为字符串
    out: set[str] = set() # 接口入参 out，由调用方按契约传入
    for page in reader.pages[:430]:  # 遍历处理：页码，逐项执行下方逻辑
        for line in (page.extract_text() or "").splitlines():  # 遍历处理：页码，逐项执行下方逻辑
            m = PDF_ENTRY_RE.match(line.strip()) # 调用 strip：执行对应业务步骤
            if m:  # 条件判定：m:，命中后进入对应处理分支
                out.add(m.group(1).strip().lower()) # 调用 lower：执行对应业务步骤
    return out # 返回当前计算或渲染结果


def classify(word: str, definition: str, relation_code: str | None) -> tuple[str, str, list[str]]:  # 定义 classify：权威定义
    """返回 (elementType, dm2Group, evidence)。"""
    low_def = (definition or "").lower()  # 设定 low_def：权威定义
    low_word = (word or "").lower() # 调用 lower：执行对应业务步骤
    text = low_word + " " + low_def # 设定 text：保存当前步骤处理结果

    if relation_code:  # 条件判定：relation_code:，命中后进入对应处理分支
        etype = "relation"  # 设定 etype：关系
    else:  # 兜底分支：上述条件均未命中时执行
        etype = "entity"  # 设定 etype：实体要素
        for candidate, pats in ELEMENT_PATTERNS:  # 遍历处理：candidate, pats in ELEMENT_PATTERNS:，逐项执行下方逻辑
            if any(p in low_def for p in pats):  # 条件判定：any(p in low_def for p in pats):，命中后进入对应处理分支
                etype = candidate # 设定 etype：保存当前步骤处理结果
                break  # 处理break
        # 动作名词判定：以 -ing / -ion / -ment 结尾且定义描述行动
        if etype == "entity" and re.search(r"\b(operation|maneuver|attack|defense|reconnaissance|movement|assessment|coordination| employment|execution|conduct)\b", low_word):
            etype = "action"  # 设定 etype：动作要素

    scores: dict[str, list[str]] = {} # 接口入参 scores，由调用方按契约传入
    for group, kws in GROUP_KEYWORDS.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        hits = [k for k in kws if k in text] # 设定 hits：保存当前步骤处理结果
        if hits:  # 条件判定：hits:，命中后进入对应处理分支
            # 词条本身命中权重更高
            scores[group] = hits
    if scores:  # 条件判定：scores:，命中后进入对应处理分支
        # 词条命中优先于定义命中
        def rank(item: tuple[str, list[str]]) -> tuple[int, int, str]:
            g, hits = item # 传入 g, hits 参数
            in_word = sum(1 for k in hits if k in low_word) # 调用 sum：执行对应业务步骤
            return (in_word, len(hits), g) # 调用 len：获取集合长度
        group = max(scores.items(), key=rank)[0]  # 设定 group：数据条目
        evidence = scores[group][:5]  # 设定 证据锚点：证据锚点
    else:  # 兜底分支：上述条件均未命中时执行
        # 无关键词命中：归入 InformationAndData（术语/概念最中性的语义容器）
        group = "InformationAndData"
        evidence = ["fallback:concept"]  # 设定 证据锚点：兜底通道
    return etype, group, evidence  # 返回证据锚点，作为本步骤输出


def main() -> None: # 调用 main：执行对应业务步骤
    cfg = json.loads(CONFIG.read_text(encoding="utf-8")) # 调用 read_text：读取文件内容
    contract = json.loads((ROOT / cfg["ontology"]["foundationContract"]).read_text(encoding="utf-8")) # 调用 read_text：读取文件内容
    groups = contract["dataGroups"]  # 设定 groups：DM2 数据组范围集合
    assert groups == cfg["ontology"]["dataGroups"], "DM2 12 数据组契约不一致"  # 处理DM2 数据组范围集合
    assert len(contract["records"]) == 37, "DM2 关系契约必须为 37 条" # 调用 len：获取集合长度

    rows = load_primary(cfg) # 调用 load_primary：执行对应业务步骤
    verified = pdf_entries(cfg) # 调用 pdf_entries：执行对应业务步骤

    # 中英双语锚点（仅精确匹配已有真实译名）
    bilingual = json.loads((ROOT / cfg["bilingualAnchor"]["file"]).read_text(encoding="utf-8"))
    zh_by_en: dict[str, dict] = {} # 接口入参 zh_by_en，由调用方按契约传入
    for t in bilingual.get("terms", []):  # 遍历处理：t in bilingual.get("terms", []):，逐项执行下方逻辑
        en = (t.get("canonicalEn") or "").strip().lower() # 调用 lower：执行对应业务步骤
        if en:  # 条件判定：en:，命中后进入对应处理分支
            zh_by_en[en] = t # 传入 zh_by_en[en] 参数

    formal = [r for r in rows if r["isAbbrev"] == 0 and r["word"]] # 按业务契约完成当前步骤处理
    abbrevs = [r for r in rows if r["isAbbrev"] == 1 and r["word"]] # 设定 abbrevs：保存当前步骤处理结果
    formal_by_lower: dict[str, dict] = {} # 接口入参 formal_by_lower，由调用方按契约传入
    for r in formal:  # 遍历处理：r in formal:，逐项执行下方逻辑
        formal_by_lower.setdefault(r["word"].lower(), r) # 调用 lower：执行对应业务步骤

    # 缩写 -> 正式术语别名（定义精确等于正式术语名）
    aliases_by_formal: dict[str, list[dict]] = {}
    orphan_aliases: list[dict] = [] # 接口入参 orphan_aliases，由调用方按契约传入
    for a in abbrevs:  # 遍历处理：a in abbrevs:，逐项执行下方逻辑
        defn = a["definition"].strip().rstrip(".;").lower()  # 设定 defn：权威定义
        target = formal_by_lower.get(defn) # 调用 get：按键读取字段值
        if target:  # 条件判定：target:，命中后进入对应处理分支
            aliases_by_formal.setdefault(target["word"].lower(), []).append( # 调用 append：追加条目到集合
                {"label": a["word"], "aliasType": "abbr", "language": "en",  # 处理中文字段标签映射
                 "source": a["source"] or "JP 1-02"} # 映射 source → a["source"] or "JP 1-02，用于筛选与中文展示
            )
        else:  # 兜底分支：上述条件均未命中时执行
            orphan_aliases.append(a) # 调用 append：追加条目到集合

    terms: list[dict] = [] # 接口入参 terms，由调用方按契约传入
    seen_words: set[str] = set() # 接口入参 seen_words，由调用方按契约传入
    for idx, r in enumerate(formal, 1):  # 遍历处理：idx, r in enumerate(formal, 1):，逐项执行下方逻辑
        w = r["word"] # 设定 w：保存当前步骤处理结果
        key = w.lower() # 调用 lower：执行对应业务步骤
        if key in seen_words:  # 条件判定：key in seen_words:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen_words.add(key) # 调用 add：执行对应业务步骤
        defn = r["definition"]  # 设定 defn：权威定义
        ac = AC_RE.search(defn) # 调用 search：执行对应业务步骤
        sa = SA_RE.search(defn) # 调用 search：执行对应业务步骤
        aliases = list(aliases_by_formal.get(key, [])) # 调用 get：按键读取字段值
        if ac:  # 条件判定：ac:，命中后进入对应处理分支
            for piece in re.split(r";|,| and ", ac.group(1)):  # 遍历处理：piece in re.split(r";|,| and ", ac.group(1))，逐项执行下方逻辑
                lbl = piece.strip().rstrip(".)") # 调用 rstrip：执行对应业务步骤
                if lbl and len(lbl) >= 2 and lbl.lower() != key:  # 条件判定：lbl and len(lbl) >= 2 and lbl.lower() != key:，命中后进入对应处理分支
                    aliases.append({"label": lbl, "aliasType": "abbr",  # 处理中文字段标签映射
                                    "language": "en", "source": "Also called"}) # 映射 language → en", "source": "Also called"})，用于筛选与中文展示
        see_also = [] # 设定 see_also：保存当前步骤处理结果
        if sa:  # 条件判定：sa:，命中后进入对应处理分支
            for piece in re.split(r";|,", sa.group(1)):  # 遍历处理：piece in re.split(r";|,", sa.group(1)):，逐项执行下方逻辑
                lbl = piece.strip().rstrip(".)") # 调用 rstrip：执行对应业务步骤
                if lbl and len(lbl) >= 2:  # 条件判定：lbl and len(lbl) >= 2:，命中后进入对应处理分支
                    see_also.append(lbl) # 调用 append：追加条目到集合
        # 去重别名
        uniq, seen_a = [], set()
        for a in aliases:  # 遍历处理：a in aliases:，逐项执行下方逻辑
            k = a["label"].lower()  # 设定 k：中文字段标签映射
            if k not in seen_a and k != key:  # 条件判定：k not in seen_a and k != key:，命中后进入对应处理分支
                seen_a.add(k) # 调用 add：执行对应业务步骤
                uniq.append(a) # 调用 append：追加条目到集合

        rel_code = None # 设定 rel_code：保存当前步骤处理结果
        code_hit = DM2_REL_EN.get(w.lower()) # 调用 lower：执行对应业务步骤
        if code_hit:  # 条件判定：code_hit:，命中后进入对应处理分支
            rel_code = code_hit # 设定 rel_code：保存当前步骤处理结果
        else:  # 兜底分支：上述条件均未命中时执行
            for en, rc in DM2_REL_EN.items():  # 遍历处理：数据条目，逐项执行下方逻辑
                if re.search(r"\b" + re.escape(en.lower()) + r"\b", w.lower()):  # 条件判定：re.search(r"\b" + re.escape(en.lower()) + r"\，命中后进入对应处理分支
                    rel_code = rc # 设定 rel_code：保存当前步骤处理结果
                    break  # 处理break

        anchor = zh_by_en.get(key) # 调用 get：按键读取字段值
        etype, group, evidence = classify(w, defn, rel_code)  # 设定 证据锚点：证据锚点
        canonical_zh = anchor["canonicalZh"] if anchor else None  # 设定 中文标准名：中文标准名
        if anchor:  # 条件判定：anchor:，命中后进入对应处理分支
            # 已有真实双语锚点的分类优先
            ag = anchor.get("dm2Group")
            if ag in groups:  # 条件判定：ag in groups:，命中后进入对应处理分支
                group = ag # 设定 group：保存当前步骤处理结果
            if anchor.get("elementType"):  # 条件判定：本体要素类型，命中后进入对应处理分支
                etype = anchor["elementType"]  # 设定 etype：本体要素类型
            evidence = ["bilingualAnchor"] + evidence  # 接收证据锚点入参，供本步骤按该维度处理
        terms.append({ # 调用 append：追加条目到集合
            "termCode": f"DOD-{idx:05d}", # 映射 termCode → f"DOD-{idx:05d}，用于筛选与中文展示
            "word": w, # 映射 word → w，用于筛选与中文展示
            "canonicalEn": w, # 映射 canonicalEn → w，用于筛选与中文展示
            "canonicalZh": canonical_zh,  # 处理中文标准名
            "definitionEn": defn, # 映射 definitionEn → defn，用于筛选与中文展示
            "definitionZh": anchor.get("definitionZh") if anchor else None, # 映射 definitionZh → anchor.get("definitionZh") if anchor else None，用于筛选与中文展示
            "source": r["source"] or "JP 1-02", # 映射 source → r["source"] or "JP 1-02，用于筛选与中文展示
            "sourceRef": f"JP 1-02 / {r['source'] or 'JP 1-02'}",  # 处理来源引用
            "isAbbrev": 0, # 映射 isAbbrev → 0，用于筛选与中文展示
            "aliases": uniq, # 映射 aliases → uniq，用于筛选与中文展示
            "seeAlso": see_also, # 映射 seeAlso → see_also，用于筛选与中文展示
            "elementType": etype,  # 处理本体要素类型
            "dm2Group": group, # 映射 dm2Group → group，用于筛选与中文展示
            "dm2RelationCode": rel_code, # 映射 dm2RelationCode → rel_code，用于筛选与中文展示
            "classificationEvidence": evidence,  # 处理证据锚点
            "pdfVerified": key in verified, # 映射 pdfVerified → key in verified，用于筛选与中文展示
            "bilingualAnchor": bool(anchor), # 映射 bilingualAnchor → bool(anchor)，用于筛选与中文展示
            "status": "dod_official",  # 处理状态
        })

    # 缩写独立词条（未匹配正式术语定义者），作为别名型术语供抽取命中
    orphan_terms = []
    for a in orphan_aliases:  # 遍历处理：a in orphan_aliases:，逐项执行下方逻辑
        key = a["word"].lower() # 调用 lower：执行对应业务步骤
        if key in seen_words:  # 条件判定：key in seen_words:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen_words.add(key) # 调用 add：执行对应业务步骤
        orphan_terms.append({ # 调用 append：追加条目到集合
            "termCode": f"DOD-AB-{len(orphan_terms)+1:05d}", # 映射 termCode → f"DOD-AB-{len(orphan_terms)+1:05d}，用于筛选与中文展示
            "word": a["word"], # 映射 word → a["word"]，用于筛选与中文展示
            "canonicalEn": a["word"], # 映射 canonicalEn → a["word"]，用于筛选与中文展示
            "canonicalZh": None, # 映射 canonicalZh → None，用于筛选与中文展示
            "definitionEn": a["definition"],  # 处理权威定义
            "definitionZh": None, # 映射 definitionZh → None，用于筛选与中文展示
            "source": a["source"] or "JP 1-02", # 映射 source → a["source"] or "JP 1-02，用于筛选与中文展示
            "sourceRef": f"JP 1-02 Abbreviations / {a['source'] or '1-02'}",  # 处理来源引用
            "isAbbrev": 1, # 映射 isAbbrev → 1，用于筛选与中文展示
            "aliases": [], # 映射 aliases → []，用于筛选与中文展示
            "seeAlso": [], # 映射 seeAlso → []，用于筛选与中文展示
            "elementType": "entity",  # 处理本体要素类型、实体要素
            "dm2Group": "InformationAndData", # 映射 dm2Group → InformationAndData，用于筛选与中文展示
            "dm2RelationCode": None, # 映射 dm2RelationCode → None，用于筛选与中文展示
            "classificationEvidence": ["abbreviation"], # 映射 classificationEvidence → ["abbreviation"]，用于筛选与中文展示
            "pdfVerified": False, # 映射 pdfVerified → False，用于筛选与中文展示
            "bilingualAnchor": False, # 映射 bilingualAnchor → False，用于筛选与中文展示
            "status": "dod_abbrev",  # 处理状态
        })

    payload = {  # 设定 结构化载荷：结构化载荷
        "version": "1.0",  # 处理版本
        "sourceConfig": "data_sources/dod_terms.source.json", # 映射 sourceConfig → data_sources/dod_terms.source.json，用于筛选与中文展示
        "authority": cfg["authority"], # 映射 authority → cfg["authority"]，用于筛选与中文展示
        "dm2Groups": groups, # 映射 dm2Groups → groups，用于筛选与中文展示
        "dm2RelationCount": 37, # 映射 dm2RelationCount → 37，用于筛选与中文展示
        "total": len(terms) + len(orphan_terms),  # 处理总条数
        "formalCount": len(terms), # 映射 formalCount → len(terms)，用于筛选与中文展示
        "abbrevCount": len(orphan_terms), # 映射 abbrevCount → len(orphan_terms)，用于筛选与中文展示
        "terms": terms + orphan_terms, # 映射 terms → terms + orphan_terms，用于筛选与中文展示
    }
    OUT_DATA.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")  # 设定 结构化载荷：结构化载荷

    report = { # 设定 report：保存当前步骤处理结果
        "sourceSha256": {s["id"]: sha256(ROOT / s["localFile"]) if (ROOT / s["localFile"]).exists() else None # 映射 sourceSha256 → {s["id"]: sha256(ROOT / s["localFile"]) if (ROOT / s["localFile"]).exists() else None，用于筛选与中文展示
                         for s in cfg["sources"]},  # 遍历处理：s in cfg["sources"]},，逐项执行下方逻辑
        "rawRecords": len(rows), # 映射 rawRecords → len(rows)，用于筛选与中文展示
        "formalRecords": len(formal), # 映射 formalRecords → len(formal)，用于筛选与中文展示
        "abbrevRecords": len(abbrevs), # 映射 abbrevRecords → len(abbrevs)，用于筛选与中文展示
        "formalTermsImported": len(terms), # 映射 formalTermsImported → len(terms)，用于筛选与中文展示
        "abbrevTermsImported": len(orphan_terms), # 映射 abbrevTermsImported → len(orphan_terms)，用于筛选与中文展示
        "aliasCount": sum(len(t["aliases"]) for t in terms), # 映射 aliasCount → sum(len(t["aliases"]) for t in terms)，用于筛选与中文展示
        "seeAlsoCount": sum(len(t["seeAlso"]) for t in terms), # 映射 seeAlsoCount → sum(len(t["seeAlso"]) for t in terms)，用于筛选与中文展示
        "pdfVerifiedFormal": sum(1 for t in terms if t["pdfVerified"]), # 映射 pdfVerifiedFormal → sum(1 for t in terms if t["pdfVerified"])，用于筛选与中文展示
        "bilingualAnchored": sum(1 for t in terms if t["bilingualAnchor"]), # 映射 bilingualAnchored → sum(1 for t in terms if t["bilingualAnchor"])，用于筛选与中文展示
        "byGroup": dict(Counter(t["dm2Group"] for t in terms)), # 映射 byGroup → dict(Counter(t["dm2Group"] for t in terms))，用于筛选与中文展示
        "byElementType": dict(Counter(t["elementType"] for t in terms)),  # 处理本体要素类型
        "byRelationCode": dict(Counter(t["dm2RelationCode"] for t in terms if t["dm2RelationCode"])), # 映射 byRelationCode → dict(Counter(t["dm2RelationCode"] for t in terms if t["dm2RelationCode"]))，用于筛选与中文展示
        "sourceDistribution": dict(Counter(t["source"] for t in terms).most_common(12)), # 映射 sourceDistribution → dict(Counter(t["source"] for t in terms).most_common(12))，用于筛选与中文展示
    }
    OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
    print(json.dumps(report, ensure_ascii=False, indent=2)) # 调用 dumps：将对象序列化为 JSON


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

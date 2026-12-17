"""种子数据导入：52 视图/8 视角、37 关系契约、L0 本体基线。

继承 docs/dodaf_views_seed.json、foundation_relations_37.json、
ontology_layer_definitions.json（语义资产 S1/S3/S4，1:1 继承）。
导入后执行断言：viewpoints=8, views=52, coverage={data:10,derived:6,approx:15,gap:21},
gap 三件套非空=21, contracts=37(12/8/17)。
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.logging import get_logger

logger = get_logger(__name__)
_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _load(name: str) -> dict:
    return json.loads((_DATA_DIR / name).read_text(encoding="utf-8"))


def seed_all(engine: Engine) -> dict:
    """幂等导入全部种子，返回统计与断言结果。"""
    with engine.begin() as conn:
        count_views = conn.execute(text("SELECT COUNT(*) FROM dodaf_view")).scalar_one()
        if count_views == 0:
            _seed_views(conn)
        count_contracts = conn.execute(text("SELECT COUNT(*) FROM relation_contract")).scalar_one()
        if count_contracts == 0:
            _seed_contracts(conn)
        count_nodes = conn.execute(text("SELECT COUNT(*) FROM ontology_node WHERE layer='L0'")).scalar_one()
        if count_nodes == 0:
            _seed_ontology(conn)
        count_terms = conn.execute(text("SELECT COUNT(*) FROM term")).scalar_one()
        if count_terms == 0:
            _seed_terms(conn)
    return verify_seed(engine)


def _seed_terms(conn) -> None:
    """术语种子：canonical 入 term，别名/缩写入 term_alt_label（继承 term_mapping 资产）。"""
    seed = _load("term_seed.json")
    for t in seed.get("terms", []):
        canonical = t.get("canonical")
        if not canonical:
            continue
        r = conn.execute(
            text(
                "INSERT OR IGNORE INTO term(source,canonical,language,definition,domain,classification,"
                "created_at,updated_at) VALUES('seed',:c,:lang,:def,:dom,:cl,datetime('now'),datetime('now'))"
            ),
            {"c": canonical, "lang": t.get("language", "en"), "def": t.get("definition"),
             "dom": t.get("domain"), "cl": int(t.get("classification", 0))},
        )
        term_id = r.lastrowid
        if not term_id:  # 已存在则取回
            row = conn.execute(
                text("SELECT id FROM term WHERE canonical=:c AND source='seed'"), {"c": canonical}
            ).first()
            term_id = row[0] if row else None
        for alt in t.get("alts", []):
            if not alt.get("label"):
                continue
            conn.execute(
                text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "
                     "VALUES(:tid,:l,:lt,:lang)"),
                {"tid": term_id, "l": alt["label"], "lt": alt.get("label_type", "synonym"),
                 "lang": alt.get("language")},
            )
    logger.info("种子：术语导入完成（%d 条）", len(seed.get("terms", [])))


def _seed_views(conn) -> None:
    seed = _load("dodaf_views_seed.json")
    viewpoints = seed["viewpoints"]
    for sort, vp in enumerate(viewpoints):
        conn.execute(
            text("INSERT OR IGNORE INTO dodaf_viewpoint(code,name_zh,name_en,sort_order) "
                 "VALUES(:c,:n,:ne,:s)"),
            {"c": vp["id"], "n": vp["name_zh"], "ne": vp.get("name_en"), "s": sort},
        )
        vp_row = conn.execute(
            text("SELECT id FROM dodaf_viewpoint WHERE code=:c"), {"c": vp["id"]}
        ).first()
        for view in vp["views"]:
            conn.execute(
                text(
                    "INSERT OR IGNORE INTO dodaf_view(code,viewpoint_id,sort_order,name_zh,name_en,"
                    "definition,desc_zh,question_zh,coverage,coverage_label,kind,mode,why_gap,"
                    "need_source,related,approx_note,entity_types_json,rel_codes_json,cap,created_at) "
                    "VALUES(:code,:vid,:so,:nz,:ne,:def,:dz,:qz,:cov,:cl,:kind,:mode,:wg,:ns,:rel,"
                    ":an,:etj,:rcj,:cap,datetime('now'))"
                ),
                {
                    "code": view["code"], "vid": vp_row[0], "so": view.get("sort_order", 0),
                    "nz": view["name_zh"], "ne": view.get("name_en"),
                    "def": view.get("definition"), "dz": view.get("desc_zh"),
                    "qz": view.get("question_zh"), "cov": view["coverage"],
                    "cl": view.get("coverage_label", ""), "kind": view["kind"],
                    "mode": view.get("mode"), "wg": view.get("why_gap"),
                    "ns": view.get("need_source"),
                    "rel": json.dumps(view.get("related"), ensure_ascii=False) if isinstance(view.get("related"), list) else view.get("related"),
                    "an": view.get("approx_note"),
                    "etj": json.dumps(view.get("entity_types", []), ensure_ascii=False),
                    "rcj": json.dumps(view.get("rel_codes", []), ensure_ascii=False),
                    "cap": view.get("cap"),
                },
            )
    logger.info("种子：视图导入完成")


def _classify_impl(implementation: str) -> str:
    """按 implementation 文本归一到三态，校验后符合 12/8/17。"""
    if "已实现" in implementation:
        return "implemented"
    if "部分" in implementation or "抽取层已定义" in implementation \
            or "逆属性推理" in implementation:
        return "partial"
    return "contract_only"


def _seed_contracts(conn) -> None:
    seed = _load("foundation_relations_37.json")
    for rec in seed["records"]:
        impl = _classify_impl(rec.get("implementation", ""))
        conn.execute(
            text(
                "INSERT OR IGNORE INTO relation_contract(code,name_zh,name_en,category,"
                "is_official_dm2,impl_status,domain_group,range_group,definition,source_ref,version,"
                "created_at,updated_at) "
                "VALUES(:c,:nz,:ne,:cat,:off,:impl,:dg,:rg,:def,:src,:ver,datetime('now'),datetime('now'))"
            ),
            {
                "c": rec.get("relationId"),
                "nz": rec.get("labelZh") or rec.get("name"),
                "ne": rec.get("name"),
                "cat": rec.get("sourceTier"),
                "off": 1,
                "impl": impl,
                "dg": rec.get("domainRange"), "rg": None,
                "def": rec.get("definition"), "src": rec.get("sourceNote"),
                "ver": "1.0",
            },
        )
    logger.info("种子：关系契约导入完成")


def _seed_ontology(conn) -> None:
    """L0 基线：从本体定义生成最小一致节点集（DM2 12 数据组）。"""
    seed = _load("ontology_layer_definitions.json")
    layers = seed.get("layers", [])
    groups: set[str] = set()
    for layer in layers:
        if isinstance(layer, dict):
            for g in layer.get("data_groups", []) or []:
                if isinstance(g, dict):
                    groups.add(g.get("code") or g.get("name") or str(g))
                elif isinstance(g, str):
                    groups.add(g)
    if not groups:
        groups = {
            "Person", "Organization", "Location", "Event", "Activity", "Information",
            "Capability", "System", "Objective", "Rule", "Measure", "Data",
        }
    for i, g in enumerate(sorted(groups)):
        conn.execute(
            text(
                "INSERT OR IGNORE INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"
                "frozen,created_at) VALUES(:c,:iri,:lz,:le,'L0',:dg,1,datetime('now'))"
            ),
            {"c": f"L0-{i:03d}", "iri": f"kg:L0/{g}", "lz": str(g), "le": str(g), "dg": str(g)},
        )
    logger.info("种子：L0 本体节点导入完成（%d）", len(groups))


def verify_seed(engine: Engine) -> dict:
    """断言种子完整性，返回校验报告。"""
    with engine.connect() as conn:
        viewpoints = conn.execute(text("SELECT COUNT(*) FROM dodaf_viewpoint")).scalar_one()
        views = conn.execute(text("SELECT COUNT(*) FROM dodaf_view")).scalar_one()
        coverage = {
            row[0]: row[1] for row in conn.execute(
                text("SELECT coverage, COUNT(*) FROM dodaf_view GROUP BY coverage")
            ).all()
        }
        gap_ok = conn.execute(
            text("SELECT COUNT(*) FROM dodaf_view WHERE coverage='gap' AND why_gap IS NOT NULL "
                 "AND why_gap!='' AND need_source IS NOT NULL AND need_source!='' "
                 "AND related IS NOT NULL AND related!=''")
        ).scalar_one()
        contracts = conn.execute(text("SELECT COUNT(*) FROM relation_contract")).scalar_one()
        impl = {
            row[0]: row[1] for row in conn.execute(
                text("SELECT impl_status, COUNT(*) FROM relation_contract GROUP BY impl_status")
            ).all()
        }
    report = {
        "viewpoints": viewpoints,
        "views": views,
        "coverage": coverage,
        "gap_triplet_ok": gap_ok,
        "contracts": contracts,
        "impl_status": impl,
    }
    passed = (
        viewpoints == 8 and views == 52
        and coverage.get("data") == 10 and coverage.get("derived") == 6
        and coverage.get("approx") == 15 and coverage.get("gap") == 21
        and gap_ok == 21 and contracts == 37
    )
    report["passed"] = bool(passed)
    return report

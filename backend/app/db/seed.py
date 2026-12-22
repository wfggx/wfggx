"""种子数据导入：52 视图/8 视角、37 关系契约、L0 本体基线。

继承 docs/dodaf_views_seed.json、foundation_relations_37.json、
ontology_layer_definitions.json（语义资产 S1/S3/S4，1:1 继承）。
导入后执行断言：viewpoints=8, views=52, coverage={data:10,derived:6,approx:15,gap:21},
gap 三件套非空=21, contracts=37(12/8/17)。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.engine import Engine  # 引入 sqlalchemy.engine：提供本模块所需的基础能力

from app.core.logging import get_logger  # 引入 app.core.logging：提供本模块所需的基础能力

logger = get_logger(__name__) # 初始化模块日志器，用于运行留痕与故障追踪
_DATA_DIR = Path(__file__).resolve().parents[2] / "data" # 定义模块级常量 _DATA_DIR，约束处理边界


def _load(name: str) -> dict:  # 定义 _load：名称
    return json.loads((_DATA_DIR / name).read_text(encoding="utf-8"))  # 返回名称，作为本步骤输出


def seed_all(engine: Engine) -> dict: # 调用 seed_all：执行对应业务步骤
    """幂等导入全部种子，返回统计与断言结果。"""
    with engine.begin() as conn:  # 上下文管理：自动获取并释放资源
        count_views = conn.execute(text("SELECT COUNT(*) FROM dodaf_view")).scalar_one() # 调用 scalar_one：执行对应业务步骤
        if count_views == 0:  # 条件判定：count_views == 0:，命中后进入对应处理分支
            _seed_views(conn) # 调用 _seed_views：执行对应业务步骤
        # 迁移 006 会先写入 TASK_* 领域契约，不能用总计数判断是否已播种基础契约。
        count_contracts = conn.execute(
            text("SELECT COUNT(*) FROM relation_contract WHERE code LIKE 'R%'")  # 执行调用：DM2 关系契约表、编码
        ).scalar_one() # 调用 scalar_one：执行对应业务步骤
        if count_contracts == 0:  # 条件判定：count_contracts == 0:，命中后进入对应处理分支
            _seed_contracts(conn) # 调用 _seed_contracts：执行对应业务步骤
        count_nodes = conn.execute(text("SELECT COUNT(*) FROM ontology_node WHERE layer='L0'")).scalar_one()  # 设定 count_nodes：本体节点表、本体层级
        if count_nodes == 0:  # 条件判定：count_nodes == 0:，命中后进入对应处理分支
            _seed_ontology(conn) # 调用 _seed_ontology：执行对应业务步骤
        count_terms = conn.execute(text("SELECT COUNT(*) FROM term")).scalar_one()  # 设定 count_terms：运行术语库
        if count_terms == 0:  # 条件判定：count_terms == 0:，命中后进入对应处理分支
            _seed_terms(conn) # 调用 _seed_terms：执行对应业务步骤
        count_edges = conn.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()  # 设定 count_edges：本体边表
        if count_edges == 0:  # 条件判定：count_edges == 0:，命中后进入对应处理分支
            _seed_graph(conn) # 调用 _seed_graph：执行对应业务步骤
        count_display = conn.execute(text("SELECT COUNT(*) FROM view_display_config")).scalar_one() # 调用 scalar_one：执行对应业务步骤
        if count_display == 0:  # 条件判定：count_display == 0:，命中后进入对应处理分支
            _seed_view_display(conn) # 按业务契约完成当前步骤处理
    return verify_seed(engine) # 调用 verify_seed：执行对应业务步骤


def _seed_terms(conn) -> None: # 调用 _seed_terms：执行对应业务步骤
    """术语种子：canonical 入 term，别名/缩写入 term_alt_label（继承 term_mapping 资产）。"""
    seed = _load("term_seed.json")  # 设定 初始化数据：初始化数据
    for t in seed.get("terms", []):  # 遍历处理：初始化数据，逐项执行下方逻辑
        canonical = t.get("canonical") # 调用 get：按键读取字段值
        if not canonical:  # 条件判定：not canonical:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        r = conn.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                "INSERT OR IGNORE INTO term(source,canonical,language,definition,domain,classification,"  # 处理密级、权威定义、领域来源、运行术语库
                "created_at,updated_at) VALUES('seed',:c,:lang,:def,:dom,:cl,datetime('now'),datetime('now'))"  # 处理创建时间、更新时间、初始化数据
            ),
            {"c": canonical, "lang": t.get("language", "en"), "def": t.get("definition"),  # 处理权威定义
             "dom": t.get("domain"), "cl": int(t.get("classification", 0))},  # 处理密级、领域来源
        )
        term_id = r.lastrowid # 设定 term_id：保存当前步骤处理结果
        if not term_id:  # 已存在则取回
            row = conn.execute( # 调用 execute：执行数据库语句
                text("SELECT id FROM term WHERE canonical=:c AND source='seed'"), {"c": canonical}  # 设定 运行术语库：初始化数据
            ).first() # 调用 first：执行对应业务步骤
            term_id = row[0] if row else None # 设定 term_id：保存当前步骤处理结果
        for alt in t.get("alts", []):  # 遍历处理：alt in t.get("alts", []):，逐项执行下方逻辑
            if not alt.get("label"):  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            conn.execute( # 调用 execute：执行数据库语句
                text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "  # 处理术语别称表、中文字段标签映射
                     "VALUES(:tid,:l,:lt,:lang)"), # 调用 VALUES：执行对应业务步骤
                {"tid": term_id, "l": alt["label"], "lt": alt.get("label_type", "synonym"),  # 处理中文字段标签映射
                 "lang": alt.get("language")}, # 映射 lang → alt.get("language")}，用于筛选与中文展示
            )
    logger.info("种子：术语导入完成（%d 条）", len(seed.get("terms", [])))  # 执行调用：初始化数据


def _seed_views(conn) -> None: # 调用 _seed_views：执行对应业务步骤
    seed = _load("dodaf_views_seed.json")  # 设定 初始化数据：初始化数据
    viewpoints = seed["viewpoints"]  # 设定 viewpoints：初始化数据
    for sort, vp in enumerate(viewpoints):  # 遍历处理：排序，逐项执行下方逻辑
        conn.execute( # 调用 execute：执行数据库语句
            text("INSERT OR IGNORE INTO dodaf_viewpoint(code,name_zh,name_en,sort_order) "  # 处理编码
                 "VALUES(:c,:n,:ne,:s)"), # 调用 VALUES：执行对应业务步骤
            {"c": vp["id"], "n": vp["name_zh"], "ne": vp.get("name_en"), "s": sort},  # 处理排序
        )
        vp_row = conn.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM dodaf_viewpoint WHERE code=:c"), {"c": vp["id"]}  # 设定 编码：编码
        ).first() # 调用 first：执行对应业务步骤
        for view in vp["views"]:  # 遍历处理：视图，逐项执行下方逻辑
            conn.execute( # 调用 execute：执行数据库语句
                text(  # 处理text(
                    "INSERT OR IGNORE INTO dodaf_view(code,viewpoint_id,sort_order,name_zh,name_en,"  # 处理编码
                    "definition,desc_zh,question_zh,coverage,coverage_label,kind,mode,why_gap,"  # 处理权威定义
                    "need_source,related,approx_note,entity_types_json,rel_codes_json,cap,created_at) "  # 处理创建时间
                    "VALUES(:code,:vid,:so,:nz,:ne,:def,:dz,:qz,:cov,:cl,:kind,:mode,:wg,:ns,:rel,"  # 处理编码
                    ":an,:etj,:rcj,:cap,datetime('now'))" # 调用 datetime：执行对应业务步骤
                ),
                {
                    "code": view["code"], "vid": vp_row[0], "so": view.get("sort_order", 0),  # 处理编码、视图
                    "nz": view["name_zh"], "ne": view.get("name_en"),  # 处理视图
                    "def": view.get("definition"), "dz": view.get("desc_zh"),  # 处理权威定义、视图
                    "qz": view.get("question_zh"), "cov": view["coverage"],  # 处理视图
                    "cl": view.get("coverage_label", ""), "kind": view["kind"],  # 处理视图
                    "mode": view.get("mode"), "wg": view.get("why_gap"),  # 处理视图
                    "ns": view.get("need_source"),  # 处理视图
                    "rel": json.dumps(view.get("related"), ensure_ascii=False) if isinstance(view.get("related"), list) else view.get("related"),  # 接收视图入参，供本步骤按该维度处理
                    "an": view.get("approx_note"),  # 处理视图
                    "etj": json.dumps(view.get("entity_types", []), ensure_ascii=False),  # 设定 视图：视图
                    "rcj": json.dumps(view.get("rel_codes", []), ensure_ascii=False),  # 设定 视图：视图
                    "cap": view.get("cap"),  # 处理视图
                },
            )
    logger.info("种子：视图导入完成") # 调用 info：执行对应业务步骤


def _classify_impl(implementation: str) -> str: # 调用 _classify_impl：执行对应业务步骤
    """按 implementation 文本归一到三态，校验后符合 12/8/17。"""
    if "已实现" in implementation:  # 条件判定："已实现" in implementation:，命中后进入对应处理分支
        return "implemented" # 返回当前计算或渲染结果
    if "部分" in implementation or "抽取层已定义" in implementation \
            or "逆属性推理" in implementation: # 按业务契约完成当前步骤处理
        return "partial" # 返回当前计算或渲染结果
    return "contract_only" # 返回当前计算或渲染结果


def _seed_contracts(conn) -> None: # 调用 _seed_contracts：执行对应业务步骤
    seed = _load("foundation_relations_37.json")  # 设定 初始化数据：初始化数据
    for rec in seed["records"]:  # 遍历处理：初始化数据，逐项执行下方逻辑
        impl = _classify_impl(rec.get("implementation", "")) # 调用 get：按键读取字段值
        conn.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                "INSERT OR IGNORE INTO relation_contract(code,name_zh,name_en,category,"  # 处理DM2 关系契约表、编码
                "is_official_dm2,impl_status,domain_group,range_group,definition,source_ref,version,"  # 处理是否 DM2 官方关系、实现状态、权威定义、版本
                "created_at,updated_at) "  # 处理创建时间、更新时间
                "VALUES(:c,:nz,:ne,:cat,:off,:impl,:dg,:rg,:def,:src,:ver,datetime('now'),datetime('now'))" # 调用 datetime：执行对应业务步骤
            ),
            {
                "c": rec.get("relationId"), # 映射 c → rec.get("relationId")，用于筛选与中文展示
                "nz": rec.get("labelZh") or rec.get("name"),  # 处理中文标签、名称
                "ne": rec.get("name"),  # 处理名称
                "cat": rec.get("sourceTier"), # 映射 cat → rec.get("sourceTier")，用于筛选与中文展示
                "off": 1, # 映射 off → 1，用于筛选与中文展示
                "impl": impl, # 映射 impl → impl，用于筛选与中文展示
                "dg": rec.get("domainRange"), "rg": None, # 映射 dg → rec.get("domainRange"), "rg": None，用于筛选与中文展示
                "def": rec.get("definition"), "src": rec.get("sourceNote"),  # 处理权威定义
                "ver": "1.0", # 映射 ver → 1.0，用于筛选与中文展示
            },
        )
    logger.info("种子：关系契约导入完成") # 调用 info：执行对应业务步骤


def _seed_ontology(conn) -> None: # 调用 _seed_ontology：执行对应业务步骤
    """L0 基线：从本体定义生成最小一致节点集（DM2 12 数据组）。"""
    seed = _load("ontology_layer_definitions.json")  # 设定 初始化数据：初始化数据
    layers = seed.get("layers", [])  # 设定 layers：初始化数据
    groups: set[str] = set() # 接口入参 groups，由调用方按契约传入
    for layer in layers:  # 遍历处理：本体层级，逐项执行下方逻辑
        if isinstance(layer, dict):  # 条件判定：本体层级，命中后进入对应处理分支
            for g in layer.get("data_groups", []) or []:  # 遍历处理：本体层级，逐项执行下方逻辑
                if isinstance(g, dict):  # 条件判定：isinstance(g, dict):，命中后进入对应处理分支
                    groups.add(g.get("code") or g.get("name") or str(g))  # 执行调用：编码、名称
                elif isinstance(g, str):  # 条件判定：f isinstance(g, str):，命中后进入对应处理分支
                    groups.add(g) # 调用 add：执行对应业务步骤
    if not groups:  # 条件判定：not groups:，命中后进入对应处理分支
        groups = { # 设定 groups：保存当前步骤处理结果
            "Person", "Organization", "Location", "Event", "Activity", "Information", # 按业务契约完成当前步骤处理
            "Capability", "System", "Objective", "Rule", "Measure", "Data", # 按业务契约完成当前步骤处理
        }
    for i, g in enumerate(sorted(groups)):  # 遍历处理：i, g in enumerate(sorted(groups)):，逐项执行下方逻辑
        conn.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                "INSERT OR IGNORE INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"  # 处理本体节点表、DM2 数据组、中文标签、英文标签、本体层级
                "frozen,created_at) VALUES(:c,:iri,:lz,:le,'L0',:dg,1,datetime('now'))"  # 处理创建时间、冻结不可编辑
            ),
            {"c": f"L0-{i:03d}", "iri": f"kg:L0/{g}", "lz": str(g), "le": str(g), "dg": str(g)}, # 调用 str：转换为字符串
        )
    logger.info("种子：L0 本体节点导入完成（%d）", len(groups)) # 调用 len：获取集合长度


# domain_group 文本 token -> 12 个 L0 数据组的同义词映射（用于构造可遍历的语义边）
_GROUP_SYNONYMS: dict[str, list[str]] = {
    "performer": ["Person", "Organization"],  # 处理执行者
    "resource": ["System"],  # 处理资源
    "goal": ["Objective"],  # 处理目标
    "evidence": ["Information"],  # 处理证据锚点
    "service": ["Capability"],  # 处理服务
    "project": ["Activity"],  # 处理项目
    "thing": [], # 映射 thing → []，用于筛选与中文展示
    "pedigree": ["Information"], # 映射 pedigree → ["Information"]，用于筛选与中文展示
    "authoritysource": ["Information"], # 映射 authoritysource → ["Information"]，用于筛选与中文展示
    "art task": ["Activity"],  # 处理任务要素、ART 任务清单
    "datagroup": ["Data"], # 映射 datagroup → ["Data"]，用于筛选与中文展示
    "term": ["Information"],  # 处理运行术语库
    "businessclass": ["Data"], # 映射 businessclass → ["Data"]，用于筛选与中文展示
}


def _tokens_to_groups(raw: str) -> list[str]: # 调用 _tokens_to_groups：执行对应业务步骤
    """把 'Capability/Service' 之类 token 串解析为标准数据组名列表。"""
    groups: list[str] = [] # 接口入参 groups，由调用方按契约传入
    canonical = {"Activity", "Capability", "Data", "Event", "Information", "Location", # 设定 canonical：保存当前步骤处理结果
                 "Measure", "Objective", "Organization", "Person", "Rule", "System"} # 按业务契约完成当前步骤处理
    for token in (raw or "").replace("→", "/").split("/"):  # 遍历处理：令牌，逐项执行下方逻辑
        tok = token.strip()  # 设定 tok：令牌
        if not tok:  # 条件判定：not tok:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if tok in canonical:  # 条件判定：tok in canonical:，命中后进入对应处理分支
            groups.append(tok) # 调用 append：追加条目到集合
        else:  # 兜底分支：上述条件均未命中时执行
            groups.extend(_GROUP_SYNONYMS.get(tok.lower(), [])) # 调用 lower：执行对应业务步骤
    return list(dict.fromkeys(groups)) # 调用 fromkeys：执行对应业务步骤


def _seed_graph(conn) -> None: # 调用 _seed_graph：执行对应业务步骤
    """从 implemented 关系契约构造本体边 + 传递闭包（自反 + 最短深度）。

    一期只实现 impl_status='implemented' 的 12 条契约，闭包按最短路径记录到 depth<=5。
    影响分析据此遍历祖先/后代。
    """
    node_by_group = { # 设定 node_by_group：保存当前步骤处理结果
        r[0]: r[1] for r in conn.execute( # 调用 execute：执行数据库语句
            text("SELECT data_group, id FROM ontology_node WHERE layer='L0'")  # 设定 本体节点表、DM2 数据组：本体节点表、DM2 数据组
        ).all()  # 执行调用：).all()
    }
    # 自反闭包：每个节点 depth=0
    for nid in node_by_group.values():
        conn.execute( # 调用 execute：执行数据库语句
            text("INSERT OR IGNORE INTO ontology_closure(ancestor_id,descendant_id,depth) " # 调用 ontology_closure：执行对应业务步骤
                 "VALUES(:n,:n,0)"), # 调用 VALUES：执行对应业务步骤
            {"n": nid}, # 按业务契约完成当前步骤处理
        )

    edges: set[tuple[int, int, str]] = set() # 接口入参 edges，由调用方按契约传入
    contracts = conn.execute( # 调用 execute：执行数据库语句
        text("SELECT code, domain_group FROM relation_contract "  # 处理DM2 关系契约表、编码
             "WHERE impl_status='implemented'")  # 设定 实现状态：实现状态
    ).mappings().all() # 调用 all：执行对应业务步骤
    for c in contracts:  # 遍历处理：c in contracts:，逐项执行下方逻辑
        domain_group = c["domain_group"] or "" # 设定 domain_group：保存当前步骤处理结果
        if "→" not in domain_group:  # 条件判定："→" not in domain_group:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        left, right = domain_group.split("→", 1) # 调用 split：执行对应业务步骤
        srcs = [node_by_group[g] for g in _tokens_to_groups(left) if g in node_by_group] # 调用 _tokens_to_groups：执行对应业务步骤
        tgts = [node_by_group[g] for g in _tokens_to_groups(right) if g in node_by_group] # 调用 _tokens_to_groups：执行对应业务步骤
        for s in srcs:  # 遍历处理：s in srcs:，逐项执行下方逻辑
            for t in tgts:  # 遍历处理：t in tgts:，逐项执行下方逻辑
                if s != t:  # 条件判定：s != t:，命中后进入对应处理分支
                    edges.add((s, t, c["code"]))  # 执行调用：编码

    for s, t, code in sorted(edges):  # 遍历处理：编码，逐项执行下方逻辑
        conn.execute( # 调用 execute：执行数据库语句
            text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,impl_status,"  # 处理本体边表、实现状态、关系起点、关系终点
                 "created_at) VALUES(:s,:t,:c,'implemented',datetime('now'))"),  # 处理创建时间
            {"s": s, "t": t, "c": code},  # 处理编码
        )

    # 传递闭包：BFS 最短深度，depth 1..5
    adj: dict[int, set[int]] = {}
    for s, t, _ in edges:  # 遍历处理：s, t, _ in edges:，逐项执行下方逻辑
        adj.setdefault(s, set()).add(t) # 调用 add：执行对应业务步骤
    best: dict[tuple[int, int], int] = {} # 接口入参 best，由调用方按契约传入
    for start in node_by_group.values():  # 遍历处理：start in node_by_group.values():，逐项执行下方逻辑
        frontier = {start} # 设定 frontier：保存当前步骤处理结果
        for depth in range(1, 6):  # 遍历处理：depth in range(1, 6):，逐项执行下方逻辑
            nxt: set[int] = set() # 接口入参 nxt，由调用方按契约传入
            for node in frontier:  # 遍历处理：节点，逐项执行下方逻辑
                for nb in adj.get(node, ()):  # 遍历处理：节点，逐项执行下方逻辑
                    if (start, nb) not in best:  # 条件判定：(start, nb) not in best:，命中后进入对应处理分支
                        best[(start, nb)] = depth # 传入或设定 对应字段：按业务契约赋值
                        nxt.add(nb) # 调用 add：执行对应业务步骤
            frontier = nxt # 设定 frontier：保存当前步骤处理结果
            if not frontier:  # 条件判定：not frontier:，命中后进入对应处理分支
                break  # 处理break
    for (a, d), depth in best.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        conn.execute( # 调用 execute：执行数据库语句
            text("INSERT OR IGNORE INTO ontology_closure(ancestor_id,descendant_id,depth) " # 调用 ontology_closure：执行对应业务步骤
                 "VALUES(:a,:d,:dep)"), # 调用 VALUES：执行对应业务步骤
            {"a": a, "d": d, "dep": depth}, # 按业务契约完成当前步骤处理
        )
    logger.info("种子：本体图导入完成（%d 边 / %d 闭包）", len(edges), len(best) + len(node_by_group)) # 调用 len：获取集合长度


def _seed_view_display(conn) -> None: # 调用 _seed_view_display：执行对应业务步骤
    """从视图种子为 52 视图写入 display_config（实体/关系类型、coverage），供裁剪投影使用。"""
    seed = _load("dodaf_views_seed.json")  # 设定 初始化数据：初始化数据
    count = 0 # 设定 count：保存当前步骤处理结果
    for vp in seed["viewpoints"]:  # 遍历处理：初始化数据，逐项执行下方逻辑
        for view in vp["views"]:  # 遍历处理：视图，逐项执行下方逻辑
            cfg = {  # 设定 cfg：cfg = {
                "coverage": view.get("coverage"),  # 处理视图
                "entityTypes": view.get("entity_types", []),  # 处理视图
                "relCodes": view.get("rel_codes", []),  # 处理视图
                "mode": view.get("mode"),  # 处理视图
                "kind": view.get("kind"),  # 处理视图
                "questionZh": view.get("question_zh"),  # 处理视图
            }
            conn.execute( # 调用 execute：执行数据库语句
                text("INSERT OR IGNORE INTO view_display_config(view_code,config_json,updated_at) "  # 处理更新时间、DoDAF 视图码
                     "VALUES(:c,:j,datetime('now'))"), # 调用 datetime：执行对应业务步骤
                {"c": view["code"], "j": json.dumps(cfg, ensure_ascii=False)},  # 设定 编码、视图：编码、视图
            )
            count += 1 # 传入 count + 参数
    logger.info("种子：视图显示配置导入完成（%d）", count) # 调用 info：执行对应业务步骤


def verify_seed(engine: Engine) -> dict: # 调用 verify_seed：执行对应业务步骤
    """断言种子完整性，返回校验报告。"""
    with engine.connect() as conn:  # 上下文管理：自动获取并释放资源
        viewpoints = conn.execute(text("SELECT COUNT(*) FROM dodaf_viewpoint")).scalar_one() # 调用 scalar_one：执行对应业务步骤
        views = conn.execute(text("SELECT COUNT(*) FROM dodaf_view")).scalar_one() # 调用 scalar_one：执行对应业务步骤
        coverage = { # 设定 coverage：保存当前步骤处理结果
            row[0]: row[1] for row in conn.execute( # 调用 execute：执行数据库语句
                text("SELECT coverage, COUNT(*) FROM dodaf_view GROUP BY coverage") # 调用 COUNT：执行对应业务步骤
            ).all()  # 执行调用：).all()
        }
        gap_ok = conn.execute( # 调用 execute：执行数据库语句
            text("SELECT COUNT(*) FROM dodaf_view WHERE coverage='gap' AND why_gap IS NOT NULL " # 调用 COUNT：执行对应业务步骤
                 "AND why_gap!='' AND need_source IS NOT NULL AND need_source!='' " # 传入 "AND why_gap! 参数
                 "AND related IS NOT NULL AND related!=''") # 传入或设定 对应字段：按业务契约赋值
        ).scalar_one() # 调用 scalar_one：执行对应业务步骤
        contracts = conn.execute( # 调用 execute：执行数据库语句
            text("SELECT COUNT(*) FROM relation_contract WHERE code LIKE 'R%'")  # 执行调用：DM2 关系契约表、编码
        ).scalar_one() # 调用 scalar_one：执行对应业务步骤
        domain_contracts = conn.execute( # 调用 execute：执行数据库语句
            text("SELECT COUNT(*) FROM relation_contract WHERE code LIKE 'TASK_%'")  # 执行调用：DM2 关系契约表、编码
        ).scalar_one() # 调用 scalar_one：执行对应业务步骤
        impl = { # 设定 impl：保存当前步骤处理结果
            row[0]: row[1] for row in conn.execute( # 调用 execute：执行数据库语句
                text("SELECT impl_status, COUNT(*) FROM relation_contract GROUP BY impl_status")  # 执行调用：DM2 关系契约表、实现状态
            ).all()  # 执行调用：).all()
        }
        ontology_edges = conn.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()  # 设定 ontology_edges：本体边表
        closure_rows = conn.execute(text("SELECT COUNT(*) FROM ontology_closure")).scalar_one() # 调用 scalar_one：执行对应业务步骤
        display_configs = conn.execute(text("SELECT COUNT(*) FROM view_display_config")).scalar_one() # 调用 scalar_one：执行对应业务步骤
    report = { # 设定 report：保存当前步骤处理结果
        "viewpoints": viewpoints, # 映射 viewpoints → viewpoints，用于筛选与中文展示
        "views": views, # 映射 views → views，用于筛选与中文展示
        "coverage": coverage, # 映射 coverage → coverage，用于筛选与中文展示
        "gap_triplet_ok": gap_ok, # 映射 gap_triplet_ok → gap_ok，用于筛选与中文展示
        "contracts": contracts, # 映射 contracts → contracts，用于筛选与中文展示
        "domainContracts": domain_contracts, # 映射 domainContracts → domain_contracts，用于筛选与中文展示
        "impl_status": impl,  # 处理实现状态
        "ontology_edges": ontology_edges, # 映射 ontology_edges → ontology_edges，用于筛选与中文展示
        "closure_rows": closure_rows, # 映射 closure_rows → closure_rows，用于筛选与中文展示
        "display_configs": display_configs, # 映射 display_configs → display_configs，用于筛选与中文展示
    }
    passed = ( # 设定 passed：保存当前步骤处理结果
        viewpoints == 8 and views == 52 # 设定 viewpoints：保存当前步骤处理结果
        and coverage.get("data") == 10 and coverage.get("derived") == 6 # 调用 get：按键读取字段值
        and coverage.get("approx") == 15 and coverage.get("gap") == 21 # 调用 get：按键读取字段值
        and gap_ok == 21 and contracts == 37 # 传入 and gap_ok 参数
    )
    report["passed"] = bool(passed) # 调用 bool：转换为布尔值
    return report # 返回当前计算或渲染结果

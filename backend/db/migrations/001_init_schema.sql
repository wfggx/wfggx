-- ============================================================================
-- 条令知识工程平台 · 生产级数据库 DDL（M0 详细设计 / v1.0 基线）
-- ----------------------------------------------------------------------------
-- 定位：全新设计的生产库，不迁移验证期数据（旧 kg.db 的 287 实例/11121 证据仅作回归对照）。
-- 方言：SQLite 3（单机内网交付；数据量增长后平滑迁移 PostgreSQL，字段/约束语义保持一致）。
-- 命名：库内 snake_case；对外 API 一律 camelCase，由 DTO 层转换（见 openapi.yaml）。
-- 全局纪律：
--   1. 密级 classification 整数 0~3（0公开/1内部/2秘密/3机密），查询过滤用 <= max_clearance。
--   2. 审计表 audit_log append-only（触发器禁止 UPDATE/DELETE）。
--   3. 证据锚点：paragraph(page_no,char_start,char_end) + evidence(quote,char_start,char_end,page_no)。
--   4. 幂等键 idempotency_key 唯一约束，支撑断点续跑不重复。
--   5. 时间与密级相关字段不允许 NULL，避免空值绕过过滤。
-- 生成日期：2026-12-17
-- ============================================================================

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

-- ============================================================================
-- 一、系统域：用户 / 审计 / 配置 / 统计快照
-- ============================================================================

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE,
    display_name    TEXT NOT NULL,
    password_hash   TEXT NOT NULL,               -- 加盐哈希，禁明文；密钥不入库
    role            TEXT NOT NULL CHECK (role IN ('analyst','engineer','admin')),
    max_clearance   INTEGER NOT NULL DEFAULT 0 CHECK (max_clearance BETWEEN 0 AND 3),
    active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    deleted_at      TEXT
);
-- 密级：0=公开 1=内部 2=秘密 3=机密（对应 §3.2 角色×密级二维权限）

CREATE TABLE IF NOT EXISTS audit_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id        INTEGER,
    actor_name      TEXT NOT NULL,
    action          TEXT NOT NULL,               -- login/import/extract/review/publish/export/clearance_change/...
    resource_type   TEXT NOT NULL,
    resource_id     TEXT,
    before_json     TEXT,
    after_json      TEXT,
    clearance       INTEGER,
    ip              TEXT,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_audit_created ON audit_log(created_at);
CREATE INDEX IF NOT EXISTS ix_audit_actor ON audit_log(actor_id);
CREATE INDEX IF NOT EXISTS ix_audit_resource ON audit_log(resource_type, resource_id);

-- 审计 append-only：禁止更新与删除
CREATE TRIGGER IF NOT EXISTS trg_audit_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;

CREATE TABLE IF NOT EXISTS app_config (
    key             TEXT PRIMARY KEY,
    value_json      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
-- 密钥类配置禁止入库（LLM_API_KEY/JWT_SECRET 等仅环境变量注入）

CREATE TABLE IF NOT EXISTS kb_stat_snapshot (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    scope           TEXT NOT NULL,               -- global / document:{id} / view:{code}
    stats_json      TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

-- ============================================================================
-- 二、文档域：文档 / 版本 / 画像 / 段落 / 结构树
-- ============================================================================

CREATE TABLE IF NOT EXISTS document (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT NOT NULL,
    doc_no          TEXT,                        -- 如 FM 3-52.1 / ATP 3-21.21
    revision_no     TEXT,
    issuing_org     TEXT,
    effective_from  TEXT,
    effective_to    TEXT,
    language        TEXT NOT NULL DEFAULT 'auto' CHECK (language IN ('auto','zh','en')),
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    file_hash       TEXT NOT NULL UNIQUE,        -- 去重键
    source_path     TEXT,
    fmt             TEXT NOT NULL CHECK (fmt IN ('pdf','txt')),
    page_count      INTEGER,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    deleted_at      TEXT
);

CREATE TABLE IF NOT EXISTS document_version (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES document(id),
    version_no      INTEGER NOT NULL,
    version_type    TEXT NOT NULL CHECK (version_type IN ('original','translation')),
    language        TEXT,
    file_hash       TEXT,
    page_count      INTEGER,
    created_at      TEXT NOT NULL,
    UNIQUE(document_id, version_no, version_type)
);

CREATE TABLE IF NOT EXISTS doctrine_profile (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    doc_no          TEXT,
    revision_no     TEXT,
    effective_from  TEXT,
    effective_to    TEXT,
    issuing_org     TEXT,
    doc_type        TEXT,
    domain_tags_json    TEXT NOT NULL DEFAULT '[]',
    business_types_json TEXT NOT NULL DEFAULT '[]',
    level_tags_json     TEXT NOT NULL DEFAULT '[]',
    source_trust    TEXT,
    format          TEXT,
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    profile_status  TEXT NOT NULL DEFAULT 'draft' CHECK (profile_status IN ('draft','confirmed','superseded')),
    meta_json       TEXT NOT NULL DEFAULT '{}',
    confirmed_by    INTEGER,
    confirmed_at    TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE(version_id)
);
-- 门禁：profile_status != 'confirmed' 不得进入抽取段（§6.2 段3）

CREATE TABLE IF NOT EXISTS paragraph (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES document(id),
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    para_index      INTEGER NOT NULL,
    page_no         INTEGER NOT NULL,            -- 溯源页码（来自 ===== PAGE n =====）
    text            TEXT NOT NULL,
    char_start      INTEGER NOT NULL,            -- 原文字符区间起
    char_end        INTEGER NOT NULL,            -- 原文字符区间止
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE(version_id, para_index)
);
CREATE INDEX IF NOT EXISTS ix_paragraph_page ON paragraph(version_id, page_no);

CREATE TABLE IF NOT EXISTS document_structure_node (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    parent_id       INTEGER REFERENCES document_structure_node(id),
    node_type       TEXT NOT NULL CHECK (node_type IN ('chapter','section','paragraph','sentence','table','figure_caption')),
    title           TEXT,
    para_index      INTEGER,
    page_no         INTEGER,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_struct_parent ON document_structure_node(parent_id);

-- ============================================================================
-- 三、术语域：术语 / 别名 / 映射 / 对齐候选（五分类）
-- ============================================================================

CREATE TABLE IF NOT EXISTS term (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source          TEXT NOT NULL CHECK (source IN ('seed','user','extracted')),
    canonical       TEXT NOT NULL,
    language        TEXT NOT NULL DEFAULT 'zh' CHECK (language IN ('zh','en')),
    definition      TEXT,
    domain          TEXT,
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    deleted_at      TEXT
);

CREATE TABLE IF NOT EXISTS term_alt_label (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id         INTEGER NOT NULL REFERENCES term(id),
    label           TEXT NOT NULL,
    label_type      TEXT NOT NULL CHECK (label_type IN ('abbr','alias','synonym')),
    language        TEXT,
    UNIQUE(term_id, label)
);

CREATE TABLE IF NOT EXISTS term_mapping (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    from_term_id    INTEGER NOT NULL REFERENCES term(id),
    to_term_id      INTEGER NOT NULL REFERENCES term(id),
    mapping_type    TEXT NOT NULL CHECK (mapping_type IN ('exact','related','broader','narrower')),
    confidence      REAL,
    created_by      INTEGER,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS term_alignment_candidate (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    para_id         INTEGER REFERENCES paragraph(id),
    surface         TEXT NOT NULL,               -- 原文命中的表层词
    match_type      TEXT NOT NULL CHECK (match_type IN ('existing','synonym_acronym','new','conflict','domain_extension')),
    target_term_id  INTEGER REFERENCES term(id),
    confidence      REAL,
    decision        TEXT NOT NULL DEFAULT 'pending' CHECK (decision IN ('pending','approved','rejected')),
    decided_by      INTEGER,
    decided_at      TEXT,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_align_version ON term_alignment_candidate(version_id, decision);

-- 中文 FTS5：外部内容表 + 应用层 bigram 预处理（继承既有坑：中文 2 字查询需预处理，否则返回空）
CREATE VIRTUAL TABLE IF NOT EXISTS term_fts USING fts5(
    canonical, definition, content='term', content_rowid='id'
);

-- ============================================================================
-- 四、本体域：节点 / 边 / 闭包 / 关系契约
-- ============================================================================

CREATE TABLE IF NOT EXISTS ontology_node (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT,
    iri             TEXT NOT NULL UNIQUE,
    label_zh        TEXT NOT NULL,
    label_en        TEXT,
    layer           TEXT NOT NULL CHECK (layer IN ('L0','L1')),
    data_group      TEXT,                        -- DM2 12 数据组
    semantic_role   TEXT CHECK (semantic_role IN ('SR-01','SR-02','SR-03','SR-04','SR-05','SR-06','SR-07')),
    definition      TEXT,
    source_ref      TEXT,
    frozen          INTEGER NOT NULL DEFAULT 0 CHECK (frozen IN (0,1)), -- L0 基线冻结=1
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ontology_edge (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id       INTEGER NOT NULL REFERENCES ontology_node(id),
    target_id       INTEGER NOT NULL REFERENCES ontology_node(id),
    relation_code   TEXT NOT NULL,
    impl_status     TEXT NOT NULL CHECK (impl_status IN ('implemented','partial','contract_only')),
    source_ref      TEXT,
    created_at      TEXT NOT NULL,
    UNIQUE(source_id, target_id, relation_code)
);

CREATE TABLE IF NOT EXISTS ontology_closure (
    ancestor_id     INTEGER NOT NULL REFERENCES ontology_node(id),
    descendant_id   INTEGER NOT NULL REFERENCES ontology_node(id),
    depth           INTEGER NOT NULL CHECK (depth >= 0),
    PRIMARY KEY(ancestor_id, descendant_id)
);
CREATE INDEX IF NOT EXISTS ix_closure_desc ON ontology_closure(descendant_id);

CREATE TABLE IF NOT EXISTS relation_contract (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,
    name_zh         TEXT NOT NULL,
    name_en         TEXT,
    category        TEXT,
    is_official_dm2 INTEGER NOT NULL DEFAULT 0 CHECK (is_official_dm2 IN (0,1)),
    impl_status     TEXT NOT NULL CHECK (impl_status IN ('implemented','partial','contract_only')),
    domain_group    TEXT,                        -- 定义域组
    range_group     TEXT,                        -- 值域组
    definition      TEXT,
    source_ref      TEXT,
    version         TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    deleted_at      TEXT
);
-- 一期只实现 impl_status='implemented' 的契约（继承 S4：12 implemented / 8 partial / 17 contract_only）

-- ============================================================================
-- 五、抽取域：任务 / 候选结果 / 证据（证据硬门禁）
-- ============================================================================

CREATE TABLE IF NOT EXISTS extraction_job (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES document(id),
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','running','done','failed')),
    idempotency_key TEXT NOT NULL UNIQUE,        -- 断点续跑/防重复
    source_range_json TEXT,                      -- 本次抽取的段落区间
    channel_used    TEXT CHECK (channel_used IN ('cloud','ollama','rule','')),
    degraded_from_json TEXT NOT NULL DEFAULT '[]',
    params_json     TEXT NOT NULL DEFAULT '{}',
    progress_json   TEXT NOT NULL DEFAULT '{}',  -- {total,done,failed} 进度可续
    error_json      TEXT,
    started_at      TEXT,
    finished_at     TEXT,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_job_status ON extraction_job(status);

CREATE TABLE IF NOT EXISTS extraction_result (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id          INTEGER NOT NULL REFERENCES extraction_job(id),
    para_id         INTEGER REFERENCES paragraph(id),
    source_channel  TEXT NOT NULL CHECK (source_channel IN ('inherited','manual','llm')),
    provider        TEXT,                        -- openai/deepseek/ollama/rule
    confidence      REAL,
    payload_json    TEXT NOT NULL,               -- CandidatePayload（统一候选协议）
    conforms        INTEGER NOT NULL DEFAULT 0 CHECK (conforms IN (0,1)), -- 契约闸门结果
    violations_json TEXT NOT NULL DEFAULT '[]',  -- 校验违规清单
    review_status   TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','approved','rejected')),
    supersedes_id   INTEGER REFERENCES extraction_result(id), -- 人工覆盖
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_result_job ON extraction_result(job_id, review_status);

CREATE TABLE IF NOT EXISTS evidence (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id       INTEGER REFERENCES extraction_result(id),
    instance_id     INTEGER,                     -- 提升为实例后回填（见归属域）
    paragraph_id    INTEGER NOT NULL REFERENCES paragraph(id),
    quote           TEXT NOT NULL,               -- 原文引文，须与段落文本比对一致
    char_start      INTEGER NOT NULL,
    char_end        INTEGER NOT NULL,
    page_no         INTEGER NOT NULL,
    source_hash     TEXT,                        -- 引文哈希，防编造比对
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_evidence_result ON evidence(result_id);
CREATE INDEX IF NOT EXISTS ix_evidence_instance ON evidence(instance_id);
-- 门禁：无 evidence 的 extraction_result 不得 conforms=1、不得提升为实例（应用层层校验 + 触发器可选加固）

-- ============================================================================
-- 六、归属域：实例 + 四维归属（本体/证据/视图/任务）
-- ============================================================================

CREATE TABLE IF NOT EXISTS instance (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ontology_node_id    INTEGER NOT NULL REFERENCES ontology_node(id),
    label               TEXT NOT NULL,
    layer               TEXT CHECK (layer IN ('L0','L1')),
    source_channel      TEXT NOT NULL CHECK (source_channel IN ('inherited','manual','llm')),
    confidence          REAL,
    review_status       TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','approved','rejected')),
    classification      INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    lifecycle_state     TEXT NOT NULL DEFAULT 'candidate'
        CHECK (lifecycle_state IN ('candidate','approved','deprecated','superseded','conflicted','retracted','experimental')),
    version_id          INTEGER REFERENCES document_version(id),
    result_id           INTEGER REFERENCES extraction_result(id), -- 来源候选
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    deleted_at          TEXT
);
CREATE INDEX IF NOT EXISTS ix_instance_class ON instance(classification, review_status);
CREATE INDEX IF NOT EXISTS ix_instance_node ON instance(ontology_node_id);

CREATE TABLE IF NOT EXISTS instance_node_link (
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    ontology_node_id INTEGER NOT NULL REFERENCES ontology_node(id),
    PRIMARY KEY(instance_id, ontology_node_id)
);
CREATE INDEX IF NOT EXISTS ix_inlink_node ON instance_node_link(ontology_node_id);

CREATE TABLE IF NOT EXISTS instance_evidence (
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    evidence_id     INTEGER NOT NULL REFERENCES evidence(id),
    PRIMARY KEY(instance_id, evidence_id)
);

CREATE TABLE IF NOT EXISTS instance_view (
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    view_code       TEXT NOT NULL,
    PRIMARY KEY(instance_id, view_code)
);
CREATE INDEX IF NOT EXISTS ix_inview_code ON instance_view(view_code);

CREATE TABLE IF NOT EXISTS instance_domain (
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    domain_group    TEXT NOT NULL,
    PRIMARY KEY(instance_id, domain_group)
);

CREATE TABLE IF NOT EXISTS instance_task (
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    task_code       TEXT NOT NULL,
    PRIMARY KEY(instance_id, task_code)
);
CREATE INDEX IF NOT EXISTS ix_intask_code ON instance_task(task_code);

-- ============================================================================
-- 七、复核域：复核队列 / 复核决策 / 冲突报告
-- ============================================================================

CREATE TABLE IF NOT EXISTS review_queue (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type     TEXT NOT NULL CHECK (target_type IN ('extraction_result','instance','term_alignment','conflict')),
    target_id       INTEGER NOT NULL,
    priority        INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','claimed','done')),
    claim_by        INTEGER,
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    created_at      TEXT NOT NULL,
    UNIQUE(target_type, target_id)
);
CREATE INDEX IF NOT EXISTS ix_review_status ON review_queue(status, priority);

CREATE TABLE IF NOT EXISTS review_decision (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    queue_id        INTEGER REFERENCES review_queue(id),
    target_type     TEXT NOT NULL,
    target_id       INTEGER NOT NULL,
    decision        TEXT NOT NULL CHECK (decision IN ('approved','rejected')),
    reviewer_id     INTEGER NOT NULL,
    note            TEXT,
    before_json     TEXT,
    after_json      TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conflict_report (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    conflict_type   TEXT NOT NULL,
    subject         TEXT NOT NULL,
    source_a        TEXT,
    source_b        TEXT,
    difference      TEXT,
    suggestion      TEXT,
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    status          TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved','dismissed')),
    decision        TEXT CHECK (decision IN ('resolved','dismissed')),
    decided_by      INTEGER,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

-- ============================================================================
-- 八、生命周期域：统一知识生命周期（7 态）
-- ============================================================================

CREATE TABLE IF NOT EXISTS knowledge_lifecycle (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type         TEXT NOT NULL,            -- instance / extraction_result / term / subset ...
    target_id           INTEGER NOT NULL,
    knowledge_status    TEXT NOT NULL
        CHECK (knowledge_status IN ('candidate','approved','deprecated','superseded','conflicted','retracted','experimental')),
    relation_type       TEXT CHECK (relation_type IN ('supersedes','replaces','updates')),
    related_id          INTEGER,
    effective_from      TEXT,
    effective_to        TEXT,
    published_at        TEXT,                     -- status=approved 时写
    reviewer_id         INTEGER,
    meta_json           TEXT NOT NULL DEFAULT '{}',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    UNIQUE(target_type, target_id)
);
-- 迁移规则（继承）：pending→candidate；approved→approved；rejected→retracted

-- ============================================================================
-- 九、视图域：视角 / 视图（18 字段）/ 显示配置 / 蓝图
-- ============================================================================

CREATE TABLE IF NOT EXISTS dodaf_viewpoint (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name_zh     TEXT NOT NULL,
    name_en     TEXT,
    sort_order  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS dodaf_view (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,        -- AV-1 / OV-2 / SvcV-* ...
    viewpoint_id    INTEGER REFERENCES dodaf_viewpoint(id),
    sort_order      INTEGER NOT NULL DEFAULT 0,
    name_zh         TEXT NOT NULL,
    name_en         TEXT,
    definition      TEXT,
    desc_zh         TEXT,
    question_zh     TEXT,
    coverage        TEXT NOT NULL CHECK (coverage IN ('data','derived','approx','gap')),
    coverage_label  TEXT NOT NULL,               -- 严格对应/换角推导/近似映射/数据缺口
    kind            TEXT NOT NULL CHECK (kind IN ('graph','gap','stats','table')),
    mode            TEXT,
    why_gap         TEXT,                        -- gap 三件套 1/3
    need_source     TEXT,                        -- gap 三件套 2/3
    related         TEXT,                        -- gap 三件套 3/3（相近视图跳转）
    approx_note     TEXT,
    entity_types_json TEXT NOT NULL DEFAULT '[]',
    rel_codes_json  TEXT NOT NULL DEFAULT '[]',
    cap             INTEGER,                     -- 节点/边上限（默认 60/150）
    created_at      TEXT NOT NULL
);
-- 门禁：coverage='gap' 时 why_gap/need_source/related 三件套必须非空（种子 21/21 校验）

CREATE TABLE IF NOT EXISTS view_display_config (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    view_code   TEXT NOT NULL UNIQUE REFERENCES dodaf_view(code),
    config_json TEXT NOT NULL DEFAULT '{}',
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS view_blueprint (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    view_code       TEXT NOT NULL UNIQUE REFERENCES dodaf_view(code),
    blueprint_json  TEXT NOT NULL DEFAULT '{}',
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    updated_at      TEXT NOT NULL
);

-- ============================================================================
-- 十、裁剪域：知识子集（12 项 manifest，缺一不得 published）
-- ============================================================================

CREATE TABLE IF NOT EXISTS knowledge_subset (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    name                    TEXT NOT NULL,
    owner_id                INTEGER NOT NULL REFERENCES users(id),
    filters_json            TEXT NOT NULL DEFAULT '{}',
    scope                   TEXT NOT NULL DEFAULT 'local_view' CHECK (scope = 'local_view'),
    classification          INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    -- manifest 12 项（每项为独立 JSON 列，便于缺项校验）
    manifest_ontology_json       TEXT,   -- 1 本体子集
    manifest_instances_json      TEXT,   -- 2 实例子图
    manifest_views_json          TEXT,   -- 3 视图定义/投影规则
    manifest_terms_json          TEXT,   -- 4 术语表
    manifest_evidence_json       TEXT,   -- 5 证据索引
    manifest_versions_json       TEXT,   -- 6 版本清单
    manifest_conditions_json     TEXT,   -- 7 裁剪条件
    manifest_classification_json TEXT,   -- 8 权限密级
    manifest_consistency_json    TEXT,   -- 9 一致性报告
    manifest_changelog_json      TEXT,   -- 10 变更日志
    manifest_queries_json        TEXT,   -- 11 查询模板
    manifest_visual_json         TEXT,   -- 12 可视化配置
    status                  TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    published_at            TEXT,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);
-- 门禁：status='published' 要求 12 个 manifest_* 列全部非空（应用层校验）

-- ============================================================================
-- 十一、影响分析域：基础影响面
-- ============================================================================

CREATE TABLE IF NOT EXISTS impact_analysis (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL CHECK (target_type IN ('instance','view','ontology_node')),
    target_id   INTEGER NOT NULL,
    depth       INTEGER NOT NULL DEFAULT 1 CHECK (depth BETWEEN 1 AND 5),
    result_json TEXT NOT NULL DEFAULT '{}',
    created_by  INTEGER,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS impact_instance (
    analysis_id INTEGER NOT NULL REFERENCES impact_analysis(id),
    instance_id INTEGER NOT NULL REFERENCES instance(id),
    PRIMARY KEY(analysis_id, instance_id)
);

CREATE TABLE IF NOT EXISTS impact_view (
    analysis_id INTEGER NOT NULL REFERENCES impact_analysis(id),
    view_code   TEXT NOT NULL,
    PRIMARY KEY(analysis_id, view_code)
);

-- ============================================================================
-- 十二、视图/辅助索引收尾
-- ============================================================================

-- 常用组合检索：实例按 密级+状态+层 交叉过滤
CREATE INDEX IF NOT EXISTS ix_instance_combo ON instance(classification, review_status, lifecycle_state, layer);
-- 视图投影按 code 取实例
CREATE INDEX IF NOT EXISTS ix_inview_instance ON instance_view(instance_id);
-- 术语检索 FTS 触发器（外部内容表同步：增删术语时维护索引）
CREATE TRIGGER IF NOT EXISTS trg_term_ai AFTER INSERT ON term BEGIN
  INSERT INTO term_fts(rowid, canonical, definition) VALUES (new.id, new.canonical, new.definition);
END;
CREATE TRIGGER IF NOT EXISTS trg_term_ad AFTER DELETE ON term BEGIN
  INSERT INTO term_fts(term_fts, rowid, canonical, definition) VALUES ('delete', old.id, old.canonical, old.definition);
END;
CREATE TRIGGER IF NOT EXISTS trg_term_au AFTER UPDATE ON term BEGIN
  INSERT INTO term_fts(term_fts, rowid, canonical, definition) VALUES ('delete', old.id, old.canonical, old.definition);
  INSERT INTO term_fts(rowid, canonical, definition) VALUES (new.id, new.canonical, new.definition);
END;

-- ============================================================================
-- 说明：本 DDL 不含种子数据。种子由迁移脚本导入：
--   - 52 视图 / 8 视角 ← docs/dodaf_views_seed.json（唯一数据源，18 字段一一对应）
--   - 37 关系契约 ← backend/data/v2_seed/foundation_relations_37.json
--   - L0 本体基线 ← ontology_layer_definitions.json
--   - 术语种子 ← 用户提供真实条令术语表（A1 待补）
-- 种子导入后须通过断言：viewpoints=8, views=52, coverage_stats={data:10,derived:6,approx:15,gap:21},
--   gap 三件套非空=21, contracts=37(impl 12/partial 8/contract_only 17)。
-- ============================================================================
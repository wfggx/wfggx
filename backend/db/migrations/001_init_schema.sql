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

-- PRAGMA ：PRAGMA foreign_keys = ON;，执行数据库结构或数据变更
PRAGMA foreign_keys = ON;
-- PRAGMA ：PRAGMA journal_mode = WAL;，执行数据库结构或数据变更
PRAGMA journal_mode = WAL;
-- PRAGMA ：PRAGMA synchronous = NORMAL;，执行数据库结构或数据变更
PRAGMA synchronous = NORMAL;

-- ============================================================================
-- 一、系统域：用户 / 审计 / 配置 / 统计快照
-- ============================================================================

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS users (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS users (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：username        TEXT NOT NULL UNIQUE,，执行数据库结构或数据变更
    username        TEXT NOT NULL UNIQUE,
    -- SQL：display_name    TEXT NOT NULL,，执行数据库结构或数据变更
    display_name    TEXT NOT NULL,
    password_hash   TEXT NOT NULL,               -- 加盐哈希，禁明文；密钥不入库
    -- SQL：角色，执行数据库结构或数据变更
    role            TEXT NOT NULL CHECK (role IN ('analyst','engineer','admin')),
    -- SQL：最高密级权限，执行数据库结构或数据变更
    max_clearance   INTEGER NOT NULL DEFAULT 0 CHECK (max_clearance BETWEEN 0 AND 3),
    -- SQL：active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN ，执行数据库结构或数据变更
    active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：软删除时间，执行数据库结构或数据变更
    deleted_at      TEXT
);
-- 密级：0=公开 1=内部 2=秘密 3=机密（对应 §3.2 角色×密级二维权限）

-- CREATE TABLE：审计日志表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS audit_log (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：actor_id        INTEGER,，执行数据库结构或数据变更
    actor_id        INTEGER,
    -- SQL：actor_name      TEXT NOT NULL,，执行数据库结构或数据变更
    actor_name      TEXT NOT NULL,
    action          TEXT NOT NULL,               -- login/import/extract/review/publish/export/clearance_change/...
    -- SQL：resource_type   TEXT NOT NULL,，执行数据库结构或数据变更
    resource_type   TEXT NOT NULL,
    -- SQL：resource_id     TEXT,，执行数据库结构或数据变更
    resource_id     TEXT,
    -- SQL：before_json     TEXT,，执行数据库结构或数据变更
    before_json     TEXT,
    -- SQL：after_json      TEXT,，执行数据库结构或数据变更
    after_json      TEXT,
    -- SQL：密级权限，执行数据库结构或数据变更
    clearance       INTEGER,
    -- SQL：ip              TEXT,，执行数据库结构或数据变更
    ip              TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- CREATE INDEX：创建时间、审计日志表，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_audit_created ON audit_log(created_at);
-- CREATE INDEX：审计日志表，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_audit_actor ON audit_log(actor_id);
-- CREATE INDEX：审计日志表，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_audit_resource ON audit_log(resource_type, resource_id);

-- 审计 append-only：禁止更新与删除
CREATE TRIGGER IF NOT EXISTS trg_audit_no_update BEFORE UPDATE ON audit_log
-- SQL：审计日志表，执行数据库结构或数据变更
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
-- SQL：审计日志表，执行数据库结构或数据变更
CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete BEFORE DELETE ON audit_log
-- SQL：审计日志表，执行数据库结构或数据变更
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS app_config (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS app_config (
    -- SQL：key             TEXT PRIMARY KEY,，执行数据库结构或数据变更
    key             TEXT PRIMARY KEY,
    -- SQL：value_json      TEXT NOT NULL,，执行数据库结构或数据变更
    value_json      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL
);
-- 密钥类配置禁止入库（LLM_API_KEY/JWT_SECRET 等仅环境变量注入）

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS kb_stat_snapshot (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS kb_stat_snapshot (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    scope           TEXT NOT NULL,               -- global / document:{id} / view:{code}
    -- SQL：stats_json      TEXT NOT NULL,，执行数据库结构或数据变更
    stats_json      TEXT NOT NULL,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);

-- ============================================================================
-- 二、文档域：文档 / 版本 / 画像 / 段落 / 结构树
-- ============================================================================

-- CREATE TABLE：浏览器文档对象，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS document (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：标题，执行数据库结构或数据变更
    title           TEXT NOT NULL,
    doc_no          TEXT,                        -- 如 FM 3-52.1 / ATP 3-21.21
    -- SQL：版本号，执行数据库结构或数据变更
    revision_no     TEXT,
    -- SQL：issuing_org     TEXT,，执行数据库结构或数据变更
    issuing_org     TEXT,
    -- SQL：effective_from  TEXT,，执行数据库结构或数据变更
    effective_from  TEXT,
    -- SQL：effective_to    TEXT,，执行数据库结构或数据变更
    effective_to    TEXT,
    -- SQL：language        TEXT NOT NULL DEFAULT 'auto' CHECK (language，执行数据库结构或数据变更
    language        TEXT NOT NULL DEFAULT 'auto' CHECK (language IN ('auto','zh','en')),
    -- SQL：密级，执行数据库结构或数据变更
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    file_hash       TEXT NOT NULL UNIQUE,        -- 去重键
    -- SQL：source_path     TEXT,，执行数据库结构或数据变更
    source_path     TEXT,
    -- SQL：fmt             TEXT NOT NULL CHECK (fmt IN ('pdf','txt')),，执行数据库结构或数据变更
    fmt             TEXT NOT NULL CHECK (fmt IN ('pdf','txt')),
    -- SQL：page_count      INTEGER,，执行数据库结构或数据变更
    page_count      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：软删除时间，执行数据库结构或数据变更
    deleted_at      TEXT
);

-- CREATE TABLE：文档版本表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS document_version (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档归属、浏览器文档对象，执行数据库结构或数据变更
    document_id     INTEGER NOT NULL REFERENCES document(id),
    -- SQL：version_no      INTEGER NOT NULL,，执行数据库结构或数据变更
    version_no      INTEGER NOT NULL,
    -- SQL：译文，执行数据库结构或数据变更
    version_type    TEXT NOT NULL CHECK (version_type IN ('original','translation')),
    -- SQL：language        TEXT,，执行数据库结构或数据变更
    language        TEXT,
    -- SQL：file_hash       TEXT,，执行数据库结构或数据变更
    file_hash       TEXT,
    -- SQL：page_count      INTEGER,，执行数据库结构或数据变更
    page_count      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：文档归属，执行数据库结构或数据变更
    UNIQUE(document_id, version_no, version_type)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS doctrine_profile (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS doctrine_profile (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    -- SQL：doc_no          TEXT,，执行数据库结构或数据变更
    doc_no          TEXT,
    -- SQL：版本号，执行数据库结构或数据变更
    revision_no     TEXT,
    -- SQL：effective_from  TEXT,，执行数据库结构或数据变更
    effective_from  TEXT,
    -- SQL：effective_to    TEXT,，执行数据库结构或数据变更
    effective_to    TEXT,
    -- SQL：issuing_org     TEXT,，执行数据库结构或数据变更
    issuing_org     TEXT,
    -- SQL：doc_type        TEXT,，执行数据库结构或数据变更
    doc_type        TEXT,
    -- SQL：domain_tags_json    TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    domain_tags_json    TEXT NOT NULL DEFAULT '[]',
    -- SQL：business_types_json TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    business_types_json TEXT NOT NULL DEFAULT '[]',
    -- SQL：level_tags_json     TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    level_tags_json     TEXT NOT NULL DEFAULT '[]',
    -- SQL：source_trust    TEXT,，执行数据库结构或数据变更
    source_trust    TEXT,
    -- SQL：format          TEXT,，执行数据库结构或数据变更
    format          TEXT,
    -- SQL：密级，执行数据库结构或数据变更
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    -- SQL：草稿，执行数据库结构或数据变更
    profile_status  TEXT NOT NULL DEFAULT 'draft' CHECK (profile_status IN ('draft','confirmed','superseded')),
    -- SQL：meta_json       TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    meta_json       TEXT NOT NULL DEFAULT '{}',
    -- SQL：confirmed_by    INTEGER,，执行数据库结构或数据变更
    confirmed_by    INTEGER,
    -- SQL：confirmed_at    TEXT,，执行数据库结构或数据变更
    confirmed_at    TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：版本归属，执行数据库结构或数据变更
    UNIQUE(version_id)
);
-- 门禁：profile_status != 'confirmed' 不得进入抽取段（§6.2 段3）

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS paragraph (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS paragraph (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档归属、浏览器文档对象，执行数据库结构或数据变更
    document_id     INTEGER NOT NULL REFERENCES document(id),
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    -- SQL：para_index      INTEGER NOT NULL,，执行数据库结构或数据变更
    para_index      INTEGER NOT NULL,
    page_no         INTEGER NOT NULL,            -- 溯源页码（来自 ===== PAGE n =====）
    -- SQL：text            TEXT NOT NULL,，执行数据库结构或数据变更
    text            TEXT NOT NULL,
    char_start      INTEGER NOT NULL,            -- 原文字符区间起
    char_end        INTEGER NOT NULL,            -- 原文字符区间止
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：版本归属，执行数据库结构或数据变更
    UNIQUE(version_id, para_index)
);
-- CREATE INDEX：版本归属，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_paragraph_page ON paragraph(version_id, page_no);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS document_structure_node (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS document_structure_node (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    -- SQL：parent_id       INTEGER REFERENCES document_structure_node(i，执行数据库结构或数据变更
    parent_id       INTEGER REFERENCES document_structure_node(id),
    -- SQL：node_type       TEXT NOT NULL CHECK (node_type IN ('chapter'，执行数据库结构或数据变更
    node_type       TEXT NOT NULL CHECK (node_type IN ('chapter','section','paragraph','sentence','table','figure_caption')),
    -- SQL：标题，执行数据库结构或数据变更
    title           TEXT,
    -- SQL：para_index      INTEGER,，执行数据库结构或数据变更
    para_index      INTEGER,
    -- SQL：page_no         INTEGER,，执行数据库结构或数据变更
    page_no         INTEGER,
    -- SQL：sort_order      INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    sort_order      INTEGER NOT NULL DEFAULT 0,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- CREATE INDEX：CREATE INDEX IF NOT EXISTS ix_struct_parent ON document_stru，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_struct_parent ON document_structure_node(parent_id);

-- ============================================================================
-- 三、术语域：术语 / 别名 / 映射 / 对齐候选（五分类）
-- ============================================================================

-- CREATE TABLE：运行术语库，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS term (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：初始化数据，执行数据库结构或数据变更
    source          TEXT NOT NULL CHECK (source IN ('seed','user','extracted')),
    -- SQL：canonical       TEXT NOT NULL,，执行数据库结构或数据变更
    canonical       TEXT NOT NULL,
    -- SQL：language        TEXT NOT NULL DEFAULT 'zh' CHECK (language I，执行数据库结构或数据变更
    language        TEXT NOT NULL DEFAULT 'zh' CHECK (language IN ('zh','en')),
    -- SQL：权威定义，执行数据库结构或数据变更
    definition      TEXT,
    -- SQL：领域来源，执行数据库结构或数据变更
    domain          TEXT,
    -- SQL：密级，执行数据库结构或数据变更
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：软删除时间，执行数据库结构或数据变更
    deleted_at      TEXT
);

-- CREATE TABLE：术语别称表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS term_alt_label (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：运行术语库，执行数据库结构或数据变更
    term_id         INTEGER NOT NULL REFERENCES term(id),
    -- SQL：中文字段标签映射，执行数据库结构或数据变更
    label           TEXT NOT NULL,
    -- SQL：别名，执行数据库结构或数据变更
    label_type      TEXT NOT NULL CHECK (label_type IN ('abbr','alias','synonym')),
    -- SQL：language        TEXT,，执行数据库结构或数据变更
    language        TEXT,
    -- SQL：中文字段标签映射，执行数据库结构或数据变更
    UNIQUE(term_id, label)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS term_mapping (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS term_mapping (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：运行术语库，执行数据库结构或数据变更
    from_term_id    INTEGER NOT NULL REFERENCES term(id),
    -- SQL：运行术语库，执行数据库结构或数据变更
    to_term_id      INTEGER NOT NULL REFERENCES term(id),
    -- SQL：mapping_type    TEXT NOT NULL CHECK (mapping_type IN ('exact，执行数据库结构或数据变更
    mapping_type    TEXT NOT NULL CHECK (mapping_type IN ('exact','related','broader','narrower')),
    -- SQL：置信度，执行数据库结构或数据变更
    confidence      REAL,
    -- SQL：created_by      INTEGER,，执行数据库结构或数据变更
    created_by      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS term_alignment_candidate (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS term_alignment_candidate (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    -- SQL：para_id         INTEGER REFERENCES paragraph(id),，执行数据库结构或数据变更
    para_id         INTEGER REFERENCES paragraph(id),
    surface         TEXT NOT NULL,               -- 原文命中的表层词
    -- SQL：冲突检测，执行数据库结构或数据变更
    match_type      TEXT NOT NULL CHECK (match_type IN ('existing','synonym_acronym','new','conflict','domain_extension')),
    -- SQL：运行术语库，执行数据库结构或数据变更
    target_term_id  INTEGER REFERENCES term(id),
    -- SQL：置信度，执行数据库结构或数据变更
    confidence      REAL,
    -- SQL：decision        TEXT NOT NULL DEFAULT 'pending' CHECK (decis，执行数据库结构或数据变更
    decision        TEXT NOT NULL DEFAULT 'pending' CHECK (decision IN ('pending','approved','rejected')),
    -- SQL：decided_by      INTEGER,，执行数据库结构或数据变更
    decided_by      INTEGER,
    -- SQL：decided_at      TEXT,，执行数据库结构或数据变更
    decided_at      TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- CREATE INDEX：版本归属，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_align_version ON term_alignment_candidate(version_id, decision);

-- 中文 FTS5：外部内容表 + 应用层 bigram 预处理（继承既有坑：中文 2 字查询需预处理，否则返回空）
CREATE VIRTUAL TABLE IF NOT EXISTS term_fts USING fts5(
    -- SQL：权威定义、运行术语库，执行数据库结构或数据变更
    canonical, definition, content='term', content_rowid='id'
);

-- ============================================================================
-- 四、本体域：节点 / 边 / 闭包 / 关系契约
-- ============================================================================

-- CREATE TABLE：本体节点表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS ontology_node (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：编码，执行数据库结构或数据变更
    code            TEXT,
    -- SQL：iri             TEXT NOT NULL UNIQUE,，执行数据库结构或数据变更
    iri             TEXT NOT NULL UNIQUE,
    -- SQL：中文标签，执行数据库结构或数据变更
    label_zh        TEXT NOT NULL,
    -- SQL：英文标签，执行数据库结构或数据变更
    label_en        TEXT,
    -- SQL：本体层级，执行数据库结构或数据变更
    layer           TEXT NOT NULL CHECK (layer IN ('L0','L1')),
    data_group      TEXT,                        -- DM2 12 数据组
    -- SQL：语义角色码，执行数据库结构或数据变更
    semantic_role   TEXT CHECK (semantic_role IN ('SR-01','SR-02','SR-03','SR-04','SR-05','SR-06','SR-07')),
    -- SQL：权威定义，执行数据库结构或数据变更
    definition      TEXT,
    -- SQL：source_ref      TEXT,，执行数据库结构或数据变更
    source_ref      TEXT,
    frozen          INTEGER NOT NULL DEFAULT 0 CHECK (frozen IN (0,1)), -- L0 基线冻结=1
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);

-- CREATE TABLE：本体边表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS ontology_edge (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：本体节点表、关系起点，执行数据库结构或数据变更
    source_id       INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：本体节点表、关系终点，执行数据库结构或数据变更
    target_id       INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：relation_code   TEXT NOT NULL,，执行数据库结构或数据变更
    relation_code   TEXT NOT NULL,
    -- SQL：实现状态，执行数据库结构或数据变更
    impl_status     TEXT NOT NULL CHECK (impl_status IN ('implemented','partial','contract_only')),
    -- SQL：source_ref      TEXT,，执行数据库结构或数据变更
    source_ref      TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：关系起点、关系终点，执行数据库结构或数据变更
    UNIQUE(source_id, target_id, relation_code)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS ontology_closure (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS ontology_closure (
    -- SQL：本体节点表，执行数据库结构或数据变更
    ancestor_id     INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：本体节点表，执行数据库结构或数据变更
    descendant_id   INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：depth           INTEGER NOT NULL CHECK (depth >= 0),，执行数据库结构或数据变更
    depth           INTEGER NOT NULL CHECK (depth >= 0),
    -- SQL：PRIMARY KEY(ancestor_id, descendant_id)，执行数据库结构或数据变更
    PRIMARY KEY(ancestor_id, descendant_id)
);
-- CREATE INDEX：CREATE INDEX IF NOT EXISTS ix_closure_desc ON ontology_closu，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_closure_desc ON ontology_closure(descendant_id);

-- CREATE TABLE：DM2 关系契约表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS relation_contract (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：编码，执行数据库结构或数据变更
    code            TEXT NOT NULL UNIQUE,
    -- SQL：name_zh         TEXT NOT NULL,，执行数据库结构或数据变更
    name_zh         TEXT NOT NULL,
    -- SQL：name_en         TEXT,，执行数据库结构或数据变更
    name_en         TEXT,
    -- SQL：category        TEXT,，执行数据库结构或数据变更
    category        TEXT,
    -- SQL：是否 DM2 官方关系，执行数据库结构或数据变更
    is_official_dm2 INTEGER NOT NULL DEFAULT 0 CHECK (is_official_dm2 IN (0,1)),
    -- SQL：实现状态，执行数据库结构或数据变更
    impl_status     TEXT NOT NULL CHECK (impl_status IN ('implemented','partial','contract_only')),
    domain_group    TEXT,                        -- 定义域组
    range_group     TEXT,                        -- 值域组
    -- SQL：权威定义，执行数据库结构或数据变更
    definition      TEXT,
    -- SQL：source_ref      TEXT,，执行数据库结构或数据变更
    source_ref      TEXT,
    -- SQL：版本，执行数据库结构或数据变更
    version         TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：软删除时间，执行数据库结构或数据变更
    deleted_at      TEXT
);
-- 一期只实现 impl_status='implemented' 的契约（继承 S4：12 implemented / 8 partial / 17 contract_only）

-- ============================================================================
-- 五、抽取域：任务 / 候选结果 / 证据（证据硬门禁）
-- ============================================================================

-- CREATE TABLE：抽取任务表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS extraction_job (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档归属、浏览器文档对象，执行数据库结构或数据变更
    document_id     INTEGER NOT NULL REFERENCES document(id),
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    -- SQL：状态，执行数据库结构或数据变更
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','running','done','failed')),
    idempotency_key TEXT NOT NULL UNIQUE,        -- 断点续跑/防重复
    source_range_json TEXT,                      -- 本次抽取的段落区间
    -- SQL：规则通道，执行数据库结构或数据变更
    channel_used    TEXT CHECK (channel_used IN ('cloud','ollama','rule','')),
    -- SQL：degraded_from_json TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    degraded_from_json TEXT NOT NULL DEFAULT '[]',
    -- SQL：params_json     TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    params_json     TEXT NOT NULL DEFAULT '{}',
    progress_json   TEXT NOT NULL DEFAULT '{}',  -- {total,done,failed} 进度可续
    -- SQL：error_json      TEXT,，执行数据库结构或数据变更
    error_json      TEXT,
    -- SQL：started_at      TEXT,，执行数据库结构或数据变更
    started_at      TEXT,
    -- SQL：finished_at     TEXT,，执行数据库结构或数据变更
    finished_at     TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- CREATE INDEX：抽取任务表、状态，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_job_status ON extraction_job(status);

-- CREATE TABLE：抽取候选结果表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS extraction_result (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：抽取任务表，执行数据库结构或数据变更
    job_id          INTEGER NOT NULL REFERENCES extraction_job(id),
    -- SQL：para_id         INTEGER REFERENCES paragraph(id),，执行数据库结构或数据变更
    para_id         INTEGER REFERENCES paragraph(id),
    -- SQL：抽取通道、大模型通道，执行数据库结构或数据变更
    source_channel  TEXT NOT NULL CHECK (source_channel IN ('inherited','manual','llm')),
    provider        TEXT,                        -- openai/deepseek/ollama/rule
    -- SQL：置信度，执行数据库结构或数据变更
    confidence      REAL,
    payload_json    TEXT NOT NULL,               -- CandidatePayload（统一候选协议）
    conforms        INTEGER NOT NULL DEFAULT 0 CHECK (conforms IN (0,1)), -- 契约闸门结果
    violations_json TEXT NOT NULL DEFAULT '[]',  -- 校验违规清单
    -- SQL：复核状态，执行数据库结构或数据变更
    review_status   TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','approved','rejected')),
    supersedes_id   INTEGER REFERENCES extraction_result(id), -- 人工覆盖
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- CREATE INDEX：抽取候选结果表、复核状态，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_result_job ON extraction_result(job_id, review_status);

-- CREATE TABLE：证据锚点，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS evidence (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：抽取候选结果表，执行数据库结构或数据变更
    result_id       INTEGER REFERENCES extraction_result(id),
    instance_id     INTEGER,                     -- 提升为实例后回填（见归属域）
    -- SQL：paragraph_id    INTEGER NOT NULL REFERENCES paragraph(id),，执行数据库结构或数据变更
    paragraph_id    INTEGER NOT NULL REFERENCES paragraph(id),
    quote           TEXT NOT NULL,               -- 原文引文，须与段落文本比对一致
    -- SQL：字符起始偏移，执行数据库结构或数据变更
    char_start      INTEGER NOT NULL,
    -- SQL：字符结束偏移，执行数据库结构或数据变更
    char_end        INTEGER NOT NULL,
    -- SQL：page_no         INTEGER NOT NULL,，执行数据库结构或数据变更
    page_no         INTEGER NOT NULL,
    source_hash     TEXT,                        -- 引文哈希，防编造比对
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- CREATE INDEX：证据锚点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_evidence_result ON evidence(result_id);
-- CREATE INDEX：证据锚点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_evidence_instance ON evidence(instance_id);
-- 门禁：无 evidence 的 extraction_result 不得 conforms=1、不得提升为实例（应用层层校验 + 触发器可选加固）

-- ============================================================================
-- 六、归属域：实例 + 四维归属（本体/证据/视图/任务）
-- ============================================================================

-- CREATE TABLE：知识实例，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS instance (
    -- SQL：id                  INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：本体节点锚点、本体节点表，执行数据库结构或数据变更
    ontology_node_id    INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：中文字段标签映射，执行数据库结构或数据变更
    label               TEXT NOT NULL,
    -- SQL：本体层级，执行数据库结构或数据变更
    layer               TEXT CHECK (layer IN ('L0','L1')),
    -- SQL：抽取通道、大模型通道，执行数据库结构或数据变更
    source_channel      TEXT NOT NULL CHECK (source_channel IN ('inherited','manual','llm')),
    -- SQL：置信度，执行数据库结构或数据变更
    confidence          REAL,
    -- SQL：复核状态，执行数据库结构或数据变更
    review_status       TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','approved','rejected')),
    -- SQL：密级，执行数据库结构或数据变更
    classification      INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    -- SQL：lifecycle_state     TEXT NOT NULL DEFAULT 'candidate'，执行数据库结构或数据变更
    lifecycle_state     TEXT NOT NULL DEFAULT 'candidate'
        -- SQL：CHECK (lifecycle_state IN ('candidate','approved','deprecate，执行数据库结构或数据变更
        CHECK (lifecycle_state IN ('candidate','approved','deprecated','superseded','conflicted','retracted','experimental')),
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id          INTEGER REFERENCES document_version(id),
    result_id           INTEGER REFERENCES extraction_result(id), -- 来源候选
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at          TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at          TEXT NOT NULL,
    -- SQL：软删除时间，执行数据库结构或数据变更
    deleted_at          TEXT
);
-- CREATE INDEX：密级、复核状态、知识实例，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_instance_class ON instance(classification, review_status);
-- CREATE INDEX：本体节点锚点、知识实例，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_instance_node ON instance(ontology_node_id);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS instance_node_link (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS instance_node_link (
    -- SQL：知识实例，执行数据库结构或数据变更
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    -- SQL：本体节点锚点、本体节点表，执行数据库结构或数据变更
    ontology_node_id INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：本体节点锚点，执行数据库结构或数据变更
    PRIMARY KEY(instance_id, ontology_node_id)
);
-- CREATE INDEX：本体节点锚点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_inlink_node ON instance_node_link(ontology_node_id);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS instance_evidence (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS instance_evidence (
    -- SQL：知识实例，执行数据库结构或数据变更
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    -- SQL：证据锚点，执行数据库结构或数据变更
    evidence_id     INTEGER NOT NULL REFERENCES evidence(id),
    -- SQL：PRIMARY KEY(instance_id, evidence_id)，执行数据库结构或数据变更
    PRIMARY KEY(instance_id, evidence_id)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS instance_view (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS instance_view (
    -- SQL：知识实例，执行数据库结构或数据变更
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    -- SQL：DoDAF 视图码，执行数据库结构或数据变更
    view_code       TEXT NOT NULL,
    -- SQL：DoDAF 视图码，执行数据库结构或数据变更
    PRIMARY KEY(instance_id, view_code)
);
-- CREATE INDEX：DoDAF 视图码，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_inview_code ON instance_view(view_code);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS instance_domain (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS instance_domain (
    -- SQL：知识实例，执行数据库结构或数据变更
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    -- SQL：domain_group    TEXT NOT NULL,，执行数据库结构或数据变更
    domain_group    TEXT NOT NULL,
    -- SQL：PRIMARY KEY(instance_id, domain_group)，执行数据库结构或数据变更
    PRIMARY KEY(instance_id, domain_group)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS instance_task (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS instance_task (
    -- SQL：知识实例，执行数据库结构或数据变更
    instance_id     INTEGER NOT NULL REFERENCES instance(id),
    -- SQL：ART 任务码，执行数据库结构或数据变更
    task_code       TEXT NOT NULL,
    -- SQL：ART 任务码，执行数据库结构或数据变更
    PRIMARY KEY(instance_id, task_code)
);
-- CREATE INDEX：ART 任务码，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_intask_code ON instance_task(task_code);

-- ============================================================================
-- 七、复核域：复核队列 / 复核决策 / 冲突报告
-- ============================================================================

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS review_queue (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS review_queue (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：抽取候选结果表、知识实例、冲突检测，执行数据库结构或数据变更
    target_type     TEXT NOT NULL CHECK (target_type IN ('extraction_result','instance','term_alignment','conflict')),
    -- SQL：关系终点，执行数据库结构或数据变更
    target_id       INTEGER NOT NULL,
    -- SQL：priority        INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    priority        INTEGER NOT NULL DEFAULT 0,
    -- SQL：状态，执行数据库结构或数据变更
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','claimed','done')),
    -- SQL：claim_by        INTEGER,，执行数据库结构或数据变更
    claim_by        INTEGER,
    -- SQL：密级，执行数据库结构或数据变更
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：关系终点，执行数据库结构或数据变更
    UNIQUE(target_type, target_id)
);
-- CREATE INDEX：状态，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_review_status ON review_queue(status, priority);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS review_decision (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS review_decision (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：queue_id        INTEGER REFERENCES review_queue(id),，执行数据库结构或数据变更
    queue_id        INTEGER REFERENCES review_queue(id),
    -- SQL：target_type     TEXT NOT NULL,，执行数据库结构或数据变更
    target_type     TEXT NOT NULL,
    -- SQL：关系终点，执行数据库结构或数据变更
    target_id       INTEGER NOT NULL,
    -- SQL：decision        TEXT NOT NULL CHECK (decision IN ('approved'，执行数据库结构或数据变更
    decision        TEXT NOT NULL CHECK (decision IN ('approved','rejected')),
    -- SQL：复核人标识，执行数据库结构或数据变更
    reviewer_id     INTEGER NOT NULL,
    -- SQL：note            TEXT,，执行数据库结构或数据变更
    note            TEXT,
    -- SQL：before_json     TEXT,，执行数据库结构或数据变更
    before_json     TEXT,
    -- SQL：after_json      TEXT,，执行数据库结构或数据变更
    after_json      TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS conflict_report (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS conflict_report (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：conflict_type   TEXT NOT NULL,，执行数据库结构或数据变更
    conflict_type   TEXT NOT NULL,
    -- SQL：subject         TEXT NOT NULL,，执行数据库结构或数据变更
    subject         TEXT NOT NULL,
    -- SQL：source_a        TEXT,，执行数据库结构或数据变更
    source_a        TEXT,
    -- SQL：source_b        TEXT,，执行数据库结构或数据变更
    source_b        TEXT,
    -- SQL：difference      TEXT,，执行数据库结构或数据变更
    difference      TEXT,
    -- SQL：suggestion      TEXT,，执行数据库结构或数据变更
    suggestion      TEXT,
    -- SQL：密级，执行数据库结构或数据变更
    classification  INTEGER NOT NULL DEFAULT 0 CHECK (classification BETWEEN 0 AND 3),
    -- SQL：状态，执行数据库结构或数据变更
    status          TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved','dismissed')),
    -- SQL：decision        TEXT CHECK (decision IN ('resolved','dismiss，执行数据库结构或数据变更
    decision        TEXT CHECK (decision IN ('resolved','dismissed')),
    -- SQL：decided_by      INTEGER,，执行数据库结构或数据变更
    decided_by      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL
);

-- ============================================================================
-- 八、生命周期域：统一知识生命周期（7 态）
-- ============================================================================

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS knowledge_lifecycle (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS knowledge_lifecycle (
    -- SQL：id                  INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type         TEXT NOT NULL,            -- instance / extraction_result / term / subset ...
    -- SQL：关系终点，执行数据库结构或数据变更
    target_id           INTEGER NOT NULL,
    -- SQL：knowledge_status    TEXT NOT NULL，执行数据库结构或数据变更
    knowledge_status    TEXT NOT NULL
        -- SQL：CHECK (knowledge_status IN ('candidate','approved','deprecat，执行数据库结构或数据变更
        CHECK (knowledge_status IN ('candidate','approved','deprecated','superseded','conflicted','retracted','experimental')),
    -- SQL：relation_type       TEXT CHECK (relation_type IN ('supersede，执行数据库结构或数据变更
    relation_type       TEXT CHECK (relation_type IN ('supersedes','replaces','updates')),
    -- SQL：related_id          INTEGER,，执行数据库结构或数据变更
    related_id          INTEGER,
    -- SQL：effective_from      TEXT,，执行数据库结构或数据变更
    effective_from      TEXT,
    -- SQL：effective_to        TEXT,，执行数据库结构或数据变更
    effective_to        TEXT,
    published_at        TEXT,                     -- status=approved 时写
    -- SQL：复核人标识，执行数据库结构或数据变更
    reviewer_id         INTEGER,
    -- SQL：meta_json           TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    meta_json           TEXT NOT NULL DEFAULT '{}',
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at          TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at          TEXT NOT NULL,
    -- SQL：关系终点，执行数据库结构或数据变更
    UNIQUE(target_type, target_id)
);
-- 迁移规则（继承）：pending→candidate；approved→approved；rejected→retracted

-- ============================================================================
-- 九、视图域：视角 / 视图（18 字段）/ 显示配置 / 蓝图
-- ============================================================================

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS dodaf_viewpoint (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS dodaf_viewpoint (
    -- SQL：id          INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：编码，执行数据库结构或数据变更
    code        TEXT NOT NULL UNIQUE,
    -- SQL：name_zh     TEXT NOT NULL,，执行数据库结构或数据变更
    name_zh     TEXT NOT NULL,
    -- SQL：name_en     TEXT,，执行数据库结构或数据变更
    name_en     TEXT,
    -- SQL：sort_order  INTEGER NOT NULL DEFAULT 0，执行数据库结构或数据变更
    sort_order  INTEGER NOT NULL DEFAULT 0
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS dodaf_view (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS dodaf_view (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,        -- AV-1 / OV-2 / SvcV-* ...
    -- SQL：viewpoint_id    INTEGER REFERENCES dodaf_viewpoint(id),，执行数据库结构或数据变更
    viewpoint_id    INTEGER REFERENCES dodaf_viewpoint(id),
    -- SQL：sort_order      INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    sort_order      INTEGER NOT NULL DEFAULT 0,
    -- SQL：name_zh         TEXT NOT NULL,，执行数据库结构或数据变更
    name_zh         TEXT NOT NULL,
    -- SQL：name_en         TEXT,，执行数据库结构或数据变更
    name_en         TEXT,
    -- SQL：权威定义，执行数据库结构或数据变更
    definition      TEXT,
    -- SQL：desc_zh         TEXT,，执行数据库结构或数据变更
    desc_zh         TEXT,
    -- SQL：question_zh     TEXT,，执行数据库结构或数据变更
    question_zh     TEXT,
    -- SQL：coverage        TEXT NOT NULL CHECK (coverage IN ('data','de，执行数据库结构或数据变更
    coverage        TEXT NOT NULL CHECK (coverage IN ('data','derived','approx','gap')),
    coverage_label  TEXT NOT NULL,               -- 严格对应/换角推导/近似映射/数据缺口
    -- SQL：图谱，执行数据库结构或数据变更
    kind            TEXT NOT NULL CHECK (kind IN ('graph','gap','stats','table')),
    -- SQL：mode            TEXT,，执行数据库结构或数据变更
    mode            TEXT,
    why_gap         TEXT,                        -- gap 三件套 1/3
    need_source     TEXT,                        -- gap 三件套 2/3
    related         TEXT,                        -- gap 三件套 3/3（相近视图跳转）
    -- SQL：approx_note     TEXT,，执行数据库结构或数据变更
    approx_note     TEXT,
    -- SQL：entity_types_json TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    entity_types_json TEXT NOT NULL DEFAULT '[]',
    -- SQL：rel_codes_json  TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    rel_codes_json  TEXT NOT NULL DEFAULT '[]',
    cap             INTEGER,                     -- 节点/边上限（默认 60/150）
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);
-- 门禁：coverage='gap' 时 why_gap/need_source/related 三件套必须非空（种子 21/21 校验）

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS view_display_config (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS view_display_config (
    -- SQL：id          INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：DoDAF 视图码、编码，执行数据库结构或数据变更
    view_code   TEXT NOT NULL UNIQUE REFERENCES dodaf_view(code),
    -- SQL：config_json TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    config_json TEXT NOT NULL DEFAULT '{}',
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at  TEXT NOT NULL
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS view_blueprint (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS view_blueprint (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：DoDAF 视图码、编码，执行数据库结构或数据变更
    view_code       TEXT NOT NULL UNIQUE REFERENCES dodaf_view(code),
    -- SQL：blueprint_json  TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    blueprint_json  TEXT NOT NULL DEFAULT '{}',
    -- SQL：状态、草稿，执行数据库结构或数据变更
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL
);

-- ============================================================================
-- 十、裁剪域：知识子集（12 项 manifest，缺一不得 published）
-- ============================================================================

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS knowledge_subset (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS knowledge_subset (
    -- SQL：id                      INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：名称，执行数据库结构或数据变更
    name                    TEXT NOT NULL,
    -- SQL：owner_id                INTEGER NOT NULL REFERENCES users(id，执行数据库结构或数据变更
    owner_id                INTEGER NOT NULL REFERENCES users(id),
    -- SQL：filters_json            TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    filters_json            TEXT NOT NULL DEFAULT '{}',
    -- SQL：scope                   TEXT NOT NULL DEFAULT 'local_view' C，执行数据库结构或数据变更
    scope                   TEXT NOT NULL DEFAULT 'local_view' CHECK (scope = 'local_view'),
    -- SQL：密级，执行数据库结构或数据变更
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
    -- SQL：状态、草稿，执行数据库结构或数据变更
    status                  TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    -- SQL：published_at            TEXT,，执行数据库结构或数据变更
    published_at            TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at              TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at              TEXT NOT NULL
);
-- 门禁：status='published' 要求 12 个 manifest_* 列全部非空（应用层校验）

-- ============================================================================
-- 十一、影响分析域：基础影响面
-- ============================================================================

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS impact_analysis (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS impact_analysis (
    -- SQL：id          INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：本体节点表、知识实例、视图，执行数据库结构或数据变更
    target_type TEXT NOT NULL CHECK (target_type IN ('instance','view','ontology_node')),
    -- SQL：关系终点，执行数据库结构或数据变更
    target_id   INTEGER NOT NULL,
    -- SQL：depth       INTEGER NOT NULL DEFAULT 1 CHECK (depth BETWEEN ，执行数据库结构或数据变更
    depth       INTEGER NOT NULL DEFAULT 1 CHECK (depth BETWEEN 1 AND 5),
    -- SQL：result_json TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    result_json TEXT NOT NULL DEFAULT '{}',
    -- SQL：created_by  INTEGER,，执行数据库结构或数据变更
    created_by  INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at  TEXT NOT NULL
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS impact_instance (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS impact_instance (
    -- SQL：analysis_id INTEGER NOT NULL REFERENCES impact_analysis(id),，执行数据库结构或数据变更
    analysis_id INTEGER NOT NULL REFERENCES impact_analysis(id),
    -- SQL：知识实例，执行数据库结构或数据变更
    instance_id INTEGER NOT NULL REFERENCES instance(id),
    -- SQL：PRIMARY KEY(analysis_id, instance_id)，执行数据库结构或数据变更
    PRIMARY KEY(analysis_id, instance_id)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS impact_view (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS impact_view (
    -- SQL：analysis_id INTEGER NOT NULL REFERENCES impact_analysis(id),，执行数据库结构或数据变更
    analysis_id INTEGER NOT NULL REFERENCES impact_analysis(id),
    -- SQL：DoDAF 视图码，执行数据库结构或数据变更
    view_code   TEXT NOT NULL,
    -- SQL：DoDAF 视图码，执行数据库结构或数据变更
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
  -- INSERT INTO：权威定义，执行数据库结构或数据变更
  INSERT INTO term_fts(rowid, canonical, definition) VALUES (new.id, new.canonical, new.definition);
-- SQL：END;，执行数据库结构或数据变更
END;
-- SQL：运行术语库，执行数据库结构或数据变更
CREATE TRIGGER IF NOT EXISTS trg_term_ad AFTER DELETE ON term BEGIN
  -- INSERT INTO：权威定义，执行数据库结构或数据变更
  INSERT INTO term_fts(term_fts, rowid, canonical, definition) VALUES ('delete', old.id, old.canonical, old.definition);
-- SQL：END;，执行数据库结构或数据变更
END;
-- SQL：运行术语库，执行数据库结构或数据变更
CREATE TRIGGER IF NOT EXISTS trg_term_au AFTER UPDATE ON term BEGIN
  -- INSERT INTO：权威定义，执行数据库结构或数据变更
  INSERT INTO term_fts(term_fts, rowid, canonical, definition) VALUES ('delete', old.id, old.canonical, old.definition);
  -- INSERT INTO：权威定义，执行数据库结构或数据变更
  INSERT INTO term_fts(rowid, canonical, definition) VALUES (new.id, new.canonical, new.definition);
-- SQL：END;，执行数据库结构或数据变更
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
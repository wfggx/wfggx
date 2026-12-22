-- ============================================================================
-- M33：DM2 基础本体严格核实（12 数据组 + 37 关系）+ DoD JP 1-02 权威术语引接
-- ----------------------------------------------------------------------------
-- 1. standard_term 扩展权威英文定义、数据源配置、分类证据与交叉核验标记；
-- 2. 新增 dm2_foundation_audit 记录基础本体 12 组/37 关系校验快照；
-- 3. 新增 term_see_also 记录 JP 1-02 官方 "See also" 语义关联。
-- ============================================================================

-- ALTER TABLE：标准术语集主数据表，执行数据库结构或数据变更
ALTER TABLE standard_term ADD COLUMN definition_en TEXT;
-- ALTER TABLE：标准术语集主数据表，执行数据库结构或数据变更
ALTER TABLE standard_term ADD COLUMN source_config TEXT;
-- ALTER TABLE：标准术语集主数据表，执行数据库结构或数据变更
ALTER TABLE standard_term ADD COLUMN source_authority TEXT;
-- ALTER TABLE：标准术语集主数据表，执行数据库结构或数据变更
ALTER TABLE standard_term ADD COLUMN classification_evidence TEXT;
-- ALTER TABLE：标准术语集主数据表，执行数据库结构或数据变更
ALTER TABLE standard_term ADD COLUMN pdf_verified INTEGER NOT NULL DEFAULT 0;
-- ALTER TABLE：标准术语集主数据表，执行数据库结构或数据变更
ALTER TABLE standard_term ADD COLUMN bilingual_anchor INTEGER NOT NULL DEFAULT 0;

-- CREATE INDEX：标准术语集主数据表，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_std_term_source ON standard_term(source_config);
-- CREATE INDEX：标准术语集主数据表、英文标准名，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_std_term_group_en ON standard_term(dm2_group, canonical_en);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS dm2_foundation_audit (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS dm2_foundation_audit (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：checked_at      TEXT NOT NULL,，执行数据库结构或数据变更
    checked_at      TEXT NOT NULL,
    -- SQL：group_count     INTEGER NOT NULL,，执行数据库结构或数据变更
    group_count     INTEGER NOT NULL,
    -- SQL：relation_count  INTEGER NOT NULL,，执行数据库结构或数据变更
    relation_count  INTEGER NOT NULL,
    -- SQL：l0_edge_count   INTEGER NOT NULL,，执行数据库结构或数据变更
    l0_edge_count   INTEGER NOT NULL,
    -- SQL：ok              INTEGER NOT NULL,，执行数据库结构或数据变更
    ok              INTEGER NOT NULL,
    -- SQL：report_json     TEXT NOT NULL，执行数据库结构或数据变更
    report_json     TEXT NOT NULL
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS term_see_also (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS term_see_also (
    -- SQL：id                INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：source_term_code  TEXT NOT NULL,，执行数据库结构或数据变更
    source_term_code  TEXT NOT NULL,
    -- SQL：target_label      TEXT NOT NULL,，执行数据库结构或数据变更
    target_label      TEXT NOT NULL,
    -- SQL：source_ref        TEXT,，执行数据库结构或数据变更
    source_ref        TEXT,
    -- SQL：UNIQUE(source_term_code, target_label)，执行数据库结构或数据变更
    UNIQUE(source_term_code, target_label)
);

-- CREATE INDEX：CREATE INDEX IF NOT EXISTS ix_term_see_also_source ON term_s，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_term_see_also_source ON term_see_also(source_term_code);

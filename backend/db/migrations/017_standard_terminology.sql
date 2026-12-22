-- ============================================================================
-- M32：内部标准术语集（中英双语 + 六类本体要素）+ DM2 领域本体绑定
-- ----------------------------------------------------------------------------
-- 术语是领域本体的要素基础：实体 / 关系 / 规则 / 公理 / 函数 / 动作。
-- 标准术语通过 dm2_group 挂接 L0 基础数据组，通过 dm2_relation_code 绑定
-- foundation_relations_37.json 的 R01~R37 关系契约，作为抽取与本体构建锚点。
-- ============================================================================

-- CREATE TABLE：标准术语集主数据表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS standard_term (
    -- SQL：id                  INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：term_code           TEXT NOT NULL UNIQUE,，执行数据库结构或数据变更
    term_code           TEXT NOT NULL UNIQUE,
    -- SQL：中文标准名，执行数据库结构或数据变更
    canonical_zh        TEXT NOT NULL,
    -- SQL：英文标准名，执行数据库结构或数据变更
    canonical_en        TEXT NOT NULL,
    -- SQL：本体要素类型、关系、函数要素、动作要素、实体要素，执行数据库结构或数据变更
    element_type        TEXT NOT NULL CHECK (element_type IN ('entity','relation','rule','axiom','function','action')),
    -- SQL：dm2_group           TEXT,，执行数据库结构或数据变更
    dm2_group           TEXT,
    -- SQL：dm2_relation_code   TEXT,，执行数据库结构或数据变更
    dm2_relation_code   TEXT,
    -- SQL：语义角色码，执行数据库结构或数据变更
    semantic_role       TEXT NOT NULL DEFAULT 'SR-01',
    -- SQL：definition_zh       TEXT,，执行数据库结构或数据变更
    definition_zh       TEXT,
    -- SQL：source_ref          TEXT,，执行数据库结构或数据变更
    source_ref          TEXT,
    -- SQL：标准、状态，执行数据库结构或数据变更
    status              TEXT NOT NULL DEFAULT 'standard',
    -- SQL：密级，执行数据库结构或数据变更
    classification      INTEGER NOT NULL DEFAULT 0,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at          TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at          TEXT NOT NULL,
    -- SQL：中文标准名、英文标准名，执行数据库结构或数据变更
    UNIQUE(canonical_zh, canonical_en)
);

-- CREATE TABLE：标准术语别名表，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS standard_term_alias (
    -- SQL：id          INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：标准术语集主数据表，执行数据库结构或数据变更
    term_id     INTEGER NOT NULL REFERENCES standard_term(id),
    -- SQL：别名，执行数据库结构或数据变更
    alias       TEXT NOT NULL,
    -- SQL：language    TEXT NOT NULL CHECK (language IN ('zh','en')),，执行数据库结构或数据变更
    language    TEXT NOT NULL CHECK (language IN ('zh','en')),
    -- SQL：alias_type  TEXT NOT NULL CHECK (alias_type IN ('abbr','syno，执行数据库结构或数据变更
    alias_type  TEXT NOT NULL CHECK (alias_type IN ('abbr','synonym','inflection')),
    -- SQL：别名，执行数据库结构或数据变更
    UNIQUE(term_id, alias)
);

-- CREATE INDEX：标准术语集主数据表、本体要素类型，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_std_term_type ON standard_term(element_type);
-- CREATE INDEX：标准术语集主数据表，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_std_term_group ON standard_term(dm2_group);
-- CREATE INDEX：标准术语别名表、别名，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_std_term_alias_lookup ON standard_term_alias(alias);

-- ALTER TABLE：本体要素类型、运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN element_type TEXT;
-- ALTER TABLE：标准术语编码、运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN standard_term_code TEXT;
-- ALTER TABLE：运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN dm2_relation_code TEXT;

-- ALTER TABLE：本体节点表、本体要素类型，执行数据库结构或数据变更
ALTER TABLE ontology_node ADD COLUMN element_type TEXT;
-- ALTER TABLE：标准术语编码、本体节点表，执行数据库结构或数据变更
ALTER TABLE ontology_node ADD COLUMN standard_term_code TEXT;

-- ALTER TABLE：本体要素类型、知识实例，执行数据库结构或数据变更
ALTER TABLE instance ADD COLUMN element_type TEXT;

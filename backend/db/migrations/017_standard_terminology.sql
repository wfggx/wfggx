-- ============================================================================
-- M32：内部标准术语集（中英双语 + 六类本体要素）+ DM2 领域本体绑定
-- ----------------------------------------------------------------------------
-- 术语是领域本体的要素基础：实体 / 关系 / 规则 / 公理 / 函数 / 动作。
-- 标准术语通过 dm2_group 挂接 L0 基础数据组，通过 dm2_relation_code 绑定
-- foundation_relations_37.json 的 R01~R37 关系契约，作为抽取与本体构建锚点。
-- ============================================================================

CREATE TABLE IF NOT EXISTS standard_term (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    term_code           TEXT NOT NULL UNIQUE,
    canonical_zh        TEXT NOT NULL,
    canonical_en        TEXT NOT NULL,
    element_type        TEXT NOT NULL CHECK (element_type IN ('entity','relation','rule','axiom','function','action')),
    dm2_group           TEXT,
    dm2_relation_code   TEXT,
    semantic_role       TEXT NOT NULL DEFAULT 'SR-01',
    definition_zh       TEXT,
    source_ref          TEXT,
    status              TEXT NOT NULL DEFAULT 'standard',
    classification      INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    UNIQUE(canonical_zh, canonical_en)
);

CREATE TABLE IF NOT EXISTS standard_term_alias (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    term_id     INTEGER NOT NULL REFERENCES standard_term(id),
    alias       TEXT NOT NULL,
    language    TEXT NOT NULL CHECK (language IN ('zh','en')),
    alias_type  TEXT NOT NULL CHECK (alias_type IN ('abbr','synonym','inflection')),
    UNIQUE(term_id, alias)
);

CREATE INDEX IF NOT EXISTS ix_std_term_type ON standard_term(element_type);
CREATE INDEX IF NOT EXISTS ix_std_term_group ON standard_term(dm2_group);
CREATE INDEX IF NOT EXISTS ix_std_term_alias_lookup ON standard_term_alias(alias);

ALTER TABLE term ADD COLUMN element_type TEXT;
ALTER TABLE term ADD COLUMN standard_term_code TEXT;
ALTER TABLE term ADD COLUMN dm2_relation_code TEXT;

ALTER TABLE ontology_node ADD COLUMN element_type TEXT;
ALTER TABLE ontology_node ADD COLUMN standard_term_code TEXT;

ALTER TABLE instance ADD COLUMN element_type TEXT;

-- M9 能力扩展：译文管理 / 术语进入本体 / 术语抽取 / 全要素语义网
-- 幂等：所有对象 CREATE IF NOT EXISTS；ADD COLUMN 由应用层幂等包裹（见 migrate 004_1）

-- 1) 段落译文：文档管理内的文本翻译与译文管理（中英互译；证据锚点到段落）
CREATE TABLE IF NOT EXISTS translation (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档归属、浏览器文档对象，执行数据库结构或数据变更
    document_id     INTEGER NOT NULL REFERENCES document(id),
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER REFERENCES document_version(id),
    -- SQL：para_id         INTEGER REFERENCES paragraph(id),，执行数据库结构或数据变更
    para_id         INTEGER REFERENCES paragraph(id),
    -- SQL：source_lang     TEXT NOT NULL DEFAULT 'en' CHECK (source_lan，执行数据库结构或数据变更
    source_lang     TEXT NOT NULL DEFAULT 'en' CHECK (source_lang IN ('auto','zh','en')),
    -- SQL：target_lang     TEXT NOT NULL DEFAULT 'zh' CHECK (target_lan，执行数据库结构或数据变更
    target_lang     TEXT NOT NULL DEFAULT 'zh' CHECK (target_lang IN ('zh','en')),
    -- SQL：source_text     TEXT NOT NULL,，执行数据库结构或数据变更
    source_text     TEXT NOT NULL,
    -- SQL：translated_text TEXT NOT NULL,，执行数据库结构或数据变更
    translated_text TEXT NOT NULL,
    -- SQL：规则通道、大模型通道，执行数据库结构或数据变更
    method          TEXT NOT NULL DEFAULT 'rule' CHECK (method IN ('rule','llm','manual')),
    -- SQL：置信度，执行数据库结构或数据变更
    confidence      REAL,
    -- SQL：状态、草稿，执行数据库结构或数据变更
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved')),
    -- SQL：created_by      INTEGER,，执行数据库结构或数据变更
    created_by      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at      TEXT NOT NULL,
    -- SQL：版本归属，执行数据库结构或数据变更
    UNIQUE(version_id, para_id, target_lang)
);
-- CREATE INDEX：文档归属、译文，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_translation_doc ON translation(document_id, target_lang);
-- CREATE INDEX：译文，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_translation_para ON translation(para_id);

-- 2) 术语 → 领域本体：term 关联 ontology_node（L1 领域本体节点）
CREATE TABLE IF NOT EXISTS term_ontology_link (
    -- SQL：运行术语库，执行数据库结构或数据变更
    term_id         INTEGER NOT NULL REFERENCES term(id),
    -- SQL：本体节点锚点、本体节点表，执行数据库结构或数据变更
    ontology_node_id INTEGER NOT NULL REFERENCES ontology_node(id),
    -- SQL：link_type       TEXT NOT NULL DEFAULT 'realizes' CHECK (link，执行数据库结构或数据变更
    link_type       TEXT NOT NULL DEFAULT 'realizes' CHECK (link_type IN ('realizes','instance_of','related')),
    -- SQL：created_by      INTEGER,，执行数据库结构或数据变更
    created_by      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：本体节点锚点，执行数据库结构或数据变更
    PRIMARY KEY(term_id, ontology_node_id)
);

-- 3) 要素抽取 → 批量进术语：抽取结果到术语的采纳记录（审计追溯）
CREATE TABLE IF NOT EXISTS extraction_term_adoption (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：抽取候选结果表，执行数据库结构或数据变更
    result_id       INTEGER NOT NULL REFERENCES extraction_result(id),
    -- SQL：运行术语库，执行数据库结构或数据变更
    term_id         INTEGER NOT NULL REFERENCES term(id),
    -- SQL：adopted_by      INTEGER,，执行数据库结构或数据变更
    adopted_by      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：UNIQUE(result_id, term_id)，执行数据库结构或数据变更
    UNIQUE(result_id, term_id)
);

-- 4) 术语抽取任务：针对术语的定向抽取（区分通用要素抽取 job）
CREATE TABLE IF NOT EXISTS term_extraction_job (
    -- SQL：id              INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：文档归属、浏览器文档对象，执行数据库结构或数据变更
    document_id     INTEGER NOT NULL REFERENCES document(id),
    -- SQL：文档版本表、版本归属，执行数据库结构或数据变更
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    -- SQL：状态，执行数据库结构或数据变更
    status          TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running','done','failed')),
    -- SQL：term_count      INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    term_count      INTEGER NOT NULL DEFAULT 0,
    -- SQL：candidate_count INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    candidate_count INTEGER NOT NULL DEFAULT 0,
    -- SQL：instance_count  INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    instance_count  INTEGER NOT NULL DEFAULT 0,
    -- SQL：params_json     TEXT NOT NULL DEFAULT '{}',，执行数据库结构或数据变更
    params_json     TEXT NOT NULL DEFAULT '{}',
    -- SQL：created_by      INTEGER,，执行数据库结构或数据变更
    created_by      INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL,
    -- SQL：finished_at     TEXT，执行数据库结构或数据变更
    finished_at     TEXT
);

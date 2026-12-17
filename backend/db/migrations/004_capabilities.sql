-- M9 能力扩展：译文管理 / 术语进入本体 / 术语抽取 / 全要素语义网
-- 幂等：所有对象 CREATE IF NOT EXISTS；ADD COLUMN 由应用层幂等包裹（见 migrate 004_1）

-- 1) 段落译文：文档管理内的文本翻译与译文管理（中英互译；证据锚点到段落）
CREATE TABLE IF NOT EXISTS translation (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES document(id),
    version_id      INTEGER REFERENCES document_version(id),
    para_id         INTEGER REFERENCES paragraph(id),
    source_lang     TEXT NOT NULL DEFAULT 'en' CHECK (source_lang IN ('auto','zh','en')),
    target_lang     TEXT NOT NULL DEFAULT 'zh' CHECK (target_lang IN ('zh','en')),
    source_text     TEXT NOT NULL,
    translated_text TEXT NOT NULL,
    method          TEXT NOT NULL DEFAULT 'rule' CHECK (method IN ('rule','llm','manual')),
    confidence      REAL,
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved')),
    created_by      INTEGER,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE(version_id, para_id, target_lang)
);
CREATE INDEX IF NOT EXISTS idx_translation_doc ON translation(document_id, target_lang);
CREATE INDEX IF NOT EXISTS idx_translation_para ON translation(para_id);

-- 2) 术语 → 领域本体：term 关联 ontology_node（L1 领域本体节点）
CREATE TABLE IF NOT EXISTS term_ontology_link (
    term_id         INTEGER NOT NULL REFERENCES term(id),
    ontology_node_id INTEGER NOT NULL REFERENCES ontology_node(id),
    link_type       TEXT NOT NULL DEFAULT 'realizes' CHECK (link_type IN ('realizes','instance_of','related')),
    created_by      INTEGER,
    created_at      TEXT NOT NULL,
    PRIMARY KEY(term_id, ontology_node_id)
);

-- 3) 要素抽取 → 批量进术语：抽取结果到术语的采纳记录（审计追溯）
CREATE TABLE IF NOT EXISTS extraction_term_adoption (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id       INTEGER NOT NULL REFERENCES extraction_result(id),
    term_id         INTEGER NOT NULL REFERENCES term(id),
    adopted_by      INTEGER,
    created_at      TEXT NOT NULL,
    UNIQUE(result_id, term_id)
);

-- 4) 术语抽取任务：针对术语的定向抽取（区分通用要素抽取 job）
CREATE TABLE IF NOT EXISTS term_extraction_job (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES document(id),
    version_id      INTEGER NOT NULL REFERENCES document_version(id),
    status          TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running','done','failed')),
    term_count      INTEGER NOT NULL DEFAULT 0,
    candidate_count INTEGER NOT NULL DEFAULT 0,
    instance_count  INTEGER NOT NULL DEFAULT 0,
    params_json     TEXT NOT NULL DEFAULT '{}',
    created_by      INTEGER,
    created_at      TEXT NOT NULL,
    finished_at     TEXT
);

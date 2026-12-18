-- M12 领域本体：以 ADRP 1-03《The Army Universal Task List》任务清单为主干。
-- 基础本体 L0 冻结不变；任务作为 L1 领域本体节点，保留任务层级与七要素期望。

CREATE TABLE IF NOT EXISTS domain_ontology_task (
    task_code           TEXT PRIMARY KEY,
    parent_code         TEXT,
    level               INTEGER NOT NULL,
    title_zh            TEXT NOT NULL,
    title_en            TEXT NOT NULL,
    foundation_group    TEXT,
    semantic_roles_json TEXT NOT NULL DEFAULT '[]',
    source_doc          TEXT,
    source_page         INTEGER,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_domain_task_parent ON domain_ontology_task(parent_code);
CREATE INDEX IF NOT EXISTS ix_domain_task_level ON domain_ontology_task(level);

CREATE TABLE IF NOT EXISTS domain_task_element (
    task_code           TEXT NOT NULL,
    semantic_role       TEXT NOT NULL CHECK (semantic_role IN ('SR-01','SR-02','SR-03','SR-04','SR-05','SR-06','SR-07')),
    foundation_group    TEXT,
    foundation_node_id  INTEGER,
    expected            INTEGER NOT NULL DEFAULT 1,
    evidence_hint       TEXT,
    created_at          TEXT NOT NULL,
    PRIMARY KEY(task_code, semantic_role)
);

CREATE TABLE IF NOT EXISTS extraction_domain_check (
    result_id           INTEGER PRIMARY KEY,
    task_code           TEXT,
    expected_roles_json TEXT NOT NULL DEFAULT '[]',
    observed_roles_json TEXT NOT NULL DEFAULT '[]',
    missing_roles_json  TEXT NOT NULL DEFAULT '[]',
    coverage            REAL NOT NULL DEFAULT 0,
    conforms            INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_domain_check_task ON extraction_domain_check(task_code);

INSERT OR IGNORE INTO relation_contract(
    code, name_zh, name_en, category, is_official_dm2, impl_status,
    domain_group, range_group, definition, source_ref, version, created_at, updated_at, deleted_at
) VALUES
('TASK_SUBTASK', '任务分解', 'task subtask', 'DomainOntology', 0, 'implemented',
 'Task', 'Task', '上级任务与下级任务的层级关系', 'ADRP 1-03 AUL', '1.0', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, NULL),
('TASK_FOUNDATION', '任务映射基础本体', 'task foundation mapping', 'DomainOntology', 0, 'implemented',
 'Task', 'Foundation', '领域任务节点到冻结基础本体数据组的语义映射', 'ADRP 1-03 AUL + DM2', '1.0', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, NULL);

-- M12 领域本体：以 ADRP 1-03《The Army Universal Task List》任务清单为主干。
-- 基础本体 L0 冻结不变；任务作为 L1 领域本体节点，保留任务层级与七要素期望。

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS domain_ontology_task (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS domain_ontology_task (
    -- SQL：ART 任务码，执行数据库结构或数据变更
    task_code           TEXT PRIMARY KEY,
    -- SQL：parent_code         TEXT,，执行数据库结构或数据变更
    parent_code         TEXT,
    -- SQL：level               INTEGER NOT NULL,，执行数据库结构或数据变更
    level               INTEGER NOT NULL,
    -- SQL：title_zh            TEXT NOT NULL,，执行数据库结构或数据变更
    title_zh            TEXT NOT NULL,
    -- SQL：title_en            TEXT NOT NULL,，执行数据库结构或数据变更
    title_en            TEXT NOT NULL,
    -- SQL：foundation_group    TEXT,，执行数据库结构或数据变更
    foundation_group    TEXT,
    -- SQL：semantic_roles_json TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    semantic_roles_json TEXT NOT NULL DEFAULT '[]',
    -- SQL：source_doc          TEXT,，执行数据库结构或数据变更
    source_doc          TEXT,
    -- SQL：source_page         INTEGER,，执行数据库结构或数据变更
    source_page         INTEGER,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at          TEXT NOT NULL,
    -- SQL：更新时间，执行数据库结构或数据变更
    updated_at          TEXT NOT NULL
);
-- CREATE INDEX：CREATE INDEX IF NOT EXISTS ix_domain_task_parent ON domain_o，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_domain_task_parent ON domain_ontology_task(parent_code);
-- CREATE INDEX：CREATE INDEX IF NOT EXISTS ix_domain_task_level ON domain_on，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_domain_task_level ON domain_ontology_task(level);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS domain_task_element (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS domain_task_element (
    -- SQL：ART 任务码，执行数据库结构或数据变更
    task_code           TEXT NOT NULL,
    -- SQL：语义角色码，执行数据库结构或数据变更
    semantic_role       TEXT NOT NULL CHECK (semantic_role IN ('SR-01','SR-02','SR-03','SR-04','SR-05','SR-06','SR-07')),
    -- SQL：foundation_group    TEXT,，执行数据库结构或数据变更
    foundation_group    TEXT,
    -- SQL：foundation_node_id  INTEGER,，执行数据库结构或数据变更
    foundation_node_id  INTEGER,
    -- SQL：expected            INTEGER NOT NULL DEFAULT 1,，执行数据库结构或数据变更
    expected            INTEGER NOT NULL DEFAULT 1,
    -- SQL：evidence_hint       TEXT,，执行数据库结构或数据变更
    evidence_hint       TEXT,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at          TEXT NOT NULL,
    -- SQL：语义角色码、ART 任务码，执行数据库结构或数据变更
    PRIMARY KEY(task_code, semantic_role)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS extraction_domain_check (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS extraction_domain_check (
    -- SQL：result_id           INTEGER PRIMARY KEY,，执行数据库结构或数据变更
    result_id           INTEGER PRIMARY KEY,
    -- SQL：ART 任务码，执行数据库结构或数据变更
    task_code           TEXT,
    -- SQL：expected_roles_json TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    expected_roles_json TEXT NOT NULL DEFAULT '[]',
    -- SQL：observed_roles_json TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    observed_roles_json TEXT NOT NULL DEFAULT '[]',
    -- SQL：missing_roles_json  TEXT NOT NULL DEFAULT '[]',，执行数据库结构或数据变更
    missing_roles_json  TEXT NOT NULL DEFAULT '[]',
    -- SQL：coverage            REAL NOT NULL DEFAULT 0,，执行数据库结构或数据变更
    coverage            REAL NOT NULL DEFAULT 0,
    -- SQL：七要素合规校验，执行数据库结构或数据变更
    conforms            INTEGER NOT NULL DEFAULT 0,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at          TEXT NOT NULL
);
-- CREATE INDEX：ART 任务码，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_domain_check_task ON extraction_domain_check(task_code);

-- SQL：DM2 关系契约表，执行数据库结构或数据变更
INSERT OR IGNORE INTO relation_contract(
    -- SQL：是否 DM2 官方关系、实现状态、编码，执行数据库结构或数据变更
    code, name_zh, name_en, category, is_official_dm2, impl_status,
    -- SQL：软删除时间、创建时间、更新时间、权威定义、版本，执行数据库结构或数据变更
    domain_group, range_group, definition, source_ref, version, created_at, updated_at, deleted_at
-- SQL：) VALUES，执行数据库结构或数据变更
) VALUES
-- SQL：任务要素，执行数据库结构或数据变更
('TASK_SUBTASK', '任务分解', 'task subtask', 'DomainOntology', 0, 'implemented',
 -- SQL：'Task', 'Task', '上级任务与下级任务的层级关系', 'ADRP 1-03 AUL', '1.0', CU，执行数据库结构或数据变更
 'Task', 'Task', '上级任务与下级任务的层级关系', 'ADRP 1-03 AUL', '1.0', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, NULL),
-- SQL：任务要素，执行数据库结构或数据变更
('TASK_FOUNDATION', '任务映射基础本体', 'task foundation mapping', 'DomainOntology', 0, 'implemented',
 -- SQL：'Task', 'Foundation', '领域任务节点到冻结基础本体数据组的语义映射', 'ADRP 1-03 AU，执行数据库结构或数据变更
 'Task', 'Foundation', '领域任务节点到冻结基础本体数据组的语义映射', 'ADRP 1-03 AUL + DM2', '1.0', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, NULL);

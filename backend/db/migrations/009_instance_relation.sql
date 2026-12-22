-- 实例间语义关系（精准度底座：修复图谱稀疏）
-- 基于共现（同段落/同视图/同任务/同本体族）保守推断，来源可追溯、可幂等重建。
CREATE TABLE IF NOT EXISTS instance_relation (
    -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：关系起点，执行数据库结构或数据变更
    source_id INTEGER NOT NULL,
    -- SQL：关系终点，执行数据库结构或数据变更
    target_id INTEGER NOT NULL,
    -- SQL：relation_code TEXT NOT NULL,，执行数据库结构或数据变更
    relation_code TEXT NOT NULL,
    -- SQL：source_ref TEXT NOT NULL,，执行数据库结构或数据变更
    source_ref TEXT NOT NULL,
    -- SQL：置信度，执行数据库结构或数据变更
    confidence REAL NOT NULL DEFAULT 0.5,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at TEXT NOT NULL,
    -- SQL：关系起点、关系终点，执行数据库结构或数据变更
    UNIQUE(source_id, target_id, relation_code),
    -- SQL：关系起点、知识实例，执行数据库结构或数据变更
    FOREIGN KEY(source_id) REFERENCES instance(id) ON DELETE CASCADE,
    -- SQL：关系终点、知识实例，执行数据库结构或数据变更
    FOREIGN KEY(target_id) REFERENCES instance(id) ON DELETE CASCADE
);
-- CREATE INDEX：实例关系表、关系起点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_inst_rel_source ON instance_relation(source_id);
-- CREATE INDEX：实例关系表、关系终点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_inst_rel_target ON instance_relation(target_id);

-- 实例间语义关系（精准度底座：修复图谱稀疏）
-- 基于共现（同段落/同视图/同任务/同本体族）保守推断，来源可追溯、可幂等重建。
CREATE TABLE IF NOT EXISTS instance_relation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    target_id INTEGER NOT NULL,
    relation_code TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.5,
    created_at TEXT NOT NULL,
    UNIQUE(source_id, target_id, relation_code),
    FOREIGN KEY(source_id) REFERENCES instance(id) ON DELETE CASCADE,
    FOREIGN KEY(target_id) REFERENCES instance(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_inst_rel_source ON instance_relation(source_id);
CREATE INDEX IF NOT EXISTS idx_inst_rel_target ON instance_relation(target_id);

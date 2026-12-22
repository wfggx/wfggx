-- M27 文档之间的关系：分级 / 关联 / 替代 / 派生 / 影响 / 冲突
-- source=父级/前序/影响源，target=子级/后续/受影响对象。
CREATE TABLE IF NOT EXISTS document_relation (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：关系起点、浏览器文档对象，执行数据库结构或数据变更
  source_id INTEGER NOT NULL REFERENCES document(id),
  -- SQL：关系终点、浏览器文档对象，执行数据库结构或数据变更
  target_id INTEGER NOT NULL REFERENCES document(id),
  -- SQL：relation_type TEXT NOT NULL CHECK(relation_type IN，执行数据库结构或数据变更
  relation_type TEXT NOT NULL CHECK(relation_type IN
    -- SQL：冲突检测、影响分析，执行数据库结构或数据变更
    ('hierarchy','reference','supersedes','derived','impact','conflict')),
  -- SQL：note TEXT,，执行数据库结构或数据变更
  note TEXT,
  -- SQL：created_by INTEGER,，执行数据库结构或数据变更
  created_by INTEGER,
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：更新时间，执行数据库结构或数据变更
  updated_at TEXT NOT NULL,
  -- SQL：软删除时间，执行数据库结构或数据变更
  deleted_at TEXT,
  -- SQL：关系起点、关系终点，执行数据库结构或数据变更
  UNIQUE(source_id, target_id, relation_type)
);
-- CREATE INDEX：文档关系表、关系起点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_docrel_source ON document_relation(source_id);
-- CREATE INDEX：文档关系表、关系终点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_docrel_target ON document_relation(target_id);

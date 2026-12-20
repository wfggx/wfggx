-- M27 文档之间的关系：分级 / 关联 / 替代 / 派生 / 影响 / 冲突
-- source=父级/前序/影响源，target=子级/后续/受影响对象。
CREATE TABLE IF NOT EXISTS document_relation (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL REFERENCES document(id),
  target_id INTEGER NOT NULL REFERENCES document(id),
  relation_type TEXT NOT NULL CHECK(relation_type IN
    ('hierarchy','reference','supersedes','derived','impact','conflict')),
  note TEXT,
  created_by INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT,
  UNIQUE(source_id, target_id, relation_type)
);
CREATE INDEX IF NOT EXISTS idx_docrel_source ON document_relation(source_id);
CREATE INDEX IF NOT EXISTS idx_docrel_target ON document_relation(target_id);

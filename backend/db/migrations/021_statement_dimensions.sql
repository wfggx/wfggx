-- M42：规定级条令知识扩展维度 + 条目间语义关系
-- 五槽之上补齐真实使用所需的规范强度、极性、依据、时机、地域、对象、手段、约束例外、量化指标、指挥协同
ALTER TABLE doctrine_statement ADD COLUMN normative_strength TEXT;
ALTER TABLE doctrine_statement ADD COLUMN polarity TEXT;
ALTER TABLE doctrine_statement ADD COLUMN basis TEXT;
ALTER TABLE doctrine_statement ADD COLUMN timing TEXT;
ALTER TABLE doctrine_statement ADD COLUMN location TEXT;
ALTER TABLE doctrine_statement ADD COLUMN target TEXT;
ALTER TABLE doctrine_statement ADD COLUMN means TEXT;
ALTER TABLE doctrine_statement ADD COLUMN exceptions TEXT;
ALTER TABLE doctrine_statement ADD COLUMN measure TEXT;
ALTER TABLE doctrine_statement ADD COLUMN command TEXT;
ALTER TABLE doctrine_statement ADD COLUMN extended_json TEXT NOT NULL DEFAULT '{}';
CREATE INDEX IF NOT EXISTS idx_doctrine_statement_strength ON doctrine_statement(normative_strength, deleted_at);
CREATE INDEX IF NOT EXISTS idx_doctrine_statement_polarity ON doctrine_statement(polarity, deleted_at);
CREATE TABLE IF NOT EXISTS statement_relation (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL,
  target_id INTEGER NOT NULL,
  relation_code TEXT NOT NULL,
  source_ref TEXT NOT NULL,
  confidence REAL NOT NULL DEFAULT 0.7,
  created_at TEXT NOT NULL,
  UNIQUE(source_id, target_id, relation_code)
);
CREATE INDEX IF NOT EXISTS idx_statement_relation_src ON statement_relation(source_id);
CREATE INDEX IF NOT EXISTS idx_statement_relation_tgt ON statement_relation(target_id);

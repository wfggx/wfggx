-- M27 全要素整合后的重复/冲突候选池
CREATE TABLE IF NOT EXISTS instance_duplicate_candidate (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- 定义数据结构 TEXT：冲突检测
  type TEXT NOT NULL CHECK(type IN ('duplicate','conflict')),
  -- SQL：source_a INTEGER NOT NULL,，执行数据库结构或数据变更
  source_a INTEGER NOT NULL,
  -- SQL：source_b INTEGER NOT NULL,，执行数据库结构或数据变更
  source_b INTEGER NOT NULL,
  -- SQL：中文字段标签映射，执行数据库结构或数据变更
  label TEXT NOT NULL,
  -- SQL：similarity REAL NOT NULL DEFAULT 1,，执行数据库结构或数据变更
  similarity REAL NOT NULL DEFAULT 1,
  -- SQL：evidence_overlap INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
  evidence_overlap INTEGER NOT NULL DEFAULT 0,
  -- SQL：状态，执行数据库结构或数据变更
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','resolved','dismissed')),
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：decided_at TEXT,，执行数据库结构或数据变更
  decided_at TEXT,
  -- SQL：decided_by INTEGER,，执行数据库结构或数据变更
  decided_by INTEGER,
  -- SQL：UNIQUE(type, source_a, source_b)，执行数据库结构或数据变更
  UNIQUE(type, source_a, source_b)
);
-- CREATE INDEX：状态，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_idc_status ON instance_duplicate_candidate(status);

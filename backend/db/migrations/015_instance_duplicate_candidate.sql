-- M27 全要素整合后的重复/冲突候选池
CREATE TABLE IF NOT EXISTS instance_duplicate_candidate (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL CHECK(type IN ('duplicate','conflict')),
  source_a INTEGER NOT NULL,
  source_b INTEGER NOT NULL,
  label TEXT NOT NULL,
  similarity REAL NOT NULL DEFAULT 1,
  evidence_overlap INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','resolved','dismissed')),
  created_at TEXT NOT NULL,
  decided_at TEXT,
  decided_by INTEGER,
  UNIQUE(type, source_a, source_b)
);
CREATE INDEX IF NOT EXISTS idx_idc_status ON instance_duplicate_candidate(status);

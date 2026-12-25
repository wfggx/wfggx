-- M38：术语中文译名候选复核队列（Ollama/云模型译名不直接覆盖权威主名）
CREATE TABLE IF NOT EXISTS term_translation_candidate (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  term_code TEXT NOT NULL,
  canonical_en TEXT NOT NULL,
  candidate_zh TEXT NOT NULL,
  channel TEXT NOT NULL,
  model TEXT,
  confidence REAL DEFAULT 0.0,
  status TEXT DEFAULT 'draft',
  source_ref TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_ttc_status ON term_translation_candidate(status);
CREATE INDEX IF NOT EXISTS idx_ttc_code ON term_translation_candidate(term_code);

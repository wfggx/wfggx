-- M38：术语中文译名候选复核队列（Ollama/云模型译名不直接覆盖权威主名）
CREATE TABLE IF NOT EXISTS term_translation_candidate (  -- 译名候选复核队列表
  id INTEGER PRIMARY KEY AUTOINCREMENT,  -- 候选记录主键
  term_code TEXT NOT NULL,  -- 关联的标准术语编码
  canonical_en TEXT NOT NULL,  -- 权威英文标准名
  candidate_zh TEXT NOT NULL,  -- 模型给出的中文译名候选
  channel TEXT NOT NULL,  -- 真实翻译通道（ollama/cloud）
  model TEXT,  -- 实际使用的模型名称
  confidence REAL DEFAULT 0.0,  -- 模型置信度
  status TEXT DEFAULT 'draft',  -- 复核状态：draft/approved/rejected
  source_ref TEXT,  -- 可追溯来源锚点
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,  -- 候选生成时间
  reviewed_at TEXT  -- 人工复核时间
);
-- 按复核状态检索候选译名
CREATE INDEX IF NOT EXISTS idx_ttc_status ON term_translation_candidate(status);
-- 按术语编码检索候选译名
CREATE INDEX IF NOT EXISTS idx_ttc_code ON term_translation_candidate(term_code);

-- M42：规定级条令知识扩展维度 + 条目间语义关系
-- 五槽之上补齐真实使用所需的规范强度、极性、依据、时机、地域、对象、手段、约束例外、量化指标、指挥协同
-- 规范强度：强制/建议/允许/禁止/未明示
ALTER TABLE doctrine_statement ADD COLUMN normative_strength TEXT;
-- 极性：肯定/否定/中性
ALTER TABLE doctrine_statement ADD COLUMN polarity TEXT;
-- 依据：条令文号或上级规定
ALTER TABLE doctrine_statement ADD COLUMN basis TEXT;
-- 时机：执行时点与时序条件
ALTER TABLE doctrine_statement ADD COLUMN timing TEXT;
-- 地点：地域与位置约束
ALTER TABLE doctrine_statement ADD COLUMN location TEXT;
-- 对象：作用目标与适用对象
ALTER TABLE doctrine_statement ADD COLUMN target TEXT;
-- 手段：方式与装备方法
ALTER TABLE doctrine_statement ADD COLUMN means TEXT;
-- 例外：约束例外（避开 SQL 保留字 constraint）
ALTER TABLE doctrine_statement ADD COLUMN exceptions TEXT;
-- 量度：量化指标与阈值
ALTER TABLE doctrine_statement ADD COLUMN measure TEXT;
-- 指挥：指挥协同关系
ALTER TABLE doctrine_statement ADD COLUMN command TEXT;
-- 扩展槽原文锚点详情
ALTER TABLE doctrine_statement ADD COLUMN extended_json TEXT NOT NULL DEFAULT '{}';
-- 规范强度筛选索引
CREATE INDEX IF NOT EXISTS idx_doctrine_statement_strength ON doctrine_statement(normative_strength, deleted_at);
-- 极性筛选索引
CREATE INDEX IF NOT EXISTS idx_doctrine_statement_polarity ON doctrine_statement(polarity, deleted_at);
-- 规定级语义关系表（证据门控，可追溯）
CREATE TABLE IF NOT EXISTS statement_relation (
  -- 关系主键
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- 起点规定条目编号
  source_id INTEGER NOT NULL,
  -- 终点规定条目编号
  target_id INTEGER NOT NULL,
  -- 关系码：refines/related
  relation_code TEXT NOT NULL,
  -- 真实证据来源（文号/实例/包含依据）
  source_ref TEXT NOT NULL,
  -- 证据置信度
  confidence REAL NOT NULL DEFAULT 0.7,
  -- 创建时间
  created_at TEXT NOT NULL,
  -- 幂等去重约束
  UNIQUE(source_id, target_id, relation_code)
);
-- 起点检索索引
CREATE INDEX IF NOT EXISTS idx_statement_relation_src ON statement_relation(source_id);
-- 终点检索索引
CREATE INDEX IF NOT EXISTS idx_statement_relation_tgt ON statement_relation(target_id);

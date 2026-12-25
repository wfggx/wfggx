-- M41：条令知识条目层（规定级知识，五槽 + 原文证据锚点 + 实例/本体挂接）
-- 建表：每条记录对应一条可独立检索、可核验、可追溯的条令规定
CREATE TABLE IF NOT EXISTS doctrine_statement (
  id INTEGER PRIMARY KEY AUTOINCREMENT,  -- 条目主键
  document_id INTEGER NOT NULL,  -- 来源文档编号
  version_id INTEGER NOT NULL,  -- 来源文档版本编号
  dedup_hash TEXT NOT NULL,  -- 规定句归一化去重指纹
  statement_text TEXT NOT NULL,  -- 规定句原文（逐字，来自真实段落）
  subject TEXT,  -- 执行主体（装备/单位/指挥员，原文锚定）
  task TEXT,  -- 执行的任务或行动（原文锚定）
  rule TEXT,  -- 必须遵循的规则/约束/程序（原文锚定）
  condition TEXT,  -- 环境条件/时机/前提（原文锚定）
  effect TEXT,  -- 预期效果/目的（原文锚定）
  slots_json TEXT NOT NULL,  -- 五槽详情：原文值、字符区间、关联实例与本体
  evidence_json TEXT NOT NULL,  -- 证据锚点：段落编号、页码、字符区间、原文引文
  instance_ids_json TEXT NOT NULL,  -- 关联知识实例编号集合
  ontology_node_ids_json TEXT NOT NULL,  -- 关联本体节点编号集合
  doc_no TEXT,  -- 条令文号
  document_title TEXT,  -- 条令标题
  page_no INTEGER,  -- 起始页码
  paragraph_id INTEGER,  -- 起始段落编号
  grade TEXT NOT NULL DEFAULT 'C',  -- 质量分级：A 五槽较全 / B 三槽 / C 两槽
  confidence REAL NOT NULL DEFAULT 0.5,  -- 规则锚定置信度
  status TEXT NOT NULL DEFAULT 'auto',  -- 状态：auto/confirmed/edited/disabled
  source_channel TEXT NOT NULL DEFAULT 'rule_anchor',  -- 真实抽取通道
  created_at TEXT NOT NULL,  -- 创建时间
  updated_at TEXT NOT NULL,  -- 更新时间
  deleted_at TEXT  -- 软删时间
);
-- 按去重指纹建立唯一索引，保证幂等重建
CREATE UNIQUE INDEX IF NOT EXISTS idx_doctrine_statement_hash ON doctrine_statement(dedup_hash);
-- 按文档检索条目
CREATE INDEX IF NOT EXISTS idx_doctrine_statement_doc ON doctrine_statement(document_id, deleted_at);
-- 按质量等级与状态筛选
CREATE INDEX IF NOT EXISTS idx_doctrine_statement_grade ON doctrine_statement(grade, status);

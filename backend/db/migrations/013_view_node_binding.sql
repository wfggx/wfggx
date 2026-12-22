-- M25 视图编辑 = 实例数据编辑：节点→知识库对象绑定映射
-- 有主键节点（i<N>/i:<N>/o:<N>/t:<N>/task:<CODE>）由 id 直接解析，无需绑定；
-- 无主键节点（row:/col:/n/manual:/cell: 等）通过本表绑定到真实实例/本体/术语，
-- 绑定后其名称/详细属性编辑即可回写到知识库数据本体。
CREATE TABLE IF NOT EXISTS view_node_binding (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：DoDAF 视图码，执行数据库结构或数据变更
  view_code TEXT NOT NULL,
  -- SQL：node_id TEXT NOT NULL,，执行数据库结构或数据变更
  node_id TEXT NOT NULL,
  -- SQL：知识实例、运行术语库，执行数据库结构或数据变更
  object_type TEXT NOT NULL CHECK(object_type IN ('instance','ontology','term')),
  -- SQL：object_id INTEGER NOT NULL,，执行数据库结构或数据变更
  object_id INTEGER NOT NULL,
  -- SQL：object_label TEXT,，执行数据库结构或数据变更
  object_label TEXT,
  -- SQL：created_by INTEGER,，执行数据库结构或数据变更
  created_by INTEGER,
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：更新时间，执行数据库结构或数据变更
  updated_at TEXT NOT NULL,
  -- SQL：DoDAF 视图码，执行数据库结构或数据变更
  UNIQUE(view_code, node_id)
);
-- CREATE INDEX：CREATE INDEX IF NOT EXISTS idx_vnb_object ON view_node_bindi，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_vnb_object ON view_node_binding(object_type, object_id);

-- 实例关系的人工修订层：视图/语义网手工增删的关系回写到这里（标注 manual），
-- 与抽取源 instance_relation 分离，不覆盖抽取数据，但同属知识库实例数据。
CREATE TABLE IF NOT EXISTS instance_relation_edit (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：DoDAF 视图码，执行数据库结构或数据变更
  view_code TEXT NOT NULL,
  -- SQL：关系起点，执行数据库结构或数据变更
  source_id INTEGER NOT NULL,
  -- SQL：关系终点，执行数据库结构或数据变更
  target_id INTEGER NOT NULL,
  -- SQL：relation_code TEXT NOT NULL,，执行数据库结构或数据变更
  relation_code TEXT NOT NULL,
  -- SQL：deleted INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
  deleted INTEGER NOT NULL DEFAULT 0,
  -- SQL：created_by INTEGER,，执行数据库结构或数据变更
  created_by INTEGER,
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：DoDAF 视图码、关系起点、关系终点，执行数据库结构或数据变更
  UNIQUE(view_code, source_id, target_id, relation_code)
);
-- CREATE INDEX：关系起点、关系终点，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_ire_pair ON instance_relation_edit(source_id, target_id);

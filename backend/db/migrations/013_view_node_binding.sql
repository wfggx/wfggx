-- M25 视图编辑 = 实例数据编辑：节点→知识库对象绑定映射
-- 有主键节点（i<N>/i:<N>/o:<N>/t:<N>/task:<CODE>）由 id 直接解析，无需绑定；
-- 无主键节点（row:/col:/n/manual:/cell: 等）通过本表绑定到真实实例/本体/术语，
-- 绑定后其名称/详细属性编辑即可回写到知识库数据本体。
CREATE TABLE IF NOT EXISTS view_node_binding (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  view_code TEXT NOT NULL,
  node_id TEXT NOT NULL,
  object_type TEXT NOT NULL CHECK(object_type IN ('instance','ontology','term')),
  object_id INTEGER NOT NULL,
  object_label TEXT,
  created_by INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(view_code, node_id)
);
CREATE INDEX IF NOT EXISTS idx_vnb_object ON view_node_binding(object_type, object_id);

-- 实例关系的人工修订层：视图/语义网手工增删的关系回写到这里（标注 manual），
-- 与抽取源 instance_relation 分离，不覆盖抽取数据，但同属知识库实例数据。
CREATE TABLE IF NOT EXISTS instance_relation_edit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  view_code TEXT NOT NULL,
  source_id INTEGER NOT NULL,
  target_id INTEGER NOT NULL,
  relation_code TEXT NOT NULL,
  deleted INTEGER NOT NULL DEFAULT 0,
  created_by INTEGER,
  created_at TEXT NOT NULL,
  UNIQUE(view_code, source_id, target_id, relation_code)
);
CREATE INDEX IF NOT EXISTS idx_ire_pair ON instance_relation_edit(source_id, target_id);

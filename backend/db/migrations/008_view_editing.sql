-- M15 视图人工编辑：节点位置/标签覆盖 + 手工关系边
-- 设计口径：不改写投影源数据，只保存人工修订层，投影时叠加。

CREATE TABLE IF NOT EXISTS view_node_edit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  view_code TEXT NOT NULL,
  node_id TEXT NOT NULL,
  label TEXT,
  kind TEXT,
  group_name TEXT,
  x REAL NOT NULL,
  y REAL NOT NULL,
  deleted INTEGER NOT NULL DEFAULT 0,
  updated_by INTEGER,
  updated_at TEXT NOT NULL,
  UNIQUE(view_code, node_id)
);

CREATE TABLE IF NOT EXISTS view_edge_edit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  view_code TEXT NOT NULL,
  source TEXT NOT NULL,
  target TEXT NOT NULL,
  relation TEXT NOT NULL DEFAULT 'manual',
  deleted INTEGER NOT NULL DEFAULT 0,
  created_by INTEGER,
  created_at TEXT NOT NULL,
  UNIQUE(view_code, source, target, relation)
);

CREATE INDEX IF NOT EXISTS idx_view_node_edit_code ON view_node_edit(view_code);
CREATE INDEX IF NOT EXISTS idx_view_edge_edit_code ON view_edge_edit(view_code);

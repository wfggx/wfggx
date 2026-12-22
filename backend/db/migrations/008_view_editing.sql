-- M15 视图人工编辑：节点位置/标签覆盖 + 手工关系边
-- 设计口径：不改写投影源数据，只保存人工修订层，投影时叠加。

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS view_node_edit (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS view_node_edit (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：DoDAF 视图码，执行数据库结构或数据变更
  view_code TEXT NOT NULL,
  -- SQL：node_id TEXT NOT NULL,，执行数据库结构或数据变更
  node_id TEXT NOT NULL,
  -- SQL：中文字段标签映射，执行数据库结构或数据变更
  label TEXT,
  -- SQL：kind TEXT,，执行数据库结构或数据变更
  kind TEXT,
  -- SQL：group_name TEXT,，执行数据库结构或数据变更
  group_name TEXT,
  -- SQL：x REAL NOT NULL,，执行数据库结构或数据变更
  x REAL NOT NULL,
  -- SQL：y REAL NOT NULL,，执行数据库结构或数据变更
  y REAL NOT NULL,
  -- SQL：deleted INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
  deleted INTEGER NOT NULL DEFAULT 0,
  -- SQL：updated_by INTEGER,，执行数据库结构或数据变更
  updated_by INTEGER,
  -- SQL：更新时间，执行数据库结构或数据变更
  updated_at TEXT NOT NULL,
  -- SQL：DoDAF 视图码，执行数据库结构或数据变更
  UNIQUE(view_code, node_id)
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS view_edge_edit (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS view_edge_edit (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：DoDAF 视图码，执行数据库结构或数据变更
  view_code TEXT NOT NULL,
  -- SQL：source TEXT NOT NULL,，执行数据库结构或数据变更
  source TEXT NOT NULL,
  -- SQL：target TEXT NOT NULL,，执行数据库结构或数据变更
  target TEXT NOT NULL,
  -- SQL：关系，执行数据库结构或数据变更
  relation TEXT NOT NULL DEFAULT 'manual',
  -- SQL：deleted INTEGER NOT NULL DEFAULT 0,，执行数据库结构或数据变更
  deleted INTEGER NOT NULL DEFAULT 0,
  -- SQL：created_by INTEGER,，执行数据库结构或数据变更
  created_by INTEGER,
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：DoDAF 视图码、关系，执行数据库结构或数据变更
  UNIQUE(view_code, source, target, relation)
);

-- CREATE INDEX：DoDAF 视图码，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_view_node_edit_code ON view_node_edit(view_code);
-- CREATE INDEX：DoDAF 视图码，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_view_edge_edit_code ON view_edge_edit(view_code);

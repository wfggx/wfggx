-- M21 可编辑节点灵活组件：节点尺寸/分组颜色持久化（视图修订层语义网复用）
ALTER TABLE view_node_edit ADD COLUMN size REAL;
ALTER TABLE view_node_edit ADD COLUMN color TEXT;

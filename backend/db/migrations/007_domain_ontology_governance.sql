-- M14 领域本体治理：中文主名称 + 术语确认状态 + L1 冻结
-- 设计口径：面向用户的领域本体稳定只读；英文仅作为详情字段。

-- ALTER TABLE：英文标签、运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN label_en TEXT;
-- ALTER TABLE：运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN workflow_status TEXT NOT NULL DEFAULT 'confirmed';
-- ALTER TABLE：运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN confirmed_by INTEGER;
-- ALTER TABLE：运行术语库，执行数据库结构或数据变更
ALTER TABLE term ADD COLUMN confirmed_at TEXT;

-- ALTER TABLE：知识实例、英文标签，执行数据库结构或数据变更
ALTER TABLE instance ADD COLUMN label_en TEXT;

-- 旧英文术语：英文名移入详情字段，中文别名提升为主名称
UPDATE term SET label_en = canonical
-- SQL：英文标签，执行数据库结构或数据变更
WHERE label_en IS NULL AND canonical NOT GLOB '*[一-龥]*';

-- UPDATE ：运行术语库，执行数据库结构或数据变更
UPDATE term SET canonical = (
    -- SELECT ：术语别称表、中文字段标签映射，执行数据库结构或数据变更
    SELECT a.label FROM term_alt_label a
    -- SQL：中文字段标签映射、运行术语库，执行数据库结构或数据变更
    WHERE a.term_id = term.id AND a.label GLOB '*[一-龥]*'
    -- SQL：ORDER BY CASE a.label_type WHEN 'synonym' THEN 0 ELSE 1 END,，执行数据库结构或数据变更
    ORDER BY CASE a.label_type WHEN 'synonym' THEN 0 ELSE 1 END, a.id
    -- SQL：LIMIT 1，执行数据库结构或数据变更
    LIMIT 1
)
-- SQL：WHERE canonical NOT GLOB '*[一-龥]*'，执行数据库结构或数据变更
WHERE canonical NOT GLOB '*[一-龥]*'
  -- SQL：术语别称表，执行数据库结构或数据变更
  AND EXISTS (SELECT 1 FROM term_alt_label a
              -- SQL：中文字段标签映射、运行术语库，执行数据库结构或数据变更
              WHERE a.term_id = term.id AND a.label GLOB '*[一-龥]*');

-- UPDATE ：运行术语库，执行数据库结构或数据变更
UPDATE term SET language = 'zh'
-- SQL：WHERE canonical GLOB '*[一-龥]*' AND language <> 'zh';，执行数据库结构或数据变更
WHERE canonical GLOB '*[一-龥]*' AND language <> 'zh';

-- 已有 L1 本体节点：同步中文主名称与英文详情，并冻结
UPDATE ontology_node SET label_en = COALESCE(label_en, label_zh)
-- SQL：中文标签、本体层级，执行数据库结构或数据变更
WHERE layer = 'L1' AND label_zh NOT GLOB '*[一-龥]*';

-- UPDATE ：本体节点表、中文标签，执行数据库结构或数据变更
UPDATE ontology_node SET label_zh = COALESCE((
    -- SELECT ：术语与本体节点关联表，执行数据库结构或数据变更
    SELECT t.canonical FROM term_ontology_link l
    -- SQL：运行术语库，执行数据库结构或数据变更
    JOIN term t ON t.id = l.term_id
    -- SQL：本体节点锚点、本体节点表，执行数据库结构或数据变更
    WHERE l.ontology_node_id = ontology_node.id AND t.canonical GLOB '*[一-龥]*'
    -- SQL：LIMIT 1，执行数据库结构或数据变更
    LIMIT 1
-- SQL：中文标签，执行数据库结构或数据变更
), label_zh)
-- SQL：本体层级，执行数据库结构或数据变更
WHERE layer = 'L1';

-- UPDATE ：本体节点表、冻结不可编辑、本体层级，执行数据库结构或数据变更
UPDATE ontology_node SET frozen = 1 WHERE layer = 'L1';

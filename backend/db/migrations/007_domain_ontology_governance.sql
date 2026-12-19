-- M14 领域本体治理：中文主名称 + 术语确认状态 + L1 冻结
-- 设计口径：面向用户的领域本体稳定只读；英文仅作为详情字段。

ALTER TABLE term ADD COLUMN label_en TEXT;
ALTER TABLE term ADD COLUMN workflow_status TEXT NOT NULL DEFAULT 'confirmed';
ALTER TABLE term ADD COLUMN confirmed_by INTEGER;
ALTER TABLE term ADD COLUMN confirmed_at TEXT;

ALTER TABLE instance ADD COLUMN label_en TEXT;

-- 旧英文术语：英文名移入详情字段，中文别名提升为主名称
UPDATE term SET label_en = canonical
WHERE label_en IS NULL AND canonical NOT GLOB '*[一-龥]*';

UPDATE term SET canonical = (
    SELECT a.label FROM term_alt_label a
    WHERE a.term_id = term.id AND a.label GLOB '*[一-龥]*'
    ORDER BY CASE a.label_type WHEN 'synonym' THEN 0 ELSE 1 END, a.id
    LIMIT 1
)
WHERE canonical NOT GLOB '*[一-龥]*'
  AND EXISTS (SELECT 1 FROM term_alt_label a
              WHERE a.term_id = term.id AND a.label GLOB '*[一-龥]*');

UPDATE term SET language = 'zh'
WHERE canonical GLOB '*[一-龥]*' AND language <> 'zh';

-- 已有 L1 本体节点：同步中文主名称与英文详情，并冻结
UPDATE ontology_node SET label_en = COALESCE(label_en, label_zh)
WHERE layer = 'L1' AND label_zh NOT GLOB '*[一-龥]*';

UPDATE ontology_node SET label_zh = COALESCE((
    SELECT t.canonical FROM term_ontology_link l
    JOIN term t ON t.id = l.term_id
    WHERE l.ontology_node_id = ontology_node.id AND t.canonical GLOB '*[一-龥]*'
    LIMIT 1
), label_zh)
WHERE layer = 'L1';

UPDATE ontology_node SET frozen = 1 WHERE layer = 'L1';

-- M27 实例详细属性补齐：定义/说明回写字段
-- 视图/矩阵节点编辑的 definition 需要落到实例数据本体，而非只停留在投影修订层。
ALTER TABLE instance ADD COLUMN definition TEXT;

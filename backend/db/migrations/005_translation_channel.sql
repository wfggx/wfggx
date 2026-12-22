-- 迁移005：译文记录实际生成通道与降级轨迹（cloud/ollama/rule）
-- 支持三级降级链的可观测性：用户可见某段译文由哪一级通道产出、从哪级降级而来。
-- 幂等由 schema_migrations 版本号保证；SQLite 通过 PRAGMA 检查避免重复加列。

-- 实际生成通道（method 仍表示 rule/llm/manual 的粗分类）
ALTER TABLE translation ADD COLUMN channel TEXT NOT NULL DEFAULT 'rule';

-- 降级轨迹（JSON 数组，如 ["cloud","ollama"] 表示二者失败后落到 rule）
ALTER TABLE translation ADD COLUMN degraded_from TEXT NOT NULL DEFAULT '[]';

-- 生成所用模型名（rule=builtin-dict；ollama=qwen2.5；cloud=具体模型）
ALTER TABLE translation ADD COLUMN model TEXT;

-- CREATE INDEX：译文，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_translation_channel ON translation(channel);

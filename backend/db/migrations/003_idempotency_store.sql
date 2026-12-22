-- 幂等键存储（灌数段 1-8 通用断点续跑/防重复）
CREATE TABLE IF NOT EXISTS idempotency_store (
    -- SQL：幂等键，执行数据库结构或数据变更
    idempotency_key TEXT PRIMARY KEY,
    -- SQL：result_json     TEXT NOT NULL,，执行数据库结构或数据变更
    result_json     TEXT NOT NULL,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at      TEXT NOT NULL
);

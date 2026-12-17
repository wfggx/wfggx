-- 幂等键存储（灌数段 1-8 通用断点续跑/防重复）
CREATE TABLE IF NOT EXISTS idempotency_store (
    idempotency_key TEXT PRIMARY KEY,
    result_json     TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

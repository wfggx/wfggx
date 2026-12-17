-- 刷新令牌表（服务端只存哈希，不存原文）
-- 对应第一篇 §认证策略：JWT 短访问令牌 + 服务端刷新令牌
CREATE TABLE IF NOT EXISTS refresh_token (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    token_hash  TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    revoked_at  TEXT
);
CREATE INDEX IF NOT EXISTS ix_refresh_user ON refresh_token(user_id);

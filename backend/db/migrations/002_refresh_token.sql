-- 刷新令牌表（服务端只存哈希，不存原文）
-- 对应第一篇 §认证策略：JWT 短访问令牌 + 服务端刷新令牌
CREATE TABLE IF NOT EXISTS refresh_token (
    -- SQL：id          INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- SQL：操作人标识，执行数据库结构或数据变更
    user_id     INTEGER NOT NULL REFERENCES users(id),
    -- SQL：token_hash  TEXT NOT NULL UNIQUE,，执行数据库结构或数据变更
    token_hash  TEXT NOT NULL UNIQUE,
    -- SQL：创建时间，执行数据库结构或数据变更
    created_at  TEXT NOT NULL,
    -- SQL：expires_at  TEXT NOT NULL,，执行数据库结构或数据变更
    expires_at  TEXT NOT NULL,
    -- SQL：revoked_at  TEXT，执行数据库结构或数据变更
    revoked_at  TEXT
);
-- CREATE INDEX：操作人标识，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS ix_refresh_user ON refresh_token(user_id);

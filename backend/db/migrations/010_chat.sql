-- M19 对话助手：会话与消息持久化
CREATE TABLE IF NOT EXISTS chat_session (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：操作人标识，执行数据库结构或数据变更
  user_id INTEGER NOT NULL,
  -- SQL：标题，执行数据库结构或数据变更
  title TEXT NOT NULL,
  -- SQL：context_json TEXT,，执行数据库结构或数据变更
  context_json TEXT,
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：更新时间，执行数据库结构或数据变更
  updated_at TEXT NOT NULL
);

-- CREATE TABLE：CREATE TABLE IF NOT EXISTS chat_message (，执行数据库结构或数据变更
CREATE TABLE IF NOT EXISTS chat_message (
  -- SQL：id INTEGER PRIMARY KEY AUTOINCREMENT,，执行数据库结构或数据变更
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  -- SQL：session_id INTEGER NOT NULL,，执行数据库结构或数据变更
  session_id INTEGER NOT NULL,
  -- SQL：角色，执行数据库结构或数据变更
  role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
  -- SQL：content TEXT NOT NULL,，执行数据库结构或数据变更
  content TEXT NOT NULL,
  -- SQL：intent TEXT,，执行数据库结构或数据变更
  intent TEXT,
  -- SQL：tool_calls_json TEXT,，执行数据库结构或数据变更
  tool_calls_json TEXT,
  -- SQL：citations_json TEXT,，执行数据库结构或数据变更
  citations_json TEXT,
  -- SQL：创建时间，执行数据库结构或数据变更
  created_at TEXT NOT NULL,
  -- SQL：FOREIGN KEY(session_id) REFERENCES chat_session(id) ON DELET，执行数据库结构或数据变更
  FOREIGN KEY(session_id) REFERENCES chat_session(id) ON DELETE CASCADE
);

-- CREATE INDEX：更新时间、操作人标识，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_chat_session_user ON chat_session(user_id, updated_at DESC);
-- CREATE INDEX：CREATE INDEX IF NOT EXISTS idx_chat_message_session ON chat_，执行数据库结构或数据变更
CREATE INDEX IF NOT EXISTS idx_chat_message_session ON chat_message(session_id, id);

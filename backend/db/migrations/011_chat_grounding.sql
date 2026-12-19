-- M20 对话助手事实保真：消息级逐句证据锚点
ALTER TABLE chat_message ADD COLUMN evidence_json TEXT;

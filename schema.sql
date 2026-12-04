-- 可选的对话记录表。只有设置 TEXTRPG_DSN 时才会写入。
-- IP 默认存 NULL；要记录来源 IP，再设置 TEXTRPG_STORE_IP=1。
CREATE TABLE IF NOT EXISTS conversations (
    id BIGSERIAL PRIMARY KEY,
    ip TEXT,
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    response TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS conversations_created_at_idx
    ON conversations (created_at);

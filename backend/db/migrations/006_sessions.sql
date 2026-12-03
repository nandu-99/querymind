CREATE TABLE chat.sessions (
    id uuid PRIMARY KEY,
    expires_at timestamptz NOT NULL
);

ALTER TABLE chat.conversations ADD COLUMN session_id uuid REFERENCES chat.sessions (id);
CREATE INDEX conversations_session_recent_idx ON chat.conversations (session_id, updated_at DESC, id);
GRANT SELECT, INSERT ON chat.sessions TO querymind_chat;

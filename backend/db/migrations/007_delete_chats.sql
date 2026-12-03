ALTER TABLE chat.conversations ADD COLUMN deleted_at timestamptz;

GRANT DELETE ON chat.turn_events TO querymind_chat;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'querymind_chat') THEN
        CREATE ROLE querymind_chat LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;
END
$$;

CREATE SCHEMA chat;

CREATE TABLE chat.conversations (
    id uuid PRIMARY KEY,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp()
);

CREATE TABLE chat.turns (
    id uuid PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES chat.conversations (id),
    idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 128),
    question text NOT NULL CHECK (length(question) BETWEEN 1 AND 4000),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'completed', 'clarification', 'failed')),
    event_sequence integer NOT NULL DEFAULT 0 CHECK (event_sequence >= 0),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    lease_until timestamptz,
    UNIQUE (conversation_id, idempotency_key),
    CHECK ((status = 'running') = (lease_until IS NOT NULL))
);

CREATE TABLE chat.turn_events (
    turn_id uuid NOT NULL REFERENCES chat.turns (id),
    sequence integer NOT NULL CHECK (sequence > 0),
    kind text NOT NULL,
    data jsonb NOT NULL CHECK (jsonb_typeof(data) = 'object'),
    PRIMARY KEY (turn_id, sequence)
);

CREATE INDEX conversations_recent_idx ON chat.conversations (updated_at DESC, id);
CREATE INDEX turns_conversation_idx ON chat.turns (conversation_id, created_at, id);
CREATE INDEX turns_queue_idx ON chat.turns (created_at, id) WHERE status = 'queued';
CREATE INDEX turns_lease_idx ON chat.turns (lease_until) WHERE status = 'running';

GRANT USAGE ON SCHEMA chat TO querymind_chat;
GRANT SELECT, INSERT, UPDATE ON chat.conversations, chat.turns TO querymind_chat;
GRANT SELECT, INSERT ON chat.turn_events TO querymind_chat;

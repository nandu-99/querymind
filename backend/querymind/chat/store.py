from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ..workflow import TurnEvent

TERMINAL_EVENTS = {
    "answer_ready": "completed", "chart_ready": "completed", "clarification": "clarification", "error": "failed",
}
TERMINAL_STATUSES = frozenset(TERMINAL_EVENTS.values())


class IdempotencyConflict(ValueError):
    pass


class GuestLimitReached(Exception):
    pass


@dataclass(frozen=True)
class ChatSession:
    id: UUID
    is_owner: bool

    def scope(self) -> tuple[UUID, bool]:
        return self.id, self.is_owner


@dataclass(frozen=True)
class EventBatch:
    status: str
    last_sequence: int
    events: list[dict]


class ChatStore:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def connect(self):
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5)

    def check_connection(self) -> None:
        with self.connect() as connection:
            row = connection.execute("""
                SELECT current_user AS role, EXISTS (
                    SELECT FROM information_schema.columns
                    WHERE table_schema = 'chat' AND table_name = 'conversations' AND column_name = 'deleted_at'
                ) AS deletion_ready
                """).fetchone()
        if row["role"] != "querymind_chat" or not row["deletion_ready"]:
            raise RuntimeError("Configure the querymind_chat connection and install migrations through 007_delete_chats.sql.")

    def create_session(self, lifetime_seconds: int) -> UUID:
        session_id = uuid4()
        with self.connect() as connection:
            connection.execute("""
                INSERT INTO chat.sessions (id, expires_at)
                VALUES (%s, statement_timestamp() + %s * INTERVAL '1 second')
                """, (session_id, lifetime_seconds))
        return session_id

    def active_session(self, session_id: UUID) -> bool:
        with self.connect() as connection:
            return connection.execute("""
                SELECT 1 FROM chat.sessions WHERE id = %s AND expires_at > statement_timestamp()
                """, (session_id,)).fetchone() is not None

    def create_conversation(self, session: ChatSession) -> dict:
        with self.connect() as connection:
            return connection.execute("""
                INSERT INTO chat.conversations (id, title, session_id) VALUES (%s, 'New chat', %s)
                RETURNING id, title, created_at, updated_at
                """, (uuid4(), session.id)).fetchone()

    def list_conversations(self, limit: int, session: ChatSession) -> list[dict]:
        with self.connect() as connection:
            return connection.execute("""
                SELECT id, title, created_at, updated_at FROM chat.conversations
                WHERE deleted_at IS NULL AND (session_id = %s OR (%s AND session_id IS NULL))
                ORDER BY updated_at DESC, id LIMIT %s
                """, (*session.scope(), limit)).fetchall()

    def get_conversation(self, conversation_id: UUID, session: ChatSession) -> dict | None:
        with self.connect() as connection:
            return connection.execute("""
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       COALESCE((
                           SELECT jsonb_agg(
                               jsonb_build_object('id', t.id, 'question', t.question, 'status', t.status,
                                                  'created_at', t.created_at, 'events', history.events)
                               ORDER BY t.created_at, t.id
                           )
                           FROM chat.turns AS t
                           CROSS JOIN LATERAL (
                               SELECT COALESCE(jsonb_agg(jsonb_build_object('sequence', e.sequence, 'kind', e.kind,
                                                                          'data', e.data)
                                                        ORDER BY e.sequence), '[]'::jsonb) AS events
                               FROM chat.turn_events AS e WHERE e.turn_id = t.id
                           ) AS history
                           WHERE t.conversation_id = c.id
                       ), '[]'::jsonb) AS turns
                FROM chat.conversations AS c
                WHERE c.id = %s AND c.deleted_at IS NULL AND (c.session_id = %s OR (%s AND c.session_id IS NULL))
                """, (conversation_id, *session.scope())).fetchone()

    def delete_conversation(self, conversation_id: UUID, session: ChatSession) -> bool:
        with self.connect() as connection:
            conversation = connection.execute("""
                SELECT deleted_at FROM chat.conversations
                WHERE id = %s AND (session_id = %s OR (%s AND session_id IS NULL)) FOR UPDATE
                """, (conversation_id, *session.scope())).fetchone()
            if conversation is None:
                return False
            if conversation["deleted_at"] is not None:
                return True

            connection.execute("""
                UPDATE chat.conversations SET deleted_at = statement_timestamp(), title = 'Deleted chat'
                WHERE id = %s
                """, (conversation_id,))
            # Keep turn timestamps for the guest quota while removing the conversation content.
            connection.execute("""
                UPDATE chat.turns SET question = 'Deleted', status = 'failed', lease_until = NULL, event_sequence = 0
                WHERE conversation_id = %s
                """, (conversation_id,))
            connection.execute("""
                DELETE FROM chat.turn_events AS e USING chat.turns AS t
                WHERE e.turn_id = t.id AND t.conversation_id = %s
                """, (conversation_id,))
            return True

    def submit_turn(
        self, conversation_id: UUID, question: str, key: str, session: ChatSession, guest_turn_limit: int,
    ) -> tuple[UUID, bool] | None:
        with self.connect() as connection:
            conversation = connection.execute("""
                SELECT id FROM chat.conversations
                WHERE id = %s AND deleted_at IS NULL AND (session_id = %s OR (%s AND session_id IS NULL)) FOR UPDATE
                """, (conversation_id, *session.scope())).fetchone()
            if conversation is None:
                return None

            existing = connection.execute("""
                SELECT id, question FROM chat.turns WHERE conversation_id = %s AND idempotency_key = %s
                """, (conversation_id, key)).fetchone()
            if existing is not None:
                if existing["question"] != question:
                    raise IdempotencyConflict("This idempotency key already belongs to a different question.")
                return existing["id"], False

            if not session.is_owner:
                # Serialize admissions across conversations in the same guest session.
                connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (str(session.id),))
                usage = connection.execute("""
                    SELECT count(*) AS turns
                    FROM chat.conversations AS c JOIN chat.turns AS t ON t.conversation_id = c.id
                    WHERE c.session_id = %s AND t.created_at > statement_timestamp() - INTERVAL '24 hours'
                    """, (session.id,)).fetchone()
                if usage["turns"] >= guest_turn_limit:
                    raise GuestLimitReached

            turn_id = uuid4()
            connection.execute("""
                INSERT INTO chat.turns (id, conversation_id, question, idempotency_key) VALUES (%s, %s, %s, %s)
                """, (turn_id, conversation_id, question, key))
            title = " ".join(question.split())
            if len(title) > 80:
                title = title[:79].rstrip() + "…"
            connection.execute("""
                UPDATE chat.conversations
                SET title = CASE WHEN title = 'New chat' AND NOT EXISTS (
                        SELECT 1 FROM chat.turns WHERE conversation_id = %s AND id <> %s
                    ) THEN %s ELSE title END,
                    updated_at = statement_timestamp()
                WHERE id = %s
                """, (conversation_id, turn_id, title, conversation_id))
            return turn_id, True

    def claim_next_turn(self) -> dict | None:
        with self.connect() as connection:
            connection.execute("""
                WITH expired AS (
                    UPDATE chat.turns
                    SET status = 'failed', lease_until = NULL, event_sequence = event_sequence + 1
                    WHERE status = 'running' AND lease_until <= statement_timestamp()
                    RETURNING id, event_sequence
                )
                INSERT INTO chat.turn_events (turn_id, sequence, kind, data)
                SELECT id, event_sequence, 'error',
                       jsonb_build_object('message', 'Processing stopped. Submit a new message to try again.')
                FROM expired
                """)
            return connection.execute("""
                WITH candidate AS (
                    SELECT id FROM chat.turns WHERE status = 'queued'
                    ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
                )
                UPDATE chat.turns AS t
                SET status = 'running', lease_until = statement_timestamp() + INTERVAL '2 minutes'
                FROM candidate WHERE t.id = candidate.id
                RETURNING t.id, t.question
                """).fetchone()

    def append_event(self, turn_id: UUID, event: TurnEvent) -> bool:
        status = TERMINAL_EVENTS.get(event.kind, "running")
        with self.connect() as connection:
            row = connection.execute("""
                UPDATE chat.turns
                SET status = %s, event_sequence = event_sequence + 1,
                    lease_until = CASE WHEN %s = 'running' THEN lease_until END
                WHERE id = %s AND status = 'running' AND lease_until > clock_timestamp()
                RETURNING event_sequence
                """, (status, status, turn_id)).fetchone()
            if row is None:
                return False
            connection.execute("""
                INSERT INTO chat.turn_events (turn_id, sequence, kind, data) VALUES (%s, %s, %s, %s)
                """, (turn_id, row["event_sequence"], event.kind, Jsonb(event.data)))
            return True

    def previous_analytics(self, turn_id: UUID, *, result_only: bool = False) -> dict | None:
        kinds = ["answer_ready"] if result_only else ["answer_ready", "clarification"]
        with self.connect() as connection:
            return connection.execute("""
                SELECT t.question, e.data->'result' AS result,
                       e.data->>'performance_question' AS performance_question,
                       e.data->'return_investigation' AS return_investigation
                FROM chat.turns AS current
                JOIN chat.turns AS t ON t.conversation_id = current.conversation_id
                    AND (t.created_at, t.id) < (current.created_at, current.id)
                JOIN chat.turn_events AS e ON e.turn_id = t.id AND e.kind = ANY(%s)
                WHERE current.id = %s
                ORDER BY t.created_at DESC, t.id DESC, e.sequence DESC LIMIT 1
                """, (kinds, turn_id)).fetchone()

    def read_events(self, turn_id: UUID, after: int, session: ChatSession) -> EventBatch | None:
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT t.status, t.event_sequence, e.sequence, e.kind, e.data
                FROM chat.turns AS t
                JOIN chat.conversations AS c ON c.id = t.conversation_id
                LEFT JOIN chat.turn_events AS e ON e.turn_id = t.id AND e.sequence > %s
                WHERE t.id = %s AND c.deleted_at IS NULL AND (c.session_id = %s OR (%s AND c.session_id IS NULL))
                ORDER BY e.sequence
                LIMIT 64
                """, (after, turn_id, *session.scope())).fetchall()
        if not rows:
            return None
        return EventBatch(
            rows[0]["status"], rows[0]["event_sequence"],
            [{field: row[field] for field in ("sequence", "kind", "data")} for row in rows if row["sequence"] is not None],
        )

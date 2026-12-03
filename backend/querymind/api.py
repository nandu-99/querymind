import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints

from .business_definitions import business_definitions_router
from .chat.store import TERMINAL_STATUSES, ChatStore, EventBatch, IdempotencyConflict
from .chat.worker import run_worker
from .data_preview import data_preview_router
from .database import PostgresExecutor
from .metric_tool import MetricDefinitionTool
from .model import GroqQueryModel
from .schema import schema_router
from .workflow import QueryWorkflow


class SubmitTurn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class AcceptedTurn(BaseModel):
    turn_id: UUID
    events_url: str


def create_app() -> FastAPI:
    settings = ("QUERYMIND_CHAT_DATABASE_URL", "QUERYMIND_DATABASE_URL", "GROQ_API_KEY")
    missing = [name for name in settings if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Set {', '.join(missing)} before starting the chat API.")
    model = GroqQueryModel(os.environ["GROQ_API_KEY"], os.getenv("QUERYMIND_MODEL", "openai/gpt-oss-20b"))
    reader_dsn = os.environ["QUERYMIND_DATABASE_URL"]
    executor = PostgresExecutor(reader_dsn)
    store = ChatStore(os.environ["QUERYMIND_CHAT_DATABASE_URL"])
    workflow = QueryWorkflow(model, executor, executor.load_catalog, metric_tool=MetricDefinitionTool(model, store))
    app = build_app(store, workflow)
    app.include_router(schema_router(reader_dsn))
    app.include_router(data_preview_router(reader_dsn))
    return app


def build_app(store: ChatStore, workflow: QueryWorkflow) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await asyncio.to_thread(store.check_connection)
        stopping = asyncio.Event()
        worker = asyncio.create_task(run_worker(store, workflow, stopping))
        try:
            yield
        finally:
            stopping.set()
            await worker

    app = FastAPI(title="QueryMind", lifespan=lifespan)
    app.include_router(business_definitions_router(store))

    @app.post("/api/chats", status_code=201)
    def create_chat() -> dict:
        return store.create_conversation()

    @app.get("/api/chats")
    def list_chats(
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> list[dict]:
        return store.list_conversations(limit)

    @app.get("/api/chats/{chat_id}")
    def get_chat(chat_id: UUID) -> dict:
        chat = store.get_conversation(chat_id)
        if chat is None:
            raise HTTPException(status_code=404, detail="Chat not found.")
        return chat

    @app.post("/api/chats/{chat_id}/turns", status_code=202)
    def submit_turn(
        chat_id: UUID,
        body: SubmitTurn,
        response: Response,
        key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[!-~]{1,128}$")],
    ) -> AcceptedTurn:
        if "\x00" in body.question:
            raise HTTPException(status_code=422, detail="A question cannot contain a null character.")
        try:
            submitted = store.submit_turn(chat_id, body.question, key)
        except IdempotencyConflict as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        if submitted is None:
            raise HTTPException(status_code=404, detail="Chat not found.")
        turn_id, created = submitted
        if not created:
            response.status_code = 200
        return AcceptedTurn(turn_id=turn_id, events_url=f"/api/turns/{turn_id}/events")

    @app.get(
        "/api/turns/{turn_id}/events",
        response_class=StreamingResponse,
        responses={200: {"content": {"text/event-stream": {}}}, 204: {"description": "Turn already fully replayed."}},
    )
    async def stream_turn(
        turn_id: UUID,
        last_event_id: Annotated[str | None, Header(pattern=r"^[0-9]{1,10}$")] = None,
        after: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    ) -> Response:
        cursor = after if last_event_id is None else int(last_event_id)
        if cursor > 2_147_483_647:
            raise HTTPException(status_code=400, detail="Event cursor is out of range.")
        batch = await asyncio.to_thread(store.read_events, turn_id, cursor)
        if batch is None:
            raise HTTPException(status_code=404, detail="Turn not found.")
        if cursor > batch.last_sequence:
            raise HTTPException(status_code=400, detail="Event cursor is ahead of the turn.")
        if batch.status in TERMINAL_STATUSES and cursor == batch.last_sequence:
            return Response(status_code=204, headers={"Cache-Control": "private, no-store"})
        return StreamingResponse(
            event_stream(store, turn_id, cursor, batch),
            media_type="text/event-stream",
            headers={"Cache-Control": "private, no-store", "X-Accel-Buffering": "no"},
        )

    return app


async def event_stream(
    store: ChatStore, turn_id: UUID, cursor: int, batch: EventBatch,
) -> AsyncIterator[str]:
    next_ping = monotonic() + 15
    while True:
        for event in batch.events:
            cursor = event["sequence"]
            payload = json.dumps(event["data"], ensure_ascii=False, separators=(",", ":"))
            yield f"id: {cursor}\nevent: {event['kind']}\ndata: {payload}\n\n"
            next_ping = monotonic() + 15

        if batch.status in TERMINAL_STATUSES and cursor == batch.last_sequence:
            return
        if cursor == batch.last_sequence:
            if monotonic() >= next_ping:
                yield ": keep-alive\n\n"
                next_ping = monotonic() + 15
            await asyncio.sleep(0.25)
        updated = await asyncio.to_thread(store.read_events, turn_id, cursor)
        if updated is None:
            return
        batch = updated

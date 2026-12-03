import asyncio
import logging
from uuid import UUID

import psycopg

from ..performance import TurnPerformance, capture_performance
from ..workflow import QueryWorkflow, TurnEvent
from .store import TERMINAL_EVENTS, ChatStore

logger = logging.getLogger(__name__)


def with_performance(event: TurnEvent, performance: TurnPerformance) -> TurnEvent:
    return TurnEvent(event.kind, {**event.data, "performance": performance.snapshot()})


def process_one_turn(store: ChatStore, workflow: QueryWorkflow) -> bool:
    turn = store.claim_next_turn()
    if turn is None:
        return False
    turn_id: UUID = turn["id"]
    with capture_performance() as performance:
        try:
            for event in workflow.run(turn["question"]):
                terminal = event.kind in TERMINAL_EVENTS
                if terminal:
                    event = with_performance(event, performance)
                if not store.append_event(turn_id, event) or terminal:
                    return True
        except psycopg.Error:
            raise
        except Exception:
            logger.exception("Chat workflow failed for turn %s", turn_id)
        event = TurnEvent("error", {"message": "Query processing stopped unexpectedly."})
        store.append_event(turn_id, with_performance(event, performance))
    return True


async def run_worker(store: ChatStore, workflow: QueryWorkflow, stopping: asyncio.Event) -> None:
    while not stopping.is_set():
        try:
            if await asyncio.to_thread(process_one_turn, store, workflow):
                continue
        except psycopg.Error:
            logger.warning("Chat worker could not access PostgreSQL.", exc_info=True)
            await asyncio.sleep(1)
        await asyncio.sleep(0.25)

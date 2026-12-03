from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic
from typing import Literal

Phase = Literal["glossary_lookup", "sql_generation", "analytics_database"]


@dataclass
class TurnPerformance:
    started_at: float = field(default_factory=monotonic)
    phase_seconds: dict[Phase, float] = field(default_factory=dict)
    model_requests: int = 0
    analytics_queries: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def snapshot(self) -> dict:
        return {
            "turn_ms": round((monotonic() - self.started_at) * 1000, 3),
            "glossary_lookup_ms": round(self.phase_seconds.get("glossary_lookup", 0) * 1000, 3),
            "sql_generation_ms": round(self.phase_seconds.get("sql_generation", 0) * 1000, 3),
            "analytics_database_ms": round(self.phase_seconds.get("analytics_database", 0) * 1000, 3),
            "model_requests": self.model_requests,
            "analytics_queries": self.analytics_queries,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
        }


active_turn: ContextVar[TurnPerformance | None] = ContextVar("turn_performance", default=None)


@contextmanager
def capture_performance() -> Iterator[TurnPerformance]:
    performance = TurnPerformance()
    token = active_turn.set(performance)
    try:
        yield performance
    finally:
        active_turn.reset(token)


@contextmanager
def measure_phase(phase: Phase) -> Iterator[None]:
    performance = active_turn.get()
    if performance is None:
        yield
        return
    if phase == "analytics_database":
        performance.analytics_queries += 1
    start = monotonic()
    try:
        yield
    finally:
        performance.phase_seconds[phase] = performance.phase_seconds.get(phase, 0) + monotonic() - start


def record_model_request() -> None:
    if performance := active_turn.get():
        performance.model_requests += 1


def record_model_tokens(usage: object) -> None:
    if (performance := active_turn.get()) is None or not isinstance(usage, dict):
        return
    prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if isinstance(prompt, int) and not isinstance(prompt, bool) and prompt > 0:
        performance.prompt_tokens += prompt
    if isinstance(completion, int) and not isinstance(completion, bool) and completion > 0:
        performance.completion_tokens += completion

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from time import monotonic
from typing import Protocol

from .catalog import CatalogSnapshot, retrieve_context
from .database import QueryExecutionError, QueryResult
from .model import ModelError, QueryModel
from .performance import measure_phase
from .sql_policy import RejectedSQL, RepairableSQL, validate_sql
from .sql_semantics import semantic_issue


class QueryExecutor(Protocol):
    def execute(self, validated_sql: str) -> QueryResult: ...


@dataclass(frozen=True)
class TurnEvent:
    kind: str
    data: dict[str, object]


def model_failure(error: ModelError | QueryExecutionError) -> TurnEvent:
    data: dict[str, object] = {"message": str(error)}
    if isinstance(error, ModelError):
        data["source"] = "groq"
        if error.status_code is not None:
            data["status_code"] = error.status_code
    return TurnEvent("error", data)


class QueryWorkflow:
    def __init__(
        self, model: QueryModel, executor: QueryExecutor, load_catalog: Callable[[], CatalogSnapshot] | None = None,
    ):
        self.model = model
        self.executor = executor
        self.load_catalog = load_catalog

    def run(self, question: str) -> Iterator[TurnEvent]:
        question = question.strip()
        if not question or len(question) > 4_000:
            yield TurnEvent("error", {"message": "Enter a question of 1 to 4,000 characters."})
            return

        try:
            catalog = self.load_catalog() if self.load_catalog is not None else None
        except QueryExecutionError as error:
            yield model_failure(error)
            return

        context = retrieve_context(question, catalog=catalog)
        feedback = None
        for attempt in (1, 2):
            try:
                with measure_phase("sql_generation"):
                    plan = self.model.plan(question=question, context=context, feedback=feedback)
            except ModelError as error:
                yield model_failure(error)
                return
            if plan.clarification:
                yield TurnEvent("clarification", {"message": plan.clarification})
                return

            yield TurnEvent("sql_generated", {"sql": plan.sql, "attempt": attempt})
            yield TurnEvent("validating", {"attempt": attempt})
            try:
                sql = validate_sql(plan.sql)
                if issue := semantic_issue(sql, question):
                    raise RepairableSQL(issue)
                yield TurnEvent("running", {"attempt": attempt})
                started_at = monotonic()
                result = self.executor.execute(sql)
            except (RepairableSQL, QueryExecutionError) as error:
                hint = str(error) if isinstance(error, RepairableSQL) else error.repair_hint
                if attempt == 2 or not hint:
                    yield TurnEvent("error", {"message": str(error)})
                    return
                feedback = f"Correct this SQL error: {hint}\nPrevious SQL:\n{plan.sql}"
                yield TurnEvent("repairing", {"attempt": attempt, "message": str(error)})
            except RejectedSQL as error:
                yield TurnEvent("error", {"message": str(error)})
                return
            else:
                data = {
                    "answer": summarize(result),
                    "result": asdict(result),
                    "duration_ms": round((monotonic() - started_at) * 1000),
                }
                yield TurnEvent("answer_ready", data)
                return


def summarize(result: QueryResult) -> str:
    count = len(result.rows)
    if count == 0:
        return "No rows matched the query."
    if count > 5 or result.truncated:
        qualifier = "first " if result.truncated else ""
        return f"The table shows the {qualifier}{count} result rows."

    labels = [column.replace("_inr", "").replace("_", " ") for column in result.columns]
    lines = []
    for row in result.rows:
        fields = [f"{label}: {'no value' if value is None else value}" + (
            " INR" if value is not None and column.endswith("_inr") else ""
        ) for label, column, value in zip(labels, result.columns, row)]
        lines.append(", ".join(fields))
    return ". ".join(lines) + "."

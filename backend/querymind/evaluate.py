import argparse
import json
import os
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import monotonic

from .database import PostgresExecutor, QueryExecutionError, Scalar
from .model import GroqQueryModel
from .sql_policy import RejectedSQL, validate_sql
from .workflow import QueryWorkflow

BACKEND = Path(__file__).resolve().parents[1]
SUITE = BACKEND / "evaluation" / "marketplace_smoke.json"
REFERENCE = BACKEND / "db" / "reference"


@dataclass
class Case:
    id: str
    question: str
    reference: str | None = None
    numeric_columns: list[int] = field(default_factory=list)
    rows: list[list[Scalar]] = field(default_factory=list)
    expected_event: str = "answer_ready"

    def matches(self, rows: Sequence[Sequence[Scalar]], column_count: int) -> bool:
        if len(rows) != len(self.rows) or (self.rows and column_count != len(self.rows[0])):
            return False
        try:
            return self._row_counts(rows) == self._row_counts(self.rows)
        except (InvalidOperation, ValueError):
            return False

    def _row_counts(self, rows: Sequence[Sequence[Scalar]]) -> Counter:
        return Counter(
            tuple(
                Decimal(str(value)) if index in self.numeric_columns and value is not None else value
                for index, value in enumerate(row)
            )
            for row in rows
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the seeded marketplace and score QueryMind's result rows.")
    parser.add_argument("--reference-only", action="store_true", help="Verify answers with reference SQL. Skip Groq.")
    args = parser.parse_args()
    dsn = os.getenv("QUERYMIND_DATABASE_URL")
    key = os.getenv("GROQ_API_KEY")
    if not dsn or (not args.reference_only and not key):
        parser.error("Set QUERYMIND_DATABASE_URL and, for live evaluation, GROQ_API_KEY.")

    cases = [Case(**entry) for entry in json.loads(SUITE.read_text())]
    executor = PostgresExecutor(dsn)
    verified = 0
    for case in cases:
        if case.reference is None:
            continue
        try:
            sql = validate_sql((REFERENCE / case.reference).read_text())
            result = executor.execute(sql)
        except (RejectedSQL, QueryExecutionError) as error:
            print(f"Reference failed for {case.id} ({error})", flush=True)
            return 1
        if result.truncated or not case.matches(result.rows, len(result.columns)):
            print(f"Reference mismatch for {case.id}. Expected {case.rows!r}, got {result.rows!r}.", flush=True)
            return 1
        verified += 1
    print(f"Verified {verified} reference queries against the seeded database.", flush=True)
    if args.reference_only:
        return 0

    model_name = os.getenv("QUERYMIND_MODEL", "openai/gpt-oss-20b")
    model = GroqQueryModel(key, model_name)
    workflow = QueryWorkflow(model, executor, executor.load_catalog)
    print(f"Model {model_name}", flush=True)
    correct = Counter()
    totals = Counter()
    for case in cases:
        started = monotonic()
        events = list(workflow.run(case.question))
        terminal = events[-1]
        result = terminal.data.get("result")
        passed = terminal.kind == case.expected_event
        if passed and case.expected_event == "answer_ready":
            passed = result is not None and not result["truncated"] and case.matches(result["rows"], len(result["columns"]))
        totals[case.expected_event] += 1
        correct[case.expected_event] += passed
        elapsed_ms = round((monotonic() - started) * 1000)
        repairs = sum(event.kind == "repairing" for event in events)
        print(f"{'PASS' if passed else 'FAIL'} {case.id} ({elapsed_ms} ms, {repairs} repairs)", flush=True)
        if not passed:
            print(f"  Expected {case.expected_event}: {case.rows!r}", flush=True)
            print(f"  Received {terminal.kind}: {result['rows']!r}" if result
                  else f"  Received {terminal.kind}: {terminal.data.get('message', '')}", flush=True)

    print(f"SQL results {correct['answer_ready']}/{totals['answer_ready']}. "
          f"Clarifications {correct['clarification']}/{totals['clarification']}.", flush=True)
    return int(correct != totals)


if __name__ == "__main__":
    raise SystemExit(main())

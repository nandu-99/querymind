import argparse
import hashlib
import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from time import monotonic, sleep

import psycopg
from psycopg.conninfo import make_conninfo

from .benchmark_report import write_report
from .business_definitions import list_business_definitions
from .chat.store import ChatStore
from .database import PostgresExecutor
from .metric_tool import MetricDefinitionTool
from .model import GroqQueryModel, ModelError, ModelRateLimit, QueryPlan
from .schema import MarketplaceSchema, read_schema
from .sql_policy import validate_sql
from .workflow import QueryWorkflow

EVALUATION = Path(__file__).resolve().parents[1] / "evaluation"
VARIANTS = ("schema_only", "querymind")
SNAPSHOTS = ("1729", "2718")
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?")


class BenchmarkPaused(RuntimeError):
    pass


@dataclass(frozen=True)
class BenchmarkCase:
    id: str
    group: str
    question: str
    previous_question: str | None = None
    expected_event: str = "answer_ready"
    pending_performance_question: str | None = None


def schema_only_context(schema: MarketplaceSchema) -> str:
    tables = []
    for table in schema.tables:
        columns = ", ".join(f"{column.name} {column.data_type}" for column in table.columns)
        keys = ", ".join(table.primary_key)
        tables.append(f"{schema.name}.{table.name}({columns}); PK ({keys})")
    for relationship in schema.relationships:
        source = ", ".join(column.source for column in relationship.columns)
        target = ", ".join(column.target for column in relationship.columns)
        tables.append(f"FK {relationship.source_table}({source}) -> {relationship.target_table}({target})")
    return "\n".join(tables)


def matching_rows(actual: dict, expected: dict) -> bool:
    def normalize(value):
        if isinstance(value, bool):
            return ("boolean", value)
        if value is not None and NUMBER.fullmatch(str(value)):
            return Decimal(str(value))
        return value

    def counts(rows):
        return Counter(tuple(normalize(value) for value in row) for row in rows)

    return (not actual["truncated"] and len(actual["columns"]) == len(expected["columns"])
            and counts(actual["rows"]) == counts(expected["rows"]))


class SharedPlans:
    def __init__(self, provider: GroqQueryModel, context_override: str | None):
        self.provider = provider
        self.context_override = context_override
        self.cache: dict[tuple[str, str, str | None], tuple[QueryPlan, float]] = {}
        self.tool_cache: dict[str, tuple[dict, float]] = {}
        self.actual_seconds = 0.0
        self.attributed_seconds = 0.0
        self.provider_error = False
        self.rate_limits = 0

    def plan(self, *, question: str, context: str, feedback: str | None = None) -> QueryPlan:
        context = self.context_override if self.context_override is not None else context
        return self.request(self.cache, (question, context, feedback), "SQL planner",
                            lambda: self.provider.plan(question=question, context=context, feedback=feedback))

    def complete(self, body: dict) -> dict:
        return self.request(self.tool_cache, json.dumps(body, sort_keys=True), "metric lookup",
                            lambda: self.provider.complete(body))

    def request(self, cache, key, stage, call):
        request_started = monotonic()
        try:
            if key not in cache:
                cache[key] = self.fetch(stage, call)
            response, elapsed = cache[key]
            self.attributed_seconds += elapsed
            return response
        except ModelError:
            self.provider_error = True
            raise
        finally:
            self.actual_seconds += monotonic() - request_started

    def fetch(self, stage, call):
        for attempt in range(8):
            started = monotonic()
            try:
                return call(), monotonic() - started
            except ModelRateLimit as error:
                self.rate_limits += 1
                print(f"  Groq HTTP 429 during {stage}. Retry after {error.retry_after:.1f}s.", flush=True)
                if error.retry_after > 120 or attempt == 7:
                    raise BenchmarkPaused("Groq quota is unavailable. Rerun with the same output path to resume.") from error
                sleep(error.retry_after + 0.3)
            except ModelError as error:
                print(f"  Groq {error.status_code or 'error'} during {stage}. {error}", flush=True)
                if error.status_code in {401, 403}:
                    raise BenchmarkPaused(str(error)) from error
                raise
        raise BenchmarkPaused("Groq retries exhausted.")

    def usage(self) -> dict:
        usage = {
            "requests": len(self.cache),
            "prompt_tokens": sum(plan.prompt_tokens for plan, _ in self.cache.values()),
            "completion_tokens": sum(plan.completion_tokens for plan, _ in self.cache.values()),
            "rate_limits": self.rate_limits,
        }
        if self.tool_cache:
            tool_usage = Counter()
            for payload, _ in self.tool_cache.values():
                for key in ("prompt_tokens", "completion_tokens"):
                    tool_usage[key] += int((payload.get("usage") or {}).get(key) or 0)
            usage["requests"] += len(self.tool_cache)
            usage["tool_requests"] = len(self.tool_cache)
            for key, value in tool_usage.items():
                usage[key] += value
                usage[f"tool_{key}"] = value
        return usage


def evaluate_variant(case, expected, provider, override, executors, glossary: ChatStore | None = None):
    adapter = SharedPlans(provider, override)
    metric_tool = MetricDefinitionTool(adapter, glossary) if glossary is not None and override is None else None
    runs = {}
    for snapshot, executor in executors.items():
        adapter.actual_seconds = adapter.attributed_seconds = 0.0
        adapter.provider_error = False
        workflow = QueryWorkflow(adapter, executor, executor.load_catalog if override is None else None,
                                 metric_tool=metric_tool)
        started = monotonic()
        events = list(workflow.run(case.question, previous_question=case.previous_question,
                                   pending_performance_question=case.pending_performance_question))
        elapsed = max(0, monotonic() - started - adapter.actual_seconds + adapter.attributed_seconds)
        terminal = events[-1]
        result = terminal.data.get("result")
        if adapter.provider_error or terminal.data.get("source") == "groq":
            outcome = "provider_error"
        elif terminal.kind != case.expected_event:
            outcome = terminal.kind
            if terminal.kind == "answer_ready":
                outcome = "unexpected_sql"
        elif case.expected_event == "clarification" or (result is not None and matching_rows(result, expected[snapshot])):
            outcome = "correct"
        else:
            outcome = "wrong_rows"
        runs[snapshot] = {
            "outcome": outcome, "terminal": terminal.kind, "turn_ms": round(elapsed * 1000),
            "database_ms": terminal.data.get("duration_ms"),
            "repairs": sum(event.kind == "repairing" for event in events),
            "sql": [event.data["sql"] for event in events if event.kind == "sql_generated"],
            "actual": result if result is not None else terminal.data.get("message"),
            "metric": next((event.data for event in events if event.kind == "metric_selected"), None),
        }
    return {"usage": adapter.usage(), "snapshots": runs}


def read_suite(suite: str = "benchmark"):
    manifest = (EVALUATION / f"{suite}_cases.json").read_text()
    sql_source = (EVALUATION / f"{suite}_reference.sql").read_text()
    cases = [BenchmarkCase(**record) for record in json.loads(manifest)]
    sections = re.split(r"^-- case: ([a-z0-9_]+)\s*$", sql_source, flags=re.MULTILINE)[1:]
    reference = dict(zip(sections[::2], sections[1::2], strict=True))
    ids = {case.id for case in cases}
    if len(ids) != len(cases) or set(reference) != {case.id for case in cases if case.expected_event == "answer_ready"}:
        raise ValueError("Benchmark references and case IDs do not match.")
    signature = hashlib.sha256(f"{manifest}\0{sql_source}".encode()).hexdigest()
    return cases, reference, signature


def reference_results(executors, references):
    expected = {case_id: {} for case_id in references}
    for case_id, reference in references.items():
        sql = validate_sql(reference.strip())
        for snapshot, executor in executors.items():
            rows = executor.execute(sql)
            if rows.truncated:
                raise ValueError(f"Reference {case_id} exceeded the result cap on snapshot {snapshot}.")
            expected[case_id][snapshot] = {"columns": rows.columns, "rows": rows.rows, "truncated": rows.truncated}
    return expected


def checkpoint(path: Path, result: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    temporary.replace(path)


def load_checkpoint(path: Path, metadata: dict, expected: dict) -> dict:
    result = json.loads(path.read_text())
    saved_metadata = result["metadata"].copy()
    current_metadata = metadata.copy()
    saved_digest = saved_metadata.pop("expected_sha256")
    current_digest = current_metadata.pop("expected_sha256")
    same_references = saved_digest == current_digest or all(
        matching_rows(result["expected"][case_id][seed], rows)
        for case_id, snapshots in expected.items()
        for seed, rows in snapshots.items()
    )
    if saved_metadata != current_metadata or not same_references:
        raise ValueError("The report belongs to a different suite, model, or set of results. Use a new output path.")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare QueryMind and schema-only SQL generation on two snapshots.")
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--reasoning-effort", choices=("low", "medium", "high"), default="low")
    parser.add_argument("--suite", choices=("benchmark", "reliability", "on_time"), default="benchmark",
                        help="Run the original 60 questions or the fresh reliability questions.")
    parser.add_argument("--variant", choices=VARIANTS, help="Run a single variant. Omit to compare both.")
    parser.add_argument("--with-glossary", action="store_true", help="Use the chat glossary and native metric tool.")
    parser.add_argument("--output", type=Path, default=EVALUATION / "runs" / "benchmark.json")
    args = parser.parse_args()
    variants = (args.variant,) if args.variant else VARIANTS
    dsn = os.getenv("QUERYMIND_DATABASE_URL")
    key = os.getenv("GROQ_API_KEY")
    if not dsn or (not args.reference_only and not key):
        parser.error("Set QUERYMIND_DATABASE_URL and, for a live run, GROQ_API_KEY.")
    try:
        cases, references, signature = read_suite(args.suite)
        dsns = {seed: os.getenv(f"QUERYMIND_SNAPSHOT_{seed}_URL")
                or make_conninfo(dsn, dbname=f"querymind_snapshot_{seed}") for seed in SNAPSHOTS}
        schemas = {seed: read_schema(url) for seed, url in dsns.items()}
        schema_text = schema_only_context(schemas[SNAPSHOTS[0]])
        if any(schema_only_context(schema) != schema_text for schema in schemas.values()):
            raise ValueError("Use snapshots with matching database schemas.")
        executors = {seed: PostgresExecutor(url) for seed, url in dsns.items()}
        expected = reference_results(executors, references)
    except (psycopg.Error, ValueError, RuntimeError) as error:
        parser.exit(1, f"Reference verification failed: {error}\n")
    print(f"Executed {len(references)} reference queries on each of {len(executors)} snapshots.", flush=True)
    if args.reference_only:
        return 0

    model = os.getenv("QUERYMIND_MODEL", "openai/gpt-oss-20b")
    provider = GroqQueryModel(key, model, reasoning_effort=args.reasoning_effort)
    metadata = {
        "model": model, "reasoning_effort": args.reasoning_effort, "suite_sha256": signature,
        "expected_sha256": hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest(),
        "snapshots": SNAPSHOTS, "total_cases": len(cases),
    }
    if args.variant:
        metadata["variants"] = variants
    glossary = None
    if args.with_glossary:
        chat_dsn = os.getenv("QUERYMIND_CHAT_DATABASE_URL")
        if not chat_dsn or "querymind" not in variants:
            parser.error("The glossary requires QUERYMIND_CHAT_DATABASE_URL and the QueryMind variant.")
        glossary = ChatStore(chat_dsn)
        try:
            metadata["glossary_sha256"] = glossary_signature(glossary)
        except psycopg.Error:
            parser.exit(1, "QueryMind glossary API dependency failed. Check the chat connection and migration 005.\n")
    metadata = json.loads(json.dumps(metadata))
    result = {"metadata": metadata, "expected": expected, "runs": {}}
    if args.output.exists():
        try:
            result = load_checkpoint(args.output, metadata, expected)
        except (KeyError, ValueError) as error:
            parser.error(str(error))
    try:
        for index, case in enumerate(cases, start=1):
            case_results = result["runs"].setdefault(case.id, {})
            order = variants if index % 2 else variants[::-1]
            for variant in order:
                if variant in case_results:
                    continue
                override = schema_text if variant == "schema_only" else None
                outcomes = evaluate_variant(case, expected.get(case.id, {}), provider, override, executors, glossary)
                if glossary is not None and glossary_signature(glossary) != metadata["glossary_sha256"]:
                    raise BenchmarkPaused("The glossary changed during the run. Use a new output path for the new version.")
                case_results[variant] = outcomes
                checkpoint(args.output, result)
                summary = ", ".join(f"{seed} {run['outcome']}" for seed, run in outcomes["snapshots"].items())
                print(f"[{index}/{len(cases)}] {case.id} {variant} ({summary})", flush=True)
    except (BenchmarkPaused, KeyboardInterrupt, psycopg.Error) as error:
        checkpoint(args.output, result)
        write_report(args.output.with_suffix(".md"), result, cases)
        parser.exit(1, f"Benchmark paused. {error}\n")
    write_report(args.output.with_suffix(".md"), result, cases)
    print(f"Report written to {args.output.with_suffix('.md')}.", flush=True)
    return 0


def glossary_signature(glossary: ChatStore) -> str:
    return hashlib.sha256(json.dumps(list_business_definitions(glossary), sort_keys=True).encode()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())

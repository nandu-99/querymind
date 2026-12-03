import argparse
import json
import os
from dataclasses import asdict

from .database import PostgresExecutor
from .model import GroqQueryModel
from .workflow import QueryWorkflow


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a QueryMind question and print its progress events.")
    parser.add_argument("question")
    args = parser.parse_args()

    key = os.environ.get("GROQ_API_KEY")
    dsn = os.environ.get("QUERYMIND_DATABASE_URL")
    if not key or not dsn:
        parser.error("Set GROQ_API_KEY and QUERYMIND_DATABASE_URL.")

    model = GroqQueryModel(key, os.getenv("QUERYMIND_MODEL", "openai/gpt-oss-20b"))
    executor = PostgresExecutor(dsn)
    workflow = QueryWorkflow(model, executor, executor.load_catalog)
    for event in workflow.run(args.question):
        print(json.dumps(asdict(event), ensure_ascii=False), flush=True)
        if event.kind == "error":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

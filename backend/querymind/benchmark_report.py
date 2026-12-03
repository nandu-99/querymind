import json
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path

LABELS = {"schema_only": "Schema only", "querymind": "QueryMind"}


def _row(label, cells):
    return f"| {label} | " + " | ".join(cells) + " |"


def _header(label, labels):
    return _row(label, labels.values())


def _divider(labels):
    return _row("---", ["---:"] * len(labels))


def _rate(correct: int, total: int) -> str:
    return f"{correct}/{total} ({100 * correct / total:.1f}%)" if total else "—"


def _percentile(values: list[int], fraction: float) -> str:
    return str(sorted(values)[ceil(len(values) * fraction) - 1]) if values else "—"


def write_report(path: Path, result: dict, cases) -> None:
    metadata = result["metadata"]
    labels = {variant: LABELS[variant] for variant in metadata.get("variants", LABELS)}
    tests = {case.id: case for case in cases}
    runs = result["runs"]
    sql = defaultdict(Counter)
    clarification = defaultdict(Counter)
    by_group = defaultdict(Counter)
    by_snapshot = defaultdict(Counter)
    repairs = defaultdict(Counter)
    usage = defaultdict(Counter)
    times = defaultdict(list)
    outcomes = defaultdict(Counter)
    errors = defaultdict(Counter)

    for case_id, variants in runs.items():
        case = tests[case_id]
        for variant, entry in variants.items():
            usage[variant].update(entry["usage"])
            for snapshot, attempt in entry["snapshots"].items():
                outcome = attempt["outcome"]
                outcomes[variant][outcome] += 1
                if outcome == "error":
                    errors[variant][attempt["actual"]] += 1
                if outcome != "provider_error":
                    times[variant].append(attempt["turn_ms"])
                if case.expected_event == "clarification":
                    clarification[variant][outcome] += 1
                else:
                    sql[variant][outcome] += 1
                    by_group[case.group, variant][outcome] += 1
                    by_snapshot[snapshot, variant][outcome] += 1
                if attempt["repairs"]:
                    repairs[variant][outcome] += 1

    lines = [
        "# QueryMind held-out benchmark",
        "",
        f"Model `{metadata['model']}` with `{metadata['reasoning_effort']}` reasoning effort. "
        f"Snapshots {', '.join(metadata['snapshots'])}. Suite SHA-256 `{metadata['suite_sha256']}`.",
        "",
        f"Completed {sum(len(variants) for variants in runs.values())}/{metadata['total_cases'] * len(labels)} "
        "question and variant pairs. Each pair is scored on both snapshots.",
        "",
        "| Variant | Correct SQL results | Correct clarification decisions | Correct after repair | "
        "Turn p50 / p95 (ms) | Groq requests | Prompt / completion tokens | Rate-limit waits | Provider errors |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant, label in labels.items():
        lines.append(
            f"| {label} | {_rate(sql[variant]['correct'], sql[variant].total())} | "
            f"{_rate(clarification[variant]['correct'], clarification[variant].total())} | "
            f"{_rate(repairs[variant]['correct'], repairs[variant].total())} | "
            f"{_percentile(times[variant], .5)} / {_percentile(times[variant], .95)} | "
            f"{usage[variant]['requests']:,} | {usage[variant]['prompt_tokens']:,} / "
            f"{usage[variant]['completion_tokens']:,} | {usage[variant]['rate_limits']} | "
            f"{outcomes[variant]['provider_error']} |"
        )

    lines.extend([
        "",
        "Turn latency includes model and database work, with quota waiting excluded. "
        "When both snapshots use the same model proposal, its observed provider latency is attributed to each turn "
        "and its tokens are counted once. Provider errors count in the test denominator and are excluded from latency.",
        "",
        "Clarification is scored by the decision to ask for clarification, regardless of wording.",
        "",
        "## Terminal outcomes",
        "",
        _header("Outcome across both snapshots", labels),
        _divider(labels),
    ])
    if "glossary_sha256" in metadata:
        section = lines.index("## Terminal outcomes")
        glossary = [f"Chat glossary SHA-256 `{metadata['glossary_sha256']}`."]
        for variant, label in labels.items():
            if variant == "querymind":
                counts = usage[variant]
                glossary.append(f"{label} metric lookup used {counts['tool_requests']} Groq requests and "
                                f"{counts['tool_prompt_tokens']:,} prompt / {counts['tool_completion_tokens']:,} completion tokens.")
        lines[section:section] = [*glossary, ""]
    for outcome, description in {
        "correct": "Matched reference rows or asked for expected clarification",
        "wrong_rows": "SQL ran and returned different rows",
        "clarification": "Asked for clarification on an answerable question",
        "unexpected_sql": "Answered a question that needed clarification",
        "error": "SQL validation or execution error",
        "provider_error": "Provider error",
    }.items():
        lines.append(_row(description, (str(outcomes[variant][outcome]) for variant in labels)))
    messages = sorted({message for variant in labels for message in errors[variant]})
    if messages:
        lines.extend(["", _header("SQL error reported", labels), _divider(labels)])
        for message in messages:
            lines.append(_row(message, (str(errors[variant][message]) for variant in labels)))

    lines.extend([
        "",
        "## SQL results by question type",
        "",
        _header("Question type", labels),
        _divider(labels),
    ])
    for group in sorted({case.group for case in cases if case.expected_event == "answer_ready"}):
        lines.append(_row(group.replace('_', ' ').title(), (
            _rate(by_group[group, variant]["correct"], by_group[group, variant].total()) for variant in labels
        )))
    lines.extend(["", "## SQL results by snapshot", "", _header("Snapshot", labels), _divider(labels)])
    for snapshot in metadata["snapshots"]:
        lines.append(_row(snapshot, (
            _rate(by_snapshot[snapshot, variant]["correct"], by_snapshot[snapshot, variant].total())
            for variant in labels
        )))

    divergent = [
        (case_id, LABELS[variant], entry["snapshots"])
        for case_id, variants in runs.items()
        for variant, entry in variants.items()
        if len({sample["outcome"] for sample in entry["snapshots"].values()}) > 1
    ]
    if divergent:
        lines.extend(["", "## Cases with different outcomes across snapshots", ""])
        for case_id, label, snapshots in divergent:
            by_seed = ", ".join(
                f"{seed} {sample['outcome'].replace('_', ' ')}" for seed, sample in snapshots.items()
            )
            lines.append(f"- **{case_id} · {label}** — {tests[case_id].question} ({by_seed})")

    lines.extend(["", "## Examples of SQL that ran and returned the wrong result", ""])
    for variant, label in labels.items():
        failed = [
            (case_id, snapshot, attempt)
            for case_id, variants in runs.items()
            for snapshot, attempt in variants.get(variant, {}).get("snapshots", {}).items()
            if attempt["outcome"] == "wrong_rows"
        ]
        lines.extend([f"### {label}", ""])
        if not failed:
            lines.extend(["No wrong-row examples recorded in the completed runs.", ""])
        reported = set()
        for case_id, snapshot, attempt in failed:
            if case_id in reported:
                continue
            if len(reported) == 2:
                break
            reported.add(case_id)
            expected = result["expected"][case_id][snapshot]["rows"]
            actual = attempt["actual"]["rows"]
            lines.extend([
                f"**{case_id} · snapshot {snapshot}** — {tests[case_id].question}",
                "",
                f"Expected {len(expected)} rows. PostgreSQL returned {len(actual)} rows. "
                "First three rows shown in the order returned.",
                "",
                f"- Expected `{json.dumps(expected[:3], ensure_ascii=False)}`",
                f"- Returned `{json.dumps(actual[:3], ensure_ascii=False)}`",
                "",
                "```sql", attempt["sql"][-1], "```", "",
            ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
